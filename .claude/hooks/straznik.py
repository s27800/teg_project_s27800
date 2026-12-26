"""Hook PreToolUse: blokuje zmiany plików kursu, sekretów i gałęzi main, pyta o płatne programy.

Czyta opis wywołania narzędzia (JSON) ze stdin. Brak wypisanej decyzji oznacza, że działają
zwykłe reguły uprawnień. Awaria skryptu blokuje wywołanie ("onFailure": "block" w settings.json).
To ochrona przed pomyłką, a nie granica bezpieczeństwa: polecenie da się zapisać tak, że jej uniknie.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys

# Programy na żywo -> koszt jednego przebiegu według README miniprojektów (gpt-5.4-mini).
PLATNE = {
    "first_llm_call.py": "znacznie poniżej 1 centa",
    "try_search.py": "ułamek centa",
    "answer_questions.py": "około 2 centów",
    "compare_with_deepeval.py": "około 5 centów",
    "ask.py": "ułamek centa za pytanie",
    "run_dialogues.py": "około 1,7 centa",
    "mini_project_3/src/chat.py": "zależnie od długości rozmowy",
    "run_agent.py": "około 4 centów",
    "compare_supervisor.py": "około 14 centów",
    "ask_agent.py": "ułamek centa za pytanie",
    "run_agent_mcp.py": "około 3,9 centa",
    "run_assistant_eval.py": "około 4,4 centa",
    "mini_project_5/src/chat.py": "zależnie od długości rozmowy",
}

# Ścieżki względem katalogu repo (po odcięciu .claude/worktrees/<nazwa>/).
CHRONIONE = re.compile(
    r"^(data|helpers)(/|$)"
    r"|^mini_project_[\d*?](/?$|/(?!src(/|$)|output(/|$)))"
    r"|^mini_project_[\d*?]/src/(?!step\d+_\w+\.py$)."
    r"|^(README|business_scenario|slownik)\.md$"
    r"|^(pyproject\.toml|uv\.lock|\.python-version|\.env\.example)$",
    re.IGNORECASE,
)
SEKRET = re.compile(r"(^|/)\.env(\.(?!example$)[\w.-]+)?$", re.IGNORECASE)
NAGLOWEK = re.compile(r"^(feat|fix|test|docs|refactor|chore|ci)(\((mp[1-5]|claude|repo)\))?: \S.*$")

ZAPISUJACE = {"rm", "mv", "cp", "tee", "touch", "truncate", "del", "ren", "rmdir", "remove-item", "move-item",
              "copy-item", "rename-item", "set-content", "add-content", "out-file", "clear-content", "new-item"}
USUWAJACE = {"rm", "mv", "del", "rmdir", "remove-item", "move-item"}
KOPIUJACE = {"cp", "copy-item"}  # źródło jest tylko czytane, chroniony jest cel
OPAKOWANIA = {"time", "timeout", "env", "nohup", "nice", "command", "sudo"}
OPCJE_GIT_Z_WARTOSCIA = {"-C", "-c", "--git-dir", "--work-tree"}

# Tekst wieloliniowy to dane, a nie polecenia: heredoc, "$(cat <<EOF ...)" i here-string PowerShella.
HEREDOC_W_CUDZYSLOWIE = re.compile(r"\"\$\(cat <<-?[ \t]*(['\"]?)(\w+)\1\n(.*?)\n[ \t]*\2\s*\)\"", re.DOTALL)
HEREDOC = re.compile(r"((?<!<)<<-?[ \t]*(['\"]?)(\w+)\2[^\n]*)\n(?:.*?\n)?[ \t]*\3(?=\n|$)", re.DOTALL)
HERE_STRING = re.compile(r"@(['\"])\n(.*?)\n\1@", re.DOTALL)


def decyzja(rodzaj: str, powod: str) -> None:
    wynik = {"hookEventName": "PreToolUse", "permissionDecision": rodzaj, "permissionDecisionReason": powod}
    print(json.dumps({"hookSpecificOutput": wynik}))
    sys.exit(0)


def wzgledna(sciezka: str, cwd: str, projekt: str) -> str | None:
    """Ścieżka względem repo (lub worktree); None, gdy plik leży poza projektem."""
    # Git Bash zapisuje D:\x jako /d/x
    sciezka = re.sub(r"^/([a-zA-Z])/", r"\1:/", sciezka) if os.name == "nt" else sciezka
    pelna = os.path.normpath(os.path.join(cwd, sciezka))
    try:
        rel = os.path.relpath(pelna, projekt).replace("\\", "/")
    except ValueError:  # inny dysk
        return None
    if rel.startswith("../"):
        return None
    return re.sub(r"^\.claude/worktrees/[^/]+/?", "", rel) or "."


def sprawdz_cele(cele: list[str], cwd: str, projekt: str, usuwanie: bool = False) -> None:
    for cel in cele:
        rel = wzgledna(cel, cwd, projekt)
        if rel and (CHRONIONE.search(rel) or (usuwanie and rel in {".", "*"})):
            decyzja("deny", f"{rel} obejmuje pliki kursu, których nie edytujemy (lista w CLAUDE.md).")


def segmenty(polecenie: str, powershell: bool) -> list[list[str]]:
    """Dzieli polecenie na proste części; tekst w cudzysłowie zostaje jednym słowem."""
    polecenie = polecenie.replace("\r\n", "\n")
    if powershell:
        polecenie = HERE_STRING.sub(lambda m: "'" + m[2].replace("'", "") + "'", polecenie)
    else:
        polecenie = HEREDOC_W_CUDZYSLOWIE.sub(lambda m: "'" + m[3].replace("'", "") + "'", polecenie)
        polecenie = HEREDOC.sub(r"\1", polecenie)
    lex = shlex.shlex(polecenie, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace, lex.commenters, lex.whitespace_split = " \t\r", "", True
    if powershell:
        lex.escape = ""
    wynik: list[list[str]] = [[]]
    try:
        for slowo in lex:
            if slowo and set(slowo) <= set(";&|()\n"):
                wynik.append([])
            else:
                wynik[-1].append(slowo)
    except ValueError:  # niesparowany cudzysłów
        wynik = [re.split(r"\s+", w.strip()) for w in re.split(r"[;&|\n]+", polecenie) if w.strip()]
    return [s for s in wynik if s]


def bez_opakowan(slowa: list[str]) -> list[str]:
    """Usuwa z początku ZMIENNA=wartość oraz programy takie jak time czy timeout 60."""
    while slowa:
        if re.match(r"^\w+=", slowa[0]):
            slowa = slowa[1:]
        elif slowa[0] in OPAKOWANIA:
            slowa = slowa[1:]
            while slowa and re.match(r"^(-|\d+[smh]?$)", slowa[0]):
                slowa = slowa[1:]
        else:
            break
    return slowa


def bez_wzorca(program: str, args: list[str]) -> list[str]:
    """Argumenty bez wzorca wyszukiwania: w grep '\\.env' README.md nazwa .env to tylko tekst.

    Pomija najwyżej jeden argument, a gdy nie wiadomo, który jest wzorcem, nie pomija żadnego.
    """
    if program in {"select-string", "sls"}:
        for i, a in enumerate(args):
            if a.lower() == "-pattern":
                return args[:i + 1] + args[i + 2:]
        return args[1:] if args and not args[0].startswith("-") else args
    if program not in {"grep", "egrep", "fgrep", "rg"}:
        return args
    # Te opcje przyjmują nazwę pliku lub glob, więc pierwszy zwykły argument może nie być wzorcem.
    if any(re.match(r"^(-\w*[fg]|--(file|files|include|glob|iglob|ignore-file|pre)\b)", a) for a in args):
        return args
    for i, a in enumerate(args):
        if re.match(r"^(-\w*e|--regexp)$", a):
            return args[:i + 1] + args[i + 2:]
    if any(re.match(r"^(-\w*e|--regexp=)", a) for a in args):  # wzorzec przyklejony do opcji
        return args
    for i, a in enumerate(args):
        if not a.startswith("-"):
            return args[:i] + args[i + 1:]
    return args


def git(cwd: str, *args: str) -> str | None:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=5)
    return p.stdout.strip() if p.returncode == 0 else None


def naglowek_commita(args: list[str]) -> str | None:
    """Pierwszy wiersz wiadomości z -m, -am, -m"x" lub --message=x; None, gdy wiadomość jest podana inaczej."""
    for i, a in enumerate(args):
        m = re.match(r"^(?:--message(?:=|$)|-[a-zA-Z]*?m)(.*)$", a, re.DOTALL)
        if m:
            tekst = m[1] or (args[i + 1] if i + 1 < len(args) else "")
            return (tekst.splitlines() or [""])[0]
    return None


def nowa_galaz(komenda: str, args: list[str]) -> str | None:
    """Gałąź, na którą przechodzi git switch / git checkout."""
    for i, a in enumerate(args[:-1]):
        if a in {"-c", "-C", "-b", "-B", "--create"}:
            return args[i + 1]
    nazwy = [a for a in args if not a.startswith("-")]
    if nazwy and (komenda == "switch" or nazwy == ["main"]):
        return nazwy[0]
    return None


def sprawdz_git(slowa: list[str], cwd: str, projekt: str, galaz: str | None) -> str | None:
    """Zwraca gałąź, na której będą działać dalsze części polecenia (None: bieżąca)."""
    i = 1
    while i < len(slowa) and slowa[i].startswith("-"):
        if slowa[i] == "-C" and i + 1 < len(slowa):
            cwd = os.path.join(cwd, slowa[i + 1])
        i += 2 if slowa[i] in OPCJE_GIT_Z_WARTOSCIA else 1
    if i >= len(slowa):
        return galaz
    komenda, args = slowa[i], slowa[i + 1:]

    if komenda in {"switch", "checkout"}:
        return nowa_galaz(komenda, args) or galaz
    if komenda in {"rm", "mv"}:
        sprawdz_cele([a for a in args if not a.startswith("-")], cwd, projekt, usuwanie=True)
    if komenda == "add" and any(re.match(r"^(--force|-\w*f\w*)$", a) for a in args):
        decyzja("deny", "git add --force omija .gitignore, w tym ochronę .env.")
    if komenda not in {"commit", "push", "merge", "cherry-pick", "revert"}:
        return galaz

    if "--no-verify" in args or (komenda == "commit" and any(re.match(r"^-[a-ln-zA-Z]*n", a) for a in args)):
        decyzja("deny", "Nie omijaj hooków gita (--no-verify). Napraw przyczynę.")

    na_main = (galaz or git(cwd, "branch", "--show-current")) == "main"
    if komenda != "push" and na_main and git(cwd, "rev-parse", "--verify", "-q", "HEAD"):
        decyzja("deny", f"git {komenda} na main jest zablokowany. Najpierw przejdź na branch "
                        "(git switch -c feat/mpN-nazwa). Do main zmiany trafiają przez PR, który scala użytkownik.")
    if komenda == "push":
        cele = [a for a in args if not a.startswith("-")][1:]
        if (any(re.match(r"^(--force.*|--mirror|--delete|--prune|-(?!-)\w*[fd]\w*)$", a) for a in args)
                or any(c[0] in "+:" for c in cele if c)):
            decyzja("deny", "Wymuszony push i usuwanie zdalnych gałęzi wykonuje wyłącznie użytkownik.")
        do_main = (any(re.search(r"(^|[:/])main$", c) for c in cele) or (na_main and (not cele or "HEAD" in cele))
                   or any(a in {"--all", "--branches"} for a in args))
        # Pierwszy push main jest potrzebny, żeby na GitHubie było do czego otwierać PR-y.
        if do_main and git(cwd, "rev-parse", "--verify", "-q", "origin/main"):
            decyzja("deny", "Push na main jest zablokowany. Wypchnij branch roboczy i otwórz PR.")
    if komenda == "commit":
        naglowek = naglowek_commita(args)
        if naglowek is not None and (len(naglowek) > 72 or not NAGLOWEK.match(naglowek)):
            decyzja("deny", f"Nagłówek commita niezgodny z konwencją: {naglowek!r}. Wzór: "
                            "typ(zakres): opis po polsku, do 72 znaków. Typy: feat, fix, test, docs, refactor, "
                            "chore, ci. Zakresy: mp1-mp5, claude, repo.")
    return galaz


def sprawdz_gh(slowa: list[str]) -> str | None:
    """Zwraca pytanie do użytkownika, gdy polecenie zmienia coś na GitHubie poza zwykłym PR-em."""
    args, i = [], 1
    while i < len(slowa):
        if slowa[i] in {"-R", "--repo"}:
            i += 2
            continue
        args.append(slowa[i])
        i += 1
    if args[:2] == ["pr", "merge"]:
        decyzja("deny", "PR-y scala wyłącznie użytkownik.")
    if args[:1] == ["api"]:
        metoda = re.search(r"(?:^| )(?:-X|--method)[ =]?(\w+)", " ".join(args))
        pola = any(re.match(r"^(-[fF]|--field|--raw-field|--input)", a) for a in args)
        if metoda[1].upper() != "GET" if metoda else pola:
            if any(re.search(r"/(pulls/\d+/merge|merges)$", a) for a in args):
                decyzja("deny", "PR-y scala wyłącznie użytkownik.")
            return "To polecenie zmienia dane na GitHubie przez API. Uruchomić?"
    if args[:1] == ["repo"] and args[1:2] and args[1] in {"delete", "edit", "rename", "archive", "create"}:
        return f"gh repo {args[1]} zmienia ustawienia repozytorium na GitHubie. Uruchomić?"
    return None


def sprawdz_polecenie(polecenie: str, powershell: bool, cwd: str, projekt: str) -> str | None:
    """Kończy z decyzją "deny" albo zwraca pytanie, które trzeba zadać użytkownikowi."""
    pytanie = galaz = None
    for slowa in map(bez_opakowan, segmenty(polecenie, powershell)):
        if not slowa:
            continue
        program = re.sub(r"\.exe$", "", slowa[0].replace("\\", "/").rsplit("/", 1)[-1].lower())
        if program == "cd" and len(slowa) == 2:
            cwd = os.path.join(cwd, re.sub(r"^/([a-zA-Z])/", r"\1:/", slowa[1]))
            continue
        if program == "git":
            galaz = sprawdz_git(slowa, cwd, projekt, galaz)
            continue
        if program == "gh":
            pytanie = sprawdz_gh(slowa) or pytanie
            continue
        if program in {"bash", "sh"} and "-c" in slowa[:-1]:
            pytanie = sprawdz_polecenie(slowa[slowa.index("-c") + 1], False, cwd, projekt) or pytanie
            continue
        if program == "uv" and len(slowa) > 1 and slowa[1] in {"add", "remove", "lock"} and "--check" not in slowa:
            decyzja("deny", "pyproject.toml i uv.lock należą do kursu. Nową zależność zaproponuj użytkownikowi.")

        if any(SEKRET.search(s.replace("\\", "/")) for s in bez_wzorca(program, slowa[1:])):
            decyzja("deny", "Plik .env zawiera klucze API. Czyta go i zmienia tylko użytkownik.")

        cele = [slowa[i + 1] for i, s in enumerate(slowa[:-1]) if re.fullmatch(r"\d?>>?", s)]
        argumenty = [s for s in slowa[1:] if not s.startswith("-")]
        if program in KOPIUJACE:
            cele += argumenty[-1:]
        elif (program in ZAPISUJACE
              or (program == "sed" and any(re.match(r"^(-\w*i|--in-place)", s) for s in slowa))
              or (program == "find" and {"-delete", "-exec", "-execdir"} & set(slowa))):
            cele += argumenty
        sprawdz_cele(cele, cwd, projekt, usuwanie=program in USUWAJACE)

        if program.startswith(("python", "py", "uv")):
            for poprzednie, s in zip(slowa, slowa[1:], strict=False):
                if poprzednie == "-m":  # python -m mini_project_4.src.run_agent
                    s = s.replace(".", "/") + ".py"
                # Pełna ścieżka rozpoznaje też "cd mini_project_3/src && python chat.py".
                sciezka = wzgledna(s, cwd, projekt) or s.replace("\\", "/")
                for plik, koszt in PLATNE.items():
                    if sciezka == plik or sciezka.endswith("/" + plik):
                        pytanie = f"Program {plik} wywołuje płatne API: {koszt} za przebieg. Uruchomić?"
    return pytanie


def main() -> None:
    dane = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    wejscie = dane.get("tool_input", {})
    cwd = dane.get("cwd") or os.getcwd()
    projekt = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    narzedzie = dane.get("tool_name", "")

    if narzedzie in {"Bash", "PowerShell", "Monitor"}:
        pytanie = sprawdz_polecenie(wejscie.get("command", ""), narzedzie == "PowerShell", cwd, projekt)
        if pytanie:
            decyzja("ask", pytanie)
        return

    rel = wzgledna(wejscie.get("file_path") or wejscie.get("notebook_path") or "", cwd, projekt)
    if rel is None:
        return
    if SEKRET.search(rel):
        decyzja("deny", "Plik .env zawiera klucze API. Czyta go i zmienia tylko użytkownik.")
    if CHRONIONE.search(rel):
        decyzja("deny", f"{rel} to plik kursu, którego nie edytujemy (lista w CLAUDE.md). Jeśli zmiana jest "
                        "naprawdę potrzebna, opisz ją użytkownikowi.")
    if rel.lower() == "config.yaml":
        decyzja("ask", "W config.yaml wolno zmieniać tylko sekcję llm. Zatwierdzić tę zmianę?")


if __name__ == "__main__":
    main()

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
    r"|^mini_project_\d(/?$|/(?!src(/|$)|output(/|$)))"
    r"|^mini_project_\d/src/(?!step\d+_\w+\.py$)."
    r"|^(README|business_scenario|slownik)\.md$"
    r"|^(pyproject\.toml|uv\.lock|\.python-version|\.env\.example)$",
    re.IGNORECASE,
)
SEKRET = re.compile(r"(^|/)\.env(\.(?!example$)[\w.-]+)?$", re.IGNORECASE)
NAGLOWEK = re.compile(r"^(feat|fix|test|docs|refactor|chore|ci)(\((mp[1-5]|claude|repo)\))?: \S.*$")

ZAPISUJACE = {"rm", "mv", "cp", "tee", "touch", "truncate", "del", "ren", "rmdir", "remove-item", "move-item",
              "copy-item", "rename-item", "set-content", "add-content", "out-file", "clear-content", "new-item"}
KOPIUJACE = {"cp", "copy-item"}  # źródło jest tylko czytane, chroniony jest cel
OPCJE_GIT_Z_WARTOSCIA = {"-C", "-c", "--git-dir", "--work-tree"}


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


def segmenty(polecenie: str, powershell: bool) -> list[list[str]]:
    """Dzieli polecenie na proste części; tekst w cudzysłowie zostaje jednym słowem."""
    lex = shlex.shlex(polecenie, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace, lex.commenters, lex.whitespace_split = " \t\r", "", True
    if powershell:
        lex.escape = ""
    wynik: list[list[str]] = [[]]
    for slowo in lex:
        if slowo and set(slowo) <= set(";&|()\n"):
            wynik.append([])
        else:
            wynik[-1].append(slowo)
    return [s for s in wynik if s]


def git(cwd: str, *args: str) -> str | None:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=5)
    return p.stdout.strip() if p.returncode == 0 else None


def sprawdz_git(slowa: list[str], cwd: str) -> None:
    i = 1
    while i < len(slowa) and slowa[i].startswith("-"):
        if slowa[i] == "-C" and i + 1 < len(slowa):
            cwd = os.path.join(cwd, slowa[i + 1])
        i += 2 if slowa[i] in OPCJE_GIT_Z_WARTOSCIA else 1
    if i >= len(slowa):
        return
    komenda, args = slowa[i], slowa[i + 1:]
    if komenda not in {"commit", "push", "merge", "add"}:
        return

    if "--no-verify" in args:
        decyzja("deny", "Nie omijaj hooków gita (--no-verify). Napraw przyczynę.")
    if komenda == "add" and any(a in {"-f", "--force"} for a in args):
        decyzja("deny", "git add --force omija .gitignore, w tym ochronę .env.")

    na_main = git(cwd, "branch", "--show-current") == "main"
    if komenda in {"commit", "merge"} and na_main and git(cwd, "rev-parse", "--verify", "-q", "HEAD"):
        decyzja("deny", f"git {komenda} na main jest zablokowany. Najpierw w osobnym wywołaniu przejdź na branch "
                        "(git switch -c feat/mpN-nazwa). Do main zmiany trafiają przez PR, który scala użytkownik.")
    if komenda == "push":
        if any(re.match(r"^(-f|--force.*|--mirror|--delete|-d|\+.*)$", a) for a in args):
            decyzja("deny", "Wymuszony push i usuwanie zdalnych gałęzi wykonuje wyłącznie użytkownik.")
        cele = [a for a in args if not a.startswith("-")][1:]
        do_main = any(re.search(r"(^|[:/])main$", c) for c in cele) or (na_main and (not cele or "HEAD" in cele))
        # Pierwszy push main jest potrzebny, żeby na GitHubie było do czego otwierać PR-y.
        if do_main and git(cwd, "rev-parse", "--verify", "-q", "origin/main"):
            decyzja("deny", "Push na main jest zablokowany. Wypchnij branch roboczy i otwórz PR.")
    if komenda == "commit":
        for j, a in enumerate(args):
            if a in {"-m", "--message", "-am"} and j + 1 < len(args):
                naglowek = (args[j + 1].splitlines() or [""])[0]
                if len(naglowek) > 72 or not NAGLOWEK.match(naglowek):
                    decyzja("deny", f"Nagłówek commita niezgodny z konwencją: {naglowek!r}. Wzór: "
                                    "typ(zakres): opis po polsku, do 72 znaków. Typy: feat, fix, test, docs, refactor, "
                                    "chore, ci. Zakresy: mp1-mp5, claude, repo.")
                break


def sprawdz_polecenie(polecenie: str, powershell: bool, cwd: str, projekt: str) -> None:
    try:
        czesci = segmenty(polecenie, powershell)
    except ValueError:  # niesparowany cudzysłów, np. w heredoc
        czesci = [re.split(r"\s+", w.strip()) for w in re.split(r"[;&|\n]+", polecenie) if w.strip()]

    pytanie = None
    for slowa in czesci:
        while slowa and re.match(r"^\w+=", slowa[0]):  # ZMIENNA=wartość polecenie
            slowa = slowa[1:]
        if not slowa:
            continue
        program = re.sub(r"\.exe$", "", slowa[0].replace("\\", "/").rsplit("/", 1)[-1].lower())
        if program == "cd" and len(slowa) == 2:
            cwd = os.path.join(cwd, re.sub(r"^/([a-zA-Z])/", r"\1:/", slowa[1]))
            continue
        if program == "git":
            sprawdz_git(slowa, cwd)
            continue
        if program == "gh":
            if slowa[1:3] == ["pr", "merge"]:
                decyzja("deny", "PR-y scala wyłącznie użytkownik.")
            continue
        if program == "uv" and len(slowa) > 1 and slowa[1] in {"add", "remove", "lock"} and "--check" not in slowa:
            decyzja("deny", "pyproject.toml i uv.lock należą do kursu. Nową zależność zaproponuj użytkownikowi.")

        for s in slowa[1:]:
            if SEKRET.search(s.replace("\\", "/")):
                decyzja("deny", "Plik .env zawiera klucze API. Czyta go i zmienia tylko użytkownik.")

        cele = [slowa[i + 1] for i, s in enumerate(slowa[:-1]) if re.fullmatch(r"\d?>>?", s)]
        argumenty = [s for s in slowa[1:] if not s.startswith("-")]
        if program in KOPIUJACE:
            cele += argumenty[-1:]
        elif program in ZAPISUJACE or (program == "sed" and any(re.match(r"^(-\w*i|--in-place)", s) for s in slowa)):
            cele += argumenty
        for cel in cele:
            rel = wzgledna(cel, cwd, projekt)
            if rel and CHRONIONE.search(rel):
                decyzja("deny", f"{rel} to plik kursu, którego nie edytujemy (lista w CLAUDE.md).")

        if program.startswith(("python", "py", "uv")):
            for s in slowa[1:]:
                # Pełna ścieżka rozpoznaje też "cd mini_project_3/src && python chat.py".
                sciezka = wzgledna(s, cwd, projekt) or s.replace("\\", "/")
                for plik, koszt in PLATNE.items():
                    if sciezka == plik or sciezka.endswith("/" + plik):
                        pytanie = f"Program {plik} wywołuje płatne API: {koszt} za przebieg. Uruchomić?"
    if pytanie:
        decyzja("ask", pytanie)


def main() -> None:
    dane = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    wejscie = dane.get("tool_input", {})
    cwd = dane.get("cwd") or os.getcwd()
    projekt = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    narzedzie = dane.get("tool_name", "")

    if narzedzie in {"Bash", "PowerShell", "Monitor"}:
        sprawdz_polecenie(wejscie.get("command", ""), narzedzie == "PowerShell", cwd, projekt)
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

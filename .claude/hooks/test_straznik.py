"""Testy strażnika: uv run pytest .claude/hooks

Każdy przypadek uruchamia hook tak jak Claude Code: JSON na stdin, decyzja na stdout.
"-" oznacza brak decyzji, czyli zwykłe reguły uprawnień.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("straznik.py")
OK = 'git commit -m "feat(mp1): wczytaj dokumenty korpusu"'
KROK = "mini_project_1/src/step1_load_documents.py"


@pytest.fixture(scope="session")
def repo(tmp_path_factory):
    """Tymczasowe repozytoria w stanach, od których zależą decyzje o gicie."""
    def utworz(nazwa: str, commit: bool = True, origin: bool = True, branch: str | None = None) -> Path:
        katalog = tmp_path_factory.mktemp(nazwa)

        def git(*args: str) -> None:
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                           cwd=katalog, check=True, capture_output=True)
        git("init", "-b", "main")
        if commit:
            git("commit", "--allow-empty", "-m", "x")
            if origin:
                git("update-ref", "refs/remotes/origin/main", "HEAD")
        if branch:
            git("switch", "-c", branch)
        return katalog
    return {
        "feat": utworz("feat", branch="feat/mp1-x"),
        "main": utworz("main"),
        "main_bez_origin": utworz("main_bez_origin", origin=False),
        "puste": utworz("puste", commit=False),
    }


def decyzja(narzedzie: str, wejscie: dict, katalog: Path) -> str:
    p = subprocess.run(
        [sys.executable, str(HOOK)], capture_output=True, check=True,
        input=json.dumps({"tool_name": narzedzie, "tool_input": wejscie, "cwd": str(katalog)}).encode(),
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(katalog)},
    )
    return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"] if p.stdout.strip() else "-"


@pytest.mark.parametrize(("stan", "polecenie", "oczekiwana"), [
    # commit
    ("feat", OK, "-"),
    ("main", OK, "deny"),
    ("puste", OK, "-"),
    ("main", f"git add a && {OK}", "deny"),
    ("feat", f"git switch main && {OK}", "deny"),
    ("main", f"git switch -c feat/x && {OK}", "-"),
    ("feat", 'git commit -m "fix(claude): popraw obsługę .env; data/ i main" -m "treść (nawias) & inne > x"', "-"),
    ("feat", 'git commit -m "added stuff"', "deny"),
    ("feat", 'git commit -am "zle"', "deny"),
    ("feat", 'git commit -qm "zle"', "deny"),
    ("feat", 'git commit -m"zle"', "deny"),
    ("feat", 'git commit --message="zle"', "deny"),
    ("feat", 'git -C . commit -m "zle"', "deny"),
    ("feat", f'git commit -m "feat(mp1): {"x" * 80}"', "deny"),
    ("feat", "git commit -m \"$(cat <<'EOF'\nfeat(mp1): dodaj it's\n\ntreść\nEOF\n)\"", "-"),
    ("feat", "git commit -m \"$(cat <<'EOF'\nzle\nEOF\n)\"", "deny"),
    ("feat", f"{OK} --no-verify", "deny"),
    ("feat", f"{OK} -n", "deny"),
    ("main", "git cherry-pick abc", "deny"),
    ("main", "git revert HEAD", "deny"),
    ("main", "git merge feat/x", "deny"),
    ("main", "git pull", "-"),
    ("feat", "git merge main", "-"),
    ("feat", "git status --short --branch", "-"),
    # push
    ("feat", "git push", "-"),
    ("feat", "git push -u origin feat/mp1-x", "-"),
    ("feat", "git push origin main", "deny"),
    ("feat", "git push origin HEAD:main", "deny"),
    ("feat", "git push origin refs/heads/main", "deny"),
    ("main", "git push", "deny"),
    ("main_bez_origin", "git push -u origin main", "-"),
    ("feat", "git push --all origin", "deny"),
    ("feat", "git push --force-with-lease", "deny"),
    ("feat", "git push -uf origin feat/x", "deny"),
    ("feat", "git push origin :feat/x", "deny"),
    # add, rm, mv
    ("feat", "git add -f .env", "deny"),
    ("feat", "git add .env.example", "-"),
    ("feat", "git rm helpers/config.py", "deny"),
    ("feat", "git mv data/corpus x", "deny"),
    ("feat", f"git rm {KROK}", "-"),
    # gh
    ("feat", 'gh pr create --title "feat(mp1): x" --body-file /tmp/a.md', "-"),
    ("feat", "gh pr checks 1", "-"),
    ("feat", "gh pr merge 3", "deny"),
    ("feat", "gh -R a/b pr merge 1", "deny"),
    ("feat", "gh api -X PUT repos/a/b/pulls/1/merge", "deny"),
    ("feat", "gh api repos/a/b", "-"),
    ("feat", "gh api -X DELETE repos/a/b", "ask"),
    ("feat", "gh repo edit --visibility private", "ask"),
    ("feat", "gh repo view", "-"),
])
def test_git_i_github(repo, stan, polecenie, oczekiwana):
    assert decyzja("Bash", {"command": polecenie}, repo[stan]) == oczekiwana


@pytest.mark.parametrize(("polecenie", "oczekiwana"), [
    # sekrety
    ("cat .env", "deny"),
    ("cat < .env", "deny"),
    ("source .env", "deny"),
    ("cat .env.example", "-"),
    ("cp .env.example .env", "deny"),
    ("grep -r environ helpers", "-"),
    # wzorzec wyszukiwania to tekst, ale przeszukiwany plik już nie
    (r"grep -niE 'klucz|\.env' README.md", "-"),
    (r"curl -s https://example.com | grep -n '\.env'", "-"),
    (r"grep -rn -e '\.env' docs", "-"),
    (r"rg '\.env' docs", "-"),
    ("grep KEY .env", "deny"),
    (r"grep '\.env' .env", "deny"),
    ("grep -e KEY .env", "deny"),
    ("grep -eKEY .env", "deny"),
    ("grep -A 3 KEY .env", "deny"),
    ("grep KEY < .env", "deny"),
    ("grep -f .env README.md", "deny"),
    ("grep -r --include .env KEY .", "deny"),
    ("rg -g .env KEY", "deny"),
    (r"grep '\.env' README.md && cat .env", "deny"),
    (r"grep '\.env' README.md > .env", "deny"),
    # pliki kursu
    ("rm -rf data/corpus", "deny"),
    ("rm -rf .", "deny"),
    ("rm -rf *", "deny"),
    ("rm -rf mini_project_*/tests", "deny"),
    ("rm -rf mini_project_*/output", "-"),
    ("rm -rf .venv", "-"),
    ("rm mini_project_1/output/report.json", "-"),
    ("find data -delete", "deny"),
    ("find data -name x", "-"),
    ("sed -i s/a/b/ helpers/config.py", "deny"),
    ("sed -n 1,5p helpers/config.py", "-"),
    ("echo x > mini_project_1/tests/test_a.py", "deny"),
    ("echo x >> uv.lock", "deny"),
    ("cat data/README.md > /tmp/x", "-"),
    ("cd mini_project_1 && rm tests/x.py", "deny"),
    ("bash -c 'rm data/x'", "deny"),
    ("cp data/corpus/catalog.csv /tmp/", "-"),
    (f"cp .claude/worktrees/a/{KROK} mini_project_1/src/", "-"),
    ("cp x mini_project_1/src/check.py", "deny"),
    # tekst, a nie polecenia
    ("cat <<'EOF' > /tmp/x\nit's rm data/x\ngit push origin main\nEOF", "-"),
    ("cat <<EOF > helpers/x.py\ntekst\nEOF", "deny"),
    ("cat <<EOF > /tmp/x\ntekst\nEOF\nrm data/x", "deny"),
    ("echo \"it's\" && echo it's", "-"),
    # płatne programy
    ("uv run python mini_project_1/src/first_llm_call.py", "ask"),
    ("uv run python mini_project_2/src/ask.py 'a'", "ask"),
    ("PYTHONUTF8=1 .venv/Scripts/python.exe mini_project_4/src/run_agent.py", "ask"),
    ("timeout 60 uv run python mini_project_4/src/run_agent.py", "ask"),
    ("time uv run python mini_project_4/src/run_agent.py", "ask"),
    ("uv run python -m mini_project_4.src.run_agent", "ask"),
    ("cd mini_project_3/src && uv run python chat.py", "ask"),
    ("cat mini_project_4/src/run_agent.py", "-"),
    ("uv run python mini_project_1/src/check.py", "-"),
    ("uv run python mini_project_4/src/show_trace.py P1", "-"),
    # zależności
    ("uv add requests", "deny"),
    ("uv lock --upgrade", "deny"),
    ("uv lock --check", "-"),
    ("uv sync --locked", "-"),
    ("py -3 scripts/testy.py --mp 1 2>&1 | tail -5", "-"),
])
def test_polecenia(repo, polecenie, oczekiwana):
    assert decyzja("Bash", {"command": polecenie}, repo["feat"]) == oczekiwana


@pytest.mark.parametrize(("polecenie", "oczekiwana"), [
    ("Remove-Item -Recurse helpers\\config.py", "deny"),
    ("uv run python mini_project_4\\src\\run_agent.py", "ask"),
    ("Get-Content .env", "deny"),
    (r"Select-String '\.env' README.md", "-"),
    (r"Select-String -Path README.md -Pattern '\.env'", "-"),
    ("Select-String KEY .env", "deny"),
    ("Select-String -Path .env KEY", "deny"),
    ("Select-String -Path README.md, .env -Pattern KEY", "deny"),
    ("Set-Content -Path mini_project_1\\src\\step1_load_documents.py -Value x", "-"),
    ("git push origin main", "deny"),
    ("$t = @'\nit's rm data/x\n'@\nSet-Content C:\\tmp\\x $t", "-"),
])
@pytest.mark.skipif(os.name != "nt", reason="ścieżki Windows")
def test_powershell(repo, polecenie, oczekiwana):
    assert decyzja("PowerShell", {"command": polecenie}, repo["feat"]) == oczekiwana


@pytest.mark.parametrize(("sciezka", "oczekiwana"), [
    (KROK, "-"),
    ("mini_project_1/output/a.json", "-"),
    ("CLAUDE.md", "-"),
    ("docs/plany/mp1.md", "-"),
    ("scripts/testy.py", "-"),
    ("config.yaml", "ask"),
    ("mini_project_1/src/check.py", "deny"),
    ("mini_project_1/README.md", "deny"),
    ("mini_project_2/tests/test_x.py", "deny"),
    ("data/a", "deny"),
    ("HELPERS/x.py", "deny"),
    ("data/../helpers/x.py", "deny"),
    ("README.md", "deny"),
    ("pyproject.toml", "deny"),
    (".env", "deny"),
    (".env.local", "deny"),
    (".claude/worktrees/ag-1/helpers/x.py", "deny"),
    (".claude/worktrees/ag-1/mini_project_1/src/step2_count_tokens.py", "-"),
    ("../inny/helpers/x.py", "-"),
])
def test_edycja_plikow(repo, sciezka, oczekiwana):
    assert decyzja("Edit", {"file_path": str(repo["feat"] / sciezka)}, repo["feat"]) == oczekiwana

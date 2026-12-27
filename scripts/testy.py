"""Testy, lint i stan prac dla ukończonych kroków. Bez LLM-a, klucza API i kosztów.

    py -3 scripts/testy.py                  wszystkie ukończone kroki, miniprojekty równolegle
    py -3 scripts/testy.py --mp 1           ukończone kroki jednego miniprojektu
    py -3 scripts/testy.py --mp 1 --krok 3  jeden krok (także nieukończony)
    py -3 scripts/testy.py --lint           Ruff na ukończonych krokach
    py -3 scripts/testy.py --stan           które kroki są napisane

Krok jest ukończony, gdy żadna jego funkcja nie zgłasza NotImplementedError. Testy test_provided_*
dochodzą, gdy gotowy jest cały miniprojekt i wszystkie poprzednie. W worktree skrypt używa .venv
głównego checkoutu, ale importuje kod z worktree, więc nie trzeba tam uruchamiać uv sync.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from helpers.checks import unimplemented_functions  # noqa: E402

RUFF = "ruff@0.17.8"  # ta sama wersja co w .claude/hooks/lint_kroku.py
MINIPROJEKTY = range(1, 6)


def kroki(mp: int) -> list[Path]:
    return sorted((ROOT / f"mini_project_{mp}" / "src").glob("step*.py"))


def gotowe(mp: int) -> list[Path]:
    return [k for k in kroki(mp) if not unimplemented_functions(k)]


def python() -> str:
    """Interpreter z .venv tego checkoutu albo, w worktree, głównego; inaczej bieżący (CI)."""
    wspolny = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.strip()
    for katalog in [ROOT, *([Path(wspolny).parent] if wspolny else [])]:
        for wzgledna in ("Scripts/python.exe", "bin/python"):
            if (katalog / ".venv" / wzgledna).is_file():
                return str(katalog / ".venv" / wzgledna)
    return sys.executable


def pliki_testow(mp: int, krok: int | None) -> list[Path]:
    testy = ROOT / f"mini_project_{mp}" / "tests"
    if krok is not None:
        return sorted(testy.glob(f"test_step{krok}_*.py"))
    wybrane = [testy / f"test_{k.stem}.py" for k in gotowe(mp)]
    if all(len(gotowe(m)) == len(kroki(m)) for m in range(1, mp + 1)):
        wybrane += sorted(testy.glob("test_provided_*.py"))
    return wybrane


# UTF-8 tylko dla wyjścia samego pytest. PYTHONIOENCODING odziedziczyłyby też programy uruchamiane
# w testach, a testy kursu czytają ich wyjście w kodowaniu systemu (w CI to cp1252).
PYTEST = ("import sys; [s.reconfigure(encoding='utf-8') for s in (sys.stdout, sys.stderr)]; "
          "import pytest; sys.exit(pytest.main(sys.argv[1:]))")


def uruchom(interpreter: str, mp: int, pliki: list[Path]) -> tuple[int, int, str]:
    # PYTHONUTF8=0: na Windowsie test wykryje plik otwarty bez encoding="utf-8".
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "0"}
    env.pop("PYTHONIOENCODING", None)
    p = subprocess.run([interpreter, "-c", PYTEST, "-q", "--no-header", "--color=no", "--tb=short",
                        "-p", "no:cacheprovider", *map(str, pliki)],
                       cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return mp, p.returncode, (p.stdout + p.stderr).strip()


def stan() -> int:
    for mp in MINIPROJEKTY:
        print(f"MP{mp}: {len(gotowe(mp))}/{len(kroki(mp))}")
        for k in kroki(mp):
            braki = unimplemented_functions(k)
            print(f"  [{' ' if braki else 'x'}] {k.stem}" + (f" -- do napisania: {', '.join(braki)}" if braki else ""))
    return 0


def lint(zakres: list[int]) -> int:
    pliki = [str(k) for mp in zakres for k in gotowe(mp)]
    uvx = shutil.which("uvx")
    if uvx is None:
        print("Nie znaleziono uvx w PATH.")
        return 1
    return subprocess.run([uvx, RUFF, "check", *pliki, str(ROOT / "scripts"), str(ROOT / ".claude" / "hooks")],
                          cwd=ROOT).returncode


def main() -> int:
    for strumien in (sys.stdout, sys.stderr):
        strumien.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Testy, lint i stan ukończonych kroków.")
    ap.add_argument("--mp", type=int, choices=MINIPROJEKTY)
    ap.add_argument("--krok", type=int)
    ap.add_argument("--lint", action="store_true")
    ap.add_argument("--stan", action="store_true")
    a = ap.parse_args()
    if a.krok is not None and a.mp is None:
        ap.error("--krok wymaga --mp")
    zakres = [a.mp] if a.mp else list(MINIPROJEKTY)
    if a.stan:
        return stan()
    if a.lint:
        return lint(zakres)

    zadania = [(mp, pliki) for mp in zakres if (pliki := pliki_testow(mp, a.krok))]
    if not zadania:
        if a.krok is not None:
            print(f"Nie ma testów dla MP{a.mp}, krok {a.krok}.")
            return 1
        print("Brak ukończonych kroków, więc nie uruchomiono żadnych testów.")
        return 0
    interpreter = python()
    with ThreadPoolExecutor() as pula:
        wyniki = list(pula.map(lambda z: uruchom(interpreter, *z), zadania))
    for mp, kod, tekst in wyniki:
        print(f"=== MP{mp}: {'PASS' if kod == 0 else 'FAIL'} ===")
        print(tekst if kod else tekst.splitlines()[-1])
    return int(any(kod for _, kod, _ in wyniki))


if __name__ == "__main__":
    sys.exit(main())

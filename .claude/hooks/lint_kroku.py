"""Hook PostToolUse: po edycji pliku step uruchamia Ruffa i przekazuje Claude znalezione problemy."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RUFF = "ruff@0.17.8"  # ta sama wersja co w scripts/testy.py


def main() -> None:
    dane = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    plik = Path(dane.get("tool_input", {}).get("file_path", ""))
    if not re.search(r"mini_project_\d/src/step\d+_\w+\.py$", plik.as_posix()) or not plik.is_file():
        return
    uvx = shutil.which("uvx")
    if uvx is None:
        komunikat = "Lint pominięty: nie znaleziono uvx w PATH. Powiedz użytkownikowi, żeby uruchomił ponownie VS Code."
    else:
        polecenie = [uvx, RUFF, "check", "--quiet", "--output-format=concise", str(plik)]
        if "NotImplementedError" in plik.read_text(encoding="utf-8"):
            polecenie[3:3] = ["--ignore", "F401"]  # szkielet kursu importuje z góry to, co się przyda
        p = subprocess.run(polecenie, capture_output=True, text=True, encoding="utf-8", timeout=50)
        if p.returncode == 0:
            return
        komunikat = f"Ruff zgłasza problemy:\n{(p.stdout or p.stderr).strip()}"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": komunikat}}))


if __name__ == "__main__":
    main()

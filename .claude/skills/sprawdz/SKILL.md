---
name: sprawdz
description: Sprawdza stan projektu, czyli ukończone kroki, testy, lint i check.py, bez kosztów API. Używaj, gdy użytkownik pyta, na czym stoimy lub czy wszystko działa, oraz przed commitem i PR-em.
argument-hint: "[miniprojekt, opcjonalnie]"
---

Zakres: $ARGUMENTS (puste oznacza cały projekt).

Uruchom równolegle, w jednej wiadomości:
- `git status --short --branch`
- `py -3 scripts/testy.py --stan`
- `py -3 scripts/testy.py`, z `--mp N`, jeśli podano miniprojekt
- `py -3 scripts/testy.py --lint`

Następnie, osobno, bo zapisuje pliki w `output/`: `uv run python mini_project_N/src/check.py` dla podanego lub bieżącego miniprojektu.

Podaj: co jest gotowe, co nie przechodzi i dlaczego, jaki jest następny krok. Niczego nie poprawiaj bez prośby. Nienapisany krok to nie błąd.

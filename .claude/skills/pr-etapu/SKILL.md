---
name: pr-etapu
description: Przygotowuje pull request ukończonego miniprojektu lub innej zmiany, także jako draft, czyli końcową weryfikację, recenzję, opis po polsku, push i utworzenie PR-a za zgodą. Używaj, gdy miniprojekt jest gotowy lub użytkownik prosi o PR.
argument-hint: "[numer miniprojektu lub nazwa zmiany] [draft]"
---

Przygotuj PR dla: $ARGUMENTS.

1. Wykonaj `/sprawdz`. Dla miniprojektu `check.py` musi przechodzić w całości; draft może powstać wcześniej, z wypisanymi brakami. Niezacommitowane zmiany wyjaśnij z użytkownikiem.
2. Dla miniprojektu uruchom recenzenta na `git diff main...HEAD`, chyba że zrobił to już na tej samej wersji kodu. Potwierdzone błędy popraw przed PR-em.
3. Napisz opis według `.github/pull_request_template.md`. Czytelnik nie zna tej rozmowy: wyjaśnij cel i decyzje, a nie przebieg prac. Zaznacz tylko to, co faktycznie uruchomiono, i podaj wyniki. Nie wklejaj kluczy ani zawartości `.env`.
4. Tytuł ma format commita, np. `feat(mp1): zbuduj fundament wiedzy`.
5. Pokaż tytuł i opis. Bezpośrednia prośba o PR jest zgodą na push brancha i utworzenie PR-a; w innym przypadku na nią poczekaj. Następnie wykonaj `git push -u origin <branch>`, zapisz opis w pliku tymczasowym poza repo i uruchom `gh pr create --base main --title "..." --body-file <plik>`. Gdy użytkownik chce wersję roboczą, dodaj `--draft`.

Jeśli `gh` nie jest zainstalowane lub zalogowane, podaj gotowy opis i adres `https://github.com/s27800/teg_project_s27800/compare/main...<branch>`.

6. Po utworzeniu sprawdź CI przez `gh pr checks`. PR scala użytkownik.

---
name: krok
description: Realizuje jeden krok miniprojektu (plik step*.py) według zatwierdzonego planu, od specyfikacji przez kod i testy do podsumowania dla użytkownika. Używaj, gdy użytkownik prosi o napisanie lub dokończenie kroku.
argument-hint: "[miniprojekt] [krok]"
arguments: [mp, krok]
---

Zrealizuj krok $krok miniprojektu $mp.

1. **Przygotowanie.** Przeczytaj `docs/plany/mp$mp.md`. Bez zatwierdzonego planu zacznij od `/plan-etapu $mp`. Sprawdź branch: praca odbywa się na branchu z planu. Jeśli go nie ma, utwórz go z `main`.
2. **Specyfikacja.** Przeczytaj docstring pliku, jego testy i „Przybornik” w README. Jeśli podejście różni się od planu, opisz różnicę i poczekaj na zgodę.
3. **Kod.** Pisz w głównej sesji albo uruchom agentów, jeśli tak mówi plan. Równoległych implementatorów uruchom w jednej wiadomości. Gdy skończą, obejrzyj ich pliki, skopiuj każdy z worktree na jego miejsce w głównym katalogu i uruchom testy ponownie. Gdy przejdą, posprzątaj: `git worktree list`, a potem `git worktree remove --force <ścieżka>` dla worktree, z których plik jest już skopiowany.
4. **Testy.**
   - `py -3 scripts/testy.py --mp $mp --krok $krok`
   - `py -3 scripts/testy.py`, czyli czy nic wcześniejszego się nie zepsuło
   - `py -3 scripts/testy.py --lint`
   - `uv run python mini_project_$mp/src/check.py`

   Zatrzymanie `check.py` na następnym, nienapisanym kroku jest prawidłowe.
5. **Recenzja,** jeśli plan ją przewiduje. Potwierdzone błędy popraw i powtórz testy.
6. **Oddanie.** Napisz raport według sekcji „Raport po wykonaniu planu” w `CLAUDE.md`. Dodaj do niego 2-4 pojęcia z `CONCEPTS.md`, które ten krok ilustruje, z odniesieniem do napisanego kodu. Po ostatnim kroku etapu podsumuj cały etap, a nie tylko ten krok. Zakończ pytaniem o akceptację. Nie commituj bez niej.

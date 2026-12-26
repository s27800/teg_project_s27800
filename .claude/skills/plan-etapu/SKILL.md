---
name: plan-etapu
description: Przygotowuje plan całego miniprojektu, w tym kolejność kroków oraz to, jakich agentów, kiedy i jak uruchomić. Używaj na początku każdego miniprojektu, przed napisaniem kodu, oraz gdy plan trzeba zmienić.
argument-hint: "[numer miniprojektu 1-5]"
---

Przygotuj plan dla miniprojektu $ARGUMENTS. Na tym etapie nie pisz kodu kroków.

1. Uruchom `py -3 scripts/testy.py --stan`. Jeśli wcześniejsze miniprojekty nie są gotowe, powiedz o tym i zapytaj, co robić.
2. Przeczytaj README miniprojektu i docstringi jego plików `step*.py`. Testy przejrzyj pod kątem wymagań, których nie widać w docstringu.
3. Ustal zależności między krokami na podstawie importów i danych, nie samej numeracji.
4. Dobierz agentów do zadania. Domyślnie krok powstaje w głównej sesji. Agent musi mieć konkretny powód:
   - `implementator`: co najmniej dwa kroki są od siebie niezależne i na tyle duże, że równoległa praca się opłaca. Kroki, na których się opierają, muszą być już zacommitowane, bo worktree powstaje z `HEAD`.
   - `recenzent`: krok ma nieoczywistą logikę albo błąd przeniósłby się na kolejne etapy. Zawsze raz przed PR-em.
   - `diagnosta`: tylko warunkowo, po dwóch nieudanych próbach naprawy.
   Agentów niezależnych od siebie uruchamiaj w tle jednocześnie, najwyżej trzech naraz. Gdy wynik jest potrzebny do dalszej pracy, zaplanuj punkt, w którym na niego czekasz.
5. Zapisz plan w `docs/plany/mpN.md` według [szablonu](szablon.md).
6. Pokaż użytkownikowi skrót: kolejność, agentów i pytania wymagające decyzji. Poczekaj na zatwierdzenie. Potem ustaw w pliku status „zatwierdzony” z datą.
7. Po zatwierdzeniu utwórz branch z planu od aktualnego `main` (`git switch main`, `git pull --ff-only`, `git switch -c feat/mpN-nazwa`) i zaproponuj commit planu, np. `docs(mp1): zaplanuj fundament wiedzy`. Implementatorzy widzą w swoich worktree tylko to, co jest zacommitowane.

Gdy w trakcie prac plan przestaje pasować, zaktualizuj go i poproś o ponowną zgodę na zmienioną część.

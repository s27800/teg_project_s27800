# Kovalo Decision Copilot (projekt TEG, s27800)

Asystent AI dla menedżerów fikcyjnej firmy Kovalo, budowany w pięciu miniprojektach (MP1-MP5) na szkielecie kursu: LangChain, LangGraph, MCP. Kod w plikach `step*.py` piszą agenci, a użytkownik zatwierdza plany i przegląda wyniki. Rozmawiamy i dokumentujemy po polsku; identyfikatory w kodzie są po angielsku.

## Struktura

| Ścieżka | Zawartość | Edycja |
|---|---|---|
| `mini_project_N/src/step*.py` | kroki do napisania; docstring to specyfikacja | **tak** |
| `mini_project_N/src/` (pozostałe) | gotowe programy: `check.py`, programy na żywo | nie |
| `mini_project_N/tests/`, `README.md`, `CONCEPTS.md` | testy, instrukcje z „Przybornikiem”, teoria do testu Edux | nie |
| `mini_project_N/output/` | wyniki programów, poza gitem | generowane |
| `helpers/`, `data/` | wspólny kod kursu; dokumenty, dane firmy, cache embeddingów | nie |
| `config.yaml` | ustawienia; wartości PINNED są nietykalne | tylko sekcja `llm`, za zgodą |
| `pyproject.toml`, `uv.lock` | zależności kursu | nie |
| `docs/plany/mpN.md` | plany etapów | tak |
| `scripts/testy.py`, `ruff.toml`, `.github/`, `.claude/` | nasze narzędzia | tak, gdy użytkownik o to prosi |

Miniprojekty zależą od wcześniejszych: MP2 od MP1, MP3 od MP1-2, MP4 od MP1-3, MP5 od MP1-4.

## Polecenia

Uruchamiaj z katalogu głównego repo.

```bash
py -3 scripts/testy.py --stan            # które kroki są napisane
py -3 scripts/testy.py --mp 1 --krok 3   # testy jednego kroku
py -3 scripts/testy.py                   # testy wszystkich ukończonych kroków, równolegle
py -3 scripts/testy.py --lint            # Ruff
uv run python mini_project_1/src/check.py   # program sprawdzający miniprojektu
uv run pytest .claude/hooks              # testy strażnika, po każdej zmianie w .claude/hooks
```

Uruchomienie całego `pytest` pokazuje mnóstwo błędów, dopóki istnieją nienapisane kroki. `NotImplementedError: TODO: ...` oznacza brakujący krok, a nie zepsute środowisko.

Znany niestabilny test kursu: `test_a_late_final_answer_is_limit` w MP4 (budżet 10 ms, losowo nie przechodzi w około 1/4 przebiegów). Gdy zawiedzie tylko on, powtórz go osobno i napisz o tym w raporcie. Innych testów nie powtarzaj w nadziei na sukces.

## Przebieg pracy

1. `/plan-etapu N`: plan miniprojektu razem z planem użycia agentów. **Czekaj na zatwierdzenie.**
2. `/krok N K`: jeden krok według planu, z testami i wyjaśnieniem pojęć.
3. `/commit-kroku`: commit po przeglądzie użytkownika.
4. Po ostatnim kroku `check.py` i, za zgodą, `/uruchom-live`.
5. `/pr-etapu N`: jeden PR na miniprojekt.

`/sprawdz` weryfikuje stan w dowolnym momencie.

## Raport po wykonaniu planu

Po wykonaniu planu lub jego części (kroku, etapu, innej uzgodnionej zmiany) zakończ odpowiedzią dla użytkownika, który nie śledził pracy na bieżąco. Zacznij od jednego zdania: czy cel został osiągnięty. Dalej, w tej kolejności:

1. **Co zostało zrobione:** efekty z linkami do plików, a nie lista wykonanych czynności. Osobno odstępstwa od planu i rzeczy pominięte, z powodem.
2. **Podjęte decyzje:** tylko te, których plan nie rozstrzygał: co wybrano, dlaczego i jaka była alternatywa. Zaznacz decyzje trudne do odwrócenia.
3. **Weryfikacja:** uruchomione polecenia i ich faktyczne wyniki. Wprost napisz, czego nie sprawdzono.
4. **Do sprawdzenia przez Ciebie:** konkretne miejsca (plik i wiersz lub polecenie), na co patrzeć i jaki wynik jest poprawny. Najpierw to, czego nie wykryją testy: zgodność z intencją, jakość odpowiedzi LLM-a, wartości graniczne.
5. **Ryzyka i ograniczenia:** znane problemy i uproszczenia.
6. **Agenci i koszty:** kto pracował i co z jego raportu przyjęto lub odrzucono; koszt programów na żywo.
7. **Następny krok:** propozycja i pytania wymagające decyzji, z rekomendacją.

Punkty 1-4 i 7 są obowiązkowe, 5-6 pomiń, gdy nie ma o czym pisać. Długość dopasuj do zmiany: przy małej wystarczy po jednym zdaniu na punkt. Raport nie zastępuje zgody na commit.

## Git

- Jeden branch na miniprojekt: `feat/mp1-fundament-wiedzy`. Inne prace: `chore/...`, `fix/...`, `docs/...`. Nowy branch wychodzi z aktualnego `main`.
- Jeden commit na krok. Nagłówek po polsku, do 72 znaków: `feat(mp1): wczytaj dokumenty korpusu z metadanymi`. Typy: feat, fix, test, docs, refactor, chore, ci. Zakresy: mp1-mp5, claude, repo.
- Commit, push i PR wymagają zgody użytkownika za każdym razem. PR scala wyłącznie użytkownik.
- Dodawaj pliki po nazwie, nie przez `git add .`.

## Agenci

O użyciu agentów decyduje zatwierdzony plan etapu (`docs/plany/mpN.md`): kto, kiedy, w tle czy nie. Zatwierdzenie planu jest prośbą użytkownika o uruchomienie wymienionych w nim agentów. Agenta spoza planu zaproponuj i poczekaj na zgodę.

- `implementator`: pisze jeden krok w osobnym worktree. Tylko dla kroków, które można robić równolegle.
- `recenzent`: niezależny przegląd zmian, bez edycji.
- `diagnosta`: szuka przyczyny uporczywego błędu, bez edycji.

Agent zaczyna bez kontekstu rozmowy, więc w poleceniu podaj miniprojekt, krok, pliki, decyzje z planu i oczekiwany wynik. Jego raport sprawdź samodzielnie: uruchom testy w głównym katalogu, zanim uznasz krok za gotowy.

## Zasady

- Nie dopasowuj kodu do testów na sztywno i nie zmieniaj testów. Jeśli test wydaje się błędny, pokaż dowód i zapytaj.
- Programy na żywo kosztują. Przed uruchomieniem podaj koszt i poczekaj na zgodę. Testy i `check.py` są darmowe.
- Klucze są tylko w `.env`, którego nie czytasz.
- Podawaj faktyczne wyniki poleceń. Pominięty krok nazwij pominiętym.
- Gdy wymagania są niejasne lub plan przestaje pasować, zapytaj zamiast zgadywać.
- Hook `.claude/hooks/straznik.py` pilnuje części tych zasad. Po blokadzie nie szukaj obejścia: zmień podejście albo zapytaj.

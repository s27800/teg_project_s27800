# Plan poprawek po kontroli MP1-MP5

Status: zatwierdzony 2026-12-27
Branch: `fix/poprawki-po-kontroli`

## Cel

Sprawdzić, czy wszystkie 23 kroki i instrukcje z README są wykonane poprawnie, i poprawić to, co kontrola wykryła. Kontrola odbyła się 2026-12-27 na `main` (316c87a), z modelem `gpt-5.4-mini`. Kod kroków nie był przy niej zmieniany.

**Wniosek:** wszystkie kroki są napisane i przechodzą sprawdzenia kursu. Do poprawy są głównie odpowiedzi agenta, których testy i ocena kursu nie potrafią zakwestionować.

## Plan kontroli i wyniki

| Co sprawdzono | Jak | Wynik |
|---|---|---|
| Testy, lint, strażnik | `scripts/testy.py`, `--lint`, `pytest .claude/hooks` | 464 testy przeszły, 7 pominiętych (1 wymaga DeepEval, 6 działa tylko w systemach POSIX); lint czysty; strażnik 138 |
| Programy sprawdzające | pięć `check.py` | 14/14, 11/11, 8/8, 10/10, 13/13; wyniki MP1 i MP2 identyczne z README |
| Pliki kursu | skróty Git wobec `wodecki/TEG_PL_Project_2026` | poza krokami i `.gitignore` bez zmian; docstringi i sygnatury kroków nienaruszone |
| Reguły rabatowe (MP3) | druga, niezależna wersja reguł | 0 rozbieżności w 22 792 przypadkach |
| Kalkulator kary (MP4) | wyliczenie na ułamkach | 0 rozbieżności w 20 000 losowych przypadków; błąd tylko przy absurdalnych kwotach (poprawka 3) |
| Ocena przebiegów (MP4) | 18 przebiegów zapisanych przez kurs | oceny identyczne |
| Programy na żywo | wszystkie wymagane oraz `compare_supervisor.py`, `try_search.py`, `ask.py` i dwie rozmowy w `chat.py` z MP5 | bez awarii; tabela niżej |
| Powtarzalność agenta | 114 dodatkowych pytań, skrypty poza repo | trzy słabości: poprawki 1 i 2 oraz ograniczenie T1 |

| Program na żywo | Nasz wynik | Kurs |
|---|---|---|
| `first_llm_call.py` | poprawna odpowiedź, 808 / 814 tokenów | 808 / 814 |
| `answer_questions.py` | 8/10 odpowiedzi, 8/8 poprawnych, 7/8 opartych na kontekście, 2/2 odmowy | 8/10, 8/8, 8/8, 2/2 |
| `run_dialogues.py` | komplet na 6 etapach, 0 błędów | tak samo |
| `run_agent.py` | narzędzia 9/9, argumenty 3/3, fakty 8/9 | 8/9, 3/3, 8/9 |
| `compare_supervisor.py` | narzędzia 8/9, argumenty 3/3, fakty 7/9 | 8/9, 3/3, 8/9 |
| `run_agent_mcp.py` | narzędzia 8/9, argumenty 3/3, fakty 8/9 | 9/9, 3/3, 8/9 |
| `run_assistant_eval.py` | 25/25 tur, wszystkie sprawdzenia | tak samo |

Koszt kontroli: około 0,90 USD.

## Poprawki

| Nr | Waga | Plik | Problem i dowód | Zmiana | Kiedy gotowe |
|---|---|---|---|---|---|
| 1 | wysoka | `mini_project_4/src/step3_build_agent.py` | Agent sam uznaje Biedronkę za klienta strategicznego. Przy rabacie 22% wskazuje wtedy Dyrektora handlowego zamiast CEO i CFO: 18 z 30 prób. | W opisie `check_discount_policy`: `strategic_account` tylko wtedy, gdy użytkownik wprost nazwał klienta strategicznym; znana nazwa sieci nie wystarczy. | 0 błędów w 24 próbach (tyle dała wersja próbna). D1, gdzie klient jest nazwany strategicznym, nadal wskazuje Dyrektora handlowego i CFO. |
| 2 | wysoka | `mini_project_4/src/step2_compute_and_search.py` | P3 („Czy za maj należy się kara?”) zaczyna się od „Tak” i dopiero dalej podaje karę 0 PLN: 6 z 6 prób. Ocena kursu daje za to 100%. | Gdy wynik to 0 groszy, kalkulator dodaje `message`: kara wynosi 0, więc za ten miesiąc się nie należy. | „Nie” na początku w 8 z 8 prób (tyle dała wersja próbna). P1 i P2 bez zmian. |
| 3 | niska | ten sam | Faktura rzędu 10^30 groszy kończy się wyjątkiem zamiast wynikiem. Zakres dozwolonych wartości nie ma górnej granicy, więc to niezgodność ze specyfikacją. | Sprawdzanie całkowitości i skończoności, które działa dla dowolnie dużych liczb. | 10^30 i 10^400 nie zgłaszają wyjątku, a porównanie z ułamkami nadal daje 0 rozbieżności. |
| 4 | średnia | `mini_project_3/src/step3_conversation_graph.py` | „Jednak to miało być dla Lidla.” model odczytał jako luźną rozmowę. Asystent odpowiedział ogólnie i nie powiedział, że wniosek się nie zmienił (1 obserwacja). Odczyt zależy od przypiętego promptu kursu. | `reply_other`: jeśli jest zapisany wniosek, odpowiedź mówi, że nic w nim nie zmieniono, podaje jego warunki i prosi o zmianę razem z rabatem. | Odpowiedź po takiej wiadomości podaje warunki zapisanego wniosku; stan wniosku bez zmian; dialogi wzorcowe przechodzą. |
| 5 | średnia | `mini_project_2/src/step4_judge_record.py` | Sędzia uznaje M01 za nieoparte na kontekście (8 z 8 prób), choć reguła 25% dla klientów strategicznych jest w kontekście. Myli regułę podaną warunkowo ze stwierdzeniem faktu. | Dopisać do rubryki: zdanie „jeśli…, to…” jest oparte na kontekście, gdy kontekst zawiera tę regułę. **Zmiana jeszcze niesprawdzona.** | M01 oparte w co najmniej 7 z 8 prób, a celowo błędne odpowiedzi nadal odrzucane. Jeśli nie, wycofujemy zmianę. |
| 6 | niska | 10 plików kroków w MP2-MP5 | 31 funkcji używanych tylko w swoim pliku nie zaczyna się od `_`, wbrew `.claude/rules/kroki.md`. | Sama zmiana nazw. Cztery funkcje używane w innych krokach (`short_error`, `given_fields`, `describe`, `conversation_builder`) zostają. | Testy i lint przechodzą, zachowanie bez zmian. |

Kolejność: 1, 2 i 3, 4, 5, 6. Zmiana nazw na końcu, żeby nie zaciemniała wcześniejszych różnic. Osobny commit na poprawkę, a 2 i 3 osobno mimo wspólnego pliku. MP5 bierze opisy i funkcje z MP4, więc poprawki 1-3 działają też przez MCP bez zmian w jego kodzie.

## Czego nie poprawiamy

- **T1 („Czy Kovalo może rozwiązać umowę?”)** pozostaje zawodne: 1 z 6 odpowiedzi była poprawna i spójna. Model potrafi mieć wszystkie trzy miesiące i mimo to uznać 94,6% za mniej niż 94%. Dwie inne wersje opisu OTIF nie pomogły: przy jednej agent w 5 z 6 prób pobrał sam wrzesień, przy drugiej poprawna była 1 z 10 odpowiedzi. Pewna naprawa to siódme narzędzie, a specyfikacja wymaga dokładnie sześciu. Kurs opisuje to samo ograniczenie.
- **M03 i M10** kończą się odmową, bo wyszukiwanie nie znajduje właściwego fragmentu. Tak samo jest w przebiegu kursu, a ustawienia są przypięte.
- **Zbyt łagodna ocena M09** (8 z 8 „oparta na kontekście” mimo przesady „głównym powodem”). Zmiana rubryki w MP2 już raz tego nie naprawiła.
- **Wnioski o rabat nie mają problemu z poprawki 1:** w 32 próbach z czterema sieciami handlowymi odczyt wiadomości ani razu nie dopisał wyjątku.

## Agenci

| Moment | Agent | Zadanie | W tle? | Na co czeka / kto czeka na wynik | Dlaczego agent |
|---|---|---|---|---|---|
| Po poprawce 6, gdy testy przechodzą, przed płatnymi przebiegami i PR-em | `recenzent` | Wszystkie zmiany względem WYMAGAŃ; głównie skutki poprawek 2 i 4 dla MP5 oraz to, czy opisy nie podpowiadają odpowiedzi na pytania wzorcowe | nie | Czeka na poprawki 1-6; przebiegi i PR czekają na raport | Niezależne spojrzenie na zmiany w kodzie wspólnym dla MP3-MP5 |

`implementator` nie jest potrzebny: zmiany są małe i częściowo w tych samych plikach.

## Weryfikacja

- Po każdej poprawce: testy zmienionego kroku i wszystkich ukończonych kroków, lint, `check.py` zmienionego etapu i etapów, które z niego korzystają. Niezależne polecenia równolegle.
- Po recenzji, na żywo, około 35 centów: powtórzenie prób z kolumny „Kiedy gotowe” oraz `run_agent.py`, `run_agent_mcp.py`, `run_assistant_eval.py` i `answer_questions.py`. Czytamy całe odpowiedzi, nie tylko sumy.
- Na końcu `git status data/` bez zmian.

## Wyniki po poprawkach

| Nr | Stan | Wynik |
|---|---|---|
| 1 | wdrożona | 0 błędów w 24 próbach z Biedronką (wcześniej 18 z 30); klient nazwany strategicznym nadal rozpoznawany w 6 z 6 |
| 2 | wdrożona, zmieniona po recenzji | 10 z 10 odpowiedzi na P3 mówi, że kara się nie należy; P1 i P2 poprawne |
| 3 | wdrożona | 10^30 daje wynik, 10^400 daje `invalid_request`; 0 rozbieżności w 40 000 przypadków |
| 4 | wdrożona, zmieniona po recenzji | sprawdzona bez modelu; dialogi wzorcowe w MP5 25/25 |
| 5 | **wycofana** | M01 „oparte na kontekście” tylko w 1 z 8 prób, a warunkiem było 7 z 8 |
| 6 | wdrożona | 31 nazw w 10 plikach, zachowanie bez zmian |

Recenzja zmieniła dwie poprawki. Pierwszy komunikat z poprawki 2 pojawiał się przy każdej karze 0, także przy fakturze wpisanej jako 0, choć umowa przewidywała wtedy 6%. Teraz pojawia się tylko, gdy brakuje pełnego punktu niedoboru. Odpowiedź z poprawki 4 mówi o warunkach „ostatniego wniosku”, bo wniosek mógł być już anulowany, i prosi o komplet danych przy innym kliencie lub produkcie.

Znane ograniczenie sędziego: M01 bywa niesłusznie oceniane jako nieoparte na kontekście, a błędna rola w zdaniu warunkowym („rabat do 25% zatwierdza regionalny kierownik”) przechodzi jako oparta w 4 z 4 prób, ze starą i z nową rubryką.

## Poza kodem

Kontrola nie obejmuje dwóch kryteriów ukończenia, które może spełnić tylko użytkownik: przeczytania `CONCEPTS.md` i zaliczenia testów na Edux. Opcjonalne i nieuruchomione: `compare_with_deepeval.py` (decyzja z planu MP2), `ask_agent.py`, `chat.py` z MP3, MCP Inspector i Claude Desktop.

## Decyzje dla użytkownika

1. **Zakres.** Rekomendacja: poprawki 1-5. Pierwsze dwie usuwają błędne odpowiedzi, pozostałe są małe.
2. **Nazwy funkcji (poprawka 6).** Rekomendacja: zrobić, bo to reguła projektu. Alternatywa: złagodzić regułę w `.claude/rules/kroki.md` i nie ruszać 10 działających plików.
3. **Płatne przebiegi po poprawkach.** Rekomendacja: zgoda na około 35 centów, bo skutku poprawek 1, 2 i 5 nie widać w testach.

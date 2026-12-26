# Plan MP3: workflow decyzyjny

Status: zatwierdzony 2026-12-26
Branch: `feat/mp3-workflow-decyzyjny`

## Cel

Asystent prowadzi rozmowę, a wniosek o rabat przechodzi przez akceptacje osób wskazanych przez politykę. LLM tylko rozumie wiadomość, osoby zatwierdzające wylicza kod, a graf zatrzymuje się i czeka na decyzję człowieka. Z MP1 korzystamy z LLM-a i wyszukiwania, z MP2 z chunków z kontekstem i `answer_question`. Krok 1 wykorzysta narzędzie w MP4, a graf z kroku 4 stanie się podstawą asystenta w MP5.

## Kroki

| Krok | Plik | Zależy od | Podejście (komponenty, decyzje) | Ryzyko |
|---|---|---|---|---|
| 1 | `step1_required_approvers.py` | brak | Poziom uprawnień to pozycja przedziału w `policy.bands`; wygrywa najniższy z przedziału i wyjątków, które mają zastosowanie. Wszystkie progi i role z konfiguracji. Uzasadnienie dostaje tylko reguła, która wpłynęła na wynik, w tym zwolnienie wyprzedaży z minimalnej marży. Komunikat `ValueError` po polsku i z nazwą pola, bo w kroku 3 trafia do użytkownika. | Granice (5 / 5,01%, 9 / 8,99%) i zwolnienie wyprzedaży powyżej limitu 35%. MP4 polega na tych samych wynikach. |
| 2 | `step2_understand_turn.py` | brak | `with_structured_output(Turn)` na liście: wiadomość systemowa, historia, nowa wiadomość. Wyjątek lub brak obiektu `Turn` daje `kind="error"`. `update_request` jest zwykłym kodem: nowy wniosek od zera, aktualizacja przez `model_copy`, wersja rośnie tylko przy faktycznej zmianie. | Pomylenie `None` (nie wspomniano) z `False` (jawnie zaprzeczono). |
| 3 | `step3_conversation_graph.py` | 1, 2 i MP2 krok 2 | `StateGraph` z węzłami `understand`, `answer_documents`, `answer_policy`, `update_request`, `decide` i dwoma krótkimi odpowiedziami. Cykl życia wniosku zaczyna się w jednym miejscu, w `update_request`: walidacja regułami przed zapisem, świeży status, akceptacje zachowane tylko dla niezmienionego i w pełni zatwierdzonego wniosku. Wspólną część grafu buduje jedna funkcja, używana też w kroku 4. | Nazwa `answer_documents` jest obowiązkowa, bo MP5 podmienia ten węzeł, a docstring o tym nie mówi. Nazwa węzła nie może być taka sama jak pole stanu (np. `error`). |
| 4 | `step4_copilot_graph.py` | 3 (i 1) | Węzły `clarify` i `approve` z jedną pauzą na wykonanie i pętlą przez krawędź warunkową. Trasy zależą od statusu ustawionego w tej samej turze. Marża przechodzi tylko jako skończona liczba od -100 do 100, inaczej pytanie wraca; 0% jest poprawną marżą. | Stary stan z poprzedniej tury może przedwcześnie zakończyć pętlę. „Zatwierdzony” musi oznaczać wartość `approved` każdej roli, a nie samą odpowiedź. |
| 5 | `step5_score_transcript.py` | brak | Zwykły Python. Każdy etap liczony raz na turę, więc tura ma poprawne `fields` tylko wtedy, gdy zgadzają się wszystkie wymienione pola. Liczby z tolerancją 0,01, wartości logiczne porównywane dokładnie. | Brak odczytania (`turn=None`) nie może zostać uznany za zgodny z oczekiwanym `null`. |

Kolejność: 1, 2, 3, 4, 5. Kroki 1, 2 i 5 nie zależą od siebie, ale `check.py` sprawdza je po kolei, a krok 5 jest potrzebny dopiero do odtworzenia dialogów.

Po każdym kroku: testy, Twój przegląd i osobny commit.

## Agenci

| Moment | Agent | Zadanie | W tle? | Na co czeka / kto czeka na wynik | Dlaczego agent |
|---|---|---|---|---|---|
| Po kroku 4, gdy jego testy przechodzą, przed commitem | `recenzent` | Kroki 1-4 względem WYMAGAŃ. Główne zadanie: własne sekwencje tur (odrzucenie, anulowanie, zmiana, pytanie pomiędzy, błąd) i szukanie drogi do statusu `approved` bez zgody każdej roli | nie | Czeka na kroki 1-4; commit kroku 4 czeka na raport | Testy sprawdzają wybrane przejścia, a pierwsza wersja kursu myliła się właśnie między nimi. Na tym grafie stoi MP5 |
| Po kroku 5, gdy `check.py` przechodzi, przed programem na żywo i PR-em | ten sam `recenzent` | Krok 5 i poprawki po pierwszym przeglądzie | nie | Czeka na krok 5; `run_dialogues.py` i PR czekają na raport | Końcowa wersja kodu ma być sprawdzona przed płatnym przebiegiem; wznowiony agent zna już resztę |
| Tylko po dwóch nieudanych próbach naprawy tego samego błędu | `diagnosta` | Przyczyna błędu z dowodem | nie | Praca nad krokiem czeka na diagnozę | Świeże spojrzenie, gdy własne hipotezy zawiodły |

`implementator` nie jest potrzebny. Niezależne kroki 1, 2 i 5 są krótkie, więc przygotowanie worktree i przenoszenie plików zajęłoby więcej niż samo pisanie, a największe kroki 3 i 4 muszą powstać po kolei.

## Weryfikacja

- Po każdym kroku: testy kroku, wszystkie ukończone kroki, lint i `check.py`, uruchamiane równolegle.
- Po kroku 1: sześć przykładów z tabeli w README.
- Po kroku 4, doraźnie, poza testami kursu:
  - odrzucenie, pytanie o politykę, ponowne złożenie: pełna nowa runda;
  - wniosek bez rabatu: komunikat, bez pytania o marżę i bez zmiany poprzedniego wniosku;
  - marża 0, 150 i `nan` przy doprecyzowaniu;
  - nowy wniosek na warunkach już zatwierdzonego (decyzja 1).
- Po kroku 4: testy MP5, które podmieniają węzeł w tym grafie (`test_provided_mcp_runtime.py`, wybrane po nazwie). Dają się uruchomić już teraz i sprawdzą nazwę węzła przed MP5.
- Po kroku 5: `check.py` odtwarza 8 dialogów z idealnym zrozumieniem; wszystkie etapy muszą być poprawne. Mianowniki powinny być takie jak w README: 13, 11, 8, 11, 13, 13.
- Po drugiej recenzji, za osobną zgodą: `run_dialogues.py`, 13 odczytań wiadomości, 1 odpowiedź i 1 embedding, około 1,7 centa. Czytamy konkretne tury, nie tylko sumy. Przebieg referencyjny ma komplet punktów, a nasz może się nieco różnić.
- Po programie na żywo: `git status data/` bez zmian.
- `chat.py` jest nieobowiązkowy, interaktywny i płatny (ułamek centa za wiadomość). Plan go nie obejmuje; możesz go uruchomić samodzielnie.

## Znane ograniczenia, których nie naprawiamy

- Akceptacje są symulacją: program nie sprawdza, kim jest osoba odpowiadająca.
- Inaczej odczytana nazwa klienta lub produktu (np. „Biedronki” zamiast „Biedronka”) liczy się jako zmiana i wymaga nowej akceptacji. To błąd w bezpieczną stronę.
- Gdy nowy wniosek nie zostanie zapisany (np. brakuje rabatu), w stanie zostaje poprzedni. Prawdziwy LLM uznawał następny dopisek za zmianę (3 z 4 prób), więc nowe zamówienie dziedziczyło wyprzedaż końcówek i dostawało zgodę zbyt niskiego szczebla. Dlatego krok 3 pyta wtedy, czy to nowy wniosek, czy zmiana, i zapisuje w stanie `request_action="none"` zamiast odczytu LLM-a. Zabezpieczenie działa raz i tylko wtedy, gdy LLM odczytał niezapisany wniosek jako `new`. Pomyłka jest nadal możliwa po innej wiadomości pomiędzy, przy odpowiedzi na dopytanie oraz gdy LLM odczytał nowe zamówienie jako `none` lub `update`. Osoba zatwierdzająca widzi wtedy na pauzie pełne warunki wniosku.
- Stan rozmów jest w pamięci i znika po zamknięciu programu.

## Decyzje dla użytkownika

1. **Nowy wniosek na tych samych warunkach co już zatwierdzony.** Przykład: zatwierdzono 14% przy marży 10%, a menedżer pisze „Nowe zamówienie, też 14% przy marży 10%”. Specyfikacja każe zachować akceptacje, gdy „wniosek się nie zmienił”, ale nie mówi, czy dotyczy to także wniosku oznaczonego jako nowy. Rekomendacja: nowy wniosek zawsze zaczyna nową rundę akceptacji, a „Już zatwierdzone” dotyczy tylko ponownego złożenia obecnego. Inaczej nowe zamówienie dostałoby zgodę, której nikt nie udzielił. Koszt: gdy LLM uzna ponowne złożenie za nowy wniosek, osoby zatwierdzające odpowiedzą jeszcze raz. Alternatywa: porównywać same warunki, bez względu na to, czy wniosek jest nowy. Decyzja (2026-12-26): według rekomendacji.

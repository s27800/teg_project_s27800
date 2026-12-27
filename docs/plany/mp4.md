# Plan MP4: agent z narzędziami

Status: zatwierdzony 2026-12-27
Branch: `feat/mp4-agent-z-narzedziami`

## Cel

Agent odpowiada na pytania, które wymagają umowy, danych firmy i obliczeń naraz, np. „Ile wynosi kara za lipiec?”. Model sam wybiera narzędzia i argumenty, ale każdą liczbę zwraca zwykły kod. Zapis przebiegu pokazuje, skąd ona pochodzi, i jest oceniany test po teście. Z MP1 korzystamy z LLM-a i wyszukiwania, z MP2 z chunków z kontekstem, z MP3 z `required_approvers`. MP5 udostępni funkcje z kroków 1 i 2 przez MCP, a oceną z kroku 4 sprawdzi końcowego asystenta.

## Kroki

| Krok | Plik | Zależy od | Podejście (komponenty, decyzje) | Ryzyko |
|---|---|---|---|---|
| 1 | `step1_read_company_data.py` | brak | Trzy funkcje na gotowym `CompanyData`. Kolejność sprawdzeń: miesiąc, dostawca, dane. Każdy miesiąc okresu trafia do `observations` albo `missing_months`. Warunki umowy przepisane bez zmian, więc brak klauzuli zostaje `None`. | Znany dostawca musi mieć `supplier_id` i nazwę w każdym wyniku, także przy `invalid_request`; testy sprawdzają to tylko częściowo. |
| 2 | `step2_compute_and_search.py` | MP1 krok 5, MP3 krok 1 | Kara liczona na `Decimal(str(x))`, zaokrąglenie raz, na końcu, przez `round_grosze`. Polityka to cienka nakładka na `required_approvers`; rabat wolumenowy z umowy jest odrzucany wcześniej. Wyszukiwanie zwraca surowe fragmenty bez LLM-a. | `True` i `nan` nie są liczbami. Komunikat musi być taki sam dla 101 i 101.0, a faktura 18240000.0 to nadal całkowita liczba groszy, bo MP5 przesyła liczby przez MCP. |
| 3 | `step3_build_agent.py` | 1 i 2 | Sześć funkcji `@tool` wewnątrz `build_tools(deps)`, więc model nie widzi `data`, `store` ani `config`. `create_agent` z promptem z konfiguracji i `tool_errors()`. | Opisy narzędzi to jedyna część, którą model czyta, a testy sprawdzają tylko ich długość. Jakość pokaże dopiero przebieg na żywo (decyzja 1). |
| 4 | `step4_score_trace.py` | brak (tylko `helpers`) | Osobna funkcja na każdy test. Dowodem są tylko udane zdarzenia; liczby popierają wyłącznie `data` i `calculation`. Potrzeby sprawdzane łącznie na wszystkich pasujących zdarzeniach, `any_of` rekurencyjnie. | Najwięcej przypadków brzegowych w etapie. Zbyt łagodna ocena ukryłaby błędy agenta, także w MP5. Argumenty obliczenia muszą zgadzać się ze wzorcem i być pobrane w tym samym przebiegu. |

Kolejność: 1, 2, 3, 4. Kroki 1, 2 i 4 nie zależą od siebie, ale `check.py` sprawdza je po kolei, a krok 4 jest potrzebny dopiero do przebiegu na żywo.

Po każdym kroku: testy, Twój przegląd i osobny commit.

## Agenci

| Moment | Agent | Zadanie | W tle? | Na co czeka / kto czeka na wynik | Dlaczego agent |
|---|---|---|---|---|---|
| Po kroku 4, gdy `check.py` przechodzi, przed commitem kroku 4 i płatnym przebiegiem | `recenzent` | Kroki 1-4 względem WYMAGAŃ. Główne zadanie: własne zapisy przebiegów, które ocena zawyża lub zaniża, oraz wartości graniczne kalkulatora | nie | Czeka na kroki 1-4; commit kroku 4 i przebieg na żywo czekają na raport | Program oceniający pisze ten sam autor co narzędzia, więc te same błędne założenia mogłyby trafić w oba miejsca |
| Tylko jeśli kod kroków zmieni się po tej recenzji | ten sam `recenzent` | Same zmiany | nie | PR czeka na raport | PR ma zawierać sprawdzoną wersję; w MP3 poprawki po przebiegu na żywo wymagały ponownego przeglądu |
| Tylko po dwóch nieudanych próbach naprawy tego samego błędu | `diagnosta` | Przyczyna błędu z dowodem | nie | Praca nad krokiem czeka na diagnozę | Świeże spojrzenie, gdy własne hipotezy zawiodły |

`implementator` nie jest potrzebny. Kroki 1, 2 i 4 są niezależne, ale krótkie, więc przygotowanie worktree i przenoszenie plików zajęłoby więcej niż samo pisanie.

## Weryfikacja

- Po każdym kroku: testy kroku, wszystkie ukończone kroki, lint i `check.py`, uruchamiane równolegle. Znany niestabilny test `test_a_late_final_answer_is_limit`: gdy zawiedzie tylko on, powtarzamy go osobno i piszemy o tym w raporcie.
- Po kroku 2, doraźnie: kalkulator porównany z niezależnym wyliczeniem na ułamkach (`fractions`) dla wielu wartości OTIF, stawek i faktur; te same dane jako `int` i `float` dają ten sam wynik.
- Po kroku 3: przegląd nazw, opisów i schematów dokładnie w takiej postaci, w jakiej dostaje je model.
- Po kroku 4: ponowna ocena 18 przebiegów zapisanych przez kurs (`reference_traces/`, 9 jednego agenta i 9 zespołu). Są w nich oceny kursu, więc każda różnica wymaga wyjaśnienia. Bez kosztów.
- Po kroku 4: testy MP5, które używają tylko `score_trace` (`test_provided_assistant_eval.py`), o ile da się je uruchomić bez kroków MP5.
- Po recenzji, za osobną zgodą: programy na żywo, razem około 20 centów, w tej kolejności: trzy razy samo T1 (około 2 centów), pełny `run_agent.py` (9 pytań, około 4 centów), `compare_supervisor.py` (zespół, około 14 centów). Zespół na końcu, bo jego raport porównuje się z naszym przebiegiem jednego agenta. Czytamy zapisy przebiegów i całe odpowiedzi, nie tylko sumy.
- Po programie na żywo: `git status data/` bez zmian.
- Po przebiegach: analiza „Jeden agent czy zespół?”, wymagana w README, z odpowiedziami na jego cztery pytania. Podstawą są przebiegi zapisane przez kurs, a nasze własne służą do porównania.
- `ask_agent.py` jest nieobowiązkowy, interaktywny i płatny (ułamek centa za pytanie). Plan go nie obejmuje; możesz go uruchomić samodzielnie.

## Znane ograniczenia, których nie naprawiamy

- T1 („Czy Kovalo może rozwiązać umowę?”) nie wyszło poprawnie w żadnym z sześciu przebiegów kursu. Właściwa naprawa to osobne narzędzie, które samo pobiera trzy miesiące i porównuje je z progiem 94%, ale specyfikacja wymaga dokładnie sześciu narzędzi.
- Uzasadnienia sprawdzenia polityki powtarzają podany rabat, więc zmyślony rabat miałby pokrycie w źródle. To wyjątek opisany przez kurs.
- `tool_coverage` liczy zdarzenie ze statusem `ok`, nawet jeśli sam wynik mówi `invalid_request`. Dotyczy to potrzeb bez miesiąca i dokumentu, np. `check_discount_policy`. Tak wynika ze specyfikacji.
- Bardzo krótka nazwa, np. „a”, pasuje w gotowej funkcji kursu do TransBałtu.

## Decyzje dla użytkownika

1. **Wskazówka w opisie narzędzia OTIF.** W T1 agent pobierał sam wrzesień, choć warunek dotyczy trzech kolejnych miesięcy. Rekomendacja: dopisać do opisu `get_supplier_otif` ogólną radę, np. „Gdy warunek dotyczy kilku kolejnych miesięcy, pobierz cały okres jednym wywołaniem”, bez progu 94%, nazwy dostawcy i konkretnych miesięcy. To pomoc przy zbieraniu danych, a nie gotowa odpowiedź, i nie gwarantuje poprawnego wniosku: zespół w przebiegu kursu miał wszystkie miesiące i też zaczął od „Tak”. W PR-ze napiszemy, że wskazówka powstała po lekturze T1. Alternatywa: neutralny opis i wynik bliższy przebiegowi referencyjnemu. Decyzja (2026-12-27): według rekomendacji.
2. **Dodatkowe próby T1.** Jeden przebieg nie pokaże, czy wskazówka pomaga. Rekomendacja: trzy dodatkowe uruchomienia samego T1 za około 2 centy (szacunek według tokenów T1 z przebiegu kursu), razem z `run_agent.py` około 6 centów. Uruchamiamy je przed pełnym przebiegiem, bo `--only T1` nadpisuje ten sam plik wyników. Alternatywa: tylko pełny przebieg. Decyzja (2026-12-27): według rekomendacji.
3. **Uruchomienie zespołu (`compare_supervisor.py`).** Rekomendacja: nie uruchamiać. Kosztuje około 14 centów i jest opcjonalne, a wymagana jest tylko analiza zapisanych przebiegów. Decyzja (2026-12-27): inaczej niż w rekomendacji, uruchamiamy zespół.

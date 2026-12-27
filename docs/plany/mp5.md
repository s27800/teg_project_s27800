# Plan MP5: serwer MCP i końcowy asystent

Status: zatwierdzony 2026-12-27
Branch: `feat/mp5-mcp-i-asystent`

## Cel

Sześć narzędzi z MP4 będzie dostępnych przez standardowy protokół MCP, więc skorzysta z nich nasz asystent i każdy inny klient, np. MCP Inspector. Końcowy asystent to graf rozmowy z MP3 z jednym podmienionym węzłem: na pytania o dokumenty i dane firmy odpowiada agent z MP4 przez MCP. Polityka rabatowa i akceptacje zostają bez zmian. Z MP2 korzysta wyszukiwanie, z MP4 także ocena przebiegu.

## Kroki

| Krok | Plik | Zależy od | Podejście (komponenty, decyzje) | Ryzyko |
|---|---|---|---|---|
| 1 | `step1_build_server.py` | MP4 kroki 1-3 | `FastMCP("kovalo")` i sześć cienkich nakładek zwracających rekordy MP4 z adnotacją typu. Opisy narzędzi pobrane z `build_tools` z MP4 i przekazane jako `description`, a nie przepisane: jest jedno źródło, a porównanie z MP4 pokazuje wpływ samego MCP. Dokument wyszukiwany w słowniku po dokładnym `doc_id`, bez składania ścieżki z tego, co podał klient. | Na stdout może trafić tylko protokół. Test prawdziwego serwera czyta stdout w kodowaniu systemu, więc w opisach nie może być znaków, których cp1252 nie odczyta (np. „Ł” i zamykającego cudzysłowu). Obecne opisy z MP4 i schematy rekordów to spełniają (sprawdzone). |
| 2 | `step2_compare_call.py` | brak; testy wymagają kroku 1 | Funkcja rekurencyjna, bez bibliotek. Najpierw brak lub nadmiar pola, potem `unit`, `type` i `changed`. Typy porównywane ściśle, z osobną obsługą `bool`. | Najwięcej przypadków brzegowych: `True == 1` i `97 == 97.0` w Pythonie to prawda, a tu muszą być różnicą. Granica między `type` a `changed` dla tekstu (np. „97,0” wobec 97) nie jest opisana do końca. |
| 3 | `step3_answer_with_tools.py` | brak; testy wymagają kroku 1 | Agent budowany raz, z narzędzi MCP i promptu z konfiguracji. Nowy budżet w każdej turze. Zapis przebiegu zostaje w `record` także po błędzie i limicie. | Przy limicie odpowiedź może istnieć: wtedy pokazujemy ją, ale status to `error`. |
| 4 | `step4_build_assistant.py` | 3, MP3 krok 4 | `assistant_config`, `build_copilot_graph` i `replace_node` na węźle `answer_documents`. Ten sam checkpointer. Bez dodatkowego routera. | Sam krok jest krótki, ale łączy wszystkie etapy. Prompt MP5 zmienia odczyt wiadomości, na którym opierają się zabezpieczenia z MP3 (zob. niżej). |

Kolejność: 1, 2, 3, 4. Kroki 2 i 3 nie zależą od siebie, ale testy obu łączą się z serwerem z kroku 1.

Po każdym kroku: testy, Twój przegląd i osobny commit.

## Ryzyko wykryte przy planowaniu: „Prześlij to.” na starym wniosku

Prompt MP5 (PINNED) każe odczytywać „prześlij to” jako zmianę wniosku. Gdy w rozmowie jest już inny wniosek, zmiana trafia do niego i dziedziczy jego wyjątki. Sprawdzone bez LLM-a, na obecnym kodzie MP3:

1. Zatwierdzona wyprzedaż jogurtu dla Żabki.
2. Pytanie, kto zatwierdza 18% na chipsy dla Lidla przy marży 7%. Odpowiedź: Dyrektor handlowy i CFO.
3. „Prześlij to.” odczytane jako zmiana: wniosek zachowuje wyprzedaż i wystarcza zgoda Regionalnego kierownika sprzedaży. Odczytane jako nowy wniosek: poprawnie Dyrektor handlowy i CFO.

Rozmowy wzorcowe kursu tego nie obejmują: w C2 „Prześlij to.” pada, gdy nie ma jeszcze żadnego wniosku. Zabezpieczenie dodane w MP3 też nie, bo dotyczy tylko niezapisanego nowego wniosku. Jak często myli się prawdziwy model, pokaże próba na żywo (decyzja 1).

Wynik próby (2026-12-27, 6 rozmów, model `gpt-5.4-mini`): we wszystkich model uznał inne zamówienie za zmianę starego wniosku. W 4 rozmowach zatwierdził je za niski szczebel, w jednej we wniosku została fałszywa „oferta konkurencji”, a w jednej program przejął starą marżę bez pytania.

Poprawka w kroku 3 MP3: gdy „zmiana” podaje innego klienta lub produkt, a wyjątek albo marża przeszłyby ze starego wniosku bez wzmianki w wiadomości, program traktuje ją jako nowy wniosek i zapisuje w stanie `request_action="new"` zamiast odczytu LLM-a. Tak samo nowy wniosek definiuje prompt („inne zamówienie, klient lub produkt”). Nowy wniosek nie dziedziczy wyjątków, więc niepotrzebne zadziałanie reguły może podnieść wymagany szczebel, ale go nie obniży, a o niepodaną marżę program zapyta.

## Agenci

| Moment | Agent | Zadanie | W tle? | Na co czeka / kto czeka na wynik | Dlaczego agent |
|---|---|---|---|---|---|
| Po kroku 4, gdy `check.py` przechodzi, przed commitem kroku 4 i płatnymi programami | `recenzent` | Kroki 1-4 względem WYMAGAŃ. Główne zadania: własne pary rekordów dla `compare_call`, odczyt zasobów spoza katalogu, przejścia między ścieżkami rozmowy, po których wniosek ma niewłaściwe zgody lub cudze dane | nie | Czeka na kroki 1-4; commit kroku 4 i programy na żywo czekają na raport | Krok 4 łączy kod z czterech etapów, a w MP3 najgroźniejszy błąd leżał właśnie między turami |
| Tylko jeśli kod zmieni się po tej recenzji | ten sam `recenzent` | Same zmiany | nie | PR czeka na raport | PR ma zawierać sprawdzoną wersję |
| Tylko po dwóch nieudanych próbach naprawy tego samego błędu | `diagnosta` | Przyczyna błędu z dowodem | nie | Praca nad krokiem czeka na diagnozę | Świeże spojrzenie, gdy własne hipotezy zawiodły |

`implementator` nie jest potrzebny: kroki są krótkie, a testy kroków 2 i 3 i tak czekają na krok 1.

## Weryfikacja

- Po każdym kroku: testy kroku, wszystkie ukończone kroki, lint i `check.py`, uruchamiane równolegle.
- Po kroku 1: `show_mcp.py` (bez kosztów) i porównanie nazw, opisów i argumentów z narzędziami MP4.
- Po kroku 2, doraźnie: losowe rekordy z jedną celową zmianą; `compare_call` ma wskazać dokładnie to pole i ten rodzaj różnicy.
- Po kroku 4: `check.py` odtwarza 13 rozmów (5 z MP5 i 8 z MP3) bez LLM-a. Test serwera stdio uruchamiamy też w udawanym kodowaniu CI, żeby nie powtórzyć awarii z MP4.
- Po recenzji, za osobną zgodą, na `gpt-5.4-mini`, razem około 10 centów, w tej kolejności: `run_agent_mcp.py` (9 pytań, około 4 centów), `run_assistant_eval.py` (25 tur, około 4,5 centa), próba „Prześlij to.” (około 1,5 centa). Czytamy całe odpowiedzi i zapisy, nie tylko sumy.
- Wynik `run_agent_mcp.py` porównujemy z naszym przebiegiem z MP4. Różnice w pojedynczym przebiegu to głównie zmienność modelu, więc nie przypisujemy ich MCP bez obejrzenia zapisu.
- Po programach na żywo: `git status data/` bez zmian.
- `chat.py`, MCP Inspector i Claude Desktop są nieobowiązkowe i interaktywne. Plan ich nie obejmuje; polecenia podam po ukończeniu etapu.

## Znane ograniczenia, których nie naprawiamy

- Sześć testów czasu życia serwera (awaria, zawieszenie, wymuszone zakończenie) działa tylko w systemach POSIX, więc na Windowsie i w naszym CI są pomijane. Dotyczą gotowego kodu kursu.
- T1 i zmyślona flaga klienta strategicznego z MP4 mogą się powtórzyć: MCP zmienia transport, a nie rozumowanie modelu.
- Poprawka w kroku 3 MP3 nie rozpozna innego zamówienia, gdy w wiadomości albo w zapisanym wniosku brakuje klienta i produktu lub gdy są takie same. Nie zatrzyma też wyjątku, który model sam przepisze do nowej wiadomości, ani przejętego po cichu samego rabatu. Osoba zatwierdzająca widzi wtedy na pauzie pełne warunki, razem z wyjątkiem.
- Wniosek uznany za nowy traci też klienta, produkt i rabat, których wiadomość nie powtórzyła. Bez rabatu nie zostanie zapisany: program poprosi o podanie całości, a potem może jeszcze zapytać, czy to nowy wniosek. Poprawka samego klienta wymaga więc podania klienta razem z rabatem; odpowiedź „zmiana” nie wystarczy.
- Zgodność z kroku 2 sprawdza połączenie, a nie poprawność biznesową.
- Akceptacje pozostają symulacją: asystent nie sprawdza, kto odpowiada.

## Decyzje dla użytkownika

1. **Próba „Prześlij to.” na żywo.** Rekomendacja: 4 krótkie rozmowy (12 wiadomości, około 1,5 centa) po ocenie całego asystenta. Jeśli błąd wystąpi, zaproponuję poprawkę w kroku 3 MP3 (dopytanie, którego rabatu dotyczy wiadomość) i poproszę o osobną zgodę. Alternatywa: tylko opisać ryzyko w PR-ze. Decyzja (2026-12-27): według rekomendacji. Po próbie, rozszerzonej do 6 rozmów, zamiast dopytania wybrano nowy wniosek: przy tak częstym odczycie pytanie padałoby niemal za każdym razem (zgoda 2026-12-27).
2. **Opisy narzędzi.** Rekomendacja: te same co w MP4, pobrane z jego kodu, razem ze wskazówką o OTIF. Alternatywa: osobne opisy w kroku 1, które można zmieniać niezależnie, ale porównanie z MP4 mierzyłoby wtedy dwie zmiany naraz. Decyzja (2026-12-27): według rekomendacji.

# Plan MP2: odpowiedzi oparte na źródłach

Status: zatwierdzony 2026-12-26
Branch: `feat/mp2-odpowiedzi-ze-zrodlami`

## Cel

Odpowiedzi LLM-a z odwołaniami do dokumentów Kovalo oraz ich ocena na czterech poziomach: wyszukiwanie, dowody, odpowiedź, odwołania. Z MP1 korzystamy z wczytywania dokumentów, embeddingów, wyszukiwania i połączenia z LLM-em. Krok 1 jest potem importowany przez programy w MP3-MP5, a krok 2 przez graf rozmowy w MP3. Kroki 3 i 4 służą tylko ocenie w MP2.

## Kroki

| Krok | Plik | Zależy od | Podejście (komponenty, decyzje) | Ryzyko |
|---|---|---|---|---|
| 1 | `step1_build_contextual_chunks.py` | MP1 krok 1 (dokumenty w testach) | `MarkdownHeaderTextSplitter` (`#`, `##`, `strip_headers=False`), potem `RecursiveCharacterTextSplitter` z trzema ustawieniami z konfiguracji. Prefiks `<title> > <section>` dodawany po podziale, z `metadata["title"]`, a nie z nagłówka `#`. Metadane: pola dokumentu, `section`, `chunk_id`; bez technicznych `h1` i `h2`. Numeracja osobna dla każdego dokumentu. | Różnica jednego znaku oznacza chunk spoza cache kursu. FAQ-501 nie ma nagłówków `##`, więc wszystkie jego chunki mają `section=""`. |
| 2 | `step2_answer_question.py` | MP1 krok 5; w użyciu od 1 | `search`, `build_prompt`, `llm.with_structured_output(Answer)`. Odwołanie jest skracane do id tylko wtedy, gdy całe pasuje do dozwolonej formy (`fullmatch`); inne zostaje i dalej jest nieprawidłowe. Wyjątek modelu lub brak obiektu `Answer`: `output=None` i jednowierszowy, skrócony komunikat z typem błędu. Wyjątki z wyszukiwania nie są przechwytywane, bo to nie błąd modelu, a MP3 obsługuje je osobno. | Zbyt luźny wzorzec „naprawiłby” zmyślone id (`CON-1019` na `CON-101`) i zawyżył ocenę odwołań. |
| 3 | `step3_score_record.py` | brak w kodzie; ocenia rekordy z 2 | Normalizacja obu tekstów (`casefold`, białe znaki do jednej spacji) i `re.escape` z asercjami z README: granica słowa, cyfra z `.` lub `,`, a dla wariantów zaczynających się lub kończących cyfrą także cyfra ze spacją. Teksty kontekstu łączone separatorem, który nie jest białym znakiem, żeby fraza nie powstała na styku dwóch chunków. Odmowa przy pytaniu z odpowiedzią w korpusie, ale bez fraz dowodowych we wzorcu: `refusal=None`, bo nie ma czego sprawdzić (w pytaniach kursu nie występuje). | Najwięcej przypadków brzegowych w etapie: liczby, `None` a `0.0`, odmowa a błąd. |
| 4 | `step4_judge_record.py` | 2 (skracanie komunikatu błędu); ocenia rekordy z 2 | `llm.with_structured_output(Verdict)`, prompt po polsku w pliku kroku (rubryka: decyzja 1). Kontekst z rekordu, razem z `doc_id`. Odmowy i błędy bez wywołania LLM-a. Obsługa błędów jak w kroku 2. | Testy sprawdzają tylko, co prompt zawiera, a nie czy sędzia ocenia trafnie. |

Kolejność: 1, 2, 3, 4. W kodzie tylko krok 4 korzysta z wcześniejszego (funkcja `short_error` z kroku 2), a `check.py` sprawdza je po kolei i zatrzymuje się na pierwszym nienapisanym.

Po każdym kroku: testy, Twój przegląd i osobny commit.

## Agenci

| Moment | Agent | Zadanie | W tle? | Na co czeka / kto czeka na wynik | Dlaczego agent |
|---|---|---|---|---|---|
| Po kroku 4, gdy `check.py` przechodzi, przed programem na żywo i PR-em | `recenzent` | Przegląd czterech plików względem WYMAGAŃ; szczególnie normalizacja odwołań (2), dopasowanie liczb i wartości `None` (3), rubryka sędziego (4), kod dopasowany do testów | nie | Czeka na kroki 1-4; `answer_questions.py` i PR czekają na jego raport | Błąd w ocenianiu daje wiarygodnie wyglądające, ale fałszywe wyniki. Przegląd przed płatnym przebiegiem oszczędza jego powtarzania |
| Tylko po dwóch nieudanych próbach naprawy tego samego błędu | `diagnosta` | Przyczyna błędu z dowodem | nie | Praca nad krokiem czeka na diagnozę | Świeże spojrzenie, gdy własne hipotezy zawiodły |

`implementator` nie jest potrzebny. Kroki dałoby się pisać równolegle, ale każdy jest krótki, więc przygotowanie worktree i przenoszenie plików zajęłoby więcej niż samo pisanie. Kroki powstają w głównej sesji.

## Weryfikacja

- Po każdym kroku: testy kroku, wszystkie ukończone kroki, lint i `check.py`.
- Po kroku 3: przypadki brzegowe spoza testów, sprawdzone doraźnie: `1,9%`, `500 000` przed `,50`, twarda spacja w liczbie, fraza na styku chunków.
- Po kroku 4: wyniki `check.py` porównane z przebiegiem referencyjnym. Powinny być identyczne: 87 chunków z kontekstem, hit@1 i hit@3 po 9/10, komplet dowodów 8/10 (z MP1: 9/10), średnio 610,4 tokenu (z MP1: 850,3).
- Po kroku 1 i po programach na żywo: `git status data/` bez zmian, czyli nic nie dopisało się do cache kursu.
- Po recenzji, za osobną zgodą: `answer_questions.py`, 12 odpowiedzi i do 10 ocen sędziego, około 2 centów. Wynik może się nieco różnić od referencyjnego (8/10 odpowiedzi, 2/2 trafne odmowy, odmowy przy M03 i M10). Odpowiedzi i uzasadnienia sędziego czytamy, nie tylko sumy.
- Razem z nim, za tą samą zgodą: około 5 ocen celowo błędnych odpowiedzi (decyzja 2), poniżej 1 centa. Sędzia powinien odrzucić każdą z nich.
- `ask.py` jest nieobowiązkowy i płatny (ułamek centa), plan go nie obejmuje.

## Znane ograniczenia, których nie naprawiamy

- M03 („SUP-114”) nie znajduje właściwej umowy, a M10 właściwej sekcji. Tak samo jest w rozwiązaniu wzorcowym; wyszukiwanie i `top_k` są ustalone przez kurs.
- Pokrycie faktów nie rozumie przeczeń ani odmiany. Test kursu wprost tego oczekuje, a przeczenia ma wychwycić sędzia.

## Decyzje dla użytkownika

1. **Rubryka sędziego.** Rekomendacja: `correct` wymaga wszystkich faktów z odpowiedzi wzorcowej potrzebnych do odpowiedzi na pytanie i braku sprzeczności z nią; dodatkowe szczegóły nie obniżają oceny. `grounded` wymaga poparcia każdego twierdzenia kontekstem, a wzorzec nie liczy się jako źródło. Alternatywa: surowsza `correct`, która wymaga każdego szczegółu wzorca; odrzucałaby jednak dobre odpowiedzi, np. M02 bez podanego wyniku 94,6%. Decyzja (2026-12-26): według rekomendacji.
2. **Sprawdzenie samego sędziego.** Czy oprócz `answer_questions.py` uruchomić około 5 ocen celowo błędnych odpowiedzi (np. „nie CFO”, zła liczba, fakt spoza kontekstu)? Rekomendacja: tak, poniżej 1 centa. Testy tego nie sprawdzają, a w przebiegu referencyjnym sędzia zaakceptował wszystkie odpowiedzi, więc nie wiadomo, czy wykrywa błędy. Skrypt byłby tymczasowy, poza repo. Alternatywa: ocenić sędziego tylko na podstawie zwykłego przebiegu. Decyzja (2026-12-26): tak, po osobnej zgodzie na koszt przed uruchomieniem.
3. **DeepEval.** Czy uruchamiać opcjonalne `compare_with_deepeval.py`? Rekomendacja: nie. Wymaga doinstalowania dodatku i kosztuje około 5 centów, a do testu Edux wystarczy zapisane porównanie w README. Alternatywa: uruchomić po `answer_questions.py`. Decyzja (2026-12-26): nie uruchamiamy.

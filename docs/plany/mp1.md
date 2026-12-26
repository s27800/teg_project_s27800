# Plan MP1: fundament wiedzy

Status: zatwierdzony 2026-12-26
Branch: `feat/mp1-fundament-wiedzy`

## Cel

Wyszukiwanie semantyczne w 18 dokumentach Kovalo, miesięczne oszacowanie kosztu asystenta i sprawdzone połączenie z LLM-em. To pierwszy etap, więc nie korzysta z wcześniejszych. Kroki 1, 4, 5 i 6 są importowane przez programy w MP2-MP4, a krok 6 także w MP5, dlatego błąd w nich przeniósłby się dalej.

## Kroki

| Krok | Plik | Zależy od | Podejście (komponenty, decyzje) | Ryzyko |
|---|---|---|---|---|
| 1 | `step1_load_documents.py` | brak | `DirectoryLoader` (`*.md`) z `TextLoader` w UTF-8 i `load_catalog`. Metadane budowane od nowa: pola z `corpus.required_metadata` i `source` jako sama nazwa pliku. Brak wiersza lub puste pole: `ValueError` z nazwą pliku. Na końcu sortowanie po `doc_id`. | `TextLoader` wpisuje do `source` pełną ścieżkę, trzeba ją zastąpić. |
| 2 | `step2_count_tokens.py` | brak | `tiktoken` z kodowaniem z konfiguracji, koszt według `cost.reference_model`, bez zaokrągleń. Tekst w rodzaju `<\|endoftext\|>` liczony jak zwykły (`disallowed_special=()`), bo domyślnie `tiktoken` zgłasza na nim błąd. | Pomylenie `cost.reference_model` z `llm.model`. |
| 3 | `step3_chunk_documents.py` | 1 (testy używają prawdziwych dokumentów) | `RecursiveCharacterTextSplitter` z trzema ustawieniami z konfiguracji i `split_documents`. Osobny licznik chunków dla każdego `doc_id`. | Różnica jednego znaku oznacza chunk spoza cache kursu. |
| 4 | `step4_build_embeddings.py` | brak w kodzie; w użyciu od 3 | `CacheBackedEmbeddings.from_bytes_store` na `LocalFileStore`, `namespace` = nazwa modelu, `key_encoder="sha256"`, `query_embedding_cache=True`, `batch_size` z `embeddings.batch_size`. `OpenAIEmbeddings` powstaje tylko wtedy, gdy nie podano `underlying`. | Domyślne opcje biblioteki (`sha1`, brak cache pytań) nie pasują do cache kursu. Gdy klucz jest ustawiony, tekst spoza cache oznacza płatne wywołanie i zapis w `data/`. |
| 5 | `step5_search.py` | brak w kodzie; w użyciu od 3 i 4 | `InMemoryVectorStore` z `ids` = `chunk_id`, `similarity_search_with_score` z filtrem po `doc_type`, kosinus w NumPy zwracany jako `float`. | Wektor zerowy musi dać `ValueError`, a nie `nan`. |
| 6 | `step6_connect_llm.py` | brak | `init_chat_model` dla trzech dostawców; OpenRouter jako `openai` z własnym `base_url`. Pusty klucz traktowany jak brak klucza, bo `.env.example` ma puste wartości. Brak `usage_metadata`: `ValueError`. | Klucz OpenRoutera pomylony z kluczem OpenAI. |

Kolejność: 1, 2, 3, 4, 5, 6. Kroki 2, 4, 5 i 6 dałoby się pisać niezależnie, ale `check.py` sprawdza je po kolei i zatrzymuje się na pierwszym nienapisanym.

Po każdym kroku: testy, Twój przegląd i osobny commit.

## Agenci

| Moment | Agent | Zadanie | W tle? | Na co czeka / kto czeka na wynik | Dlaczego agent |
|---|---|---|---|---|---|
| Po kroku 6, gdy `check.py` przechodzi, przed PR-em | `recenzent` | Przegląd wszystkich sześciu plików względem WYMAGAŃ; szczególnie kroki 1, 4, 5 i 6, wartości wpisane na sztywno, obsługa błędów | nie | Czeka na kroki 1-6; PR czeka na jego raport | Niezależne spojrzenie na kod, na którym opierają się kolejne etapy |
| Tylko po dwóch nieudanych próbach naprawy tego samego błędu | `diagnosta` | Przyczyna błędu z dowodem | nie | Praca nad krokiem czeka na diagnozę | Świeże spojrzenie, gdy własne hipotezy zawiodły |

`implementator` nie jest potrzebny. Każdy krok to kilka do kilkunastu wierszy, więc przygotowanie worktree, przenoszenie plików i ponowne testy zajęłyby więcej niż samo pisanie. Kroki powstają w głównej sesji.

## Weryfikacja

- Po każdym kroku: testy kroku, wszystkie ukończone kroki, lint i `check.py`.
- Po kroku 5: wyniki `check.py` porównane z przebiegiem referencyjnym w README. Powinny być identyczne: 18 dokumentów, 8762 tokeny, 47 chunków, hit@1 i hit@3 po 0,9, koszt 17,78 USD i 69,86 USD.
- Po krokach 4 i 5 oraz po programie na żywo: `git status data/` bez zmian, czyli nic nie dopisało się do cache kursu.
- Po kroku 6, za osobną zgodą: `first_llm_call.py`, jedno wywołanie, znacznie poniżej 1 centa. Ocena odpowiedzi względem POL-001: rabat 15% zatwierdza dyrektor handlowy.
- `try_search.py` jest nieobowiązkowy i płatny (ułamek centa), plan go nie obejmuje.

## Problemy z konfiguracją wykryte przy planowaniu

| Problem | Skutek | Rozwiązanie |
|---|---|---|
| VS Code działa ze starą kopią PATH: `uv`, `uvx` i `gh` są zainstalowane i wpisane do PATH w rejestrze, ale sesja ich nie widzi | Nie działają `--lint`, lint po edycji kroku, `uv run ...` ani `gh` | Zamknąć wszystkie okna VS Code i otworzyć je ponownie przed krokiem 1 |
| W `.claude/settings.json` część zgód dotyczy tylko Basha (`check.py`, `run_pipeline.py`, `git switch`, `git add`, odczyt PR-ów), a główną powłoką jest PowerShell. Brakuje też `uv run pytest .claude/hooks` i `git pull --ff-only` | Możliwe zbędne pytania o zgodę; wniosek z lektury pliku, nie z zaobserwowanej blokady | Decyzja 2 |
| Strażnik blokuje polecenie, gdy `.env` jest tylko tekstem, np. fragmentem wzorca `grep` kończącym argument | Fałszywy alarm, polecenie trzeba napisać inaczej | Decyzja 2; ochrona samego pliku ma zostać bez zmian |

Sprawdzone i sprawne: testy strażnika (118 przeszło), lint, `uv.lock`, logowanie `gh` i CI pierwszego PR-a. Lint, `uv` i `gh` sprawdzono z PATH uzupełnionym na czas polecenia. Oba tokenizery działają. Testy MP1 zatrzymują się na nienapisanych krokach, zgodnie z oczekiwaniem.

## Decyzje dla użytkownika

1. **LLM i klucz.** Czy zostajemy przy `openai` / `gpt-5.4-mini` i czy `OPENAI_API_KEY` jest już w `.env`? Rekomendacja: tak, to model referencyjny kursu. Klucz jest potrzebny dopiero do `first_llm_call.py`. Decyzja (2026-12-26): zostaje `openai` / `gpt-5.4-mini`; klucza jeszcze nie ma, użytkownik doda go przed `first_llm_call.py`.
2. **Poprawki uprawnień.** Kiedy uzupełnić `.claude/settings.json`? Rekomendacja: zbierać problemy podczas MP1 i poprawić je razem na osobnym branchu `chore/...` po tym etapie. Alternatywa: poprawić teraz, przed krokiem 1. Decyzja (2026-12-26): według rekomendacji, osobny branch po MP1.

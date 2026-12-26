---
name: uruchom-live
description: Uruchamia program na żywo, który wywołuje płatne API LLM (np. first_llm_call.py, answer_questions.py, run_dialogues.py, run_agent.py, run_assistant_eval.py), po podaniu kosztu i za zgodą użytkownika. Używaj zawsze, gdy trzeba uruchomić taki program.
argument-hint: "[nazwa programu]"
---

Program: $ARGUMENTS

1. Najpierw darmowa weryfikacja: `check.py` tego miniprojektu musi przechodzić. Nie płacimy za znane błędy.
2. Sprawdź w README miniprojektu koszt i liczbę wywołań, a w `config.yaml` sekcję `llm`. Podaj użytkownikowi program, model i koszt. Hook dodatkowo poprosi o potwierdzenie.
3. Uruchom raz. Programy rozmowy (`chat.py`, `ask.py`, `ask_agent.py`) są interaktywne, więc podaj użytkownikowi polecenie do jego terminala.
4. Porównaj wynik z przebiegiem referencyjnym w README i wyjaśnij istotne różnice. Odpowiedzi LLM-a mogą się różnić między przebiegami.
5. Błąd braku klucza: poproś użytkownika o uzupełnienie `.env`. Nie czytaj tego pliku. Każde ponowne uruchomienie wymaga nowej zgody.

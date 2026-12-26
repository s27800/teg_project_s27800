---
paths:
  - "mini_project_*/src/step*.py"
---

# Pliki step

- Specyfikacją jest docstring pliku (CEL, WYNIK, WYMAGANIA, ZALECANE NARZĘDZIA). Nie zmieniaj go ani sygnatur funkcji publicznych.
- Najpierw sięgnij po gotowy komponent LangChain lub LangGraph wskazany w „ZALECANE NARZĘDZIA” i w „Przyborniku” README, dopiero potem pisz własny kod.
- Między krokami przekazuj obiekty `Document`, a nie własne struktury.
- Ustawienia, ścieżki i prompty bierz z `config`. Nie wpisuj w kod wartości z `config.yaml` ani oczekiwanych wyników z testów.
- Każde otwarcie pliku ma `encoding="utf-8"`: domyślne kodowanie na Windowsie psuje polskie znaki.
- Błędy zgłaszaj typem podanym w WYMAGANIACH, z komunikatem po polsku nazywającym winny plik lub ustawienie.
- W MP5 stdout serwera należy do protokołu MCP. Nie używaj tam `print`.
- API bibliotek sprawdzaj w wersji zainstalowanej w `.venv`, nie z pamięci.
- Pomocnicze funkcje zaczynaj od `_`. Komentarz pisz tylko tam, gdzie kod nie tłumaczy powodu.
- Usuń nieużywane importy szkieletu, gdy krok jest gotowy.

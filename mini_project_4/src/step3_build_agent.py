"""KROK 3: Narzędzia, z których może korzystać model, i agent, który z nich korzysta

CEL
    Zamień kroki 1–2 w narzędzia i przekaż je jednemu agentowi. Dla modelu narzędzie TO jego
    nazwa, opis i schemat argumentów: tylko to widzi, gdy decyduje, co wywołać i z jakimi
    argumentami. Potem zbuduj agenta: pętlę, w której model wywołuje narzędzia, czyta ich
    wyniki i wywołuje kolejne, aż odpowie. Model wybiera wywołania, ale każda liczba nadal
    pochodzi z twojego deterministycznego kodu.

WYNIK
        tools = build_tools(deps)
        [t.name for t in tools]
        -> ['search_documents', 'get_supplier_otif', 'get_invoice_value', 'get_contract_terms',
            'calculate_otif_penalty', 'check_discount_policy']          (w dowolnej kolejności)
        tools[1].invoke({"supplier": "SUP-114", "from_month": "2026-07", "to_month": "2026-07"})
        -> {'status': 'ok', 'supplier_id': 'SUP-114', ..., 'observations': [{'month': '2026-07', 'otif_pct': 94.6}], ...}

        agent = build_agent(deps)
        run_question(agent, "Ile wynosi kara, którą Mleczna Dolina jest winna Kovalo za lipiec 2026 r.? "
                            "Podaj kwotę w PLN.", budget)  (gotowa funkcja)
        -> Trace(status='answered', answer='Kara wynosi **7296,00 PLN**. ...', events=[get_contract_terms ..., ...])

WYMAGANIA (sprawdzają je testy)
    build_tools(deps) zwraca dokładnie sześć powyższych narzędzi (helpers.agent_trace.ALLOWED_TOOLS)
    i nic więcej: żadnego, które zatwierdza, zapisuje albo coś obiecuje.
    - Każde narzędzie wywołuje twoją funkcję z kroku 1–2 z zależnością, której ona potrzebuje
      (deps.data, deps.store, deps.config), i zwraca jej rekord jako słownik możliwy do zapisania w formacie JSON
      (record.model_dump(mode="json")). Zależności nigdy nie są argumentami, które wypełnia model.
    - Każde narzędzie ma opis (ang. docstring), który mówi, co zwraca, i podaje format każdego
      argumentu (identyfikator lub nazwa, miesiące YYYY-MM, grosze). Model nie widzi nic więcej.
    - Nazwy argumentów: search_documents(question); get_supplier_otif(supplier, from_month,
      to_month); get_invoice_value(supplier, month); get_contract_terms(supplier);
      calculate_otif_penalty(otif_pct, target_pct, rate_per_full_point_pct, cap_pct,
      invoice_grosze); check_discount_policy(discount_pct, margin_after_pct, clearance,
      strategic_account, competitor_offer, contractual_volume_rebate), z wartościami
      domyślnymi z kroku 2.
    - search_documents używa k = wartość "retrieval.top_k" z konfiguracji.
    build_agent(deps) zwraca skompilowanego agenta (create_agent z LangChaina) z deps.llm,
    build_tools(deps), promptem systemowym z konfiguracji "prompts.agent_system" i gotową warstwą obsługi błędów:
    middleware=[tool_errors()] (helpers/agent_trace.py): wyjątek wewnątrz wywołania narzędzia
    staje się komunikatem o błędzie, który model może przeczytać, zamiast kończyć przebieg.
    Bez pamięci między pytaniami: run_question daje każdemu pytaniu nowy, pusty stan.

ZALECANE NARZĘDZIA
    langchain_core.tools.tool (dekorator @tool odczytuje nazwę funkcji, docstring i adnotacje
    typów); langchain.agents.create_agent. Przykłady: „Przybornik” w mini_project_4/README.md.

NA KONIEC SPRAWDŹ KOD POLECENIEM
    uv run pytest mini_project_4/tests/test_step3_build_agent.py -v
"""

from langchain_core.tools import BaseTool, tool
from langchain.agents import create_agent

from helpers.agent_trace import AgentDeps, tool_errors
from mini_project_4.src import step1_read_company_data as data_tools
from mini_project_4.src import step2_compute_and_search as compute_tools


def build_tools(deps: AgentDeps) -> list[BaseTool]:
    # Docstringi czyta model: to jedyne, co wie o narzędziu poza nazwą i typami argumentów.
    # `deps` pochodzi z domknięcia, więc model nie może go wybrać ani podać.

    @tool
    def search_documents(question: str) -> dict:
        """Szuka w dokumentach Kovalo (umowy, polityki, notatki ze spotkań, raporty) i zwraca kilka
        najbliższych fragmentów: doc_id, chunk_id i tekst. To surowe fragmenty, a nie odpowiedź; brak
        informacji we fragmentach nie dowodzi, że nie ma jej w dokumentach.
        question: pełne pytanie lub opis szukanego zapisu, z nazwą firmy, której dotyczy."""
        return compute_tools.search_documents(deps.store, question, deps.config.get("retrieval.top_k")).model_dump(mode="json")

    @tool
    def get_supplier_otif(supplier: str, from_month: str, to_month: str) -> dict:
        """Miesięczny OTIF dostawcy (dostawy na czas i w komplecie, w procentach) za okres od from_month
        do to_month włącznie. Zwraca observations (miesiąc i otif_pct) oraz missing_months, czyli miesiące
        bez danych; complete mówi, czy okres jest pełny.
        Gdy warunek dotyczy kilku kolejnych miesięcy, pobierz cały okres jednym wywołaniem.
        supplier: identyfikator (SUP-NNN) albo nazwa dostawcy.
        from_month, to_month: miesiące w formacie YYYY-MM; dla jednego miesiąca podaj dwa razy ten sam."""
        return data_tools.get_supplier_otif(deps.data, supplier, from_month, to_month).model_dump(mode="json")

    @tool
    def get_invoice_value(supplier: str, month: str) -> dict:
        """Wartość faktur dostawcy dla Kovalo za jeden miesiąc: invoiced_grosze, całkowita liczba groszy
        (100 groszy = 1 PLN). Status no_data oznacza, że za ten miesiąc nie ma faktury.
        supplier: identyfikator (SUP-NNN) albo nazwa dostawcy. month: miesiąc w formacie YYYY-MM."""
        return data_tools.get_invoice_value(deps.data, supplier, month).model_dump(mode="json")

    @tool
    def get_contract_terms(supplier: str) -> dict:
        """Warunki umowy z dostawcą dotyczące miesięcznego OTIF: cel (otif_target_pct), czy umowa ma klauzulę
        kary (penalty_clause), stawka za pełny punkt (rate_per_full_point_pct), limit kary (cap_pct), sposób
        rozliczenia i dokument źródłowy (source_doc_id). Przy penalty_clause=false kara się nie należy.
        Status not_applicable oznacza, że umowa nie ma warunków miesięcznego OTIF; powód jest w message.
        Innych zapisów umowy szukaj przez search_documents.
        supplier: identyfikator (SUP-NNN) albo nazwa firmy."""
        return data_tools.get_contract_terms(deps.data, supplier).model_dump(mode="json")

    @tool
    def calculate_otif_penalty(otif_pct: float, target_pct: float, rate_per_full_point_pct: float,
                               cap_pct: float, invoice_grosze: int) -> dict:
        """Dokładnie oblicza karę umowną za OTIF z podanych liczb i zwraca wartości pośrednie: niedobór
        (shortfall_points), pełne punkty (full_points), procent kary przed limitem i po nim oraz kwotę
        penalty_grosze w groszach (100 groszy = 1 PLN). Tylko liczy: nie sprawdza, czy kara się należy.
        Użyj go, gdy umowa ma klauzulę kary, z wartościami pobranymi dla tego samego dostawcy i miesiąca.
        otif_pct: OTIF w procentach, z get_supplier_otif.
        target_pct, rate_per_full_point_pct, cap_pct: cel, stawka i limit w procentach, z get_contract_terms.
        invoice_grosze: faktura jako całkowita liczba groszy, z get_invoice_value."""
        return compute_tools.calculate_otif_penalty(otif_pct, target_pct, rate_per_full_point_pct, cap_pct,
                                                    invoice_grosze).model_dump(mode="json")

    @tool
    def check_discount_policy(discount_pct: float, margin_after_pct: float | None = None, clearance: bool = False,
                              strategic_account: bool = False, competitor_offer: bool = False,
                              contractual_volume_rebate: bool = False) -> dict:
        """Sprawdza według polityki rabatowej Kovalo (POL-001), kto musi zatwierdzić rabat dla klienta.
        Zwraca role (approvers) i uzasadnienia (reasons). To tylko informacja: niczego nie zatwierdza ani nie
        przesyła. partial=true oznacza, że nie podano marży, więc minimalnej marży nie sprawdzono.
        discount_pct: rabat w procentach (0-100).
        margin_after_pct: marża PO rabacie w procentach; pomiń, jeśli jej nie podano, i nie zgaduj.
        Pozostałe argumenty ustaw na true tylko wtedy, gdy wynika to z pytania: clearance (wyprzedaż końcówek),
        strategic_account (tylko gdy użytkownik wprost nazwał klienta strategicznym; znana nazwa sieci nie
        wystarczy), competitor_offer (udokumentowana oferta konkurencji), contractual_volume_rebate (rabat
        wolumenowy zapisany w umowie z klientem)."""
        return compute_tools.check_discount_policy(
            deps.config, discount_pct, margin_after_pct, clearance, strategic_account, competitor_offer,
            contractual_volume_rebate).model_dump(mode="json")

    return [search_documents, get_supplier_otif, get_invoice_value, get_contract_terms, calculate_otif_penalty,
            check_discount_policy]


def build_agent(deps: AgentDeps):
    return create_agent(deps.llm, build_tools(deps), system_prompt=deps.config.get("prompts.agent_system"),
                        middleware=[tool_errors()])

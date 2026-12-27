"""KROK 1: Narzędzia Kovalo udostępnione przez jeden standardowy interfejs: serwer MCP

CEL
    Udostępnij sześć narzędzi tylko do odczytu z Miniprojektu 4 przez serwer MCP. Wtedy każdy
    klient MCP (nasz asystent, MCP Inspector, Claude Desktop) korzysta z tej samej implementacji.
    Logika biznesowa zostaje w funkcjach Miniprojektu 4: każde narzędzie jest tu tylko CIENKĄ
    nakładką, która zwraca rekord z Miniprojektu 4. Dodaj też dwa pozostałe elementy MCP:
    zasoby (ang. resources), czyli dokumenty odczytywane przez klienta na podstawie URI,
    oraz szablon wiadomości do wielokrotnego użycia (ang. prompt).

WYNIK
    build_server(deps) zwraca serwer FastMCP. Przez dowolnego klienta MCP:

        list_tools()   -> search_documents, get_supplier_otif, get_invoice_value, get_contract_terms,
                          calculate_otif_penalty, check_discount_policy, każde z inputSchema
                          ORAZ outputSchema (z typu rekordu), readOnlyHint=True
        call_tool("get_supplier_otif", {"supplier": "SUP-114", "from_month": "2026-08", "to_month": "2026-10"})
                       -> structuredContent = OtifResult(..., missing_months=['2026-10']) jako JSON
        read_resource("kovalo://documents/CON-103")  -> tekst dokumentu CON-103
        read_resource("kovalo://policy/course-v1")   -> kursowa interpretacja polityki rabatowej (YAML)
        get_prompt("supplier_review", {"supplier": "Mleczna Dolina"}) -> jedna wiadomość użytkownika

WYMAGANIA (sprawdzają je testy)
    - FastMCP("kovalo"). Sześć narzędzi ma dokładnie te nazwy i argumenty co w Miniprojekcie 4
      (zob. mini_project_4/src/step3_build_agent.py). Każde jest oznaczone jako tylko do odczytu
      (annotations={"readOnlyHint": True}) i ma docstring, z którego model może skorzystać.
    - Każde narzędzie zwraca REKORD z twoich funkcji Miniprojektu 4, z klasą rekordu jako adnotacją
      typu zwracanego (np. -> OtifResult). Dzięki temu FastMCP publikuje outputSchema i wysyła
      structuredContent. Nie zwracaj zwykłego słownika dict zamiast rekordu. Zależności pochodzą z `deps` (domknięcie), nigdy
      z argumentów narzędzia. search_documents używa k = wartość "retrieval.top_k" z konfiguracji.
    - Szablon zasobu "kovalo://documents/{doc_id}": tekst dokumentu wyszukanego po DOKŁADNYM
      doc_id w katalogu korpusu (config "paths.corpus_catalog"). Wszystko inne (nieznany
      identyfikator, "CON-10[3]", "../x", "CON-101_x.md") zgłasza ValueError: nigdy wzorzec pliku
      ani ścieżka.
    - Zasób "kovalo://policy/course-v1": yaml.safe_dump z sekcji "policy" konfiguracji.
    - Prompt supplier_review(supplier): jedna wiadomość użytkownika z prośbą o warunki umowy tego
      dostawcy, jego ostatni OTIF i ewentualną należną karę umowną, ze źródłem każdej liczby.
    - Nic nie trafia na stdout: przy stdio stdout przenosi wyłącznie komunikaty protokołu.

ZALECANE NARZĘDZIA
    mcp.server.fastmcp.FastMCP (@server.tool, @server.resource, @server.prompt);
    helpers.catalog.load_catalog. Przykłady: „Przybornik” w mini_project_5/README.md.

NA KONIEC SPRAWDŹ KOD POLECENIEM
    uv run pytest mini_project_5/tests/test_step1_build_server.py -v
"""

import yaml
from mcp.server.fastmcp import FastMCP

from helpers.agent_trace import AgentDeps
from helpers.catalog import load_catalog
from helpers.company import (ContractTermsResult, InvoiceResult, OtifResult, PenaltyCalculation, PolicyCheck,
                             SearchResult)
from mini_project_4.src import step1_read_company_data as data_tools
from mini_project_4.src import step2_compute_and_search as compute_tools
from mini_project_4.src.step3_build_agent import build_tools


def build_server(deps: AgentDeps) -> FastMCP:
    config = deps.config
    server = FastMCP("kovalo")
    # Opisy dla modelu mają jedno źródło: narzędzia agenta z Miniprojektu 4.
    descriptions = {tool.name: tool.description for tool in build_tools(deps)}
    # Tylko te pliki da się odczytać; identyfikator od klienta nigdy nie staje się częścią ścieżki.
    documents = {row["doc_id"]: config.path("paths.corpus_dir") / file
                 for file, row in load_catalog(config.path("paths.corpus_catalog")).items()}

    def read_only_tool(function):
        return server.tool(description=descriptions[function.__name__], annotations={"readOnlyHint": True})(function)

    @read_only_tool
    def search_documents(question: str) -> SearchResult:
        return compute_tools.search_documents(deps.store, question, config.get("retrieval.top_k"))

    @read_only_tool
    def get_supplier_otif(supplier: str, from_month: str, to_month: str) -> OtifResult:
        return data_tools.get_supplier_otif(deps.data, supplier, from_month, to_month)

    @read_only_tool
    def get_invoice_value(supplier: str, month: str) -> InvoiceResult:
        return data_tools.get_invoice_value(deps.data, supplier, month)

    @read_only_tool
    def get_contract_terms(supplier: str) -> ContractTermsResult:
        return data_tools.get_contract_terms(deps.data, supplier)

    @read_only_tool
    def calculate_otif_penalty(otif_pct: float, target_pct: float, rate_per_full_point_pct: float,
                               cap_pct: float, invoice_grosze: int) -> PenaltyCalculation:
        return compute_tools.calculate_otif_penalty(otif_pct, target_pct, rate_per_full_point_pct, cap_pct,
                                                    invoice_grosze)

    @read_only_tool
    def check_discount_policy(discount_pct: float, margin_after_pct: float | None = None, clearance: bool = False,
                              strategic_account: bool = False, competitor_offer: bool = False,
                              contractual_volume_rebate: bool = False) -> PolicyCheck:
        return compute_tools.check_discount_policy(config, discount_pct, margin_after_pct, clearance,
                                                   strategic_account, competitor_offer, contractual_volume_rebate)

    @server.resource("kovalo://documents/{doc_id}")
    def document(doc_id: str) -> str:
        """Pełny tekst dokumentu Kovalo o podanym identyfikatorze, np. CON-103."""
        if doc_id not in documents:
            raise ValueError(f"nieznany dokument {doc_id!r}: podaj dokładny identyfikator z katalogu")
        return documents[doc_id].read_text(encoding="utf-8")

    @server.resource("kovalo://policy/course-v1")
    def discount_policy() -> str:
        """Kursowa interpretacja polityki rabatowej (YAML)."""
        return yaml.safe_dump(config.get("policy"), allow_unicode=True, sort_keys=False)

    @server.prompt()
    def supplier_review(supplier: str) -> str:
        """Przegląd dostawcy: warunki umowy, ostatni OTIF i ewentualna kara umowna."""
        return (f"Przygotuj przegląd dostawcy {supplier}. Podaj warunki jego umowy, ostatni dostępny miesięczny OTIF "
                "i karę umowną za ten miesiąc, jeśli się należy. Przy każdej liczbie wskaż źródło: dokument albo dane "
                "firmy. Jeśli czegoś brakuje, napisz to wprost.")

    return server

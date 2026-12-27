"""KROK 3: Graf rozmowy (punkt kontrolny 3a: kierowanie, stan, odpowiedzi)

CEL
    Połącz swoje kroki w przepływ pracy (ang. workflow) w LangGraph, który prowadzi rozmowę. Każda wiadomość
    użytkownika przechodzi przez jeden węzeł „understand”, a potem krawędź warunkowa
    kieruje ją dalej: pytania o dokumenty do answer_question z Miniprojektu 2, pytania
    o politykę do twojego silnika reguł (tylko do odczytu: wyjaśnia, nigdy nie
    rozpoczyna akceptacji), wnioski o akceptację do stanu wniosku, a wszystko inne do
    krótkiej odpowiedzi. Mechanizm zapisu stanu (ang. checkpointer) przechowuje każdą rozmowę
    jako osobny wątek (ang. thread).

WYNIK
    conversation_nodes(deps) zwraca twoje funkcje węzłów jako słownik {nazwa: funkcja},
    żeby krok 4 mógł ich użyć ponownie. build_conversation_graph(deps, checkpointer)
    łączy je i zwraca skompilowany graf:

        graph = build_conversation_graph(deps, new_checkpointer())
        cfg = {"configurable": {"thread_id": "manager-1"}}
        graph.invoke({"messages": [HumanMessage("Kto zatwierdza rabat 15% dla zwykłego klienta?")]}, cfg)
        graph.get_state(cfg).values["decision"].approvers   -> ['Dyrektor handlowy']
        graph.get_state(cfg).values["status"]                -> 'answered'

WYMAGANIA (sprawdzają je testy)
    - Stan: helpers.workflow.CopilotState. Wejście w każdej turze rozmowy:
      {"messages": [HumanMessage(...)]}.
    - understand: understand_turn(<wcześniejsze wiadomości>, <tekst ostatniej wiadomości>,
      deps.llm, deps.config); zapisz wynik w "turn" i wyczyść pola dotyczące jednej tury
      ("decision", "record", "error").
    - Kieruj według turn.kind:
      document_question -> answer_question(turn.standalone, deps.store, deps.llm,
          deps.config) (Miniprojekt 2); zachowaj RunRecord w "record"
          (record.model_dump()); odpowiedz treścią odpowiedzi; status "answered".
          Nieudana odpowiedź (record.error albo wyjątek z wyszukiwania) -> status
          "error", nigdy awaria programu.
      policy_question -> required_approvers dla DiscountRequest zbudowanego z Turn
          (flagi o wartości None liczą się jako False); zapisz wynik w "decision";
          odpowiedz listą osób zatwierdzających i uzasadnieniami; status "answered".
          NIE wolno zmienić "request" ani "approvals". Brak podanego rabatu ->
          odpowiedź z pytaniem o rabat.
      approval_request -> update_request(state["request"], turn) rozpoczyna albo
          wznawia CYKL ŻYCIA wniosku, w jednym miejscu:
          - zachowaj "approvals" tylko wtedy, gdy wniosek się nie zmienił ORAZ każda
            wymagana rola już zatwierdziła (role wymagane dla tego wniosku policz
            ponownie przez required_approvers: "decision" z poprzedniej tury jest już
            wyczyszczona w understand); w przeciwnym razie (nowe warunki albo
            ponowne złożenie po odrzuceniu lub anulowaniu) "approvals" staje się {}
            – nowy cykl;
          - ustaw "status" od nowa: "pending_clarification", gdy brakuje marży (a towar
            nie jest wyprzedażą końcówek), w przeciwnym razie "pending_approval";
          potem (krok 3) required_approvers -> "decision". ValueError z update_request
          albo z reguł -> status "error" z komunikatem jako odpowiedzią; nic innego
          się nie zmienia.
      other -> krótka odpowiedź, bez wyszukiwania i bez wywołania LLM-a; status
          "answered".
      error -> odpowiedź z prośbą o przeformułowanie; status "error".
    - Każda gałąź dodaje do "messages" jedną odpowiedź AIMessage i kończy turę.
    - Skompiluj graf z podanym checkpointerem (do wypróbowania grafu: new_checkpointer()
      z helpers/workflow.py, checkpointer w pamięci, który zna typy workflow).
    Wskazówka projektowa (krok 4 od niej zależy): krok 4 używa tych węzłów ponownie
    i pyta o brakującą marżę PO aktualizacji wniosku, a PRZED decyzją (do podjęcia decyzji
    potrzebna jest marża). Dlatego aktualizacja wniosku powinna być jednym węzłem, który
    NIE dodaje odpowiedzi, a decyzja z odpowiedzią – drugim. W kroku 4 tura z wnioskiem
    o akceptację może wtedy mieć więcej niż jedną odpowiedź (decyzję, a potem wynik
    akceptacji); zasada jednej odpowiedzi powyżej dotyczy tego grafu.

ZALECANE NARZĘDZIA
    StateGraph, START, END, add_conditional_edges z langgraph.graph;
    AIMessage. Przykłady: „Przybornik” w mini_project_3/README.md.

NA KONIEC SPRAWDŹ KOD POLECENIEM
    uv run pytest mini_project_3/tests/test_step3_conversation_graph.py -v
"""

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph

from helpers.text_pl import number
from helpers.workflow import CopilotDeps, CopilotState, Decision, DiscountRequest, Turn
from mini_project_2.src.step2_answer_question import answer_question, short_error
from mini_project_3.src.step1_required_approvers import EXCEPTION_NAMES, required_approvers
from mini_project_3.src.step2_understand_turn import given_fields, understand_turn, update_request

ROUTES = {  # rodzaj wiadomości -> węzeł
    "document_question": "answer_documents",  # tę nazwę zna Miniprojekt 5, który podmienia ten węzeł
    "policy_question": "answer_policy",
    "approval_request": "update_request",
    "other": "reply_other",
    "error": "reply_error",
}


def describe(request: DiscountRequest) -> str:
    """Warunki wniosku jednym ciągiem, żeby z odpowiedzi było widać, którego zamówienia dotyczy."""
    parts = [f"rabat {number(request.discount_pct)}%"]
    if request.margin_after_pct is not None:
        parts.append(f"marża po rabacie {number(request.margin_after_pct)}%")
    parts += [name for flag, name in EXCEPTION_NAMES.items() if getattr(request, flag)]
    if request.customer:
        parts.append(f"klient: {request.customer}")
    if request.product:
        parts.append(f"produkt: {request.product}")
    return ", ".join(parts)


def _explain(request: DiscountRequest, decision: Decision) -> str:
    lines = [f"{describe(request)}. Wymagana akceptacja: {', '.join(decision.approvers)}."]
    lines += [f"- {reason}" for reason in decision.reasons]
    if not decision.margin_checked and not request.clearance:
        lines.append("- marży po rabacie nie podano, więc minimalna marża nie została sprawdzona")
    return "\n".join(lines)


def _failure(error: str, reply: str) -> dict:
    return {"status": "error", "error": error, "messages": [AIMessage(reply)]}


def _follows_unsaved_request(state: CopilotState) -> bool:
    """Czy poprzednia wiadomość zaczynała nowy wniosek, który nie zastąpił zapisanego (np. brakowało rabatu)?"""
    previous = state.get("turn")
    if previous is None or state.get("request") is None or previous.request_action != "new":
        return False
    return previous.kind != "approval_request" or state.get("status") == "error"


def _is_other_order(current: DiscountRequest, turn: Turn) -> bool:
    """Czy „zmiana” dotyczy innego klienta lub produktu, a po cichu przejęłaby wyjątek albo marżę zapisanego wniosku?"""
    given = given_fields(turn)

    def differs(field: str) -> bool:
        old, new = getattr(current, field), given.get(field)
        return bool(old and new) and old.strip().casefold() != new.strip().casefold()

    inherits_exception = any(getattr(current, flag) and flag not in given for flag in EXCEPTION_NAMES)
    inherits_margin = current.margin_after_pct is not None and "margin_after_pct" not in given
    return (differs("customer") or differs("product")) and (inherits_exception or inherits_margin)


def conversation_nodes(deps: CopilotDeps) -> dict:
    def understand(state: CopilotState) -> dict:
        *history, latest = state["messages"]
        turn = understand_turn(history, latest.content, deps.llm, deps.config)
        current = state.get("request")
        if turn.kind == "approval_request" and turn.request_action == "update" and current is not None:
            if _follows_unsaved_request(state):
                # „Zmiana” dotyczy pewnie niezapisanego zamówienia, a odziedziczyłaby dane starego. "none" każe o to zapytać.
                turn = turn.model_copy(update={"request_action": "none"})
            elif _is_other_order(current, turn):
                # Nowy wniosek niczego nie dziedziczy, więc pomyłka może najwyżej podnieść wymagany szczebel.
                turn = turn.model_copy(update={"request_action": "new"})
        return {"turn": turn, "decision": None, "record": None, "error": None}

    def answer_documents(state: CopilotState) -> dict:
        reply = "Nie udało się odpowiedzieć na podstawie dokumentów. Spróbuj ponownie za chwilę."
        try:
            record = answer_question(state["turn"].standalone, deps.store, deps.llm, deps.config)
        except Exception as exc:  # błąd modelu jest już w rekordzie, więc tu trafia tylko wyszukiwanie
            return _failure(short_error(exc), reply)
        if record.error or record.output is None:
            return {**_failure(record.error or "brak odpowiedzi modelu", reply), "record": record.model_dump()}
        return {"status": "answered", "record": record.model_dump(), "messages": [AIMessage(record.output.answer)]}

    def answer_policy(state: CopilotState) -> dict:
        """Tylko informacja: tymczasowy wniosek nie trafia do stanu."""
        fields = given_fields(state["turn"])
        if "discount_pct" not in fields:
            return {"status": "answered", "messages": [AIMessage("O jaki rabat chodzi? Podaj go w procentach.")]}
        request = DiscountRequest(**fields)
        try:
            decision = required_approvers(request, deps.config)
        except ValueError as exc:
            return _failure(str(exc), str(exc))
        return {"status": "answered", "decision": decision, "messages": [AIMessage(f"Sprawdzam: {_explain(request, decision)}")]}

    def start_cycle(state: CopilotState) -> dict:
        """Jedyne miejsce, w którym zaczyna się cykl życia wniosku: świeży status i świeże akceptacje."""
        turn, current = state["turn"], state.get("request")
        try:
            request = update_request(current, turn)
            required = required_approvers(request, deps.config).approvers  # błędny wniosek nie trafia do stanu
        except ValueError as exc:
            # W stanie zostaje poprzedni wniosek. Odpowiedź mówi o tym wprost, bo dopisek uznany za zmianę trafiłby do niego.
            reply = [str(exc).rstrip(".") + "."]
            if turn.request_action == "update" and current is not None:
                reply.append("Niczego nie zapisano. Podaj poprawną wartość, a jeśli to nowy wniosek, podaj go w całości, z rabatem i marżą.")
            elif turn.request_action != "none":
                reply.append("Niczego nie zapisano. Podaj nowy wniosek jeszcze raz w całości, z rabatem i marżą.")
            if current is not None:
                reply.append(f"Ostatni zapisany wniosek pozostaje bez zmian: {describe(current)}.")
            return _failure(str(exc), " ".join(reply))
        approvals = state.get("approvals") or {}
        resubmitted = turn.request_action != "new" and request == current  # nowe zamówienie nie przejmuje cudzej zgody
        fully_approved = all(approvals.get(role) == "approved" for role in required)
        margin_missing = request.margin_after_pct is None and not request.clearance
        return {
            "request": request,
            "approvals": approvals if resubmitted and fully_approved else {},
            "status": "pending_clarification" if margin_missing else "pending_approval",
        }

    def decide(state: CopilotState) -> dict:
        request = state["request"]
        decision = required_approvers(request, deps.config)
        reply = f"Wniosek, wersja {request.revision}: {_explain(request, decision)}"
        return {"decision": decision, "messages": [AIMessage(reply)]}

    def reply_other(state: CopilotState) -> dict:
        reply = "Jestem do dyspozycji. Możesz zapytać o dokumenty Kovalo albo o rabat."
        request = state.get("request")
        if request is not None:
            # Tu trafia też zmiana, której model nie rozpoznał, więc odpowiedź mówi wprost, że jej nie zapisano.
            reply += (f" Warunki ostatniego wniosku pozostają bez zmian: {describe(request)}. "
                      "Jeśli miały się zmienić, napisz, co ma być inne, i podaj rabat. "
                      "Przy innym kliencie lub produkcie podaj cały wniosek: klienta, produkt, rabat i marżę.")
        return {"status": "answered", "messages": [AIMessage(reply)]}

    def reply_error(state: CopilotState) -> dict:
        return _failure("nie udało się odczytać wiadomości", "Nie udało mi się zrozumieć tej wiadomości. Napisz ją, proszę, inaczej.")

    return {
        "understand": understand,
        "answer_documents": answer_documents,
        "answer_policy": answer_policy,
        "update_request": start_cycle,
        "decide": decide,
        "reply_other": reply_other,
        "reply_error": reply_error,
    }


def conversation_builder(deps: CopilotDeps) -> StateGraph:
    """Część wspólna z krokiem 4: wszystkie węzły i trasy oprócz wyjść z „update_request” i „decide”."""
    graph = StateGraph(CopilotState)
    for name, node in conversation_nodes(deps).items():
        graph.add_node(name, node)
    graph.add_edge(START, "understand")
    graph.add_conditional_edges("understand", lambda state: ROUTES[state["turn"].kind], list(ROUTES.values()))
    for name in ("answer_documents", "answer_policy", "reply_other", "reply_error"):
        graph.add_edge(name, END)
    return graph


def build_conversation_graph(deps: CopilotDeps, checkpointer):
    graph = conversation_builder(deps)
    graph.add_conditional_edges("update_request", lambda state: END if state["status"] == "error" else "decide", ["decide", END])
    graph.add_edge("decide", END)
    return graph.compile(checkpointer=checkpointer)

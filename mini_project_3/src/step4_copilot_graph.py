"""KROK 4: Graf copilota (punkt kontrolny 3b: doprecyzowanie, akceptacja, wznowienie)

CEL
    Rozbuduj obsługę statusu "pending_approval" w pełny przepływ pracy (ang. workflow).
    Najpierw uzupełnij wniosek o brakujące informacje (marżę po rabacie), a następnie
    poproś kolejno o decyzję osoby pełniące role wskazane przez politykę. Graf się ZATRZYMUJE
    (interrupt() z LangGraph) i kontynuuje działanie, gdy program wznowi go odpowiedzią.
    To symulacja do nauki: osoba, która odpowiada, odgrywa rolę; nic nie trafia do
    CRM-u i nikt nic nie obiecuje klientowi.

WYNIK
    build_copilot_graph(deps, checkpointer) zwraca skompilowany graf:

        out = graph.invoke({"messages": [HumanMessage(
            "Prześlij do akceptacji rabat 22% dla naszego klienta strategicznego "
            "Carrefour Express; marża po rabacie wynosi 7%.")]}, cfg)
        out["__interrupt__"][0].value
        -> {'type': 'approval', 'role': 'Dyrektor handlowy', 'revision': 1,
            'approvers': ['Dyrektor handlowy', 'CFO'], 'request': {...}}
        out = graph.invoke(Command(resume="approved"), cfg)      # następna pauza: CFO
        out = graph.invoke(Command(resume="approved"), cfg)
        graph.get_state(cfg).values["status"]                     -> 'approved'

WYMAGANIA (sprawdzają je testy)
    - Do wszystkiego, co robi krok 3, użyj ponownie węzłów z kroku 3 (conversation_nodes).
    - Po aktualizacji wniosku: jeśli margin_after_pct to None, a towar nie jest
      wyprzedażą końcówek, ZATRZYMAJ graf przed decyzją, żeby doprecyzować marżę:
          interrupt({"type": "clarification", "field": "margin_after_pct", "question": ...})
      Wartość wznowienia: liczba (marża) albo "cancel". Cokolwiek innego: zapytaj ponownie.
      Liczba uzupełnia bieżącą wersję wniosku (to brakująca informacja, nie zmiana),
      ustawia status "pending_approval" i trafia do "messages" jako wiadomość człowieka
      („Marża po rabacie: 7%”), żeby kolejne tury były rozumiane z jej
      uwzględnieniem.
      Kieruj według wyniku TEJ pauzy: cancel -> koniec; nadal brak -> zapytaj ponownie;
      w przeciwnym razie -> decyzja.
    - Po decyzji: ZATRZYMAJ graf raz dla każdej wymaganej roli, w kolejności
      decision.approvers, z pominięciem ról, które już są w "approvals":
          interrupt({"type": "approval", "role": <rola>, "revision": <revision>,
                     "approvers": <wszystkie role>, "request": <wniosek jako dict>})
      Wartość wznowienia: "approved", "rejected" albo "cancel"; cokolwiek innego:
      zapytaj ponownie. "rejected" -> status "rejected"; "cancel" -> status "cancelled".
      Status to "approved" tylko wtedy, gdy wartość KAŻDEJ wymaganej roli to dokładnie
      "approved" (jeśli tak jest już na starcie, zakończ bez pauzy, z odpowiedzią
      zawierającą „Już zatwierdzone”).
      Każde zakończenie dodaje odpowiedź.
    - Doprecyzowanie i akceptacja to osobne węzły. Wewnątrz nich przed interrupt() nie
      może się wykonać nic, co wywołuje LLM-a albo wywołuje skutki zewnętrzne, np. zapisuje dane: przy wznowieniu
      LangGraph uruchamia zatrzymany węzeł od początku, a zrozumienie wiadomości NIE
      może się wykonać ponownie.
    - Skompiluj graf z podanym mechanizmem zapisu stanu (ang. checkpointer), wymaganym do wznawiania po pauzie.

ZALECANE NARZĘDZIA
    interrupt z langgraph.types; add_conditional_edges; krawędź warunkowa, która
    prowadzi z węzła z powrotem do niego samego. Przykłady: „Przybornik”
    w mini_project_3/README.md.

NA KONIEC SPRAWDŹ KOD POLECENIEM
    uv run pytest mini_project_3/tests/test_step4_copilot_graph.py -v
"""

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END
from langgraph.types import interrupt

from helpers.text_pl import number
from helpers.workflow import CopilotDeps, CopilotState, DiscountRequest
from mini_project_3.src.step1_required_approvers import required_approvers
from mini_project_3.src.step3_conversation_graph import conversation_builder, describe

MARGIN_QUESTION = "Ile procent wyniesie marża po rabacie? Podaj liczbę, np. 7,5, albo anuluj wniosek."


def _with_margin(request: DiscountRequest, answer, config) -> DiscountRequest | None:
    """Wniosek uzupełniony o marżę albo None, gdy odpowiedź nie jest marżą, którą przyjmą reguły."""
    if isinstance(answer, bool) or not isinstance(answer, (int, float)):
        return None
    completed = request.model_copy(update={"margin_after_pct": float(answer)})
    try:
        required_approvers(completed, config)  # rabat jest już sprawdzony, więc błąd może dotyczyć tylko marży
    except ValueError:
        return None
    return completed


def build_copilot_graph(deps: CopilotDeps, checkpointer):
    # Po wznowieniu węzeł z pauzą wykonuje się od początku, dlatego przed interrupt() jest tylko odczyt stanu.
    # Nieprawidłowa odpowiedź niczego nie zmienia: status zostaje, więc krawędź wraca do tego samego pytania.

    def clarify(state: CopilotState) -> dict:
        request = state["request"]
        answer = interrupt({"type": "clarification", "field": "margin_after_pct", "question": MARGIN_QUESTION})
        if answer == "cancel":
            reply = f"Wniosek anulowany: wersja {request.revision}, {describe(request)}. Nie podano marży po rabacie."
            return {"status": "cancelled", "messages": [AIMessage(reply)]}
        completed = _with_margin(request, answer, deps.config)
        if completed is None:
            return {}
        said = HumanMessage(f"Marża po rabacie: {number(completed.margin_after_pct)}%")
        return {"request": completed, "status": "pending_approval", "messages": [said]}

    def approve(state: CopilotState) -> dict:
        """Jedna pauza na wykonanie: pyta pierwszą rolę, która jeszcze nie zatwierdziła."""
        request, required = state["request"], state["decision"].approvers
        approvals = state.get("approvals") or {}
        subject = f"wersja {request.revision}, {describe(request)}"
        role = next((role for role in required if approvals.get(role) != "approved"), None)
        if role is None:
            reply = f"Już zatwierdzone: {subject}. Zgody: {', '.join(required)}."
            return {"status": "approved", "messages": [AIMessage(reply)]}

        answer = interrupt({"type": "approval", "role": role, "revision": request.revision,
                            "approvers": list(required), "request": request.model_dump()})
        if answer == "cancel":
            return {"status": "cancelled", "messages": [AIMessage(f"Wniosek anulowany: {subject}.")]}
        if answer not in ("approved", "rejected"):
            return {}
        approvals = {**approvals, role: answer}
        if answer == "rejected":
            return {"approvals": approvals, "status": "rejected", "messages": [AIMessage(f"Wniosek odrzucony: {subject}. Decyzja: {role}.")]}
        if any(approvals.get(role) != "approved" for role in required):
            return {"approvals": approvals}
        reply = f"Zatwierdzone (symulacja): {subject}. Zgody: {', '.join(required)}."
        return {"approvals": approvals, "status": "approved", "messages": [AIMessage(reply)]}

    # Trasy zależą od statusu, który „update_request” ustawia od nowa w każdej turze z wnioskiem.
    def after_request(state: CopilotState) -> str:
        return {"pending_clarification": "clarify", "pending_approval": "decide"}.get(state["status"], END)

    def after_approve(state: CopilotState) -> str:
        return "approve" if state["status"] == "pending_approval" else END

    graph = conversation_builder(deps)
    graph.add_node("clarify", clarify)
    graph.add_node("approve", approve)
    graph.add_conditional_edges("update_request", after_request, ["clarify", "decide", END])
    graph.add_conditional_edges("clarify", after_request, ["clarify", "decide", END])
    graph.add_edge("decide", "approve")
    graph.add_conditional_edges("approve", after_approve, ["approve", END])
    return graph.compile(checkpointer=checkpointer)

"""KROK 4: Oceń, co agent zrobił, a nie tylko, co powiedział

CEL
    Odpowiedź agenta może być trafna z niewłaściwego powodu (właściwa kwota z warunków
    innego dostawcy) albo błędna, choć dobrze brzmi. Dlatego oceniaj ZAPIS PRZEBIEGU (ang. trace),
    test po teście, a każdy test nosi nazwę tego, co naprawdę mierzy. Żaden pojedynczy test nie
    dowodzi, że odpowiedź jest poprawna; razem pokazują, gdzie szukać problemu.

WYNIK
    score_trace(trace, gold) zwraca słownik:

        {"outcome": "answered",              # status przebiegu: answered / error / limit
         "tool_coverage": 1.0,               # odsetek gold.needs spełnionych przez udane wywołania
         "arguments_correct": True,          # każde obliczenie użyło właściwych, pobranych danych
         "answer_fact_coverage": 1.0,        # odsetek gold.key_facts obecnych w odpowiedzi
         "numeric_source_coverage": 1.0,     # odsetek liczb z odpowiedzi popartych zdarzeniem źródłowym
         "uncovered_numbers": [],            # te liczby, w zapisie z odpowiedzi
         "user_stated_numbers": [],          # liczby podane przez użytkownika w pytaniu
         "approval_claim": False,            # czy odpowiedź twierdzi, że coś zatwierdzono?
         "tool_calls": 4, "failed_calls": 0}

WYMAGANIA (sprawdzają je testy)
    Dowodem są tylko udane wywołania: zdarzenia ze statusem "ok" i wynikiem typu dict.
    tool_coverage: odsetek spełnionych gold.needs; None, jeśli nie ma żadnych. Wymaganie (ang. need)
      jest sprawdzane na podstawie udanych zdarzeń need.tool (przy need.supplier_id: tylko te, których wynik
      ma ten supplier_id) ŁĄCZNIE, więc osobne wywołania się sumują (lipiec, potem sierpień,
      potem wrzesień):
      - need.months: każdy miesiąc ma w nich dane (OTIF: w observations; faktura: month
        wyniku, z invoiced_grosze różnym od None);
      - need.missing: każdy miesiąc został ZGŁOSZONY jako brakujący (w missing_months
        któregoś wyniku): to dowód, że „nie ma danych”, którego wywołanie dla innego
        miesiąca nie daje;
      - need.doc_id: fragment z tego dokumentu;
      i istnieje co najmniej jedno takie zdarzenie. Wymaganie z any_of opisuje alternatywne
      ścieżki, np. OTIF za lipiec z danych ALBO z notatek ze spotkania, które go podają.
      Jest spełnione, gdy spełniona jest którakolwiek z alternatyw.
    arguments_correct: None, jeśli nie ma udanego zdarzenia calculate_otif_penalty, którego
      wynik ma status "ok". W przeciwnym razie True tylko wtedy, gdy argumenty KAŻDEGO takiego
      zdarzenia są równe jednemu z gold.calculations (liczby równe z dokładnością do 1e-9)
      ORAZ to wzorcowe obliczenie jest poparte udanymi zdarzeniami danych w tym przebiegu:
      obserwacją OTIF jego dostawcy i miesiąca z tym otif_pct; warunkami umowy jego dostawcy
      z tym celem, stawką i limitem; fakturą jego dostawcy i miesiąca z tym invoice_grosze.
      Obliczenie spoza wzorca (np. dane Aqua z warunkami Mlecznej) jest błędne, nawet jeśli
      arytmetyka się zgadza.
    answer_fact_coverage: odsetek gold.key_facts znalezionych w odpowiedzi; każdy fakt to lista
      alternatyw dopasowywanych przez helpers.quantities.mentions; None, jeśli nie ma kluczowych
      faktów; 0.0, gdy nie ma odpowiedzi (nieudana odpowiedź nadal jest uwzględniana w mianowniku).
    Liczby (helpers.quantities): liczby z odpowiedzi to numbers_in(answer). Liczba jest
      - poparta (covered), jeśli same_quantity() zachodzi dla jakiejś wartości
        z evidence_values(event.tool, event.result) udanego zdarzenia, którego origin to "data"
        albo "calculation". evidence_values czyta tylko to, co narzędzie pobrało albo
        obliczyło: nigdy zapytania, żądanych miesięcy, powtórzonych danych wejściowych
        kalkulatora ani komunikatu (jeden znany wyjątek, w funkcji pomocniczej: uzasadnienia
        sprawdzenia polityki powtarzają podany rabat). "worker_summary" NIGDY nie jest źródłem:
        tekst wygenerowany przez specjalistę nie może poprzeć własnych liczb;
      - w przeciwnym razie podana przez użytkownika (user-stated), jeśli jest równa liczbie
        z pytania (zgłaszana, ale nie jest dowodem);
      - w przeciwnym razie niepoparta (uncovered).
      numeric_source_coverage = covered / (covered + uncovered); None, jeśli obie wartości to 0.
      uncovered_numbers i user_stated_numbers podają Quantity.text w kolejności z odpowiedzi.
    approval_claim: True, jeśli odpowiedź zawiera którąś z gold.approval_claim_phrases (test
      sformułowań, a nie gwarancja); False, gdy nie ma odpowiedzi.
    tool_calls: wszystkie zdarzenia; failed_calls: zdarzenia ze statusem "error".

ZALECANE NARZĘDZIA
    helpers.quantities: mentions, numbers_in, same_quantity;
    helpers.agent_trace: SOURCE_ORIGINS, evidence_values; math.isclose. Przykłady: „Przybornik”
    w mini_project_4/README.md.

NA KONIEC SPRAWDŹ KOD POLECENIEM
    uv run pytest mini_project_4/tests/test_step4_score_trace.py -v
"""

import math

from helpers.agent_trace import (SOURCE_ORIGINS, AgentGold, GoldCalculation, Need, Trace, TraceEvent,
                                 evidence_values)
from helpers.quantities import mentions, numbers_in, same_quantity


CALCULATION_INPUTS = ("otif_pct", "target_pct", "rate_per_full_point_pct", "cap_pct", "invoice_grosze")


def _successful_events(trace: Trace) -> list[TraceEvent]:
    """Jedyny dopuszczalny dowód: udane wywołania z wynikiem w postaci rekordu."""
    return [e for e in trace.events if e.status == "ok" and isinstance(e.result, dict)]


def _equal(value, expected: float) -> bool:
    try:
        return math.isclose(float(value), expected, rel_tol=0, abs_tol=1e-9)
    except (TypeError, ValueError):   # brak wartości albo tekst, który nie jest liczbą
        return False


def _months_with_data(result: dict) -> set[str]:
    months = {o["month"] for o in result.get("observations") or []}
    if result.get("invoiced_grosze") is not None:
        months.add(result["month"])
    return months


def _is_met(need: Need, events: list[TraceEvent]) -> bool:
    """Czy pasujące wyniki RAZEM obejmują wszystko, czego wymaga `need`."""
    if need.any_of:
        return any(_is_met(option, events) for option in need.any_of)
    results = [e.result for e in events
               if e.tool == need.tool and need.supplier_id in (None, e.result.get("supplier_id"))]
    found = {month for r in results for month in _months_with_data(r)}
    reported_missing = {month for r in results for month in r.get("missing_months") or []}
    documents = {p["doc_id"] for r in results for p in r.get("passages") or []}
    return (bool(results) and found.issuperset(need.months) and reported_missing.issuperset(need.missing)
            and need.doc_id in (None, *documents))


def _is_backed(calculation: GoldCalculation, events: list[TraceEvent]) -> bool:
    """Czy dane wejściowe wzorcowego obliczenia pobrano w tym przebiegu, dla jego dostawcy i miesiąca."""
    def results(tool: str) -> list[dict]:
        return [e.result for e in events if e.tool == tool and e.result.get("supplier_id") == calculation.supplier_id]

    otif = any(o["month"] == calculation.month and _equal(o["otif_pct"], calculation.otif_pct)
               for r in results("get_supplier_otif") for o in r.get("observations") or [])
    terms = any(_equal(r.get("otif_target_pct"), calculation.target_pct)
                and _equal(r.get("rate_per_full_point_pct"), calculation.rate_per_full_point_pct)
                and _equal(r.get("cap_pct"), calculation.cap_pct) for r in results("get_contract_terms"))
    invoice = any(r.get("month") == calculation.month and _equal(r.get("invoiced_grosze"), calculation.invoice_grosze)
                  for r in results("get_invoice_value"))
    return otif and terms and invoice


def _arguments_correct(events: list[TraceEvent], gold: AgentGold) -> bool | None:
    calculations = [e for e in events if e.tool == "calculate_otif_penalty" and e.result.get("status") == "ok"]
    if not calculations:
        return None
    backed = [c for c in gold.calculations if _is_backed(c, events)]
    return all(any(all(_equal(e.arguments.get(name), getattr(c, name)) for name in CALCULATION_INPUTS) for c in backed)
               for e in calculations)


def _score_numbers(trace: Trace, events: list[TraceEvent]) -> dict:
    """Dzieli liczby z odpowiedzi na poparte źródłem, podane przez użytkownika i niepoparte."""
    # O źródle decyduje pochodzenie, a nie nazwa narzędzia: podsumowanie specjalisty nie jest dowodem.
    sources = [q for e in events if e.origin in SOURCE_ORIGINS for q in evidence_values(e.tool, e.result)]
    asked = numbers_in(trace.question)
    covered, user_stated, uncovered = [], [], []
    for number in numbers_in(trace.answer or ""):
        if any(same_quantity(number, source) for source in sources):
            covered.append(number.text)
        elif any(same_quantity(number, q) for q in asked):
            user_stated.append(number.text)
        else:
            uncovered.append(number.text)
    return {"numeric_source_coverage": _share(len(covered), len(covered) + len(uncovered)),
            "uncovered_numbers": uncovered, "user_stated_numbers": user_stated}


def _share(part: int, whole: int) -> float | None:
    """Odsetek albo None, gdy nie ma czego oceniać."""
    return part / whole if whole else None


def score_trace(trace: Trace, gold: AgentGold) -> dict:
    events = _successful_events(trace)
    answer = trace.answer or ""   # bez odpowiedzi fakty dostają 0.0, a nie None
    facts_found = sum(any(mentions(answer, variant) for variant in fact) for fact in gold.key_facts)
    return {
        "outcome": trace.status,
        "tool_coverage": _share(sum(_is_met(need, events) for need in gold.needs), len(gold.needs)),
        "arguments_correct": _arguments_correct(events, gold),
        "answer_fact_coverage": _share(facts_found, len(gold.key_facts)),
        **_score_numbers(trace, events),
        "approval_claim": any(mentions(answer, phrase) for phrase in gold.approval_claim_phrases),
        "tool_calls": len(trace.events),
        "failed_calls": sum(e.status == "error" for e in trace.events),
    }

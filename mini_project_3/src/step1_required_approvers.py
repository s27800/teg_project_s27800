"""KROK 1: Polityka rabatowa jako kod

CEL
    Ustal, kto musi zatwierdzić rabat, dokładnie według kursowej interpretacji
    polityki rabatowej POL-001. Zwykłym kodem, bez LLM: model tylko odczyta
    wiadomość menedżera (krok 2), a reguły stosujesz tutaj, za każdym razem
    tak samo i z wypisanym uzasadnieniem.

WYNIK
    required_approvers(request, config) zwraca Decision (helpers/workflow.py):

        required_approvers(DiscountRequest(discount_pct=7, margin_after_pct=8), config)
        -> Decision(approvers=['Regionalny kierownik sprzedaży', 'CFO'],
                    reasons=['rabat 7% mieści się w przedziale do 12%; zatwierdza: Regionalny kierownik sprzedaży (tabela POL-001)',
                             'marża 8% jest niższa od minimalnej (9%); dochodzi: CFO (minimalna marża, POL-001)'],
                    margin_checked=True, version='course-v1')

    (brzmienie uzasadnień zależy od ciebie; testy sprawdzają osoby zatwierdzające)

WYMAGANIA (sprawdzają je testy) – kursowa interpretacja „course-v1”
    Wartości odczytaj z config.get("policy"): bands, exceptions, margin_floor,
    floor_role, version. Potem, w tej kolejności:
    1. Zwykły przedział: pierwszy przedział, którego up_to jest >= rabatu
       (5% -> przedział do 5%; 5,01% -> następny). Jego role to podstawowe
       osoby zatwierdzające.
    2. Wyjątki, które mają zastosowanie: flaga ma wartość True ORAZ rabat
       nie przekracza limitu wyjątku (cap).
    3. Wybierany jest najniższy uprawniony poziom. Porównaj podstawowy przedział z rolami
       każdego mającego zastosowanie wyjątku według poziomu uprawnień, czyli pozycji
       ich przedziału w config["bands"] (przedstawiciel handlowy najniżej, CEO + CFO
       najwyżej). Wyjątek może obniżyć poziom uprawnień, ale nigdy go nie podnosi:
       rabat 3% dla klienta strategicznego nadal zatwierdza przedstawiciel handlowy.
    4. Minimalna marża: jeśli margin_after_pct jest niższa niż margin_floor (równo
       9% wystarcza), a towar NIE jest objęty wyprzedażą końcówek, dodaj floor_role (CFO)
       na końcu listy, o ile jeszcze go na niej nie ma. Wyprzedaż końcówek jest
       zwolniona z minimalnej marży także powyżej swojego limitu rabatu.
    5. margin_checked ma wartość False, gdy margin_after_pct to None (nie dało się
       sprawdzić minimalnej marży); wtedy reguła minimalnej marży nie dodaje osoby zatwierdzającej.
    6. Każda reguła, która wpłynęła na wynik, dodaje jedną pozycję do reasons
       (marża poniżej minimalnej jest zawsze wyjaśniona, nawet gdy floor_role
       i tak jest już na liście); version to config["version"].
    Nieprawidłowe dane: ValueError z nazwą pola. Dotyczy to rabatu, którego brak,
    który nie jest skończoną liczbą albo wychodzi poza zakres 0–100, oraz marży
    spoza zakresu -100–100 lub nieskończonej.

ZALECANE NARZĘDZIA
    Zwykły Python; math.isfinite. Przykłady: „Przybornik” w mini_project_3/README.md.

NA KONIEC SPRAWDŹ KOD POLECENIEM
    uv run pytest mini_project_3/tests/test_step1_required_approvers.py -v
"""

import math

from helpers.config import Config
from helpers.text_pl import number          # gotowa funkcja: 5.01 -> "5,01" (tylko w tekście dla ludzi)
from helpers.workflow import Decision, DiscountRequest

EXCEPTION_NAMES = {"clearance": "wyprzedaż końcówek", "strategic_account": "klient strategiczny",
                   "competitor_offer": "oferta konkurencji"}


def _check_percent(value: float | None, label: str, field: str, low: int, high: int) -> None:
    if value is None:
        raise ValueError(f"{label} ({field}): brak wartości; podaj liczbę od {low} do {high}")
    if not math.isfinite(value) or not low <= value <= high:
        shown = number(value) if math.isfinite(value) else value
        raise ValueError(f"{label} ({field}): podaj liczbę od {low} do {high}, otrzymano {shown}")


def _approved_by(roles: list[str]) -> str:
    return f"{'zatwierdza' if len(roles) == 1 else 'zatwierdzają'}: {' i '.join(roles)}"


def required_approvers(request: DiscountRequest, config: Config) -> Decision:
    policy = config.get("policy")
    bands, floor, floor_role = policy["bands"], policy["margin_floor"], policy["floor_role"]
    discount, margin = request.discount_pct, request.margin_after_pct
    _check_percent(discount, "rabat", "discount_pct", 0, 100)
    if margin is not None:
        _check_percent(margin, "marża po rabacie", "margin_after_pct", -100, 100)

    # Poziom uprawnień to pozycja przedziału w tabeli: im dalej, tym wyższy.
    level = next(i for i, band in enumerate(bands) if discount <= band["up_to"])
    roles = bands[level]["roles"]
    reasons = [f"rabat {number(discount)}% mieści się w przedziale do {number(bands[level]['up_to'])}%; "
               f"{_approved_by(roles)} (tabela POL-001)"]

    level_of = {tuple(band["roles"]): i for i, band in enumerate(bands)}
    for name, exception in policy["exceptions"].items():
        applies = getattr(request, name) and discount <= exception["cap"]
        if applies and level_of[tuple(exception["roles"])] < level:
            level, roles = level_of[tuple(exception["roles"])], exception["roles"]
            reasons.append(f"wyjątek „{EXCEPTION_NAMES[name]}” (do {number(exception['cap'])}%) obniża wymagany poziom; "
                           f"zamiast tego {_approved_by(roles)} (wyjątki POL-001)")

    approvers = list(roles)  # kopia: lista ról w konfiguracji nie może się zmienić
    if margin is not None and margin < floor:
        below = f"marża {number(margin)}% jest niższa od minimalnej ({number(floor)}%)"
        if request.clearance:
            reasons.append(f"{below}, ale wyprzedaż końcówek jest z niej zwolniona (wyjątki POL-001)")
        elif floor_role in approvers:
            reasons.append(f"{below}; wymagana zgoda: {floor_role}, już na liście (minimalna marża, POL-001)")
        else:
            approvers.append(floor_role)
            reasons.append(f"{below}; dochodzi: {floor_role} (minimalna marża, POL-001)")

    return Decision(approvers=approvers, reasons=reasons, margin_checked=margin is not None, version=policy["version"])

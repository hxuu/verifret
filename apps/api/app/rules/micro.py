"""Micro-importer rule pack (decree 25-170 of 28 June 2025; duty and IFU from the 2026 Finance Act as reported).
Ceilings and rates are parameters with a source and an effective date (CON-013), not constants in the logic."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .base import Evidence, Result, Severity, fail, needs, ok, fmt_da

PACK = "micro"
VERSION = "2026.12.1"

DEFAULTS = {
    "trip_cap": "1800000",
    "trips_per_month": 2,
    "duty_rate": "0.05",
    "ifu_rate": "0.005",
    "ifu_margin": "0.30",
    "allowed_payments": ["bea_card", "bea_account"],
    "excluded_categories": ["prohibited", "sensitive", "pharmaceutical", "special_authorisation", "public_order"],
    "min_shelf_life_ratio": "0.5",
}


@dataclass(frozen=True)
class Good:
    name: str
    quantity: int
    value_dzd: Decimal
    payment: str                      # bea_card | bea_account | transfer | third_party | cash
    category: str | None = None       # set by the exclusion screen or a human
    shelf_life_ratio: Decimal | None = None  # remaining / total, perishables only
    purchased_on: date | None = None


@dataclass(frozen=True)
class MicroInput:
    card_valid_until: date | None
    activity_code: str | None
    authorisation_valid_until: date | None
    cnas: bool
    bea_account: bool
    trip_start: date
    trip_end: date
    trips_in_month: int  # including this one
    goods: tuple[Good, ...] = ()
    tourist_allowance_dzd: Decimal = Decimal("0")
    declared_at: date | None = None
    entry_on: date | None = None
    params: dict = field(default_factory=dict)

    def p(self, key: str):
        return self.params.get(key, DEFAULTS[key])


def r_m_001_eligibility(i: MicroInput) -> Result:
    problems = []
    if i.activity_code != "080101":
        problems.append("activité micro-importation (080101) absente de la carte")
    if not i.card_valid_until or i.card_valid_until < i.trip_start:
        problems.append("carte d'auto-entrepreneur expirée ou absente")
    if not i.authorisation_valid_until or i.authorisation_valid_until < i.trip_start:
        problems.append("autorisation générale expirée ou absente")
    if not i.cnas:
        problems.append("affiliation CNAS non enregistrée")
    if not i.bea_account:
        problems.append("compte en devises BEA non enregistré")
    if problems:
        return fail("R-M-001", Severity.BLOCKING, "Conditions non remplies : " + ", ".join(problems) + ".")
    return ok("R-M-001", Severity.BLOCKING, "Carte, autorisation, CNAS et compte BEA valides à la date du voyage.")


def trip_value(i: MicroInput) -> Decimal:
    return sum((g.value_dzd for g in i.goods), Decimal("0"))


def r_m_002_trip_cap(i: MicroInput) -> Result:
    cap = Decimal(str(i.p("trip_cap")))
    v = trip_value(i)
    if v <= cap:
        return ok("R-M-002", Severity.BLOCKING, f"Valeur du voyage {fmt_da(v)} sur {fmt_da(cap)}.")
    return fail("R-M-002", Severity.BLOCKING, f"Valeur du voyage {fmt_da(v)} au-dessus du plafond de {fmt_da(cap)}.")


def r_m_003_trips(i: MicroInput) -> Result:
    cap = int(i.p("trips_per_month"))
    if i.trips_in_month <= cap:
        return ok("R-M-003", Severity.BLOCKING, f"{i.trips_in_month} voyage(s) sur {cap} ce mois-ci.")
    return fail("R-M-003", Severity.BLOCKING, f"{i.trips_in_month} voyages ce mois-ci : {cap} au plus.")


def r_m_004_funding(i: MicroInput) -> Result:
    allowed = set(i.p("allowed_payments"))
    bad = [g for g in i.goods if g.payment not in allowed]
    if bad:
        return fail("R-M-004", Severity.BLOCKING, "Payé hors compte en devises : " + ", ".join(g.name for g in bad) + ".",
                    *(Evidence(g.name, "Paiement", g.payment) for g in bad))
    return ok("R-M-004", Severity.BLOCKING, "Tous les achats payés depuis le compte en devises.")


def r_m_005_excluded(i: MicroInput) -> Result:
    excluded = set(i.p("excluded_categories"))
    hits = [g for g in i.goods if g.category in excluded]
    unknown = [g for g in i.goods if g.category is None]
    if hits:
        return fail("R-M-005", Severity.BLOCKING, "Catégories exclues : " + ", ".join(f"{g.name} ({g.category})" for g in hits) + ".")
    if unknown:
        return needs("R-M-005", Severity.BLOCKING, "Catégorie à confirmer : " + ", ".join(g.name for g in unknown) + ".")
    return ok("R-M-005", Severity.BLOCKING, "Aucune marchandise exclue.")


def r_m_006_dates(i: MicroInput) -> Result:
    outside = [g for g in i.goods if g.purchased_on and not (i.trip_start <= g.purchased_on <= i.trip_end)]
    if outside:
        return needs("R-M-006", Severity.HIGH, "Achats datés hors du voyage : " + ", ".join(g.name for g in outside) + ".")
    return ok("R-M-006", Severity.HIGH, "Achats datés pendant le voyage.")


def r_m_007_shelf_life(i: MicroInput) -> Result:
    minimum = Decimal(str(i.p("min_shelf_life_ratio")))
    short = [g for g in i.goods if g.shelf_life_ratio is not None and g.shelf_life_ratio <= minimum]
    if short:
        return fail("R-M-007", Severity.BLOCKING, "Durée de vie restante insuffisante : " + ", ".join(f"{g.name} ({g.shelf_life_ratio * 100:.0f} %)" for g in short) + ".")
    return ok("R-M-007", Severity.BLOCKING, "Durées de vie restantes au-dessus de la moitié.")


def r_m_008_declaration(i: MicroInput) -> Result:
    if i.declared_at is None:
        return needs("R-M-008", Severity.BLOCKING, "Déclaration préalable non enregistrée.")
    if i.entry_on is not None and i.declared_at > i.entry_on:
        return fail("R-M-008", Severity.BLOCKING, f"Déclaration du {i.declared_at:%d/%m/%Y} après l'entrée du {i.entry_on:%d/%m/%Y}.")
    return ok("R-M-008", Severity.BLOCKING, "Déclaration préalable enregistrée avant l'entrée.")


def taxes(i: MicroInput) -> dict[str, Decimal]:
    """R-M-011: duty = rate x customs value; IFU = rate x (value + duty) x (1 + margin). Rounded to the dinar."""
    v = trip_value(i)
    duty = v * Decimal(str(i.p("duty_rate")))
    ifu = (v + duty) * (1 + Decimal(str(i.p("ifu_margin")))) * Decimal(str(i.p("ifu_rate")))
    r = lambda x: x.quantize(Decimal("1"), rounding=ROUND_HALF_UP)  # noqa: E731
    return {"customs_value": r(v), "duty": r(duty), "ifu": r(ifu), "total": r(duty) + r(ifu)}


RULES = (r_m_001_eligibility, r_m_002_trip_cap, r_m_003_trips, r_m_004_funding, r_m_005_excluded, r_m_006_dates, r_m_007_shelf_life, r_m_008_declaration)


def evaluate(i: MicroInput) -> list[Result]:
    return [rule(i) for rule in RULES]

"""Stage 1 rule pack: bank dossier and regulatory gate (SRS section 4.7).

Parameters are defaults; each pack version is approved by a professional before activation.
Regulatory sources (Note 01/DGC/2026, Instruction 05-2026) are taken from the project brief and must be
confirmed against the official texts (SRS 11.5).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .base import Evidence, Result, Severity, fail, needs, ok, fmt_da

PACK = "stage1"
VERSION = "2026.12.1"

ALLOWED_CURRENCIES = {"EUR", "USD", "CNY", "GBP", "TRY", "CHF", "JPY", "AED"}
ALLOWED_INCOTERMS = {"EXW", "FCA", "FAS", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP"}
NIF_RE = re.compile(r"^\d{15}(\d{5})?$")


@dataclass(frozen=True)
class TransportDate:
    document: str  # e.g. "Connaissement (projet)"
    kind: str      # bl | awb | cmr
    on: date
    page: int | None = None


@dataclass(frozen=True)
class Encours:
    bank: str
    as_of: date
    amount: Decimal


@dataclass(frozen=True)
class ProformaLine:
    description: str
    quantity: Decimal
    unit_price: Decimal


@dataclass(frozen=True)
class Proforma:
    number: str
    issued_on: date | None
    valid_until: date | None
    currency: str | None
    incoterm: str | None
    named_place: str | None
    total: Decimal | None
    importer_name: str | None
    importer_nif: str | None
    supplier_name: str | None
    lines: tuple[ProformaLine, ...] = ()


@dataclass(frozen=True)
class Stage1Input:
    as_of: date
    category: str  # resale_as_is | production_input | equipment
    company_name: str
    company_nif: str
    supplier_name: str
    required_documents: tuple[str, ...]
    present_documents: tuple[str, ...]
    proforma: Proforma | None = None
    domiciliation_date: date | None = None
    transport_dates: tuple[TransportDate, ...] = ()
    net_equity: Decimal | None = None
    share_capital: Decimal | None = None
    declared_banks: tuple[str, ...] = ()
    encours: tuple[Encours, ...] = ()
    params: dict = field(default_factory=dict)


def r_s1_001_chronology(i: Stage1Input) -> Result:
    """Domiciliation exists and is dated before every transport document date."""
    same_day = bool(i.params.get("same_day_allowed", False))
    if i.domiciliation_date is None:
        return needs("R-S1-001", Severity.BLOCKING, "Domiciliation pas encore obtenue : le fournisseur ne doit pas embarquer.")
    dom = Evidence("Domiciliation", "Date", i.domiciliation_date.strftime("%d/%m/%Y"))
    bad = [t for t in i.transport_dates if (t.on < i.domiciliation_date) or (t.on == i.domiciliation_date and not same_day)]
    if bad:
        t = min(bad, key=lambda x: x.on)
        return fail(
            "R-S1-001", Severity.BLOCKING,
            f"Mise à bord le {t.on:%d/%m/%Y}, domiciliation le {i.domiciliation_date:%d/%m/%Y}. La mise à bord doit être postérieure.",
            dom, *(Evidence(b.document, "Date de mise à bord", b.on.strftime("%d/%m/%Y"), b.page) for b in bad),
        )
    return ok("R-S1-001", Severity.BLOCKING, "Toutes les dates de transport sont postérieures à la domiciliation.", dom)


def r_s1_002_completeness(i: Stage1Input) -> Result:
    missing = [d for d in i.required_documents if d not in set(i.present_documents)]
    if missing:
        return needs("R-S1-002", Severity.BLOCKING, "Pièces manquantes : " + ", ".join(missing))
    return ok("R-S1-002", Severity.BLOCKING, f"{len(i.required_documents)} pièces exigées sur {len(i.required_documents)}.")


def r_s1_010_net_equity(i: Stage1Input) -> Result:
    if i.net_equity is None or i.share_capital is None:
        return needs("R-S1-010", Severity.BLOCKING, "Bilan approuvé manquant : actif net ou capital social inconnu.")
    ev = (Evidence("Bilan", "Actif net", fmt_da(i.net_equity)), Evidence("Bilan", "Capital social", fmt_da(i.share_capital)))
    if i.net_equity >= i.share_capital:
        return ok("R-S1-010", Severity.BLOCKING, f"Actif net {fmt_da(i.net_equity)} au moins égal au capital {fmt_da(i.share_capital)}.", *ev)
    return fail("R-S1-010", Severity.BLOCKING, f"Actif net {fmt_da(i.net_equity)} inférieur au capital {fmt_da(i.share_capital)}.", *ev)


def r_s1_011_encours(i: Stage1Input) -> Result:
    ratio = Decimal(str(i.params.get("encours_ratio", "1.00")))
    got = {e.bank for e in i.encours}
    missing = [b for b in i.declared_banks if b not in got]
    if missing or i.net_equity is None:
        what = ("relevé d'encours manquant : " + ", ".join(missing)) if missing else "actif net inconnu"
        return needs("R-S1-011", Severity.BLOCKING, f"Impossible de conclure : {what}.")
    total = sum((e.amount for e in i.encours), Decimal("0"))
    limit = ratio * i.net_equity
    pct = (total / i.net_equity * 100).quantize(Decimal("0.1")) if i.net_equity else Decimal("0")
    ev = tuple(Evidence(f"Relevé {e.bank}", f"Encours au {e.as_of:%d/%m/%Y}", fmt_da(e.amount)) for e in i.encours)
    if total <= limit:
        return ok("R-S1-011", Severity.BLOCKING, f"Encours {fmt_da(total)}, soit {pct} % de l'actif net.", *ev)
    return fail("R-S1-011", Severity.BLOCKING, f"Encours {fmt_da(total)}, soit {pct} % de l'actif net : au-dessus de {ratio * 100:.0f} %.", *ev)


def r_s1_012_statements(i: Stage1Input) -> Result:
    window = int(i.params.get("encours_window_days", 30))
    got = {e.bank for e in i.encours}
    missing = [b for b in i.declared_banks if b not in got]
    if missing:
        return needs("R-S1-012", Severity.ATTENTION, "Relevés manquants : " + ", ".join(missing))
    if i.encours:
        dates = [e.as_of for e in i.encours]
        if (max(dates) - min(dates)).days > window:
            return fail("R-S1-012", Severity.ATTENTION, f"Dates des relevés espacées de plus de {window} jours.")
    return ok("R-S1-012", Severity.ATTENTION, "Un relevé par banque déclarée, à des dates proches.")


def r_s1_030_identity(i: Stage1Input) -> Result:
    p = i.proforma
    if p is None:
        return needs("R-S1-030", Severity.HIGH, "Proforma absent.")
    problems = []
    if not NIF_RE.match(i.company_nif or ""):
        problems.append(f"NIF de la fiche société invalide ({len(i.company_nif or '')} chiffres)")
    if p.importer_nif and p.importer_nif != i.company_nif:
        problems.append(f"NIF sur le proforma ({p.importer_nif}) différent de la fiche ({i.company_nif})")
    if p.supplier_name and _norm(p.supplier_name) != _norm(i.supplier_name):
        problems.append(f"Fournisseur « {p.supplier_name} » différent de la fiche « {i.supplier_name} »")
    if p.importer_name and _norm(p.importer_name) != _norm(i.company_name):
        problems.append(f"Importateur « {p.importer_name} » différent de « {i.company_name} »")
    if problems:
        return fail("R-S1-030", Severity.HIGH, " ; ".join(problems) + ".")
    return ok("R-S1-030", Severity.HIGH, "Fournisseur et importateur conformes aux fiches.")


def r_s1_031_totals(i: Stage1Input) -> Result:
    p = i.proforma
    if p is None or p.total is None or not p.lines:
        return needs("R-S1-031", Severity.HIGH, "Lignes ou total du proforma non lus.")
    s = sum((l.quantity * l.unit_price for l in p.lines), Decimal("0")).quantize(Decimal("0.01"))
    diff = (s - p.total).copy_abs()
    if diff <= Decimal("0.01"):
        return ok("R-S1-031", Severity.HIGH, f"Somme des lignes {s} = total {p.total}.")
    return fail("R-S1-031", Severity.HIGH, f"Somme des lignes {s} différente du total {p.total} (écart {diff}).",
                Evidence(f"Proforma {p.number}", "Total", str(p.total)))


def r_s1_032_terms(i: Stage1Input) -> Result:
    p = i.proforma
    if p is None:
        return needs("R-S1-032", Severity.HIGH, "Proforma absent.")
    problems = []
    if (p.currency or "").upper() not in ALLOWED_CURRENCIES:
        problems.append(f"devise « {p.currency} » absente ou non reconnue")
    if (p.incoterm or "").upper() not in ALLOWED_INCOTERMS:
        problems.append(f"Incoterm « {p.incoterm} » absent ou non reconnu")
    if not p.named_place:
        problems.append("lieu de l'Incoterm absent")
    if problems:
        return fail("R-S1-032", Severity.HIGH, "Proforma : " + ", ".join(problems) + ".")
    return ok("R-S1-032", Severity.HIGH, f"Devise {p.currency}, Incoterm {p.incoterm} {p.named_place}.")


def r_s1_033_dates(i: Stage1Input) -> Result:
    p = i.proforma
    if p is None or p.issued_on is None:
        return needs("R-S1-033", Severity.HIGH, "Date du proforma non lue.")
    if p.issued_on > i.as_of:
        return fail("R-S1-033", Severity.HIGH, f"Proforma daté du {p.issued_on:%d/%m/%Y}, dans le futur.")
    if p.valid_until and p.valid_until < i.as_of:
        return fail("R-S1-033", Severity.HIGH, f"Proforma expiré le {p.valid_until:%d/%m/%Y}.")
    return ok("R-S1-033", Severity.HIGH, f"Proforma du {p.issued_on:%d/%m/%Y}" + (f", valable jusqu'au {p.valid_until:%d/%m/%Y}." if p.valid_until else "."))


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


RESALE_ONLY = (r_s1_010_net_equity, r_s1_011_encours, r_s1_012_statements)
ALWAYS = (r_s1_002_completeness, r_s1_030_identity, r_s1_031_totals, r_s1_032_terms, r_s1_033_dates, r_s1_001_chronology)


def evaluate(i: Stage1Input) -> list[Result]:
    rules = list(ALWAYS)
    if i.category == "resale_as_is":
        rules[1:1] = RESALE_ONLY
    return [rule(i) for rule in rules]

from datetime import date
from decimal import Decimal

from app.rules import micro, stage1
from app.rules.base import Outcome, input_hash

D = Decimal


def base_input(**kw):
    pf = stage1.Proforma(
        number="NSW-2026-118", issued_on=date(2026, 3, 2), valid_until=date(2026, 4, 2), currency="EUR", incoterm="FOB",
        named_place="Ningbo", total=D("50000.00"), importer_name="SARL Atlas Équipement", importer_nif="000216099012345",
        supplier_name="Ningbo Steelware Co., Ltd",
        lines=(stage1.ProformaLine("Casseroles", D("1200"), D("12.50")), stage1.ProformaLine("Poêles", D("800"), D("16.25")),
               stage1.ProformaLine("Cocottes", D("400"), D("31.00")), stage1.ProformaLine("Ustensiles", D("1000"), D("9.60"))),
    )
    v = dict(
        as_of=date(2026, 3, 10), category="resale_as_is", company_name="SARL Atlas Équipement", company_nif="000216099012345",
        supplier_name="Ningbo Steelware Co., Ltd", required_documents=("proforma", "rc", "balance_sheet"),
        present_documents=("proforma", "rc", "balance_sheet"), proforma=pf, net_equity=D("62400000"), share_capital=D("20000000"),
        declared_banks=("A", "B"), encours=(stage1.Encours("A", date(2026, 2, 28), D("41300000")), stage1.Encours("B", date(2026, 2, 27), D("17600000"))),
    )
    v.update(kw)
    return stage1.Stage1Input(**v)


def by_rule(results):
    return {r.rule: r for r in results}


def test_clean_dossier_passes_everything_but_waits_for_domiciliation():
    r = by_rule(stage1.evaluate(base_input()))
    assert all(r[k].outcome == Outcome.PASS for k in ("R-S1-002", "R-S1-010", "R-S1-011", "R-S1-012", "R-S1-030", "R-S1-031", "R-S1-032", "R-S1-033"))
    assert r["R-S1-001"].outcome == Outcome.NEEDS_INPUT
    assert "94.4 %" in r["R-S1-011"].message


def test_chronology_lock_blocks_bl_before_or_on_domiciliation():
    t = (stage1.TransportDate("Connaissement", "bl", date(2026, 3, 12)),)
    blocked = by_rule(stage1.evaluate(base_input(domiciliation_date=date(2026, 3, 14), transport_dates=t)))["R-S1-001"]
    assert blocked.outcome == Outcome.FAIL and blocked.is_blocking_open
    same_day = (stage1.TransportDate("Connaissement", "bl", date(2026, 3, 14)),)
    assert by_rule(stage1.evaluate(base_input(domiciliation_date=date(2026, 3, 14), transport_dates=same_day)))["R-S1-001"].outcome == Outcome.FAIL
    later = (stage1.TransportDate("Connaissement", "bl", date(2026, 3, 18)),)
    assert by_rule(stage1.evaluate(base_input(domiciliation_date=date(2026, 3, 14), transport_dates=later)))["R-S1-001"].outcome == Outcome.PASS


def test_encours_missing_bank_needs_input_and_over_ratio_fails():
    one = (stage1.Encours("A", date(2026, 2, 28), D("41300000")),)
    assert by_rule(stage1.evaluate(base_input(encours=one)))["R-S1-011"].outcome == Outcome.NEEDS_INPUT
    over = (stage1.Encours("A", date(2026, 2, 28), D("50000000")), stage1.Encours("B", date(2026, 2, 27), D("12400001")))
    assert by_rule(stage1.evaluate(base_input(encours=over)))["R-S1-011"].outcome == Outcome.FAIL
    exact = (stage1.Encours("A", date(2026, 2, 28), D("50000000")), stage1.Encours("B", date(2026, 2, 27), D("12400000")))
    assert by_rule(stage1.evaluate(base_input(encours=exact)))["R-S1-011"].outcome == Outcome.PASS


def test_net_equity_below_capital_fails():
    assert by_rule(stage1.evaluate(base_input(net_equity=D("19999999.99"))))["R-S1-010"].outcome == Outcome.FAIL


def test_financial_rules_only_for_resale_as_is():
    rules = {r.rule for r in stage1.evaluate(base_input(category="equipment"))}
    assert not {"R-S1-010", "R-S1-011", "R-S1-012"} & rules


def test_proforma_checks():
    bad_total = base_input(proforma=base_input().proforma.__class__(**{**base_input().proforma.__dict__, "total": D("49999.00")}))
    assert by_rule(stage1.evaluate(bad_total))["R-S1-031"].outcome == Outcome.FAIL
    bad_nif = base_input(proforma=base_input().proforma.__class__(**{**base_input().proforma.__dict__, "importer_nif": "0002160990123456789"}))
    assert by_rule(stage1.evaluate(bad_nif))["R-S1-030"].outcome == Outcome.FAIL
    expired = base_input(as_of=date(2026, 4, 3))
    assert by_rule(stage1.evaluate(expired))["R-S1-033"].outcome == Outcome.FAIL
    no_incoterm = base_input(proforma=base_input().proforma.__class__(**{**base_input().proforma.__dict__, "incoterm": None}))
    assert by_rule(stage1.evaluate(no_incoterm))["R-S1-032"].outcome == Outcome.FAIL


def test_nif_accepts_15_or_20_digits():
    assert stage1.NIF_RE.match("0" * 15) and stage1.NIF_RE.match("0" * 20)
    assert not stage1.NIF_RE.match("0" * 19) and not stage1.NIF_RE.match("0" * 16)


def test_same_input_same_hash_same_results():
    a, b = base_input(), base_input()
    assert input_hash(a) == input_hash(b)
    assert stage1.evaluate(a) == stage1.evaluate(b)


def micro_input(**kw):
    v = dict(
        card_valid_until=date(2030, 5, 11), activity_code="080101", authorisation_valid_until=date(2027, 2, 10), cnas=True, bea_account=True,
        trip_start=date(2026, 12, 8), trip_end=date(2026, 12, 12), trips_in_month=1,
        goods=(micro.Good("Robes", 120, D("606800"), "bea_card", "textile"), micro.Good("Coques", 600, D("221400"), "bea_card", "accessories")),
    )
    v.update(kw)
    return micro.MicroInput(**v)


def test_micro_clean_trip():
    r = by_rule(micro.evaluate(micro_input(declared_at=date(2026, 12, 11), entry_on=date(2026, 12, 12))))
    assert all(x.outcome == Outcome.PASS for x in r.values())


def test_micro_limits():
    assert by_rule(micro.evaluate(micro_input(trips_in_month=3)))["R-M-003"].outcome == Outcome.FAIL
    big = (micro.Good("Lot", 1, D("1800000.01"), "bea_card", "textile"),)
    assert by_rule(micro.evaluate(micro_input(goods=big)))["R-M-002"].outcome == Outcome.FAIL
    assert by_rule(micro.evaluate(micro_input(authorisation_valid_until=date(2026, 12, 1))))["R-M-001"].outcome == Outcome.FAIL


def test_micro_goods_screening():
    goods = (micro.Good("Crème", 200, D("90200"), "bea_card", "pharmaceutical"),
             micro.Good("Chocolat", 150, D("73800"), "bea_card", "food", shelf_life_ratio=D("0.40")),
             micro.Good("Montres", 40, D("213200"), "third_party", "accessories"))
    r = by_rule(micro.evaluate(micro_input(goods=goods)))
    assert r["R-M-005"].outcome == Outcome.FAIL and r["R-M-007"].outcome == Outcome.FAIL and r["R-M-004"].outcome == Outcome.FAIL


def test_micro_late_declaration_fails():
    assert by_rule(micro.evaluate(micro_input(declared_at=date(2026, 12, 13), entry_on=date(2026, 12, 12))))["R-M-008"].outcome == Outcome.FAIL


def test_micro_taxes():
    t = micro.taxes(micro_input(goods=(micro.Good("Lot", 1, D("1000000"), "bea_card", "textile"),)))
    assert t["duty"] == D("50000")
    assert t["ifu"] == D("6825")  # 0.5 % x (1 000 000 + 50 000) x 1.30

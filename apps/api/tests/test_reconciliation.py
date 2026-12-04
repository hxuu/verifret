import pytest
from pydantic import ValidationError

from app.rules.reconciliation import FieldRef, MarkCheck, Observation, RulePlan, WeightCheck, evaluate


GROSS = FieldRef(side="exporter", field="gross_weight")
NET = FieldRef(side="importer", field="net_weight")
PACKAGING = FieldRef(side="importer", field="packaging_weight")
STAMP = FieldRef(side="exporter", field="stamp_present")
SIGNATURE = FieldRef(side="exporter", field="signature_present")
WEIGHT = RulePlan(checks=(WeightCheck(op="weight_matches_sum", total=GROSS, parts=(NET, PACKAGING)),))


def observed(ref, value, evidence="fixture", confirmed=True):
    return Observation(ref=ref, value=value, evidence=evidence, confirmed=confirmed)


@pytest.mark.parametrize(("gross", "status"), [("1005", "pass"), ("1005.01", "fail")])
def test_weight_compares_against_two_confirmed_fields(gross, status):
    records = (observed(GROSS, gross, "packing.pdf, p1"), observed(NET, "960", "order.xlsx, B3"),
               observed(PACKAGING, "40", "order.xlsx, C3"))
    result, = evaluate(WEIGHT, records)
    assert result.status == status
    assert result.evidence == records


def test_unconfirmed_input_cannot_pass():
    records = (observed(GROSS, "1040"), observed(NET, "960"), observed(PACKAGING, "40", confirmed=False))
    result, = evaluate(WEIGHT, records)
    assert result.status == "needs_input"
    assert result.missing == (PACKAGING,)


def test_stamp_and_signature_are_independent():
    plan = RulePlan(checks=(MarkCheck(op="mark_present", mark=STAMP), MarkCheck(op="mark_present", mark=SIGNATURE)))
    assert [item.status for item in evaluate(plan, (observed(STAMP, "absent"), observed(SIGNATURE, "present")))] == [
        "fail", "pass",
    ]


def test_rule_language_rejects_paths_and_duplicates():
    with pytest.raises(ValidationError):
        RulePlan.model_validate({"checks": [{"op": "mark_present", "mark": STAMP.model_dump()}], "file": "private.pdf"})
    with pytest.raises(ValidationError):
        WeightCheck(op="weight_matches_sum", total=GROSS, parts=(NET, NET))

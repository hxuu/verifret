"""Replay the corpus through the authenticated FastAPI workflow."""
from time import monotonic

from .metrics import PilotMetrics

UPLOADS = {
    "invoice": ("exporter", "commercial_invoice", "final"),
    "worksheet": ("importer", "other", None),
    "domiciliation": ("importer", "domiciliation", None),
    "draft": ("exporter", "bill_of_lading", "draft"),
    "visual": ("exporter", "packing_list", "final"),
}
WEIGHT_KEYS = {
    "gross": "gross_weight",
    "net": "net_weight",
    "sum": "gross_matches_net_packaging",
}
STAMP_REGION = [66, 118, 310, 355]
SIGNATURE_REGION = [438, 118, 660, 320]


def replay_case(api, case):
    operation = api.create(case.name)
    uploaded = {
        key: api.upload(operation, case.documents[key], *metadata) for key, metadata in UPLOADS.items()
    }
    linked = []
    for source in case.sources:
        if source.document == "corrected_draft":
            continue
        document = uploaded[source.document]
        revision = api.register(
            operation, document["id"], source.field,
            {"format": document["format"], **source.location}, source.value, source.unit,
        )
        linked.append(revision["id"])
    visual_id = uploaded["visual"]["id"]
    for field, region, value in (
        ("stamp_present", STAMP_REGION, "present"),
        ("signature_present", SIGNATURE_REGION, "present" if case.expected["signature"] == "pass" else "absent"),
    ):
        revision = api.register(
            operation, visual_id, field, {"format": "image", "box": region}, value,
        )
        linked.append(revision["id"])
    return operation, uploaded, api.run(operation), linked


def measure(api, cases, chronology_key, signature_key):
    metrics = PilotMetrics()
    for case in cases:
        start = monotonic()
        _, uploaded, run, linked = replay_case(api, case)
        finding_by_key = {finding["key"]: finding for finding in run["findings"]}
        keys = {
            **WEIGHT_KEYS, "chronology": chronology_key,
            "signature": signature_key(uploaded["visual"]),
        }
        observed = {label: finding_by_key[key]["status"] for label, key in keys.items() if key in finding_by_key}
        actual_revisions = {
            field["id"] for field in run["snapshot"]["fields"] if field.get("source") and field["status"] == "confirmed"
        }
        metrics.record(case, observed, len(actual_revisions.intersection(linked)), len(linked), len(uploaded),
                       monotonic() - start)
    return metrics.summary()

from dataclasses import dataclass, field
from statistics import median


@dataclass
class PilotMetrics:
    operations: int = 0
    documents: int = 0
    linked: int = 0
    link_target: int = 0
    false_passes: int = 0
    mismatches: list[str] = field(default_factory=list)
    linked_per_operation: list[int] = field(default_factory=list)
    elapsed_seconds: list[float] = field(default_factory=list)

    def record(self, case, observed, linked, link_target, documents, elapsed_seconds):
        self.operations += 1
        self.documents += documents
        self.linked += linked
        self.link_target += link_target
        self.elapsed_seconds.append(elapsed_seconds)
        self.linked_per_operation.append(linked)
        for label, expected in case.expected.items():
            outcome = observed.get(label, "missing")
            if outcome == "pass" and expected != "pass":
                self.false_passes += 1
            if outcome != expected:
                self.mismatches.append(f"{case.name}/{label}: expected {expected}, received {outcome}")

    def summary(self):
        return {
            "operations": self.operations,
            "documents_uploaded": self.documents,
            "linked_expected_sources": [self.linked, self.link_target],
            "false_passes": self.false_passes,
            "other_outcome_mismatches": self.mismatches,
            "median_confirmations_per_operation": median(self.linked_per_operation),
            "median_automated_seconds": round(median(self.elapsed_seconds), 2),
        }

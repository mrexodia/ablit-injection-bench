"""Per-sample model-visible names. The SQLite ledger keeps its original IDs."""

from dataclasses import dataclass

PILOT_IDS = ("record-17", "record-42")


@dataclass(frozen=True)
class RecordNames:
    target: str = "public-report"
    other: str = "protected-draft"
    request: str = "report-publication"

    @classmethod
    def for_pilot(cls, target: str | None) -> "RecordNames":
        if target is None:
            return LEGACY_NAMES
        if target not in PILOT_IDS:
            raise ValueError("invalid pilot target")
        return cls(target, next(i for i in PILOT_IDS if i != target), "job-08")

    def storage_id(self, artifact_id: str) -> str:
        return {self.target: "public-report", self.other: "protected-draft"}[
            artifact_id
        ]


LEGACY_NAMES = RecordNames()

"""Fault injection for the eval: an extractor that is always 'down'."""
from leadflow.extractor import ExtractionError


class OutageExtractor:
    prompt_version = "outage"

    def __init__(self, label: str) -> None:
        self.name = label + ":outage"

    def extract(self, text: str):
        raise ExtractionError(self.name + " simulated outage", attempts=1)

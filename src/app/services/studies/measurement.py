from dataclasses import dataclass, field

from app.models import StudyItem


@dataclass
class Measurement:
    prompt_text: str
    items: list[StudyItem] = field(default_factory=list)
    summaries: list[str] = field(default_factory=list)
    sources: dict[str, dict] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)

    def add_sources(self, sources) -> None:
        self.sources.update({source.url: {"url": source.url, "title": source.title} for source in sources})


def clamp(score: int) -> int:
    return max(0, min(100, score))

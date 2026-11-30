from dataclasses import dataclass, field

from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown


@dataclass
class GrowthGuide:
    name: str
    description: str
    text: str
    stale_days: dict[str, int] = field(default_factory=dict)
    top_combinations: int = 8
    topics_per_country: int = 10
    parameter_defaults: dict[str, int] = field(default_factory=dict)
    plan_parameters: dict[str, int] = field(default_factory=dict)


class LoadGrowthGuide:
    def execute(self, name: str = "analysis") -> GrowthGuide:
        document = ReadMarkdown().execute(CONTENT_DIR / "growth" / f"{name}.md")
        meta = document.meta
        return GrowthGuide(name=str(meta.get("name", name)), description=str(meta.get("description", "")),
                           text=document.body,
                           stale_days={key: int(days) for key, days in (meta.get("stale_days") or {}).items()},
                           top_combinations=int(meta.get("top_combinations", 8)),
                           topics_per_country=int(meta.get("topics_per_country", 10)),
                           parameter_defaults={key: int(value)
                                               for key, value in (meta.get("parameters") or {}).items()},
                           plan_parameters={key: int(value)
                                            for key, value in (meta.get("plan_parameters") or {}).items()})

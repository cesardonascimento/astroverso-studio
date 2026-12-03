from dataclasses import dataclass, field

from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.services.studies.invalid_study import InvalidStudy
from app.services.studies.load_money_first import LoadMoneyFirst


@dataclass
class Scale:
    levels: list[tuple[str, int]]
    text: str

    def level_for(self, score: int) -> str:
        return next(name for name, minimum in reversed(self.levels) if score >= minimum)


@dataclass
class StudyPrompt:
    view: str
    name: str
    description: str
    text: str
    scale: Scale
    system: str = ""
    subjects: list[str] = field(default_factory=list)
    options_source: str = ""
    default_country: str = ""
    defaults: list[str] = field(default_factory=list)
    parameter_defaults: dict = field(default_factory=dict)
    weights: dict = field(default_factory=dict)
    top: int = 0
    money_margin: int = 100


class LoadStudyPrompt:
    def execute(self, view: str) -> StudyPrompt:
        path = CONTENT_DIR / "studies" / f"{view}.md"
        if not path.exists():
            raise InvalidStudy(f"visão de estudo desconhecida: {view}")
        document = ReadMarkdown().execute(path)
        scale = ReadMarkdown().execute(CONTENT_DIR / "studies" / "scale.md")
        levels = sorted(((str(name), int(minimum)) for name, minimum in scale.meta["levels"].items()),
                        key=lambda level: level[1])
        return StudyPrompt(view=view, name=str(document.meta.get("name", view)),
                           description=str(document.meta.get("description", "")), text=document.body,
                           scale=Scale(levels=levels, text=scale.body),
                           system=f"{document.body}\n\n{LoadMoneyFirst().execute()}\n\n## Escala\n{scale.body}",
                           subjects=self._list(document.meta.get("subjects", "")),
                           options_source=str(document.meta.get("options", "")),
                           default_country=str(document.meta.get("default_country", "")),
                           defaults=self._list(document.meta.get("default", "")),
                           parameter_defaults=dict(document.meta.get("parameters") or {}),
                           weights=dict(document.meta.get("weights") or {}),
                           top=int(document.meta.get("top", 0) or 0),
                           money_margin=int(document.meta.get("money_margin", 100)))

    def _list(self, value) -> list[str]:
        return [item.strip() for item in str(value).split(",") if item.strip()]

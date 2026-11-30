from dataclasses import dataclass, field

from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.services.studies.invalid_study import InvalidStudy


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
    subjects: list[str] = field(default_factory=list)


class LoadStudyPrompt:
    def execute(self, view: str) -> StudyPrompt:
        path = CONTENT_DIR / "studies" / f"{view}.md"
        if not path.exists():
            raise InvalidStudy(f"visão de estudo desconhecida: {view}")
        document = ReadMarkdown().execute(path)
        scale = ReadMarkdown().execute(CONTENT_DIR / "studies" / "scale.md")
        levels = sorted(((str(name), int(minimum)) for name, minimum in scale.meta["levels"].items()),
                        key=lambda level: level[1])
        subjects = [item.strip() for item in str(document.meta.get("subjects", "")).split(",") if item.strip()]
        return StudyPrompt(view=view, name=str(document.meta.get("name", view)),
                           description=str(document.meta.get("description", "")), text=document.body,
                           scale=Scale(levels=levels, text=scale.body), subjects=subjects)

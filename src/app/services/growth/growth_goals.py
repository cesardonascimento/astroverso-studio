from dataclasses import dataclass

from app.config import CONTENT_DIR
from app.lib.content import ListMarkdown


@dataclass
class GrowthGoal:
    key: str
    name: str
    description: str
    text: str
    order: int


class ListGrowthGoals:
    def execute(self) -> list[GrowthGoal]:
        documents = ListMarkdown().execute(CONTENT_DIR / "growth" / "goals")
        goals = [GrowthGoal(key=document.path.stem, name=str(document.meta.get("name", document.path.stem)),
                            description=str(document.meta.get("description", "")), text=document.body,
                            order=int(document.meta.get("order", 99)))
                 for document in documents]
        return sorted(goals, key=lambda goal: (goal.order, goal.name))

from dataclasses import dataclass, field

from app.services.categories.rank_category_combinations import CategoryOverview

UNGROUPED = "Sem categoria"


@dataclass
class CategoryGroup:
    name: str
    description: str = ""
    overviews: list[CategoryOverview] = field(default_factory=list)

    @property
    def best(self) -> int:
        return max((overview.best for overview in self.overviews), default=-1)

    @property
    def topics(self) -> int:
        return sum(overview.topics for overview in self.overviews)


class GroupCategoryOverviews:
    def execute(self, overviews: list[CategoryOverview]) -> list[CategoryGroup]:
        groups: dict[str, CategoryGroup] = {}
        for overview in overviews:
            parent = overview.category.parent
            name = parent.name if parent else UNGROUPED
            group = groups.setdefault(name, CategoryGroup(name=name, description=parent.description if parent else ""))
            group.overviews.append(overview)
        return sorted(groups.values(), key=lambda group: (group.name == UNGROUPED, -group.best, group.name))

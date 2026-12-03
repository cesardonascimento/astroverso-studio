from sqlalchemy.orm import Session

from app.services.categories.list_categories import ListCategories


class DescribeCategoryTree:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> str:
        groups: dict[str, list[str]] = {}
        for category in ListCategories(self.session).execute():
            parent = f"- {category.parent.slug}: {category.parent.name}" if category.parent else "- sem categoria"
            groups.setdefault(parent, []).append(f"  - {category.slug}: {category.name}")
        return "\n".join(line for parent in sorted(groups) for line in [parent, *groups[parent]])

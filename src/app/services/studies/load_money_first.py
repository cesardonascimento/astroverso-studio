from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown


class LoadMoneyFirst:
    def execute(self) -> str:
        document = ReadMarkdown().execute(CONTENT_DIR / "money_first.md")
        return f"## {document.meta.get('name', 'Dinheiro primeiro')}\n{document.body.strip()}"

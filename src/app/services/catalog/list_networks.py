from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.services.catalog.entries import Network, ThumbnailSpec
from app.services.catalog.list_strategies import ListStrategies


class ListNetworks:
    def execute(self) -> list[Network]:
        directory = CONTENT_DIR / "networks"
        return [self._load(path.parent.name, path) for path in sorted(directory.glob("*/network.md"))]

    def _load(self, network_id: str, path) -> Network:
        document = ReadMarkdown().execute(path)
        meta = document.meta
        return Network(id=network_id, name=str(meta.get("name", network_id)),
                       min_duration_s=int(meta.get("min_duration_s", 15)),
                       max_duration_s=int(meta.get("max_duration_s", 60)), hashtags=str(meta.get("hashtags", "")),
                       caption=str(meta.get("caption", "")), subtitle_preset=str(meta.get("subtitle_preset", "")),
                       layout=str(meta.get("layout", "auto")), guidance=document.body,
                       setup=self._setup(path.parent / "setup.md"),
                       thumbnail=self._thumbnail(path.parent / "thumbnail.md"),
                       strategies=ListStrategies().execute(network_id))

    def _setup(self, path) -> str:
        return ReadMarkdown().execute(path).body if path.exists() else ""

    def _thumbnail(self, path) -> ThumbnailSpec | None:
        if not path.exists():
            return None
        document = ReadMarkdown().execute(path)
        meta = document.meta
        return ThumbnailSpec(width=int(meta.get("width", 1280)), height=int(meta.get("height", 720)),
                             min_width=int(meta.get("min_width", 640)),
                             max_bytes=int(meta.get("max_bytes", 2_000_000)),
                             formats=[str(item) for item in meta.get("formats", ["jpg"])], guidance=document.body)

from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import MediaItem, MediaState
from app.services.acervo.acervo_path import clean_path, parent_of

ORIENTATIONS = ("vertical", "horizontal", "square")
DURATIONS = ("short", "medium", "long")
MOMENT_TEXT = ("coalesce(moment->>'title', '') || ' ' || coalesce(moment->>'description', '') || ' ' || "
               "coalesce(moment->>'tags', '')")
ITEM_TEXT = ("coalesce(title, '') || ' ' || coalesce(description, '') || ' ' || coalesce(tags::text, '') || ' ' || "
             "coalesce(transcript, '') || ' ' || coalesce((SELECT string_agg(" + MOMENT_TEXT + ", ' ') "
             "FROM jsonb_array_elements(moments) AS moment), '')")
SEARCH = text(f"""
    WITH query AS (SELECT websearch_to_tsquery('portuguese', unaccent(:text)) AS terms)
    SELECT media_items.id,
           ts_rank(to_tsvector('portuguese', unaccent({ITEM_TEXT})), query.terms) AS rank,
           ARRAY(SELECT position - 1 FROM jsonb_array_elements(moments) WITH ORDINALITY AS moments_list(moment, position)
                 WHERE to_tsvector('portuguese', unaccent({MOMENT_TEXT})) @@ query.terms) AS matched
    FROM media_items, query
    WHERE state = :done
      AND to_tsvector('portuguese', unaccent({ITEM_TEXT})) @@ query.terms
      AND (:kind = '' OR kind = :kind)
      AND (:folder = '' OR path LIKE :folder_prefix ESCAPE '\\')
      AND (:orientation = '' OR (width IS NOT NULL AND height IS NOT NULL AND CASE :orientation
            WHEN 'vertical' THEN height > width * 1.05
            WHEN 'horizontal' THEN width > height * 1.05
            ELSE abs(width - height) <= greatest(width, height) * 0.05 END))
      AND (:duration = '' OR (duration IS NOT NULL AND CASE :duration
            WHEN 'short' THEN duration <= 10
            WHEN 'medium' THEN duration > 10 AND duration <= 60
            ELSE duration > 60 END))
    ORDER BY rank DESC, path
    LIMIT :limit
""")


@dataclass(frozen=True)
class AcervoQuery:
    text: str
    kind: str = ""
    orientation: str = ""
    duration: str = ""
    folder: str = ""


@dataclass
class SearchHit:
    item: MediaItem
    moments: list[dict] = field(default_factory=list)

    @property
    def folder(self) -> str:
        return parent_of(self.item.path)

    @property
    def name(self) -> str:
        return self.item.path.rsplit("/", 1)[-1]


class SearchAcervo:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, query: AcervoQuery, limit: int = 60) -> list[SearchHit]:
        if not query.text.strip():
            return []
        folder = clean_path(query.folder)
        escaped = folder.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        rows = self.session.execute(SEARCH, {
            "text": query.text.strip(), "done": MediaState.DONE, "kind": query.kind,
            "orientation": query.orientation if query.orientation in ORIENTATIONS else "",
            "duration": query.duration if query.duration in DURATIONS else "",
            "folder": folder, "folder_prefix": f"{escaped}/%", "limit": limit}).all()
        items = {item.id: item for item in self.session.query(MediaItem).filter(
            MediaItem.id.in_([row.id for row in rows]))}
        return [SearchHit(items[row.id], [{**items[row.id].moments[index], "index": index} for index in row.matched])
                for row in rows]

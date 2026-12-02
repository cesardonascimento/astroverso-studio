from html.parser import HTMLParser
from urllib.parse import urljoin

import httpx

MEDIA_TYPES = ("video/", "image/", "audio/")
MAX_PAGE_BYTES = 2 * 1024 ** 2


class PageMediaNotFound(RuntimeError):
    pass


class FindPageMedia:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client

    def execute(self, url: str) -> str:
        client = self.client or httpx.Client(timeout=15, follow_redirects=True,
                                             headers={"User-Agent": "Mozilla/5.0"})
        try:
            with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    raise PageMediaNotFound(f"a página respondeu {response.status_code}")
                content_type = response.headers.get("content-type", "").lower()
                if content_type.startswith(MEDIA_TYPES):
                    return str(response.url)
                page = self._read(response)
                final_url = str(response.url)
        except httpx.HTTPError as error:
            raise PageMediaNotFound(f"não consegui abrir a página ({error.__class__.__name__})") from error
        finally:
            if self.client is None:
                client.close()
        parser = MediaTags()
        parser.feed(page)
        found = parser.media()
        if not found:
            raise PageMediaNotFound("não achei vídeo, imagem nem áudio na página")
        return urljoin(final_url, found)

    def _read(self, response: httpx.Response) -> str:
        chunks, size = [], 0
        for chunk in response.iter_bytes():
            chunks.append(chunk)
            size += len(chunk)
            if size >= MAX_PAGE_BYTES:
                break
        return b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")


class MediaTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags: list[str] = []
        self.meta: dict[str, str] = {}
        self.inside: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag in ("video", "audio"):
            self.inside = tag
            if values.get("src"):
                self.tags.append(values["src"])
        elif tag == "source" and self.inside and values.get("src"):
            self.tags.append(values["src"])
        elif tag == "meta":
            name = values.get("property") or values.get("name") or ""
            if name.startswith("og:") and values.get("content"):
                self.meta.setdefault(name, values["content"])

    def handle_endtag(self, tag: str) -> None:
        if tag == self.inside:
            self.inside = None

    def media(self) -> str:
        if self.tags:
            return self.tags[0]
        for name in ("og:video:secure_url", "og:video:url", "og:video", "og:audio:secure_url", "og:audio"):
            if self.meta.get(name):
                return self.meta[name]
        if not self.meta.get("og:type", "").startswith("video"):
            return self.meta.get("og:image", "")
        return ""

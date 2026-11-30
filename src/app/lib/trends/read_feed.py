import xml.etree.ElementTree as ElementTree

import httpx

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) studio"


class ReadFeed:
    def execute(self, url: str, timeout: float = 20.0) -> ElementTree.Element:
        response = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout, follow_redirects=True)
        response.raise_for_status()
        return ElementTree.fromstring(response.content)

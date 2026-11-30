import xml.etree.ElementTree as ElementTree

from app.lib.trends.entries import Headline
from app.lib.trends.read_feed import ReadFeed

FEED_URL = "https://news.google.com/rss?hl={language}&gl={country}&ceid={country}:{edition}"
EDITIONS = {
    "AR": ("es-419", "es-419"), "AT": ("de", "de"), "AU": ("en-AU", "en"), "BE": ("fr", "fr"),
    "BR": ("pt-BR", "pt-419"), "CA": ("en-CA", "en"), "CH": ("de", "de"), "CL": ("es-419", "es-419"),
    "CO": ("es-419", "es-419"),
    "CZ": ("cs", "cs"), "DE": ("de", "de"), "EG": ("ar", "ar"), "ES": ("es", "es"), "FR": ("fr", "fr"),
    "GB": ("en-GB", "en"), "GR": ("el", "el"), "HU": ("hu", "hu"), "ID": ("id", "id"), "IE": ("en-IE", "en"),
    "IL": ("he", "he"), "IN": ("en-IN", "en"), "IT": ("it", "it"), "JP": ("ja", "ja"), "KR": ("ko", "ko"),
    "MX": ("es-419", "es-419"), "MY": ("en-MY", "en"), "NG": ("en-NG", "en"), "NL": ("nl", "nl"),
    "NO": ("no", "no"), "NZ": ("en-NZ", "en"), "PE": ("es-419", "es-419"), "PH": ("en-PH", "en"),
    "PL": ("pl", "pl"), "PT": ("pt-PT", "pt-150"), "RO": ("ro", "ro"), "SA": ("ar", "ar"), "SE": ("sv", "sv"),
    "SG": ("en-SG", "en"), "TH": ("th", "th"), "TR": ("tr", "tr"), "TW": ("zh-TW", "zh-Hant"), "UA": ("uk", "uk"),
    "US": ("en-US", "en"), "VN": ("vi", "vi"), "ZA": ("en-ZA", "en"),
}


class FetchNewsHeadlines:
    def __init__(self, read_feed: ReadFeed | None = None):
        self.read_feed = read_feed or ReadFeed()

    def execute(self, country: str) -> list[Headline]:
        if country not in EDITIONS:
            return []
        language, edition = EDITIONS[country]
        url = FEED_URL.format(language=language, country=country, edition=edition)
        return self.parse(self.read_feed.execute(url))

    def parse(self, root: ElementTree.Element) -> list[Headline]:
        return [Headline(title=(item.findtext("title") or "").strip(), url=(item.findtext("link") or "").strip(),
                         source=(item.findtext("source") or "").strip(),
                         published=(item.findtext("pubDate") or "").strip())
                for item in root.iter("item")]

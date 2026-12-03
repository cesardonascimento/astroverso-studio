from dataclasses import asdict, dataclass, field

from app.dependencies import news_search, video_search
from app.lib.trends import EDITIONS, Headline
from app.lib.youtube import PopularVideo
from app.services.studies.collect_trend_signals import FEED_ERRORS

MAX_NEWS = 15
MAX_VIDEOS = 10


@dataclass
class NicheSignals:
    term: str
    news: list[Headline] = field(default_factory=list)
    videos: list[PopularVideo] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_text(self) -> str:
        lines = [f"Notícias do Google Notícias do país sobre \"{self.term}\" nos últimos 30 dias:"]
        lines += [f"- {headline.title} ({headline.source}, {headline.published})" for headline in self.news]
        if not self.news:
            lines.append("- nenhuma ou indisponível")
        if self.videos:
            lines.append(f"Vídeos mais vistos da busca \"{self.term}\" no YouTube do país nos últimos 90 dias "
                         "(YouTube Data API, dado oficial):")
            lines += [f"- {video.title} · {video.channel} · {video.views} visualizações · {video.likes} curtidas · "
                      f"{video.comments} comentários · publicado em {video.published} · {video.url}"
                      for video in self.videos]
        return "\n".join(lines)

    def as_record(self) -> dict:
        return {"term": self.term, "news": [asdict(headline) for headline in self.news],
                "videos": [asdict(video) for video in self.videos], "errors": self.errors}


class CollectNicheSignals:
    def execute(self, term: str, country: str) -> NicheSignals:
        signals = NicheSignals(term=term)
        try:
            signals.news = news_search().execute(term, country)[:MAX_NEWS]
        except FEED_ERRORS as error:
            signals.errors.append(f"Google Notícias ({country}): {error}")
        youtube = video_search()
        if youtube is not None:
            try:
                signals.videos = youtube.execute(term, country, EDITIONS.get(country, ("en", "en"))[0])[:MAX_VIDEOS]
            except FEED_ERRORS as error:
                signals.errors.append(f"YouTube Data API ({country}): {error}")
        return signals

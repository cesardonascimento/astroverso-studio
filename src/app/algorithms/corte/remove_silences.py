from app.lib.media import Segment, Word

MAX_PADDING_S = 0.12


class RemoveSilences:
    def execute(self, segments: list[Segment], words: list[Word], min_pause: float) -> list[Segment]:
        if min_pause <= 0:
            return segments
        padding = min(MAX_PADDING_S, min_pause / 3)
        return [piece for segment in segments for piece in self._split(segment, words, min_pause, padding)]

    def _split(self, segment: Segment, words: list[Word], min_pause: float, padding: float) -> list[Segment]:
        inside = [word for word in words if segment.start <= word.start < segment.end]
        if not inside:
            return [segment]
        start = inside[0].start - padding if inside[0].start - segment.start > min_pause else segment.start
        pieces = []
        for previous, following in zip(inside, inside[1:]):
            if following.start - previous.end > min_pause:
                pieces.append(Segment(start, previous.end + padding))
                start = following.start - padding
        last_end = min(inside[-1].end, segment.end)
        end = last_end + padding if segment.end - last_end > min_pause else segment.end
        pieces.append(Segment(start, end))
        return pieces

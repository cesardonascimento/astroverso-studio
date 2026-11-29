import re

from app.lib.media import Word

PAD_START, PAD_END = 0.10, 0.25
MAX_SENTENCE_EXTENSION_S = 4.0
SENTENCE_END = re.compile(r"[.!?…][\"'”»)]*$")


class SnapSegments:
    def execute(self, segments: list[dict], words: list[Word], source_duration: float,
                complete_sentences: bool = False) -> list[dict]:
        snapped = []
        for segment in segments:
            indexes = [index for index, word in enumerate(words)
                       if segment["start"] - 0.05 <= word.start < segment["end"] - 0.05]
            if not indexes:
                continue
            first, last = indexes[0], indexes[-1]
            if complete_sentences:
                last = self._sentence_end(words, last)
            snapped.append(self._snap(words, first, last, source_duration, segment.get("purpose", "")))
        for current, following in zip(snapped, snapped[1:]):
            if current["start"] < following["start"] < current["end"]:
                current["end"] = following["start"]
        return snapped

    def _sentence_end(self, words: list[Word], last: int) -> int:
        if SENTENCE_END.search(words[last].text):
            return last
        for index in range(last + 1, len(words)):
            if words[index].end - words[last].end > MAX_SENTENCE_EXTENSION_S:
                break
            if SENTENCE_END.search(words[index].text):
                return index
        return last

    def _snap(self, words: list[Word], first: int, last: int, source_duration: float, purpose: str) -> dict:
        start, end = words[first].start - PAD_START, words[last].end + PAD_END
        if first > 0:
            start = max(start, min(words[first - 1].end, words[first].start))
        if last + 1 < len(words):
            end = min(end, max(words[last + 1].start, words[last].end))
        return {"start": round(max(0.0, start), 3), "end": round(min(source_duration, end), 3), "purpose": purpose,
                "text_start": words[first].start, "text_end": words[last].end,
                "text": " ".join(word.text for word in words[first:last + 1])}


class KeepUnchangedSegments:
    def execute(self, segments: list[dict], previous: list[dict], words: list[Word],
                source_duration: float) -> list[dict]:
        result = []
        for segment in segments:
            same = next((old for old in previous
                         if abs(segment["start"] - old.get("text_start", old["start"])) < 0.4
                         and abs(segment["end"] - old.get("text_end", old["end"])) < 0.4), None)
            if same:
                result.append({**same, "purpose": segment.get("purpose") or same.get("purpose", "")})
            else:
                result.extend(SnapSegments().execute([segment], words, source_duration, complete_sentences=True))
        return result

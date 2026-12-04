from functools import lru_cache

from app.algorithms import ALGORITHMS
from app.algorithms.thumbnails import THUMBNAIL_ALGORITHMS
from app.services.acervo.request_description import DESCRIBE_STEP, DESCRIBE_TOOL
from app.services.thumbnails.channel_style import CUTOUT_REFERENCE_STEP, CUTOUT_REFERENCE_TOOL
from app.services.voice.voice_test import VOICE_TEST_STEP, VOICE_TEST_TOOL


@lru_cache
def gpu_steps() -> dict[str, str]:
    steps = {DESCRIBE_STEP: DESCRIBE_TOOL, CUTOUT_REFERENCE_STEP: CUTOUT_REFERENCE_TOOL,
             VOICE_TEST_STEP: VOICE_TEST_TOOL}
    for algorithm in ALGORITHMS.values():
        for step in [*algorithm.preparation, algorithm.planning, *algorithm.rendering]:
            if step.tool:
                steps[step.name] = step.tool
    for algorithm in THUMBNAIL_ALGORITHMS.values():
        for step in [*algorithm.steps, *algorithm.revisions]:
            if step.tool:
                steps[step.name] = step.tool
    return steps


def steps_of(tool: str) -> list[str]:
    return [name for name, owner in gpu_steps().items() if owner == tool]

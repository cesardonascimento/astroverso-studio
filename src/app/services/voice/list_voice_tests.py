from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, JobState
from app.services.voice.voice_test import ENGINES, VOICE_TEST_STEP

RECENT = 10


@dataclass(frozen=True)
class VoiceResult:
    engine: str
    label: str
    ready: bool
    error: str
    seconds: float | None
    cost_usd: str


@dataclass(frozen=True)
class VoiceTestRow:
    job_id: int
    text: str
    voice: str
    has_reference: bool
    pending: bool
    error: str
    results: list[VoiceResult]


class ListVoiceTests:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> list[VoiceTestRow]:
        jobs = self.session.scalars(select(Job).where(Job.step == VOICE_TEST_STEP).order_by(Job.id.desc())
                                    .limit(RECENT))
        return [self._row(job) for job in jobs]

    def _row(self, job: Job) -> VoiceTestRow:
        payload = job.payload
        done = payload.get("results") or {}
        results = [VoiceResult(engine, ENGINES[engine], bool(done.get(engine, {}).get("key")),
                               done.get(engine, {}).get("error", ""), done.get(engine, {}).get("seconds"),
                               done.get(engine, {}).get("cost_usd", ""))
                   for engine in payload.get("engines", []) if engine in ENGINES]
        pending = job.state in (JobState.QUEUED, JobState.RUNNING, JobState.HELD)
        error = job.last_error or "" if job.state == JobState.FAILED else ""
        return VoiceTestRow(job.id, payload.get("text", ""), payload.get("voice", ""),
                            bool(payload.get("reference_key")), pending, error, results)

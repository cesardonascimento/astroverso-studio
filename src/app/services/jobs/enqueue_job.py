from sqlalchemy.orm import Session

from app.models import Job, JobState


class EnqueueJob:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, generation_id: int | None, step: str, output_id: int | None = None,
                study_id: int | None = None, growth_analysis_id: int | None = None,
                account_plan_id: int | None = None, media_item_id: int | None = None,
                payload: dict | None = None, thumbnail_id: int | None = None, hold: bool = False,
                urgent: bool = False) -> Job:
        job = Job(generation_id=generation_id, output_id=output_id, study_id=study_id,
                  growth_analysis_id=growth_analysis_id, account_plan_id=account_plan_id,
                  media_item_id=media_item_id, thumbnail_id=thumbnail_id, step=step, payload=payload or {},
                  state=JobState.HELD if hold else JobState.QUEUED, urgent=urgent)
        self.session.add(job)
        return job


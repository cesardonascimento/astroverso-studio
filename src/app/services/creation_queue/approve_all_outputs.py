from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Output, OutputState
from app.services.outputs import ApproveOutput


class ApproveAllOutputs:
    def __init__(self, session: Session):
        self.session = session

    def execute(self) -> int:
        waiting = list(self.session.scalars(select(Output.id).where(Output.state == OutputState.AWAITING_APPROVAL)))
        for output_id in waiting:
            ApproveOutput(self.session).execute(output_id)
        self.session.flush()
        return len(waiting)

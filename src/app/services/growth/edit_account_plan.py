import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AccountPlan, PlanOrigin, PlanState
from app.services.catalog import ListStrategies
from app.services.growth.invalid_growth import InvalidGrowth


@dataclass
class PlanEdits:
    audience: str
    editorial_line: str
    videos_per_week: str
    strategies: list[str]
    phase_weeks: dict[int, str] = field(default_factory=dict)
    phase_videos: dict[int, str] = field(default_factory=dict)
    targets: dict[tuple[int, int], str] = field(default_factory=dict)


def _number(label: str, value: str, minimum: int = 1) -> int:
    text = str(value).strip().replace(".", "")
    if not text.isdigit() or int(text) < minimum:
        raise InvalidGrowth(f"{label}: use um número a partir de {minimum}")
    return int(text)


class EditAccountPlan:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, account_id: int, edits: PlanEdits) -> AccountPlan:
        active = self.session.scalars(select(AccountPlan).where(
            AccountPlan.account_id == account_id, AccountPlan.state == PlanState.ACTIVE)).first()
        if active is None:
            raise InvalidGrowth("a conta não tem plano ativo")
        known = {strategy.name for strategy in ListStrategies().execute(active.account.network)}
        unknown = sorted(set(edits.strategies) - known)
        if unknown:
            raise InvalidGrowth(f"estratégia desconhecida: {', '.join(unknown)}")
        phases = copy.deepcopy(active.phases)
        for index, phase in enumerate(phases):
            phase["expected_weeks"] = _number(f"semanas da fase {phase['name']}",
                                              edits.phase_weeks.get(index, phase["expected_weeks"]))
            phase["videos_per_week"] = _number(f"vídeos por semana da fase {phase['name']}",
                                               edits.phase_videos.get(index, phase["videos_per_week"]))
            for position, milestone in enumerate(phase["milestones"]):
                if milestone["metric"] != "manual":
                    milestone["target"] = _number(f"marco {milestone['label']}",
                                                  edits.targets.get((index, position), milestone["target"]))
        version = self.session.scalar(select(func.max(AccountPlan.version)).where(
            AccountPlan.account_id == account_id)) + 1
        plan = AccountPlan(
            account_id=account_id, version=version, origin=PlanOrigin.MANUAL, state=PlanState.ACTIVE,
            instance=active.instance, growth_analysis_id=active.growth_analysis_id, goal=active.goal,
            country=active.country, niche_key=active.niche_key, niche_name=active.niche_name,
            audience=edits.audience.strip() or active.audience,
            editorial_line=edits.editorial_line.strip() or active.editorial_line, role=active.role,
            videos_per_week=_number("vídeos por semana", edits.videos_per_week),
            strategies=[name for name in edits.strategies if name in known], phases=phases,
            current_phase=active.current_phase, phase_started_at=active.phase_started_at,
            summary="Editado à mão.", sources=active.sources, finished_at=datetime.now(UTC))
        active.state = PlanState.SUPERSEDED
        self.session.add(plan)
        self.session.flush()
        return plan

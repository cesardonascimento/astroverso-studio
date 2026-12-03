import copy
import json
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.ai.claude import WebSearch
from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.services.studies import LoadMoneyFirst
from app.models import GrowthAnalysis
from app.services.growth.call_growth_research import CallGrowthResearch
from app.services.growth.describe_paths_request import DescribePathsRequest
from app.services.growth.growth_goals import ListGrowthGoals
from app.services.growth.growth_outputs import PathOutput
from app.services.growth.request_path_revision import REVISE_PATH_STEP
from app.services.growth.validate_path import ValidatePath


class ReviseGrowthPath:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis) -> str:
        paths = copy.deepcopy(analysis.paths)
        path = next((item for item in paths if item.get("revising")), None)
        if path is None:
            return "nenhum caminho para ajustar"
        revising = path["revising"]
        goal = next((goal for goal in ListGrowthGoals().execute() if goal.key == path["goal"]), None)
        system = "\n\n".join([ReadMarkdown().execute(CONTENT_DIR / "growth" / "paths.md").body,
                              LoadMoneyFirst().execute(),
                              ReadMarkdown().execute(CONTENT_DIR / "growth" / "revise_path.md").body,
                              f"## Objetivo\n### {goal.name} (`{goal.key}`)\n{goal.text}" if goal else ""])
        current = {key: value for key, value in path.items() if key not in {"versions", "revising", "key"}}
        user = "\n".join([DescribePathsRequest().execute(analysis), "## Caminho atual",
                          json.dumps(current, ensure_ascii=False), "## Pedido do criador", revising["request"]])
        searches = revising["web_searches"]
        web = WebSearch(searches, country=analysis.context["creator_country"]["code"]) if searches else None
        result = CallGrowthResearch(self.session).execute(analysis, REVISE_PATH_STEP, system, user, PathOutput, web)
        revised = ValidatePath().execute(result.value.model_copy(update={"goal": path["goal"]}), analysis.context)
        previous = {key: value for key, value in path.items() if key not in {"versions", "revising"}}
        revised["versions"] = [*path.get("versions", []),
                               {**previous, "replaced_by_request": revising["request"],
                                "replaced_at": datetime.now(UTC).isoformat()}]
        analysis.paths = [revised if item["goal"] == path["goal"] else item for item in paths]
        return f"caminho {path['goal']} ajustado"

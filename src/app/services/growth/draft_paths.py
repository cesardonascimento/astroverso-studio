from sqlalchemy.orm import Session

from app.config import CONTENT_DIR
from app.lib.content import ReadMarkdown
from app.services.studies import LoadMoneyFirst
from app.models import GrowthAnalysis
from app.services.growth.call_growth_research import CallGrowthResearch
from app.services.growth.describe_paths_request import DescribePathsRequest
from app.services.growth.growth_goals import ListGrowthGoals
from app.services.growth.growth_outputs import PathsOutput
from app.services.growth.validate_path import ValidatePath

PATHS_STEP = "growth.paths"


class DraftPaths:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, analysis: GrowthAnalysis) -> str:
        goals = [goal for goal in ListGrowthGoals().execute() if goal.key in analysis.goals]
        system = "\n\n".join([ReadMarkdown().execute(CONTENT_DIR / "growth" / "paths.md").body,
                              LoadMoneyFirst().execute(), "## Objetivos",
                              *[f"### {goal.name} (`{goal.key}`)\n{goal.text}" for goal in goals]])
        request = DescribePathsRequest().execute(analysis)
        result = CallGrowthResearch(self.session).execute(analysis, PATHS_STEP, system, request, PathsOutput)
        paths = {}
        for path in result.value.paths:
            if path.goal in analysis.goals and path.goal not in paths:
                paths[path.goal] = ValidatePath().execute(path, analysis.context)
        analysis.paths = [paths[goal] for goal in analysis.goals if goal in paths]
        analysis.summary = result.value.summary
        analysis.prompt_text = "\n\n---\n\n".join(text for text in [analysis.prompt_text, system] if text)
        return f"{len(analysis.paths)} caminhos"

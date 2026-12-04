from fastapi import Depends

from app.services.tools import FEATURES, TOOLS_STATE, Feature, FindMissingTools, MissingTool


class ToolsRequired(Exception):
    def __init__(self, feature: Feature, missing: list[MissingTool], checking: bool):
        self.feature = feature
        self.missing = missing
        self.checking = checking


def require_tools(feature_name: str):
    feature = FEATURES[feature_name]

    def check() -> None:
        if TOOLS_STATE.checking:
            raise ToolsRequired(feature, [], checking=True)
        missing = FindMissingTools(TOOLS_STATE).execute(feature)
        if missing:
            raise ToolsRequired(feature, missing, checking=False)

    return Depends(check)

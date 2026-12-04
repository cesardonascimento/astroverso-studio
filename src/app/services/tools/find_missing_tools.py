from dataclasses import dataclass

from app.services.tools.features import Feature
from app.services.tools.tools_state import ToolsState


@dataclass(frozen=True)
class MissingTool:
    label: str
    reason: str


class FindMissingTools:
    def __init__(self, state: ToolsState):
        self.state = state

    def execute(self, feature: Feature) -> list[MissingTool]:
        missing = []
        for name in feature.tools:
            status = self.state.statuses.get(name)
            if status is None:
                missing.append(MissingTool(name, "não está no catálogo de ferramentas"))
            elif not status.online:
                missing.append(MissingTool(status.tool.label, f"fora do ar: {status.reason}"))
            elif not status.ready:
                missing.append(MissingTool(status.tool.label, status.reason))
        return missing

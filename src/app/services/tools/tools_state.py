from dataclasses import dataclass, field

from app.lib.tools import ToolStatus


@dataclass
class ToolsState:
    checking: bool = True
    statuses: dict[str, ToolStatus] = field(default_factory=dict)


TOOLS_STATE = ToolsState()

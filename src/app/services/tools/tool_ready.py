from app.services.tools.tools_state import TOOLS_STATE


def tool_ready(name: str) -> bool:
    status = TOOLS_STATE.statuses.get(name)
    return status is not None and status.online and status.ready

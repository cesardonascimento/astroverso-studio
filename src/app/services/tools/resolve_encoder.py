from app.services.tools.tools_state import ToolsState


class ResolveEncoder:
    def __init__(self, state: ToolsState):
        self.state = state

    def execute(self, chosen: str) -> str:
        if chosen != "h264_nvenc":
            return chosen
        video = self.state.statuses.get("video")
        return chosen if video is not None and video.device == "nvenc" else "libx264"

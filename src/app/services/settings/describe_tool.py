from app.lib.tools import ToolStatus


class DescribeTool:
    def execute(self, status: ToolStatus | None) -> str:
        if status is None:
            return "sem notícia da ferramenta"
        if not status.online:
            return f"fora do ar: {status.reason}"
        if not status.ready:
            return f"desligada: {status.reason}"
        device = f" em {status.device.upper()}" if status.device else ""
        precision = f" ({status.precision})" if status.precision else ""
        return f"{status.engine} · {status.model}{device}{precision} · {status.reason}"

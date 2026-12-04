from dataclasses import dataclass
from zoneinfo import ZoneInfo

from app.config import BACKUPS_DIR, settings
from app.lib.backups import FindLatestBackup
from app.lib.hardware import DetectCores, DetectMemory
from app.lib.tools import ToolStatus
from app.services.tools import FEATURES, FindMissingTools, ToolsState


@dataclass
class SettingRow:
    label: str
    value: str


class DescribeSettings:
    def execute(self, tools: list[ToolStatus], state: ToolsState) -> list[SettingRow]:
        config = settings()
        memory = DetectMemory().execute()
        return [
            SettingRow("Fuso", config.tz),
            SettingRow("Banco", f"{config.database_host}:{config.database_port}/{config.database_name}"),
            SettingRow("S3", f"{config.s3_endpoint} · bucket {config.s3_bucket}"),
            SettingRow("GPU", self._gpu(tools)),
            SettingRow("Memória livre", f"{memory} MB" if memory is not None else "desconhecida"),
            SettingRow("Núcleos de CPU", str(DetectCores().execute())),
            *[SettingRow(status.tool.label, self._tool(status)) for status in tools],
            *[SettingRow(feature.title, self._feature(feature, state)) for feature in FEATURES.values()],
            SettingRow("Cookies do YouTube", config.youtube_cookies_file or "nenhum"),
            SettingRow("Backups do banco", self._backups(config.backup_dir, config.tz)),
        ]

    def _gpu(self, tools: list[ToolStatus]) -> str:
        online = [status for status in tools if status.online]
        if not online:
            return "desconhecida: nenhuma ferramenta respondeu"
        gpu = next((status.gpu for status in online if status.gpu), None)
        if gpu is None:
            return "nenhuma"
        capability = f" · compute capability {gpu.capability}" if gpu.capability else ""
        return f"{gpu.name} · {gpu.total_mb} MB de VRAM ({gpu.free_mb} MB livres){capability}"

    def _tool(self, status: ToolStatus) -> str:
        if not status.online:
            return f"fora do ar: {status.reason}"
        if not status.ready:
            return f"desligada: {status.reason}"
        precision = f" ({status.precision})" if status.precision else ""
        return f"{status.engine} · {status.model} em {status.device.upper()}{precision} · {status.reason}"

    def _feature(self, feature, state: ToolsState) -> str:
        if state.checking:
            return "verificando as ferramentas"
        missing = FindMissingTools(state).execute(feature)
        if not missing:
            return "ativa"
        return "desligada: falta " + ", ".join(f"{item.label} ({item.reason})" for item in missing)

    def _backups(self, folder: str, tz: str) -> str:
        latest = FindLatestBackup().execute(BACKUPS_DIR)
        if latest is None:
            return f"{folder} · nenhum ainda"
        when = latest.modified_at.astimezone(ZoneInfo(tz)).strftime("%d/%m/%Y %H:%M")
        return f"{folder} · último em {when} ({latest.size // 1024} KB, guarda os 30 mais novos)"

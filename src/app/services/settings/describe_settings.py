from dataclasses import dataclass
from zoneinfo import ZoneInfo

from app.ai.cutout import CutoutChoice
from app.ai.whisper import WhisperStatus
from app.config import BACKUPS_DIR, settings
from app.lib.backups import FindLatestBackup
from app.lib.hardware import DetectCores, DetectGpu, DetectMemory


@dataclass
class SettingRow:
    label: str
    value: str


class DescribeSettings:
    def execute(self, whisper: WhisperStatus | None, cutout: CutoutChoice) -> list[SettingRow]:
        config = settings()
        gpu = DetectGpu().execute()
        memory = DetectMemory().execute()
        return [
            SettingRow("Fuso", config.tz),
            SettingRow("Banco", f"{config.database_host}:{config.database_port}/{config.database_name}"),
            SettingRow("S3", f"{config.s3_endpoint} · bucket {config.s3_bucket}"),
            SettingRow("GPU", self._gpu(gpu)),
            SettingRow("Memória livre", f"{memory} MB" if memory is not None else "desconhecida"),
            SettingRow("Núcleos de CPU", str(DetectCores().execute())),
            SettingRow("Whisper", self._whisper(whisper)),
            SettingRow("Recorte de pessoas", f"{cutout.model} em {cutout.device.upper()}"),
            SettingRow("Cookies do YouTube", config.youtube_cookies_file or "nenhum"),
            SettingRow("Backups do banco", self._backups(config.backup_dir, config.tz)),
        ]

    def _gpu(self, gpu) -> str:
        if gpu is None:
            return "nenhuma"
        capability = f" · compute capability {gpu.capability[0]}.{gpu.capability[1]}" if gpu.capability else ""
        return f"{gpu.name} · {gpu.total_mb} MB de VRAM ({gpu.free_mb} MB livres){capability}"

    def _whisper(self, whisper: WhisperStatus | None) -> str:
        if whisper is None:
            return f"desligado: o serviço não respondeu em {settings().whisper_url} (precisa de GPU NVIDIA)"
        if not whisper.ready:
            return f"desligado: {whisper.reason}"
        return f"{whisper.model} na GPU ({whisper.compute_type}) · {whisper.reason}"

    def _backups(self, folder: str, tz: str) -> str:
        latest = FindLatestBackup().execute(BACKUPS_DIR)
        if latest is None:
            return f"{folder} · nenhum ainda"
        when = latest.modified_at.astimezone(ZoneInfo(tz)).strftime("%d/%m/%Y %H:%M")
        return f"{folder} · último em {when} ({latest.size // 1024} KB, guarda os 30 mais novos)"

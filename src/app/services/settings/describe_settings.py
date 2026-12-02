from dataclasses import dataclass
from zoneinfo import ZoneInfo

from app.ai.cutout import ResolveCutoutModel
from app.ai.whisper import ResolveWhisperDevice
from app.config import BACKUPS_DIR, settings
from app.lib.backups import FindLatestBackup
from app.lib.hardware import DetectGpu, DetectMemory


@dataclass
class SettingRow:
    label: str
    value: str


class DescribeSettings:
    def execute(self) -> list[SettingRow]:
        config = settings()
        device = ResolveWhisperDevice().execute(config.whisper_device)
        gpu = DetectGpu().execute()
        memory = DetectMemory().execute()
        cutout = ResolveCutoutModel().execute(config.cutout_model, config.cutout_device, gpu.free_mb if gpu else None,
                                              memory)
        return [
            SettingRow("Fuso", config.tz),
            SettingRow("Banco", f"{config.database_host}:{config.database_port}/{config.database_name}"),
            SettingRow("S3", f"{config.s3_endpoint} · bucket {config.s3_bucket}"),
            SettingRow("GPU", f"{gpu.name} · {gpu.total_mb} MB de VRAM ({gpu.free_mb} MB livres)" if gpu else "nenhuma"),
            SettingRow("Memória livre", f"{memory} MB" if memory is not None else "desconhecida"),
            SettingRow("Whisper", f"{config.whisper_model} em {device.upper()} ({config.whisper_compute_type})"),
            SettingRow("Recorte de pessoas", f"{cutout.model} em {cutout.device.upper()}"),
            SettingRow("Cookies do YouTube", config.youtube_cookies_file or "nenhum"),
            SettingRow("Backups do banco", self._backups(config.backup_dir, config.tz)),
        ]

    def _backups(self, folder: str, tz: str) -> str:
        latest = FindLatestBackup().execute(BACKUPS_DIR)
        if latest is None:
            return f"{folder} · nenhum ainda"
        when = latest.modified_at.astimezone(ZoneInfo(tz)).strftime("%d/%m/%Y %H:%M")
        return f"{folder} · último em {when} ({latest.size // 1024} KB, guarda os 30 mais novos)"

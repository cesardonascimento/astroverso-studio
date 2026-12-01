from dataclasses import dataclass

from app.ai.whisper import ResolveWhisperDevice
from app.config import settings


@dataclass
class SettingRow:
    label: str
    value: str


class DescribeSettings:
    def execute(self) -> list[SettingRow]:
        config = settings()
        device = ResolveWhisperDevice().execute(config.whisper_device)
        return [
            SettingRow("Instância", config.instance_name),
            SettingRow("Fuso", config.tz),
            SettingRow("Banco", f"{config.database_host}:{config.database_port}/{config.database_name}"),
            SettingRow("S3", f"{config.s3_endpoint} · bucket {config.s3_bucket}"),
            SettingRow("Whisper", f"{config.whisper_model} em {device.upper()} ({config.whisper_compute_type})"),
            SettingRow("Cookies do YouTube", config.youtube_cookies_file or "nenhum"),
        ]

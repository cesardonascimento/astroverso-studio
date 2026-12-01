from pathlib import Path
from typing import BinaryIO

from botocore.client import BaseClient


class UploadFile:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self, source: Path | BinaryIO, key: str, content_type: str = "application/octet-stream") -> str:
        extra = {"ContentType": content_type}
        if isinstance(source, Path):
            self.client.upload_file(str(source), self.bucket, key, ExtraArgs=extra)
        else:
            self.client.upload_fileobj(source, self.bucket, key, ExtraArgs=extra)
        return key

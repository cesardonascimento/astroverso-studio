from botocore.client import BaseClient

from app.lib.storage import FolderEntry


class ListFolder:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self, prefix: str) -> list[FolderEntry]:
        prefix = prefix.strip("/") + "/"
        entries: dict[str, FolderEntry] = {}
        for page in self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix,
                                                                         Delimiter="/"):
            for common in page.get("CommonPrefixes", []):
                name = common["Prefix"][len(prefix):].strip("/")
                entries[name] = FolderEntry(name=name, folder=True)
            for item in page.get("Contents", []):
                name = item["Key"][len(prefix):]
                if name and not name.endswith("/"):
                    entries[name] = FolderEntry(name=name, folder=False, size=item["Size"],
                                                modified=item["LastModified"])
        return list(entries.values())

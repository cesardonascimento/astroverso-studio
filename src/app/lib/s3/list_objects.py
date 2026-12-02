from dataclasses import dataclass

from botocore.client import BaseClient


@dataclass(frozen=True)
class StoredObject:
    key: str
    size: int
    etag: str


class ListObjects:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self) -> list[StoredObject]:
        found: list[StoredObject] = []
        for page in self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket):
            for item in page.get("Contents", []):
                found.append(StoredObject(item["Key"], item["Size"], item.get("ETag", "").strip('"')))
        return found

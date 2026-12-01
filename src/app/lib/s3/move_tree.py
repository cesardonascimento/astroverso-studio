from botocore.client import BaseClient

from app.lib.s3.keys_under import keys_under


class MoveTree:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self, source: str, target: str) -> None:
        source, target = source.strip("/"), target.strip("/")
        keys = keys_under(self.client, self.bucket, source)
        for key in sorted(keys, key=len):
            self.client.copy_object(Bucket=self.bucket, Key=target + key[len(source):],
                                    CopySource={"Bucket": self.bucket, "Key": key})
        for key in keys:
            self.client.delete_object(Bucket=self.bucket, Key=key)

from botocore.client import BaseClient

from app.lib.s3.keys_under import keys_under


class DeleteTree:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self, path: str) -> None:
        for key in keys_under(self.client, self.bucket, path):
            self.client.delete_object(Bucket=self.bucket, Key=key)

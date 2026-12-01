from botocore.client import BaseClient


class CreateFolder:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self, prefix: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=prefix.strip("/") + "/", Body=b"")

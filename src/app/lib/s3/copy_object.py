from botocore.client import BaseClient


class CopyObject:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def execute(self, source_key: str, target_key: str) -> str:
        self.client.copy_object(Bucket=self.bucket, Key=target_key,
                                CopySource={"Bucket": self.bucket, "Key": source_key})
        return target_key

from botocore.client import BaseClient


def keys_under(client: BaseClient, bucket: str, path: str) -> list[str]:
    path = path.strip("/")
    keys = []
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=path):
        keys += [item["Key"] for item in page.get("Contents", [])
                 if item["Key"] == path or item["Key"].startswith(path + "/")]
    return sorted(keys, key=len, reverse=True)

from pathlib import Path

import httpx

MAX_BYTES = 2 * 1024 ** 3


class MediaDownloadFailed(RuntimeError):
    pass


class DownloadMedia:
    def __init__(self, client: httpx.Client | None = None):
        self.client = client

    def execute(self, url: str, target: Path) -> Path:
        client = self.client or httpx.Client(timeout=httpx.Timeout(30, read=300), follow_redirects=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with client.stream("GET", url) as response:
                response.raise_for_status()
                written = 0
                with target.open("wb") as file:
                    for chunk in response.iter_bytes(1024 * 1024):
                        written += len(chunk)
                        if written > MAX_BYTES:
                            raise ValueError("arquivo maior que 2 GB")
                        file.write(chunk)
        except httpx.HTTPError as error:
            raise MediaDownloadFailed(f"o download falhou ({error})") from error
        finally:
            if self.client is None:
                client.close()
        return target

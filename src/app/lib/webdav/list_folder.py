from email.utils import parsedate_to_datetime
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree

from app.lib.storage import FolderEntry
from app.lib.webdav.connection import WebdavConnection

DAV = "{DAV:}"
PROPERTIES = (b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/><d:getcontentlength/>'
              b'<d:getlastmodified/></d:prop></d:propfind>')


class ListWebdavFolder:
    def __init__(self, connection: WebdavConnection):
        self.connection = connection

    def execute(self, path: str) -> list[FolderEntry]:
        address = self.connection.address(path)
        with self.connection.client() as client:
            response = client.request("PROPFIND", address, headers={"Depth": "1"}, content=PROPERTIES)
        if response.status_code == 404:
            return []
        response.raise_for_status()
        own_path = unquote(urlparse(address).path).rstrip("/")
        entries = []
        for item in ElementTree.fromstring(response.content).iter(f"{DAV}response"):
            item_path = unquote(urlparse(item.findtext(f"{DAV}href", "")).path).rstrip("/")
            if item_path == own_path:
                continue
            folder = item.find(f".//{DAV}resourcetype/{DAV}collection") is not None
            size = item.findtext(f".//{DAV}getcontentlength") or "0"
            modified = item.findtext(f".//{DAV}getlastmodified")
            entries.append(FolderEntry(name=item_path.rsplit("/", 1)[-1], folder=folder,
                                       size=0 if folder else int(size),
                                       modified=parsedate_to_datetime(modified) if modified else None))
        return entries

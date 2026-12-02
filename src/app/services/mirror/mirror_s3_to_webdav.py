import mimetypes
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import download_file, list_objects, webdav_connection
from app.lib.s3 import StoredObject
from app.lib.webdav import DeleteFromWebdav, EnsureFolder, MoveOnWebdav, UploadToWebdav, WebdavConnection
from app.models import MirrorFile, MirrorRun, MirrorState
from app.services.mirror.remote_path import remote_path
from app.services.settings import studio_settings

FAILURES_IN_A_ROW = 3


class MirrorS3ToWebdav:
    def __init__(self, session: Session, workspace: Path):
        self.session = session
        self.workspace = workspace

    def execute(self, run_id: int) -> None:
        run = self.session.get(MirrorRun, run_id)
        try:
            self._mirror(run)
        except Exception as error:
            self._finish(run, str(error) or repr(error))

    def _mirror(self, run: MirrorRun) -> None:
        connection = webdav_connection()
        if connection is None:
            self._finish(run, "WebDAV sem endereço nas Configurações")
            return
        root = studio_settings().webdav_mirror_dir
        objects = list_objects().execute()
        known = {record.key: record for record in self.session.scalars(select(MirrorFile))}
        ensured: set[str] = set()
        in_a_row = 0
        for item in objects:
            record = known.get(item.key)
            if record is not None and (record.size, record.etag) == (item.size, item.etag):
                continue
            try:
                self._copy(connection, root, item, ensured)
            except Exception as error:
                run.failed += 1
                run.last_error = f"{item.key}: {error}"[:4000]
                self.session.commit()
                in_a_row += 1
                if in_a_row >= FAILURES_IN_A_ROW:
                    self._finish(run, f"parou depois de {FAILURES_IN_A_ROW} falhas seguidas ({run.last_error})")
                    return
                continue
            in_a_row = 0
            self.session.merge(MirrorFile(key=item.key, size=item.size, etag=item.etag,
                                          synced_at=datetime.now(UTC)))
            run.uploaded += 1
            self.session.commit()
        self._remove_gone(connection, root, run, known, {item.key for item in objects})
        self._finish(run, None)

    def _copy(self, connection: WebdavConnection, root: str, item: StoredObject, ensured: set[str]) -> None:
        target = remote_path(root, item.key)
        if item.key.endswith("/"):
            EnsureFolder(connection).execute(target)
            return
        parent = target.rsplit("/", 1)[0] if "/" in target else ""
        if parent not in ensured:
            EnsureFolder(connection).execute(parent)
            ensured.add(parent)
        local = download_file().execute(item.key, self.workspace / "mirror" / "current")
        try:
            content_type = mimetypes.guess_type(item.key)[0] or "application/octet-stream"
            UploadToWebdav(connection).execute(local, f"{target}.partial", content_type)
            MoveOnWebdav(connection).execute(f"{target}.partial", target, overwrite=True)
        finally:
            local.unlink(missing_ok=True)

    def _remove_gone(self, connection: WebdavConnection, root: str, run: MirrorRun, known: dict[str, MirrorFile],
                     present: set[str]) -> None:
        gone = sorted((key for key in known if key not in present), key=lambda key: key.endswith("/"))
        for key in gone:
            still_has_files = key.endswith("/") and any(other.startswith(key) for other in present)
            try:
                if not still_has_files:
                    DeleteFromWebdav(connection).execute(remote_path(root, key))
                    run.deleted += 1
                self.session.delete(known[key])
            except Exception as error:
                run.failed += 1
                run.last_error = f"{key}: {error}"[:4000]
            self.session.commit()

    def _finish(self, run: MirrorRun, error: str | None) -> None:
        run.state = MirrorState.FAILED if error or run.failed else MirrorState.DONE
        if error:
            run.last_error = error[:4000]
        run.finished_at = datetime.now(UTC)
        self.session.commit()

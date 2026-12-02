import os

from app.lib.backups import FindLatestBackup


def test_latest_backup_is_the_newest_dump(tmp_path):
    for name, moment in (("a.dump", 1_000), ("b.dump", 3_000), ("c.dump.partial", 9_000), ("d.txt", 9_000)):
        path = tmp_path / name
        path.write_bytes(b"x" * 2048)
        os.utime(path, (moment, moment))
    latest = FindLatestBackup().execute(tmp_path)
    assert latest.name == "b.dump" and latest.size == 2048 and latest.modified_at.timestamp() == 3_000


def test_no_backup_without_folder_or_dumps(tmp_path):
    assert FindLatestBackup().execute(tmp_path / "falta") is None
    assert FindLatestBackup().execute(tmp_path) is None


def test_settings_page_shows_the_backup_folder(client):
    assert "Backups do banco" in client.get("/settings").text

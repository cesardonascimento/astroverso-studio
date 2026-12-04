import io

import pytest
from PIL import Image

from app.ai.cutout import Cutout
from app.algorithms.thumbnails.shared import CutoutPeople
from app.lib.hardware import DetectMemory
from app.models import Account, Job
from app.services.thumbnails import CUTOUT_REFERENCE_STEP
from app.worker.run_job import RunJob


class FakeRemover:
    def __init__(self, coverages):
        self.coverages = list(coverages)

    def execute(self, image):
        return Cutout(image=Image.new("RGBA", (40, 80), "#00FF00"), coverage=self.coverages.pop(0))


def test_free_memory_is_read_from_the_host():
    assert DetectMemory().execute() > 0


def test_cutout_people_drops_empty_and_whole_frame_masks():
    frames = [Image.new("RGB", (10, 10))] * 3
    people = CutoutPeople(FakeRemover([0.0, 0.4, 0.99])).execute(frames)
    assert [person is not None for person in people] == [False, True, False]


def test_reference_upload_cuts_the_person_in_the_queue(client, session, database_url, test_bucket, monkeypatch,
                                                       tmp_path):
    monkeypatch.setattr("app.services.thumbnails.cutout_reference.remove_background", lambda: FakeRemover([0.4]))
    response = client.post("/accounts", data={"network": "youtube", "name": "Canal", "markets": ["BR"]},
                           follow_redirects=False)
    account_id = int(response.headers["location"].rsplit("/", 1)[1])
    buffer = io.BytesIO()
    Image.new("RGB", (64, 36), "#123456").save(buffer, "PNG")
    client.post(f"/accounts/{account_id}/thumbnails",
                data={"style": "rosto-texto", "logo_position": "inferior-direito"},
                files={"reference": ("ref.png", buffer.getvalue(), "image/png")})
    assert session.get(Account, account_id).thumbnail_style["reference_cutout"] == "pending"
    assert "Recortando a pessoa" in client.get(f"/accounts/{account_id}").text

    job = session.query(Job).filter_by(step=CUTOUT_REFERENCE_STEP).one()
    session.commit()
    RunJob(database_url, tmp_path).execute(job.id)
    session.expire_all()
    identity = session.get(Account, account_id).thumbnail_style
    assert identity["reference_cutout"] == "done" and identity["reference_cutout_key"].endswith("reference-cutout.png")
    preview = Image.open(io.BytesIO(client.get(f"/accounts/{account_id}/thumbnails/preview.jpg").content))
    red, green, blue = preview.getpixel((1000, 600))
    assert green > 200 and red < 80

    client.post(f"/accounts/{account_id}/thumbnails",
                data={"style": "rosto-texto", "logo_position": "inferior-direito", "removed": ["reference"]})
    session.expire_all()
    assert "reference_cutout_key" not in session.get(Account, account_id).thumbnail_style

import io
import os

import pytest
from PIL import Image, ImageDraw

from app.ai.cutout import Cutout, RemoveBackground, ResolveCutoutModel
from app.algorithms.thumbnails.shared import CutoutPeople
from app.lib.hardware import DetectGpu, DetectMemory, GpuInfo
from app.models import Account, Job
from app.services.thumbnails import CUTOUT_REFERENCE_STEP
from app.worker.run_job import RunJob


class FakeRemover:
    def __init__(self, coverages):
        self.coverages = list(coverages)

    def execute(self, image):
        return Cutout(image=Image.new("RGBA", (40, 80), "#00FF00"), coverage=self.coverages.pop(0))


@pytest.mark.parametrize("model, device, vram, ram, expected", [
    ("auto", "auto", 12000, 4000, ("birefnet-portrait", "cuda")),
    ("auto", "auto", 3000, 4000, ("birefnet-general-lite", "cuda")),
    ("auto", "auto", 1000, 16000, ("birefnet-portrait", "cpu")),
    ("auto", "auto", None, 16000, ("birefnet-portrait", "cpu")),
    ("auto", "auto", None, 4000, ("isnet-general-use", "cpu")),
    ("auto", "auto", None, 1500, ("u2net_human_seg", "cpu")),
    ("auto", "auto", None, None, ("birefnet-portrait", "cpu")),
    ("auto", "cuda", 1000, 16000, ("birefnet-general-lite", "cuda")),
    ("auto", "cpu", 12000, 4000, ("isnet-general-use", "cpu")),
    ("birefnet-general", "auto", 12000, 1000, ("birefnet-general", "cuda")),
    ("birefnet-general", "auto", None, 1000, ("birefnet-general", "cpu")),
])
def test_cutout_model_follows_the_host_hardware(model, device, vram, ram, expected):
    choice = ResolveCutoutModel().execute(model, device, vram, ram)
    assert (choice.model, choice.device) == expected


def test_free_memory_is_read_from_the_host():
    assert DetectMemory().execute() > 0


def test_gpu_detection_answers_on_any_host():
    gpu = DetectGpu().execute()
    assert gpu is None or (isinstance(gpu, GpuInfo) and gpu.total_mb > 0)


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


@pytest.mark.skipif(not os.environ.get("CUTOUT_REAL_MODEL"),
                    reason="baixa o modelo de verdade; use CUTOUT_REAL_MODEL=1")
def test_real_model_cuts_a_drawn_figure():
    image = Image.new("RGB", (512, 512), "#E8E8E8")
    draw = ImageDraw.Draw(image)
    draw.ellipse((196, 80, 316, 220), fill="#8B5A3C")
    draw.rounded_rectangle((150, 220, 362, 512), radius=60, fill="#1F3A93")
    cutout = RemoveBackground("birefnet-general-lite", "cpu").execute(image)
    assert 0.05 < cutout.coverage < 0.8 and cutout.image.size[0] < 512

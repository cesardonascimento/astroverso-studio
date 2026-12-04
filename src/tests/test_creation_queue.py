from datetime import datetime
from decimal import Decimal

from app.models import Generation, GenerationState, Job, JobState, Output, OutputState
from app.services.creation_queue import (EstimateCost, ListCreationQueue, OpenCreationWindow, PauseQueue,
                                         ReadQueuePaused, ReleaseHeldJobs, inside_window)
from app.services.generations import CreateGeneration, Target
from app.worker import ClaimJob


def test_a_held_request_waits_until_it_is_released(session):
    generation = CreateGeneration(session).execute("corte", {"url": "https://youtu.be/x"}, [Target("tiktok")],
                                                   hold=True)
    job = session.query(Job).filter_by(generation_id=generation.id).one()
    assert job.state == JobState.HELD and ClaimJob(session).execute() is None
    items = ListCreationQueue(session).execute()
    assert [item.title for item in items] == ["https://youtu.be/x"] and items[0].estimate is None
    assert ReleaseHeldJobs(session).execute([job.id], urgent=True) == 1
    assert ClaimJob(session).execute().id == job.id and job.urgent


def test_urgent_jobs_jump_ahead(session):
    session.add_all([Job(step="plan"), Job(step="render", urgent=True)])
    session.flush()
    assert ClaimJob(session).execute().step == "render"


def test_the_window_has_no_fixed_time_and_crosses_midnight(session):
    assert inside_window(2, 1, 7) and not inside_window(8, 1, 7)
    assert inside_window(23, 22, 6) and inside_window(3, 22, 6) and not inside_window(12, 22, 6)
    session.add(Job(step="download", state=JobState.HELD))
    session.flush()
    assert OpenCreationWindow(session).execute(datetime(2026, 12, 4, 12), True, 1, 7) == 0
    assert OpenCreationWindow(session).execute(datetime(2026, 12, 4, 3), False, 1, 7) == 0
    assert OpenCreationWindow(session).execute(datetime(2026, 12, 4, 3), True, 1, 7) == 1


def test_pause_and_cost_estimate(session):
    PauseQueue(session).execute(True)
    assert ReadQueuePaused(session).execute()
    PauseQueue(session).execute(False)
    assert not ReadQueuePaused(session).execute()
    done = Generation(algorithm="corte", inputs={}, parameters={}, state=GenerationState.READY, cost_usd=Decimal("0.10"))
    done.outputs.extend([Output(network="tiktok", strategy="auto", options={}),
                         Output(network="youtube", strategy="auto", options={})])
    session.add(done)
    session.flush()
    assert EstimateCost(session).execute().per_output == Decimal("0.05")


def test_queue_page_buttons(client, session):
    response = client.post("/generations", data={"algorithm": "corte", "input.url": "https://youtu.be/abc",
                                                 "network": "tiktok", "strategy.tiktok": "auto"},
                           follow_redirects=False)
    assert response.status_code == 303
    page = client.get("/queue").text
    assert "https://youtu.be/abc" in page and "Processar agora (1)" in page
    client.post("/queue/pause", data={"paused": "1"})
    assert "está pausado" in client.get("/queue").text
    client.post("/queue/process")
    assert "Nenhum pedido esperando" in client.get("/queue").text
    assert session.query(Job).filter_by(state=JobState.QUEUED).count() == 1


def test_approve_all_scripts(client, session, monkeypatch):
    from app.services.creation_queue import ApproveAllOutputs

    approved = []
    monkeypatch.setattr("app.services.creation_queue.approve_all_outputs.ApproveOutput",
                        lambda session: type("A", (), {"execute": lambda self, output_id: approved.append(output_id)})())
    generation = Generation(algorithm="corte", inputs={}, parameters={})
    generation.outputs.append(Output(network="tiktok", strategy="auto", options={},
                                     state=OutputState.AWAITING_APPROVAL))
    session.add(generation)
    session.flush()
    assert ApproveAllOutputs(session).execute() == 1 and len(approved) == 1

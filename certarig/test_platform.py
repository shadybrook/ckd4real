import asyncio
import csv
import io

import pytest
from fastapi.testclient import TestClient

import import_rev_c
import server
from domain import Board, evaluate
from stream import capture


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "DB", tmp_path / "test.sqlite")
    with TestClient(server.app) as api:
        yield api


def finish(ws):
    while True:
        event = ws.receive_json()
        assert event["type"] != "error", event
        if event["type"] == "run" and event["run"]["status"] != "running":
            return event["run"]


def test_import_rejects_missing_and_changed_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(import_rev_c, "ROOT", tmp_path)
    monkeypatch.setattr(import_rev_c, "HERE", tmp_path)
    power = tmp_path / "evidence/power"
    power.mkdir(parents=True)
    (power / "SHA256SUMS").write_text("0" * 64 + "  inputs.json\n")
    with pytest.raises(FileNotFoundError):
        import_rev_c.main()
    (power / "inputs.json").write_text("{}")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        import_rev_c.main()
    assert not (tmp_path / "examples/revc.json").exists()


def test_explanations_and_old_profiles():
    board = Board.model_validate_json(
        (server.ROOT / "examples/board-c.json").read_bytes()
    )
    diode = next(part for part in board.parts if part.ref == "D1")
    assert diode.role == "shunt" and "ground" in diode.note
    case = next(case for case in board.cases if case.id == "4S_full-spike0")
    assert "16.8 V" in case.condition
    assert "0 and 38 V" in case.boundary
    assert any(
        event.time == 10.01 and event.label == "Load changes" for event in case.events
    )
    assert "D1" not in server.paths()["board-c"]["vin"]
    synthetic = Board.model_validate_json(
        (server.ROOT / "examples/synthetic.json").read_bytes()
    )
    assert synthetic.cases[0].question == "" and synthetic.parts[0].role is None


def test_explanation_page_names_detected_fault(client):
    board = Board.model_validate_json(
        (server.ROOT / "examples/board-b.json").read_bytes()
    )
    case = next(case for case in board.cases if case.id == "bounce")
    result = evaluate(board, case, case.checks[0], case.expected, case.samples)
    server.save(
        {
            "id": "bounce-page",
            "board": "board-b",
            "name": board.name,
            "revision": board.revision,
            "created": "2026-12-12T00:00:00+00:00",
            "status": "completed",
            "source": "spice",
            "results": [result],
            "error": "",
            "limits": board.limits,
            "profile_sha256": "ab" * 32,
        }
    )
    page = client.get("/api/runs/bounce-page.html").text
    assert "Expected fault detected" in page
    assert "1.0631" in page
    assert "logical path rather than copper" in page
    assert "No physical board was qualified." in page
    assert "A pass means the voltage drop was detected." in page


def test_rev_c():
    board = Board.model_validate_json((server.ROOT / "examples/revc.json").read_bytes())
    assert board.hashes
    assert {c.expected for c in board.cases} == {"normal", "fault", "loss"}
    for case in board.cases:
        for check in case.checks:
            result = evaluate(board, case, check, case.expected, case.samples)
            assert result["passed"], result
            normal = case.expected == "normal" or (
                case.expected == "fault" and check.channel in ("core", "gyro")
            )
            assert result["inside"] == normal
            if not normal:
                rows = [r.copy() for r in case.samples]
                index = [c.id for c in board.channels].index(check.channel) + 1
                for row in rows:
                    row[index] = (check.low + check.high) / 2
                assert not evaluate(board, case, check, case.expected, rows)["passed"]


def test_custom_and_reports(client):
    with client.websocket_connect("/api/stream") as ws:
        ws.send_json(
            {
                "board": "thermal-demo",
                "source": "replay",
                "case_id": "warmup",
                "check": {
                    "label": "=A1",
                    "channel": "ambient",
                    "low": 20,
                    "high": 24,
                    "start": 500,
                    "end": 700,
                },
            }
        )
        run = finish(ws)
    assert run["status"] == "completed"
    result = run["results"][0]
    assert not result["passed"] and result["time"] == 700
    assert result["min"] == 23.7 and result["max"] == 24.3
    path = "/api/runs/" + run["id"]
    assert client.get(path + ".json").json() == run
    row = next(csv.DictReader(io.StringIO(client.get(path + ".csv").text)))
    assert row["label"] == "'=A1" and row["unit"] == "°C" and row["source"] == "replay"
    assert client.get("/api/runs").json()[0] == run


def test_profiles(client):
    board = client.get("/api/boards").json()[-1]
    assert client.post("/api/boards", json=board).status_code == 409
    board.update(id="alternate", revision="2")
    for patch in (
        {"cases": []},
        {"script": "bad"},
        {"parts": []},
        {"width": -1},
        {"channels": [dict(board["channels"][0], refs=["missing"])]},
        {"cases": [dict(board["cases"][0], samples=[[1, 2], [1, 2]])]},
        {"cases": [dict(board["cases"][0], samples=[[0], [1000]])]},
    ):
        assert client.post("/api/boards", json=board | patch).status_code == 422
    assert client.post("/api/boards", json=board).status_code == 201
    with TestClient(server.app) as restarted:
        assert board in restarted.get("/api/boards").json()


def test_cancel_disconnect_reconnect(client):
    request = {"board": "thermal-demo", "source": "simulated"}
    with client.websocket_connect("/api/stream") as ws:
        ws.send_json(request | {"index": 10})
        assert ws.receive_json()["type"] == "error"
        ws.send_json(request)
        assert ws.receive_json()["run"]["status"] == "running"
        ws.send_json({"cancel": True})
        assert finish(ws)["status"] == "cancelled"
        ws.send_json(request)
        assert ws.receive_json()["run"]["status"] == "running"
        assert ws.receive_json()["type"] == "samples"
    assert client.get("/api/runs").json()[0]["status"] == "interrupted"
    with client.websocket_connect("/api/stream") as ws:
        ws.send_json(request)
        run = finish(ws)
        assert run["status"] == "completed" and run["results"][0]["passed"]


@pytest.mark.parametrize(
    "rows",
    [[[0, 1]], [[1, 2]], [[0, None]], [[0, float("nan")]], [[0, 1], [0, 1]], None],
)
def test_bad_stream(rows):
    async def faulty():
        if rows is None:
            await asyncio.sleep(1)
        yield rows

    async def read():
        async for _ in capture(
            [[0, 1], [1, 2]], "simulated", reader=faulty(), timeout=0.02
        ):
            pass

    with pytest.raises(ValueError):
        asyncio.run(read())


def test_recovery(client):
    server.save({"id": "abandoned", "status": "running", "results": []})
    with TestClient(server.app) as restarted:
        assert restarted.get("/api/runs").json()[0]["status"] == "interrupted"


@pytest.mark.parametrize(
    "message", ["Malformed sample.", "Stale stream: no samples received."]
)
def test_broken_feed_is_not_a_pass(client, monkeypatch, message):
    async def broken(samples, source):
        yield samples[:2]
        raise ValueError(message)

    monkeypatch.setattr(server, "capture", broken)
    with client.websocket_connect("/api/stream") as ws:
        ws.send_json({"board": "thermal-demo", "source": "simulated"})
        run = finish(ws)
    assert run["status"] == "interrupted"
    assert run["error"] == message
    assert not run["results"]
    assert client.get("/api/runs").json()[0] == run

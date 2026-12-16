import asyncio
import json
import re

import pytest

import server
import spice
from domain import Board


def profile(name):
    return Board.model_validate_json(
        (server.ROOT / "examples" / f"{name}.json").read_bytes()
    )


@pytest.mark.parametrize("name", sorted(spice.BUILTINS))
def test_all_decks_and_half_step(name, tmp_path):
    board = profile(name)
    paths = server.paths()[name]
    refs = {part.ref for part in board.parts}
    for channel in board.channels:
        assert paths[channel.id] and set(paths[channel.id]) <= refs
    for case in board.cases:
        preview, results, meta = asyncio.run(
            spice.solve(tmp_path, board, case, case.checks, case.expected)
        )
        assert meta["samples"] > len(preview)
        assert all(result["passed"] for result in results), results
        assert all(
            any(row[0] == result["time"] for row in preview) for result in results
        )
        # Independent convergence check: tighten the integration ceiling, retaining
        # the original print interval, model, check windows and tolerances.
        directory = tmp_path / case.id
        deck = (directory / "circuit.cir").read_text()
        step, _, _ = spice.settings(deck)
        fine = directory / "fine"
        fine.mkdir()
        new = re.sub(
            r"(?im)^(tran\s+\S+\s+\S+\s+\S+\s+)\S+",
            lambda m, step=step: m[1] + str(step / 2),
            deck,
        )
        assert new != deck
        (fine / "circuit.cir").write_text(new)
        asyncio.run(spice.invoke("ngspice", fine))
        _, refined, _ = spice.archive(fine, board, case, case.checks, case.expected)
        assert [r["inside"] for r in refined] == [r["inside"] for r in results]


def test_offline_verification_and_tampering(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setattr(server, "DB", tmp_path / "test.sqlite")
    with (
        TestClient(server.app) as client,
        client.websocket_connect("/api/stream") as ws,
    ):
        ws.send_json({"board": "thermal-demo", "source": "spice"})
        assert ws.receive_json()["type"] == "error"
        case = profile("revc").cases[0]
        ws.send_json(
            {"board": "revc", "source": "spice", "case_id": case.id, "index": 0}
        )
        while True:
            event = ws.receive_json()
            assert event["type"] != "error", event
            if event["type"] == "run" and event["run"]["status"] != "running":
                run = event["run"]
                break
        assert run["status"] == "completed", run["error"]
        root = server.artifacts(run["id"])
        assert spice.verify(root) == 1
        path = root / case.id / "display.json"
        assert client.get("/api/trace/" + run["id"]).json()[case.id] == json.loads(
            path.read_text()
        )
        path.write_text("[]")
        assert client.get("/api/trace/" + run["id"]).status_code == 409
        with pytest.raises(ValueError, match="hash mismatch"):
            spice.verify(root)


def test_reject_invalid_transients():
    board = profile("synthetic")
    deck = "tran 0.001 0.002 0 0.001\nwrdata trace.txt v(ambient)\n"
    log = "No. of Data Rows : 2\nngspice-47 done"
    good = "time v(ambient)\n0.001 1\n0.002 2"
    assert len(spice.parse(deck, log, good, board)) == 2
    for trace in (
        good.replace("0.002", "0.0019"),
        good.replace("ambient", "other"),
        good.replace(" 1", " nan"),
        good.replace(" 2", " 2 3"),
    ):
        with pytest.raises(ValueError):
            spice.parse(deck, log, trace, board)
    with pytest.raises(ValueError):
        spice.parse(deck, log + "\nTransient simulation aborted", good, board)

"""`p21 hold`: one open connection, one print job per input line."""

import json
import queue

from p21studio import hold
from p21studio.printer import P21
from p21studio.transports import TransportError

LABEL = {"media": "14x40", "elements": [{"type": "text", "x": 4, "y": 2, "w": 276, "h": 92, "text": "{{name}}"}]}


def run(tmp_path, lines, ping_seconds=60.0, printer=None):
    source = tmp_path / "label.p21.json"
    source.write_text(json.dumps(LABEL), encoding="utf-8")
    waiting = queue.Queue()
    for line in lines:
        waiting.put(line if line is None or isinstance(line, str) else json.dumps({"source": str(source), **line}))
    out = []
    with P21(f"mock:{tmp_path}") as mock:
        code = hold.serve(printer or mock, waiting, ping_seconds, out.append)
    return code, out


def test_each_line_prints_one_label_on_the_same_connection(tmp_path):
    code, out = run(tmp_path, [{"values": {"name": "one"}}, {"values": {"name": "two"}}, None])

    assert code == 0
    assert [result["ok"] for result in out] == [True, True]
    assert len(list(tmp_path.glob("*.png"))) == 2


def test_a_bad_job_is_reported_and_the_next_job_still_prints(tmp_path):
    code, out = run(tmp_path, ["not json", json.dumps({"source": "missing.p21.json"}), {"values": {"name": "ok"}}, None])

    assert code == 0
    assert [result.get("error") for result in out] == ["label", "label", None]
    assert out[2]["ok"] is True


def test_hold_ends_with_the_connection_exit_code_when_the_idle_check_fails(tmp_path):
    class Gone:
        def readiness(self):
            raise TransportError("link lost")

    code, out = run(tmp_path, [], ping_seconds=0.01, printer=Gone())

    assert code == 4
    assert out == [{"ok": False, "event": "disconnected", "message": "link lost"}]


def test_a_print_on_a_lost_connection_is_reported_and_ends_hold(tmp_path):
    class Lost(P21):
        def print_image(self, *args, **kwargs):
            raise TransportError("link lost")

    code, out = run(tmp_path, [{"values": {"name": "one"}}, {"values": {"name": "two"}}], printer=Lost(f"mock:{tmp_path}"))

    assert code == 4
    assert out == [{"ok": False, "error": "connection", "message": "link lost"}]


def test_a_job_can_ask_for_several_copies(tmp_path):
    code, out = run(tmp_path, [{"values": {"name": "one"}, "copies": 3}, {"values": {"name": "two"}}, None])

    assert code == 0
    assert [result["sheets"] for result in out] == [3, 1]

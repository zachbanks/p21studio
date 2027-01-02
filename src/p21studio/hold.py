"""`p21 hold`: keep one printer connection open and print one job per input line.

A new connection takes seconds on Bluetooth LE. A service that holds the connection
prints at once. Each input line is a JSON object: {"source": "<label file>", "values": {...}, "copies": 1}.
`values` and `copies` are optional.
Each output line is a JSON object: first a `connected` event, then one result per job.
"""

from __future__ import annotations

import json
import queue
import sys
import threading
from collections.abc import Callable

from . import api, label as labelmod, protocol
from .printer import P21, PrinterError, PrinterNotReady
from .transports import TransportError

EXIT_OK, EXIT_CONNECTION = 0, 4


def stdin_lines() -> "queue.Queue[str | None]":
    """Read stdin on a thread, so that the caller can wait with a timeout. None marks the end."""
    lines: queue.Queue[str | None] = queue.Queue()

    def read() -> None:
        for line in sys.stdin:
            lines.put(line)
        lines.put(None)

    threading.Thread(target=read, daemon=True, name="p21-hold-stdin").start()
    return lines


def emit_line(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, default=str), flush=True)


def _print(printer: P21, line: str) -> dict:
    """Print one job. A connection error is not caught here: the connection is then unusable."""
    try:
        job = json.loads(line)
        label = api.load_source(job["source"])
        return api.print_labels(label, copies=job.get("copies"), values=job.get("values"), printer=printer)
    except PrinterNotReady as e:
        return {"ok": False, "error": "not_ready", "message": str(e)}
    except (labelmod.LabelError, protocol.ProtocolError, ValueError, TypeError, KeyError, OSError) as e:
        return {"ok": False, "error": "label", "message": str(e)}


def serve(printer: P21, lines: "queue.Queue[str | None]", ping_seconds: float, emit: Callable[[dict], None]) -> int:
    """Print each line on the open printer until the input ends or the connection is lost.

    While no job comes, ask the printer for its state every `ping_seconds`, so that a printer
    that was turned off is noticed before the next job and not during it.
    """
    while True:
        try:
            line = lines.get(timeout=ping_seconds)
        except queue.Empty:
            try:
                printer.readiness()
            except (TransportError, PrinterError) as e:
                emit({"ok": False, "event": "disconnected", "message": str(e)})
                return EXIT_CONNECTION
            continue
        if line is None:
            return EXIT_OK
        if not line.strip():
            continue
        try:
            emit(_print(printer, line))
        except (TransportError, PrinterError) as e:
            emit({"ok": False, "error": "connection", "message": str(e)})
            return EXIT_CONNECTION


def run(device: str | None, ping_seconds: float) -> int:
    """Connect, then serve stdin. A failed connection raises TransportError (exit code 4 in the CLI)."""
    spec = api.resolve_device(device)
    with P21(spec) as printer:
        emit_line({"ok": True, "event": "connected", "device": spec})
        return serve(printer, stdin_lines(), ping_seconds, emit_line)

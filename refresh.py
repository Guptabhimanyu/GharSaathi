"""Fetch the latest official documents and update the index. Safe to run repeatedly."""
import os
import threading
import time

import fetch
import ingest

INTERVAL = float(os.getenv("REFRESH_HOURS", "6")) * 3600  # how often the running app re-checks (set REFRESH_HOURS to change)
RETRY_AFTER_FAILURE = 1800  # seconds: try again sooner when a whole check failed
_lock = threading.Lock()
_state = {"running": False, "last": 0.0, "changed": False}


def refresh(force: bool = False) -> list[str]:
    changed = fetch.fetch_all(force=force)
    ingest.main()
    return changed


def _bg():
    ok = False
    try:
        refresh()
        _state["changed"] = True  # index/manifest were rewritten: tell the app to reload them
        ok = True
    except (Exception, SystemExit) as e:
        print("background refresh failed, keeping existing index:", e)
    finally:
        _state["last"] = time.time() if ok else time.time() - INTERVAL + RETRY_AFTER_FAILURE
        _state["running"] = False


def start_background(interval: float | None = None, now: bool = False) -> bool:
    """Start a refresh in a thread at most once per interval. Never blocks the page."""
    interval = INTERVAL if interval is None else interval
    with _lock:
        if _state["running"] or (not now and time.time() - _state["last"] < interval):
            return False
        _state["running"] = True
    threading.Thread(target=_bg, daemon=True).start()
    return True


def is_running() -> bool:
    return _state["running"]


def consume_changed() -> bool:
    changed, _state["changed"] = _state["changed"], False
    return changed


def status() -> dict:
    """What the app sidebar shows: running?, when the last check ended, when the next one is due, per-document results."""
    last = _state["last"]
    return {"running": _state["running"], "last": last, "interval_h": INTERVAL / 3600,
            "next_in_s": max(0.0, INTERVAL - (time.time() - last)) if last else 0.0, "report": dict(fetch.REPORT)}


if __name__ == "__main__":
    print("changed:", refresh() or "nothing")

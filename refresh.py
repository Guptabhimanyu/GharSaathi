"""Fetch the latest official documents and update the index. Safe to run repeatedly."""
import os
import threading
import time

import fetch
import ingest

INTERVAL = float(os.getenv("REFRESH_HOURS", "6")) * 3600  # how often the running app re-checks (set REFRESH_HOURS to change)
RETRY_AFTER_FAILURE = 1800  # seconds: try again sooner when a whole check failed
_lock = threading.Lock()
_state = {"running": False, "last": 0.0, "changed": False, "step": "", "error": "", "ok_at": 0.0}


def refresh(force: bool = False) -> list[str]:
    _state["step"] = "downloading documents"
    changed = fetch.fetch_all(force=force, progress=lambda n, t: _state.update(step=f"downloading documents ({n}/{t})"))
    _state["step"] = "rebuilding the search index" + (f" ({len(changed)} changed)" if changed else "")
    ingest.main()
    return changed


def _bg():
    ok = False
    try:
        refresh()
        _state.update(changed=True, error="", ok_at=time.time())  # index/manifest were rewritten: tell the app to reload them
        ok = True
    except (Exception, SystemExit) as e:
        _state["error"] = f"{type(e).__name__}: {e}"[:300]
        print("background refresh failed, keeping existing index:", e)
    finally:
        _state["last"] = time.time() if ok else time.time() - INTERVAL + RETRY_AFTER_FAILURE
        _state["running"], _state["step"] = False, ""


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
    """What the app sidebar shows: running (and which step), the last attempt, the next one, any error, per-document results."""
    last = _state["last"]
    return {"running": _state["running"], "step": _state["step"], "error": _state["error"], "last": last, "ok_at": _state["ok_at"],
            "interval_h": INTERVAL / 3600, "next_in_s": max(0.0, INTERVAL - (time.time() - last)) if last else 0.0,
            "report": dict(fetch.REPORT)}


if __name__ == "__main__":
    print("changed:", refresh() or "nothing")

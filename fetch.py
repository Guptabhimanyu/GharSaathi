"""Download/refresh scheme documents listed in sources.json (official .gov.in / .nic.in domains only).

Uses ETag / Last-Modified so unchanged files cost almost nothing, and a content hash so we only
re-embed documents whose text actually changed. If a site is down we keep the last good copy.
"""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

RAW, MANIFEST = Path("data/raw"), Path("data/manifest.json")
ALLOWED_SUFFIXES = (".gov.in", ".nic.in")
REPORT: dict = {}  # document id -> what happened in the latest check (shown in the app sidebar)
TIMEOUT = (8, 30)  # seconds to connect, seconds to read: a blocked or slow site is given up on quickly
HEADERS = {"User-Agent": "Mozilla/5.0 (housing-guide research project)"}


def _skip(sid: str, reason: str):
    have = any(RAW.glob(f"{sid}.*"))
    REPORT[sid] = f"failed ({reason}), " + ("using the saved copy" if have else "no copy yet")
    if have:
        print(f"warn {sid}: {reason}; keeping cached copy")
    else:
        print(f"MISSING {sid}: {reason}; no copy yet. Open the URL in your browser, save the file as data/raw/{sid}.pdf (or .txt), then run refresh.py again")


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        t.decompose()
    lines = (ln.strip() for ln in soup.get_text("\n").splitlines())
    return "\n".join(ln for ln in lines if ln)


def _fetch_one(s: dict, m: dict, force: bool) -> dict:
    """Download one document (runs in a worker thread). Returns what happened; the caller writes files and the manifest."""
    host = urlparse(s["url"]).hostname or ""
    if not host.endswith(ALLOWED_SUFFIXES):
        return {"report": "skipped (not an official .gov.in / .nic.in site)", "note": f"skip {s['id']}: {host} is not an allowed official domain"}
    headers = dict(HEADERS)
    if not force and m.get("etag"):
        headers["If-None-Match"] = m["etag"]
    if not force and m.get("last_modified"):
        headers["If-Modified-Since"] = m["last_modified"]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        r = requests.get(s["url"], headers=headers, timeout=TIMEOUT)
    except requests.RequestException as e:
        return {"fail": type(e).__name__}
    if r.status_code == 304:
        return {"report": "up to date", "m": {**m, "checked_at": now}}
    if r.status_code != 200:
        return {"fail": f"HTTP {r.status_code}"}
    if s["type"] == "html":
        try:
            html = r.content.decode("utf-8")
        except UnicodeDecodeError:
            html = r.content.decode(r.apparent_encoding or "latin-1", errors="replace")
        data, ext = html_to_text(html).encode(), "txt"
    else:
        data, ext = r.content, "pdf"
        if not data.startswith(b"%PDF"):
            return {"fail": "response is not a PDF"}
    digest = hashlib.sha256(data).hexdigest()
    m = {**m, "label": s["label"], "url": s["url"], "state": s.get("state", ""), "etag": r.headers.get("ETag"),
         "last_modified": r.headers.get("Last-Modified"), "checked_at": now}
    if digest != m.get("sha256"):
        return {"report": "updated", "changed": True, "write": (RAW / f"{s['id']}.{ext}", data),
                "m": {**m, "sha256": digest, "changed_at": now}, "note": f"updated {s['id']}"}
    return {"report": "up to date", "m": m}


def fetch_all(force: bool = False, progress=None) -> list[str]:
    """Check every source at the same time (4 at once) with short timeouts, so one slow site cannot hold up the rest."""
    RAW.mkdir(parents=True, exist_ok=True)
    REPORT.clear()
    manifest, changed = load_manifest(), []
    sources = json.loads(Path("sources.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = pool.map(lambda s: _fetch_one(s, manifest.get(s["id"], {}), force), sources)
        for n, (s, res) in enumerate(zip(sources, results), 1):
            if res.get("note"):
                print(res["note"])
            if "fail" in res:
                _skip(s["id"], res["fail"])
            else:
                REPORT[s["id"]] = res["report"]
                if res.get("write"):
                    res["write"][0].write_bytes(res["write"][1])
                if res.get("changed"):
                    changed.append(s["id"])
                if res.get("m"):
                    manifest[s["id"]] = res["m"]
            if progress:
                progress(n, len(sources))
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2))
    return changed


if __name__ == "__main__":
    print("changed:", fetch_all(force=False) or "nothing")

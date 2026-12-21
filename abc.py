"""Moves files that were copied into the wrong folder to where GharSaathi expects them.
Run it from the project folder:   python fix_layout.py
Then:   git add -A   and commit/push as usual (git will record them as moves)."""
import shutil
from pathlib import Path

WHERE = {
    "config.toml": ".streamlit",
    "banners.json": "static", "cities.json": "static", "places.json": "static",
    "scheme_rules.json": "static", "portal_documents.json": "static",
    "hero.svg": "static/img", "s1.svg": "static/img", "s2.svg": "static/img", "s3.svg": "static/img", "docs.svg": "static/img",
    "portal-documents-required.txt": "static/manual",
    "refresh.yml": ".github/workflows", "refresh_and_push.bat": "scripts", "build_places.py": "tools",
}
moved = 0
for name, folder in WHERE.items():
    src, dst = Path(name), Path(folder) / name
    if not src.exists():
        continue
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        print(f"skipped {name}: {dst} already exists (delete the loose copy if it is the old one)")
    else:
        shutil.move(str(src), str(dst))
        print(f"moved {name} -> {dst}")
        moved += 1
print(f"Done. {moved} file(s) moved." if moved else "Nothing to move: no loose files found.")
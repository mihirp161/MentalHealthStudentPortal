"""Builds the browser demo: a zip with the app, its pure Python libraries and a seeded database.

    python emulator/build_demo.py <output folder>

The output folder receives portal-bundle.zip. The host page files in emulator/host are copied by hand (see the
README), because they belong to the site that shows the demo.
"""
import importlib
import json
import os
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from portal import seed  # noqa: E402

LIBS = ["flask", "werkzeug", "jinja2", "markupsafe", "itsdangerous", "click", "blinker"]
SKIP_DIRS = {"__pycache__", "tests", "test"}
SKIP_SUFFIX = (".pyc", ".pyo", ".so", ".pyd", ".pyi", "py.typed")


def add_tree(zf, src, dest, skip_static=False):
    for folder, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (skip_static and d == "static")]
        for name in files:
            if name.endswith(SKIP_SUFFIX):
                continue
            path = os.path.join(folder, name)
            zf.write(path, os.path.join(dest, os.path.relpath(path, src)))


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp()
    db_path = os.path.join(work, "demo.sqlite3")
    meta = seed.build(db_path, n_students=5000, seed=2023, iterations=1000)
    bundle = os.path.join(out_dir, "portal-bundle.zip")
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(os.path.join(HERE, "boot.py"), "boot.py")
        zf.write(db_path, "demo.sqlite3")
        zf.writestr("demo_meta.json", json.dumps(meta))
        add_tree(zf, os.path.join(ROOT, "portal"), "portal", skip_static=True)
        for lib in LIBS:
            mod = importlib.import_module(lib)
            add_tree(zf, os.path.dirname(mod.__file__), os.path.join("lib", lib))
    shutil.rmtree(work)
    print("wrote %s (%.2f MB)" % (bundle, os.path.getsize(bundle) / 1048576))
    return bundle


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist"))

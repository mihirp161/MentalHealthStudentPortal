"""
Runs inside Pyodide (Python compiled to WebAssembly) in a browser Web Worker.

It starts the real Flask app on a private copy of a seeded SQLite database and answers the "requests" of the host
page by calling Flask's test client in the same process. There is no server and no network.
The functions below are the whole contract with the host page: setup, reset, request, login_as, whoami and links.
"""
import datetime
import json
import os
import shutil
import sys
import traceback
from urllib.parse import urlsplit

APP_DIR = "/app"
DB_PRISTINE = APP_DIR + "/demo.sqlite3"
DB_LIVE = "/tmp/portal.sqlite3"
_client = None
_static = ""
_figures = None


def setup(static_url, media_url, *_older):
    """media_url is the folder with the figures of the Benchmarks page (the post's figures on the site). _older
    swallows the dotMate address that a cached older worker.js may still pass."""
    global _static, _figures
    sys.path.insert(0, APP_DIR + "/lib")
    sys.path.insert(0, APP_DIR)
    os.chdir(APP_DIR)
    _static = static_url
    _figures = media_url or None
    # The libraries are copied in as plain folders, so importlib.metadata finds no package info for them. Flask only
    # reads the Werkzeug version to build a User-Agent string for its test client, so a fixed value is enough.
    import flask.testing
    flask.testing._werkzeug_version = "3"
    reset()
    return "ok"


def reset():
    """Gives back a fresh copy of the seeded database with its dates moved to today, and a signed out browser."""
    global _client
    from portal import create_app, seed
    shutil.copyfile(DB_PRISTINE, DB_LIVE)
    with open(APP_DIR + "/demo_meta.json") as fh:
        built = datetime.datetime.fromisoformat(json.load(fh)["built_at"])
    delta = int((datetime.datetime.now(datetime.timezone.utc) - built).total_seconds())
    seed.rebase(DB_LIVE, max(delta, 0))
    app = create_app(db_path=DB_LIVE, demo=True, static_base=_static, secret_key="demo", iterations=1000, figures_base=_figures)
    _client = app.test_client()
    return "ok"


def request(method, path, fields_json="[]"):
    """Handles one navigation. fields_json is a list of [name, value] pairs taken from the form that was sent."""
    data = {}
    for key, value in json.loads(fields_json):
        data.setdefault(key, []).append(value)
    if method.upper() == "POST":
        resp = _client.post(path, data=data)
    else:
        resp = _client.get(path)
    final, hops = path, 0
    while resp.status_code in (301, 302, 303, 307, 308) and hops < 8:
        loc = urlsplit(resp.headers["Location"])
        final = loc.path + ("?" + loc.query if loc.query else "")
        resp = _client.get(final)
        hops += 1
    if resp.status_code >= 500:
        traceback.print_exc()
    out = {"status": resp.status_code, "path": final, "type": resp.headers.get("Content-Type", ""), "redirected": hops > 0,
           "html": resp.get_data(as_text=True)}
    return json.dumps(out)


def login_as(uid):
    from portal import db as dbm
    with _client.session_transaction() as s:
        s.clear()
        if uid:
            conn = dbm.connect(DB_LIVE)
            s["role"] = "staff" if dbm.get_staff(conn, uid) else "student"
            conn.close()
            s["uid"] = uid
    return whoami()


def whoami():
    with _client.session_transaction() as s:
        return s.get("uid", "")


def links():
    """Addresses that the guided tour needs and that contain database numbers. Asked again before every step,
    because the visitor may have changed things (a private check-in is not a case anymore)."""
    from portal import db as dbm
    conn = dbm.connect(DB_LIVE)
    out = {}
    for key, sid in (("jordan_latest", "DD4202"), ("sam_latest", "DD4203"), ("priya_latest", "DD4204")):
        row = conn.execute("SELECT id, shared FROM checkins WHERE student_id = ? ORDER BY created_at DESC LIMIT 1", (sid,)).fetchone()
        if row:
            out[key] = "/me/checkin/%d/" % row["id"]
            if key == "sam_latest":
                out["sam_case"] = "/staff/case/%d/" % row["id"] if row["shared"] else "/staff/"
            if key == "priya_latest":
                out["priya_more"] = "/me/checkin/%d/more/" % row["id"]
    conn.close()
    return json.dumps(out)

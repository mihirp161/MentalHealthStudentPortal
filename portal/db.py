"""SQLite access. Plain SQL with placeholders everywhere, no string building of values."""
import json
import sqlite3

from . import codebook

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  phone TEXT,
  password_hash TEXT NOT NULL,
  dob TEXT,
  institution TEXT,
  academic_level TEXT,
  area_of_interest TEXT,
  created_at TEXT NOT NULL,
  pref_gender TEXT NOT NULL DEFAULT '',
  pref_language TEXT NOT NULL DEFAULT '',
  pref_language_other TEXT NOT NULL DEFAULT '',
  interpreter_ok INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS staff (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'counselor',
  gender TEXT NOT NULL DEFAULT '',
  languages TEXT NOT NULL DEFAULT 'en'
);
CREATE TABLE IF NOT EXISTS checkins (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  phq9 TEXT NOT NULL,
  gad7 TEXT NOT NULL,
  context TEXT NOT NULL,
  habits TEXT NOT NULL DEFAULT '{}',
  note TEXT NOT NULL DEFAULT '',
  followups TEXT NOT NULL DEFAULT '{}',
  phq9_total INTEGER NOT NULL,
  phq9_severity TEXT NOT NULL,
  gad7_total INTEGER NOT NULL,
  gad7_severity TEXT NOT NULL,
  self_harm_risk INTEGER NOT NULL DEFAULT 0,
  urgency TEXT NOT NULL,
  priority INTEGER NOT NULL DEFAULT 1,
  need INTEGER NOT NULL DEFAULT 1,
  shared INTEGER NOT NULL DEFAULT 0,
  contact_today INTEGER NOT NULL DEFAULT 0,
  shared_at TEXT,
  status TEXT NOT NULL DEFAULT 'new',
  assigned_to TEXT REFERENCES staff(id),
  taken_at TEXT,
  callback_code TEXT,
  resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  checkin_id INTEGER REFERENCES checkins(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  staff_id TEXT REFERENCES staff(id),
  body TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  read_at TEXT
);
-- What the keyword matcher found in each text field, and what the student said about it: NULL not asked yet,
-- 1 the student confirmed it, 0 the student said it was not what they meant.
CREATE TABLE IF NOT EXISTS codes (
  checkin_id INTEGER NOT NULL REFERENCES checkins(id) ON DELETE CASCADE,
  field TEXT NOT NULL,
  topic TEXT NOT NULL,
  tier TEXT NOT NULL,
  need INTEGER NOT NULL,
  confirmed INTEGER,
  codebook TEXT NOT NULL,
  PRIMARY KEY (checkin_id, field, topic)
);
-- A copy of portal/codebook.py, written every time the app starts, so the codes can be read with plain SQL.
CREATE TABLE IF NOT EXISTS codebook (
  topic TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  area TEXT NOT NULL,
  tier TEXT NOT NULL,
  need INTEGER NOT NULL,
  clicc TEXT NOT NULL,
  version TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_checkins_student ON checkins(student_id, created_at);
CREATE INDEX IF NOT EXISTS idx_checkins_queue ON checkins(shared, status, urgency);
CREATE INDEX IF NOT EXISTS idx_notifications_student ON notifications(student_id, created_at);
"""

# Columns added after the first version. A database made by the old code gets them when it is opened.
ADDED_COLUMNS = [("checkins", "habits", "TEXT NOT NULL DEFAULT '{}'"), ("checkins", "taken_at", "TEXT"),
                 ("checkins", "callback_code", "TEXT"), ("checkins", "note", "TEXT NOT NULL DEFAULT ''"),
                 ("checkins", "followups", "TEXT NOT NULL DEFAULT '{}'"),
                 ("checkins", "priority", "INTEGER NOT NULL DEFAULT 1"), ("checkins", "need", "INTEGER NOT NULL DEFAULT 1"),
                 ("checkins", "contact_today", "INTEGER NOT NULL DEFAULT 0"),
                 ("students", "pref_gender", "TEXT NOT NULL DEFAULT ''"), ("students", "pref_language", "TEXT NOT NULL DEFAULT ''"),
                 ("students", "pref_language_other", "TEXT NOT NULL DEFAULT ''"),
                 ("students", "interpreter_ok", "INTEGER NOT NULL DEFAULT 0"),
                 ("staff", "gender", "TEXT NOT NULL DEFAULT ''"), ("staff", "languages", "TEXT NOT NULL DEFAULT 'en'")]

URGENCY_SQL = "CASE c.urgency WHEN 'immediate' THEN 0 WHEN 'urgent' THEN 1 WHEN 'elevated' THEN 2 ELSE 3 END"
NOTIFICATION_KINDS = ("taken", "message", "closed", "reminder")


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init(db):
    for table, column, kind in ADDED_COLUMNS:
        have = [r["name"] for r in db.execute("PRAGMA table_info(%s)" % table)]
        if have and column not in have:
            db.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, kind))
    db.executescript(SCHEMA)
    db.execute("DELETE FROM codebook")
    for topic, book in codebook.BOOK.items():
        db.execute("INSERT INTO codebook (topic, label, area, tier, need, clicc, version) VALUES (?,?,?,?,?,?,?)",
                   (topic, codebook.community.TOPIC_LABELS[topic], codebook.community.AREA_OF[topic], book["tier"],
                    book["need"], json.dumps(book["clicc"]), codebook.VERSION))
    db.commit()


# ---- students ---------------------------------------------------------------------------------------
def get_student(db, student_id):
    return db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()


def student_by_email(db, email):
    return db.execute("SELECT * FROM students WHERE email = ?", (email,)).fetchone()


def next_student_id(db):
    row = db.execute("SELECT MAX(CAST(SUBSTR(id, 3) AS INTEGER)) AS n FROM students WHERE id LIKE 'DD%'").fetchone()
    return "DD%d" % ((row["n"] or 0) + 1)


def create_student(db, f):
    db.execute(
        "INSERT INTO students (id, name, email, phone, password_hash, dob, institution, academic_level, area_of_interest, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))",
        (f["id"], f["name"], f["email"], f.get("phone"), f["password_hash"], f.get("dob"),
         f.get("institution"), f.get("academic_level"), f.get("area_of_interest")),
    )
    db.commit()


PROFILE_FIELDS = ("name", "phone", "dob", "institution", "academic_level", "area_of_interest")
PREFERENCE_FIELDS = ("pref_gender", "pref_language", "pref_language_other", "interpreter_ok")


def update_student(db, student_id, f):
    cols = [c for c in PROFILE_FIELDS if c in f]
    if cols:
        db.execute("UPDATE students SET " + ", ".join(c + " = ?" for c in cols) + " WHERE id = ?",
                   [f[c] for c in cols] + [student_id])
        db.commit()


def update_preferences(db, student_id, f):
    db.execute("UPDATE students SET pref_gender = ?, pref_language = ?, pref_language_other = ?, interpreter_ok = ?"
               " WHERE id = ?", (f["pref_gender"], f["pref_language"], f["pref_language_other"], int(f["interpreter_ok"]),
                                 student_id))
    db.commit()


def set_password(db, student_id, password_hash):
    db.execute("UPDATE students SET password_hash = ? WHERE id = ?", (password_hash, student_id))
    db.commit()


def delete_student(db, student_id):
    db.execute("DELETE FROM students WHERE id = ?", (student_id,))
    db.commit()


def all_student_ids(db):
    return [(r["id"], r["name"]) for r in db.execute("SELECT id, name FROM students")]


def get_staff(db, staff_id):
    return db.execute("SELECT * FROM staff WHERE id = ?", (staff_id,)).fetchone()


def all_staff(db):
    return db.execute("SELECT * FROM staff ORDER BY id").fetchall()


# ---- check-ins --------------------------------------------------------------------------------------
def create_checkin(db, student_id, phq9, gad7, result, shared, note="", followups=None, codes=()):
    """Stores a check-in with its coded text. followups holds the raw follow-up answers (scoring.clean_followups)."""
    cur = db.execute(
        "INSERT INTO checkins (student_id, created_at, phq9, gad7, context, habits, note, followups, phq9_total, phq9_severity,"
        " gad7_total, gad7_severity, self_harm_risk, urgency, priority, need, shared, shared_at)"
        " VALUES (?, datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
        + ("datetime('now')" if shared else "NULL") + ")",
        (student_id, json.dumps(phq9), json.dumps(gad7), json.dumps(result["context"]), json.dumps(result.get("habits") or {}),
         note, json.dumps(followups or {}), result["phq9_total"], result["phq9_severity"], result["gad7_total"],
         result["gad7_severity"], int(result["self_harm_risk"]), result["urgency"], result.get("priority", 1),
         result.get("need", 1), int(shared)),
    )
    set_codes(db, cur.lastrowid, codes, commit=False)
    db.commit()
    return cur.lastrowid


def rescore(db, checkin_id, result, followups):
    """Stores new follow-up answers and the urgency, priority and need that follow from them."""
    db.execute("UPDATE checkins SET followups = ?, urgency = ?, priority = ?, need = ? WHERE id = ?",
               (json.dumps(followups), result["urgency"], result["priority"], result["need"], checkin_id))
    db.commit()


def set_codes(db, checkin_id, codes, commit=True):
    db.execute("DELETE FROM codes WHERE checkin_id = ?", (checkin_id,))
    for c in codes:
        db.execute("INSERT OR REPLACE INTO codes (checkin_id, field, topic, tier, need, confirmed, codebook)"
                   " VALUES (?,?,?,?,?,?,?)", (checkin_id, c["field"], c["topic"], c["tier"], c["need"],
                                               None if c.get("confirmed") is None else int(c["confirmed"]),
                                               c.get("codebook", codebook.VERSION)))
    if commit:
        db.commit()


def get_codes(db, checkin_id):
    """The coded text of one check-in, as dicts with confirmed as None, True or False."""
    rows = db.execute("SELECT * FROM codes WHERE checkin_id = ? ORDER BY rowid", (checkin_id,)).fetchall()
    return [{"field": r["field"], "topic": r["topic"], "tier": r["tier"], "need": r["need"], "codebook": r["codebook"],
             "confirmed": None if r["confirmed"] is None else bool(r["confirmed"])} for r in rows]


def set_confirmed(db, checkin_id, topic, value):
    """Records the student's answer about a topic, for every field it was found in. Returns the number of codes."""
    cur = db.execute("UPDATE codes SET confirmed = ? WHERE checkin_id = ? AND topic = ?",
                     (None if value is None else int(value), checkin_id, topic))
    db.commit()
    return cur.rowcount


def get_checkin(db, checkin_id):
    return db.execute("SELECT * FROM checkins WHERE id = ?", (checkin_id,)).fetchone()


def get_case(db, checkin_id):
    """A shared check-in with the names that the staff pages show. None for a private check-in."""
    return db.execute(
        "SELECT c.*, s.name AS student_name, st.name AS staff_name FROM checkins c JOIN students s ON s.id = c.student_id"
        " LEFT JOIN staff st ON st.id = c.assigned_to WHERE c.id = ? AND c.shared = 1", (checkin_id,)).fetchone()


def student_checkins(db, student_id, shared_only=False):
    sql = "SELECT * FROM checkins WHERE student_id = ?" + (" AND shared = 1" if shared_only else "") + " ORDER BY created_at"
    return db.execute(sql, (student_id,)).fetchall()


def latest_checkin(db, student_id):
    return db.execute("SELECT * FROM checkins WHERE student_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                      (student_id,)).fetchone()


def set_shared(db, checkin_id, shared, today=False):
    if shared:
        db.execute("UPDATE checkins SET shared = 1, shared_at = datetime('now'), status = 'new', assigned_to = NULL,"
                   " taken_at = NULL, callback_code = NULL, resolved_at = NULL, contact_today = ? WHERE id = ?",
                   (int(today), checkin_id))
    else:
        db.execute("UPDATE checkins SET shared = 0, shared_at = NULL, status = 'new', assigned_to = NULL,"
                   " taken_at = NULL, callback_code = NULL, resolved_at = NULL, contact_today = 0 WHERE id = ?",
                   (checkin_id,))
    db.commit()


def queue(db, urgency=None):
    sql = ("SELECT c.*, s.name AS student_name, st.name AS staff_name FROM checkins c JOIN students s ON s.id = c.student_id"
           " LEFT JOIN staff st ON st.id = c.assigned_to WHERE c.shared = 1 AND c.status != 'resolved'")
    args = []
    if urgency:
        sql += " AND c.urgency = ?"
        args.append(urgency)
    sql += " ORDER BY " + URGENCY_SQL + ", c.priority, c.shared_at DESC"
    return db.execute(sql, args).fetchall()


def shared_since(db, stamp):
    """Shared check-ins made on or after stamp, for the trends page, with their codes."""
    rows = db.execute("SELECT * FROM checkins WHERE shared = 1 AND created_at >= ? ORDER BY id", (stamp,)).fetchall()
    codes = {}
    for r in db.execute("SELECT c.* FROM codes c JOIN checkins k ON k.id = c.checkin_id WHERE k.shared = 1"
                        " AND k.created_at >= ?", (stamp,)):
        codes.setdefault(r["checkin_id"], []).append(
            {"field": r["field"], "topic": r["topic"], "tier": r["tier"], "need": r["need"],
             "confirmed": None if r["confirmed"] is None else bool(r["confirmed"])})
    return rows, codes


def claim(db, checkin_id, staff_id, code):
    """Takes a shared check-in that nobody has taken. Returns True when this call took it."""
    cur = db.execute("UPDATE checkins SET status = 'assigned', assigned_to = ?, taken_at = datetime('now'), callback_code = ?"
                     " WHERE id = ? AND shared = 1 AND status = 'new'", (staff_id, code, checkin_id))
    db.commit()
    return cur.rowcount == 1


def resolve(db, checkin_id):
    """Closes a shared check-in. Returns True when it was still open."""
    cur = db.execute("UPDATE checkins SET status = 'resolved', resolved_at = datetime('now') WHERE id = ? AND shared = 1"
                     " AND status != 'resolved'", (checkin_id,))
    db.commit()
    return cur.rowcount == 1


# ---- notifications ----------------------------------------------------------------------------------
def notify(db, student_id, kind, checkin_id=None, staff_id=None, body=""):
    if kind not in NOTIFICATION_KINDS:
        raise ValueError("unknown notification kind %r" % kind)
    db.execute("INSERT INTO notifications (student_id, checkin_id, kind, staff_id, body, created_at)"
               " VALUES (?, ?, ?, ?, ?, datetime('now'))", (student_id, checkin_id, kind, staff_id, body))
    db.commit()


def notifications(db, student_id, limit=None):
    sql = ("SELECT n.*, st.name AS staff_name, c.created_at AS checkin_created_at, c.urgency, c.callback_code, c.shared_at,"
           " c.status AS checkin_status FROM notifications n LEFT JOIN staff st ON st.id = n.staff_id"
           " LEFT JOIN checkins c ON c.id = n.checkin_id WHERE n.student_id = ? ORDER BY n.created_at DESC, n.id DESC")
    if limit:
        sql += " LIMIT %d" % int(limit)
    return db.execute(sql, (student_id,)).fetchall()


def unread_count(db, student_id):
    return db.execute("SELECT COUNT(*) AS n FROM notifications WHERE student_id = ? AND read_at IS NULL",
                      (student_id,)).fetchone()["n"]


def mark_read(db, student_id):
    db.execute("UPDATE notifications SET read_at = datetime('now') WHERE student_id = ? AND read_at IS NULL", (student_id,))
    db.commit()


def case_messages(db, checkin_id):
    return db.execute("SELECT n.*, st.name AS staff_name FROM notifications n LEFT JOIN staff st ON st.id = n.staff_id"
                      " WHERE n.checkin_id = ? AND n.kind = 'message' ORDER BY n.created_at, n.id", (checkin_id,)).fetchall()


def reminder_due(db, student_id, days):
    """True when the newest check-in is at least `days` old and no reminder was sent since it."""
    row = db.execute(
        "SELECT MAX(created_at) AS last FROM checkins WHERE student_id = ?", (student_id,)).fetchone()
    if not row or not row["last"]:
        return False
    old = db.execute("SELECT julianday('now') - julianday(?) >= ? AS due", (row["last"], days)).fetchone()["due"]
    if not old:
        return False
    sent = db.execute("SELECT 1 FROM notifications WHERE student_id = ? AND kind = 'reminder' AND created_at >= ?",
                      (student_id, row["last"])).fetchone()
    return sent is None

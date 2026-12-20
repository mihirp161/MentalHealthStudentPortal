"""The Flask application: students, counseling staff and the community directory."""
import datetime
import hmac
import json
import os
import re
import secrets
import time
from contextlib import closing
from functools import wraps

from flask import Flask, abort, flash, g, redirect, render_template, request, session
from markupsafe import Markup

from . import benchmarks, campus, charts, codebook, community, scoring, security, trends
from . import db as dbm

URGENCY_LABEL = {"immediate": "Immediate", "urgent": "Urgent", "elevated": "Elevated", "routine": "Routine"}
CSSRS_LABEL = {"high": "high", "moderate": "moderate", "low": "low", "none": "no yes answers", None: "not answered"}
ID_PATTERN = re.compile(r"^DD\d{1,7}$")
MESSAGE_MAX = 500


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def ago(stamp):
    if not stamp:
        return ""
    then = datetime.datetime.strptime(stamp[:19], "%Y-%m-%d %H:%M:%S")
    secs = max(int((_now() - then).total_seconds()), 0)
    if secs < 90:
        return "just now"
    for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if secs >= size:
            n = secs // size
            return "%d %s%s ago" % (n, word, "" if n == 1 else "s")
    return "just now"


def nice_date(stamp):
    return datetime.datetime.strptime(stamp[:10], "%Y-%m-%d").strftime("%b %d, %Y").replace(" 0", " ") if stamp else ""


def day_name(day):
    return day.strftime("%a, %b %d").replace(" 0", " ")


def first_name(name):
    return (name or "").split()[0] if name else ""


def checkin_view(row, codes=None):
    """A check-in row with its JSON columns read, in the shape that community.topics_for_checkin expects."""
    return {"self_harm_risk": bool(row["self_harm_risk"]), "phq9_total": row["phq9_total"], "gad7_total": row["gad7_total"],
            "context": list(json.loads(row["context"])), "habits": json.loads(row["habits"] or "{}"), "codes": codes}


def promise(row):
    """What the student was told about the reach-out for a shared check-in: the text and the last day."""
    if not row["shared_at"]:
        return None
    return {"text": campus.reach_out_text(row["urgency"]), "due": campus.due_date(row["shared_at"], row["urgency"])}


def notice_text(n):
    """Title and body of one notification, from what was stored when it was created."""
    staff = n["staff_name"] or "A counselor"
    who = first_name(n["staff_name"]) if n["staff_name"] else "the counselor"
    when = nice_date(n["checkin_created_at"]) if n["checkin_created_at"] else "earlier"
    c = campus.COUNSELING
    if n["kind"] == "taken":
        info = json.loads(n["body"] or "{}")
        body = ("%s took your check-in from %s. Expect a call from %s or an email from %s %s%s. Your call-back code is "
                "“%s”, and %s will say it at the start of the call. If a caller does not know it, hang up "
                "and call %s yourself." % (staff, when, c["phone"], c["email"], info.get("window", "soon"),
                                          (" (by " + info["due"] + ")") if info.get("due") else "", info.get("code", ""),
                                          who, c["phone"]))
        return "A counselor took your check-in", body
    if n["kind"] == "message":
        return "A note from %s" % staff, n["body"]
    if n["kind"] == "closed":
        return ("Your check-in was closed",
                "%s closed your check-in from %s. If you want to talk again, share a new check-in at any time or call %s."
                % (staff, when, c["phone"]))
    days = n["body"] or str(campus.REMINDER_DAYS)
    return ("Time for another check-in?",
            "Your last check-in was %s days ago. A new one takes about three minutes, and it stays private unless you "
            "share it." % days)


def parse_followups(form, offered, before):
    """Reads the follow-up form. A section that was left empty stays unanswered, and "skip" keeps what was there."""
    if form.get("skip"):
        f = dict(before)
        f.update(offered=offered, done=True)
        return scoring.clean_followups(f)
    f = {"offered": offered, "done": True, "cssrs": {}, "taps2": {}, "tests": {}, "other_drug": form.get("taps2_other_what", "")}
    for k in scoring.CSSRS_KEYS:
        v = form.get("cssrs_" + k)
        if "cssrs" in offered and v in ("0", "1"):
            f["cssrs"][k] = int(v)
    for s in offered:
        if s.startswith("taps2:"):
            key = s[6:]
            vals = [form.get("taps2_%s_%d" % (key, i)) for i in range(scoring.TAPS2_SIZE[key])]
            if vals[0] in ("0", "1"):
                f["taps2"][key] = [int(v) if v in ("0", "1") else None for v in vals]
        elif s.startswith("test:"):
            key = s[5:]
            vals = [form.get("test_%s_%d" % (key, i)) for i in range(4)]
            if all(v in ("1", "2", "3", "4", "5") for v in vals):
                f["tests"][key] = [int(v) for v in vals]
    return scoring.clean_followups(f)


def create_app(db_path=None, demo=False, static_base=None, secret_key=None, iterations=None, figures_base=None):
    app = Flask(__name__, static_folder=None if static_base else "static")
    app.config.update(
        DB_PATH=db_path or os.environ.get("PORTAL_DB", "portal.sqlite3"),
        DEMO=demo,
        STATIC_BASE=static_base,
        FIGURES_BASE=figures_base,
        SECRET_KEY=secret_key or os.environ.get("PORTAL_SECRET") or secrets.token_hex(32),
        ITERATIONS=iterations or int(os.environ.get("PORTAL_PBKDF2_ITERATIONS", security.DEFAULT_ITERATIONS)),
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.extensions["fails"] = {}
    with closing(dbm.connect(app.config["DB_PATH"])) as conn:        # adds the newer columns to an older database
        dbm.init(conn)

    # ---- plumbing --------------------------------------------------------------------------------------
    def get_db():
        if "db" not in g:
            g.db = dbm.connect(app.config["DB_PATH"])
        return g.db

    app.reset_state = lambda: app.extensions.update(fails={})

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = security.new_token()
        return session["csrf"]

    @app.before_request
    def load_user():
        g.user, g.role = None, None
        uid, role = session.get("uid"), session.get("role")
        if uid and role == "student":
            g.user = dbm.get_student(get_db(), uid)
        elif uid and role == "staff":
            g.user = dbm.get_staff(get_db(), uid)
        if g.user is not None:
            g.role = role
        elif uid:
            session.pop("uid", None)
            session.pop("role", None)
        if request.method == "POST":
            expected = session.get("csrf")
            if not expected or not hmac.compare_digest(request.form.get("_csrf", ""), expected):
                abort(400)
        elif g.role == "student" and dbm.reminder_due(get_db(), g.user["id"], campus.REMINDER_DAYS):
            last = dbm.latest_checkin(get_db(), g.user["id"])
            days = (_now() - datetime.datetime.strptime(last["created_at"][:19], "%Y-%m-%d %H:%M:%S")).days
            dbm.notify(get_db(), g.user["id"], "reminder", last["id"], body=str(days))

    def static_url(name):
        return (app.config["STATIC_BASE"] + name) if app.config["STATIC_BASE"] else "/static/" + name

    def figure_url(name):
        """The figures of the Benchmarks page are in static/bench, unless the app is told where else to find them."""
        return (app.config["FIGURES_BASE"] + name) if app.config["FIGURES_BASE"] else static_url("bench/" + name)

    app.jinja_env.globals.update(
        csrf_field=lambda: Markup('<input type="hidden" name="_csrf" value="%s">' % csrf_token()),
        static_url=static_url,
        figure_url=figure_url,
        demo=lambda: app.config["DEMO"],
        URGENCY_LABEL=URGENCY_LABEL,
        COUNSELING=campus.COUNSELING,
        phone=lambda: Markup('<span class="nowrap">%s</span>') % campus.COUNSELING["phone"],
        CAMPUS=campus.NAME,
        TOPIC_LABELS=community.TOPIC_LABELS,
        FIELDS=codebook.FIELDS,
        NEEDS=codebook.NEEDS,
        CSSRS_LABEL=CSSRS_LABEL,
        CHECKED=community.CHECKED,
    )
    app.jinja_env.filters.update(ago=ago, nice_date=nice_date, day_name=day_name, first_name=first_name)

    @app.context_processor
    def inject():
        unread = dbm.unread_count(get_db(), g.user["id"]) if g.get("role") == "student" else 0
        return {"me": g.get("user"), "role": g.get("role"), "unread": unread}

    def login_required(role):
        def deco(fn):
            @wraps(fn)
            def wrapper(*a, **kw):
                if g.role != role:
                    flash("Please sign in first.")
                    return redirect("/")
                return fn(*a, **kw)
            return wrapper
        return deco

    def home_for(role):
        return "/me/" if role == "student" else "/staff/"

    def error(code, title, text):
        return render_template("error.html", code=code, title=title, text=text), code

    @app.errorhandler(400)
    def e400(_e):
        return error(400, "That did not work", "The form that was sent is not valid anymore. Go back, reload the page and try again.")

    @app.errorhandler(404)
    def e404(_e):
        return error(404, "Page not found", "There is nothing at this address.")

    @app.errorhandler(500)
    def e500(_e):
        return error(500, "Something broke", "The page could not be built. The error was written to the log.")

    def suggestions(topics, short=False):
        return {"topics": topics, "crisis": "crisis" in topics, "groups": community.groups_for(topics, short),
                "all_groups": len(community.groups_for(topics)),
                "notes": community.notes_for(topics, limit=3 if short else None),
                "risk": [t for t in topics if t in community.RISK_TO_OTHERS]}

    def rescore(row):
        """Scores a stored check-in again after its follow-up answers or its codes changed."""
        codes = dbm.get_codes(get_db(), row["id"])
        f = scoring.clean_followups(json.loads(row["followups"] or "{}"))
        result = scoring.score(json.loads(row["phq9"]), json.loads(row["gad7"]), json.loads(row["context"]),
                               json.loads(row["habits"] or "{}"), f, codes)
        dbm.rescore(get_db(), row["id"], result, f)
        return result

    # ---- public pages ----------------------------------------------------------------------------------
    @app.get("/")
    def home():
        if g.role:
            return redirect(home_for(g.role))
        return render_template("home.html")

    @app.post("/login/")
    def login():
        role = request.form.get("role", "student")
        ident = request.form.get("id", "").strip()
        password = request.form.get("password", "")
        fails = app.extensions["fails"]
        count, until = fails.get(ident, (0, 0))
        if until > time.time():
            flash("Too many wrong attempts. Wait a minute and try again.")
            return redirect("/")
        row = dbm.get_staff(get_db(), ident) if role == "staff" else dbm.get_student(get_db(), ident)
        if row is not None and security.verify_password(password, row["password_hash"]):
            fails.pop(ident, None)
            session.clear()
            session["uid"], session["role"] = row["id"], role if role == "staff" else "student"
            return redirect(home_for(session["role"]))
        count += 1
        fails[ident] = (count, time.time() + 60 if count >= 5 else 0)
        flash("The ID or the password is wrong.")
        return redirect("/")

    @app.post("/logout/")
    def logout():
        session.clear()
        return redirect("/")

    @app.get("/about/")
    def about():
        return render_template("about.html", tests=scoring.TESTS)

    @app.get("/benchmarks/")
    def benchmarks_page():
        entry = benchmarks.pick(request.args.get("r", ""))
        return render_template("benchmarks.html", entries=benchmarks.entries(), entry=entry, table=benchmarks.table(entry))

    @app.get("/goodbye/")
    def goodbye():
        return render_template("goodbye.html")

    @app.route("/register/", methods=["GET", "POST"])
    def register():
        form = request.form if request.method == "POST" else {}
        if request.method == "POST":
            f = {k: form.get(k, "").strip() for k in ("name", "email", "phone", "dob", "institution", "academic_level", "area_of_interest")}
            f["email"] = f["email"].lower()
            password = form.get("password", "")
            problem = None
            if not f["name"]:
                problem = "Please enter your name."
            elif "@" not in f["email"]:
                problem = "Please enter a valid email address."
            elif len(password) < 8:
                problem = "The password needs at least 8 characters."
            elif dbm.student_by_email(get_db(), f["email"]):
                problem = "There is already an account with that email address."
            if problem:
                flash(problem)
            else:
                f["id"] = dbm.next_student_id(get_db())
                f["password_hash"] = security.hash_password(password, app.config["ITERATIONS"])
                dbm.create_student(get_db(), f)
                session.clear()
                session["uid"], session["role"] = f["id"], "student"
                flash("Your student ID is %s. You use it to sign in, so write it down." % f["id"])
                return redirect("/me/")
        return render_template("register.html", form=form, on_behalf=False)

    @app.get("/community/")
    def community_page():
        q = " ".join(request.args.get("q", "").split())[:200]
        picked = [t for t in request.args.get("t", "").split(",") if t in community.TOPICS]
        basis = None
        if q:
            topics = community.detect(q)
        elif picked:
            topics = picked
        else:
            topics = []
            if g.role == "student":
                last = dbm.latest_checkin(get_db(), g.user["id"])
                if last is not None:
                    topics = community.topics_for_checkin(checkin_view(last, dbm.get_codes(get_db(), last["id"])))
                    basis = last["created_at"] if topics else None
        areas = [(area, [(t, community.TOPIC_LABELS[t]) for t in ts if t != "crisis"]) for area, ts in community.AREAS]
        return render_template("community.html", q=q, picked=picked, basis=basis, s=suggestions(topics), areas=areas,
                               crisis_lines=scoring.CRISIS)

    # ---- student ---------------------------------------------------------------------------------------
    @app.get("/me/")
    @login_required("student")
    def me():
        rows = dbm.student_checkins(get_db(), g.user["id"])
        fresh = [n for n in dbm.notifications(get_db(), g.user["id"], limit=3) if n["read_at"] is None]
        return render_template("student_home.html", rows=rows, chart=charts.trend_svg(rows) if rows else None,
                               fresh=[(n, notice_text(n)) for n in fresh])

    @app.get("/me/notifications/")
    @login_required("student")
    def notifications():
        rows = dbm.notifications(get_db(), g.user["id"])
        items = [(n, notice_text(n), n["read_at"] is None) for n in rows]
        dbm.mark_read(get_db(), g.user["id"])
        return render_template("notifications.html", items=items)

    @app.route("/me/checkin/", methods=["GET", "POST"])
    @login_required("student")
    def checkin():
        form = request.form if request.method == "POST" else {}
        if request.method == "POST":
            try:
                phq = [int(form["phq%d" % i]) for i in range(9)]
                gad = [int(form["gad%d" % i]) for i in range(7)]
                habits = scoring.clean_habits({"ai": int(form["ai"]), "taps": {k: int(form["taps_" + k]) for k in scoring.TAPS1_KEYS},
                                               "addictions": form.getlist("add"), "other": form.get("add_other", "")})
                ctx = {k: True for k, _ in scoring.CONTEXT if form.get("ctx_" + k)}
                note = " ".join(form.get("note", "").split())[:scoring.NOTE_MAX]
                codes = codebook.code_fields({"other": habits["other"], "note": note})
                offered = scoring.offered_sections(phq, habits, codes)
                followups = scoring.clean_followups({"offered": offered, "done": not offered})
                result = scoring.score(phq, gad, ctx, habits, followups, codes)
            except (KeyError, ValueError):
                flash("Please answer every question with choices before you send the check-in. The list of things "
                      "you feel addicted to and the last box are the only parts you can leave empty.")
            else:
                cid = dbm.create_checkin(get_db(), g.user["id"], phq, gad, result, False, note, followups, codes)
                return redirect("/me/checkin/%d/%s" % (cid, "more/" if offered else ""))
        return render_template("checkin.html", form=form, phq=scoring.PHQ9_ITEMS, gad=scoring.GAD7_ITEMS,
                               answers=scoring.ANSWERS, context=scoring.CONTEXT, ai_item=scoring.AI_ITEM,
                               agree=scoring.AGREE, taps=scoring.TAPS1_ITEMS, frequency=scoring.FREQUENCY,
                               addiction_groups=scoring.ADDICTION_GROUPS, other_max=scoring.OTHER_MAX,
                               note_max=scoring.NOTE_MAX, picked=form.getlist("add") if form else [])

    def own_checkin(cid):
        row = dbm.get_checkin(get_db(), cid)
        if row is None or row["student_id"] != g.user["id"]:
            abort(404)
        return row

    @app.route("/me/checkin/<int:cid>/more/", methods=["GET", "POST"])
    @login_required("student")
    def checkin_more(cid):
        row = own_checkin(cid)
        before = scoring.clean_followups(json.loads(row["followups"] or "{}"))
        offered = before["offered"]
        if not offered:
            return redirect("/me/checkin/%d/" % cid)
        if request.method == "POST":
            f = parse_followups(request.form, offered, before)
            codes = dbm.get_codes(get_db(), cid)
            kept = [c for c in codes if c["field"] != "other_drug"]
            fresh = codebook.code_text("other_drug", f["other_drug"]) if f["other_drug"] else []
            dbm.set_codes(get_db(), cid, kept + codebook.merge([c for c in codes if c["field"] == "other_drug"], fresh))
            dbm.rescore(get_db(), cid, rescore_dict(row, f), f)
            return redirect("/me/checkin/%d/" % cid)
        sections = {"cssrs": "cssrs" in offered,
                    "taps2": [t for t in scoring.TAPS2 if "taps2:" + t[0] in offered],
                    "tests": [(k, scoring.TESTS[k], scoring.test_items(k)) for k in scoring.TESTS if "test:" + k in offered]}
        live = codebook.live(dbm.get_codes(get_db(), cid))
        crisis = scoring.CRISIS if (row["self_harm_risk"] or any(c["topic"] == "crisis" for c in live)) else None
        return render_template("checkin_more.html", c=row, f=before, sections=sections, crisis=crisis,
                               cssrs=scoring.CSSRS_ITEMS, yes_no=scoring.YES_NO, scale=scoring.TEST_SCALE,
                               instruction=scoring.TEST_INSTRUCTION, other_what=scoring.TAPS2_OTHER_WHAT,
                               other_max=scoring.OTHER_MAX)

    def rescore_dict(row, f):
        codes = dbm.get_codes(get_db(), row["id"])
        return scoring.score(json.loads(row["phq9"]), json.loads(row["gad7"]), json.loads(row["context"]),
                             json.loads(row["habits"] or "{}"), f, codes)

    @app.get("/me/checkin/<int:cid>/")
    @login_required("student")
    def checkin_result(cid):
        row = own_checkin(cid)
        codes = dbm.get_codes(get_db(), cid)
        view = checkin_view(row, codes)
        live = codebook.live(codes)
        s = suggestions(community.topics_for_checkin(view), short=True)
        staff = dbm.get_staff(get_db(), row["assigned_to"]) if row["assigned_to"] else None
        risk = [c for c in codes if c["topic"] in community.RISK_TO_OTHERS and c["confirmed"] is not False]
        risk_topics = []
        for c in risk:
            if c["topic"] not in [t for t, _ in risk_topics]:
                risk_topics.append((c["topic"], c["confirmed"]))
        written = []
        for c in codes:
            if c["topic"] not in community.RISK_TO_OTHERS and c["topic"] not in [w[0] for w in written]:
                written.append((c["topic"], c["confirmed"], c["field"]))
        crisis = row["self_harm_risk"] or any(c["topic"] == "crisis" for c in live)
        return render_template("checkin_result.html", c=row, crisis=scoring.CRISIS if crisis else None,
                               ctx=[scoring.CONTEXT_LABELS[k] for k in view["context"] if k in scoring.CONTEXT_LABELS],
                               habits=scoring.describe_habits(view["habits"]), s=s, promise=promise(row), staff=staff,
                               reach_text=campus.reach_out_text(row["urgency"]), f=scoring.describe_followups(json.loads(row["followups"] or "{}")),
                               risk=risk_topics, written=written, prefs=campus.preference_text(g.user),
                               messages=dbm.case_messages(get_db(), cid) if row["shared"] else [])

    @app.post("/me/checkin/<int:cid>/codes/")
    @login_required("student")
    def checkin_codes(cid):
        row = own_checkin(cid)
        topic, answer = request.form.get("topic", ""), request.form.get("answer", "")
        value = {"yes": True, "today": True, "no": False, "undo": None}.get(answer, "bad")
        if topic not in community.TOPICS or value == "bad" or not dbm.set_confirmed(get_db(), cid, topic, value):
            abort(400)
        result = rescore(dbm.get_checkin(get_db(), cid))
        if answer == "today" and row["status"] != "resolved":
            dbm.set_shared(get_db(), cid, True, today=True)
            flash("The counseling staff can now see this check-in, and you asked to be contacted today. A counselor "
                  "will reach out %s." % campus.reach_out_text(result["urgency"]))
        elif answer == "no":
            flash("Thank you. That part no longer counts toward this check-in, and you can undo it below.")
        return redirect("/me/checkin/%d/" % cid)

    @app.post("/me/checkin/<int:cid>/share/")
    @login_required("student")
    def checkin_share(cid):
        row = own_checkin(cid)
        share = request.form.get("share") == "1"
        if row["status"] == "resolved" and not share:
            flash("A counselor already closed this check-in, so it stays in their records.")
        else:
            dbm.set_shared(get_db(), cid, share)
            if share:
                flash("The counseling staff can now see this check-in. A counselor will reach out %s."
                      % campus.reach_out_text(row["urgency"]))
            else:
                flash("This check-in is private again.")
        return redirect("/me/checkin/%d/" % cid)

    @app.route("/me/profile/", methods=["GET", "POST"])
    @login_required("student")
    def profile():
        if request.method == "POST":
            f = {k: request.form.get(k, "").strip() for k in dbm.PROFILE_FIELDS}
            if not f["name"]:
                flash("The name cannot be empty.")
            else:
                dbm.update_student(get_db(), g.user["id"], f)
                flash("Your profile was updated.")
                return redirect("/me/profile/")
        return render_template("profile.html", s=g.user, form=request.form if request.method == "POST" else g.user,
                               action="/me/profile/", staff_view=False, genders=campus.GENDERS, languages=campus.LANGUAGES,
                               other_max=campus.LANGUAGE_OTHER_MAX)

    @app.post("/me/preferences/")
    @login_required("student")
    def preferences():
        f = {"pref_gender": request.form.get("pref_gender", ""), "pref_language": request.form.get("pref_language", ""),
             "pref_language_other": " ".join(request.form.get("pref_language_other", "").split())[:campus.LANGUAGE_OTHER_MAX],
             "interpreter_ok": request.form.get("interpreter_ok") == "1"}
        if f["pref_gender"] not in campus.GENDER_LABELS or f["pref_language"] not in campus.LANGUAGE_LABELS:
            abort(400)
        if f["pref_language"] != "other":
            f["pref_language_other"] = ""
        dbm.update_preferences(get_db(), g.user["id"], f)
        flash("Your counselor preferences were saved. The counseling center tries to follow them, and it is not always possible.")
        return redirect("/me/profile/")

    @app.post("/me/password/")
    @login_required("student")
    def change_password():
        if not security.verify_password(request.form.get("current", ""), g.user["password_hash"]):
            flash("The current password is not right.")
        elif len(request.form.get("new", "")) < 8:
            flash("The new password needs at least 8 characters.")
        else:
            dbm.set_password(get_db(), g.user["id"], security.hash_password(request.form["new"], app.config["ITERATIONS"]))
            flash("Your password was changed.")
        return redirect("/me/profile/")

    @app.post("/me/delete/")
    @login_required("student")
    def delete_me():
        if request.form.get("confirm", "").strip() != g.user["id"]:
            flash("Type your student ID exactly to delete the account.")
            return redirect("/me/profile/")
        dbm.delete_student(get_db(), g.user["id"])
        session.clear()
        return redirect("/goodbye/")

    # ---- staff -----------------------------------------------------------------------------------------
    def case_tags(row, codes, student=None):
        h = scoring.describe_habits(json.loads(row["habits"] or "{}"))
        f = scoring.followup_results(json.loads(row["followups"] or "{}"))
        tags = []
        if row["contact_today"]:
            tags.append("Asked for contact today")
        if "cssrs" in f["offered"]:
            tags.append("C-SSRS: " + CSSRS_LABEL[f["cssrs"]])
        for c in codes:
            if c["confirmed"] is not False:
                tags.append("Wrote about: " + community.TOPIC_LABELS[c["topic"]] + (" (confirmed)" if c["confirmed"] else ""))
        tags += [scoring.CONTEXT_LABELS[k] for k in json.loads(row["context"]) if k in scoring.CONTEXT_LABELS]
        tags += ["TAPS-1 positive: " + x for x in h["taps_positive"]]
        tags += ["TAPS-2 %s: %s" % (s["level"], scoring.TAPS2_LABELS[k]) for k, s in f["taps2"].items()
                 if k != "other" and s["score"] >= 1]
        tags += ["All four criteria: " + scoring.TESTS[k]["label"] for k, r in f["tests"].items() if r["positive"]]
        tags += ["Feels addicted to: " + x for x in h["addictions"]]
        if h["ai_agrees"]:
            tags.append("Feels addicted to AI")
        if student is not None and campus.preference_text(student):
            tags.append("Prefers " + campus.preference_text(student))
        return tags

    @app.get("/staff/")
    @login_required("staff")
    def staff_queue():
        level = request.args.get("urgency", "")
        everything = dbm.queue(get_db())
        counts = {u: sum(1 for r in everything if r["urgency"] == u) for u in scoring.URGENCY_ORDER}
        rows = [r for r in everything if not level or r["urgency"] == level]
        today = _now().date()
        cases = [{"r": r, "ctx": case_tags(r, dbm.get_codes(get_db(), r["id"]), dbm.get_student(get_db(), r["student_id"])),
                  "promise": promise(r), "late": r["status"] == "new" and promise(r)["due"] < today}
                 for r in rows]
        return render_template("staff_queue.html", cases=cases, counts=counts, level=level, total=len(everything))

    @app.get("/staff/case/<int:cid>/")
    @login_required("staff")
    def staff_case_page(cid):
        row = dbm.get_case(get_db(), cid)
        if row is None:
            abort(404)
        codes = dbm.get_codes(get_db(), cid)
        view = checkin_view(row, codes)
        student = dbm.get_student(get_db(), row["student_id"])
        p = promise(row)
        coded = [{"label": community.TOPIC_LABELS[c["topic"]], "field": codebook.FIELDS[c["field"]], "tier": c["tier"],
                  "need": codebook.NEEDS[c["need"]], "clicc": codebook.BOOK[c["topic"]]["clicc"], "confirmed": c["confirmed"]}
                 for c in codes]
        topics = community.topics_for_checkin(view)
        return render_template("staff_case.html", c=row, habits=scoring.describe_habits(view["habits"]),
                               tags=case_tags(row, codes), promise=p, late=row["status"] == "new" and p["due"] < _now().date(),
                               messages=dbm.case_messages(get_db(), cid), message_max=MESSAGE_MAX,
                               phq=list(zip(scoring.PHQ9_ITEMS, json.loads(row["phq9"]))),
                               gad=list(zip(scoring.GAD7_ITEMS, json.loads(row["gad7"]))), answers=dict(scoring.ANSWERS),
                               f=scoring.describe_followups(json.loads(row["followups"] or "{}")), coded=coded,
                               clicc=codebook.clicc_for(topics, view["context"]), prefs=campus.preference_text(student),
                               match=campus.matches(student, dbm.all_staff(get_db())), tests=scoring.TESTS)

    @app.post("/staff/case/<int:cid>/")
    @login_required("staff")
    def staff_case(cid):
        action = request.form.get("action")
        row = dbm.get_case(get_db(), cid)
        if row is None:
            abort(404)
        if action == "claim":
            code = security.callback_code()
            if dbm.claim(get_db(), cid, g.user["id"], code):
                p = promise(row)
                info = {"code": code, "window": p["text"], "due": day_name(p["due"]) if p["text"] != "today" else ""}
                dbm.notify(get_db(), row["student_id"], "taken", cid, g.user["id"], json.dumps(info))
                flash("You took the case of %s. The student was told your name and the call-back code “%s”. "
                      "Say it at the start of the call." % (row["student_name"], code))
        elif action == "message":
            text = " ".join(request.form.get("body", "").split())
            if row["status"] != "assigned":
                flash("Take the case before you send a note.")
            elif not text:
                flash("The note is empty.")
            else:
                dbm.notify(get_db(), row["student_id"], "message", cid, g.user["id"], text[:MESSAGE_MAX])
                flash("Your note was sent to %s." % first_name(row["student_name"]))
        elif action == "resolve":
            if dbm.resolve(get_db(), cid):
                dbm.notify(get_db(), row["student_id"], "closed", cid, g.user["id"])
        back = request.form.get("back") or ""
        return redirect(back if back.startswith("/staff/") else "/staff/case/%d/" % cid)

    @app.get("/staff/trends/")
    @login_required("staff")
    def staff_trends():
        return render_template("staff_trends.html", t=trends.build(get_db()))

    @app.get("/staff/lookup/")
    @login_required("staff")
    def staff_lookup():
        sid = request.args.get("id", "").strip().upper()
        if sid:
            if ID_PATTERN.match(sid) and dbm.get_student(get_db(), sid):
                return redirect("/staff/students/%s/" % sid)
            flash("There is no student with the ID %s." % sid)
        return render_template("staff_lookup.html", sid=sid)

    @app.route("/staff/students/<sid>/", methods=["GET", "POST"])
    @login_required("staff")
    def staff_student(sid):
        s = dbm.get_student(get_db(), sid)
        if s is None:
            abort(404)
        if request.method == "POST":
            f = {k: request.form.get(k, "").strip() for k in dbm.PROFILE_FIELDS}
            if f["name"]:
                dbm.update_student(get_db(), sid, f)
                flash("The record of %s was updated." % sid)
            else:
                flash("The name cannot be empty.")
            return redirect("/staff/students/%s/" % sid)
        rows = dbm.student_checkins(get_db(), sid, shared_only=True)
        return render_template("staff_student.html", s=s, rows=rows, chart=charts.trend_svg(rows) if rows else None,
                               form=s, action="/staff/students/%s/" % sid, staff_view=True,
                               prefs=campus.preference_text(s))

    @app.post("/staff/students/<sid>/delete/")
    @login_required("staff")
    def staff_delete(sid):
        if request.form.get("confirm", "").strip() != sid:
            flash("Type the student ID exactly to delete the record.")
            return redirect("/staff/students/%s/" % sid)
        dbm.delete_student(get_db(), sid)
        flash("The record of %s was deleted." % sid)
        return redirect("/staff/lookup/")

    @app.route("/staff/students/new/", methods=["GET", "POST"])
    @login_required("staff")
    def staff_register():
        form = request.form if request.method == "POST" else {}
        if request.method == "POST":
            f = {k: form.get(k, "").strip() for k in ("name", "email", "phone", "dob", "institution", "academic_level", "area_of_interest")}
            f["email"] = f["email"].lower()
            if not f["name"] or "@" not in f["email"]:
                flash("A name and a valid email address are needed.")
            elif dbm.student_by_email(get_db(), f["email"]):
                flash("There is already an account with that email address.")
            else:
                temp = secrets.token_urlsafe(6)
                f["id"] = dbm.next_student_id(get_db())
                f["password_hash"] = security.hash_password(temp, app.config["ITERATIONS"])
                dbm.create_student(get_db(), f)
                flash("Created %s. The temporary password is %s and it is only shown now. The student can change it from the profile page." % (f["id"], temp))
                return redirect("/staff/students/%s/" % f["id"])
        return render_template("register.html", form=form, on_behalf=True)

    # ---- information pages -----------------------------------------------------------------------------
    @app.get("/math/")
    def screening_math():
        def num(name, default, lo, hi):
            try:
                return min(max(float(request.args.get(name, default)), lo), hi)
            except ValueError:
                return default
        prev, sens, spec = num("prev", 15, 0.5, 90) / 100, num("sens", 88, 50, 100) / 100, num("spec", 85, 50, 100) / 100
        sick = round(1000 * prev)
        tp = round(sick * sens)
        fn = sick - tp
        well = 1000 - sick
        tn = round(well * spec)
        fp = well - tn
        flagged = tp + fp
        ladder = []
        for p in (0.05, 0.10, 0.15, 0.20, 0.30, 0.40):
            t = p * sens
            f = (1 - p) * (1 - spec)
            ladder.append((int(p * 100), t / (t + f) * 100 if t + f else 0))
        return render_template("math.html", prev=prev * 100, sens=sens * 100, spec=spec * 100, tp=tp, fn=fn, fp=fp, tn=tn,
                               flagged=flagged, ppv=(tp / flagged * 100) if flagged else 0, npv=(tn / (tn + fn) * 100) if tn + fn else 0,
                               dots=charts.dots_svg(tp, fn, fp, tn), ladder=ladder)

    return app

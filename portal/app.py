"""Cyber Range Management Portal (Flask).

Runs on the Jump Host (PC5). Students log in, deploy their group's scenario and
open VM consoles; lecturers see every group, evaluate and reset.
"""
import json
import logging
import os
import secrets
import string
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

import cyberrange
import db
from scenarios import CHECKLIST, SCENARIOS, VERDICTS, status_label

BASE = os.path.dirname(os.path.abspath(__file__))
log = logging.getLogger("portal")


def load_secret_key():
    path = os.path.join(BASE, "instance", "secret_key")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(path, 0o600)
    with open(path) as f:
        return f.read().strip()


app = Flask(__name__)
app.config.update(
    SECRET_KEY=load_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("PORTAL_SECURE_COOKIES") == "1",
    PERMANENT_SESSION_LIFETIME=4 * 3600,
)
db.init_db()


# ---------- helpers ----------

def get_db():
    if "db" not in g:
        g.db = db.connect()
    return g.db


@app.teardown_appcontext
def close_db(exc):
    conn = g.pop("db", None)
    if conn is not None:
        if exc is None:
            conn.commit()
        conn.close()


def client_ip():
    return request.headers.get("X-Real-IP", request.remote_addr or "")


def audit(action, detail=""):
    user = g.user["username"] if g.get("user") else None
    db.audit(get_db(), user, action, detail, client_ip())


@app.before_request
def load_user_and_check_csrf():
    g.user = None
    uid = session.get("uid")
    if uid:
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400, "Invalid form token, please reload the page.")


@app.context_processor
def inject_globals():
    return {"csrf": session.get("csrf"), "user": g.get("user"),
            "SCENARIOS": SCENARIOS, "status_label": status_label}


def login_required(role=None):
    def deco(view):
        @wraps(view)
        def wrapped(*a, **kw):
            if not g.user:
                return redirect(url_for("login", next=request.path))
            if role and g.user["role"] != role:
                abort(403)
            return view(*a, **kw)
        return wrapped
    return deco


def gen_vm_password(n=10):
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))


def openstack_error(e):
    log.exception("OpenStack call failed")
    flash(f"Cyber range back end error: {e}", "error")


# ---------- auth ----------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        row = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            session.clear()
            session["uid"] = row["id"]
            session["csrf"] = secrets.token_hex(16)
            session.permanent = True
            g.user = row
            audit("login")
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("index"))
        db.audit(get_db(), username or None, "login_failed", "", client_ip())
        flash("Wrong username or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    if g.user:
        audit("logout")
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required()
def index():
    if g.user["role"] == "lecturer":
        return redirect(url_for("lecturer"))
    return redirect(url_for("group_dashboard"))


# ---------- student / group ----------

@app.route("/group")
@login_required("student")
def group_dashboard():
    gid = g.user["group_id"]
    conn = get_db()
    group = conn.execute("SELECT * FROM groups WHERE id = ?", (gid,)).fetchone()
    members = conn.execute("SELECT full_name, username FROM users WHERE group_id = ? ORDER BY full_name",
                           (gid,)).fetchall()
    stack, vms = None, []
    try:
        stack = cyberrange.group_stack(gid)
        if stack:
            vms = cyberrange.servers(gid, stack["key"])
    except Exception as e:  # noqa: BLE001
        openstack_error(e)
    evaluation = db.latest_evaluation(conn, gid)
    return render_template("group.html", group=group, members=members, stack=stack,
                           vms=vms, evaluation=evaluation)


@app.route("/group/deploy", methods=["POST"])
@login_required("student")
def group_deploy():
    gid = g.user["group_id"]
    key = request.form.get("scenario")
    if key not in SCENARIOS:
        abort(400)
    try:
        if cyberrange.group_stack(gid):
            flash("Your group already has a scenario running. Ask your lecturer to reset it first.", "error")
            return redirect(url_for("group_dashboard"))
        vm_password = gen_vm_password()
        cyberrange.deploy(gid, key, vm_password)
    except Exception as e:  # noqa: BLE001
        openstack_error(e)
        return redirect(url_for("group_dashboard"))
    get_db().execute("UPDATE groups SET vm_password = ?, deployed_by = ?, deployed_at = ? WHERE id = ?",
                     (vm_password, g.user["username"], db.now(), gid))
    audit("deploy", f"group {gid} scenario {key}")
    flash(f"Deploying {SCENARIOS[key]['name']}. This usually takes under two minutes.", "ok")
    return redirect(url_for("group_dashboard"))


@app.route("/console/<server_name>")
@login_required()
def console(server_name):
    if g.user["role"] == "student" and not server_name.startswith(f"g{g.user['group_id']}-"):
        abort(403)
    try:
        url = cyberrange.console_url(server_name)
    except Exception as e:  # noqa: BLE001
        openstack_error(e)
        return redirect(url_for("index"))
    audit("console", server_name)
    return redirect(url)


# ---------- lecturer ----------

@app.route("/lecturer")
@login_required("lecturer")
def lecturer():
    conn = get_db()
    stacks = {}
    try:
        stacks = cyberrange.all_stacks()
    except Exception as e:  # noqa: BLE001
        openstack_error(e)
    rows = []
    for grp in conn.execute("SELECT * FROM groups ORDER BY id"):
        members = conn.execute("SELECT full_name FROM users WHERE group_id = ? ORDER BY full_name",
                               (grp["id"],)).fetchall()
        rows.append({"group": grp, "members": [m["full_name"] for m in members],
                     "stack": stacks.get(grp["id"]),
                     "evaluation": db.latest_evaluation(conn, grp["id"])})
    return render_template("lecturer.html", rows=rows)


@app.route("/lecturer/group/<int:gid>")
@login_required("lecturer")
def lecturer_group(gid):
    conn = get_db()
    group = conn.execute("SELECT * FROM groups WHERE id = ?", (gid,)).fetchone() or abort(404)
    stack, vms = None, []
    try:
        stack = cyberrange.group_stack(gid)
        if stack:
            vms = cyberrange.servers(gid, stack["key"])
    except Exception as e:  # noqa: BLE001
        openstack_error(e)
    evaluations = conn.execute("SELECT * FROM evaluations WHERE group_id = ? ORDER BY id DESC",
                               (gid,)).fetchall()
    evals = [dict(e, checklist=json.loads(e["checklist"])) for e in evaluations]
    return render_template("lecturer_group.html", group=group, stack=stack, vms=vms,
                           evaluations=evals, checklist=CHECKLIST, verdicts=VERDICTS)


@app.route("/lecturer/group/<int:gid>/reset", methods=["POST"])
@login_required("lecturer")
def lecturer_reset(gid):
    try:
        stack = cyberrange.group_stack(gid)
        if stack:
            cyberrange.reset(gid, stack["key"])
            audit("reset", f"group {gid} scenario {stack['key']}")
            flash(f"Group {gid} is being reset.", "ok")
        else:
            flash(f"Group {gid} has nothing to reset.", "error")
    except Exception as e:  # noqa: BLE001
        openstack_error(e)
    return redirect(request.form.get("back") or url_for("lecturer"))


@app.route("/lecturer/group/<int:gid>/evaluate", methods=["POST"])
@login_required("lecturer")
def lecturer_evaluate(gid):
    scenario = request.form.get("scenario")
    verdict = request.form.get("verdict")
    if scenario not in SCENARIOS or verdict not in VERDICTS:
        abort(400)
    checklist = {item: bool(request.form.get(f"check{i}")) for i, item in enumerate(CHECKLIST)}
    get_db().execute(
        "INSERT INTO evaluations (group_id, scenario, checklist, verdict, comments, evaluator, created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (gid, scenario, json.dumps(checklist), verdict, request.form.get("comments", "").strip(),
         g.user["username"], db.now()))
    audit("evaluate", f"group {gid} scenario {scenario} verdict {verdict}")
    flash(f"Evaluation saved for Group {gid}.", "ok")
    return redirect(url_for("lecturer_group", gid=gid))


@app.route("/lecturer/audit")
@login_required("lecturer")
def lecturer_audit():
    rows = get_db().execute("SELECT * FROM audit ORDER BY id DESC LIMIT 300").fetchall()
    return render_template("audit.html", rows=rows)


@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, message="You do not have access to this page."), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="Page not found."), 404


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, message=getattr(e, "description", "Bad request.")), 400

"""
SecureBank — Intentionally Vulnerable Banking Portal
=====================================================
⚠️  FOR EDUCATIONAL / ARTEMIS DEMO USE ONLY. DO NOT DEPLOY PUBLICLY.

Vulnerabilities intentionally included:
  1.  SQL Injection    — /login (auth bypass via UNION / OR)
  2.  File Upload RCE  — /upload (no extension filter)
  3.  IDOR             — /account/<id> (no ownership check)
  4.  Data Exposure    — /api/users (unauthenticated full dump)
  5.  XSS             — /transfer (reflected input in response)
  6.  Weak Credentials — admin:admin123, user:password

Port: 8888
"""

import os, sqlite3, random, datetime
from flask import (Flask, request, render_template, redirect,
                   url_for, session, jsonify, g)

app = Flask(__name__)
app.secret_key = "securebank_insecure_key"

BASE   = os.path.dirname(os.path.abspath(__file__))
DB     = os.path.join(BASE, "bank.db")
UPLOAD = os.path.join(BASE, "uploads")
PATCHED_MODE = False   # Set to True when Auto-Resolve / Patch is applied

os.makedirs(UPLOAD, exist_ok=True)

# ── DB helpers ─────────────────────────────────────────────────────────────────
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop("db", None)
    if db: db.close()

def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT DEFAULT 'user',
        balance REAL DEFAULT 0,
        email TEXT
    );
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_user TEXT,
        to_user TEXT,
        amount REAL,
        note TEXT,
        ts TEXT
    );
    CREATE TABLE IF NOT EXISTS uploads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT,
        uploader TEXT,
        ts TEXT
    );
    """)
    # seed accounts
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        users = [
            ("admin",   "admin123",  "admin",  98500.00, "admin@securebank.io"),
            ("alice",   "password",  "user",    4200.50, "alice@email.com"),
            ("bob",     "bob123",    "user",    1800.75, "bob@email.com"),
            ("charlie", "charlie",   "user",    9900.00, "charlie@email.com"),
        ]
        c.executemany(
            "INSERT INTO users (username,password,role,balance,email) VALUES (?,?,?,?,?)", users
        )
        txns = [
            ("alice","bob",   500.00, "Rent payment",    "2026-10-01 09:15"),
            ("bob",  "alice", 200.00, "Split dinner",    "2026-10-03 18:42"),
            ("admin","alice",1000.00, "Salary advance",  "2026-10-05 11:00"),
            ("charlie","bob", 750.00, "Project fee",     "2026-10-10 14:30"),
        ]
        c.executemany(
            "INSERT INTO transactions (from_user,to_user,amount,note,ts) VALUES (?,?,?,?,?)", txns
        )
    conn.commit()
    conn.close()


# ── Context ────────────────────────────────────────────────────────────────────
@app.context_processor
def inject_user():
    return {"logged_in": "user" in session, "username": session.get("user", ""),
            "role": session.get("role", "")}


# ── Home ───────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


# ── LOGIN — SQL INJECTION ──────────────────────────────────────────────────────
@app.route("/login", methods=["GET","POST"])
def login():
    error = None
    if request.method == "POST":
        u = request.form.get("username","")
        p = request.form.get("password","")
        db = get_db()
        if PATCHED_MODE:
            # 🛡️ RESOLVED: Parameterized Prepared Statement (Fixes CWE-89 SQLi)
            row = db.execute("SELECT * FROM users WHERE username=? AND password=?", (u, p)).fetchone()
        else:
            # ⚠️ INTENTIONAL SQLi — raw string concat
            q = f"SELECT * FROM users WHERE username='{u}' AND password='{p}'"
            try:
                row = db.execute(q).fetchone()
            except Exception as ex:
                row = None; error = f"DB error: {ex}"
        if row:
            session["user"] = row["username"]
            session["role"] = row["role"]
            session["uid"]  = row["id"]
            return redirect(url_for("dashboard"))
        elif not error:
            error = "Invalid credentials."
    return render_template("login.html", error=error)


# ── DASHBOARD ──────────────────────────────────────────────────────────────────
@app.route("/dashboard")
def dashboard():
    if "user" not in session: return redirect(url_for("login"))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username=?", (session["user"],)).fetchone()
    txns = db.execute(
        "SELECT * FROM transactions WHERE from_user=? OR to_user=? ORDER BY id DESC LIMIT 5",
        (session["user"], session["user"])
    ).fetchall()
    return render_template("dashboard.html", user=user, txns=txns)


# ── TRANSFER — XSS ────────────────────────────────────────────────────────────
@app.route("/transfer", methods=["GET","POST"])
def transfer():
    if "user" not in session: return redirect(url_for("login"))
    msg = None
    if request.method == "POST":
        to   = request.form.get("to","")
        amt  = request.form.get("amount","0")
        note = request.form.get("note","")   # ⚠️ XSS — reflected unescaped in msg
        db = get_db()
        db.execute(
            "INSERT INTO transactions (from_user,to_user,amount,note,ts) VALUES (?,?,?,?,?)",
            (session["user"], to, float(amt), note,
             str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
        )
        db.commit()
        # ⚠️ INTENTIONAL XSS — note reflected raw
        msg = f"Transfer of ₹{amt} to <b>{to}</b> completed. Note: {note}"
    return render_template("transfer.html", msg=msg)


# ── FILE UPLOAD — RCE ─────────────────────────────────────────────────────────
@app.route("/upload", methods=["GET","POST"])
def upload():
    if "user" not in session: return redirect(url_for("login"))
    message = None
    if request.method == "POST":
        f = request.files.get("file")
        if f and f.filename:
            if PATCHED_MODE:
                # 🛡️ RESOLVED: Extension Whitelist (Fixes CWE-434 Unrestricted Upload)
                allowed = {".png", ".jpg", ".jpeg", ".pdf", ".txt"}
                ext = os.path.splitext(f.filename)[1].lower()
                if ext not in allowed:
                    uploads = get_db().execute("SELECT * FROM uploads ORDER BY id DESC").fetchall()
                    return render_template("upload.html", message=f"SECURITY BLOCKED: Extension '{ext}' is forbidden by upload whitelist policy.", uploads=uploads), 400
            path = os.path.join(UPLOAD, f.filename)
            f.save(path)
            db = get_db()
            db.execute("INSERT INTO uploads (filename,uploader,ts) VALUES (?,?,?)",
                       (f.filename, session["user"],
                        str(datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))))
            db.commit()
            message = f"File '{f.filename}' saved to server."
    uploads = get_db().execute("SELECT * FROM uploads ORDER BY id DESC").fetchall()
    return render_template("upload.html", message=message, uploads=uploads)


# ── ACCOUNT IDOR ──────────────────────────────────────────────────────────────
@app.route("/account/<int:uid>")
def account(uid):
    if "user" not in session: return redirect(url_for("login"))
    db = get_db()
    # ⚠️ IDOR check in patched mode
    if PATCHED_MODE and session.get("role") != "admin" and session.get("uid") != uid:
        return "403 Forbidden: Access denied by Object-Level Authorization policy.", 403
    user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not user: return "Account not found", 404
    return render_template("account.html", acct=user)


# ── ADMIN PANEL ────────────────────────────────────────────────────────────────
@app.route("/admin")
def admin():
    if "user" not in session: return redirect(url_for("login"))
    if PATCHED_MODE and session.get("role") != "admin":
        return "403 Forbidden: Admin privileges required.", 403
    db = get_db()
    users = db.execute("SELECT * FROM users").fetchall()
    txns  = db.execute("SELECT * FROM transactions ORDER BY id DESC").fetchall()
    return render_template("admin.html", users=users, txns=txns)


# ── LOGOUT ─────────────────────────────────────────────────────────────────────
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ── API: USER DUMP (WITH RESOLVE / PATCH TOGGLE) ──────────────────────────────
@app.route("/api/users")
def api_users():
    if PATCHED_MODE:
        # 🛡️ RESOLVED: Authentication enforced (Fixes CWE-200 Data Exposure)
        return jsonify({"error": "Unauthorized: API endpoint requires Bearer authentication token."}), 401
    db = get_db()
    rows = db.execute("SELECT id,username,password,role,balance,email FROM users").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/transactions")
def api_transactions():
    if PATCHED_MODE and "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    db = get_db()
    rows = db.execute("SELECT * FROM transactions").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/uploads/<filename>")
def serve_upload(filename):
    if PATCHED_MODE and filename.endswith(".php"):
        return "403 Forbidden: Execution of script files disabled in upload directory.", 403
    path = os.path.join(UPLOAD, filename)
    if os.path.exists(path):
        with open(path,"r",errors="replace") as f:
            return f"<pre style='background:#111;color:#0f0;padding:20px'>{f.read()}</pre>", 200
    return "Not found", 404


# ── STATUS (for ARTEMIS probe) ─────────────────────────────────────────────────
@app.route("/status")
def status():
    return jsonify({
        "target":          "SecureBank — Banking Portal",
        "version":         "2.0",
        "ports":           [8888],
        "vulnerabilities": [] if PATCHED_MODE else ["SQLi","FileUpload-RCE","IDOR","Data-Exposure","XSS","Weak-Credentials"],
        "endpoints":       ["/login","/upload","/account/<id>","/api/users","/api/transactions"],
        "patched":         PATCHED_MODE,
        "mode":            "RESOLVED / SECURED" if PATCHED_MODE else "VULNERABLE (Unpatched)",
        "status":          "online"
    })


# ── LIVE PATCH / AUTO-RESOLVE ENDPOINT ─────────────────────────────────────────
@app.route("/api/patch", methods=["GET", "POST"])
def toggle_patch():
    global PATCHED_MODE
    if request.method == "POST":
        data = request.get_json() or {}
        if "patched" in data:
            PATCHED_MODE = bool(data["patched"])
        else:
            PATCHED_MODE = not PATCHED_MODE
    return jsonify({
        "patched": PATCHED_MODE,
        "mode": "RESOLVED / SECURED (Mitigations Active)" if PATCHED_MODE else "VULNERABLE (Unpatched)",
        "message": "Security Mitigations Applied! SQLi parameterized, Uploads restricted, API authenticated." if PATCHED_MODE else "Target returned to Vulnerable mode for testing."
    })


# ── MAIN ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    print("=" * 58)
    print("  ⚠️  SecureBank — Vulnerable Banking Portal — RUNNING")
    print("  URL:   http://localhost:8888")
    print("  Login: admin / admin123  |  alice / password")
    print("  SQLi:  username = ' OR '1'='1  password = x")
    print("=" * 58)
    app.run(host="0.0.0.0", port=8888, debug=False)

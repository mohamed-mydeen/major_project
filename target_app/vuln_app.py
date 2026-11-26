"""
ARTEMIS Vulnerable Target Web Application
==========================================
⚠️  WARNING: This app is INTENTIONALLY INSECURE for educational / demo purposes.
    Do NOT deploy on a public-facing server.
    Use ONLY in a local dev / review environment.

Vulnerabilities:
  1. SQL Injection   — /login (login bypass via ' OR '1'='1)
  2. File Upload RCE — /upload (no extension or MIME validation)
  3. Weak Credentials — admin:password in plain DB

Port: 8888  (does not conflict with ARTEMIS backend on 5000)
"""

import os
import sqlite3
from flask import Flask, request, render_template, redirect, url_for, session, jsonify

app = Flask(__name__)
app.secret_key = "super_insecure_key_123"

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
DB_PATH = os.path.join(os.path.dirname(__file__), "users.db")

# ── DB Init ────────────────────────────────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT,
        role TEXT
    )""")
    # Seed weak credentials
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", [
            ("admin",  "password",   "admin"),
            ("user1",  "123456",     "user"),
            ("guest",  "guest",      "user"),
        ])
    conn.commit()
    conn.close()


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html", user=session.get("user"))


@app.route("/login", methods=["GET", "POST"])
def login():
    """
    🔴 VULNERABILITY 1: SQL Injection
    The query is built with raw string concatenation — no parameterization.
    Attack payload: username = ' OR '1'='1 (bypasses auth completely)
    """
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        # ⚠️  INTENTIONALLY VULNERABLE — do not sanitize inputs
        query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        try:
            c.execute(query)          # raw string interpolation = SQLi
            row = c.fetchone()
        except Exception as e:
            row = None
            error = f"DB Error: {e}"
        conn.close()

        if row:
            session["user"] = row[1]
            session["role"] = row[3]
            return redirect(url_for("dashboard"))
        else:
            error = "Invalid credentials."

    return render_template("login.html", error=error)


@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html", user=session["user"], role=session.get("role"))


@app.route("/upload", methods=["GET", "POST"])
def upload():
    """
    🔴 VULNERABILITY 2: Unrestricted File Upload (RCE)
    No file extension check. No MIME type validation.
    Attacker can upload a .php/.py webshell and execute system commands.
    """
    message = None
    uploaded_url = None

    if request.method == "POST":
        f = request.files.get("file")
        if f and f.filename:
            save_path = os.path.join(UPLOAD_FOLDER, f.filename)
            f.save(save_path)   # ⚠️  INTENTIONALLY saves ANY file type
            uploaded_url = f"/uploads/{f.filename}"
            message = f"File '{f.filename}' uploaded successfully to {save_path}"

    return render_template("upload.html", message=message, uploaded_url=uploaded_url)


@app.route("/uploads/<filename>")
def serve_upload(filename):
    """Serves uploaded files — including any 'shell' scripts that were uploaded."""
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    if os.path.exists(filepath):
        with open(filepath, "r", errors="replace") as f:
            content = f.read()
        return f"<pre>{content}</pre>", 200, {"Content-Type": "text/html"}
    return "File not found", 404


@app.route("/api/users")
def api_users():
    """
    🔴 VULNERABILITY 3: Unauthenticated sensitive data exposure
    Any unauthenticated request can dump all usernames and passwords.
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT username, password, role FROM users")
    rows = c.fetchall()
    conn.close()
    return jsonify([{"username": r[0], "password": r[1], "role": r[2]} for r in rows])


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ── Status endpoint (for ARTEMIS agent to confirm target is live) ──────────────
@app.route("/status")
def status():
    return jsonify({
        "target": "ARTEMIS Vulnerable Target App",
        "version": "1.0",
        "ports": [8888],
        "vulnerabilities": ["SQLi", "FileUpload-RCE", "Weak-Credentials", "Data-Exposure"],
        "status": "online"
    })


# ── Main ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    print("=" * 55)
    print("  ⚠️   ARTEMIS Vulnerable Target App — RUNNING")
    print("  URL: http://localhost:8888")
    print("  SQLi login: username = ' OR '1'='1  pass = anything")
    print("  File Upload: /upload  (no extension filter)")
    print("  API Dump:    /api/users (no auth required)")
    print("=" * 55)
    app.run(host="0.0.0.0", port=8888, debug=False)

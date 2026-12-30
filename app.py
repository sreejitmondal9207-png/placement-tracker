import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from datetime import date

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret-change-me")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
csrf = CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, default_limits=[], storage_uri="memory://")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE") == "1"

@app.errorhandler(429)
def too_many_requests(e):
    return "Too many attempts. Please wait a minute and try again.", 429
DB = "tracker.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            company TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL,
            applied_on TEXT NOT NULL,
            notes TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    conn.commit()
    conn.close()

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapper

@app.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        if len(password) < 6:
            error = "Password must be at least 6 characters."
        else:
            conn = get_db()
            try:
                conn.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                conn.commit()
                return redirect("/login")
            except sqlite3.IntegrityError:
                error = "That username is already taken."
            finally:
                conn.close()
    return render_template(
        "auth.html", title="Register", button="Create account", error=error,
        alt_text="Already have an account?", alt_link="/login", alt_label="Log in",
    )

@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    error = None
    if request.method == "POST":
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (request.form["username"].strip(),),
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], request.form["password"]):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect("/")
        error = "Wrong username or password."
    return render_template(
        "auth.html", title="Log in", button="Log in", error=error,
        alt_text="New here?", alt_link="/register", alt_label="Create an account",
    )

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/")
@login_required
def home():
    uid = session["user_id"]
    conn = get_db()
    applications = conn.execute(
        "SELECT * FROM applications WHERE user_id = ? ORDER BY id DESC", (uid,)
    ).fetchall()
    rows = conn.execute(
        "SELECT status, COUNT(*) AS n FROM applications WHERE user_id = ? GROUP BY status",
        (uid,),
    ).fetchall()
    conn.close()

    counts = {"Applied": 0, "Interview": 0, "Offer": 0, "Rejected": 0}
    for r in rows:
        counts[r["status"]] = r["n"]

    return render_template(
        "index.html",
        applications=applications,
        counts=counts,
        total=len(applications),
    )

@app.route("/add", methods=["POST"])
@login_required
def add():
    conn = get_db()
    conn.execute(
        "INSERT INTO applications (user_id, company, role, status, applied_on, notes) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            session["user_id"],
            request.form["company"],
            request.form["role"],
            request.form["status"],
            request.form.get("applied_on") or date.today().isoformat(),
            request.form.get("notes", "").strip(),
        ),
    )
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete(id):
    conn = get_db()
    conn.execute(
        "DELETE FROM applications WHERE id = ? AND user_id = ?",
        (id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/update/<int:id>", methods=["POST"])
@login_required
def update(id):
    conn = get_db()
    conn.execute(
        "UPDATE applications SET status = ? WHERE id = ? AND user_id = ?",
        (request.form["status"], id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    return redirect("/")

init_db()

if __name__ == "__main__":
    app.run(debug=True)
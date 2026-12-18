import sqlite3
from flask import Flask, render_template, request, redirect

app = Flask(__name__)
DB = "tracker.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

@app.route("/")
def home():
    conn = get_db()
    applications = conn.execute(
        "SELECT * FROM applications ORDER BY id DESC"
    ).fetchall()
    rows = conn.execute(
        "SELECT status, COUNT(*) AS n FROM applications GROUP BY status"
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
def add():
    conn = get_db()
    conn.execute(
        "INSERT INTO applications (company, role, status) VALUES (?, ?, ?)",
        (request.form["company"], request.form["role"], request.form["status"]),
    )
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    conn = get_db()
    conn.execute("DELETE FROM applications WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/update/<int:id>", methods=["POST"])
def update(id):
    conn = get_db()
    conn.execute(
        "UPDATE applications SET status = ? WHERE id = ?",
        (request.form["status"], id),
    )
    conn.commit()
    conn.close()
    return redirect("/")

init_db()

if __name__ == "__main__":
    app.run(debug=True)
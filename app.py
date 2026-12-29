import os
import secrets
from datetime import date, datetime

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from database import get_db, init_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(16)
init_db()


def db():
    if "db" not in g:
        g.db = get_db()
    return g.db


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn:
        conn.close()


@app.before_request
def check_csrf():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400)


def todays_doses():
    today = date.today().isoformat()
    meds = db().execute(
        "SELECT * FROM medicines WHERE start_date <= ? AND (end_date IS NULL OR end_date >= ?)",
        (today, today),
    ).fetchall()
    logged = {
        (r["medicine_id"], r["dose_time"]): r["status"]
        for r in db().execute("SELECT * FROM history WHERE dose_date = ?", (today,))
    }
    now = datetime.now().strftime("%H:%M")
    doses = []
    for m in meds:
        for t in m["times"].split(","):
            status = logged.get((m["id"], t)) or ("due" if t <= now else "upcoming")
            doses.append({"id": m["id"], "name": m["name"], "dosage": m["dosage"],
                          "notes": m["notes"], "time": t, "status": status})
    return sorted(doses, key=lambda d: d["time"])


@app.route("/")
def dashboard():
    doses = todays_doses()
    taken = sum(d["status"] == "taken" for d in doses)
    return render_template("dashboard.html", doses=doses, taken=taken, today=date.today())


@app.post("/dose/<int:med_id>")
def log_dose(med_id):
    time, status = request.form.get("time"), request.form.get("status")
    dose = next((d for d in todays_doses() if d["id"] == med_id and d["time"] == time), None)
    if not dose or status not in ("taken", "skipped"):
        abort(400)
    db().execute(
        "INSERT OR REPLACE INTO history (medicine_id, name, dosage, dose_date, dose_time, status)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (med_id, dose["name"], dose["dosage"], date.today().isoformat(), time, status),
    )
    db().commit()
    flash(f"{dose['name']} at {time} marked as {status}.")
    return redirect(url_for("dashboard"))


@app.route("/medicines")
def medicines():
    rows = db().execute("SELECT * FROM medicines ORDER BY name").fetchall()
    return render_template("medicines.html", medicines=rows)


def read_form():
    data = {k: request.form.get(k, "").strip()
            for k in ("name", "dosage", "times", "start_date", "end_date", "notes")}
    if not data["name"] or not data["dosage"]:
        return data, "Enter a medicine name and dosage."
    try:
        parts = [p.strip() for p in data["times"].split(",") if p.strip()]
        times = sorted({datetime.strptime(p, "%H:%M").strftime("%H:%M") for p in parts})
        start = date.fromisoformat(data["start_date"])
        end = date.fromisoformat(data["end_date"]) if data["end_date"] else None
    except ValueError:
        return data, "Use 24-hour times like 08:00, 20:00 and valid dates."
    if not times:
        return data, "Enter at least one time."
    if end and end < start:
        return data, "End date cannot be before start date."
    data["times"] = ",".join(times)
    return data, None


@app.route("/medicines/new", methods=["GET", "POST"])
@app.route("/medicines/<int:med_id>/edit", methods=["GET", "POST"])
def medicine_form(med_id=None):
    medicine = {"start_date": date.today().isoformat()}
    if med_id:
        medicine = db().execute("SELECT * FROM medicines WHERE id = ?", (med_id,)).fetchone()
        if not medicine:
            abort(404)
    if request.method == "POST":
        medicine, error = read_form()
        if error:
            flash(error)
        else:
            values = (medicine["name"], medicine["dosage"], medicine["times"],
                      medicine["start_date"], medicine["end_date"] or None, medicine["notes"])
            if med_id:
                db().execute("UPDATE medicines SET name=?, dosage=?, times=?, start_date=?,"
                             " end_date=?, notes=? WHERE id=?", values + (med_id,))
            else:
                db().execute("INSERT INTO medicines (name, dosage, times, start_date, end_date, notes)"
                             " VALUES (?, ?, ?, ?, ?, ?)", values)
            db().commit()
            flash("Medicine saved.")
            return redirect(url_for("medicines"))
    return render_template("medicine_form.html", medicine=medicine, editing=bool(med_id))


@app.post("/medicines/<int:med_id>/delete")
def delete_medicine(med_id):
    db().execute("DELETE FROM medicines WHERE id = ?", (med_id,))
    db().commit()
    flash("Medicine deleted. Its history is kept.")
    return redirect(url_for("medicines"))


@app.route("/history")
def history():
    rows = db().execute("SELECT * FROM history ORDER BY dose_date DESC, dose_time DESC").fetchall()
    return render_template("history.html", records=rows)


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")

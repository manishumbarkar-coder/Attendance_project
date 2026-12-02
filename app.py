import os, csv, io, secrets
from datetime import date, datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key-before-deployment")

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "iti_attendance")
    )

def query(sql, params=(), one=False, commit=False):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        result = cur.fetchone() if one else cur.fetchall()
        if commit:
            conn.commit()
        return result
    finally:
        cur.close()
        conn.close()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles(*allowed):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") not in allowed:
                flash("You do not have permission to access that page.", "danger")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator

@app.before_request
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)

@app.context_processor
def inject_globals():
    return {"csrf_token": session.get("csrf"), "today": date.today()}

@app.before_request
def verify_csrf():
    if request.method == "POST":
        supplied = request.form.get("csrf_token", "")
        if not supplied or supplied != session.get("csrf"):
            return "Invalid or missing security token. Please go back and retry.", 400

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = query("SELECT * FROM users WHERE username=%s AND active=1", (request.form.get("username","").strip(),), one=True)
        if user and check_password_hash(user["password_hash"], request.form.get("password","")):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            session["csrf"] = secrets.token_hex(24)
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    total = query("SELECT COUNT(*) AS n FROM trainees WHERE active=1", one=True)["n"]
    today_count = query("SELECT COUNT(*) AS n FROM attendance WHERE attendance_date=%s", (date.today(),), one=True)["n"]
    present = query("SELECT COUNT(*) AS n FROM attendance WHERE attendance_date=%s AND status='Present'", (date.today(),), one=True)["n"]
    absent = query("SELECT COUNT(*) AS n FROM attendance WHERE attendance_date=%s AND status='Absent'", (date.today(),), one=True)["n"]
    recent = query("""SELECT a.attendance_date,a.status,t.roll_no,t.full_name,t.trade
                      FROM attendance a JOIN trainees t ON t.id=a.trainee_id
                      ORDER BY a.attendance_date DESC,a.id DESC LIMIT 8""")
    return render_template("dashboard.html", total=total, marked=today_count, present=present, absent=absent, recent=recent)

@app.route("/trainees")
@roles("admin", "instructor")
def trainees():
    rows = query("SELECT * FROM trainees WHERE active=1 ORDER BY trade,full_name")
    return render_template("trainees.html", trainees=rows)

@app.route("/trainees/add", methods=["GET", "POST"])
@roles("admin", "instructor")
def add_trainee():
    if request.method == "POST":
        data = [request.form.get(k, "").strip() for k in ("roll_no","full_name","trade","batch","phone")]
        if not all(data[:4]):
            flash("Roll number, name, trade and batch are required.", "danger")
        else:
            try:
                query("INSERT INTO trainees(roll_no,full_name,trade,batch,phone) VALUES(%s,%s,%s,%s,%s)", tuple(data), commit=True)
                flash("Trainee added successfully.", "success")
                return redirect(url_for("trainees"))
            except Error:
                flash("Could not add trainee. Check that the roll number is unique.", "danger")
    return render_template("trainee_form.html", trainee=None)

@app.route("/trainees/<int:trainee_id>/edit", methods=["GET", "POST"])
@roles("admin", "instructor")
def edit_trainee(trainee_id):
    trainee = query("SELECT * FROM trainees WHERE id=%s AND active=1", (trainee_id,), one=True)
    if not trainee:
        return "Trainee not found", 404
    if request.method == "POST":
        data = [request.form.get(k, "").strip() for k in ("roll_no","full_name","trade","batch","phone")]
        try:
            query("UPDATE trainees SET roll_no=%s,full_name=%s,trade=%s,batch=%s,phone=%s WHERE id=%s", (*data, trainee_id), commit=True)
            flash("Trainee updated.", "success")
            return redirect(url_for("trainees"))
        except Error:
            flash("Update failed. Roll number may already exist.", "danger")
    return render_template("trainee_form.html", trainee=trainee)

@app.route("/trainees/<int:trainee_id>/delete", methods=["POST"])
@roles("admin")
def delete_trainee(trainee_id):
    query("UPDATE trainees SET active=0 WHERE id=%s", (trainee_id,), commit=True)
    flash("Trainee deactivated.", "success")
    return redirect(url_for("trainees"))

@app.route("/attendance", methods=["GET", "POST"])
@roles("admin", "instructor")
def attendance():
    selected_date = request.values.get("attendance_date", date.today().isoformat())
    try:
        datetime.strptime(selected_date, "%Y-%m-%d")
    except ValueError:
        selected_date = date.today().isoformat()
    selected_trade = request.values.get("trade", "")
    trades = query("SELECT DISTINCT trade FROM trainees WHERE active=1 ORDER BY trade")
    sql = "SELECT * FROM trainees WHERE active=1"
    params = []
    if selected_trade:
        sql += " AND trade=%s"
        params.append(selected_trade)
    sql += " ORDER BY full_name"
    people = query(sql, tuple(params))
    existing = query("SELECT trainee_id,status FROM attendance WHERE attendance_date=%s", (selected_date,))
    statuses = {r["trainee_id"]: r["status"] for r in existing}
    if request.method == "POST":
        conn = get_db()
        cur = conn.cursor()
        try:
            for person in people:
                status = request.form.get(f"status_{person['id']}", "Absent")
                if status not in ("Present", "Absent", "Leave"):
                    status = "Absent"
                cur.execute("""INSERT INTO attendance(trainee_id,attendance_date,status,marked_by)
                               VALUES(%s,%s,%s,%s)
                               ON DUPLICATE KEY UPDATE status=VALUES(status),marked_by=VALUES(marked_by)""",
                            (person["id"], selected_date, status, session["user_id"]))
            conn.commit()
            flash("Attendance saved successfully.", "success")
            return redirect(url_for("attendance", attendance_date=selected_date, trade=selected_trade))
        finally:
            cur.close()
            conn.close()
    return render_template("attendance.html", people=people, statuses=statuses, trades=trades,
                           selected_date=selected_date, selected_trade=selected_trade)

@app.route("/reports")
@roles("admin", "instructor")
def reports():
    start = request.args.get("start", date.today().replace(day=1).isoformat())
    end = request.args.get("end", date.today().isoformat())
    trade = request.args.get("trade", "")
    sql = """SELECT t.id,t.roll_no,t.full_name,t.trade,t.batch,
             SUM(a.status='Present') AS present_days,
             SUM(a.status='Absent') AS absent_days,
             SUM(a.status='Leave') AS leave_days,
             COUNT(a.id) AS marked_days
             FROM trainees t LEFT JOIN attendance a
             ON a.trainee_id=t.id AND a.attendance_date BETWEEN %s AND %s
             WHERE t.active=1"""
    params = [start, end]
    if trade:
        sql += " AND t.trade=%s"
        params.append(trade)
    sql += " GROUP BY t.id ORDER BY t.trade,t.full_name"
    rows = query(sql, tuple(params))
    for r in rows:
        r["percentage"] = round((r["present_days"] or 0) * 100 / r["marked_days"], 1) if r["marked_days"] else 0
    trades = query("SELECT DISTINCT trade FROM trainees WHERE active=1 ORDER BY trade")
    return render_template("reports.html", rows=rows, start=start, end=end, trade=trade, trades=trades)

@app.route("/reports/export")
@roles("admin", "instructor")
def export_report():
    start = request.args.get("start", date.today().replace(day=1).isoformat())
    end = request.args.get("end", date.today().isoformat())
    trade = request.args.get("trade", "")
    sql = """SELECT t.roll_no,t.full_name,t.trade,t.batch,
             SUM(a.status='Present') present_days,SUM(a.status='Absent') absent_days,
             SUM(a.status='Leave') leave_days,COUNT(a.id) marked_days
             FROM trainees t LEFT JOIN attendance a
             ON a.trainee_id=t.id AND a.attendance_date BETWEEN %s AND %s
             WHERE t.active=1"""
    params = [start, end]
    if trade:
        sql += " AND t.trade=%s"; params.append(trade)
    sql += " GROUP BY t.id ORDER BY t.trade,t.full_name"
    rows = query(sql, tuple(params))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll No","Trainee Name","Trade","Batch","Present","Absent","Leave","Marked Days","Attendance %"])
    for r in rows:
        marked = r["marked_days"] or 0
        pct = round((r["present_days"] or 0)*100/marked, 1) if marked else 0
        writer.writerow([r["roll_no"],r["full_name"],r["trade"],r["batch"],r["present_days"] or 0,r["absent_days"] or 0,r["leave_days"] or 0,marked,pct])
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=iti_attendance_report.csv"
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    return response

@app.route("/users", methods=["GET", "POST"])
@roles("admin")
def users():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        role = request.form.get("role","instructor")
        if not username or len(password) < 8 or role not in ("admin","instructor"):
            flash("Enter a username, a password of at least 8 characters, and a valid role.", "danger")
        else:
            try:
                query("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,%s)",
                      (username, generate_password_hash(password), role), commit=True)
                flash("User created.", "success")
                return redirect(url_for("users"))
            except Error:
                flash("Username already exists or could not be created.", "danger")
    rows = query("SELECT id,username,role,active,created_at FROM users ORDER BY username")
    return render_template("users.html", users=rows)

@app.route("/users/<int:user_id>/toggle", methods=["POST"])
@roles("admin")
def toggle_user(user_id):
    if user_id == session["user_id"]:
        flash("You cannot deactivate your own account.", "danger")
    else:
        query("UPDATE users SET active=1-active WHERE id=%s", (user_id,), commit=True)
        flash("User status updated.", "success")
    return redirect(url_for("users"))

@app.errorhandler(500)
def server_error(e):
    return render_template("error.html"), 500

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")

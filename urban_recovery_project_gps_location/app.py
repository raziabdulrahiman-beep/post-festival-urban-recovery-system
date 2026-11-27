import os, re, math, random, sqlite3, secrets, smtplib, mimetypes, urllib.parse, urllib.request, json
from datetime import datetime
from functools import wraps
from email.message import EmailMessage
from flask import Flask, jsonify, render_template, request, redirect, url_for, session, flash, abort, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "urban_recovery.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
)

ZONES = [
    {"id":"Z1","name":"Market Street","x":22,"y":28,"lat":12.9719,"lon":77.5945,"building":"Market Block"},
    {"id":"Z2","name":"Temple Road","x":48,"y":18,"lat":12.9740,"lon":77.6010,"building":"Community Hall"},
    {"id":"Z3","name":"Bus Stand","x":73,"y":33,"lat":12.9682,"lon":77.6030,"building":"Transit Center"},
    {"id":"Z4","name":"River Drain","x":34,"y":68,"lat":12.9650,"lon":77.5915,"building":"Drainage Zone"},
    {"id":"Z5","name":"Park Avenue","x":68,"y":72,"lat":12.9760,"lon":77.5890,"building":"City Park"},
]
ISSUE_TYPES = ["Waste accumulation", "Drainage blockage", "Water overflow", "Road damage", "Public safety hazard", "Other"]
STATUSES = ["Submitted", "Assigned", "In Progress", "Resolved", "Rejected"]

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def now():
    return datetime.now().isoformat(timespec="seconds")

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zone_id TEXT NOT NULL, zone_name TEXT NOT NULL,
            waste REAL NOT NULL, drainage REAL NOT NULL, blockage REAL NOT NULL, hazard REAL NOT NULL,
            score REAL NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, zone_id TEXT NOT NULL, waste REAL NOT NULL,
            water_level REAL NOT NULL, temperature REAL NOT NULL, humidity REAL NOT NULL, created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE NOT NULL,
            phone TEXT, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','staff')),
            department TEXT, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ticket TEXT UNIQUE NOT NULL, reporter_name TEXT NOT NULL,
            reporter_email TEXT NOT NULL, reporter_phone TEXT, issue_type TEXT NOT NULL, zone_id TEXT NOT NULL,
            location_detail TEXT NOT NULL, latitude REAL, longitude REAL, description TEXT NOT NULL, photo_filename TEXT,
            priority TEXT NOT NULL DEFAULT 'Normal', status TEXT NOT NULL DEFAULT 'Submitted',
            assigned_to INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY(assigned_to) REFERENCES users(id))""")
        issue_columns = {row["name"] for row in con.execute("PRAGMA table_info(issues)").fetchall()}
        if "latitude" not in issue_columns:
            con.execute("ALTER TABLE issues ADD COLUMN latitude REAL")
        if "longitude" not in issue_columns:
            con.execute("ALTER TABLE issues ADD COLUMN longitude REAL")
        con.execute("""CREATE TABLE IF NOT EXISTS issue_updates (
            id INTEGER PRIMARY KEY AUTOINCREMENT, issue_id INTEGER NOT NULL, user_id INTEGER,
            status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
            FOREIGN KEY(issue_id) REFERENCES issues(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id))""")
        con.execute("""CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT, issue_id INTEGER, channel TEXT NOT NULL,
            recipient TEXT, message TEXT NOT NULL, success INTEGER NOT NULL DEFAULT 0,
            error TEXT, created_at TEXT NOT NULL, FOREIGN KEY(issue_id) REFERENCES issues(id))""")

def calculate_priority(waste, drainage, blockage, hazard):
    score = round(.40*waste + .25*drainage + .20*blockage + .15*hazard, 1)
    return score, "Critical" if score >= 70 else ("Moderate" if score >= 40 else "Low")

def make_readings():
    result=[]
    for zone in ZONES:
        waste=random.randint(10,100); drainage=random.randint(5,100)
        blockage=random.randint(0,100); hazard=random.randint(0,100)
        score,status=calculate_priority(waste,drainage,blockage,hazard)
        result.append({**zone,"waste":waste,"drainage":drainage,"blockage":blockage,"hazard":hazard,"score":score,"status":status})
    return result

def current_user():
    uid=session.get("user_id")
    if not uid: return None
    with db() as con:
        row=con.execute("SELECT id,username,email,phone,role,department,active FROM users WHERE id=?",(uid,)).fetchone()
    if not row or not row["active"]:
        session.clear(); return None
    return dict(row)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args,**kwargs):
        if not current_user():
            flash("Please log in to continue.","warning")
            return redirect(url_for("login", next=request.path))
        return fn(*args,**kwargs)
    return wrapper

def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args,**kwargs):
            user=current_user()
            if not user: return redirect(url_for("login"))
            if user["role"] not in roles: abort(403)
            return fn(*args,**kwargs)
        return wrapper
    return decorator

def notify(channel, recipient, message, issue_id=None):
    success=False; error=None
    try:
        if channel=="email":
            host=os.environ.get("SMTP_HOST"); port=int(os.environ.get("SMTP_PORT","587"))
            username=os.environ.get("SMTP_USERNAME"); password=os.environ.get("SMTP_PASSWORD")
            sender=os.environ.get("SMTP_FROM") or username
            if not all([host,username,password,sender,recipient]):
                raise RuntimeError("Email is not configured. Set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD and SMTP_FROM.")
            msg=EmailMessage(); msg["Subject"]="Urban Recovery: issue notification"; msg["From"]=sender; msg["To"]=recipient; msg.set_content(message)
            with smtplib.SMTP(host,port,timeout=15) as server:
                server.starttls(); server.login(username,password); server.send_message(msg)
            success=True
        elif channel=="whatsapp":
            sid=os.environ.get("TWILIO_ACCOUNT_SID"); token=os.environ.get("TWILIO_AUTH_TOKEN")
            sender=os.environ.get("TWILIO_WHATSAPP_FROM")
            if not all([sid,token,sender,recipient]):
                raise RuntimeError("WhatsApp is not configured. Set Twilio WhatsApp credentials and recipient phone.")
            data=urllib.parse.urlencode({"From":sender if sender.startswith("whatsapp:") else "whatsapp:"+sender,
                "To":recipient if recipient.startswith("whatsapp:") else "whatsapp:"+recipient,"Body":message}).encode()
            req=urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",data=data)
            import base64
            req.add_header("Authorization","Basic "+base64.b64encode(f"{sid}:{token}".encode()).decode())
            with urllib.request.urlopen(req,timeout=20) as response: response.read()
            success=True
    except Exception as exc:
        error=str(exc)
    with db() as con:
        con.execute("INSERT INTO notifications(issue_id,channel,recipient,message,success,error,created_at) VALUES(?,?,?,?,?,?,?)",
                    (issue_id,channel,recipient,message,int(success),error,now()))
    return success,error

def send_assignment_notifications(issue, staff):
    msg=(f"New issue assigned: {issue['ticket']}\\nType: {issue['issue_type']}\\n"
         f"Zone: {issue['zone_id']}\\nLocation: {issue['location_detail']}\\n"
         f"Priority: {issue['priority']}\\nDescription: {issue['description']}\\n"
         f"Please log in to the Urban Recovery staff portal to update progress.")
    notify("email",staff["email"],msg,issue["id"])
    if staff.get("phone"): notify("whatsapp",staff["phone"],msg,issue["id"])

@app.route("/")
def home():
    return render_template("home.html", user=current_user())

@app.route("/report", methods=["GET","POST"])
def report_issue():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip()
        phone=request.form.get("phone","").strip()
        issue_type=request.form.get("issue_type","")
        zone_id=request.form.get("zone_id","")
        location=request.form.get("location","").strip()
        description=request.form.get("description","").strip()
        latitude_raw=request.form.get("latitude","").strip()
        longitude_raw=request.form.get("longitude","").strip()
        try:
            latitude=float(latitude_raw) if latitude_raw else None
            longitude=float(longitude_raw) if longitude_raw else None
            if latitude is not None and not -90 <= latitude <= 90:
                raise ValueError()
            if longitude is not None and not -180 <= longitude <= 180:
                raise ValueError()
        except ValueError:
            flash("Invalid map coordinates. Please select the location again.","danger")
            return render_template("report_issue.html",zones=ZONES,issue_types=ISSUE_TYPES)
        if not all([name,email,issue_type,zone_id,location,description]) or issue_type not in ISSUE_TYPES or zone_id not in [z["id"] for z in ZONES]:
            flash("Please complete all required fields with valid values.","danger")
            return render_template("report_issue.html",zones=ZONES,issue_types=ISSUE_TYPES)
        photo=request.files.get("photo"); filename=None
        if photo and photo.filename:
            safe=secure_filename(photo.filename); ext=safe.rsplit(".",1)[-1].lower() if "." in safe else ""
            if ext not in ALLOWED_EXTENSIONS:
                flash("Photo must be PNG, JPG, JPEG or WEBP.","danger")
                return render_template("report_issue.html",zones=ZONES,issue_types=ISSUE_TYPES)
            filename=secrets.token_hex(12)+"."+ext
            photo.save(os.path.join(UPLOAD_DIR,filename))
        ticket="UR-"+secrets.token_hex(4).upper()
        with db() as con:
            con.execute("""INSERT INTO issues(ticket,reporter_name,reporter_email,reporter_phone,issue_type,zone_id,
                location_detail,latitude,longitude,description,photo_filename,priority,status,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,'Normal','Submitted',?,?)""",
                (ticket,name,email,phone,issue_type,zone_id,location,latitude,longitude,description,filename,now(),now()))
            issue_id=con.execute("SELECT id FROM issues WHERE ticket=?",(ticket,)).fetchone()["id"]
            con.execute("INSERT INTO issue_updates(issue_id,status,note,created_at) VALUES(?,?,?,?)",
                        (issue_id,"Submitted","Issue submitted by public reporter.",now()))
            admins=con.execute("SELECT email FROM users WHERE role='admin' AND active=1").fetchall()
        admin_msg=f"New public issue {ticket}: {issue_type} at {zone_id} - {location}. Please review in the admin portal."
        for admin in admins: notify("email",admin["email"],admin_msg,issue_id)
        flash(f"Report submitted successfully. Your tracking ID is {ticket}.","success")
        return redirect(url_for("track_issue",ticket=ticket))
    return render_template("report_issue.html",zones=ZONES,issue_types=ISSUE_TYPES)

@app.route("/track", methods=["GET","POST"])
def track_issue():
    issue=None; updates=[]
    if request.method=="POST":
        ticket=request.form.get("ticket","").strip().upper()
        email=request.form.get("email","").strip().lower()
        with db() as con:
            row=con.execute("SELECT * FROM issues WHERE ticket=? AND lower(reporter_email)=?",(ticket,email)).fetchone()
            if row:
                issue=dict(row)
                updates=[dict(x) for x in con.execute("SELECT status,note,created_at FROM issue_updates WHERE issue_id=? ORDER BY id",(row["id"],))]
            else: flash("No matching report found. Check your tracking ID and email.","danger")
    return render_template("track_issue.html",issue=issue,updates=updates)

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        with db() as con: user=con.execute("SELECT * FROM users WHERE username=? AND active=1",(username,)).fetchone()
        if user and check_password_hash(user["password_hash"],password):
            session.clear(); session["user_id"]=user["id"]
            destination=url_for("admin_dashboard") if user["role"]=="admin" else url_for("staff_dashboard")
            return redirect(destination)
        flash("Invalid username or password.","danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    session.clear(); flash("You have been logged out.","success")
    return redirect(url_for("home"))

@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    with db() as con:
        issues=[dict(r) for r in con.execute("""SELECT i.*,u.username AS assigned_name FROM issues i
            LEFT JOIN users u ON u.id=i.assigned_to ORDER BY i.created_at DESC""")]
        staff=[dict(r) for r in con.execute("SELECT id,username,email,phone,department FROM users WHERE role='staff' AND active=1 ORDER BY username")]
        counts={s:con.execute("SELECT COUNT(*) FROM issues WHERE status=?",(s,)).fetchone()[0] for s in STATUSES}
        notifications=[dict(r) for r in con.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 12")]
    return render_template("admin_dashboard.html",issues=issues,staff=staff,counts=counts,notifications=notifications)

@app.route("/admin/assign/<int:issue_id>",methods=["POST"])
@role_required("admin")
def assign_issue(issue_id):
    staff_id=request.form.get("staff_id","")
    with db() as con:
        issue=con.execute("SELECT * FROM issues WHERE id=?",(issue_id,)).fetchone()
        staff=con.execute("SELECT * FROM users WHERE id=? AND role='staff' AND active=1",(staff_id,)).fetchone()
        if not issue or not staff: abort(404)
        con.execute("UPDATE issues SET assigned_to=?,status='Assigned',updated_at=? WHERE id=?",(staff["id"],now(),issue_id))
        con.execute("INSERT INTO issue_updates(issue_id,user_id,status,note,created_at) VALUES(?,?,?,?,?)",
                    (issue_id,session["user_id"],"Assigned",f"Assigned to {staff['username']} ({staff['department'] or 'Department staff'}).",now()))
        issue=dict(con.execute("SELECT * FROM issues WHERE id=?",(issue_id,)).fetchone()); staff=dict(staff)
    send_assignment_notifications(issue,staff)
    flash(f"Issue {issue['ticket']} assigned to {staff['username']}. Notification attempts recorded.","success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/issue/<int:issue_id>/status",methods=["POST"])
@role_required("admin")
def admin_issue_status(issue_id):
    status=request.form.get("status","")
    note=request.form.get("note","").strip()
    if status not in STATUSES: abort(400)
    with db() as con:
        issue=con.execute("SELECT * FROM issues WHERE id=?",(issue_id,)).fetchone()
        if not issue: abort(404)
        con.execute("UPDATE issues SET status=?,updated_at=? WHERE id=?",(status,now(),issue_id))
        con.execute("INSERT INTO issue_updates(issue_id,user_id,status,note,created_at) VALUES(?,?,?,?,?)",(issue_id,session["user_id"],status,note,now()))
    flash("Issue status updated.","success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/staff",methods=["POST"])
@role_required("admin")
def create_staff():
    username=request.form.get("username","").strip()
    email=request.form.get("email","").strip().lower()
    phone=request.form.get("phone","").strip()
    department=request.form.get("department","").strip()
    password=request.form.get("password","")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}",username) or "@" not in email or len(password)<10 or not department:
        flash("Use a 3–30 character username, valid email, department and password of at least 10 characters.","danger")
        return redirect(url_for("admin_dashboard"))
    try:
        with db() as con:
            con.execute("INSERT INTO users(username,email,phone,password_hash,role,department,created_at) VALUES(?,?,?,?,?,?,?)",
                (username,email,phone,generate_password_hash(password),"staff",department,now()))
        flash("Department staff account created.","success")
    except sqlite3.IntegrityError: flash("Username or email already exists.","danger")
    return redirect(url_for("admin_dashboard"))

@app.route("/staff")
@role_required("staff")
def staff_dashboard():
    user=current_user()
    with db() as con:
        issues=[dict(r) for r in con.execute("SELECT * FROM issues WHERE assigned_to=? ORDER BY updated_at DESC",(user["id"],))]
    return render_template("staff_dashboard.html",issues=issues)

@app.route("/staff/issue/<int:issue_id>/update",methods=["POST"])
@role_required("staff")
def staff_update_issue(issue_id):
    user=current_user(); status=request.form.get("status",""); note=request.form.get("note","").strip()
    if status not in ["In Progress","Resolved"]: abort(400)
    with db() as con:
        issue=con.execute("SELECT * FROM issues WHERE id=? AND assigned_to=?",(issue_id,user["id"])).fetchone()
        if not issue: abort(404)
        con.execute("UPDATE issues SET status=?,updated_at=? WHERE id=?",(status,now(),issue_id))
        con.execute("INSERT INTO issue_updates(issue_id,user_id,status,note,created_at) VALUES(?,?,?,?,?)",(issue_id,user["id"],status,note,now()))
        admin_emails=con.execute("SELECT email FROM users WHERE role='admin' AND active=1").fetchall()
    msg=f"Issue {issue['ticket']} updated to {status} by {user['username']}. Note: {note or 'No note provided.'}"
    for a in admin_emails: notify("email",a["email"],msg,issue_id)
    flash("Your update has been saved and the admin has been emailed.","success")
    return redirect(url_for("staff_dashboard"))

@app.route("/dashboard")
@role_required("admin","staff")
def dashboard():
    return render_template("dashboard.html")

@app.route("/api/zones")
def api_zones():
    readings=make_readings(); timestamp=now()
    with db() as con:
        for r in readings:
            con.execute("""INSERT INTO readings(zone_id,zone_name,waste,drainage,blockage,hazard,score,status,created_at)
                VALUES(?,?,?,?,?,?,?,?,?)""",(r["id"],r["name"],r["waste"],r["drainage"],r["blockage"],r["hazard"],r["score"],r["status"],timestamp))
    return jsonify({"updated_at":timestamp,"mode":"SIMULATED","zones":readings})

@app.route("/api/history")
def api_history():
    with db() as con: rows=con.execute("SELECT zone_id,zone_name,score,status,created_at FROM readings ORDER BY id DESC LIMIT 25").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/health")
def api_health():
    return jsonify({"ok":True,"message":"Urban Recovery API is running","database":"Connected"})

@app.route("/api/sensor-data",methods=["POST"])
def receive_sensor_data():
    data=request.get_json(silent=True)
    required=["zone_id","waste","water_level","temperature","humidity"]
    if not isinstance(data,dict) or not all(k in data for k in required):
        return jsonify({"success":False,"message":"Invalid or incomplete JSON data"}),400
    try:
        zone_id=str(data["zone_id"]); vals=[float(data[k]) for k in required[1:]]
        waste,water_level,temperature,humidity=vals
        if zone_id not in [z["id"] for z in ZONES] or not all(math.isfinite(v) for v in vals): raise ValueError()
        if not 0<=waste<=100 or not 0<=water_level<=100 or not 0<=humidity<=100 or not -40<=temperature<=125: raise ValueError()
    except (ValueError,TypeError):
        return jsonify({"success":False,"message":"Invalid sensor values or zone ID"}),400
    timestamp=now()
    with db() as con:
        con.execute("INSERT INTO sensor_readings(zone_id,waste,water_level,temperature,humidity,created_at) VALUES(?,?,?,?,?,?)",
                    (zone_id,waste,water_level,temperature,humidity,timestamp))
    return jsonify({"success":True,"message":"Sensor data saved successfully","zone_id":zone_id,
        "readings":{"waste":waste,"water_level":water_level,"temperature":temperature,"humidity":humidity},"timestamp":timestamp})

@app.route("/api/sensor-latest")
def sensor_latest():
    with db() as con:
        rows=con.execute("""SELECT s.* FROM sensor_readings s JOIN
            (SELECT zone_id,MAX(id) latest_id FROM sensor_readings GROUP BY zone_id) x ON s.id=x.latest_id ORDER BY s.zone_id""").fetchall()
    sensors=[dict(r) for r in rows]
    return jsonify({"success":True,"mode":"HARDWARE" if sensors else "DEMO","sensors":sensors})

@app.route("/api/sensor-history")
def sensor_history_api():
    zone_id=request.args.get("zone_id","").strip()
    if zone_id not in [z["id"] for z in ZONES]:
        return jsonify({"success":False,"message":"Invalid zone ID"}),400
    try:
        limit=max(1,min(int(request.args.get("limit","30")),100))
    except ValueError:
        return jsonify({"success":False,"message":"Invalid history limit"}),400
    with db() as con:
        rows=con.execute("""SELECT id,zone_id,waste,water_level,temperature,humidity,created_at
            FROM sensor_readings WHERE zone_id=? ORDER BY id DESC LIMIT ?""",(zone_id,limit)).fetchall()
    readings=[dict(row) for row in reversed(rows)]
    return jsonify({"success":True,"zone_id":zone_id,"count":len(readings),"readings":readings})

@app.errorhandler(403)
def forbidden(_): return render_template("message.html",title="Access denied",message="Your account does not have permission to view this page."),403
@app.errorhandler(404)
def not_found(_): return render_template("message.html",title="Not found",message="The requested page or issue could not be found."),404

@app.cli.command("create-admin")
def create_admin():
    """Create the first administrator account interactively."""
    import getpass
    username=input("Admin username: ").strip()
    email=input("Admin email: ").strip().lower()
    password=getpass.getpass("Admin password (minimum 12 characters): ")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}",username) or "@" not in email or len(password)<12:
        print("Invalid details. Username 3-30 chars, valid email, password at least 12 chars."); return
    try:
        with db() as con:
            con.execute("INSERT INTO users(username,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                        (username,email,generate_password_hash(password),"admin",now()))
        print("Admin account created. You can now log in.")
    except sqlite3.IntegrityError: print("Username or email already exists.")

init_db()
if __name__=="__main__":
    print("POST-FESTIVAL URBAN RECOVERY SYSTEM")
    print("Flask server starting at http://127.0.0.1:5000")
    app.run(host="0.0.0.0",port=5000,debug=True)

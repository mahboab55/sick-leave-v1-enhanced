import os
import random
import sqlite3
import string
import subprocess
import tempfile
import shutil
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from hijridate import Gregorian, Hijri
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

try:
    from openai import OpenAI
except Exception:  # pragma: no cover
    OpenAI = None

from utils.qr_generator import generate_qr_code, save_qr_code, get_qr_code_bytes

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
DOWNLOAD_FOLDER = os.path.join(BASE_DIR, "static", "downloads")
TEMPLATE_FOLDER = os.path.join(BASE_DIR, "static", "js")
DATABASE_PATH = os.path.join(BASE_DIR, "instance", "app.sqlite3")
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["DOWNLOAD_FOLDER"] = DOWNLOAD_FOLDER
app.config["TEMPLATE_FOLDER"] = TEMPLATE_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
app.secret_key = os.environ.get("SECRET_KEY", "seha_sick_leave_report_secret_key_change_me")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)
os.makedirs(TEMPLATE_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)


# -----------------------------
# قاعدة البيانات والمستخدمون
# -----------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS sick_leaves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            random_code TEXT NOT NULL UNIQUE,
            patient_name TEXT NOT NULL,
            patient_name_en TEXT,
            id_number TEXT,
            employer TEXT,
            medical_file_number TEXT,
            admission_date TEXT,
            admission_date_en TEXT,
            discharge_date TEXT,
            discharge_date_en TEXT,
            issue_date TEXT,
            hospital_name TEXT,
            hospital_name_en TEXT,
            physician_name TEXT,
            physician_name_en TEXT,
            physician_title TEXT,
            physician_title_en TEXT,
            license_number TEXT,
            image_path TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )
    count = db.execute("SELECT COUNT(*) AS count FROM users").fetchone()["count"]
    if count == 0:
        now = datetime.utcnow().isoformat(timespec="seconds")
        default_username = os.environ.get("ADMIN_USERNAME", "admin")
        default_password = os.environ.get("ADMIN_PASSWORD", "admin123")
        db.execute(
            """
            INSERT INTO users (username, full_name, password_hash, role, is_active, created_at, updated_at)
            VALUES (?, ?, ?, 'admin', 1, ?, ?)
            """,
            (
                default_username,
                "مدير النظام",
                generate_password_hash(default_password),
                now,
                now,
            ),
        )
    db.commit()


@app.before_request
def load_current_user():
    init_db()
    user_id = session.get("user_id")
    g.user = None
    if user_id:
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
        ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login", next=request.path))
        if g.user["role"] != "admin":
            flash("لا تملك صلاحية الوصول إلى لوحة الإدارة.", "error")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped_view


# -----------------------------
# أدوات مساعدة عامة
# -----------------------------
def allowed_file(filename, allowed_extensions):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def generate_random_code():
    return "PSL" + "".join(random.choices(string.digits, k=11))


def generate_formatted_datetime():
    now = datetime.now()
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    months = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]
    day_name = days[now.weekday()]
    month_name = months[now.month - 1]
    hours = now.hour
    ampm = "PM" if hours >= 12 else "AM"
    hours = hours % 12 or 12
    minutes = f"{now.minute:02d}"
    return f"{hours}:{minutes}{ampm} - {day_name}, {now.day} {month_name} {now.year}"


def parse_date(value, calendar):
    if not value:
        raise ValueError("التاريخ مطلوب.")
    cleaned = value.strip().replace("/", "-").replace(".", "-")
    parts = [int(part) for part in cleaned.split("-") if part]
    if len(parts) != 3:
        raise ValueError("صيغة التاريخ غير صحيحة. استخدم 1446-10-20 أو 20-04-2025.")

    first, second, third = parts
    if calendar == "hijri":
        year, month, day = (first, second, third) if first > 1300 else (third, second, first)
        return Hijri(year, month, day)

    year, month, day = (first, second, third) if first > 1500 else (third, second, first)
    return Gregorian(year, month, day)


def format_hijri(hijri_date):
    return f"{hijri_date.year:04d}-{hijri_date.month:02d}-{hijri_date.day:02d}"


def format_gregorian(gregorian_date):
    return f"{gregorian_date.day:02d}-{gregorian_date.month:02d}-{gregorian_date.year:04d}"


def convert_date_value(value, source_calendar):
    if source_calendar == "hijri":
        hijri_date = parse_date(value, "hijri")
        gregorian_date = hijri_date.to_gregorian()
    elif source_calendar == "gregorian":
        gregorian_date = parse_date(value, "gregorian")
        hijri_date = gregorian_date.to_hijri()
    else:
        raise ValueError("نوع التقويم غير مدعوم.")

    return {
        "hijri": format_hijri(hijri_date),
        "gregorian": format_gregorian(gregorian_date),
        "gregorian_iso": f"{gregorian_date.year:04d}-{gregorian_date.month:02d}-{gregorian_date.day:02d}",
    }


def convert_pptx_to_pdf(pptx_path, pdf_path):
    try:
        command = [
            "libreoffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            os.path.dirname(pdf_path),
            pptx_path,
        ]
        try:
            subprocess.run(command, check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            produced_pdf = os.path.join(
                os.path.dirname(pdf_path), os.path.splitext(os.path.basename(pptx_path))[0] + ".pdf"
            )
            if produced_pdf != pdf_path and os.path.exists(produced_pdf):
                shutil.move(produced_pdf, pdf_path)
            return os.path.exists(pdf_path)
        except (subprocess.SubprocessError, FileNotFoundError):
            return False
    except Exception as exc:
        print(f"Error converting PPTX to PDF: {exc}")
        return False


# -----------------------------
# الترجمة
# -----------------------------
GLOSSARY = {
    "طبيب عام": "General Practitioner",
    "استشاري": "Consultant",
    "أخصائي": "Specialist",
    "اخصائي": "Specialist",
    "طبيب مقيم": "Resident Physician",
    "طبيب": "Physician",
    "مستشفى": "Hospital",
    "مجمع طبي": "Medical Complex",
    "مركز صحي": "Health Center",
    "وزارة الصحة": "Ministry of Health",
    "إجازة مرضية": "Sick Leave",
    "تقرير طبي": "Medical Report",
    "مستشفى الملك فهد": "King Fahd Hospital",
    "مستشفى الملك فيصل": "King Faisal Hospital",
    "جامعي": "University",
    "حكومي": "Government",
    "خاص": "Private",
    "عسكري": "Military",
    "قسم الطوارئ": "Emergency Department",
    "العيادات الخارجية": "Outpatient Clinics",
    "تنويم": "Admission",
    "خروج": "Discharge",
    "الرياض": "Riyadh",
    "جدة": "Jeddah",
    "الدمام": "Dammam",
    "مكة المكرمة": "Makkah",
    "المدينة المنورة": "Madinah",
    "طبيب أسنان": "Dentist",
    "جراح": "Surgeon",
    "أخصائي قلب": "Cardiologist",
    "أخصائي أطفال": "Pediatrician",
    "أخصائي نساء": "Obstetrician",
    "أخصائي عيون": "Ophthalmologist",
    "أخصائي أنف وأذن": "ENT Specialist",
    "أخصائي جلدية": "Dermatologist",
    "أخصائي نفسية": "Psychiatrist",
    "أخصائي عظام": "Orthopedist",
    "أخصائي أعصاب": "Neurologist",
    "أخصائي معدة": "Gastroenterologist",
    "أخصائي كلى": "Nephrologist",
    "أخصائي صدرية": "Pulmonologist",
    "ممرضة": "Nurse",
    "ممرض": "Nurse",
    "فني طبي": "Medical Technician",
    "موظف إداري": "Administrative Staff",
    "مدير المستشفى": "Hospital Director",
    "رئيس القسم": "Department Head",
    "رقم الهوية": "ID Number",
    "جهة العمل": "Employer",
    "عدد الأيام": "Number of Days",
    "تاريخ الدخول": "Admission Date",
    "تاريخ الخروج": "Discharge Date",
    "تاريخ الإصدار": "Issue Date",
    "اسم الطبيب": "Physician Name",
    "مسمى الطبيب": "Physician Title",
    "رقم الترخيص": "License Number",
    "الملف الطبي": "Medical File",
}

ARABIC_TRANSLITERATION = {
    "ا": "a", "أ": "a", "إ": "i", "آ": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j",
    "ح": "h", "خ": "kh", "د": "d", "ذ": "dh", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q",
    "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ة": "h", "و": "w", "ؤ": "w",
    "ي": "y", "ى": "a", "ئ": "y", "ء": "", " ": " ", "-": "-",
}


def fallback_translate(text):
    stripped = " ".join(text.strip().split())
    if not stripped:
        return ""
    if stripped in GLOSSARY:
        return GLOSSARY[stripped]
    translated = stripped
    for ar, en in sorted(GLOSSARY.items(), key=lambda item: len(item[0]), reverse=True):
        translated = translated.replace(ar, en)
    if translated != stripped:
        return translated
    transliterated = "".join(ARABIC_TRANSLITERATION.get(ch, ch) for ch in stripped)
    return " ".join(word.capitalize() for word in transliterated.split())


def translate_ar_to_en(text, field=""):
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return ""

    if OpenAI and os.environ.get("OPENAI_API_KEY"):
        try:
            client = OpenAI()
            response = client.chat.completions.create(
                model=os.environ.get("OPENAI_TRANSLATION_MODEL", "gpt-4.1-mini"),
                temperature=0,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Translate Arabic text into accurate English for an official Saudi medical sick-leave report. "
                            "For personal names, transliterate naturally into English. Return only the translated text."
                        ),
                    },
                    {"role": "user", "content": f"Field: {field}\nArabic: {cleaned}"},
                ],
            )
            result = response.choices[0].message.content.strip()
            if result:
                return result
        except Exception as exc:
            print(f"Translation fallback used: {exc}")
    return fallback_translate(cleaned)


# -----------------------------
# المسارات العامة
# -----------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("تم تسجيل الدخول بنجاح.", "success")
            return redirect(request.args.get("next") or url_for("index"))
        flash("اسم المستخدم أو كلمة المرور غير صحيحة.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("تم تسجيل الخروج.", "success")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    db = get_db()
    
    # جلب الإحصائيات للواجهة المحدثة
    user_records_count = db.execute(
        "SELECT COUNT(*) AS count FROM sick_leaves WHERE user_id = ?", (g.user["id"],)
    ).fetchone()["count"]
    
    total_records_count = db.execute("SELECT COUNT(*) AS count FROM sick_leaves").fetchone()["count"]
    
    active_users_count = db.execute(
        "SELECT COUNT(*) AS count FROM users WHERE is_active = 1"
    ).fetchone()["count"]
    
    # جلب آخر 5 سجلات للمستخدم الحالي
    recent_leaves = db.execute(
        "SELECT * FROM sick_leaves WHERE user_id = ? ORDER BY created_at DESC LIMIT 5",
        (g.user["id"],)
    ).fetchall()
    
    return render_template(
        "index_modern.html",
        recent_leaves=recent_leaves,
        user_records_count=user_records_count,
        total_records_count=total_records_count,
        active_users_count=active_users_count
    )

@app.route("/my-records")
@login_required
def my_records():
    db = get_db()
    leaves = db.execute(
        "SELECT * FROM sick_leaves WHERE user_id = ? ORDER BY created_at DESC",
        (g.user["id"],)
    ).fetchall()
    return render_template("my_records.html", leaves=leaves)

@app.route("/admin/records")
@admin_required
def admin_records():
    db = get_db()
    search_query = request.args.get("search", "").strip()
    filter_user = request.args.get("user", "").strip()
    
    query = "SELECT sl.*, u.username, u.full_name as user_full_name FROM sick_leaves sl JOIN users u ON sl.user_id = u.id WHERE 1=1"
    params = []
    
    if search_query:
        query += " AND (sl.patient_name LIKE ? OR sl.random_code LIKE ? OR sl.id_number LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])
    
    if filter_user:
        query += " AND u.id = ?"
        params.append(filter_user)
    
    query += " ORDER BY sl.created_at DESC"
    leaves = db.execute(query, params).fetchall()
    users = db.execute("SELECT id, full_name FROM users WHERE role = 'user' ORDER BY full_name").fetchall()
    
    return render_template("admin/records.html", leaves=leaves, users=users, search_query=search_query, filter_user=filter_user)

@app.route("/admin/records/export")
@admin_required
def export_records():
    import csv
    from io import StringIO
    
    db = get_db()
    leaves = db.execute(
        "SELECT sl.*, u.username, u.full_name as user_full_name FROM sick_leaves sl JOIN users u ON sl.user_id = u.id ORDER BY sl.created_at DESC"
    ).fetchall()
    
    output = StringIO()
    writer = csv.writer(output)
    headers = ["المستخدم", "الاسم الكامل", "الرمز", "اسم المريض", "رقم الهوية", "المستشفى", "الطبيب", "التاريخ"]
    writer.writerow(headers)
    
    for leave in leaves:
        writer.writerow([
            leave["username"],
            leave["user_full_name"],
            leave["random_code"],
            leave["patient_name"],
            leave["id_number"],
            leave["hospital_name"],
            leave["physician_name"],
            leave["issue_date"]
        ])
    
    from flask import Response
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=sick_leaves_records.csv"}
    )

@app.route("/edit-record/<int:record_id>", methods=["GET", "POST"])
@login_required
def edit_record(record_id):
    db = get_db()
    # التأكد من أن السجل يخص المستخدم أو أن المستخدم مسؤول
    if g.user["role"] == "admin":
        record = db.execute("SELECT * FROM sick_leaves WHERE id = ?", (record_id,)).fetchone()
    else:
        record = db.execute("SELECT * FROM sick_leaves WHERE id = ? AND user_id = ?", (record_id, g.user["id"])).fetchone()
    
    if not record:
        flash("السجل غير موجود أو لا تملك صلاحية تعديله.", "error")
        return redirect(url_for("my_records"))
        
    if request.method == "POST":
        # منطق التحديث هنا (مشابه لـ submit_form ولكن تحديث بدلاً من إضافة)
        # للتبسيط، سنقوم بتحديث البيانات الأساسية فقط في قاعدة البيانات
        # إعادة توليد الملف تتطلب منطقاً أكثر تعقيداً، سنركز على تحديث البيانات أولاً
        try:
            db.execute(
                """
                UPDATE sick_leaves SET 
                patient_name = ?, id_number = ?, employer = ?, 
                hospital_name = ?, physician_name = ?
                WHERE id = ?
                """,
                (
                    request.form.get("name"), request.form.get("id_number"), 
                    request.form.get("employer"), request.form.get("hospital_name"),
                    request.form.get("physician_name"), record_id
                )
            )
            db.commit()
            flash("تم تحديث السجل بنجاح.", "success")
            return redirect(url_for("my_records"))
        except Exception as e:
            flash(f"خطأ أثناء التحديث: {e}", "error")
            
    return render_template("edit_record.html", record=record)


@app.route("/form")
@login_required
def form():
    return render_template("form.html")


@app.route("/api/convert-date", methods=["POST"])
@login_required
def api_convert_date():
    payload = request.get_json(silent=True) or request.form
    value = payload.get("date", "")
    source = payload.get("source", "")
    try:
        return jsonify({"ok": True, **convert_date_value(value, source)})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/translate", methods=["POST"])
@login_required
def api_translate():
    payload = request.get_json(silent=True) or request.form
    text = payload.get("text", "")
    field = payload.get("field", "")
    try:
        return jsonify({"ok": True, "translation": translate_ar_to_en(text, field)})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/submit", methods=["POST"])
@login_required
def submit_form():
    template_path = os.path.join(BASE_DIR, "static", "sickleave.pptx")

    image_path = None
    if "image" in request.files:
        image_file = request.files["image"]
        if image_file.filename and allowed_file(image_file.filename, ALLOWED_IMAGE_EXTENSIONS):
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            image_filename = f"{timestamp}_{secure_filename(image_file.filename)}"
            image_path = os.path.join("uploads", image_filename)
            image_file.save(os.path.join(app.config["UPLOAD_FOLDER"], image_filename))

    time_date = request.form.get("time_date", "") or generate_formatted_datetime()

    try:
        admission_date = request.form.get("admission_date", "").strip()
        admission_date_en = request.form.get("admission_date_en", "").strip()
        discharge_date = request.form.get("discharge_date", "").strip()
        discharge_date_en = request.form.get("discharge_date_en", "").strip()
        issue_date = request.form.get("issue_date", "").strip()

        if admission_date and not admission_date_en:
            admission_date_en = convert_date_value(admission_date, "hijri")["gregorian"]
        if admission_date_en and not admission_date:
            admission_date = convert_date_value(admission_date_en, "gregorian")["hijri"]
        if discharge_date and not discharge_date_en:
            discharge_date_en = convert_date_value(discharge_date, "hijri")["gregorian"]
        if discharge_date_en and not discharge_date:
            discharge_date = convert_date_value(discharge_date_en, "gregorian")["hijri"]

        form_data = {
            "random_code": request.form.get("random_code") or generate_random_code(),
            "name": request.form.get("name", "").strip(),
            "name_en": request.form.get("name_en", "").strip(),
            "id_number": request.form.get("id_number", "").strip(),
            "employer": request.form.get("employer", "").strip(),
            "medical_file_number": request.form.get("medical_file_number", "").strip(),
            "admission_date": admission_date,
            "admission_date_en": admission_date_en,
            "discharge_date": discharge_date,
            "discharge_date_en": discharge_date_en,
            "issue_date": issue_date,
            "issue_date_hijri": request.form.get("issue_date_hijri", "").strip(),
            "time_date": time_date,
            "hospital_name": request.form.get("hospital_name", "").strip(),
            "hospital_name_en": request.form.get("hospital_name_en", "").strip(),
            "physician_name": request.form.get("physician_name", "").strip(),
            "physician_name_en": request.form.get("physician_name_en", "").strip(),
            "physician_title": request.form.get("physician_title", "").strip(),
            "physician_title_en": request.form.get("physician_title_en", "").strip(),
            "license_number": request.form.get("license_number", "").strip(),
            "image_path": image_path,
        }

        translation_pairs = [
            ("name", "name_en"),
            ("hospital_name", "hospital_name_en"),
            ("physician_name", "physician_name_en"),
            ("physician_title", "physician_title_en"),
        ]
        for source_key, target_key in translation_pairs:
            if form_data[source_key] and not form_data[target_key]:
                form_data[target_key] = translate_ar_to_en(form_data[source_key], target_key)

        from utils.pptx_processor import process_pptx

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        output_pptx_filename = f"output_{timestamp}.pptx"
        output_pdf_filename = f"output_{timestamp}.pdf"
        output_pptx_path = os.path.join(app.config["DOWNLOAD_FOLDER"], output_pptx_filename)
        output_pdf_path = os.path.join(app.config["DOWNLOAD_FOLDER"], output_pdf_filename)

        full_image_path = os.path.join(BASE_DIR, "static", image_path) if image_path else None
        # حساب مدة الإجازة
        duration_days = form_data["medical_file_number"] or "1"
        duration_en = f"{duration_days} day(s)"
        duration_ar = f"{duration_days} يوم"
        
        # تحويل تواريخ الهجري للعرض
        hijri_range = f"({form_data['admission_date']} الى {form_data['discharge_date']})"

        placeholders = {
            "[[LEAVE_ID]]": form_data["random_code"],
            "[[DATE]]": form_data["admission_date_en"],
            "[[ISSUE_DATE]]": form_data["time_date"],
            "[[NAME]]": form_data["name_en"],
            "[[NAME_AR]]": form_data["name"],
            "[[NATIONAL_ID]]": form_data["id_number"],
            "[[EMPLOYER]]": form_data["employer"], # سأفترض حالياً أنها إنجليزية أو سيتم ترجمتها
            "[[EMPLOYER_AR]]": form_data["employer"],
            "[[DOCTOR]]": form_data["physician_name_en"],
            "[[DOCTOR_AR]]": form_data["physician_name"],
            "[[POSITION]]": form_data["physician_title_en"],
            "[[POSITION_AR]]": form_data["physician_title"],
            "[[DURATION_EN]]": duration_en,
            "[[DURATION_AR]]": duration_ar,
            "[[HIJRI_DATES]]": hijri_range,
        }

        process_pptx(template_path, output_pptx_path, placeholders, full_image_path)
        pdf_success = convert_pptx_to_pdf(output_pptx_path, output_pdf_path)

        # حفظ البيانات في قاعدة البيانات
        db = get_db()
        db.execute(
            """
            INSERT INTO sick_leaves (
                user_id, random_code, patient_name, patient_name_en, id_number, employer,
                medical_file_number, admission_date, admission_date_en, discharge_date,
                discharge_date_en, issue_date, hospital_name, hospital_name_en,
                physician_name, physician_name_en, physician_title, physician_title_en,
                license_number, image_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                g.user["id"], form_data["random_code"], form_data["name"], form_data["name_en"],
                form_data["id_number"], form_data["employer"], form_data["medical_file_number"],
                form_data["admission_date"], form_data["admission_date_en"],
                form_data["discharge_date"], form_data["discharge_date_en"],
                form_data["issue_date_hijri"], form_data["hospital_name"], form_data["hospital_name_en"],
                form_data["physician_name"], form_data["physician_name_en"],
                form_data["physician_title"], form_data["physician_title_en"],
                form_data["license_number"], form_data["image_path"], datetime.now().isoformat()
            )
        )
        db.commit()

        return render_template(
            "result.html",
            data=form_data,
            output_pptx=output_pptx_filename,
            output_pdf=output_pdf_filename if pdf_success else None,
        )
    except Exception as exc:
        flash(f"حدث خطأ أثناء معالجة الملف: {exc}", "error")
        return render_template("result.html", error=str(exc))


@app.route("/download/<filename>")
@login_required
def download_file(filename):
    try:
        from utils.file_handler import DownloadManager, FileHandler
        
        # التحقق من أن اسم الملف آمن
        if not FileHandler.is_allowed_file(filename):
            flash("نوع الملف غير مسموح", "error")
            return redirect(url_for("index"))
        
        # إنشاء مدير التنزيلات
        dm = DownloadManager(app.config["DOWNLOAD_FOLDER"])
        
        # تحضير الملف للتنزيل
        file_info, error = dm.prepare_download(filename)
        if error:
            flash(f"خطأ: {error}", "error")
            return redirect(url_for("index"))
        
        # تنزيل الملف
        return send_from_directory(
            app.config["DOWNLOAD_FOLDER"],
            filename,
            as_attachment=True,
            mimetype=file_info['mime_type']
        )
    except Exception as e:
        flash(f"خطأ في التنزيل: {str(e)}", "error")
        return redirect(url_for("index"))


# -----------------------------
# لوحة الإدارة
# -----------------------------
@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) AS count FROM users").fetchone()["count"],
        "active_users": db.execute("SELECT COUNT(*) AS count FROM users WHERE is_active = 1").fetchone()["count"],
        "admins": db.execute("SELECT COUNT(*) AS count FROM users WHERE role = 'admin'").fetchone()["count"],
    }
    return render_template("admin/dashboard.html", stats=stats)


@app.route("/admin/users")
@admin_required
def admin_users():
    users = get_db().execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    return render_template("admin/users.html", users=users)


@app.route("/admin/users/new", methods=["GET", "POST"])
@admin_required
def admin_user_new():
    if request.method == "POST":
        return save_user()
    return render_template("admin/user_form.html", user=None)


@app.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_user_edit(user_id):
    user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        flash("المستخدم غير موجود.", "error")
        return redirect(url_for("admin_users"))
    if request.method == "POST":
        return save_user(user)
    return render_template("admin/user_form.html", user=user)


def save_user(user=None):
    db = get_db()
    username = request.form.get("username", "").strip()
    full_name = request.form.get("full_name", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "user")
    is_active = 1 if request.form.get("is_active") == "on" else 0
    now = datetime.utcnow().isoformat(timespec="seconds")

    if not username or not full_name:
        flash("اسم المستخدم والاسم الكامل حقول مطلوبة.", "error")
        return render_template("admin/user_form.html", user=user)
    if role not in {"admin", "user"}:
        role = "user"

    try:
        if user is None:
            if not password:
                flash("كلمة المرور مطلوبة عند إضافة مستخدم جديد.", "error")
                return render_template("admin/user_form.html", user=user)
            db.execute(
                """
                INSERT INTO users (username, full_name, password_hash, role, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (username, full_name, generate_password_hash(password), role, is_active, now, now),
            )
            flash("تمت إضافة المستخدم بنجاح.", "success")
        else:
            if password:
                db.execute(
                    """
                    UPDATE users
                    SET username = ?, full_name = ?, password_hash = ?, role = ?, is_active = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (username, full_name, generate_password_hash(password), role, is_active, now, user["id"]),
                )
            else:
                db.execute(
                    """
                    UPDATE users
                    SET username = ?, full_name = ?, role = ?, is_active = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (username, full_name, role, is_active, now, user["id"]),
                )
            flash("تم تحديث المستخدم بنجاح.", "success")
        db.commit()
        return redirect(url_for("admin_users"))
    except sqlite3.IntegrityError:
        flash("اسم المستخدم مستخدم مسبقًا.", "error")
        return render_template("admin/user_form.html", user=user)


@app.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def admin_user_toggle(user_id):
    if user_id == g.user["id"]:
        flash("لا يمكنك تعطيل حسابك الحالي.", "error")
        return redirect(url_for("admin_users"))
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user:
        db.execute(
            "UPDATE users SET is_active = ?, updated_at = ? WHERE id = ?",
            (0 if user["is_active"] else 1, datetime.utcnow().isoformat(timespec="seconds"), user_id),
        )
        db.commit()
        flash("تم تحديث حالة المستخدم.", "success")
    return redirect(url_for("admin_users"))


# =============================
# مسارات التحقق والباركود
# =============================
@app.route("/verify/<report_code>")
def verify_report(report_code):
    """
    صفحة التحقق من صحة التقرير باستخدام الرمز
    """
    return render_template("verify.html", report_code=report_code)


@app.route("/api/generate-qr", methods=["POST"])
@login_required
def api_generate_qr():
    """
    توليد رمز QR للتقرير
    """
    try:
        payload = request.get_json(silent=True) or request.form
        report_code = payload.get("report_code", "")
        
        if not report_code:
            return jsonify({"ok": False, "error": "رمز التقرير مطلوب"}), 400
        
        # إنشاء رابط التحقق
        verify_url = url_for("verify_report", report_code=report_code, _external=True)
        
        # توليد الباركود
        qr_bytes = get_qr_code_bytes(verify_url)
        
        # تحويل البيانات الثنائية إلى base64 للإرسال
        import base64
        qr_base64 = base64.b64encode(qr_bytes.getvalue()).decode('utf-8')
        
        return jsonify({
            "ok": True,
            "qr_code": f"data:image/png;base64,{qr_base64}",
            "verify_url": verify_url
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/static/<path:filename>")
def serve_static(filename):
    return send_from_directory("static", filename)


@app.route("/templates/<path:filename>")
@admin_required
def serve_template(filename):
    return send_from_directory("templates", filename)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

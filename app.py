"""
AI Resume Analyzer - Main Flask Application
-----------------------------------------
Routes:
  /                              - Attractive Home / Landing Page
  /register                      - User Registration (Werkzeug hashing)
  /login                         - User Login (Session auth)
  /logout                        - Logout & session cleanup
  /dashboard                     - User Dashboard with KPIs & Chart.js data
  /upload                        - Upload PDF/DOCX resume + optional JD match
  /analysis/<int:analysis_id>    - Detailed analysis report page
  /analysis/<int:analysis_id>/pdf- Download PDF analysis report
  /analysis/<int:analysis_id>/delete - Delete analysis (and orphan file)
  /compare                       - Compare any saved resume against any JD
  /job-descriptions/<int:jd_id>/delete - Delete user-saved job description
  /history                       - Searchable previous analysis history
"""

from functools import wraps
import hmac
import json
import os
import re
import secrets
import uuid

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from utils.ai_analyzer import analyze_resume
from utils.db import (
    db_cursor,
    deserialize_analysis,
    upsert_skills_for_analysis,
)
from utils.pdf_report import generate_pdf_report
from utils.text_extractor import (
    extract_resume_text,
    get_file_extension,
    is_allowed_extension,
)

app = Flask(__name__)
app.config.from_object(Config)

# Ensure uploads directory exists on startup
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


# ---------------------------------------------------------------------------
# Security Helpers (CSRF & Auth Decorator)
# ---------------------------------------------------------------------------
def get_csrf_token() -> str:
    """Return a per-session CSRF token, creating one if absent."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)
    return session["_csrf_token"]


def validate_csrf() -> bool:
    """Validate CSRF token submitted in form data."""
    expected = session.get("_csrf_token")
    submitted = request.form.get("csrf_token", "")
    if not expected or not submitted:
        return False
    return hmac.compare_digest(expected, submitted)


@app.context_processor
def inject_globals():
    """Expose helper values globally to every Jinja2 template."""
    return {
        "csrf_token": get_csrf_token(),
        "current_user_name": session.get("user_name"),
        "current_user_email": session.get("user_email"),
        "is_logged_in": "user_id" in session,
    }


def login_required(view_func):
    """Redirect unauthenticated visitors to the login page."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access that page.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped


def _is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email))


def _save_analysis_record(
    user_id: int,
    resume_id: int,
    jd_id,
    target_role: str,
    result: dict,
) -> int:
    """Persist an analysis result dict into MySQL and link normalized skills."""
    with db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(
            """
            INSERT INTO analysis_results (
                resume_id, user_id, job_description_id, target_role,
                resume_score, ats_score, job_match_score,
                technical_skills, soft_skills,
                education_summary, experience_summary,
                matched_keywords, missing_keywords,
                suggestions, score_breakdown, ai_source
            ) VALUES (
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s,
                %s, %s,
                %s, %s,
                %s, %s, %s
            )
            """,
            (
                resume_id,
                user_id,
                jd_id,
                (target_role or "General Software Role")[:160],
                result["resume_score"],
                result["ats_score"],
                result["job_match_score"],
                json.dumps(result["technical_skills"]),
                json.dumps(result["soft_skills"]),
                json.dumps(result["education_summary"]),
                json.dumps(result["experience_summary"]),
                json.dumps(result["matched_keywords"]),
                json.dumps(result["missing_keywords"]),
                json.dumps(result["suggestions"]),
                json.dumps(result["score_breakdown"]),
                result["ai_source"],
            ),
        )
        analysis_id = cursor.lastrowid

    upsert_skills_for_analysis(
        analysis_id, result["technical_skills"], result["soft_skills"]
    )
    return analysis_id


def _fetch_accessible_jds(user_id: int) -> list:
    """Return built-in preset JDs and JDs saved by the current user."""
    with db_cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT id, user_id, title, company, description_text, required_keywords,
                   is_preset, created_at
            FROM job_descriptions
            WHERE is_preset = 1 OR user_id = %s
            ORDER BY is_preset DESC, created_at DESC
            """,
            (user_id,),
        )
        return cursor.fetchall()


# ---------------------------------------------------------------------------
# Public Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """Attractive landing page."""
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Create a new user account with securely hashed password."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid security token. Please try again.", "danger")
            return redirect(url_for("register"))

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(full_name) < 2:
            flash("Please enter your full name (at least 2 characters).", "danger")
            return render_template("register.html", full_name=full_name, email=email)
        if not _is_valid_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", full_name=full_name, email=email)
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", full_name=full_name, email=email)
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", full_name=full_name, email=email)

        password_hash = generate_password_hash(password, method="pbkdf2:sha256")

        try:
            with db_cursor(dictionary=True, commit=True) as cursor:
                cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
                if cursor.fetchone():
                    flash("An account with this email already exists. Please log in.", "warning")
                    return redirect(url_for("login"))

                cursor.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash)
                    VALUES (%s, %s, %s)
                    """,
                    (full_name, email, password_hash),
                )
        except Exception as exc:
            flash(
                f"Database error during registration. Check MySQL setup. ({exc})",
                "danger",
            )
            return render_template("register.html", full_name=full_name, email=email)

        flash("Account created successfully! Please log in to continue.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid security token. Please try again.", "danger")
            return redirect(url_for("login"))

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            with db_cursor(dictionary=True) as cursor:
                cursor.execute(
                    "SELECT id, full_name, email, password_hash FROM users WHERE email = %s",
                    (email,),
                )
                user = cursor.fetchone()
        except Exception as exc:
            flash(f"Database connection error. Check MySQL setup. ({exc})", "danger")
            return render_template("login.html", email=email)

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]
            session["user_email"] = user["email"]
            flash(f"Welcome back, {user['full_name']}!", "success")

            next_url = request.args.get("next", "")
            # Safe local-only redirect check
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))

        flash("Invalid email or password. Please try again.", "danger")
        return render_template("login.html", email=email)

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Clear user session and redirect to home page."""
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Authenticated Application Routes
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    """Main user dashboard with KPI summary, trend charts, and recent analyses."""
    user_id = session["user_id"]

    with db_cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT a.id, a.target_role, a.resume_score, a.ats_score, a.job_match_score,
                   a.technical_skills, a.soft_skills, a.ai_source, a.analyzed_at,
                   r.original_filename, r.file_type
            FROM analysis_results a
            JOIN resumes r ON a.resume_id = r.id
            WHERE a.user_id = %s
            ORDER BY a.analyzed_at DESC
            """,
            (user_id,),
        )
        rows = cursor.fetchall()

        cursor.execute(
            "SELECT COUNT(*) AS total FROM job_descriptions WHERE user_id = %s",
            (user_id,),
        )
        saved_jds_count = (cursor.fetchone() or {}).get("total", 0)

    analyses = [deserialize_analysis(r) for r in rows]
    total_analyses = len(analyses)

    if total_analyses > 0:
        avg_resume_score = round(sum(a["resume_score"] for a in analyses) / total_analyses)
        avg_ats_score = round(sum(a["ats_score"] for a in analyses) / total_analyses)
        best_job_match = max(a["job_match_score"] for a in analyses)
    else:
        avg_resume_score = 0
        avg_ats_score = 0
        best_job_match = 0

    # Chart 1: Score Trend (chronological, up to last 10 analyses)
    trend_items = list(reversed(analyses[:10]))
    chart_labels = [
        f"{(a['original_filename'][:12] + '...') if len(a['original_filename']) > 15 else a['original_filename']}"
        for a in trend_items
    ]
    chart_resume_scores = [a["resume_score"] for a in trend_items]
    chart_ats_scores = [a["ats_score"] for a in trend_items]
    chart_match_scores = [a["job_match_score"] for a in trend_items]

    # Chart 2: Technical vs Soft skill counts across latest analysis (or cumulative avg)
    if analyses:
        latest = analyses[0]
        latest_tech_count = len(latest["technical_skills"])
        latest_soft_count = len(latest["soft_skills"])
    else:
        latest_tech_count = 0
        latest_soft_count = 0

    # Top recurring technical skills across all analyses
    skill_freq = {}
    for a in analyses:
        for skill in a["technical_skills"]:
            skill_freq[skill] = skill_freq.get(skill, 0) + 1
    top_skills = sorted(skill_freq.items(), key=lambda x: x[1], reverse=True)[:8]

    return render_template(
        "dashboard.html",
        total_analyses=total_analyses,
        avg_resume_score=avg_resume_score,
        avg_ats_score=avg_ats_score,
        best_job_match=best_job_match,
        saved_jds_count=saved_jds_count,
        recent_analyses=analyses[:6],
        chart_labels=chart_labels,
        chart_resume_scores=chart_resume_scores,
        chart_ats_scores=chart_ats_scores,
        chart_match_scores=chart_match_scores,
        latest_tech_count=latest_tech_count,
        latest_soft_count=latest_soft_count,
        top_skills=top_skills,
    )


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    """Upload PDF/DOCX resume, extract text, analyze with AI/NLP, and save to MySQL."""
    user_id = session["user_id"]
    job_descriptions = _fetch_accessible_jds(user_id)

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid security token. Please refresh and try again.", "danger")
            return redirect(url_for("upload"))

        if "resume" not in request.files:
            flash("No file selected. Please choose a PDF or DOCX resume.", "danger")
            return redirect(url_for("upload"))

        file = request.files["resume"]
        if not file or file.filename == "":
            flash("Please select a resume file to upload.", "danger")
            return redirect(url_for("upload"))

        if not is_allowed_extension(file.filename):
            flash("Invalid file format! Only PDF and DOCX files are allowed.", "danger")
            return redirect(url_for("upload"))

        original_filename = secure_filename(file.filename)
        ext = get_file_extension(original_filename)
        if not original_filename:
            original_filename = f"resume.{ext}"

        stored_filename = f"{uuid.uuid4().hex}_{original_filename}"
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_filename)
        file.save(file_path)
        file_size = os.path.getsize(file_path)

        # Extract & validate actual file content
        try:
            extracted_text = extract_resume_text(file_path)
        except Exception as exc:
            if os.path.exists(file_path):
                os.remove(file_path)
            flash(str(exc), "danger")
            return redirect(url_for("upload"))

        # Determine Job Description source (preset/saved JD or custom pasted JD)
        selected_jd_id = request.form.get("jd_id", "").strip()
        custom_jd_title = request.form.get("custom_jd_title", "").strip()
        custom_jd_company = request.form.get("custom_jd_company", "").strip()
        custom_jd_text = request.form.get("custom_jd_text", "").strip()
        save_custom_jd = request.form.get("save_jd") == "1"

        jd_id = None
        jd_text = ""
        explicit_keywords = ""
        target_role = "General Software Role"

        if custom_jd_text:
            jd_text = custom_jd_text
            target_role = custom_jd_title or "Custom Job Role"
            if save_custom_jd:
                with db_cursor(dictionary=True, commit=True) as cursor:
                    cursor.execute(
                        """
                        INSERT INTO job_descriptions (user_id, title, company, description_text, is_preset)
                        VALUES (%s, %s, %s, %s, 0)
                        """,
                        (
                            user_id,
                            target_role[:160],
                            (custom_jd_company or "Custom")[:160],
                            custom_jd_text,
                        ),
                    )
                    jd_id = cursor.lastrowid
        elif selected_jd_id.isdigit():
            with db_cursor(dictionary=True) as cursor:
                cursor.execute(
                    """
                    SELECT id, title, description_text, required_keywords
                    FROM job_descriptions
                    WHERE id = %s AND (is_preset = 1 OR user_id = %s)
                    """,
                    (int(selected_jd_id), user_id),
                )
                jd_row = cursor.fetchone()
                if jd_row:
                    jd_id = jd_row["id"]
                    target_role = jd_row["title"]
                    jd_text = jd_row["description_text"]
                    explicit_keywords = jd_row.get("required_keywords") or ""

        # Save resume record in MySQL
        try:
            with db_cursor(dictionary=True, commit=True) as cursor:
                cursor.execute(
                    """
                    INSERT INTO resumes (
                        user_id, original_filename, stored_filename,
                        file_type, file_size, extracted_text
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (user_id, original_filename, stored_filename, ext, file_size, extracted_text),
                )
                resume_id = cursor.lastrowid
        except Exception as exc:
            if os.path.exists(file_path):
                os.remove(file_path)
            flash(f"Could not save resume to database. ({exc})", "danger")
            return redirect(url_for("upload"))

        # Run AI / NLP analysis
        result = analyze_resume(
            resume_text=extracted_text,
            jd_text=jd_text,
            explicit_keywords=explicit_keywords,
            file_type=ext,
            gemini_api_key=app.config.get("GEMINI_API_KEY", ""),
            gemini_model=app.config.get("GEMINI_MODEL", "gemini-2.0-flash"),
        )

        analysis_id = _save_analysis_record(
            user_id=user_id,
            resume_id=resume_id,
            jd_id=jd_id,
            target_role=target_role,
            result=result,
        )

        flash("Resume analyzed successfully! Here is your complete AI report.", "success")
        return redirect(url_for("view_analysis", analysis_id=analysis_id))

    return render_template("upload.html", job_descriptions=job_descriptions)


@app.route("/analysis/<int:analysis_id>")
@login_required
def view_analysis(analysis_id: int):
    """Display full analysis report for a specific analysis record."""
    user_id = session["user_id"]

    with db_cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT a.*, r.original_filename, r.file_type, r.file_size,
                   r.uploaded_at, r.extracted_text,
                   jd.title AS jd_title, jd.company AS jd_company
            FROM analysis_results a
            JOIN resumes r ON a.resume_id = r.id
            LEFT JOIN job_descriptions jd ON a.job_description_id = jd.id
            WHERE a.id = %s AND a.user_id = %s
            """,
            (analysis_id, user_id),
        )
        row = cursor.fetchone()

    if not row:
        flash("Analysis report not found or access denied.", "danger")
        return redirect(url_for("history"))

    analysis = deserialize_analysis(row)
    return render_template("result.html", analysis=analysis)


@app.route("/analysis/<int:analysis_id>/pdf")
@login_required
def download_pdf(analysis_id: int):
    """Generate and stream a downloadable PDF analysis report."""
    user_id = session["user_id"]

    with db_cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT a.*, r.original_filename, r.file_type
            FROM analysis_results a
            JOIN resumes r ON a.resume_id = r.id
            WHERE a.id = %s AND a.user_id = %s
            """,
            (analysis_id, user_id),
        )
        row = cursor.fetchone()

    if not row:
        abort(404)

    analysis = deserialize_analysis(row)
    pdf_stream = generate_pdf_report(analysis, user_name=session.get("user_name", "Candidate"))
    safe_base = secure_filename(analysis["original_filename"].rsplit(".", 1)[0]) or "resume"
    download_name = f"AI_Resume_Report_{safe_base}_{analysis_id}.pdf"

    return send_file(
        pdf_stream,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )


@app.route("/analysis/<int:analysis_id>/delete", methods=["POST"])
@login_required
def delete_analysis(analysis_id: int):
    """Delete an analysis record owned by the current user."""
    if not validate_csrf():
        flash("Invalid security token.", "danger")
        return redirect(url_for("history"))

    user_id = session["user_id"]
    with db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(
            """
            SELECT a.resume_id, r.stored_filename
            FROM analysis_results a
            JOIN resumes r ON a.resume_id = r.id
            WHERE a.id = %s AND a.user_id = %s
            """,
            (analysis_id, user_id),
        )
        row = cursor.fetchone()
        if not row:
            flash("Analysis record not found.", "warning")
            return redirect(url_for("history"))

        resume_id = row["resume_id"]
        stored_filename = row["stored_filename"]

        cursor.execute("DELETE FROM analysis_results WHERE id = %s AND user_id = %s", (analysis_id, user_id))

        # Remove uploaded file + resume row only if no other analysis references it
        cursor.execute("SELECT COUNT(*) AS cnt FROM analysis_results WHERE resume_id = %s", (resume_id,))
        remaining = (cursor.fetchone() or {}).get("cnt", 0)
        if remaining == 0:
            cursor.execute("DELETE FROM resumes WHERE id = %s AND user_id = %s", (resume_id, user_id))
            file_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_filename)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except OSError:
                    pass

    flash("Analysis deleted successfully.", "info")
    return redirect(url_for("history"))


@app.route("/compare", methods=["GET", "POST"])
@login_required
def compare():
    """Compare any previously uploaded resume against a saved or new Job Description."""
    user_id = session["user_id"]

    with db_cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT id, original_filename, file_type, uploaded_at
            FROM resumes
            WHERE user_id = %s
            ORDER BY uploaded_at DESC
            """,
            (user_id,),
        )
        resumes = cursor.fetchall()

    job_descriptions = _fetch_accessible_jds(user_id)

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid security token. Please try again.", "danger")
            return redirect(url_for("compare"))

        resume_id_raw = request.form.get("resume_id", "").strip()
        selected_jd_id = request.form.get("jd_id", "").strip()
        custom_jd_title = request.form.get("custom_jd_title", "").strip()
        custom_jd_company = request.form.get("custom_jd_company", "").strip()
        custom_jd_text = request.form.get("custom_jd_text", "").strip()
        save_custom_jd = request.form.get("save_jd") == "1"

        if not resume_id_raw.isdigit():
            flash("Please upload or select a resume to compare.", "danger")
            return redirect(url_for("compare"))

        with db_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT id, file_type, extracted_text
                FROM resumes
                WHERE id = %s AND user_id = %s
                """,
                (int(resume_id_raw), user_id),
            )
            resume_row = cursor.fetchone()

        if not resume_row:
            flash("Selected resume not found.", "danger")
            return redirect(url_for("compare"))

        jd_id = None
        jd_text = ""
        explicit_keywords = ""
        target_role = "Target Job Role"

        if custom_jd_text:
            jd_text = custom_jd_text
            target_role = custom_jd_title or "Custom Job Role"
            if save_custom_jd:
                with db_cursor(dictionary=True, commit=True) as cursor:
                    cursor.execute(
                        """
                        INSERT INTO job_descriptions (user_id, title, company, description_text, is_preset)
                        VALUES (%s, %s, %s, %s, 0)
                        """,
                        (
                            user_id,
                            target_role[:160],
                            (custom_jd_company or "Custom")[:160],
                            custom_jd_text,
                        ),
                    )
                    jd_id = cursor.lastrowid
        elif selected_jd_id.isdigit():
            with db_cursor(dictionary=True) as cursor:
                cursor.execute(
                    """
                    SELECT id, title, description_text, required_keywords
                    FROM job_descriptions
                    WHERE id = %s AND (is_preset = 1 OR user_id = %s)
                    """,
                    (int(selected_jd_id), user_id),
                )
                jd_row = cursor.fetchone()
                if jd_row:
                    jd_id = jd_row["id"]
                    target_role = jd_row["title"]
                    jd_text = jd_row["description_text"]
                    explicit_keywords = jd_row.get("required_keywords") or ""
        else:
            flash("Please choose a job template or paste a job description.", "warning")
            return redirect(url_for("compare"))

        result = analyze_resume(
            resume_text=resume_row["extracted_text"],
            jd_text=jd_text,
            explicit_keywords=explicit_keywords,
            file_type=resume_row["file_type"],
            gemini_api_key=app.config.get("GEMINI_API_KEY", ""),
            gemini_model=app.config.get("GEMINI_MODEL", "gemini-2.0-flash"),
        )

        analysis_id = _save_analysis_record(
            user_id=user_id,
            resume_id=resume_row["id"],
            jd_id=jd_id,
            target_role=target_role,
            result=result,
        )

        flash("Job description comparison completed!", "success")
        return redirect(url_for("view_analysis", analysis_id=analysis_id))

    selected_resume_id = request.args.get("resume_id", "")
    return render_template(
        "compare.html",
        resumes=resumes,
        job_descriptions=job_descriptions,
        selected_resume_id=selected_resume_id,
    )


@app.route("/job-descriptions/<int:jd_id>/delete", methods=["POST"])
@login_required
def delete_jd(jd_id: int):
    """Delete a user-created job description (presets cannot be deleted)."""
    if not validate_csrf():
        flash("Invalid security token.", "danger")
        return redirect(url_for("compare"))

    user_id = session["user_id"]
    with db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(
            "DELETE FROM job_descriptions WHERE id = %s AND user_id = %s AND is_preset = 0",
            (jd_id, user_id),
        )
    flash("Saved job description removed.", "info")
    return redirect(url_for("compare"))


@app.route("/history")
@login_required
def history():
    """Display full searchable history of previous resume analyses."""
    user_id = session["user_id"]
    search = request.args.get("q", "").strip()
    min_score = request.args.get("min_score", "").strip()

    query = """
        SELECT a.id, a.resume_id, a.target_role, a.resume_score, a.ats_score,
               a.job_match_score, a.ai_source, a.analyzed_at,
               r.original_filename, r.file_type, r.file_size
        FROM analysis_results a
        JOIN resumes r ON a.resume_id = r.id
        WHERE a.user_id = %s
    """
    params = [user_id]

    if search:
        query += " AND (r.original_filename LIKE %s OR a.target_role LIKE %s)"
        like = f"%{search}%"
        params.extend([like, like])

    if min_score.isdigit():
        query += " AND a.resume_score >= %s"
        params.append(int(min_score))

    query += " ORDER BY a.analyzed_at DESC"

    with db_cursor(dictionary=True) as cursor:
        cursor.execute(query, tuple(params))
        analyses = cursor.fetchall()

    return render_template(
        "history.html",
        analyses=analyses,
        search=search,
        min_score=min_score,
    )


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------
@app.errorhandler(413)
def file_too_large(_err):
    flash("Uploaded file is too large. Maximum allowed size is 5 MB.", "danger")
    return redirect(url_for("upload"))


@app.errorhandler(404)
def page_not_found(_err):
    return render_template("base.html", error_code=404, error_message="The page you requested could not be found."), 404


@app.errorhandler(500)
def server_error(_err):
    return render_template("base.html", error_code=500, error_message="An unexpected server error occurred. Please check your MySQL connection and try again."), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)

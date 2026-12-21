# AI Resume Analyzer Web Application

A complete, modern, responsive **AI Resume Analyzer & ATS Compatibility Checker** built with **Flask**, **MySQL**, **Bootstrap 5**, **Chart.js**, **ReportLab**, and **Python NLP** (with optional Google Gemini AI integration).

---

## Project Folder Structure

```text
ai_resume_analyzer/
├── app.py                      # Main Flask server and all routes
├── config.py                   # App, upload, MySQL, and optional AI settings
├── database.sql                # MySQL schema + built-in sample job descriptions
├── requirements.txt            # Required Python packages
├── .env.example                # Environment variable template (copy to .env)
├── .gitignore                  # Files ignored by Git
├── run.bat                     # Quick Windows launcher script
├── README.md                   # This complete beginner setup guide
├── utils/
│   ├── __init__.py
│   ├── db.py                   # MySQL connection helper & relational skill linking
│   ├── text_extractor.py       # Secure PDF & DOCX text extraction + magic-byte check
│   ├── ai_analyzer.py          # NLP engine (scores, ATS, skills, edu/exp, JD match, tips)
│   └── pdf_report.py           # ReportLab downloadable PDF report generator
├── static/
│   ├── css/
│   │   └── style.css           # Modern blue, purple & white UI theme + animations
│   └── js/
│       └── main.js             # Circular score gauges, dropzone, password meter
├── templates/
│   ├── base.html               # Master layout (navbar, flash messages, footer)
│   ├── index.html              # Attractive home / landing page
│   ├── register.html           # Registration page
│   ├── login.html              # Login page
│   ├── dashboard.html          # KPI cards, trend chart, skills mix & recent scans
│   ├── upload.html             # Drag-and-drop resume upload + optional JD compare
│   ├── result.html             # Complete analysis report with circular gauges & charts
│   ├── compare.html            # Dedicated job description comparison page
│   └── history.html            # Searchable/filterable previous analyses history
└── uploads/                    # Secure uploaded resumes directory (.gitkeep)
```

---

## Step 1: Open the Project in VS Code

1. Unzip `ai_resume_analyzer.zip` to a folder like `C:\Projects\ai_resume_analyzer`.
2. Open **Visual Studio Code**.
3. Click **File → Open Folder...** and select `ai_resume_analyzer`.
4. Open the integrated terminal using **Terminal → New Terminal** (or `` Ctrl + ` ``).

> **Prerequisite:** Make sure **Python 3.10+** (with "Add Python to PATH" checked) and **MySQL** (XAMPP or MySQL Server) are installed.

---

## Step 2: Create a Virtual Environment & Install Packages

Run these commands inside the VS Code terminal:

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

*(On macOS/Linux use `source venv/bin/activate` instead.)*

---

## Step 3: Set Up the MySQL Database (`ai_resume_analyzer`)

### Option A: Using XAMPP / phpMyAdmin (Easiest for College Projects)
1. Open **XAMPP Control Panel** and start **Apache** and **MySQL**.
2. Open your browser and go to `http://localhost/phpmyadmin`.
3. Click **Import** in the top menu.
4. Click **Choose File** and select `database.sql` from this project folder.
5. Click **Import / Go** at the bottom.
6. Confirm the database **`ai_resume_analyzer`** appears with these tables:
   - `users`
   - `resumes`
   - `analysis_results`
   - `skills`
   - `job_descriptions`
   - `analysis_skills` (links `analysis_results` and `skills`)

### Option B: Using MySQL Command Line
```bash
mysql -u root -p < database.sql
```

---

## Step 4: Configure Your `.env` File

1. Copy `.env.example` and rename the copy to **`.env`**.
2. Open `.env` and update your MySQL details (XAMPP defaults usually have an empty password):

```env
SECRET_KEY=my-super-secret-college-project-key-2026

DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=ai_resume_analyzer

# Optional: Leave blank to use the built-in offline Python NLP engine
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.0-flash
```

*(If you set a MySQL password, enter it in `DB_PASSWORD=`.)*

---

## Step 5: Run the Application

In the VS Code terminal (with `(venv)` active):

```powershell
python app.py
```

Open your browser and visit:

```text
http://127.0.0.1:5000
```

You can also double-click **`run.bat`** on Windows after setup to launch the app easily.

---

## How to Use All Features

1. **Home Page:** Explore the live UI preview and features.
2. **Register & Login:** Create an account (password is securely hashed with PBKDF2-SHA256).
3. **Upload Resume:** Drag and drop any text-based **PDF** or **DOCX** file (max 5 MB).
4. **AI Analysis Report:** View circular score gauges (**Resume Score /100**, **ATS Score /100**, **Job Match %**), technical & soft skills, education & work experience analysis, matched vs missing keywords, and prioritized AI improvement suggestions.
5. **Job Description Matching:** Open **Job Match** to compare any uploaded resume against built-in templates (Full-Stack, Data Scientist, Backend Python, Frontend, Java) or save your own custom JDs.
6. **Download PDF Report:** Click **Download PDF Report** on any analysis to export a clean, formatted ReportLab PDF.
7. **History & Dashboard:** Search/filter past analyses, track trends with Chart.js graphs, delete old records, and **Logout** safely.

---

## Troubleshooting

- **MySQL Connection Error (`2003` / `1045`):** Make sure MySQL is running in XAMPP/Services and check `DB_HOST`, `DB_USER`, and `DB_PASSWORD` inside `.env`.
- **`Unknown database 'ai_resume_analyzer'`:** Re-import `database.sql` in phpMyAdmin.
- **Scanned PDF warning:** Image-only scanned PDFs do not contain selectable text. Upload a text-based PDF or DOCX resume.
- **`ModuleNotFoundError`:** Ensure your virtual environment is activated (`.\venv\Scripts\activate`) before running `pip install -r requirements.txt` and `python app.py`.
- **Optional Gemini AI:** Leave `GEMINI_API_KEY` blank to run 100% offline with the built-in Python NLP engine. Add a valid Google Gemini API key anytime to add extra LLM-generated coaching tips automatically.

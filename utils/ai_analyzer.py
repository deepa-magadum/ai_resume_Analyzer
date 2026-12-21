"""
AI & NLP Resume Analyzer Engine
--------------------------------
Provides:
  1. Technical & Soft Skills Extraction (normalized dictionary + alias matching)
  2. Education & Work Experience Section Analysis
  3. Resume Score (0-100) with transparent breakdown
  4. ATS Compatibility Score (0-100)
  5. Job Description Comparison & Match Percentage (TF-IDF Cosine + Skill Overlap)
  6. Missing Keywords Detection
  7. Actionable AI-powered Improvement Suggestions
     (100% offline NLP engine, plus optional Google Gemini API enhancement)
"""

from collections import Counter
import json
import math
import re
from urllib import request, error as url_error

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False


# ---------------------------------------------------------------------------
# Curated Skill Taxonomies (Canonical Display Name -> search aliases)
# ---------------------------------------------------------------------------
TECHNICAL_SKILLS = {
    # Programming Languages
    "Python": ["python", "py"],
    "Java": ["java", "core java"],
    "JavaScript": ["javascript", "js", "ecmascript", "es6"],
    "TypeScript": ["typescript"],
    "C": ["c programming", "c language"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "PHP": ["php"],
    "Go": ["golang"],
    "Rust": ["rust"],
    "Ruby": ["ruby"],
    "Swift": ["swift"],
    "Kotlin": ["kotlin"],
    "R": ["r programming", "r language", "rstudio"],
    "SQL": ["sql", "t-sql", "pl/sql"],
    "Bash / Shell": ["bash", "shell scripting"],
    # Web & Frameworks
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "Bootstrap": ["bootstrap", "bootstrap 5"],
    "Tailwind CSS": ["tailwind", "tailwind css"],
    "React": ["react", "reactjs", "react.js"],
    "Next.js": ["next.js", "nextjs"],
    "Vue.js": ["vue", "vuejs", "vue.js"],
    "Angular": ["angular", "angularjs"],
    "Node.js": ["node.js", "nodejs", "node js"],
    "Express.js": ["express", "express.js", "expressjs"],
    "Flask": ["flask"],
    "Django": ["django"],
    "FastAPI": ["fastapi"],
    "Spring Boot": ["spring boot", "springboot"],
    "Hibernate": ["hibernate"],
    "ASP.NET": [".net", "asp.net", "dotnet"],
    "Laravel": ["laravel"],
    "jQuery": ["jquery"],
    "GraphQL": ["graphql"],
    "REST API": ["rest api", "rest apis", "restful", "restful api"],
    # Databases
    "MySQL": ["mysql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MongoDB": ["mongodb", "mongo"],
    "SQLite": ["sqlite"],
    "Redis": ["redis"],
    "Oracle": ["oracle db", "oracle database"],
    "Firebase": ["firebase", "firestore"],
    "Elasticsearch": ["elasticsearch"],
    # Data Science & AI / ML
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "Computer Vision": ["computer vision", "opencv"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Keras": ["keras"],
    "Data Analysis": ["data analysis", "data analytics"],
    "Data Visualization": ["data visualization", "matplotlib", "seaborn", "plotly"],
    "Statistics": ["statistics", "statistical analysis"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["excel", "ms excel", "microsoft excel"],
    "Feature Engineering": ["feature engineering"],
    "Generative AI": ["generative ai", "genai", "llm", "llms", "langchain", "openai"],
    # Cloud, DevOps & Tools
    "Git": ["git", "github", "gitlab", "bitbucket"],
    "Docker": ["docker", "containerization"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services", "ec2", "s3", "lambda"],
    "Azure": ["azure", "microsoft azure"],
    "Google Cloud (GCP)": ["gcp", "google cloud"],
    "CI/CD": ["ci/cd", "cicd", "github actions", "jenkins"],
    "Linux": ["linux", "ubuntu", "unix"],
    "Nginx": ["nginx"],
    "Microservices": ["microservices", "microservice"],
    "Postman": ["postman"],
    "Figma": ["figma"],
    "Jira": ["jira"],
    # Core CS & Testing
    "Data Structures": ["data structures", "dsa"],
    "Algorithms": ["algorithms", "dsa"],
    "OOP": ["oop", "object-oriented", "object oriented"],
    "Unit Testing": ["unit testing", "pytest", "junit", "selenium", "jest"],
    "Maven / Gradle": ["maven", "gradle"],
    "Cybersecurity": ["cybersecurity", "owasp", "penetration testing", "api security"],
    "UI/UX": ["ui/ux", "ui ux", "wireframing", "prototyping"],
    "Responsive Design": ["responsive design", "responsive ui", "mobile-first"],
    "Agile / Scrum": ["agile", "scrum"],
    "Streamlit": ["streamlit"],
    "Flutter": ["flutter"],
    "React Native": ["react native"],
    "Android": ["android"],
    "Spark": ["apache spark", "pyspark"],
    "Hadoop": ["hadoop"],
}

SOFT_SKILLS = {
    "Communication": ["communication", "written communication", "verbal communication", "public speaking"],
    "Teamwork": ["teamwork", "team player", "collaboration", "collaborative", "cross-functional"],
    "Leadership": ["leadership", "team lead", "mentoring", "mentored", "led a team"],
    "Problem Solving": ["problem solving", "problem-solving", "troubleshooting", "debugging"],
    "Analytical Thinking": ["analytical", "analytical thinking", "critical thinking"],
    "Time Management": ["time management", "prioritization", "deadline", "multitasking"],
    "Adaptability": ["adaptability", "adaptable", "fast learner", "quick learner"],
    "Creativity": ["creativity", "creative", "innovative", "innovation"],
    "Attention to Detail": ["attention to detail", "detail-oriented", "detail oriented"],
    "Project Management": ["project management", "stakeholder"],
    "Decision Making": ["decision making", "decision-making"],
    "Presentation Skills": ["presentation", "presentations"],
    "Self-Motivated": ["self-motivated", "self starter", "proactive", "ownership"],
    "Customer Focus": ["customer focus", "client communication", "user-centric"],
    "Documentation": ["documentation", "technical writing"],
    "Negotiation": ["negotiation", "conflict resolution"],
}

ACTION_VERBS = {
    "developed", "built", "designed", "implemented", "created", "engineered",
    "architected", "deployed", "launched", "optimized", "improved", "reduced",
    "increased", "automated", "integrated", "led", "managed", "collaborated",
    "mentored", "analyzed", "achieved", "delivered", "streamlined", "migrated",
    "refactored", "maintained", "configured", "tested", "resolved", "published",
    "researched", "trained", "modeled", "visualized", "coordinated", "scaled",
    "spearheaded", "executed", "accelerated", "enhanced", "transformed",
}

DEGREE_PATTERNS = [
    (r"\bph\.?\s*d\.?\b|\bdoctorate\b", "Ph.D. / Doctorate"),
    (r"\bm\.?\s*tech\.?\b|\bmaster of technology\b", "M.Tech"),
    (r"\bm\.?\s*s\.?\b|\bm\.?\s*sc\.?\b|\bmaster of science\b", "M.S. / M.Sc"),
    (r"\bm\.?\s*c\.?\s*a\.?\b|\bmaster of computer applications\b", "MCA"),
    (r"\bm\.?\s*b\.?\s*a\.?\b|\bmaster of business administration\b", "MBA"),
    (r"\bb\.?\s*tech\.?\b|\bbachelor of technology\b", "B.Tech"),
    (r"\bb\.?\s*e\.?\b|\bbachelor of engineering\b", "B.E."),
    (r"\bb\.?\s*sc\.?\b|\bb\.?\s*s\.?\b|\bbachelor of science\b", "B.Sc / B.S."),
    (r"\bb\.?\s*c\.?\s*a\.?\b|\bbachelor of computer applications\b", "BCA"),
    (r"\bb\.?\s*com\.?\b|\bbachelor of commerce\b", "B.Com"),
    (r"\bb\.?\s*a\.?\b|\bbachelor of arts\b", "B.A."),
    (r"\bdiploma\b", "Diploma"),
    (r"\bhigh school\b|\bhsc\b|\bssc\b|\b12th\b|\b10th\b", "High School / Secondary"),
]

SECTION_HEADERS = {
    "summary": ["summary", "objective", "profile", "about me", "career objective", "professional summary"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "technologies", "tech stack"],
    "experience": ["experience", "work experience", "employment", "internship", "internships", "work history", "professional experience"],
    "education": ["education", "academic background", "academics", "qualifications", "academic qualifications"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "training", "achievements", "awards"],
}

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "for", "of", "to",
    "in", "on", "at", "by", "with", "from", "as", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "shall", "should", "can", "could", "may", "might", "must", "this", "that",
    "these", "those", "it", "its", "we", "our", "you", "your", "they", "their",
    "who", "whom", "which", "what", "when", "where", "why", "how", "all", "any",
    "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not",
    "only", "own", "same", "so", "than", "too", "very", "also", "into", "about",
    "over", "under", "again", "through", "during", "before", "after", "above",
    "below", "up", "down", "out", "off", "seeking", "looking", "candidate", "role",
    "strong", "good", "well", "years", "year", "experience", "experienced", "ability",
    "skills", "skill", "knowledge", "using", "work", "working", "team", "required",
    "plus", "preferred", "responsibilities", "requirements", "must", "including",
    "hands", "solid", "excellent", "proficient", "familiar", "understanding",
    "demonstrate", "company", "position", "job", "developer", "engineer", "resume",
    "etc", "like", "build", "building", "help", "make", "new", "high", "use",
}

DEFAULT_CORE_KEYWORDS = [
    "python", "sql", "git", "rest api", "html", "css", "javascript",
    "problem solving", "communication", "teamwork", "testing", "agile",
    "data structures", "database", "cloud",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _alias_in_text(alias: str, text_lower: str) -> bool:
    """Match skill alias safely with token boundaries, supporting C++, C#, .NET, etc."""
    escaped = re.escape(alias.lower())
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return re.search(pattern, text_lower) is not None


def extract_skills(text: str):
    """Extract sorted, deduplicated technical and soft skills from text."""
    text_lower = text.lower()
    tech_found = []
    soft_found = []

    for canonical, aliases in TECHNICAL_SKILLS.items():
        if any(_alias_in_text(alias, text_lower) for alias in aliases):
            tech_found.append(canonical)

    for canonical, aliases in SOFT_SKILLS.items():
        if any(_alias_in_text(alias, text_lower) for alias in aliases):
            soft_found.append(canonical)

    return sorted(tech_found), sorted(soft_found)


def detect_contact_info(text: str) -> dict:
    """Check presence of email, phone, LinkedIn, and GitHub/Portfolio links."""
    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    phone_match = re.search(r"(\+?\d[\d\s().-]{7,15}\d)", text)
    has_linkedin = bool(re.search(r"linkedin\.com/in/|linkedin", text, re.IGNORECASE))
    has_github = bool(re.search(r"github\.com/|github|gitlab\.com/|portfolio", text, re.IGNORECASE))

    found_count = sum(
        bool(x) for x in [email_match, phone_match, has_linkedin, has_github]
    )
    return {
        "has_email": bool(email_match),
        "email": email_match.group(0) if email_match else "",
        "has_phone": bool(phone_match),
        "has_linkedin": has_linkedin,
        "has_github": has_github,
        "found_count": found_count,
    }


def detect_sections(text: str) -> dict:
    """Detect presence of standard ATS resume sections."""
    lines = [line.strip().lower() for line in text.split("\n") if line.strip()]
    detected = {}
    for section_name, headers in SECTION_HEADERS.items():
        found = False
        for line in lines:
            clean_line = re.sub(r"[^a-z\s/]", "", line).strip()
            if clean_line in headers:
                found = True
                break
            # Allow short heading lines containing the header label
            if len(clean_line.split()) <= 4:
                for header in headers:
                    if clean_line.startswith(header):
                        found = True
                        break
            if found:
                break
        detected[section_name] = found
    return detected


def analyze_education(text: str, sections: dict) -> dict:
    """Extract degree details, GPA/CGPA/Percentage, and graduation years."""
    degrees = []
    for pattern, label in DEGREE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            if label not in degrees:
                degrees.append(label)

    # GPA / CGPA / Percentage detection
    gpa_match = re.search(
        r"\b(?:cgpa|gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?(?:\s*/\s*(?:4|5|10)(?:\.0)?)?)",
        text,
        re.IGNORECASE,
    )
    pct_match = re.search(r"\b(\d{2}(?:\.\d{1,2})?\s*%)\s*(?:aggregate|marks|score|in\b)?", text, re.IGNORECASE)

    # Years likely to be academic graduation years
    years = sorted(set(re.findall(r"\b(20\d{2}|199\d)\b", text)))
    inst_keywords = re.findall(
        r"\b([^\n]{3,60}?(?:university|institute|college|school|academy|polytechnic)[^\n]{0,30})",
        text,
        re.IGNORECASE,
    )
    institutions = []
    for inst in inst_keywords:
        cleaned = " ".join(inst.split()).strip(" ,|-•:")
        if cleaned and cleaned not in institutions and len(cleaned) <= 85:
            institutions.append(cleaned)
        if len(institutions) >= 3:
            break

    has_section = sections.get("education", False) or bool(degrees)
    score = 0
    if has_section:
        score += 4
    if degrees:
        score += 3
    if gpa_match or pct_match:
        score += 2
    if institutions or years:
        score += 1

    return {
        "has_section": has_section,
        "degrees": degrees,
        "institutions": institutions,
        "gpa_or_score": gpa_match.group(1).strip() if gpa_match else (pct_match.group(1).strip() if pct_match else "Not specified"),
        "years_found": years[-4:] if years else [],
        "section_score": min(score, 10),
        "status": "Strong" if score >= 8 else ("Good" if score >= 5 else "Needs Improvement"),
    }


def analyze_experience(text: str, sections: dict) -> dict:
    """Analyze work experience, internships, projects, action verbs & quantified impact."""
    words = re.findall(r"[a-zA-Z]+", text.lower())
    word_set = set(words)

    matched_verbs = sorted(word_set & ACTION_VERBS)
    quantified_matches = re.findall(
        r"\b\d+(?:\.\d+)?\s*(?:%|\+|x|k|m|million|billion|users|clients|projects|hours|days|months|years|ms|seconds)\b|\$\s*\d[\d,\.]*",
        text,
        re.IGNORECASE,
    )

    # Estimate years of experience mentioned explicitly (e.g., "3+ years")
    exp_years_matches = [
        int(m) for m in re.findall(r"\b(\d{1,2})\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience\b", text, re.IGNORECASE)
    ]
    estimated_years = max(exp_years_matches) if exp_years_matches else 0
    if estimated_years == 0:
        # Infer span from year ranges like 2021 - 2024
        ranges = re.findall(r"\b(20\d{2})\s*[-–—to]+\s*(20\d{2}|present|current)\b", text, re.IGNORECASE)
        if ranges:
            total = 0
            for start, end in ranges:
                s = int(start)
                e = 2026 if end.lower() in {"present", "current"} else int(end)
                if 0 < e - s <= 25:
                    total += e - s
            estimated_years = min(total, 20)

    has_internship = bool(re.search(r"\bintern(ship)?\b", text, re.IGNORECASE))
    has_projects = sections.get("projects", False) or bool(re.search(r"\bprojects?\b", text, re.IGNORECASE))
    has_experience = sections.get("experience", False) or estimated_years > 0 or has_internship

    # Level classification
    if estimated_years >= 5:
        level = "Senior / Experienced"
    elif estimated_years >= 2:
        level = "Mid-Level"
    elif estimated_years >= 1 or has_internship:
        level = "Junior / Intern"
    else:
        level = "Fresher / Entry-Level"

    bullet_count = len(re.findall(r"(?:^|\n)\s*(?:[•\-\*▪◦]|\d+\.)\s+", text))

    return {
        "has_section": has_experience,
        "has_internship": has_internship,
        "has_projects": has_projects,
        "estimated_years": estimated_years,
        "level": level,
        "action_verbs_count": len(matched_verbs),
        "sample_action_verbs": matched_verbs[:10],
        "quantified_metrics_count": len(quantified_matches),
        "sample_metrics": [m.strip() for m in quantified_matches[:6]],
        "bullet_count": bullet_count,
        "status": (
            "Strong"
            if (has_experience or has_projects) and len(matched_verbs) >= 5 and len(quantified_matches) >= 2
            else ("Good" if (has_experience or has_projects) and len(matched_verbs) >= 3 else "Needs Improvement")
        ),
    }


def _tokenize_keywords(text: str) -> list:
    """Extract meaningful lowercase tokens excluding stopwords."""
    raw = re.findall(r"[a-zA-Z][a-zA-Z0-9\+\#\.]{1,}", text.lower())
    return [tok.strip(".") for tok in raw if tok.strip(".") not in STOPWORDS and len(tok.strip(".")) >= 2]


def _cosine_similarity_fallback(text_a: str, text_b: str) -> float:
    """Pure-Python cosine similarity fallback if scikit-learn is unavailable."""
    cnt_a = Counter(_tokenize_keywords(text_a))
    cnt_b = Counter(_tokenize_keywords(text_b))
    common = set(cnt_a) & set(cnt_b)
    if not common:
        return 0.0
    dot = sum(cnt_a[w] * cnt_b[w] for w in common)
    mag_a = math.sqrt(sum(v * v for v in cnt_a.values()))
    mag_b = math.sqrt(sum(v * v for v in cnt_b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def compute_text_similarity(resume_text: str, jd_text: str) -> float:
    """Calculate TF-IDF cosine similarity percentage (0-100) between resume and JD."""
    if not jd_text or not jd_text.strip():
        return 0.0
    if HAS_SKLEARN:
        try:
            vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=600)
            matrix = vectorizer.fit_transform([resume_text, jd_text])
            sim = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
            return round(max(0.0, min(sim * 100, 100.0)), 1)
        except Exception:
            pass
    return round(max(0.0, min(_cosine_similarity_fallback(resume_text, jd_text) * 100, 100.0)), 1)


def compare_with_job_description(
    resume_text: str,
    resume_tech: list,
    resume_soft: list,
    jd_text: str,
    explicit_keywords: str = "",
) -> dict:
    """
    Compare resume with a Job Description (or fallback industry keywords).
    Returns job_match_score (0-100), matched_keywords, missing_keywords, tfidf_score.
    """
    resume_skills_lower = {s.lower() for s in (resume_tech + resume_soft)}
    resume_text_lower = resume_text.lower()

    if not jd_text or not jd_text.strip():
        # Evaluate against core industry keywords for general resume check
        matched = [kw for kw in DEFAULT_CORE_KEYWORDS if _alias_in_text(kw, resume_text_lower)]
        missing = [kw for kw in DEFAULT_CORE_KEYWORDS if kw not in matched]
        ratio = len(matched) / max(len(DEFAULT_CORE_KEYWORDS), 1)
        return {
            "has_jd": False,
            "job_match_score": round(min(100, ratio * 100)),
            "tfidf_similarity": 0.0,
            "matched_keywords": sorted(matched),
            "missing_keywords": sorted(missing),
        }

    jd_tech, jd_soft = extract_skills(jd_text)
    target_skills = list(dict.fromkeys([s.lower() for s in (jd_tech + jd_soft)]))

    # Incorporate explicit comma-separated keywords if provided
    extra_keywords = [
        k.strip().lower()
        for k in (explicit_keywords or "").split(",")
        if k.strip() and len(k.strip()) >= 2
    ]

    # Top frequent JD domain terms (fallback when JD lists non-catalog words)
    jd_token_counts = Counter(_tokenize_keywords(jd_text))
    frequent_terms = [word for word, count in jd_token_counts.most_common(20) if count >= 1]

    # Combine unique keyword pool capped cleanly for readability
    keyword_pool = []
    for kw in target_skills + extra_keywords:
        if kw not in keyword_pool:
            keyword_pool.append(kw)

    if len(keyword_pool) < 8:
        for kw in frequent_terms:
            if kw not in keyword_pool:
                keyword_pool.append(kw)
            if len(keyword_pool) >= 18:
                break

    matched = []
    missing = []
    for kw in keyword_pool:
        if kw in resume_skills_lower or _alias_in_text(kw, resume_text_lower):
            matched.append(kw)
        else:
            missing.append(kw)

    tfidf_sim = compute_text_similarity(resume_text, jd_text)

    # Calculate weighted match score
    if target_skills:
        skill_overlap = sum(
            1 for s in target_skills if s in resume_skills_lower or _alias_in_text(s, resume_text_lower)
        ) / len(target_skills)
    else:
        skill_overlap = len(matched) / max(len(keyword_pool), 1)

    kw_overlap = len(matched) / max(len(keyword_pool), 1)

    # Boost TF-IDF softly since raw cosine between short JD and full resume typically peaks around 0.55-0.75
    normalized_tfidf = min(1.0, (tfidf_sim / 65.0))
    raw_score = (skill_overlap * 0.55 + kw_overlap * 0.25 + normalized_tfidf * 0.20) * 100
    match_score = int(round(max(0, min(100, raw_score))))

    return {
        "has_jd": True,
        "job_match_score": match_score,
        "tfidf_similarity": tfidf_sim,
        "matched_keywords": sorted(matched),
        "missing_keywords": sorted(missing)[:25],
    }


def _generate_nlp_suggestions(
    contact: dict,
    sections: dict,
    word_count: int,
    tech_skills: list,
    soft_skills: list,
    education: dict,
    experience: dict,
    jd_result: dict,
    file_type: str,
) -> list:
    """Generate prioritized, actionable improvement suggestions based on real resume gaps."""
    tips = []

    def add(priority, category, title, detail):
        tips.append({
            "priority": priority,
            "category": category,
            "title": title,
            "detail": detail,
        })

    # Contact info checks
    if not contact["has_email"]:
        add("High", "Contact Info", "Add a professional email address",
            "Recruiters and ATS parsers rely on an email address at the top of your resume.")
    if not contact["has_phone"]:
        add("High", "Contact Info", "Include your phone number",
            "Add an active contact number so hiring teams can reach you easily.")
    if not contact["has_linkedin"]:
        add("Medium", "Contact Info", "Add your LinkedIn profile URL",
            "Including a customized LinkedIn URL improves recruiter trust and ATS completeness.")
    if not contact["has_github"]:
        add("Low", "Contact Info", "Link your GitHub or portfolio",
            "For tech roles, linking live projects or repositories helps validate your practical skills.")

    # Section checks
    if not sections.get("summary"):
        add("Medium", "Structure", "Add a concise Professional Summary",
            "Include a 2-3 line summary highlighting your target role, key skills, and strongest achievement.")
    if not sections.get("skills"):
        add("High", "ATS", "Create a dedicated Skills section",
            "Use a clear heading like 'Technical Skills' so ATS parsers can index your abilities accurately.")
    if not experience["has_section"] and not experience["has_projects"]:
        add("High", "Experience", "Add Experience, Internships, or Academic Projects",
            "Include practical experience or 2-3 detailed projects showing problem statement, tech stack, and results.")
    if not sections.get("certifications"):
        add("Low", "Completeness", "List relevant Certifications or Achievements",
            "Adding certifications (AWS, Python, SQL, Coursera, hackathons) strengthens fresher and mid-level resumes.")

    # Skills checks
    if len(tech_skills) < 5:
        add("High", "Skills", "Expand your technical skill keywords",
            f"Only {len(tech_skills)} technical skill(s) were detected. Add specific languages, frameworks, databases, and tools you have used.")
    if len(soft_skills) < 2:
        add("Medium", "Skills", "Highlight key soft skills in context",
            "Weave skills like communication, teamwork, leadership, and problem solving into your bullet points.")

    # Impact & wording checks
    if experience["action_verbs_count"] < 5:
        add("Medium", "Experience", "Start bullet points with strong action verbs",
            "Use words like 'Developed', 'Implemented', 'Optimized', 'Automated', or 'Designed' instead of passive phrases.")
    if experience["quantified_metrics_count"] < 2:
        add("High", "Impact", "Quantify your achievements with numbers",
            "Add measurable results (e.g., 'Reduced load time by 35%', 'Served 500+ users', 'Automated 10 hours/week').")

    # Education check
    if not education["has_section"]:
        add("High", "Education", "Include a clear Education section",
            "List your degree, institution name, graduation year, and GPA/percentage (if strong).")
    elif education["gpa_or_score"] == "Not specified":
        add("Low", "Education", "Consider adding GPA / CGPA / percentage",
            "If you are a student or recent graduate with a strong score, displaying it boosts credibility.")

    # Length & format checks
    if word_count < 220:
        add("High", "Content Depth", "Expand your resume content",
            f"Your resume has about {word_count} words, which looks brief. Aim for 350-750 words for a rich one-page resume.")
    elif word_count > 1100:
        add("Medium", "Formatting", "Trim unnecessary length",
            f"Your resume has roughly {word_count} words. Condense older or less relevant points so recruiters can scan it in 10 seconds.")

    if file_type.lower() == "docx":
        add("Low", "ATS", "Export a clean PDF version for applications",
            "PDF preserves layout across devices, though keeping both DOCX and PDF versions ready is great practice.")

    # Missing keywords check
    missing = jd_result.get("missing_keywords", [])
    if missing:
        sample = ", ".join(missing[:6])
        priority = "High" if jd_result.get("has_jd") and jd_result.get("job_match_score", 0) < 65 else "Medium"
        add(
            priority,
            "Job Match",
            "Incorporate missing target keywords",
            f"Consider genuinely adding these missing keywords where applicable: {sample}.",
        )

    # Sort by priority High -> Medium -> Low
    order = {"High": 0, "Medium": 1, "Low": 2}
    tips.sort(key=lambda item: order.get(item["priority"], 3))
    return tips[:10]


def _call_gemini_suggestions(resume_text: str, jd_text: str, api_key: str, model: str):
    """
    Optional enhancement: call Google Gemini REST API using stdlib urllib.
    Returns list of suggestion dicts on success, or None if unavailable.
    """
    if not api_key:
        return None

    prompt = (
        "You are an expert technical recruiter and ATS coach. "
        "Review the resume below"
        + (f" against this job description:\n{jd_text[:1500]}\n" if jd_text else ". ")
        + "Return ONLY a valid JSON array of 4 concise objects, each with keys "
        '"priority" ("High", "Medium", or "Low"), '
        '"category" (short label), '
        '"title" (max 9 words), and '
        '"detail" (max 28 words).\n\n'
        f"RESUME:\n{resume_text[:3000]}"
    )

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 600},
    }).encode("utf-8")

    req = request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=12) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = (
            body.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        # Strip optional markdown code fences
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
        parsed = json.loads(text)
        if isinstance(parsed, list):
            cleaned = []
            for item in parsed[:4]:
                if isinstance(item, dict) and item.get("title") and item.get("detail"):
                    cleaned.append({
                        "priority": item.get("priority", "Medium") if item.get("priority") in {"High", "Medium", "Low"} else "Medium",
                        "category": str(item.get("category", "AI Coach"))[:30],
                        "title": str(item["title"])[:100],
                        "detail": str(item["detail"])[:260],
                    })
            return cleaned or None
    except (url_error.URLError, ValueError, KeyError, TimeoutError, OSError):
        return None
    return None


# ---------------------------------------------------------------------------
# Main Entry Point
# ---------------------------------------------------------------------------
def analyze_resume(
    resume_text: str,
    jd_text: str = "",
    explicit_keywords: str = "",
    file_type: str = "pdf",
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.0-flash",
) -> dict:
    """Run full AI/NLP analysis pipeline and return structured JSON-ready dict."""
    words = resume_text.split()
    word_count = len(words)

    contact = detect_contact_info(resume_text)
    sections = detect_sections(resume_text)
    tech_skills, soft_skills = extract_skills(resume_text)
    education = analyze_education(resume_text, sections)
    experience = analyze_experience(resume_text, sections)
    jd_result = compare_with_job_description(
        resume_text, tech_skills, soft_skills, jd_text, explicit_keywords
    )

    # --- 1. Resume Score (0-100) ---
    content_sections_score = min(25, sum(
        [
            5 if sections.get("summary") else 0,
            6 if sections.get("skills") else 0,
            6 if sections.get("experience") or sections.get("projects") else 0,
            5 if sections.get("education") else 0,
            3 if sections.get("certifications") else 0,
        ]
    ))

    skills_score = min(25, len(tech_skills) * 2 + min(len(soft_skills), 5) * 1.5)
    skills_score = int(round(skills_score))

    exp_score = min(
        25,
        (8 if experience["has_section"] else (5 if experience["has_projects"] else 0))
        + min(experience["action_verbs_count"], 8)
        + min(experience["quantified_metrics_count"] * 2, 6)
        + (3 if experience["has_internship"] or experience["estimated_years"] >= 1 else 0),
    )

    contact_fmt_score = min(
        15,
        contact["found_count"] * 3
        + (3 if 250 <= word_count <= 950 else (1 if word_count >= 150 else 0)),
    )

    edu_score = education["section_score"]  # max 10

    resume_score = int(
        max(0, min(100, content_sections_score + skills_score + exp_score + contact_fmt_score + edu_score))
    )

    # --- 2. ATS Compatibility Score (0-100) ---
    std_headings_count = sum(
        1 for key in ["skills", "experience", "education", "projects", "summary"] if sections.get(key)
    )
    ats_contact = min(20, contact["found_count"] * 5)
    ats_headings = min(25, std_headings_count * 5)
    ats_length = 15 if 250 <= word_count <= 950 else (10 if 180 <= word_count <= 1200 else 5)
    ats_bullets = min(15, 5 + experience["bullet_count"] * 2 if experience["bullet_count"] else 4)
    ats_keywords = min(
        15,
        int(round((jd_result["job_match_score"] / 100.0) * 15))
        if jd_result["has_jd"]
        else min(15, len(tech_skills) + len(soft_skills)),
    )
    weird_chars = len(re.findall(r"[^\x00-\x7F•–—’‘“”·▪◦]", resume_text))
    ats_clean = 10 if weird_chars < 15 else (6 if weird_chars < 40 else 3)

    ats_score = int(
        max(0, min(100, ats_contact + ats_headings + ats_length + ats_bullets + ats_keywords + ats_clean))
    )

    # --- 3. Suggestions (NLP + optional Gemini LLM) ---
    suggestions = _generate_nlp_suggestions(
        contact=contact,
        sections=sections,
        word_count=word_count,
        tech_skills=tech_skills,
        soft_skills=soft_skills,
        education=education,
        experience=experience,
        jd_result=jd_result,
        file_type=file_type,
    )
    ai_source = "NLP Engine"

    if gemini_api_key:
        llm_tips = _call_gemini_suggestions(resume_text, jd_text, gemini_api_key, gemini_model)
        if llm_tips:
            ai_source = "NLP + Gemini AI"
            existing_titles = {t["title"].lower() for t in suggestions}
            for tip in llm_tips:
                if tip["title"].lower() not in existing_titles:
                    suggestions.insert(0, tip)
            suggestions = suggestions[:12]

    score_breakdown = {
        "word_count": word_count,
        "resume_components": {
            "Sections & Structure": {"score": content_sections_score, "max": 25},
            "Skills Strength": {"score": skills_score, "max": 25},
            "Experience & Impact": {"score": exp_score, "max": 25},
            "Contact & Formatting": {"score": contact_fmt_score, "max": 15},
            "Education": {"score": edu_score, "max": 10},
        },
        "ats_components": {
            "Contact Parseability": {"score": ats_contact, "max": 20},
            "Standard Headings": {"score": ats_headings, "max": 25},
            "Optimal Length": {"score": ats_length, "max": 15},
            "Bullet Structure": {"score": ats_bullets, "max": 15},
            "Keyword Density": {"score": ats_keywords, "max": 15},
            "Clean Formatting": {"score": ats_clean, "max": 10},
        },
        "contact_info": contact,
        "sections_detected": sections,
        "tfidf_similarity": jd_result["tfidf_similarity"],
        "has_jd": jd_result["has_jd"],
    }

    return {
        "resume_score": resume_score,
        "ats_score": ats_score,
        "job_match_score": jd_result["job_match_score"],
        "technical_skills": tech_skills,
        "soft_skills": soft_skills,
        "education_summary": education,
        "experience_summary": experience,
        "matched_keywords": jd_result["matched_keywords"],
        "missing_keywords": jd_result["missing_keywords"],
        "suggestions": suggestions,
        "score_breakdown": score_breakdown,
        "ai_source": ai_source,
    }

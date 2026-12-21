-- ============================================================================
-- AI Resume Analyzer - MySQL Database Schema
-- Database: ai_resume_analyzer
-- Compatible with MySQL 5.7+, MySQL 8.0+, and XAMPP MariaDB 10.4+
-- ============================================================================

CREATE DATABASE IF NOT EXISTS ai_resume_analyzer
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ai_resume_analyzer;

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(180) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Job Descriptions Table (supports both built-in presets & user-saved JDs)
CREATE TABLE IF NOT EXISTS job_descriptions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    title VARCHAR(160) NOT NULL,
    company VARCHAR(160) DEFAULT 'General',
    description_text MEDIUMTEXT NOT NULL,
    required_keywords TEXT NULL,
    is_preset TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_jd_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Resumes Table
CREATE TABLE IF NOT EXISTS resumes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(16) NOT NULL,
    file_size INT NOT NULL,
    extracted_text LONGTEXT NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_resume_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Skills Master Table
CREATE TABLE IF NOT EXISTS skills (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    category ENUM('technical', 'soft') NOT NULL,
    subcategory VARCHAR(80) DEFAULT 'General'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Analysis Results Table
CREATE TABLE IF NOT EXISTS analysis_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    resume_id INT NOT NULL,
    user_id INT NOT NULL,
    job_description_id INT NULL,
    target_role VARCHAR(160) DEFAULT 'General Software Role',
    resume_score INT NOT NULL DEFAULT 0,
    ats_score INT NOT NULL DEFAULT 0,
    job_match_score INT NOT NULL DEFAULT 0,
    technical_skills TEXT NULL,
    soft_skills TEXT NULL,
    education_summary MEDIUMTEXT NULL,
    experience_summary MEDIUMTEXT NULL,
    matched_keywords TEXT NULL,
    missing_keywords TEXT NULL,
    suggestions MEDIUMTEXT NULL,
    score_breakdown TEXT NULL,
    ai_source VARCHAR(40) DEFAULT 'NLP Engine',
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_analysis_resume FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE,
    CONSTRAINT fk_analysis_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_analysis_jd FOREIGN KEY (job_description_id) REFERENCES job_descriptions(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Relational Junction Table: Analysis <-> Skills
CREATE TABLE IF NOT EXISTS analysis_skills (
    id INT AUTO_INCREMENT PRIMARY KEY,
    analysis_id INT NOT NULL,
    skill_id INT NOT NULL,
    UNIQUE KEY uniq_analysis_skill (analysis_id, skill_id),
    CONSTRAINT fk_as_analysis FOREIGN KEY (analysis_id) REFERENCES analysis_results(id) ON DELETE CASCADE,
    CONSTRAINT fk_as_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Useful Indexes
CREATE INDEX idx_resumes_user ON resumes(user_id);
CREATE INDEX idx_analysis_user ON analysis_results(user_id);
CREATE INDEX idx_analysis_date ON analysis_results(analyzed_at);
CREATE INDEX idx_jd_user ON job_descriptions(user_id);

-- ============================================================================
-- Seed Data: Built-in Sample Job Descriptions (Presets)
-- ============================================================================
INSERT INTO job_descriptions (user_id, title, company, description_text, required_keywords, is_preset)
SELECT * FROM (
    SELECT NULL AS user_id,
           'Full-Stack Web Developer' AS title,
           'Sample Template' AS company,
           'We are looking for a Full-Stack Web Developer skilled in Python, Flask or Django, JavaScript, HTML5, CSS3, Bootstrap, and React. Experience with REST APIs, MySQL or PostgreSQL, Git, Docker, authentication, responsive UI design, unit testing, and agile teamwork is required. Strong problem solving, communication, and collaboration skills are essential.' AS description_text,
           'python, flask, django, javascript, html, css, bootstrap, react, rest api, mysql, postgresql, git, docker, testing, agile, communication, problem solving' AS required_keywords,
           1 AS is_preset
) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM job_descriptions WHERE title = 'Full-Stack Web Developer' AND is_preset = 1);

INSERT INTO job_descriptions (user_id, title, company, description_text, required_keywords, is_preset)
SELECT * FROM (
    SELECT NULL,
           'Data Scientist / AI Engineer',
           'Sample Template',
           'Seeking a Data Scientist / AI Engineer experienced with Python, Machine Learning, Deep Learning, NLP, Pandas, NumPy, Scikit-learn, TensorFlow or PyTorch, SQL, data visualization (Matplotlib, Power BI, Tableau), statistics, feature engineering, and model deployment. Strong analytical thinking, communication, and teamwork skills.' ,
           'python, machine learning, deep learning, nlp, pandas, numpy, scikit-learn, tensorflow, pytorch, sql, data visualization, statistics, tableau, power bi, analytical' ,
           1
) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM job_descriptions WHERE title = 'Data Scientist / AI Engineer' AND is_preset = 1);

INSERT INTO job_descriptions (user_id, title, company, description_text, required_keywords, is_preset)
SELECT * FROM (
    SELECT NULL,
           'Python Backend Developer',
           'Sample Template',
           'Hiring a Python Backend Developer proficient in Flask, FastAPI, Django, REST APIs, SQL, MySQL, PostgreSQL, Redis, Linux, Git, Docker, CI/CD, API security, and microservices. Knowledge of AWS or Azure cloud platforms and automated testing with pytest is a strong plus. Must demonstrate problem solving and clear documentation.' ,
           'python, flask, fastapi, django, rest api, sql, mysql, postgresql, redis, linux, git, docker, ci/cd, aws, pytest, microservices, problem solving' ,
           1
) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM job_descriptions WHERE title = 'Python Backend Developer' AND is_preset = 1);

INSERT INTO job_descriptions (user_id, title, company, description_text, required_keywords, is_preset)
SELECT * FROM (
    SELECT NULL,
           'Frontend Developer',
           'Sample Template',
           'Looking for a Frontend Developer with strong HTML5, CSS3, JavaScript, TypeScript, React or Vue.js, Bootstrap or Tailwind CSS, responsive design, REST API integration, UI/UX principles, Git, Figma, and cross-browser optimization. Excellent attention to detail, creativity, and communication skills.' ,
           'html, css, javascript, typescript, react, vue, bootstrap, tailwind, responsive design, rest api, ui/ux, git, figma, communication, creativity' ,
           1
) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM job_descriptions WHERE title = 'Frontend Developer' AND is_preset = 1);

INSERT INTO job_descriptions (user_id, title, company, description_text, required_keywords, is_preset)
SELECT * FROM (
    SELECT NULL,
           'Java Software Engineer',
           'Sample Template',
           'Seeking a Java Software Engineer with solid experience in Core Java, Spring Boot, Hibernate, REST APIs, SQL, MySQL, Maven or Gradle, Git, JUnit testing, Microservices, OOP, Data Structures & Algorithms, and Agile Scrum methodology. Strong teamwork, leadership, and problem-solving skills.' ,
           'java, spring boot, hibernate, rest api, sql, mysql, maven, git, junit, microservices, oop, data structures, algorithms, agile, teamwork, problem solving' ,
           1
) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM job_descriptions WHERE title = 'Java Software Engineer' AND is_preset = 1);

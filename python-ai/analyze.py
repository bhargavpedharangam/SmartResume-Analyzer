import sys
import json
import os
import re
import subprocess
from PyPDF2 import PdfReader
from docx import Document

# ----------------------------
# 1) TEXT EXTRACTION
# ----------------------------
def read_pdf(file_path):
    text = ""
    reader = PdfReader(file_path)
    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"
    return text

def read_docx(file_path):
    doc = Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs])

def extract_text(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return read_pdf(file_path)
    if ext == ".docx":
        return read_docx(file_path)
    return ""

# ----------------------------
# 2) RESUME VALIDATION
# ----------------------------
def looks_like_resume(text):
    t = text.lower()
    keywords = ["education","skills","projects","experience","internship","objective","summary","certification","achievements"]
    count = sum(1 for k in keywords if k in t)
    return count >= 2

# ----------------------------
# 3) HELPERS
# ----------------------------
def has_email(text):
    return re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text) is not None

def has_phone(text):
    compact = text.replace(" ", "").replace("-", "")
    return re.search(r"(\+91)?\d{10}", compact) is not None

def has_links(text):
    t = text.lower()
    return ("linkedin.com" in t) or ("github.com" in t) or ("http://" in t) or ("https://" in t) or ("portfolio" in t)

def has_bullets(text):
    return ("•" in text) or ("\n-" in text) or ("\n*" in text)

def section_present(text, words):
    t = text.lower()
    return any(w in t for w in words)

def projects_count(text):
    return text.lower().count("project")

def skills_count(text):
    t = text.lower()
    skill_words = [
        "java","python","c","c++","sql","mysql","mongodb","html","css","javascript","react","node",
        "spring","django","flask","aws","docker","kubernetes","excel","power bi","tableau",
        "machine learning","data science","git","github"
    ]
    found = set([s for s in skill_words if s in t])
    return len(found)

def has_numbers_impact(text):
    return re.search(r"(\d+\s?%|\d+\+|\d+\s?(users|user|months|month|years|year|weeks|week))", text.lower()) is not None

# ----------------------------
# 4) WEAKNESS DETECTION
# ----------------------------
def detect_weaknesses(text):
    weaknesses = []
    tips = []

    if not has_email(text):
        weaknesses.append("Email not found")
        tips.append("Add a professional email in the header")
    if not has_phone(text):
        weaknesses.append("Phone number not found")
        tips.append("Add a valid phone number in the header")

    if not section_present(text, ["education","academic","qualification"]):
        weaknesses.append("Education section missing")
        tips.append("Add Education with degree, college, year, CGPA")
    if not section_present(text, ["skills","technical skills","core skills"]):
        weaknesses.append("Skills section missing")
        tips.append("Add a Skills section with relevant tools/technologies")
    if not section_present(text, ["projects","project"]):
        weaknesses.append("Projects section missing")
        tips.append("Add 2 projects with tech stack + your contribution")
    if not section_present(text, ["experience","internship","work experience"]):
        weaknesses.append("Experience/Internship not mentioned")
        tips.append("If no internship, add stronger projects + certifications")

    words = len(text.split())
    if words < 200:
        weaknesses.append("Resume is too short")
        tips.append("Add more details in projects, skills, achievements")
    if words > 1800:
        weaknesses.append("Resume is too long")
        tips.append("Keep it 1–2 pages, remove unnecessary details")

    if not has_bullets(text):
        weaknesses.append("No bullet points found")
        tips.append("Use bullet points for projects and experience")

    if not has_links(text):
        weaknesses.append("No LinkedIn/GitHub/portfolio link found")
        tips.append("Add LinkedIn + GitHub/portfolio links")

    sc = skills_count(text)
    pc = projects_count(text)

    if sc < 4:
        weaknesses.append("Low number of detectable skills")
        tips.append("Add more relevant skills (only what you know)")
    if pc < 2:
        weaknesses.append("Less than 2 projects mentioned")
        tips.append("Add at least 2 strong projects with results")

    if not has_numbers_impact(text):
        weaknesses.append("No measurable impact found")
        tips.append("Add numbers like %, users, months, improvements")

    return weaknesses, tips

# ----------------------------
# 5) DYNAMIC SCORE (0-100)
# ----------------------------
def compute_score(text):
    score = 0

    # Structure (40)
    score += 8 if (has_email(text) or has_phone(text)) else 0
    score += 8 if section_present(text, ["education","academic","qualification"]) else 0
    score += 8 if section_present(text, ["skills","technical skills","core skills"]) else 0
    score += 8 if section_present(text, ["projects","project"]) else 0
    score += 8 if section_present(text, ["experience","internship","work experience"]) else 0

    # Format (20)
    score += 7 if has_bullets(text) else 0
    score += 7 if has_links(text) else 0
    words = len(text.split())
    if 250 <= words <= 1200:
        score += 6
    elif 150 <= words < 250 or 1200 < words <= 1800:
        score += 3

    # Content strength (30)
    sc = skills_count(text)
    pc = projects_count(text)

    if sc >= 10: score += 12
    elif sc >= 6: score += 8
    elif sc >= 3: score += 4

    if pc >= 3: score += 10
    elif pc == 2: score += 8
    elif pc == 1: score += 5

    if section_present(text, ["internship","experience","work experience"]):
        score += 8

    # Impact (10)
    score += 10 if has_numbers_impact(text) else 0

    return max(0, min(100, score))

# ----------------------------
# 6) OLLAMA (Sector + Roles + Salary)
# ----------------------------
def ask_ollama_sector_roles_salary(resume_text, score_percent):
    prompt = f"""
Return ONLY valid JSON. No extra text.

JSON format:
{{
  "sector": "One of: IT/Software, Data/AI, Mechanical, Civil, Electrical/ECE, MBA/Business, Pharma/Health, Design, Other",
  "top_roles": ["role1","role2","role3"],
  "salary_range_india": "Example: 3-5 LPA / 5-8 LPA / 8-12 LPA",
  "reason_short": "1 short line why"
}}

Rules:
- Use resume content only.
- If student/fresher, keep fresher salary ranges.
- If score is low, keep salary range lower.

Resume Score: {score_percent}/100

Resume Text:
{resume_text[:6000]}
"""
    r = subprocess.run(
        ["ollama", "run", "llama3"],
        input=prompt,
        text=True,
        capture_output=True
    )
    out = (r.stdout or "").strip()

    # extract json block safely
    start = out.find("{")
    end = out.rfind("}")
    if start == -1 or end == -1:
        return {
            "sector": "Other",
            "top_roles": [],
            "salary_range_india": "N/A",
            "reason_short": "AI output was not JSON"
        }

    json_text = out[start:end+1]
    try:
        return json.loads(json_text)
    except:
        return {
            "sector": "Other",
            "top_roles": [],
            "salary_range_india": "N/A",
            "reason_short": "AI JSON parse failed"
        }

# ----------------------------
# 7) MAIN ANALYZE
# ----------------------------
def analyze(file_path):
    text = extract_text(file_path)

    if not text.strip():
        return {"error": "Could not extract text from file"}

    if not looks_like_resume(text):
        return {"error": "This file does not look like a resume. Please upload a resume (PDF/DOCX)."}

    score = compute_score(text)
    weaknesses, tips = detect_weaknesses(text)

    # AI part: sector + roles + salary
    ai = ask_ollama_sector_roles_salary(text, score)

    return {
        "file": os.path.basename(file_path),
        "score_percent": score,                 # ✅ one main score
        "sector": ai.get("sector", "Other"),
        "top_roles": ai.get("top_roles", []),
        "salary_range_india": ai.get("salary_range_india", "N/A"),
        "weaknesses": weaknesses,
        "improvement_tips": tips[:8]
    }

if __name__ == "__main__":
    file_path = sys.argv[1]
    print(json.dumps(analyze(file_path)))
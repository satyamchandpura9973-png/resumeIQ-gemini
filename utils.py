"""Core logic for ResumeIQ: file parsing, deterministic scoring, and
Gemini-powered narrative feedback."""

import io
import re

import streamlit as st

import prompts

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import docx as docx_lib
except ImportError:
    docx_lib = None

try:
    from google import genai
except ImportError:
    genai = None

GEMINI_MODEL = "gemini-flash-latest"

TARGET_KEYWORDS = [
    "figma", "prototyping", "user research", "design systems", "accessibility",
    "a/b testing", "agile", "analytics", "wireframing", "usability testing",
    "user flows", "stakeholder",
]

SAMPLE_RESUME = """ALEX MORGAN
Product Designer
alex@example.com | linkedin.com/in/alexmorgan

EXPERIENCE
Senior Product Designer — Nova Labs | 2021–Present
Led the end-to-end redesign of a SaaS analytics platform, increasing activation by 28%. Built a scalable design system in Figma used by 4 product squads. Conducted user research, usability testing, and prototyping for new workflows.

Product Designer — Bright Studio | 2018–2021
Designed mobile and web experiences for 12 client products. Collaborated with engineers and product managers using Agile practices.

PROJECTS
Accessibility-first finance dashboard — Created inclusive visual patterns and keyboard navigation.

EDUCATION
BFA, Interaction Design — California College of the Arts

SKILLS
Figma, Prototyping, User Research, Design Systems, UI Design, UX Design, Wireframing, Usability Testing, HTML, CSS"""


# ----------------------------------------------------------------------------
# File reading
# ----------------------------------------------------------------------------
def extract_text_from_file(uploaded_file) -> str:
    name = uploaded_file.name.lower()
    data = uploaded_file.read()

    if name.endswith(".txt"):
        return data.decode("utf-8", errors="ignore")

    if name.endswith(".pdf"):
        if PdfReader is None:
            raise RuntimeError("pypdf is not installed — add it to requirements.txt")
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    if name.endswith(".docx"):
        if docx_lib is None:
            raise RuntimeError("python-docx is not installed — add it to requirements.txt")
        document = docx_lib.Document(io.BytesIO(data))
        return "\n".join(p.text for p in document.paragraphs)

    raise ValueError("Unsupported file type. Please upload a PDF, DOCX, or TXT file.")


# ----------------------------------------------------------------------------
# Deterministic scoring (unchanged rule-based logic — fast, free, no API needed)
# ----------------------------------------------------------------------------
def analyze_resume(resume_text: str, job_title: str, job_description: str) -> dict:
    low = resume_text.lower()

    matched = [k for k in TARGET_KEYWORDS if k in low]
    missing = [k for k in TARGET_KEYWORDS if k not in low]

    sections = [s for s in ["experience", "education", "skills", "projects", "contact"] if s in low]

    metrics = len(re.findall(
        r"\b\d+(?:\.\d+)?%|\b\d+\s*(?:users|projects|teams|clients|years|products|squads)",
        low,
    ))
    action_words = len(re.findall(
        r"led|built|created|designed|increased|improved|managed|launched|developed|delivered|collaborated",
        low,
    ))

    score = min(96, round(
        48 + len(matched) * 3 + len(sections) * 3 + min(metrics, 5) * 2 + min(action_words, 5)
    ))

    job_words = re.findall(r"[a-z]{4,}", job_description.lower())
    job_matches = sum(1 for w in job_words if w in low)
    match = min(96, max(55, round(
        len(matched) / len(TARGET_KEYWORDS) * 65 + min(job_matches, 12) * 3 + 30
    )))

    word_count = len(resume_text.split())
    display_sections = sections if sections else ["experience", "education", "skills"]

    role_count = len(re.findall(
        r"\b(?:senior|junior|lead|designer|engineer|manager|analyst|developer)\b", low
    ))
    years = len(re.findall(r"\b(?:19|20)\d{2}\b", resume_text))

    extracted_skills = ", ".join(w.title() for w in matched[:4]) or "Add a dedicated skills section"
    if "experience" in low:
        role_n = max(1, role_count)
        extracted_experience = f"{role_n} role{'s' if role_n != 1 else ''} detected"
        if years >= 2:
            extracted_experience += " · career dates referenced"
    else:
        extracted_experience = "Experience section not found"
    extracted_education = "Education section found" if "education" in low else "Education section not found"
    extracted_projects = "Projects section found" if "project" in low else "No projects section detected"

    has_summary = bool(re.search(r"summary|profile|about me", low))

    strengths = []
    if action_words > 2:
        strengths.append(("Strong action verbs", "Clear, impactful language throughout"))
    if metrics > 1:
        strengths.append(("Quantified achievements", "You show measurable impact in key roles"))
    if len(sections) >= 4:
        strengths.append(("Clear structure", "Core resume sections are easy to scan"))
    if not strengths:
        strengths.append(("Relevant foundation", "Your experience provides a good starting point"))
    strengths = strengths[:3]

    improvements = []
    if not has_summary:
        improvements.append((
            "Add a professional summary",
            "Lead with a 2–3 line value statement tailored to your target role.",
            "High impact",
        ))
    if missing:
        improvements.append((
            "Add relevant keywords",
            f"Where accurate, weave in {', '.join(missing[:3])} to better match the role.",
            "High impact",
        ))
    if "project" not in low:
        improvements.append((
            "Showcase a project",
            "Add one focused project that demonstrates your practical impact.",
            "Medium",
        ))
    if not metrics:
        improvements.append((
            "Quantify your impact",
            "Add numbers to show the scale and outcomes of your work.",
            "High impact",
        ))
    improvements = improvements[:3]

    ats_text = "ATS-friendly" if len(sections) >= 3 else "Needs structure"
    keyword_tag = f"! {len(missing)} keywords" if missing else "✓ Keywords"

    return {
        "score": score,
        "match": match,
        "matched": matched,
        "missing": missing,
        "sections": display_sections,
        "word_count": word_count,
        "section_count": len(sections) or 3,
        "metrics": metrics,
        "extracted_skills": extracted_skills,
        "extracted_experience": extracted_experience,
        "extracted_education": extracted_education,
        "extracted_projects": extracted_projects,
        "strengths": strengths,
        "improvements": improvements,
        "has_summary": has_summary,
        "ats_text": ats_text,
        "keyword_tag": keyword_tag,
    }


# ----------------------------------------------------------------------------
# Gemini integration
# ----------------------------------------------------------------------------
def get_gemini_client():
    """Returns a configured genai.Client, or None if no key / library available."""
    if genai is None:
        return None
    try:
        api_key = st.secrets["GEMINI_API_KEY"]
    except Exception:
        return None
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _fallback_feedback(job_title: str, results: dict) -> str:
    """Rule-based feedback used only if Gemini is unavailable or errors out."""
    if results.get("has_summary"):
        opener = "Your opening gives recruiters helpful context."
    else:
        opener = (
            f"Your experience is compelling. Add a concise summary that connects "
            f"your strengths to the {job_title} role."
        )
    missing = results.get("missing", [])
    if missing:
        closer = f"Prioritize {' and '.join(missing[:2])} where they genuinely reflect your experience."
    else:
        closer = "Your keyword coverage is excellent—focus on keeping achievement bullets specific."
    return f"{opener} {closer}"


def generate_ai_feedback(resume_text: str, job_title: str, job_description: str, results: dict):
    """Returns (feedback_text, used_gemini: bool)."""
    client = get_gemini_client()
    if client is None:
        return _fallback_feedback(job_title, results), False

    try:
        prompt = prompts.feedback_prompt(resume_text, job_title, job_description, results)
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        text = (response.text or "").strip()
        return (text or _fallback_feedback(job_title, results)), bool(text)
    except Exception:
        return _fallback_feedback(job_title, results), False


def generate_refresh_feedback(resume_text: str, job_title: str, results: dict):
    """Returns (feedback_text, used_gemini: bool) for the 'refresh feedback' button."""
    client = get_gemini_client()
    if client is None:
        return _fallback_feedback(job_title, results), False

    try:
        prompt = prompts.refresh_feedback_prompt(resume_text, job_title, results)
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        text = (response.text or "").strip()
        return (text or _fallback_feedback(job_title, results)), bool(text)
    except Exception:
        return _fallback_feedback(job_title, results), False


def build_report(job_title: str, results: dict, ai_feedback: str) -> str:
    return (
        "RESUMEIQ ANALYSIS REPORT\n\n"
        f"Resume Score: {results['score']}/100\n"
        f"Job Match: {results['match']}%\n"
        f"Target Role: {job_title}\n\n"
        "AI FEEDBACK\n"
        f"{ai_feedback}\n\n"
        "MISSING KEYWORDS\n"
        f"{', '.join(k.title() for k in results['missing'])}\n\n"
        "HIGH-IMPACT IMPROVEMENTS\n"
        + "\n".join(f"- {imp[0]}" for imp in results["improvements"])
    )

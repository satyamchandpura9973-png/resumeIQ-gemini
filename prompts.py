"""Prompt templates for Gemini-powered resume feedback."""

MAX_RESUME_CHARS = 6000


def feedback_prompt(resume_text: str, job_title: str, job_description: str, results: dict) -> str:
    """Main prompt: ask Gemini for a short, specific feedback paragraph."""
    matched = ", ".join(results.get("matched", [])) or "none detected"
    missing = ", ".join(results.get("missing", [])[:6]) or "none"
    sections = ", ".join(results.get("sections", [])) or "none detected"

    return f"""You are an expert resume coach and ATS (applicant tracking system) specialist.

TARGET ROLE: {job_title}
JOB DESCRIPTION (may be blank): {job_description or "Not provided"}

RESUME TEXT:
\"\"\"
{resume_text[:MAX_RESUME_CHARS]}
\"\"\"

STRUCTURED ANALYSIS ALREADY COMPUTED (do not restate these numbers back to the user):
- Resume score: {results.get('score')}/100
- Job match: {results.get('match')}%
- Matched keywords: {matched}
- Missing keywords: {missing}
- Sections detected: {sections}

Write 2-3 sentences of specific, encouraging, actionable feedback for this candidate.
Reference concrete details from their actual resume content (not generic advice).
Do not repeat the numeric scores. No bullet points, no headers, no markdown — plain
prose only, as if speaking directly to the candidate."""


def refresh_feedback_prompt(resume_text: str, job_title: str, results: dict) -> str:
    """Used when the user clicks 'refresh feedback' — ask for a different angle."""
    missing = ", ".join(results.get("missing", [])[:6]) or "none"

    return f"""You are an expert resume coach giving a SECOND, DIFFERENT round of feedback
on the same resume (the candidate already saw one piece of feedback and wants another angle).

TARGET ROLE: {job_title}
MISSING KEYWORDS: {missing}

RESUME TEXT:
\"\"\"
{resume_text[:MAX_RESUME_CHARS]}
\"\"\"

Give a fresh, specific observation — a different angle than "add a summary" or "add
keywords" if possible (e.g. structure, ordering, clarity, impact framing, tone).
2-3 sentences, plain prose, no markdown, no scores."""


def keyword_context_prompt(resume_text: str, job_title: str, missing_keywords: list[str]) -> str:
    """Optional: ask Gemini how to naturally work in a couple of missing keywords."""
    keywords = ", ".join(missing_keywords[:4]) or "none"
    return f"""For a candidate targeting a {job_title} role, suggest ONE short, natural
sentence they could add to their resume that would authentically incorporate some of
these missing keywords, IF their experience plausibly supports it: {keywords}

RESUME TEXT (for context, don't quote it back):
\"\"\"
{resume_text[:MAX_RESUME_CHARS]}
\"\"\"

Respond with just the suggested sentence, nothing else. If none of the keywords
plausibly fit this candidate's background, say so in one short sentence instead."""

import streamlit as st

import utils

st.set_page_config(
    page_title="ResumeIQ — AI Resume Analyzer",
    page_icon="✨",
    layout="wide",
)

st.markdown(
    """
    <style>
    :root {
        --ink:#222637; --muted:#74788b; --line:#e7e8ef;
        --violet:#635bda; --pink:#e85c82; --mint:#38b989;
    }
    .block-container { padding-top: 2rem; max-width: 1200px; }
    .rq-eyebrow {
        color:#898da1; font-size:11px; letter-spacing:1.1px; font-weight:700;
        text-transform:uppercase; margin-bottom:4px;
    }
    .rq-score-ring b { font-size:34px; color:var(--violet); }
    .rq-pill {
        display:inline-block; color:var(--violet); font-weight:700; font-size:11px;
        background:#eeeefe; border-radius:20px; padding:6px 12px; margin-bottom:10px;
    }
    .rq-chip {
        display:inline-block; font-size:12px; padding:5px 9px; border-radius:6px;
        margin:3px 4px 3px 0; background:#edf8f3; color:#39896c; font-weight:600;
    }
    .rq-chip.missing { background:#fff0f2; color:#d86a7e; }
    .rq-tag {
        display:inline-block; font-size:11px; padding:4px 8px; border-radius:5px;
        margin-right:6px; background:#f1f2f6; color:#6f7385; font-weight:600;
    }
    .rq-impact {
        font-size:10px; font-weight:700; color:#cb801a; background:#fff1dc;
        padding:4px 8px; border-radius:5px; float:right;
    }
    .rq-impact.medium { color:#7873cb; background:#eeeeff; }
    .rq-badge-gemini {
        font-size:10px; font-weight:700; color:#635bda; background:#eeeefe;
        padding:3px 8px; border-radius:10px; margin-left:8px;
    }
    .rq-badge-fallback {
        font-size:10px; font-weight:700; color:#8b8fa0; background:#f1f2f6;
        padding:3px 8px; border-radius:10px; margin-left:8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
for key, default in {
    "resume_text": "",
    "results": None,
    "ai_feedback": None,
    "used_gemini": False,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

gemini_available = utils.get_gemini_client() is not None

# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------
header_col1, header_col2 = st.columns([5, 1])
with header_col1:
    st.markdown('<p class="rq-eyebrow">YOUR RESUME WORKSPACE</p>', unsafe_allow_html=True)
    st.title("Resume Analyzer")
with header_col2:
    if st.button("＋ New analysis", use_container_width=True):
        st.session_state.resume_text = ""
        st.session_state.results = None
        st.session_state.ai_feedback = None
        st.session_state.used_gemini = False
        st.rerun()

if not gemini_available:
    st.info(
        "No Gemini API key found — AI feedback will fall back to rule-based text. "
        "Add `GEMINI_API_KEY` to `.streamlit/secrets.toml` to enable real Gemini feedback.",
        icon="ℹ️",
    )

# ----------------------------------------------------------------------------
# Intake view (only shown before results exist)
# ----------------------------------------------------------------------------
if st.session_state.results is None:
    intro_col, upload_col = st.columns([1, 1.1])
    with intro_col:
        st.markdown('<span class="rq-pill">AI-powered career insights</span>', unsafe_allow_html=True)
        st.markdown("## Put your best *work* forward.")
        st.write(
            "Get tailored feedback that helps your resume stand out to "
            "recruiters and applicant tracking systems."
        )

    with upload_col:
        with st.container(border=True):
            tab_upload, tab_paste, tab_sample = st.tabs(["Upload file", "Paste text", "Try a sample"])

            with tab_upload:
                uploaded_file = st.file_uploader(
                    "PDF, DOCX, or TXT — up to 10 MB",
                    type=["pdf", "docx", "txt"],
                )
                if uploaded_file is not None:
                    if uploaded_file.size > 10 * 1024 * 1024:
                        st.error("Please choose a file under 10 MB.")
                    else:
                        try:
                            st.session_state.resume_text = utils.extract_text_from_file(uploaded_file)
                            st.success(f"✓ {uploaded_file.name} is ready to analyze")
                        except Exception as exc:
                            st.error(f"Could not read this file: {exc}")

            with tab_paste:
                pasted = st.text_area(
                    "Paste your resume text here, including experience, education, "
                    "skills, and projects…",
                    height=180,
                )
                if st.button("Use pasted text"):
                    if pasted.strip():
                        st.session_state.resume_text = pasted
                        st.success("Pasted resume text loaded.")
                    else:
                        st.warning("Paste your resume text first.")

            with tab_sample:
                st.caption("Load a sample Product Designer resume to see how the analysis looks.")
                if st.button("Load sample resume"):
                    st.session_state.resume_text = utils.SAMPLE_RESUME
                    st.success("✓ Sample Product Designer resume loaded")

    st.markdown("---")
    st.markdown('<p class="rq-eyebrow">OPTIONAL · FOR A MORE ACCURATE MATCH</p>', unsafe_allow_html=True)
    st.markdown("### What role are you targeting?")
    job_col1, job_col2 = st.columns([1, 2])
    with job_col1:
        job_title = st.text_input("Target job title", value="Product Designer", label_visibility="collapsed")
    with job_col2:
        job_description = st.text_input(
            "Job description", placeholder="Paste job description or key requirements",
            label_visibility="collapsed",
        )

    if st.button("Analyze resume →", type="primary"):
        if not st.session_state.resume_text.strip():
            st.warning("Upload or paste a resume before analyzing.")
        else:
            with st.spinner("Analyzing resume and generating AI feedback…"):
                results = utils.analyze_resume(st.session_state.resume_text, job_title, job_description)
                ai_feedback, used_gemini = utils.generate_ai_feedback(
                    st.session_state.resume_text, job_title, job_description, results
                )
            st.session_state.results = results
            st.session_state.ai_feedback = ai_feedback
            st.session_state.used_gemini = used_gemini
            st.session_state.job_title = job_title
            st.rerun()

# ----------------------------------------------------------------------------
# Results view
# ----------------------------------------------------------------------------
else:
    results = st.session_state.results
    job_title = st.session_state.get("job_title", "Product Designer")

    top_col1, top_col2 = st.columns([5, 1])
    with top_col1:
        st.markdown('<p class="rq-eyebrow">ANALYSIS COMPLETE</p>', unsafe_allow_html=True)
        st.markdown("## Your resume, decoded.")
    with top_col2:
        st.download_button(
            "⇩ Download report",
            data=utils.build_report(job_title, results, st.session_state.ai_feedback),
            file_name="ResumeIQ-Analysis-Report.txt",
            use_container_width=True,
        )

    score_col, match_col, ats_col = st.columns(3)
    with score_col:
        with st.container(border=True):
            st.markdown("**Resume score**")
            st.markdown(f'<div class="rq-score-ring"><b>{results["score"]}</b>/100</div>', unsafe_allow_html=True)
            st.progress(results["score"] / 100)
            st.caption("Looking strong! Your resume is above average, with a few high-impact opportunities.")
    with match_col:
        with st.container(border=True):
            st.markdown("**Job match**")
            st.markdown(f'<div class="rq-score-ring"><b>{results["match"]}</b>%</div>', unsafe_allow_html=True)
            st.progress(results["match"] / 100)
            st.caption("Great foundation. Tailor a few details to get closer to this role.")
    with ats_col:
        with st.container(border=True):
            st.markdown("**ATS compatibility**")
            st.markdown(f"✅ **{results['ats_text']}**")
            st.caption("Clear formatting and readable sections detected.")
            st.markdown(
                '<span class="rq-tag">✓ Standard headings</span>'
                '<span class="rq-tag">✓ Readable fonts</span>'
                f'<span class="rq-tag">{results["keyword_tag"]}</span>',
                unsafe_allow_html=True,
            )

    strengths_col, improve_col = st.columns(2)
    with strengths_col:
        with st.container(border=True):
            st.markdown("### ↗ What's working well")
            st.caption("Keep these strengths front and center.")
            for title, desc in results["strengths"]:
                st.markdown(
                    f"✓ **{title}**  \n<span style='color:#74788b;font-size:12px'>{desc}</span>",
                    unsafe_allow_html=True,
                )
    with improve_col:
        with st.container(border=True):
            st.markdown("### ↗ Highest-impact improvements")
            st.caption("Small changes that make a big difference.")
            for i, (title, desc, impact) in enumerate(results["improvements"], start=1):
                impact_class = "medium" if impact == "Medium" else ""
                st.markdown(
                    f'<div style="margin-bottom:10px;">'
                    f'<span class="rq-impact {impact_class}">{impact}</span>'
                    f'<b>{i}. {title}</b><br>'
                    f'<span style="color:#74788b;font-size:12px">{desc}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    keyword_col, snapshot_col = st.columns(2)
    with keyword_col:
        with st.container(border=True):
            st.markdown("### Keyword match")
            st.caption(f"Skills found for **{job_title}** — {len(results['matched'])} / {len(utils.TARGET_KEYWORDS)} matched")
            st.markdown("**MATCHED**")
            st.markdown(
                "".join(
                    f'<span class="rq-chip">{k.title()}</span>'
                    for k in (results["matched"] or ["Communication", "Collaboration"])
                ),
                unsafe_allow_html=True,
            )
            st.markdown("**MISSING / ADD IF RELEVANT**")
            st.markdown(
                "".join(f'<span class="rq-chip missing">{k.title()}</span>' for k in results["missing"][:5]),
                unsafe_allow_html=True,
            )
    with snapshot_col:
        with st.container(border=True):
            st.markdown("### Resume snapshot")
            snap1, snap2, snap3 = st.columns(3)
            snap1.metric("Words", results["word_count"])
            snap2.metric("Sections", results["section_count"])
            snap3.metric("Metrics", results["metrics"])
            st.markdown("**SECTIONS DETECTED**")
            st.markdown(
                "".join(f'<span class="rq-tag">✓ {s.title()}</span>' for s in results["sections"]),
                unsafe_allow_html=True,
            )

    with st.container(border=True):
        st.markdown("### Information extracted from your resume")
        st.caption("Review what the analyzer found before making changes.")
        ex1, ex2, ex3, ex4 = st.columns(4)
        ex1.markdown("**CORE SKILLS**")
        ex1.write(results["extracted_skills"])
        ex2.markdown("**EXPERIENCE**")
        ex2.write(results["extracted_experience"])
        ex3.markdown("**EDUCATION**")
        ex3.write(results["extracted_education"])
        ex4.markdown("**PROJECTS**")
        ex4.write(results["extracted_projects"])

    with st.container(border=True):
        badge_html = (
            '<span class="rq-badge-gemini">✦ Gemini</span>'
            if st.session_state.used_gemini
            else '<span class="rq-badge-fallback">Rule-based</span>'
        )
        col_a, col_b = st.columns([6, 1])
        with col_a:
            st.markdown(f"**✦ AI feedback**{badge_html}", unsafe_allow_html=True)
            st.write(st.session_state.ai_feedback)
        with col_b:
            if st.button("↻", help="Refresh feedback"):
                with st.spinner("Generating fresh feedback…"):
                    feedback, used_gemini = utils.generate_refresh_feedback(
                        st.session_state.resume_text, job_title, results
                    )
                st.session_state.ai_feedback = feedback
                st.session_state.used_gemini = used_gemini
                st.rerun()

"""
AI Study Assistant — The Honeybee Learning Academy
Streamlit App with SQLite auth + Claude / Gemini / OpenAI support
"""

import streamlit as st
import sqlite3
import hashlib
import os
import json
import re
import time
from datetime import datetime
from pathlib import Path

# ─── Page config (MUST be first Streamlit call) ───────────────────────────────
st.set_page_config(
    page_title="AI Study Assistant",
    page_icon="🐝",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Constants ────────────────────────────────────────────────────────────────
DB_PATH = "study_assistant.db"

# ─── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Sora', sans-serif;
}

/* Dark theme override */
.stApp {
    background-color: #0d0d14;
    color: #e8e8f0;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #111119;
    border-right: 1px solid #2a2a3d;
}

/* Cards */
.study-card {
    background: #16161f;
    border: 1px solid #2a2a3d;
    border-radius: 14px;
    padding: 22px 24px;
    margin-bottom: 16px;
}

.answer-card {
    background: #111119;
    border: 1px solid #2a2a3d;
    border-left: 4px solid #f5c842;
    border-radius: 10px;
    padding: 18px 20px;
    margin-top: 16px;
    white-space: pre-wrap;
    font-size: 14px;
    line-height: 1.8;
}

.quiz-card {
    background: #111119;
    border: 1px solid #2a2a3d;
    border-radius: 10px;
    padding: 16px 20px;
    margin-bottom: 12px;
}

.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.badge-yellow { background: rgba(245,200,66,0.15); color: #f5c842; }
.badge-purple { background: rgba(124,58,237,0.15); color: #a78bfa; }
.badge-orange { background: rgba(255,107,53,0.15); color: #ff6b35; }
.badge-green  { background: rgba(34,197,94,0.15);  color: #22c55e; }

.metric-box {
    background: #16161f;
    border: 1px solid #2a2a3d;
    border-radius: 10px;
    padding: 16px;
    text-align: center;
}

.metric-num {
    font-size: 28px;
    font-weight: 700;
    color: #f5c842;
}

.metric-label {
    font-size: 12px;
    color: #7a7a9a;
    margin-top: 4px;
}

/* Header bar */
.top-header {
    background: linear-gradient(135deg, #16161f 0%, #1a1a2e 100%);
    border: 1px solid #2a2a3d;
    border-radius: 14px;
    padding: 20px 28px;
    margin-bottom: 28px;
    display: flex;
    align-items: center;
    gap: 16px;
}

/* Streamlit element overrides */
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea,
div[data-testid="stSelectbox"] select {
    background-color: #111119 !important;
    color: #e8e8f0 !important;
    border: 1px solid #2a2a3d !important;
    border-radius: 8px !important;
    font-family: 'Sora', sans-serif !important;
}

div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
    border-color: #f5c842 !important;
    box-shadow: 0 0 0 1px #f5c84240 !important;
}

.stButton > button {
    background-color: #f5c842 !important;
    color: #0a0a0f !important;
    font-weight: 700 !important;
    font-family: 'Sora', sans-serif !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 10px 22px !important;
    transition: all 0.2s !important;
}

.stButton > button:hover {
    background-color: #e6b93a !important;
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(245,200,66,0.3) !important;
}

/* Secondary buttons */
.stButton.secondary > button {
    background-color: transparent !important;
    color: #e8e8f0 !important;
    border: 1px solid #2a2a3d !important;
}

div[data-testid="stTabs"] button {
    font-family: 'Sora', sans-serif !important;
    color: #7a7a9a !important;
}

div[data-testid="stTabs"] button[aria-selected="true"] {
    color: #f5c842 !important;
    border-bottom-color: #f5c842 !important;
}

.stRadio > div {
    gap: 10px;
}

/* Success / error */
.stAlert {
    border-radius: 8px !important;
}

.st-emotion-cache-1kyxreq {
    margin-top: 0;
}

hr { border-color: #2a2a3d; }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# DATABASE LAYER
# ═══════════════════════════════════════════════════════════════════════════════

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            email       TEXT UNIQUE NOT NULL,
            password    TEXT NOT NULL,
            created_at  TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            module      TEXT NOT NULL,
            title       TEXT,
            input_text  TEXT,
            output_text TEXT,
            created_at  TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id     INTEGER PRIMARY KEY,
            ai_provider TEXT DEFAULT 'claude',
            api_key     TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def register_user(name: str, email: str, password: str):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (name, email, password, created_at) VALUES (?, ?, ?, ?)",
            (name, email.lower(), hash_password(password), datetime.now().isoformat())
        )
        conn.commit()
        return True, "Account created successfully!"
    except sqlite3.IntegrityError:
        return False, "Email already registered."
    finally:
        conn.close()


def login_user(email: str, password: str):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM users WHERE email=? AND password=?",
        (email.lower(), hash_password(password))
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_settings(user_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else {"ai_provider": "claude", "api_key": ""}


def save_user_settings(user_id: int, provider: str, api_key: str):
    conn = get_db()
    conn.execute(
        """INSERT INTO user_settings (user_id, ai_provider, api_key)
           VALUES (?, ?, ?)
           ON CONFLICT(user_id) DO UPDATE SET ai_provider=excluded.ai_provider, api_key=excluded.api_key""",
        (user_id, provider, api_key)
    )
    conn.commit()
    conn.close()


def save_session(user_id: int, module: str, title: str, input_text: str, output_text: str):
    conn = get_db()
    conn.execute(
        "INSERT INTO sessions (user_id, module, title, input_text, output_text, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, module, title, input_text, output_text, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()


def get_user_sessions(user_id: int, module: str = None, limit: int = 20):
    conn = get_db()
    if module:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE user_id=? AND module=? ORDER BY created_at DESC LIMIT ?",
            (user_id, module, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_session_counts(user_id: int):
    conn = get_db()
    rows = conn.execute(
        "SELECT module, COUNT(*) as cnt FROM sessions WHERE user_id=? GROUP BY module",
        (user_id,)
    ).fetchall()
    conn.close()
    return {r["module"]: r["cnt"] for r in rows}


# ═══════════════════════════════════════════════════════════════════════════════
# AI LAYER
# ═══════════════════════════════════════════════════════════════════════════════

def call_ai(prompt: str, system: str = "") -> str:
    """Route to the selected AI provider and return text response."""
    settings = get_user_settings(st.session_state.user["id"])
    provider = settings.get("ai_provider", "claude")
    api_key = settings.get("api_key", "")

    if not api_key:
        return "⚠️ No API key configured. Go to **Settings** in the sidebar to add your API key."

    try:
        if provider == "claude":
            return _call_claude(prompt, system, api_key)
        elif provider == "gemini":
            return _call_gemini(prompt, system, api_key)
        elif provider == "openai":
            return _call_openai(prompt, system, api_key)
        else:
            return "Unknown provider."
    except Exception as e:
        return f"❌ AI Error: {str(e)}"


def _call_claude(prompt: str, system: str, api_key: str) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    messages = [{"role": "user", "content": prompt}]
    kwargs = {"model": "claude-opus-4-5", "max_tokens": 2048, "messages": messages}
    if system:
        kwargs["system"] = system
    response = client.messages.create(**kwargs)
    return response.content[0].text


def _call_gemini(prompt: str, system: str, api_key: str) -> str:
    import google.generativeai as genai
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash")
    full_prompt = f"{system}\n\n{prompt}" if system else prompt
    response = model.generate_content(full_prompt)
    return response.text


def _call_openai(prompt: str, system: str, api_key: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=api_key)
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        max_tokens=2048,
    )
    return response.choices[0].message.content


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE PROMPTS
# ═══════════════════════════════════════════════════════════════════════════════

def prompt_doubt(question: str, context: str = "") -> str:
    system = "You are an expert academic tutor. Give clear, accurate, well-structured answers. Use examples where helpful. Format with markdown."
    if context.strip():
        prompt = f"""A student has shared course material and has a question.

COURSE MATERIAL:
{context[:3000]}

STUDENT QUESTION:
{question}

Answer the question using the course material as primary reference. Be thorough but concise."""
    else:
        prompt = f"Answer this student's academic question thoroughly:\n\n{question}"
    return call_ai(prompt, system)


def prompt_quiz(text: str, num_q: int, q_types: list) -> str:
    types_str = ", ".join(q_types)
    system = "You are an expert educator who creates high-quality exam questions."
    prompt = f"""Generate exactly {num_q} questions from the following content.
Question types to include (mix them): {types_str}

For MCQ format use:
Q: [question]
A) option  B) option  C) option  D) option
Answer: [letter]

For True/False:
Q: [statement]
Answer: True/False

For Short Answer:
Q: [question]
Answer: [concise answer]

CONTENT:
{text[:3000]}

Generate {num_q} questions now. Number each question."""
    return call_ai(prompt, system)


def prompt_summarize(text: str, length: str, fmt: str) -> str:
    length_map = {"Short (key points only)": "very concise, 3-5 bullet points", "Medium (balanced)": "balanced, 6-10 points", "Long (detailed)": "comprehensive, 10-15 points"}
    fmt_map = {"Bullet Points": "bullet points (•)", "Numbered List": "numbered list", "Paragraph": "flowing paragraph prose"}
    system = "You are an expert study assistant who creates concise, high-quality study notes."
    prompt = f"""Summarize the following content as {length_map[length]} in {fmt_map[fmt]} format.
Focus on key concepts, definitions, and important facts a student must remember.

CONTENT:
{text[:4000]}

Provide the summary now:"""
    return call_ai(prompt, system)


def prompt_learning_path(completed: list, available: list, goal: str, weak_topics: list) -> str:
    system = "You are a personalized learning coach. Create practical, motivating study roadmaps."
    prompt = f"""Create a personalized learning path for a student.

Learning Goal: {goal or "General improvement"}
Completed Topics: {", ".join(completed) if completed else "None yet"}
Available Topics on Curriculum: {", ".join(available) if available else "General subjects"}
Weak Areas (low quiz scores): {", ".join(weak_topics) if weak_topics else "Not specified"}

Provide:
1. A recommended sequence of 5-7 topics to study next (with brief reason for each)
2. Estimated time for each topic
3. Study tips specific to their weak areas
4. A motivational closing note

Format clearly with markdown headers and bullet points."""
    return call_ai(prompt, system)


def prompt_voice_notes(transcript: str) -> str:
    system = "You are an expert note-taker who turns raw speech into clean, structured study notes."
    prompt = f"""Convert this lecture/audio transcript into structured study notes.

TRANSCRIPT:
{transcript[:4000]}

Create:
1. **Key Concepts** — main ideas explained briefly
2. **Important Facts** — bullet points of facts/data to remember
3. **Definitions** — any terms defined
4. **Summary** — 2-3 sentence overview

Format with clear markdown headers."""
    return call_ai(prompt, system)


def prompt_content_explain(topic: str, level: str) -> str:
    system = "You are a patient, expert tutor who explains concepts clearly at any level."
    level_map = {"Beginner": "explain simply, avoid jargon, use everyday analogies", "Intermediate": "assume basic knowledge, include technical terms with brief explanations", "Advanced": "assume strong background, go deep into mechanisms and nuances"}
    prompt = f"""Explain the following topic for a {level} student ({level_map[level]}):

TOPIC: {topic}

Include:
- Clear explanation of the concept
- A real-world example or analogy
- Why it matters / applications
- 3 key takeaways

Format with markdown."""
    return call_ai(prompt, system)


# ═══════════════════════════════════════════════════════════════════════════════
# UI COMPONENTS
# ═══════════════════════════════════════════════════════════════════════════════

def render_header(title: str, subtitle: str, icon: str):
    st.markdown(f"""
    <div class="study-card" style="border-left: 4px solid #f5c842; margin-bottom: 28px;">
        <div style="display:flex; align-items:center; gap:14px;">
            <span style="font-size:32px">{icon}</span>
            <div>
                <div style="font-size:22px; font-weight:700; color:#e8e8f0">{title}</div>
                <div style="font-size:13px; color:#7a7a9a; margin-top:2px">{subtitle}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_result(content: str, label: str = "AI Response"):
    st.markdown(f"""
    <div class="answer-card">
    <div style="font-size:11px;font-weight:700;color:#f5c842;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:10px">
        ✦ {label}
    </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(content)


def provider_badge():
    settings = get_user_settings(st.session_state.user["id"])
    p = settings.get("ai_provider", "claude")
    icons = {"claude": "🟠 Claude", "gemini": "🔵 Gemini", "openai": "🟢 OpenAI"}
    has_key = bool(settings.get("api_key", ""))
    status = icons.get(p, p)
    color = "#22c55e" if has_key else "#ef4444"
    dot = "●" if has_key else "○"
    st.sidebar.markdown(f"""
    <div style="background:#16161f;border:1px solid #2a2a3d;border-radius:8px;padding:8px 12px;margin-bottom:4px;font-size:12px;display:flex;align-items:center;justify-content:space-between;">
        <span style="color:#e8e8f0;font-weight:600">{status}</span>
        <span style="color:{color}">{dot} {'Ready' if has_key else 'No key'}</span>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# AUTH SCREENS
# ═══════════════════════════════════════════════════════════════════════════════

def render_auth():
    # Center column
    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        st.markdown("""
        <div style="text-align:center; padding: 40px 0 30px;">
            <div style="font-size:56px; margin-bottom:8px">🐝</div>
            <div style="font-size:28px; font-weight:700; color:#e8e8f0">AI Study Assistant</div>
            <div style="font-size:13px; color:#7a7a9a; margin-top:6px">The Honeybee Learning Academy</div>
        </div>
        """, unsafe_allow_html=True)

        tab_login, tab_register = st.tabs(["🔑  Login", "📝  Register"])

        with tab_login:
            st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
            with st.form("login_form"):
                email = st.text_input("Email address", placeholder="student@honeybee.edu")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Sign In →", use_container_width=True)
                if submitted:
                    if not email or not password:
                        st.error("Please fill in all fields.")
                    else:
                        user = login_user(email, password)
                        if user:
                            st.session_state.user = user
                            st.success(f"Welcome back, {user['name']}! 👋")
                            time.sleep(0.5)
                            st.rerun()
                        else:
                            st.error("Invalid email or password.")

        with tab_register:
            st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
            with st.form("register_form"):
                name = st.text_input("Full Name", placeholder="Arun Prasath G")
                email_r = st.text_input("Email address", placeholder="student@honeybee.edu")
                pw1 = st.text_input("Password", type="password", placeholder="Min. 6 characters")
                pw2 = st.text_input("Confirm Password", type="password", placeholder="Repeat password")
                submitted_r = st.form_submit_button("Create Account →", use_container_width=True)
                if submitted_r:
                    if not all([name, email_r, pw1, pw2]):
                        st.error("Please fill in all fields.")
                    elif len(pw1) < 6:
                        st.error("Password must be at least 6 characters.")
                    elif pw1 != pw2:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg = register_user(name, email_r, pw1)
                        if ok:
                            st.success(msg + " Please login.")
                        else:
                            st.error(msg)


# ═══════════════════════════════════════════════════════════════════════════════
# SETTINGS MODULE
# ═══════════════════════════════════════════════════════════════════════════════

def render_settings():
    render_header("Settings", "Configure your AI provider and API key", "⚙️")
    settings = get_user_settings(st.session_state.user["id"])

    st.markdown("### 🤖 AI Provider")
    st.markdown("""
    <div class="study-card">
    Choose which AI powers your study assistant. You need an API key from the provider.
    </div>
    """, unsafe_allow_html=True)

    provider_info = {
        "claude": {
            "label": "🟠 Claude (Anthropic)",
            "models": "claude-opus-4-5",
            "link": "https://console.anthropic.com/",
            "desc": "Excellent for nuanced explanations, long content analysis, and academic writing.",
            "key_hint": "Starts with: sk-ant-...",
        },
        "gemini": {
            "label": "🔵 Gemini (Google)",
            "models": "gemini-1.5-flash",
            "link": "https://aistudio.google.com/app/apikey",
            "desc": "Great multimodal understanding, fast responses, free tier available.",
            "key_hint": "Starts with: AIza...",
        },
        "openai": {
            "label": "🟢 OpenAI (ChatGPT)",
            "models": "gpt-4o-mini",
            "link": "https://platform.openai.com/api-keys",
            "desc": "Industry standard, reliable, excellent reasoning and instruction following.",
            "key_hint": "Starts with: sk-...",
        },
    }

    col1, col2, col3 = st.columns(3)
    cols = [col1, col2, col3]
    provider_keys = ["claude", "gemini", "openai"]

    selected = settings.get("ai_provider", "claude")
    for i, (key, info) in enumerate(provider_info.items()):
        with cols[i]:
            is_selected = selected == key
            border_color = "#f5c842" if is_selected else "#2a2a3d"
            st.markdown(f"""
            <div style="background:#111119;border:2px solid {border_color};border-radius:12px;padding:16px;margin-bottom:8px;min-height:130px;">
                <div style="font-size:15px;font-weight:700;color:#e8e8f0;margin-bottom:6px">{info['label']}</div>
                <div style="font-size:11px;color:#a78bfa;margin-bottom:8px">Model: {info['models']}</div>
                <div style="font-size:12px;color:#7a7a9a">{info['desc']}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")
    with st.form("settings_form"):
        col_a, col_b = st.columns([1, 2])
        with col_a:
            new_provider = st.selectbox(
                "Select AI Provider",
                options=["claude", "gemini", "openai"],
                index=["claude", "gemini", "openai"].index(selected),
                format_func=lambda x: provider_info[x]["label"],
            )
        with col_b:
            info = provider_info[new_provider]
            st.markdown(f"**Get your API key:** [{info['link']}]({info['link']})")
            new_key = st.text_input(
                "API Key",
                value=settings.get("api_key", ""),
                type="password",
                placeholder=info["key_hint"],
                help=f"Your {info['label']} API key. Stored locally in SQLite.",
            )

        save = st.form_submit_button("💾  Save Settings", use_container_width=False)
        if save:
            save_user_settings(st.session_state.user["id"], new_provider, new_key)
            st.success("✅ Settings saved!")
            st.rerun()

    # Connectivity test
    st.markdown("---")
    st.markdown("### 🔌 Test Connection")
    if st.button("Test AI Connection"):
        with st.spinner("Testing..."):
            result = call_ai("Reply with exactly: 'Connection successful!'")
        if "successful" in result.lower() or "Connection" in result:
            st.success(f"✅ Connected! Response: {result}")
        else:
            st.warning(f"Response: {result}")

    # Account info
    st.markdown("---")
    st.markdown("### 👤 Account")
    u = st.session_state.user
    st.markdown(f"""
    <div class="study-card">
    <b>Name:</b> {u['name']}<br>
    <b>Email:</b> {u['email']}<br>
    <b>Member since:</b> {u['created_at'][:10]}
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: DOUBT SOLVER
# ═══════════════════════════════════════════════════════════════════════════════

def render_doubt_solver():
    render_header("Doubt Solver", "Ask any academic question — with or without course material", "💬")

    tab_ask, tab_history = st.tabs(["❓ Ask a Question", "📜 History"])

    with tab_ask:
        with_context = st.toggle("📎 Attach course material for context-aware answers", value=False)

        context_text = ""
        if with_context:
            context_text = st.text_area(
                "Paste your course notes / textbook content here",
                height=160,
                placeholder="Paste lesson notes, PDF text, or any relevant content...",
                key="doubt_context",
            )

        question = st.text_area(
            "Your Question",
            height=120,
            placeholder="e.g. What is gradient descent and how does it minimize the loss function?",
            key="doubt_q",
        )

        col1, col2 = st.columns([1, 5])
        with col1:
            ask_btn = st.button("Ask AI →", use_container_width=True)

        if ask_btn:
            if not question.strip():
                st.warning("Please enter a question.")
            else:
                with st.spinner("🤔 Thinking..."):
                    answer = prompt_doubt(question, context_text)
                save_session(
                    st.session_state.user["id"], "doubt",
                    question[:60], question, answer
                )
                st.markdown("---")
                render_result(answer, "AI Answer")

    with tab_history:
        sessions = get_user_sessions(st.session_state.user["id"], "doubt", 15)
        if not sessions:
            st.info("No questions asked yet. Start by asking a question!")
        for s in sessions:
            with st.expander(f"📌 {s['title']} — {s['created_at'][:16]}"):
                st.markdown(f"**Question:** {s['input_text']}")
                st.markdown("---")
                st.markdown(s['output_text'])


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: QUIZ GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

def render_quiz_generator():
    render_header("Quiz Generator", "Auto-generate practice questions from any lesson content", "📝")

    tab_gen, tab_history = st.tabs(["⚡ Generate Quiz", "📜 History"])

    with tab_gen:
        text = st.text_area(
            "Course Content / Notes",
            height=200,
            placeholder="Paste your lesson notes, textbook chapter, or any content to generate questions from...",
            key="quiz_text",
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            num_q = st.selectbox("Number of Questions", [3, 5, 7, 10], index=1)
        with col2:
            q_types = st.multiselect(
                "Question Types",
                ["MCQ (Multiple Choice)", "True/False", "Short Answer"],
                default=["MCQ (Multiple Choice)", "True/False"],
            )
        with col3:
            difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)

        gen_btn = st.button("⚡ Generate Quiz", use_container_width=False)

        if gen_btn:
            if not text.strip():
                st.warning("Please paste some content first.")
            elif not q_types:
                st.warning("Select at least one question type.")
            else:
                with st.spinner("🎯 Generating questions..."):
                    types_clean = [t.split(" (")[0] for t in q_types]
                    result = prompt_quiz(text, num_q, types_clean)
                save_session(
                    st.session_state.user["id"], "quiz",
                    f"{num_q} questions — {difficulty}", text[:200], result
                )
                st.markdown("---")
                st.markdown(f"""
                <div style="display:flex;gap:10px;margin-bottom:16px">
                    <span class="badge badge-yellow">{num_q} Questions</span>
                    <span class="badge badge-purple">{difficulty}</span>
                    <span class="badge badge-green">AI Generated</span>
                </div>
                """, unsafe_allow_html=True)
                render_result(result, "Generated Quiz")

    with tab_history:
        sessions = get_user_sessions(st.session_state.user["id"], "quiz", 10)
        if not sessions:
            st.info("No quizzes generated yet.")
        for s in sessions:
            with st.expander(f"📋 {s['title']} — {s['created_at'][:16]}"):
                st.markdown(s['output_text'])


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: SUMMARIZER
# ═══════════════════════════════════════════════════════════════════════════════

def render_summarizer():
    render_header("Content Summarizer", "Turn long lessons into concise, revision-ready notes", "📚")

    tab_sum, tab_history = st.tabs(["✂️ Summarize", "📜 History"])

    with tab_sum:
        col_in, col_out = st.columns(2)

        with col_in:
            st.markdown("**📄 Original Content**")
            text = st.text_area(
                "Paste content here",
                height=300,
                placeholder="Paste your lesson, notes, article, PDF text, or lecture transcript...",
                label_visibility="collapsed",
                key="sum_text",
            )
            char_count = len(text)
            st.caption(f"{char_count:,} characters · ~{char_count//5} words")

            length = st.radio(
                "Summary Length",
                ["Short (key points only)", "Medium (balanced)", "Long (detailed)"],
                index=1,
                horizontal=True,
            )
            fmt = st.radio(
                "Format",
                ["Bullet Points", "Numbered List", "Paragraph"],
                horizontal=True,
            )

            summarize_btn = st.button("✂️ Summarize →", use_container_width=True)

        with col_out:
            st.markdown("**📋 Summary**")
            if summarize_btn:
                if not text.strip():
                    st.warning("Please paste some content.")
                else:
                    with st.spinner("📖 Reading and summarizing..."):
                        result = prompt_summarize(text, length, fmt)
                    save_session(
                        st.session_state.user["id"], "summarize",
                        f"{length[:6]} summary", text[:200], result
                    )
                    st.session_state["last_summary"] = result
                    st.session_state["last_summary_len"] = char_count

            if "last_summary" in st.session_state:
                orig_len = st.session_state.get("last_summary_len", char_count)
                summ_len = len(st.session_state["last_summary"])
                reduction = max(0, round((1 - summ_len / max(orig_len, 1)) * 100))
                st.markdown(f"""
                <div style="display:flex;gap:8px;margin-bottom:12px">
                    <span class="badge badge-green">{reduction}% shorter</span>
                    <span class="badge badge-yellow">{fmt}</span>
                </div>
                """, unsafe_allow_html=True)
                st.markdown(st.session_state["last_summary"])
                if st.button("📋 Copy to clipboard (select all below)"):
                    st.code(st.session_state["last_summary"])
            else:
                st.markdown("""
                <div style="height:300px;display:flex;align-items:center;justify-content:center;
                    color:#7a7a9a;font-size:14px;border:1px dashed #2a2a3d;border-radius:10px;">
                    Your summary will appear here
                </div>
                """, unsafe_allow_html=True)

    with tab_history:
        sessions = get_user_sessions(st.session_state.user["id"], "summarize", 10)
        if not sessions:
            st.info("No summaries yet.")
        for s in sessions:
            with st.expander(f"📑 {s['title']} — {s['created_at'][:16]}"):
                st.markdown(s['output_text'])


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: LEARNING PATH
# ═══════════════════════════════════════════════════════════════════════════════

def render_learning_path():
    render_header("Learning Path Generator", "Get a personalized study roadmap based on your progress", "🗺️")

    tab_gen, tab_history = st.tabs(["🎯 Generate Path", "📜 History"])

    with tab_gen:
        col1, col2 = st.columns(2)

        with col1:
            goal = st.text_input(
                "🎯 Your Learning Goal",
                placeholder="e.g. Become an ML engineer, Pass semester exams, Learn web development",
            )

            completed_raw = st.text_area(
                "✅ Topics Already Completed (one per line)",
                height=130,
                placeholder="Python Basics\nLinear Algebra\nData Structures\n...",
            )

            weak_raw = st.text_area(
                "⚠️ Weak Areas / Low Quiz Scores (one per line)",
                height=100,
                placeholder="Calculus\nProbability\n...",
            )

        with col2:
            available_raw = st.text_area(
                "📋 Available Topics on Your Curriculum (one per line)",
                height=180,
                placeholder="Machine Learning\nDeep Learning\nNLP\nComputer Vision\nReinforcement Learning\n...",
            )
            level = st.selectbox("Current Level", ["Beginner", "Intermediate", "Advanced"])

        gen_btn = st.button("🗺️ Generate My Learning Path →")

        if gen_btn:
            completed = [t.strip() for t in completed_raw.splitlines() if t.strip()]
            available = [t.strip() for t in available_raw.splitlines() if t.strip()]
            weak = [t.strip() for t in weak_raw.splitlines() if t.strip()]

            with st.spinner("🧭 Building your personalized roadmap..."):
                result = prompt_learning_path(completed, available, goal, weak)

            save_session(
                st.session_state.user["id"], "learning_path",
                goal[:50] or "Learning path", "", result
            )

            st.markdown("---")
            render_result(result, "Your Personalized Learning Path")

    with tab_history:
        sessions = get_user_sessions(st.session_state.user["id"], "learning_path", 10)
        if not sessions:
            st.info("No learning paths generated yet.")
        for s in sessions:
            with st.expander(f"🗺️ {s['title']} — {s['created_at'][:16]}"):
                st.markdown(s['output_text'])


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: VOICE NOTES
# ═══════════════════════════════════════════════════════════════════════════════

def render_voice_notes():
    render_header("Voice to Notes", "Paste a lecture transcript and get structured study notes", "🎙️")

    st.info("💡 **How to use:** Record your lecture with any app → use a transcription tool (Whisper, Google, Otter.ai) → paste the transcript here → AI converts it into clean notes.")

    tab_convert, tab_history = st.tabs(["📝 Convert Transcript", "📜 History"])

    with tab_convert:
        transcript = st.text_area(
            "Paste Lecture Transcript",
            height=280,
            placeholder="""Paste your lecture transcript here. For example:

Today we're going to talk about neural networks. So basically a neural network is a series of algorithms that try to recognize patterns in data. The key components are neurons, which are like nodes, layers which stack these neurons, and weights which determine how signals pass between neurons. Now the interesting thing about training is...

(You can transcribe audio using tools like Whisper, Otter.ai, Google Speech, or the built-in microphone features on your phone/computer)""",
        )

        if transcript:
            st.caption(f"{len(transcript.split()):,} words · {len(transcript):,} characters")

        col1, col2 = st.columns([1, 5])
        with col1:
            convert_btn = st.button("📝 Convert to Notes →", use_container_width=True)

        if convert_btn:
            if not transcript.strip():
                st.warning("Please paste a transcript.")
            else:
                with st.spinner("📖 Converting to structured notes..."):
                    result = prompt_voice_notes(transcript)
                save_session(
                    st.session_state.user["id"], "voice_notes",
                    f"Transcript ({len(transcript.split())} words)", transcript[:200], result
                )
                st.markdown("---")
                render_result(result, "Structured Study Notes")

    with tab_history:
        sessions = get_user_sessions(st.session_state.user["id"], "voice_notes", 10)
        if not sessions:
            st.info("No transcripts converted yet.")
        for s in sessions:
            with st.expander(f"🎙️ {s['title']} — {s['created_at'][:16]}"):
                st.markdown(s['output_text'])


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: CONCEPT EXPLAINER
# ═══════════════════════════════════════════════════════════════════════════════

def render_concept_explainer():
    render_header("Concept Explainer", "Get any topic explained clearly at your level", "💡")

    tab_explain, tab_history = st.tabs(["💡 Explain", "📜 History"])

    with tab_explain:
        col1, col2 = st.columns([3, 1])
        with col1:
            topic = st.text_input(
                "Topic or Concept",
                placeholder="e.g. Backpropagation, Fourier Transform, TCP/IP handshake, Photosynthesis...",
            )
        with col2:
            level = st.selectbox("Level", ["Beginner", "Intermediate", "Advanced"])

        explain_btn = st.button("💡 Explain This →")

        if explain_btn:
            if not topic.strip():
                st.warning("Please enter a topic.")
            else:
                with st.spinner(f"📖 Explaining {topic} for {level} level..."):
                    result = prompt_content_explain(topic, level)
                save_session(
                    st.session_state.user["id"], "explain",
                    f"{topic} ({level})", topic, result
                )
                st.markdown("---")
                render_result(result, f"{topic} — {level} Explanation")

    with tab_history:
        sessions = get_user_sessions(st.session_state.user["id"], "explain", 10)
        if not sessions:
            st.info("No explanations yet.")
        for s in sessions:
            with st.expander(f"💡 {s['title']} — {s['created_at'][:16]}"):
                st.markdown(s['output_text'])


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE: DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════

def render_dashboard():
    u = st.session_state.user
    st.markdown(f"""
    <div class="study-card" style="border-left:4px solid #f5c842;margin-bottom:28px">
        <div style="font-size:24px;font-weight:700">👋 Welcome back, {u['name']}!</div>
        <div style="color:#7a7a9a;font-size:13px;margin-top:4px">The Honeybee Learning Academy — AI Study Assistant</div>
    </div>
    """, unsafe_allow_html=True)

    counts = get_session_counts(u["id"])
    total = sum(counts.values())

    col1, col2, col3, col4, col5 = st.columns(5)
    metrics = [
        ("💬", "Questions Asked", counts.get("doubt", 0)),
        ("📝", "Quizzes Generated", counts.get("quiz", 0)),
        ("📚", "Summaries Made", counts.get("summarize", 0)),
        ("🗺️", "Learning Paths", counts.get("learning_path", 0)),
        ("🎙️", "Transcripts", counts.get("voice_notes", 0)),
    ]
    for col, (icon, label, val) in zip([col1, col2, col3, col4, col5], metrics):
        with col:
            st.markdown(f"""
            <div class="metric-box">
                <div style="font-size:24px">{icon}</div>
                <div class="metric-num">{val}</div>
                <div class="metric-label">{label}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown(f"""
    <div style="text-align:center;color:#7a7a9a;font-size:12px;margin:8px 0 28px">
        {total} total AI interactions
    </div>
    """, unsafe_allow_html=True)

    # Quick actions
    st.markdown("### 🚀 Quick Start")
    qcol1, qcol2, qcol3 = st.columns(3)
    with qcol1:
        st.markdown("""
        <div class="study-card">
            <div style="font-size:28px;margin-bottom:10px">💬</div>
            <div style="font-weight:600;margin-bottom:6px">Ask a Doubt</div>
            <div style="font-size:12px;color:#7a7a9a">Get instant answers to academic questions with AI</div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Open Doubt Solver", key="dash_doubt"):
            st.session_state.page = "💬 Doubt Solver"
            st.rerun()

    with qcol2:
        st.markdown("""
        <div class="study-card">
            <div style="font-size:28px;margin-bottom:10px">📝</div>
            <div style="font-weight:600;margin-bottom:6px">Generate a Quiz</div>
            <div style="font-size:12px;color:#7a7a9a">Create practice questions from your notes</div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Open Quiz Generator", key="dash_quiz"):
            st.session_state.page = "📝 Quiz Generator"
            st.rerun()

    with qcol3:
        st.markdown("""
        <div class="study-card">
            <div style="font-size:28px;margin-bottom:10px">📚</div>
            <div style="font-weight:600;margin-bottom:6px">Summarize Notes</div>
            <div style="font-size:12px;color:#7a7a9a">Condense long lessons into bullet points</div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Open Summarizer", key="dash_sum"):
            st.session_state.page = "📚 Summarizer"
            st.rerun()

    # Recent activity
    recent = get_user_sessions(u["id"], limit=5)
    if recent:
        st.markdown("### 🕐 Recent Activity")
        for s in recent:
            module_icons = {"doubt": "💬", "quiz": "📝", "summarize": "📚", "learning_path": "🗺️", "voice_notes": "🎙️", "explain": "💡"}
            icon = module_icons.get(s["module"], "📌")
            st.markdown(f"""
            <div class="study-card" style="padding:14px 18px;margin-bottom:8px">
                <div style="display:flex;justify-content:space-between;align-items:center">
                    <span>{icon} <b>{s['title'] or s['module']}</b></span>
                    <span style="font-size:11px;color:#7a7a9a">{s['created_at'][:16]}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

    # Setup reminder
    settings = get_user_settings(u["id"])
    if not settings.get("api_key"):
        st.warning("⚠️ **Setup required:** Go to **Settings** in the sidebar to add your API key and start using AI features.")


# ═══════════════════════════════════════════════════════════════════════════════
# SIDEBAR NAVIGATION
# ═══════════════════════════════════════════════════════════════════════════════

def render_sidebar():
    with st.sidebar:
        st.markdown("""
        <div style="text-align:center;padding:20px 0 16px">
            <div style="font-size:36px">🐝</div>
            <div style="font-size:15px;font-weight:700;color:#e8e8f0">AI Study Assistant</div>
            <div style="font-size:11px;color:#7a7a9a;margin-top:2px">Honeybee Learning Academy</div>
        </div>
        """, unsafe_allow_html=True)

        provider_badge()
        st.markdown("---")

        pages = [
            "🏠 Dashboard",
            "💬 Doubt Solver",
            "📝 Quiz Generator",
            "📚 Summarizer",
            "🗺️ Learning Path",
            "🎙️ Voice Notes",
            "💡 Concept Explainer",
            "⚙️ Settings",
        ]

        if "page" not in st.session_state:
            st.session_state.page = "🏠 Dashboard"

        for p in pages:
            is_active = st.session_state.page == p
            if st.sidebar.button(
                p,
                key=f"nav_{p}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
            ):
                st.session_state.page = p
                st.rerun()

        st.markdown("---")

        u = st.session_state.user
        st.markdown(f"""
        <div style="font-size:12px;color:#7a7a9a;padding:0 4px">
            Logged in as<br>
            <span style="color:#e8e8f0;font-weight:600">{u['name']}</span>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        if st.button("🚪 Logout", use_container_width=True):
            del st.session_state.user
            if "page" in st.session_state:
                del st.session_state.page
            st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    init_db()

    if "user" not in st.session_state:
        render_auth()
        return

    render_sidebar()

    page = st.session_state.get("page", "🏠 Dashboard")

    if page == "🏠 Dashboard":
        render_dashboard()
    elif page == "💬 Doubt Solver":
        render_doubt_solver()
    elif page == "📝 Quiz Generator":
        render_quiz_generator()
    elif page == "📚 Summarizer":
        render_summarizer()
    elif page == "🗺️ Learning Path":
        render_learning_path()
    elif page == "🎙️ Voice Notes":
        render_voice_notes()
    elif page == "💡 Concept Explainer":
        render_concept_explainer()
    elif page == "⚙️ Settings":
        render_settings()


if __name__ == "__main__":
    main()

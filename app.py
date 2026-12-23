import streamlit as st
import pandas as pd
import json
import os
import requests
from datetime import datetime
from google import genai

# --- CONSTANTS & CONFIG ---
DB_FILE = 'job_tracker.json'
DEFAULT_MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')
THEME_COLORS = {
    "navy": "#0A192F",
    "slate": "#8892B0",
    "teal": "#64FFDA",
    "white": "#E6F1FF",
    "glass": "rgba(255, 255, 255, 0.05)"
}

st.set_page_config(page_title="Hired.AI | Portfolio Matcher", page_icon="🎯", layout="wide")

# --- CUSTOM UI ENGINE ---
def apply_custom_css():
    st.markdown(f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;800&display=swap');
    
    /* Global Styles */
    html, body, [class*="st-"] {{
        font-family: 'Inter', sans-serif;
        color: {THEME_COLORS['white']};
    }}
    .stApp {{
        background-color: {THEME_COLORS['navy']};
    }}
    
    /* Section Headers */
    .section-header {{
        border-bottom: 2px solid {THEME_COLORS['teal']};
        padding-bottom: 10px;
        margin-bottom: 25px;
        color: {THEME_COLORS['teal']};
        font-weight: 800;
        letter-spacing: 1px;
        text-transform: uppercase;
    }}
    
    /* Metrics Styling */
    [data-testid="stMetricValue"] {{ color: {THEME_COLORS['teal']}; font-weight: 800; }}
    [data-testid="stMetricLabel"] {{ color: {THEME_COLORS['slate']}; }}
    
    /* Glassmorphism Card */
    .glass-card {{
        background: {THEME_COLORS['glass']};
        border: 1px solid rgba(100, 255, 218, 0.2);
        border-radius: 15px;
        padding: 25px;
        backdrop-filter: blur(10px);
        margin-bottom: 20px;
    }}
    
    /* Portfolio Project Cards */
    .portfolio-card {{
        border-left: 4px solid {THEME_COLORS['teal']};
        background: rgba(136, 146, 176, 0.1);
        padding: 15px;
        border-radius: 0 10px 10px 0;
        margin: 10px 0;
    }}
    
    /* Sidebar Overrides */
    [data-testid="stSidebar"] {{
        background-color: #112240;
        border-right: 1px solid {THEME_COLORS['slate']};
    }}
    
    /* Button Styling */
    .stButton>button {{
        background-color: transparent;
        color: {THEME_COLORS['teal']};
        border: 1px solid {THEME_COLORS['teal']};
        border-radius: 5px;
        transition: all 0.3s;
    }}
    .stButton>button:hover {{
        background-color: rgba(100, 255, 218, 0.1);
        border: 1px solid {THEME_COLORS['teal']};
        transform: translateY(-2px);
    }}
    </style>
    """, unsafe_allow_html=True)

# --- DATA PERSISTENCE LAYER ---
def load_db():
    if not os.path.exists(DB_FILE):
        return []
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_to_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)
    st.toast("Database Synchronized", icon="💾")

# --- API INTEGRATIONS ---
@st.cache_data(ttl=3600)
def fetch_github_data(username):
    """Public, non-fork repositories. Raises on failure, so errors are never cached."""
    repos, page = [], 1
    while True:
        res = requests.get(
            f"https://api.github.com/users/{username}/repos",
            params={"sort": "updated", "per_page": 100, "page": page}, timeout=15)
        if res.status_code == 404:
            raise ValueError(f"GitHub user '{username}' was not found.")
        if res.status_code in (403, 429):
            raise ValueError("GitHub rate limit reached. Try again later.")
        res.raise_for_status()
        batch = res.json()
        repos += [{"name": r["name"], "desc": r["description"], "lang": r["language"],
                   "url": r["html_url"]} for r in batch if not r["fork"]]
        if len(batch) < 100:
            return repos
        page += 1

def build_prompt(repos, jd_text):
    return (
        "Select the 3 projects that best match the job description and write resume bullets.\n"
        "Use only facts in the project data. Never invent metrics, tools or results; "
        "write [add metric] where a number would help.\n"
        "For each project return: PROJECT: [Name] WHY: [Reason] BULLETS: [STAR bullets]\n\n"
        f"PROJECTS:\n{json.dumps(repos)}\n\nJOB DESCRIPTION:\n{jd_text}")

def generate_analysis(api_key, model, prompt):
    client = genai.Client(api_key=api_key)
    text = client.models.generate_content(model=model, contents=prompt).text
    if not text:
        raise ValueError("The model returned no text. Try again or change the model.")
    return text

# --- CORE UI COMPONENTS ---
def render_sidebar():
    with st.sidebar:
        st.markdown("<h2 style='color:#64FFDA;'>Hired.AI</h2>", unsafe_allow_html=True)
        st.caption("Management Consulting Edition")
        st.divider()
        st.session_state.gh_user = st.text_input("GitHub Username", value=st.session_state.get('gh_user', ''))
        st.session_state.api_key = st.text_input("Gemini API Key", type="password")
        st.session_state.model = st.text_input("Gemini Model", value=DEFAULT_MODEL)
        st.divider()
        st.markdown("### Guidance")
        st.info("Run `streamlit run app.py` to launch this dashboard locally.")

# --- MAIN APP LOGIC ---
def main():
    apply_custom_css()
    render_sidebar()
    
    # 1. Load and Prepare Data
    db_list = load_db()
    df = pd.DataFrame(db_list)
    
    # Global Metrics Calculation
    total_apps = len(db_list)
    interviews = len([x for x in db_list if x.get('Status') == 'Interviewing'])
    avg_match = sum([x.get('Match') or 0 for x in db_list]) / total_apps if total_apps > 0 else 0

    # Layout: Metrics Header
    m1, m2, m3 = st.columns(3)
    m1.metric("Total Applications", total_apps)
    m2.metric("Pipeline: Interviewing", interviews)
    m3.metric("Avg. Match Quality", f"{int(avg_match)}%")

    # Standardize Tab Names here
    tab_tracker, tab_matchmaker = st.tabs(["📊 PIPELINE TRACKER", "🎯 STRATEGIC MATCHER"])

    # --- TAB 1: TRACKER ---
    with tab_tracker:
        st.markdown('<div class="section-header">Application Pipeline</div>', unsafe_allow_html=True)
        
        # Glassmorphism Form
        with st.container():
            st.markdown('<div class="glass-card">', unsafe_allow_html=True)
            with st.form("new_app", clear_on_submit=True):
                c1, c2, c3 = st.columns([2, 2, 1])
                comp = c1.text_input("Organization")
                role = c2.text_input("Designation")
                date_input = c3.date_input("Applied On")
                
                c4, c5 = st.columns([2, 1])
                status = c4.selectbox("Pipeline Status", ["Applied", "Interviewing", "Offered", "Rejected", "Archived"])
                match_val = c5.slider("Self-Assessed Match %", 0, 100, 50)
                
                if st.form_submit_button("Log Strategic Entry"):
                    if comp and role:
                        new_entry = {
                            "Company": comp,
                            "Role": role,
                            "Date": str(date_input),
                            "Status": status,
                            "Match": match_val
                        }
                        db_list.append(new_entry)
                        save_to_db(db_list)
                        st.rerun()
                    else:
                        st.error("Organization and Designation are required.")
            st.markdown('</div>', unsafe_allow_html=True)

        # Advanced Data Grid
        if not df.empty:
            # FIX: Ensure the 'Date' column is converted to actual date objects for the UI
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"]).dt.date

            edited_df = st.data_editor(
                df,
                column_config={
                    "Match": st.column_config.ProgressColumn("Match Score", min_value=0, max_value=100, format="%d%%"),
                    "Status": st.column_config.SelectboxColumn("Status", options=["Applied", "Interviewing", "Offered", "Rejected", "Archived"]),
                    "Date": st.column_config.DateColumn("Applied Date", format="YYYY-MM-DD")
                },
                width="stretch",
                num_rows="dynamic",
                key="pipeline_editor"
            )
            
            if st.button("Commit Changes to Database"):
                # FIX: Convert back to string before saving to JSON
                final_df = edited_df.copy()
                # Rows added in the grid can have empty cells.
                final_df["Match"] = final_df["Match"].fillna(0).astype(int)
                final_df["Date"] = final_df["Date"].fillna(datetime.now().date()).astype(str)
                final_df = final_df.astype(object).where(final_df.notna(), None)
                save_to_db(final_df.to_dict('records'))
                st.rerun()
        else:
            st.info("No records found. Start by logging an application above.")

    # --- TAB 2: AI MATCHER ---
    with tab_matchmaker:
        st.markdown('<div class="section-header">Portfolio Alignment Engine</div>', unsafe_allow_html=True)
        
        col_in, col_out = st.columns([1, 1], gap="large")
        
        with col_in:
            st.markdown("### Opportunity Analysis")
            jd_text = st.text_area("Paste Target Job Description", height=400, placeholder="Identify core competencies...")
            analyze_btn = st.button("Execute Portfolio Analysis", type="primary", width="stretch")

        with col_out:
            st.markdown("### Tailored Output")
            if analyze_btn:
                if not st.session_state.get('api_key') or not st.session_state.get('gh_user'):
                    st.error("Missing Credentials in Sidebar")
                elif not jd_text.strip():
                    st.error("Paste a job description first")
                else:
                    with st.status("Initializing Strategic Match...", expanded=True) as status_box:
                        try:
                            st.write("📡 Fetching GitHub Repositories...")
                            repos = fetch_github_data(st.session_state.gh_user.strip())
                            if not repos:
                                raise ValueError("This GitHub user has no public repositories.")
                            st.write(f"🧠 Matching {len(repos)} repositories with Gemini...")
                            st.session_state.current_analysis = generate_analysis(
                                st.session_state.api_key, st.session_state.model,
                                build_prompt(repos, jd_text))
                            status_box.update(label="Analysis Complete!", state="complete", expanded=False)
                        except Exception as e:
                            st.session_state.pop('current_analysis', None)
                            status_box.update(label="Analysis failed", state="error")
                            st.error(str(e))

            # Kept in session state, so the export click (a rerun) doesn't clear it.
            if 'current_analysis' in st.session_state:
                st.markdown(st.session_state.current_analysis)
                st.download_button(
                    "📥 Export Strategy Brief (.md)",
                    data=st.session_state.current_analysis,
                    file_name=f"Strategy_Brief_{datetime.now().strftime('%Y%m%d')}.md",
                    width="stretch"
                )
            elif not analyze_btn:
                st.info("Awaiting input for strategic alignment...")

if __name__ == "__main__":
    main()

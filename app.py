import os
from pathlib import Path
from datetime import date, datetime, timedelta

import bcrypt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import (
    create_engine, String, Integer, Float, Date, DateTime, ForeignKey,
    select, func, delete
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

# ----------------------------- Configuration -----------------------------
st.set_page_config(
    page_title="Data | Hidden Cost",
    page_icon="💸",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).parent
SURVEY_PATH = ROOT / "survey_responses.csv"
ANALYSIS_PATH = ROOT / "survey_analysis.csv"
WEEKS_PER_MONTH = 4.345

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] {font-family:'DM Sans',sans-serif;}
.stApp {background:#0B1120;color:#E8EEF8;}
[data-testid="stHeader"] {background:rgba(11,17,32,.92);}
[data-testid="stSidebar"] {background:#101A2D;border-right:1px solid #23314A;}
[data-testid="stSidebar"] * {color:#E8EEF8;}
.block-container {padding-top:2rem;max-width:1450px;}
h1,h2,h3 {color:#F4F7FC!important;letter-spacing:-.4px;}
p, label, .stCaption {color:#A9B6CA;}
div[data-testid="stMetric"] {background:#131F33;border:1px solid #253550;padding:18px;border-radius:16px;}
div[data-testid="stMetricLabel"] {color:#9EADC3;}
div[data-testid="stMetricValue"] {color:#65D6A5;}
.stButton>button, .stFormSubmitButton>button {
 background:#35B982;color:#071A15;border:0;border-radius:10px;
 font-weight:700;min-height:42px;
}
.stButton>button:hover,.stFormSubmitButton>button:hover {background:#55D69C;color:#071A15;}
input, textarea, [data-baseweb="select"]>div {border-radius:9px!important;}
div[data-testid="stForm"] {background:#111C2F;border:1px solid #263650;padding:22px;border-radius:16px;}
div[data-testid="stDataFrame"] {border:1px solid #263650;border-radius:12px;}
hr {border-color:#253550;}
.hero {background:linear-gradient(120deg,#14243B,#122E35);border:1px solid #29465A;border-radius:20px;padding:28px 32px;margin-bottom:22px;}
.hero h1 {font-size:34px;margin-bottom:8px;}
.hero p {color:#B9C8D9;margin:0;}
.section-card {background:#131F33;border:1px solid #263650;border-radius:16px;padding:18px 20px;}
.small-muted {color:#9EADC3;font-size:13px;}
</style>
""", unsafe_allow_html=True)

# ----------------------------- Database -----------------------------
class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expense_date: Mapped[date] = mapped_column(Date)
    category: Mapped[str] = mapped_column(String(100))
    amount: Mapped[float] = mapped_column(Float)
    alternative_cost: Mapped[float] = mapped_column(Float)
    frequency: Mapped[float] = mapped_column(Float)
    time_saved: Mapped[float] = mapped_column(Float, default=0)
    reason: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

def get_database_url():
    url = None
    try:
        url = st.secrets.get("DATABASE_URL")
    except Exception:
        url = os.getenv("DATABASE_URL")
    if url:
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://") and "+psycopg2" not in url:
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return url, True
    return f"sqlite:///{ROOT / 'hidden_cost_local.db'}", False

@st.cache_resource
def get_db():
    url, is_cloud_db = get_database_url()
    engine = create_engine(url, pool_pre_ping=True, future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False), is_cloud_db

SessionLocal, CLOUD_DB = get_db()

# ----------------------------- Helpers -----------------------------
def load_csv(path):
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()

survey_df = load_csv(SURVEY_PATH)
analysis_df = load_csv(ANALYSIS_PATH)
if not analysis_df.empty and len(analysis_df) == len(survey_df):
    calc_cols = [
        "Estimated_Amount", "Frequency_Per_Week", "Estimated_Minutes_Saved",
        "Estimated_Monthly_Spending", "Estimated_Monthly_Time_Saved"
    ]
    for col in calc_cols:
        if col in analysis_df.columns:
            survey_df[col] = analysis_df[col]

def money(value):
    return f"{value:,.2f} EGP"

def fetch_user_expenses(user_id):
    with SessionLocal() as db:
        rows = db.scalars(
            select(Expense).where(Expense.user_id == user_id).order_by(Expense.expense_date.desc(), Expense.id.desc())
        ).all()
        records = [{
            "ID": r.id, "Date": r.expense_date, "Category": r.category,
            "Amount": r.amount, "Alternative Cost": r.alternative_cost,
            "Frequency": r.frequency, "Time Saved": r.time_saved, "Reason": r.reason
        } for r in rows]
    df = pd.DataFrame(records)
    if df.empty:
        return pd.DataFrame(columns=["ID","Date","Category","Amount","Alternative Cost","Frequency","Time Saved","Reason","Premium","Monthly Spending","Monthly Premium","Monthly Time Saved"])
    df["Premium"] = df["Amount"] - df["Alternative Cost"]
    df["Monthly Spending"] = df["Amount"] * df["Frequency"] * WEEKS_PER_MONTH
    df["Monthly Premium"] = df["Premium"] * df["Frequency"] * WEEKS_PER_MONTH
    df["Monthly Time Saved"] = df["Time Saved"] * df["Frequency"] * WEEKS_PER_MONTH / 60
    return df

def sign_up(email, password):
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            return False, "An account with this email already exists."
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        user = User(email=email, password_hash=hashed)
        db.add(user)
        db.commit()
        db.refresh(user)
        return True, user.id

def sign_in(email, password):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            return None
        try:
            if bcrypt.checkpw(password.encode("utf-8"), user.password_hash.encode("utf-8")):
                return {"id": user.id, "email": user.email}
        except ValueError:
            return None
    return None

def chart_layout(fig, height=330):
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#DCE6F4"),
        margin=dict(l=12,r=12,t=38,b=12), height=height,
        legend_title_text=""
    )
    return fig

def metric(label, value, help_text=None):
    st.metric(label, value, help=help_text)

# ----------------------------- Authentication -----------------------------
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    st.markdown("""
    <div class="hero">
      <h1>💸 Data | Hidden Cost</h1>
      <p>Understand your spending. Reveal the hidden cost of convenience. Make smarter choices.</p>
    </div>
    """, unsafe_allow_html=True)
    left, right = st.columns([1.05, 1], gap="large")
    with left:
        st.markdown("### Your money, made clearer.")
        st.write("Track everyday purchases, compare them with cheaper alternatives, and discover how small decisions add up.")
        st.markdown("""
        - **Personal dashboard** — see your spending at a glance.
        - **Private expense records** — your data belongs to your account.
        - **Smart insights** — understand your convenience premium.
        - **Research insights** — explore the university survey results.
        """)
        if not CLOUD_DB:
            st.warning("Local database mode is active. For a permanent shared online app, connect Supabase using DATABASE_URL as described in README.md.")
    with right:
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        mode = st.radio("Welcome", ["Log in", "Create account"], horizontal=True)
        with st.form("auth_form", clear_on_submit=False):
            email = st.text_input("Email address", placeholder="you@example.com").strip().lower()
            password = st.text_input("Password", type="password", placeholder="At least 8 characters")
            confirm = ""
            if mode == "Create account":
                confirm = st.text_input("Confirm password", type="password")
            submitted = st.form_submit_button("Continue", use_container_width=True)
        if submitted:
            if not email or "@" not in email:
                st.error("Please enter a valid email address.")
            elif len(password) < 8:
                st.error("Password must contain at least 8 characters.")
            elif mode == "Create account" and password != confirm:
                st.error("The passwords do not match.")
            elif mode == "Create account":
                ok, result = sign_up(email, password)
                if ok:
                    st.session_state.user = {"id": result, "email": email}
                    st.success("Account created. Welcome!")
                    st.rerun()
                else:
                    st.error(result)
            else:
                user = sign_in(email, password)
                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Incorrect email or password.")
        st.markdown('</div>', unsafe_allow_html=True)
    st.stop()

# ----------------------------- Logged-in app -----------------------------
user = st.session_state.user
expenses_df = fetch_user_expenses(user["id"])
total_spending = float(expenses_df["Monthly Spending"].sum()) if not expenses_df.empty else 0
total_premium = float(expenses_df["Monthly Premium"].sum()) if not expenses_df.empty else 0
total_time = float(expenses_df["Monthly Time Saved"].sum()) if not expenses_df.empty else 0

with st.sidebar:
    st.markdown("## 💸 DATA")
    st.caption("THE HIDDEN COST OF CONVENIENCE")
    st.divider()
    st.markdown(f"**Signed in as**  \n{user['email']}")
    page = st.radio(
        "WORKSPACE",
        ["Overview", "Add Expense", "My Expenses", "Insights", "Survey Results", "What-if Calculator"],
        label_visibility="visible"
    )
    st.divider()
    st.caption("Your personal records are isolated by account.")
    if st.button("Log out", use_container_width=True):
        st.session_state.user = None
        st.rerun()

# ----------------------------- Overview -----------------------------
if page == "Overview":
    st.markdown("""
    <div class="hero">
      <h1>Good to see you 👋</h1>
      <p>Your personal view of spending, convenience costs, and potential savings.</p>
    </div>
    """, unsafe_allow_html=True)
    st.subheader("Your monthly snapshot")
    a,b,c,d = st.columns(4)
    with a: metric("Monthly spending", money(total_spending))
    with b: metric("Convenience premium", money(total_premium))
    with c: metric("Time saved", f"{total_time:,.1f} hrs")
    with d: metric("Expense records", str(len(expenses_df)))
    st.divider()
    if expenses_df.empty:
        st.info("Your dashboard is ready. Add your first expense to see your personal insights here.")
        if st.button("＋ Add your first expense"):
            st.session_state.goto_add = True
            st.rerun()
    else:
        left,right = st.columns(2)
        with left:
            by_cat = expenses_df.groupby("Category", as_index=False)["Monthly Spending"].sum()
            fig = px.pie(by_cat, names="Category", values="Monthly Spending", hole=.62, title="Monthly spending by category")
            st.plotly_chart(chart_layout(fig), use_container_width=True)
        with right:
            by_cat = expenses_df.groupby("Category", as_index=False)["Monthly Premium"].sum()
            fig = px.bar(by_cat, x="Category", y="Monthly Premium", title="Convenience premium by category", color_discrete_sequence=["#35B982"])
            st.plotly_chart(chart_layout(fig), use_container_width=True)
        st.subheader("Latest activity")
        st.dataframe(expenses_df[["Date","Category","Amount","Alternative Cost","Premium","Reason"]].head(5), use_container_width=True, hide_index=True)

# ----------------------------- Add Expense -----------------------------
elif page == "Add Expense":
    st.title("Add a new expense")
    st.write("Record what you paid and compare it with a cheaper alternative.")
    with st.form("add_expense", clear_on_submit=True):
        c1,c2 = st.columns(2)
        with c1:
            expense_date = st.date_input("Date", value=date.today())
            category = st.selectbox("Category", ["Coffee and Drinks","Food Delivery","Delivery Fees","Subscriptions","Transportation","Shopping","Entertainment","Other"])
            amount = st.number_input("Actual amount (EGP)", min_value=0.0, value=0.0, step=5.0)
            alternative = st.number_input("Cheaper alternative cost (EGP)", min_value=0.0, value=0.0, step=5.0)
        with c2:
            frequency = st.number_input("Purchases per week", min_value=0.0, value=1.0, step=1.0)
            time_saved = st.number_input("Time saved per purchase (minutes)", min_value=0.0, value=0.0, step=5.0)
            reason = st.selectbox("Reason", ["Convenience","Lack of Time","Comfort","Habit","Quality","Other"])
        st.caption("Monthly estimates use 4.345 weeks per month.")
        save = st.form_submit_button("Save expense", use_container_width=True)
    if save:
        if amount <= 0:
            st.error("Enter an amount greater than zero.")
        elif alternative > amount:
            st.error("The alternative cost cannot be greater than the actual amount.")
        elif frequency <= 0:
            st.error("Purchases per week must be greater than zero.")
        else:
            with SessionLocal() as db:
                db.add(Expense(
                    user_id=user["id"], expense_date=expense_date, category=category,
                    amount=amount, alternative_cost=alternative, frequency=frequency,
                    time_saved=time_saved, reason=reason
                ))
                db.commit()
            st.success(f"Saved. Your convenience premium per purchase is {money(amount-alternative)}.")
            st.rerun()

# ----------------------------- My Expenses -----------------------------
elif page == "My Expenses":
    st.title("My expenses")
    st.write("Only records saved under your account appear here.")
    if expenses_df.empty:
        st.info("No expenses yet. Add your first record to get started.")
    else:
        c1,c2 = st.columns([1,1])
        with c1:
            categories = ["All"] + sorted(expenses_df["Category"].dropna().unique().tolist())
            chosen = st.selectbox("Filter by category", categories)
        with c2:
            search = st.text_input("Search reason or category")
        shown = expenses_df.copy()
        if chosen != "All":
            shown = shown[shown["Category"] == chosen]
        if search:
            shown = shown[
                shown["Category"].str.contains(search, case=False, na=False) |
                shown["Reason"].str.contains(search, case=False, na=False)
            ]
        st.dataframe(
            shown[["ID","Date","Category","Amount","Alternative Cost","Premium","Frequency","Time Saved","Reason"]],
            use_container_width=True, hide_index=True
        )
        st.caption(f"{len(shown)} record(s) shown.")
        with st.expander("Delete an expense"):
            ids = shown["ID"].tolist()
            if ids:
                selected_id = st.selectbox("Choose record ID", ids)
                confirm_delete = st.checkbox("I confirm I want to permanently delete this record.")
                if st.button("Delete selected expense", disabled=not confirm_delete):
                    with SessionLocal() as db:
                        db.execute(delete(Expense).where(Expense.id == int(selected_id), Expense.user_id == user["id"]))
                        db.commit()
                    st.success("Expense deleted.")
                    st.rerun()

# ----------------------------- Insights -----------------------------
elif page == "Insights":
    st.title("Your spending insights")
    if expenses_df.empty:
        st.info("Add expenses to unlock your personal insights.")
    else:
        c1,c2,c3 = st.columns(3)
        c1.metric("Average premium per purchase", money(expenses_df["Premium"].mean()))
        c2.metric("Highest premium category", str(expenses_df.groupby("Category")["Monthly Premium"].sum().idxmax()))
        c3.metric("Estimated yearly premium", money(total_premium*12))
        st.divider()
        monthly = expenses_df.groupby("Category", as_index=False).agg(
            Spending=("Monthly Spending","sum"), Premium=("Monthly Premium","sum")
        )
        fig = px.bar(monthly, x="Category", y=["Spending","Premium"], barmode="group", title="Monthly spending vs. convenience premium", color_discrete_sequence=["#4D83D6","#35B982"])
        st.plotly_chart(chart_layout(fig, 390), use_container_width=True)
        st.subheader("Potential opportunities")
        top = monthly.sort_values("Premium", ascending=False)
        for _, row in top.head(3).iterrows():
            st.markdown(f"**{row['Category']}** — estimated monthly convenience premium: **{money(float(row['Premium']))}**")
        st.caption("These estimates are based on the purchase frequency you entered.")

# ----------------------------- Survey Results -----------------------------
elif page == "Survey Results":
    st.title("University survey analysis")
    st.write("Shared research results. These survey responses are not linked to any user's personal expenses.")
    if survey_df.empty:
        st.warning("Survey data files are missing. Add survey_responses.csv and survey_analysis.csv beside app.py.")
    else:
        st.metric("Survey respondents", len(survey_df))
        if "age_group" in survey_df:
            a,b = st.columns(2)
            with a:
                counts = survey_df["age_group"].fillna("Not specified").value_counts().rename_axis("Age group").reset_index(name="Responses")
                fig = px.bar(counts, x="Age group", y="Responses", title="Respondent age groups", color_discrete_sequence=["#35B982"])
                st.plotly_chart(chart_layout(fig), use_container_width=True)
            with b:
                col = "would_use_savings_app"
                if col in survey_df:
                    counts = survey_df[col].fillna("Not specified").value_counts().rename_axis("Answer").reset_index(name="Responses")
                    fig = px.pie(counts, names="Answer", values="Responses", hole=.55, title="Interest in using a savings app")
                    st.plotly_chart(chart_layout(fig), use_container_width=True)
        if "spending_categories" in survey_df:
            vals = survey_df["spending_categories"].dropna().astype(str).str.split(r"\s*,\s*").explode().str.strip()
            vals = vals[vals.ne("")]
            if not vals.empty:
                counts = vals.value_counts().rename_axis("Category").reset_index(name="Responses")
                fig = px.bar(counts, x="Category", y="Responses", title="Most common spending categories", color_discrete_sequence=["#4D83D6"])
                st.plotly_chart(chart_layout(fig), use_container_width=True)
        analysis_cols = ["Estimated_Amount","Estimated_Monthly_Spending","Estimated_Monthly_Time_Saved"]
        available = [c for c in analysis_cols if c in survey_df]
        if available:
            st.subheader("Week 2 estimated analysis")
            cols = st.columns(len(available))
            labels = {
                "Estimated_Amount":"Average estimated purchase",
                "Estimated_Monthly_Spending":"Average monthly spending",
                "Estimated_Monthly_Time_Saved":"Average monthly time saved (hours)"
            }
            for box,col in zip(cols,available):
                series = pd.to_numeric(survey_df[col], errors="coerce").dropna()
                value = float(series.mean()) if not series.empty else 0
                suffix = " hrs" if "Time_Saved" in col else " EGP"
                box.metric(labels.get(col,col), f"{value:,.2f}{suffix}")
        with st.expander("View survey responses"):
            st.dataframe(survey_df, use_container_width=True, hide_index=True)

# ----------------------------- What-if Calculator -----------------------------
elif page == "What-if Calculator":
    st.title("What-if savings calculator")
    st.write("See how changing your buying habits could reduce your convenience costs.")
    c1,c2 = st.columns(2)
    with c1:
        current_frequency = st.number_input("Current purchases per week", min_value=0, value=5, step=1)
        premium = st.number_input("Extra cost per purchase (EGP)", min_value=0.0, value=65.0, step=5.0)
    with c2:
        new_frequency = st.number_input("New purchases per week", min_value=0, value=2, step=1)
        st.caption("Keep the convenience you value while reducing unnecessary extra spending.")
    if new_frequency > current_frequency:
        st.warning("Your new frequency is higher than your current frequency, so this change does not create savings.")
    else:
        weekly = (current_frequency-new_frequency)*premium
        monthly = weekly*WEEKS_PER_MONTH
        yearly = monthly*12
        a,b,c = st.columns(3)
        a.metric("Weekly savings", money(weekly))
        b.metric("Monthly savings", money(monthly))
        c.metric("Yearly savings", money(yearly))
        fig = go.Figure(go.Bar(x=["Weekly","Monthly","Yearly"], y=[weekly,monthly,yearly], marker_color="#35B982"))
        fig.update_layout(title="Your potential savings", yaxis_title="EGP")
        st.plotly_chart(chart_layout(fig, 300), use_container_width=True)

st.divider()
st.markdown("<div style='text-align:center;color:#8797AD;font-size:12px;padding:8px'>DATA | HIDDEN COST · Know what you spend. Understand what you gain.</div>", unsafe_allow_html=True)

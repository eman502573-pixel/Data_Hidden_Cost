# Data | Hidden Cost — New Streamlit App

A fresh Streamlit application with account registration/login, private expense records, a dashboard, personal insights, a what-if calculator, and shared university survey analysis.

## Project files

- `app.py` — complete application
- `survey_responses.csv` — the 62 survey responses
- `survey_analysis.csv` — Week 2 calculated analysis
- `requirements.txt` — Python dependencies

Your old personal `expenses.csv` is intentionally **not imported**. Every new account starts with an empty personal expense list.

## 1. Run locally

Python 3.10+ is recommended.

```bash
python -m venv .venv
```

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

Without a `DATABASE_URL`, the app uses a local SQLite database file named `hidden_cost_local.db`.

## 2. Set up permanent online storage with Supabase

For Streamlit Community Cloud, use a hosted PostgreSQL database. Supabase is one option.

1. Create a project at https://supabase.com/
2. Open **Project Settings → Database → Connection string**.
3. Copy the PostgreSQL connection string. Prefer the Session pooler connection string if your deployment environment needs IPv4 compatibility. Use the connection string format accepted by SQLAlchemy/psycopg2.
4. In Streamlit Community Cloud, open your app → **Settings → Secrets**.
5. Add:

```toml
DATABASE_URL = "postgresql://postgres.PROJECT_REF:YOUR_DATABASE_PASSWORD@HOST:5432/postgres"
```

Use your actual connection string from Supabase. Do not share it publicly or commit it to GitHub.

6. Save secrets and reboot/redeploy the Streamlit app.

The app creates its `users` and `expenses` tables automatically on first start. Keep the database password only in Streamlit Secrets, never in `app.py` or GitHub.

## 3. Deploy on Streamlit Community Cloud

1. Upload `app.py`, `requirements.txt`, `survey_responses.csv`, and `survey_analysis.csv` to the root of a GitHub repository.
2. In Streamlit Community Cloud, create an app from that repository.
3. Set **Main file path** to `app.py`.
4. Deploy.
5. Add `DATABASE_URL` under app Secrets as described above, then reboot.

## Important privacy notes

- Expense reads, inserts, and deletes are always filtered by the authenticated account's internal user ID.
- Passwords are stored as bcrypt hashes, not plain text.
- Survey files are shared research data, intentionally visible to all users.
- Use a strong unique database password and keep Streamlit Secrets private.
- This starter app does not include email verification or password reset. Add those before using it for a large public audience.
- Back up your Supabase database periodically.

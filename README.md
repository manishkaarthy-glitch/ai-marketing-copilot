# AI Marketing Copilot

A multi-user web app that tells a marketer **where to spend their next ad dollars**, and why.

- **Python** does all the money math: cost per outcome, spend caps, remaining budget, refund/uninstall limits.
- **Gemini** explains the strategy and suggests creative changes and A/B tests.
- **Supabase** handles login, the database, and private storage for ad images/videos. Each user only sees their own data (Row-Level Security).

```
frontend/  React + Vite + Tailwind website (what users see)
backend/   FastAPI Python server (AI engine + financial guardrails)
supabase/  Database schema (tables, security policies, storage bucket)
```

---

## 1. One-time setup

You need **Python 3.15** and **Node.js** installed.

### Backend

```powershell
cd marketing-strategist-saas\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env      # then fill in the values (see below)
```

`backend/.env` needs:

| Variable | What it is |
|---|---|
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_ANON_KEY` | The public "anon" key from Supabase (safe for browsers; RLS protects data) |
| `GEMINI_API_KEY` | Your Gemini API key from Google AI Studio (keep this secret) |
| `GEMINI_MODEL` | Main model, default `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODELS` | Backup model used if the main one is overloaded, default `gemini-3.1-flash-lite` |
| `FRONTEND_ORIGIN` | Website address allowed to call the API |

### Frontend

```powershell
cd marketing-strategist-saas\frontend
npm.cmd install
copy .env.example .env      # set VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_API_BASE_URL
```

> On Windows PowerShell, use `npm.cmd` instead of `npm` (plain `npm` is blocked by the default script policy).

---

## 2. Start the app (two terminals)

**Terminal 1: backend**

```powershell
cd marketing-strategist-saas\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Check it: open http://localhost:8000/api/health. Interactive API docs are at http://localhost:8000/docs.

**Terminal 2: frontend**

```powershell
cd marketing-strategist-saas\frontend
npm.cmd run dev
```

Open http://localhost:5173.

---

## 3. Using it

1. **Create an account** (email + password) and sign in.
2. On the Workspace, click **Load 3 Demo Campaigns (1-Click)** to get Starbucks, IKEA, and CHAGEE sample data.
3. Click **Run AI Decision** on a campaign. The recommended preset fills in automatically.
4. Click **Run AI Marketing Copilot** to see:
   - the budget split chart and the unallocated reserve
   - the PASS / WARN self-audit
   - the per-ad metrics table
   - creative and A/B test suggestions
   - the cited evidence
   - **Export Official CSV**
5. For your own data, click **New Custom Campaign**. Then add scopes, ads, deliveries, and reports with the forms, or bulk-upload CSVs (blank templates are on the CSV tab). You can also upload `.jpg` / `.mp4` creatives.

> If Gemini is unavailable (no key, overloaded, or quota used up), the app still returns a safe plan from the deterministic Python engine and marks it **WARN**.

---

## 4. Tests

```powershell
cd marketing-strategist-saas\backend
.\.venv\Scripts\python.exe -m pytest -v

cd ..\frontend
npm.cmd run build
```

The backend tests use an in-memory fake database and never call Gemini, so they are free and work offline.

---

## 5. Security notes

- `backend/.env` holds your Gemini key and is git-ignored. Never commit it.
- The Supabase anon key is designed to be public. Data is protected by Row-Level Security (`auth.uid() = user_id`) on every table and on the `ad-media` storage bucket.
- Users can optionally paste their **own** Gemini key in Decision Studio. It's sent only in the request header and is never saved.

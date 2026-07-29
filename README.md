# ══════════════════════════════════════════════════════════════════════════════
#  NutriGuide AI — Deployment & Setup Guide
#  AI-Powered Nutrition Agent · Flask + IBM Watsonx Granite
# ══════════════════════════════════════════════════════════════════════════════

# 🥗 NutriGuide AI — Deployment Guide

## Project Structure

```
NutritionAgent/
├── app.py                  ← Flask backend + Watsonx.ai integration
├── requirements.txt        ← Python dependencies
├── .env.example            ← Environment variable template
├── .env                    ← YOUR secrets (never commit)
├── README.md               ← This file
├── templates/
│   └── index.html          ← Full responsive frontend (Bootstrap 5)
└── static/
    ├── style.css           ← Dark/light theme, animations, responsive CSS
    └── app.js              ← Chat, BMI, dashboard, family profile JS
```

---

## 1 — IBM Cloud Setup

### 1.1 Create an IBM Cloud Account
- Visit https://cloud.ibm.com and sign up (free tier available)

### 1.2 Get Watsonx.ai API Key
1. Log in to https://cloud.ibm.com
2. Go to **Manage → Access (IAM) → API keys**
3. Click **Create → IBM Cloud API key**
4. Copy the key (shown only once)

### 1.3 Create a Watsonx.ai Project
1. Go to https://dataplatform.cloud.ibm.com/wx/home
2. Click **New project → Create an empty project**
3. Name it (e.g. `NutriGuide-AI`) and save
4. Copy the **Project ID** from **Manage → General → Details**

---

## 2 — Local Development Setup

### 2.1 Python & virtual environment
```bash
# Requires Python 3.9+
python --version

# Create venv
python -m venv venv

# Activate (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Activate (macOS / Linux)
source venv/bin/activate
```

### 2.2 Install dependencies
```bash
pip `install` -r requirements.txt
```

### 2.3 Configure environment
```bash
# Copy the example file
cp .env.example .env

# Edit .env with your actual values
# WATSONX_API_KEY=your_ibm_cloud_api_key_here
# WATSONX_PROJECT_ID=your_project_id_here
# FLASK_SECRET_KEY=some_random_secret_string
```

### 2.4 Run locally
```bash
python app.py
```
Open http://localhost:5000 in your browser.

---

## 3 — AGENT_INSTRUCTIONS — Customise the Agent

Edit the values in your `.env` file to change the agent's behaviour instantly
(no code changes needed):

| Variable             | Options                                              | Default           |
|----------------------|------------------------------------------------------|-------------------|
| `AGENT_NAME`         | Any string                                           | NutriGuide AI     |
| `AGENT_TONE`         | `professional` / `friendly` / `motivational` / `clinical` | friendly     |
| `DIET_SPECIALIZATION`| `general` / `vegan` / `vegetarian` / `keto` / `diabetic` / `ayurvedic` / `indian-regional` / `heart-healthy` | indian-regional |
| `LANGUAGE_STYLE`     | `concise` / `detailed` / `bullet-points`            | bullet-points     |
| `INDIAN_FOOD_PREFS`  | `true` / `false`                                    | true              |
| `CALORIE_SYSTEM`     | `metric` / `imperial`                               | metric            |1
| `MAX_FAMILY_SIZE`    | 1–20                                                | 8                 |
| `RESPONSE_LANGUAGE`  | `english` / `hindi-mix`                             | english           |
| `WATSONX_MODEL_ID`   | See model list below                                | granite-13b-instruct-v2 |

### Supported Granite / Watsonx Models
```
ibm/granite-13b-instruct-v2      ← Recommended (fast, accurate)
ibm/granite-20b-multilingual     ← Better for Hindi-mix responses
ibm/granite-3-8b-instruct        ← Smaller, lower latency
meta-llama/llama-3-70b-instruct  ← High quality, slower
```

---

## 4 — Production Deployment

### 4.1 Gunicorn (Linux / macOS)
```bash
gunicorn --workers 2 --bind 0.0.0.0:5000 --timeout 120 app:app
```

### 4.2 IBM Code Engine (Recommended for Watsonx projects)
```bash
# Install IBM Cloud CLI
# https://cloud.ibm.com/docs/cli

ibmcloud login --apikey YOUR_API_KEY

# Create Code Engine project
ibmcloud ce project create --name nutriguide-ai
ibmcloud ce project select --name nutriguide-ai

# Deploy from source
ibmcloud ce application create \
  --name nutriguide-app \
  --build-source . \
  --env WATSONX_API_KEY=your_key \
  --env WATSONX_PROJECT_ID=your_project_id \
  --env FLASK_SECRET_KEY=your_secret \
  --port 5000 \
  --min-scale 1
```

### 4.3 Docker
```dockerfile
# Dockerfile (create in project root)
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["gunicorn","--workers","2","--bind","0.0.0.0:5000","app:app"]
```
```bash
docker build -t nutriguide-ai .
docker run -p 5000:5000 --env-file .env nutriguide-ai
```

### 4.4 Render / Railway / Fly.io
Set the following environment variables in the platform dashboard:
- `WATSONX_API_KEY`
- `WATSONX_PROJECT_ID`
- `WATSONX_URL`
- `FLASK_SECRET_KEY`
- Start command: `gunicorn app:app`

---

## 5 — API Reference

| Endpoint                    | Method | Description                          |
|-----------------------------|--------|--------------------------------------|
| `/`                         | GET    | Main web UI                          |
| `/api/health`               | GET    | Health check + agent config          |
| `/api/chat`                 | POST   | Chat with the AI agent               |
| `/api/bmi`                  | POST   | Calculate BMI                        |
| `/api/tdee`                 | POST   | Calculate BMR + TDEE + macros        |
| `/api/generate_meal_plan`   | POST   | Generate 7-day meal plan             |
| `/api/analyze_meal`         | POST   | Analyse meal nutrition               |
| `/api/family_nutrition`     | POST   | Generate family nutrition plan       |
| `/api/meal_macros`          | POST   | Quick macro lookup (Indian meals DB) |
| `/api/clear_chat`           | POST   | Clear session chat history           |

### Example: Chat API
```bash
curl -X POST http://localhost:5000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Give me a high-protein vegetarian breakfast idea"}'
```

### Example: BMI API
```bash
curl -X POST http://localhost:5000/api/bmi \
  -H "Content-Type: application/json" \
  -d '{"weight": 70, "height": 170}'
```

---

## 6 — Security Checklist

- [x] API key stored in `.env` — never in code
- [x] `.env` added to `.gitignore`
- [x] Safety rules always enabled (cannot be disabled)
- [x] Medical disclaimer auto-injected for medical conditions
- [x] Input validation on all API endpoints
- [x] Session-based chat history (server-side, last 20 turns)
- [x] CORS enabled (restrict origin in production)
- [ ] Set `FLASK_DEBUG=false` in production
- [ ] Use HTTPS in production
- [ ] Restrict CORS to your domain in production

---

## 7 — .gitignore (recommended)

```
.env
venv/
__pycache__/
*.pyc
*.pyo
.DS_Store
*.egg-info/
dist/
```

---

## Troubleshooting

### `WMLClientError: 401 Unauthorized`
→ Check your `WATSONX_API_KEY` — ensure it's active and has Watsonx.ai access.

### `Project not found`
→ Verify `WATSONX_PROJECT_ID` matches your Watsonx.ai project exactly.

### Slow responses
→ Switch to `ibm/granite-3-8b-instruct` for faster inference.
→ Reduce `MAX_NEW_TOKENS` in `app.py` (line ~70).

### `ModuleNotFoundError: ibm_watsonx_ai`
→ Run `pip install ibm-watsonx-ai` in your activated venv.

---

*Built with ❤️ using Flask · IBM Watsonx.ai · Granite Models · Bootstrap 5*

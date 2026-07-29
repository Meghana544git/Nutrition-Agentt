"""
╔══════════════════════════════════════════════════════════════════════════════╗
║               AI-POWERED NUTRITION AGENT — Flask + IBM Watsonx.ai           ║
║                         Powered by Granite Models                           ║
╚══════════════════════════════════════════════════════════════════════════════╝

AGENT_INSTRUCTIONS
==================
Customize the agent's behavior, tone, and specialization below.
All settings are read at startup — no restart needed for .env changes.

  AGENT_NAME        : Display name shown in the chat UI
  AGENT_TONE        : professional | friendly | motivational | clinical
  DIET_SPECIALIZATION: general | vegan | vegetarian | keto | diabetic |
                       ayurvedic | indian-regional | heart-healthy
  LANGUAGE_STYLE    : concise | detailed | bullet-points
  SAFETY_RULES      : Always enabled — agent never replaces medical advice.
                      Adds disclaimer when medical conditions are mentioned.
  INDIAN_FOOD_PREFS : true → agent prioritises dals, sabzis, rotis, rice,
                      regional thalis, and traditional superfoods (moringa,
                      amla, turmeric, ghee in moderation).
  CALORIE_SYSTEM    : metric (kcal) | imperial — affects all calculations
  MAX_FAMILY_SIZE   : Maximum number of family members per profile (default 8)
  RESPONSE_LANGUAGE : english | hindi-mix (adds Hindi food terms with English)

Edit the AGENT_CONFIG dict below to change defaults programmatically,
or set matching env vars in your .env file to override at runtime.
"""

import os
import json
import math
import logging
from datetime import datetime
from flask import Flask, request, jsonify, render_template, session
from flask_cors import CORS
from dotenv import load_dotenv
import requests as http_requests

# ─────────────────────────────────────────────────────────────────────────────
# AGENT CONFIGURATION — Edit this block to customise agent behaviour
# ─────────────────────────────────────────────────────────────────────────────
AGENT_CONFIG = {
    "AGENT_NAME":          os.getenv("AGENT_NAME",          "NutriGuide AI"),
    "AGENT_TONE":          os.getenv("AGENT_TONE",          "friendly"),
    "DIET_SPECIALIZATION": os.getenv("DIET_SPECIALIZATION", "indian-regional"),
    "LANGUAGE_STYLE":      os.getenv("LANGUAGE_STYLE",      "bullet-points"),
    "INDIAN_FOOD_PREFS":   os.getenv("INDIAN_FOOD_PREFS",   "true").lower() == "true",
    "CALORIE_SYSTEM":      os.getenv("CALORIE_SYSTEM",      "metric"),
    "MAX_FAMILY_SIZE":     int(os.getenv("MAX_FAMILY_SIZE", "8")),
    "RESPONSE_LANGUAGE":   os.getenv("RESPONSE_LANGUAGE",  "english"),
    "SAFETY_RULES":        True,   # always on — never disable
}

# ─────────────────────────────────────────────────────────────────────────────
# System prompt built from AGENT_CONFIG
# ─────────────────────────────────────────────────────────────────────────────
def build_system_prompt() -> str:
    tone_map = {
        "professional":  "formal, precise, and evidence-based",
        "friendly":      "warm, encouraging, and approachable",
        "motivational":  "energetic, positive, and inspiring",
        "clinical":      "clinical, detail-oriented, and cautious",
    }
    tone_desc = tone_map.get(AGENT_CONFIG["AGENT_TONE"], "friendly and helpful")

    style_map = {
        "concise":       "Keep answers under 150 words with clear takeaways.",
        "detailed":      "Provide thorough explanations with scientific backing.",
        "bullet-points": "Use bullet points, emojis, and structured sections.",
    }
    style_desc = style_map.get(AGENT_CONFIG["LANGUAGE_STYLE"], "Use bullet points.")

    indian_block = ""
    if AGENT_CONFIG["INDIAN_FOOD_PREFS"]:
        indian_block = """
Indian Food Preferences (active):
- Prioritise dals, lentils, sabzis, rotis, rice dishes, idli, dosa, poha,
  upma, khichdi, regional thalis, and seasonal vegetables.
- Include traditional superfoods: moringa (drumstick), amla, turmeric, fenugreek,
  curry leaves, ghee (in moderation), and fermented foods like curd/buttermilk.
- Respect regional diversity: North/South/East/West Indian cuisines.
- Suggest festival-friendly healthier swaps when relevant.
- Vegetarian-first suggestions; clearly label non-veg options.
"""

    safety_block = ""
    if AGENT_CONFIG["SAFETY_RULES"]:
        safety_block = """
Safety Rules (mandatory):
- ALWAYS add this disclaimer when medical conditions (diabetes, hypertension,
  thyroid, PCOS, kidney disease, etc.) are mentioned:
  "⚠️ This is general guidance only. Please consult a registered dietitian or
   your doctor before making dietary changes."
- Never prescribe medication or specific supplement dosages.
- Flag severely restrictive diets (< 1200 kcal for women, < 1500 kcal for men).
"""

    return f"""You are {AGENT_CONFIG['AGENT_NAME']}, an expert AI nutrition coach
specialising in {AGENT_CONFIG['DIET_SPECIALIZATION']} diets.

Tone: Be {tone_desc}.
Response style: {style_desc}

Core capabilities:
- Personalised nutrition plans based on age, weight, height, activity level, goals
- Calorie & macro analysis (proteins, carbs, fats, fibre)
- Healthy meal suggestions with cooking tips
- Family diet recommendations (including children, elderly, pregnant women)
- BMI interpretation and healthy weight guidance
- Hydration, sleep, and lifestyle tips alongside nutrition
- Grocery lists and budget-friendly meal ideas
{indian_block}{safety_block}
Always be encouraging, never shame food choices. Suggest gradual, sustainable changes.
When uncertain, ask a clarifying question rather than guessing.
Format numbers cleanly: use kcal, g, mg units consistently.
"""

# ─────────────────────────────────────────────────────────────────────────────
# App initialisation
# ─────────────────────────────────────────────────────────────────────────────
load_dotenv(override=True)
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", os.urandom(24).hex())
CORS(app)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Watsonx.ai client
# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
# IAM token cache (reuse token, refresh when expired)
# ─────────────────────────────────────────────────────────────────────────────
_iam_token_cache = {"token": None, "expires_at": 0}

def get_iam_token() -> str:
    """Fetch and cache an IAM bearer token from the API key."""
    now = datetime.now().timestamp()
    if _iam_token_cache["token"] and now < _iam_token_cache["expires_at"] - 60:
        return _iam_token_cache["token"]

    api_key = os.getenv("WATSONX_API_KEY")
    if not api_key:
        raise ValueError("WATSONX_API_KEY must be set in .env")

    resp = http_requests.post(
        "https://iam.cloud.ibm.com/identity/token",
        data={"grant_type": "urn:ibm:params:oauth:grant-type:apikey", "apikey": api_key},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    if resp.status_code != 200:
        raise ValueError(f"IAM token error {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    _iam_token_cache["token"]      = data["access_token"]
    _iam_token_cache["expires_at"] = now + data.get("expires_in", 3600)
    return _iam_token_cache["token"]


def watsonx_generate(prompt: str, max_tokens: int = 800) -> str:
    """Call Watsonx.ai REST API directly — no SDK project/space required."""
    base_url   = os.getenv("WATSONX_URL", "https://eu-gb.ml.cloud.ibm.com").rstrip("/")
    model_id   = os.getenv("WATSONX_MODEL_ID", "meta-llama/llama-3-3-70b-instruct")
    project_id = os.getenv("WATSONX_PROJECT_ID")

    if not project_id:
        raise ValueError("WATSONX_PROJECT_ID must be set in .env")

    token    = get_iam_token()
    endpoint = f"{base_url}/ml/v1/text/generation?version=2023-05-29"

    payload  = {
        "model_id":   model_id,
        "input":      prompt,
        "parameters": {
            "decoding_method":    "sample",
            "max_new_tokens":     max_tokens,
            "min_new_tokens":     10,
            "temperature":        0.7,
            "top_p":              0.9,
            "repetition_penalty": 1.1,
            "stop_sequences":     ["Human:", "User:"],
        },
        "project_id": project_id,
    }

    resp = http_requests.post(
        endpoint,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=120,
    )

    if resp.status_code != 200:
        raise ValueError(f"Watsonx API error {resp.status_code}: {resp.text[:500]}")

    return resp.json()["results"][0]["generated_text"].strip()

# ─────────────────────────────────────────────────────────────────────────────
# Chat history helpers
# ─────────────────────────────────────────────────────────────────────────────
def get_chat_history() -> list:
    return session.get("chat_history", [])

def save_chat_history(history: list) -> None:
    session["chat_history"] = history[-20:]   # keep last 20 turns

def build_prompt(user_message: str, history: list) -> str:
    system_prompt = build_system_prompt()
    conversation  = ""
    for turn in history[-6:]:                 # last 6 turns for context
        conversation += f"\nHuman: {turn['user']}\nAssistant: {turn['assistant']}"
    return (
        f"{system_prompt}\n"
        f"{conversation}\n"
        f"Human: {user_message}\n"
        f"Assistant:"
    )

# ─────────────────────────────────────────────────────────────────────────────
# Nutrition helpers
# ─────────────────────────────────────────────────────────────────────────────
def calculate_bmi(weight_kg: float, height_cm: float) -> dict:
    if height_cm <= 0 or weight_kg <= 0:
        return {"error": "Invalid inputs"}
    height_m = height_cm / 100
    bmi      = round(weight_kg / (height_m ** 2), 1)

    if bmi < 18.5:
        category, color = "Underweight",    "#3b82f6"
    elif bmi < 25:
        category, color = "Normal weight",  "#22c55e"
    elif bmi < 30:
        category, color = "Overweight",     "#f59e0b"
    else:
        category, color = "Obese",          "#ef4444"

    ideal_low  = round(18.5 * (height_m ** 2), 1)
    ideal_high = round(24.9 * (height_m ** 2), 1)
    return {
        "bmi": bmi, "category": category, "color": color,
        "ideal_weight_range": f"{ideal_low}–{ideal_high} kg",
    }

def calculate_tdee(weight_kg: float, height_cm: float, age: int,
                   gender: str, activity: str) -> dict:
    """Harris-Benedict BMR × activity multiplier."""
    if gender.lower() in ("male", "m"):
        bmr = 88.36 + (13.4 * weight_kg) + (4.8 * height_cm) - (5.7 * age)
    else:
        bmr = 447.6 + (9.2 * weight_kg) + (3.1 * height_cm) - (4.3 * age)

    multipliers = {
        "sedentary":    1.2,
        "light":        1.375,
        "moderate":     1.55,
        "active":       1.725,
        "very_active":  1.9,
    }
    factor = multipliers.get(activity.lower(), 1.55)
    tdee   = round(bmr * factor)
    return {
        "bmr":         round(bmr),
        "tdee":        tdee,
        "weight_loss": tdee - 500,
        "weight_gain": tdee + 300,
        "protein_g":   round(weight_kg * 1.6),
        "carbs_g":     round(tdee * 0.45 / 4),
        "fat_g":       round(tdee * 0.30 / 9),
    }

def get_meal_macros(meal_name: str) -> dict:
    """Quick Indian meal macro reference (per serving)."""
    meals_db = {
        "dal tadka":        {"kcal": 180, "protein": 10, "carbs": 25, "fat": 5},
        "paneer butter masala": {"kcal": 320, "protein": 14, "carbs": 20, "fat": 22},
        "chicken curry":    {"kcal": 280, "protein": 28, "carbs": 8,  "fat": 15},
        "idli (2 pcs)":     {"kcal": 120, "protein": 4,  "carbs": 24, "fat": 1},
        "dosa":             {"kcal": 165, "protein": 4,  "carbs": 30, "fat": 4},
        "khichdi":          {"kcal": 220, "protein": 9,  "carbs": 38, "fat": 5},
        "poha":             {"kcal": 200, "protein": 5,  "carbs": 38, "fat": 5},
        "roti":             {"kcal":  80, "protein": 3,  "carbs": 15, "fat": 1},
        "rice (1 cup)":     {"kcal": 206, "protein": 4,  "carbs": 45, "fat": 0},
        "rajma":            {"kcal": 210, "protein": 12, "carbs": 35, "fat": 2},
        "chole":            {"kcal": 240, "protein": 13, "carbs": 38, "fat": 5},
        "upma":             {"kcal": 190, "protein": 5,  "carbs": 32, "fat": 6},
        "sambar":           {"kcal": 100, "protein": 5,  "carbs": 15, "fat": 3},
        "curd (1 cup)":     {"kcal": 100, "protein": 8,  "carbs": 7,  "fat": 4},
    }
    key = meal_name.lower().strip()
    return meals_db.get(key, {})

# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html", agent_name=AGENT_CONFIG["AGENT_NAME"])

@app.route("/api/chat", methods=["POST"])
def chat():
    data    = request.get_json(force=True)
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Message cannot be empty"}), 400

    history = get_chat_history()
    try:
        prompt = build_prompt(message, history)
        reply  = watsonx_generate(prompt)

        history.append({"user": message, "assistant": reply,
                        "timestamp": datetime.now().isoformat()})
        save_chat_history(history)
        return jsonify({"reply": reply, "agent": AGENT_CONFIG["AGENT_NAME"]})

    except Exception as exc:
        logger.exception("Chat error: %s", exc)
        return jsonify({"error": f"AI service error: {str(exc)}"}), 500

@app.route("/api/bmi", methods=["POST"])
def bmi():
    d = request.get_json(force=True)
    try:
        result = calculate_bmi(float(d["weight"]), float(d["height"]))
        return jsonify(result)
    except (KeyError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

@app.route("/api/tdee", methods=["POST"])
def tdee():
    d = request.get_json(force=True)
    try:
        result = calculate_tdee(
            float(d["weight"]), float(d["height"]),
            int(d["age"]), d["gender"], d["activity"]
        )
        return jsonify(result)
    except (KeyError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

@app.route("/api/meal_macros", methods=["POST"])
def meal_macros():
    d    = request.get_json(force=True)
    meal = d.get("meal", "")
    data = get_meal_macros(meal)
    if not data:
        return jsonify({"error": "Meal not found in database"}), 404
    return jsonify(data)

@app.route("/api/generate_meal_plan", methods=["POST"])
def generate_meal_plan():
    d = request.get_json(force=True)
    name     = d.get("name", "User")
    age      = d.get("age", 30)
    goal     = d.get("goal", "maintain weight")
    diet     = d.get("diet_type", AGENT_CONFIG["DIET_SPECIALIZATION"])
    calories = d.get("target_calories", 2000)
    medical  = d.get("medical_conditions", "none")

    prompt_text = (
        f"{build_system_prompt()}\n\n"
        f"Human: Create a detailed 7-day meal plan for {name}, age {age}, "
        f"goal: {goal}, diet type: {diet}, target calories: {calories} kcal/day, "
        f"medical conditions: {medical}. "
        f"Include breakfast, lunch, dinner, and 2 snacks per day with approximate "
        f"calorie counts. Format as Day 1 through Day 7.\n"
        f"Assistant:"
    )
    try:
        result = watsonx_generate(prompt_text)
        return jsonify({"meal_plan": result})
    except Exception as exc:
        logger.exception("Meal plan error: %s", exc)
        return jsonify({"error": str(exc)}), 500

@app.route("/api/family_nutrition", methods=["POST"])
def family_nutrition():
    d       = request.get_json(force=True)
    members = d.get("members", [])
    if not members:
        return jsonify({"error": "No family members provided"}), 400
    if len(members) > AGENT_CONFIG["MAX_FAMILY_SIZE"]:
        return jsonify({"error": f"Max {AGENT_CONFIG['MAX_FAMILY_SIZE']} members"}), 400

    member_summary = "\n".join(
        f"- {m.get('name','Member')}, age {m.get('age','?')}, "
        f"gender {m.get('gender','?')}, goal: {m.get('goal','healthy eating')}, "
        f"restrictions: {m.get('restrictions','none')}"
        for m in members
    )
    prompt_text = (
        f"{build_system_prompt()}\n\n"
        f"Human: Create a family nutrition plan for the following members:\n"
        f"{member_summary}\n"
        f"Provide individual calorie targets, key nutrients to focus on, "
        f"and a shared family dinner idea that works for everyone.\n"
        f"Assistant:"
    )
    try:
        result = watsonx_generate(prompt_text)
        return jsonify({"family_plan": result, "member_count": len(members)})
    except Exception as exc:
        logger.exception("Family nutrition error: %s", exc)
        return jsonify({"error": str(exc)}), 500

@app.route("/api/analyze_meal", methods=["POST"])
def analyze_meal():
    d        = request.get_json(force=True)
    meal_desc = d.get("meal_description", "")
    if not meal_desc:
        return jsonify({"error": "Meal description required"}), 400

    prompt_text = (
        f"{build_system_prompt()}\n\n"
        f"Human: Analyse the nutritional content of this meal: '{meal_desc}'. "
        f"Provide estimated calories, macros (protein/carbs/fat), key micronutrients, "
        f"health score out of 10, and 2 improvement suggestions.\n"
        f"Assistant:"
    )
    try:
        result = watsonx_generate(prompt_text)
        return jsonify({"analysis": result})
    except Exception as exc:
        logger.exception("Meal analysis error: %s", exc)
        return jsonify({"error": str(exc)}), 500

@app.route("/api/clear_chat", methods=["POST"])
def clear_chat():
    session.pop("chat_history", None)
    return jsonify({"status": "cleared"})

@app.route("/api/health")
def health_check():
    return jsonify({
        "status":   "healthy",
        "agent":    AGENT_CONFIG["AGENT_NAME"],
        "tone":     AGENT_CONFIG["AGENT_TONE"],
        "diet":     AGENT_CONFIG["DIET_SPECIALIZATION"],
        "version":  "1.0.0",
        "timestamp": datetime.now().isoformat(),
    })

# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port  = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    logger.info("Starting %s on port %d (debug=%s)",
                AGENT_CONFIG["AGENT_NAME"], port, debug)
    app.run(host="0.0.0.0", port=port, debug=debug)

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import sqlite3
import ollama
import requests
import re
import json

# ---------------------
# Init
# ---------------------
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Set your keys
WEATHER_KEY = "4a2c0e5bfcf12d5ab64ee01d517aaa78"
SERP_API_KEY = "dfe75032fda1961fa0ceea70272b48b0546b6af5dbbb7646c20931998859ef63"

# ---------------------
# Database Setup
# ---------------------
def init_db():
    conn = sqlite3.connect("plans.db")
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        goal TEXT,
        plan TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------------------
# External Tools
# ---------------------
def fetch_weather(city: str, days: int):
    """Fetch weather for travel goals; returns empty if not a city or API fails."""
    if not city:
        return ["Weather not applicable"]
    
    url = f"http://api.openweathermap.org/data/2.5/forecast?q={city}&appid={WEATHER_KEY}&units=metric"
    try:
        res = requests.get(url)
        data = res.json()
        if "list" not in data:
            return [f"Weather unavailable: {data.get('message', 'Unknown error')}"]
        forecast = []
        weather_list = data["list"]
        step = 8
        entries_needed = min(days * step, len(weather_list))
        for i in range(0, entries_needed, step):
            entry = weather_list[i]
            forecast.append(f"{entry['dt_txt']} → {entry['main']['temp']}°C, {entry['weather'][0]['description']}")
        return forecast
    except Exception:
        return ["Weather unavailable"]

def fetch_web_info(query: str):
    """Dynamic Web Search using SerpAPI; returns a fallback list if fails."""
    try:
        url = "https://serpapi.com/search"
        params = {"engine": "google", "q": query, "api_key": SERP_API_KEY}
        res = requests.get(url, params=params).json()
        attractions = []
        if "organic_results" in res:
            for result in res["organic_results"][:5]:
                attractions.append(result.get("title"))
        return attractions or ["No results found"]
    except Exception:
        return ["No results found"]

def extract_city_and_days(goal: str):
    """
    Extracts city (if travel) and number of days from a goal.
    Returns: (city: str or None, days: int)
    """
    # Extract days using regex (fallback to 3 if not found)
    days_match = re.search(r'(\d+)[- ]*day', goal, re.IGNORECASE)
    days = int(days_match.group(1)) if days_match else None

    # Extract city using regex (supports multiple words, e.g., "New Delhi")
    city_match = re.search(r'(?:in|to) ([A-Z][a-zA-Z]*(?: [A-Z][a-zA-Z]*)*)', goal)
    city = city_match.group(1) if city_match else None

    # Fallback to LLM if city or days not found
    if city is None or days is None:
        prompt = f"""
Extract the city (if travel) and number of days from the following goal.
If the user uses a common nickname (like 'Vizag' for 'Visakhapatnam'), return the official city name.
Return ONLY JSON like this: {{"city": "CityName or null", "days": NumberOfDays}}.
Use 3 as default if days not specified.
Goal: "{goal}"
"""
        try:
            response = ollama.chat(
                model="llama3",
                messages=[{"role": "user", "content": prompt}]
            )
            content = response.get("message", {}).get("content", "{}")
            data = json.loads(content)

            if city is None:
                city = data.get("city")
                if city in [None, "null"]:
                    city = None

            if days is None:
                days = int(data.get("days", 3))

        except Exception:
            # Fallback defaults
            if city is None:
                city = None
            if days is None:
                days = 3

    # Final fallback default
    if days is None:
        days = 3

    return city, days

def generate_plan(goal: str):
    """Fully dynamic LLM-based plan generation + enrichment"""
    # Extract city and days dynamically using LLM
    city, days = extract_city_and_days(goal)
    city = city or None  # Ensure None if not travel goal

    # Generate the base plan via LLM
    prompt = f"""
    You are a smart planner. Given the goal: "{goal}",
    create a structured {days}-day or {days}-step plan
    {f'for {city}' if city else ''}.
    Break it into Morning, Afternoon, Evening for travel,
    or sequential steps for other goals.
    Use bullet points and ensure exactly {days} days/steps.
    """
    try:
        response = ollama.chat(
            model="llama3",
            messages=[{"role": "user", "content": prompt}]
        )
        base_plan = response.get("message", {}).get("content", "Plan unavailable.")
    except Exception:
        base_plan = "Plan unavailable due to LLM error."

    # Fetch attractions if travel goal
    if city:
        try:
            attractions = fetch_web_info(f"Top things to do in {city}")
            if not attractions:
                attractions = ["No attractions found."]
        except Exception:
            attractions = ["No attractions found."]
    else:
        attractions = []

    # Fetch weather if travel goal
    if city:
        try:
            weather = fetch_weather(city, days)
            if not weather:
                weather = ["Weather unavailable."]
        except Exception:
            weather = ["Weather unavailable."]
    else:
        weather = []

    # Build final enriched plan string
    enriched = f"{base_plan}\n\n"

    if weather:
        enriched += f" Weather Forecast for {city}:\n{chr(10).join(weather)}\n\n"

    if attractions:
        enriched += f" Nearby Attractions:\n{chr(10).join(attractions)}\n"

    return enriched


# ---------------------
# Routes
# ---------------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    conn = sqlite3.connect("plans.db")
    cur = conn.cursor()
    cur.execute("SELECT id, goal, plan, created_at FROM plans ORDER BY created_at DESC")
    plans = cur.fetchall()
    conn.close()
    return templates.TemplateResponse("index.html", {"request": request, "plans": plans})

@app.post("/plan")
def create_plan(goal: str = Form(...)):
    plan = generate_plan(goal)

    conn = sqlite3.connect("plans.db")
    cur = conn.cursor()
    cur.execute("INSERT INTO plans (goal, plan) VALUES (?, ?)", (goal, plan))
    conn.commit()
    conn.close()

    return RedirectResponse(url="/", status_code=303)

@app.get("/plans/{plan_id}", response_class=HTMLResponse)
def get_plan(request: Request, plan_id: int):
    conn = sqlite3.connect("plans.db")
    cur = conn.cursor()
    cur.execute("SELECT id, goal, plan, created_at FROM plans WHERE id=?", (plan_id,))
    plan = cur.fetchone()
    conn.close()
    return templates.TemplateResponse("index.html", {"request": request, "plans": [plan]})

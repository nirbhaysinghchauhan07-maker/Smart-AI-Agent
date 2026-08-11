# AI Task Planning Agent

## Overview
This project implements an **AI-powered task planning agent** that generates structured plans from natural language goals. The agent can handle travel, food tours, or general multi-step tasks. Plans are enriched with **weather forecasts**, **nearby attractions**, and stored in a database for future reference.

**Features:**
- Accepts natural language goals (e.g., "Plan a 2-day vegetarian food tour in Hyderabad").
- Extracts relevant details like **city** and **number of days** automatically.
- Generates structured, day-by-day plans using an **LLM (Ollama Llama3)**.
- Enriches travel plans with:
  - **Weather forecasts** (OpenWeather API)
  - **Nearby attractions** (SerpAPI)
- Saves plans in **SQLite**.
- Provides a **web interface** to enter new goals and browse previous plans.

**Architecture Diagram:**

+-------------------+
| User Interface |
| (Web form / UI) |
+---------+---------+
|
v
+-------------------+
| FastAPI Backend |
| Routes & API |
+---------+---------+
|
v
+-------------------+ +-----------------+
| LLM (Ollama) | <--> | Web Search API |
| Generates Plan | +-----------------+
| & Extract Info |
+---------+---------+
|
v
+-------------------+ +-----------------+
| Weather API | | SQLite Database |
| Fetch Forecast | | Store Plans |
+-------------------+ +-----------------+

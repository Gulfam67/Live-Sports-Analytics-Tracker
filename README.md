# 🏀 NBA Live Sports Analytics Tracker

**An end-to-end data pipeline that automatically collects live NBA data, stores it incrementally, and turns it into an interactive Power BI dashboard.**

![Dashboard preview](dashboard_images/page1_overview.png)

---

## At a Glance

| | |
|---|---|
| **What it is** | A self-updating sports analytics pipeline — not a one-time static analysis |
| **Why it exists** | To demonstrate skills a single historical-dataset project can't: automation, scheduled ingestion, and data that grows on its own |
| **Data source** | [balldontlie.io](https://www.balldontlie.io) — live NBA game data, refreshed daily |
| **Dataset size** | 1,322 games · 30 teams · full 2025–26 season (Oct 21, 2025 → Jun 13, 2026), growing daily |
| **Core skills shown** | Python · SQL (window functions) · SQLite · REST API integration · Windows Task Scheduler · Power BI (DAX, star-schema modeling) |
| **Build time** | ~2 weeks |
| **Status** | Live — Task Scheduler runs the pipeline daily, unattended |

**The one-sentence pitch:** my first project ([Travel Booking Intelligence Platform](https://github.com/Gulfam67/Travel-Booking-Analytics-AI)) proved I could work with a large, static, historical dataset end-to-end. This project proves the opposite skill — collecting live data on a schedule and tracking it over time — closer to how real production BI systems actually work.

---

## Table of Contents

1. [Why This Project Exists](#why-this-project-exists)
2. [How It Works](#how-it-works)
3. [The Core Engineering Idea (and Proof It Works)](#the-core-engineering-idea-and-proof-it-works)
4. [Tech Stack](#tech-stack)
5. [The Dashboard](#the-dashboard)
6. [SQL Analysis](#sql-analysis)
7. [Real Problems Solved](#real-problems-solved)
8. [Known Limitations](#known-limitations)
9. [Running It Yourself](#running-it-yourself)
10. [Project Structure](#project-structure)

---

## Why This Project Exists

Most beginner data projects work with a **static file** — download a CSV once, analyze it, done. That proves you can clean and analyze data, but it doesn't prove you can handle the thing that makes real-world data engineering hard: **data that arrives continuously, has to be collected automatically, and grows over time.**

This project was deliberately scoped as a **small companion piece**, not a second flagship — the goal was depth in one specific skill (live, scheduled, incremental data collection) rather than breadth. It answers three questions a recruiter or interviewer might reasonably ask:

- Can you build something that runs unattended, on a schedule, without supervision?
- Can you guarantee correctness (no duplicate data) without babysitting it?
- Can you turn accumulating time-series data into analysis that a static snapshot couldn't produce?

---

## How It Works

```
┌─────────────────────┐
│  balldontlie.io API  │   Live NBA game data (scores, dates, teams)
└──────────┬───────────┘
           │  HTTP request, authenticated, cursor-paginated
           ▼
┌─────────────────────┐
│   fetch_data.py       │   Fetches latest games, checks for existing
│                       │   game_id before inserting (no duplicates)
└──────────┬───────────┘
           │  INSERT OR IGNORE (append-only)
           ▼
┌─────────────────────┐
│  sports_tracker.db    │   SQLite — grows by a few rows every day
└──────────┬───────────┘
           │
    ┌──────┴──────┐
    ▼             ▼
┌─────────┐  ┌──────────────┐
│   SQL    │  │  Power BI     │   Rolling form, scoring trends,
│ analysis │  │  dashboard    │   home/away splits, interactive
└─────────┘  └──────────────┘   team drill-down

Scheduled by: Windows Task Scheduler (runs fetch_data.py daily, unattended)
```

**In plain terms:** a script wakes up once a day, asks the API "what happened recently," checks what it already has stored, saves only what's new, and logs what it did. A dashboard then reads from that growing database to show trends that only mean something because the data has history behind it — you can't show a "hot streak" from a single snapshot.

---

## The Core Engineering Idea (and Proof It Works)

The single most important design decision in this project: **the database itself guarantees there are never duplicate rows — the Python script doesn't have to be clever about it.**

Every game has a `game_id` column set as SQLite's `PRIMARY KEY`. Every insert uses `INSERT OR IGNORE`. That combination means:

> If a row with that `game_id` already exists, SQLite silently refuses the insert. No error, no duplicate, no manual checking required in application code.

**This isn't a claim — it's something I tested directly.** I ran the exact same fetch script twice in a row, with no changes in between:

| Run | Games fetched from API | New rows inserted |
|---|---|---|
| 1st run (empty database) | 80 | **80** |
| 2nd run (unchanged, run immediately after) | 80 | **0** |

The second run correctly recognized that every single game it fetched was already in the database, and inserted nothing. That's the whole thesis of the project, proven in two lines of terminal output rather than asserted in a paragraph.

**Why this matters in a portfolio context:** a lot of beginner projects load data once. This one is safe to run **forever, on autopilot**, because correctness is enforced at the database layer — not something a developer has to remember to handle correctly every single time the script runs.

---

## Tech Stack

| Layer | Tool | Why |
|---|---|---|
| **Ingestion** | Python (`requests`, `python-dotenv`) | Fetches from the API, keeps credentials out of source code |
| **Storage** | SQLite | Lightweight, file-based, enforces uniqueness via schema constraints |
| **Automation** | Windows Task Scheduler | Runs the pipeline daily without manual intervention |
| **Analysis** | SQL (CTEs, window functions) | Rolling averages and streaks — the kind of analysis that requires history, not a snapshot |
| **Dashboard** | Power BI (DAX, star-schema data model) | Interactive, recruiter-friendly visual layer |
| **Data source** | [balldontlie.io](https://www.balldontlie.io) NBA API | Free tier, key-authenticated, cursor-paginated |

---

## The Dashboard

Built with a deliberate, disciplined visual language — **orange = home, blue = away**, applied consistently across every single chart, so a viewer only has to learn the color convention once.

### Page 1 — League Overview
A 30-team, whole-league snapshot: total games/teams tracked, season date range, a home-vs-away win comparison, each team's current 5-game form, and a sortable comparison table with win% shown as in-cell data bars.

![League overview](dashboard_images/page1_overview.png)

### Page 2 — Team Deep-Dive
Pick any team from a dropdown, and every visual on the page — KPI cards, the scoring trend line, the game log — updates instantly to that team's data.

![Team deep-dive](dashboard_images/page2_deepdive.png)

**A detail worth noting:** clicking a team row in Page 1's comparison table automatically highlights that team across the other charts on the same page too — cross-filtering that Power BI provides out of the box once the data model is built correctly. No extra code required.

---

## SQL Analysis

Three analyses were built specifically because they're **only possible with accumulated history** — a one-time CSV snapshot couldn't produce any of them.

**1. Home vs. away performance split**
Reshapes the raw "one row per game" table into "one row per team, per game" using `UNION ALL` (since a single game row has two participating teams sitting in separate columns), then aggregates wins and losses by location.

**2. Rolling 5-game form**
Uses a SQL window function to compute, for every game, "how many of this team's last 5 games (including this one) were wins" — without collapsing the underlying rows the way a normal `GROUP BY` would:
```sql
SUM(is_win) OVER (
    PARTITION BY team
    ORDER BY date
    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
) AS wins_last_5
```

**3. 10-game scoring trend**
The same window-function pattern, swapped to `AVG()` over a wider 10-game window — smooths out single-game noise (a 40-point outlier game) into a trend line that shows real hot/cold streaks.

**Verification, not assumption:** each query's output was checked by hand against real rows — confirming rolling values never exceeded their window size, and only ever changed incrementally (±1) between consecutive games, exactly as a correctly-implemented sliding window should behave.

---

## Real Problems Solved

A build log of genuine issues hit and fixed — because "I built X" is a much weaker claim than "I hit Y problem and solved it this way."

**The data source changed after I'd already planned around it.**
The API I planned around used to require no authentication at all — by the time I built this, it required a key on every request, and the URL structure had changed to be sport-scoped (`/nba/v1/games` instead of `/v1/games`). Lesson: verify against current docs before trusting a plan written months earlier.

**Rate limiting during a full-season historical backfill.**
Pulling 1,300+ games across 13+ paginated API requests tripped the free tier's per-minute rate limit repeatedly. Fixed with two complementary strategies: a proactive 1-second pause between successful requests, and a reactive retry-with-backoff on any `429 Too Many Requests` response. The backfill completed successfully despite hitting the limit 10 separate times mid-run — recovering automatically each time, with zero data lost.

**Task Scheduler and virtual environments don't mix by default.**
Windows Task Scheduler runs whatever Python is on the system PATH — not necessarily the project's virtual environment. Had to point it explicitly at `venv\Scripts\python.exe`, or the scheduled run would silently fail with `ModuleNotFoundError` despite working perfectly when run manually from the terminal.

**A DAX measure worked on one dashboard page but not the other.**
A "current form" measure computed correctly when driven by a chart's own axis, but returned blank when the same team-selection filter arrived indirectly — through a slicer on a separate table, propagated via a relationship. Root cause: the original formula (`ALLEXCEPT`) only preserves filters applied *directly* to a named column, not ones inherited through a relationship. Fixed by switching to `LASTDATE()`, a function that respects whatever filter context is active regardless of where it originated — a more robust pattern for dashboards where the same measure needs to work across multiple pages with different filter sources.

**The data model needed a real fix, not a workaround.**
Relating tables directly on a shared `team` column produced a "many-to-many" relationship warning in Power BI, since no table had a column where team names were actually unique. Rather than accept the warning, I built a small dedicated `Teams` dimension table (30 unique rows) and related every other table to it as "many-to-one" — a standard star-schema pattern, and the textbook-correct fix rather than a shortcut.

---

## Known Limitations

Documented honestly, not hidden:

- `INSERT OR IGNORE` prevents duplicate rows, but it will **not update** a row if a game's status changes after it's first inserted (e.g., "in progress" → "Final" on a later run) — because the row already exists, the newer version is silently skipped. Accepted as a scope trade-off for this project; a production system would likely use `INSERT OR REPLACE` or an explicit `UPDATE` for status changes.
- Standings snapshots (mentioned in the original project plan) were scoped out to keep the build focused and within a 1–2 week timeframe.
- During the NBA offseason, the daily run will correctly log `0 games fetched` — this is expected behavior, not a bug, and the run log makes it visible rather than silent.

---

## Running It Yourself

```bash
git clone <repo-url>
cd Live-Sports-Analytics-Tracker
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file in the project root with your own free [balldontlie.io](https://app.balldontlie.io) API key:
```
BALLDONTLIE_API_KEY=your_key_here
```

Then, in order:
```bash
python scripts\create_db.py        # creates the SQLite schema
python scripts\backfill.py         # optional — pulls a full season of history to start with
python scripts\fetch_data.py       # fetches recent games; run manually or on a schedule
```

**To automate it** (Windows Task Scheduler):
1. Create a new task, trigger: Daily.
2. Action → Start a program:
   - **Program/script:** `<project-path>\venv\Scripts\python.exe`
   - **Add arguments:** `scripts\fetch_data.py`
   - **Start in:** `<project-path>` ← this field is easy to miss (hidden by default in the Basic Task wizard) but essential — it's what makes the script's relative file paths resolve correctly.

---

## Project Structure

```
Live-Sports-Analytics-Tracker/
│
├── data/
│   └── sports_tracker.db         SQLite database (grows daily, not committed to git)
│
├── scripts/
│   ├── fetch_data.py              Daily rolling-window fetch, dedup, logging
│   ├── backfill.py                One-time full-season historical pull
│   ├── create_db.py               Schema setup (PRIMARY KEY on game_id)
│   ├── export_for_dashboard.py    Exports SQL query results to CSV for Power BI
│   └── run_log.txt                Timestamped log of every run (fetched / inserted counts)
│
├── sql/
│   └── analysis_queries.sql       Home/away split, rolling form, scoring trend
│
├── dashboard/
│   └── nba_tracker.pbix           Power BI file (2 pages, star-schema model)
│
├── dashboard_images/              Exported screenshots for this README
│
├── .env                           API key (not committed)
├── .gitignore
├── requirements.txt
└── README.md
```

---

*Built as a companion project to demonstrate live/incremental data engineering skills, alongside a separate static-dataset analytics project. Data refreshes daily via an unattended scheduled task.*

import os
import sqlite3
import requests
import time
from datetime import date, timedelta, datetime
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("BALLDONTLIE_API_KEY")
DB_PATH = "data/sports_tracker.db"
LOG_PATH = "scripts/run_log.txt"




def fetch_games(start_date, end_date):
    url = "https://api.balldontlie.io/nba/v1/games"
    headers = {"Authorization": API_KEY}

    all_games = []
    cursor = None

    while True:
        params = {"start_date": start_date, "end_date": end_date, "per_page": 100}
        if cursor:
            params["cursor"] = cursor

        response = requests.get(url, headers=headers, params=params)

        if response.status_code == 429:
            print("Rate limited — waiting 10 seconds before retrying...")
            time.sleep(10)
            continue

        if response.status_code != 200:
            print("API request failed:", response.status_code, response.text)
            break

        payload = response.json()
        all_games.extend(payload["data"])

        cursor = payload["meta"].get("next_cursor")
        if not cursor:
            break

        time.sleep(1)  # small pause between successful requests too, to avoid tripping the limit again

    return all_games


def insert_games(games):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    new_rows = 0
    for game in games:
        cursor.execute("""
            INSERT OR IGNORE INTO games
            (game_id, date, season, status, home_team, away_team, home_score, away_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            game["id"],
            game["date"],
            game["season"],
            game["status"],
            game["home_team"]["full_name"],
            game["visitor_team"]["full_name"],
            game["home_team_score"],
            game["visitor_team_score"],
        ))
        new_rows += cursor.rowcount

    conn.commit()
    conn.close()
    return new_rows


def log_run(fetched_count, inserted_count):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_PATH, "a") as f:
        f.write(f"{timestamp} | fetched={fetched_count} | inserted={inserted_count}\n")


if __name__ == "__main__":
    end_date = date.today()
    start_date = end_date - timedelta(days=3)

    print(f"Fetching games from {start_date} to {end_date}...")
    games = fetch_games(str(start_date), str(end_date))
    print(f"Fetched {len(games)} games from API")

    added = insert_games(games)
    print(f"Inserted {added} new rows")

    log_run(len(games), added)
    print(f"Run logged to {LOG_PATH}")
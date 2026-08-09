import sqlite3

conn = sqlite3.connect("data/sports_tracker.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS games (
    game_id INTEGER PRIMARY KEY,
    date TEXT,
    season INTEGER,
    status TEXT,
    home_team TEXT,
    away_team TEXT,
    home_score INTEGER,
    away_score INTEGER
)
""")

conn.commit()
conn.close()

print("Database and table created.")
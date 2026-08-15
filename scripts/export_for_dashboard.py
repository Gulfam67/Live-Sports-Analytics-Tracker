import sqlite3
import pandas as pd

conn = sqlite3.connect("data/sports_tracker.db")

# Query 1 — Home vs Away split
home_away_query = """
WITH team_games AS (
    SELECT home_team AS team, home_score AS team_score, away_score AS opponent_score, 'home' AS location
    FROM games WHERE status = 'Final'
    UNION ALL
    SELECT away_team AS team, away_score AS team_score, home_score AS opponent_score, 'away' AS location
    FROM games WHERE status = 'Final'
)
SELECT
    team, location,
    COUNT(*) AS games_played,
    SUM(CASE WHEN team_score > opponent_score THEN 1 ELSE 0 END) AS wins,
    SUM(CASE WHEN team_score < opponent_score THEN 1 ELSE 0 END) AS losses
FROM team_games
GROUP BY team, location
ORDER BY team, location;
"""

# Query 2 — Rolling 5-game form
rolling_form_query = """
WITH team_games AS (
    SELECT home_team AS team, date, home_score AS team_score, away_score AS opponent_score
    FROM games WHERE status = 'Final'
    UNION ALL
    SELECT away_team AS team, date, away_score AS team_score, home_score AS opponent_score
    FROM games WHERE status = 'Final'
),
team_games_with_result AS (
    SELECT team, date, team_score, opponent_score,
        CASE WHEN team_score > opponent_score THEN 1 ELSE 0 END AS is_win
    FROM team_games
)
SELECT
    team, date, is_win,
    SUM(is_win) OVER (PARTITION BY team ORDER BY date ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS wins_last_5
FROM team_games_with_result
ORDER BY team, date;
"""

# Query 3 — 10-game scoring trend
scoring_trend_query = """
WITH team_games AS (
    SELECT home_team AS team, date, home_score AS team_score
    FROM games WHERE status = 'Final'
    UNION ALL
    SELECT away_team AS team, date, away_score AS team_score
    FROM games WHERE status = 'Final'
)
SELECT
    team, date, team_score,
    AVG(team_score) OVER (PARTITION BY team ORDER BY date ROWS BETWEEN 9 PRECEDING AND CURRENT ROW) AS rolling_avg_10
FROM team_games
ORDER BY team, date;
"""

pd.read_sql(home_away_query, conn).to_csv("dashboard/home_away_split.csv", index=False)
pd.read_sql(rolling_form_query, conn).to_csv("dashboard/rolling_form.csv", index=False)
pd.read_sql(scoring_trend_query, conn).to_csv("dashboard/scoring_trend.csv", index=False)

# Also export raw games table + a "last updated" summary for KPI cards
pd.read_sql("SELECT * FROM games WHERE status = 'Final'", conn).to_csv("dashboard/games_raw.csv", index=False)

conn.close()
print("Exported 4 CSVs to dashboard/ folder.")
WITH team_games AS (
    SELECT
        home_team AS team,
        date,
        home_score AS team_score
    FROM games
    WHERE status = 'Final'

    UNION ALL

    SELECT
        away_team AS team,
        date,
        away_score AS team_score
    FROM games
    WHERE status = 'Final'
)

SELECT
    team,
    date,
    team_score,
    AVG(team_score) OVER (
        PARTITION BY team
        ORDER BY date
        ROWS BETWEEN 9 PRECEDING AND CURRENT ROW
    ) AS rolling_avg_10
FROM team_games
ORDER BY team, date;
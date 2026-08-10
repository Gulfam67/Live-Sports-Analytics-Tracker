from fetch_data import fetch_games, insert_games, log_run

if __name__ == "__main__":
    start_date = "2025-10-01"
    end_date = "2026-06-30"

    print(f"Backfilling games from {start_date} to {end_date}...")
    games = fetch_games(start_date, end_date)
    print(f"Fetched {len(games)} games from API")

    added = insert_games(games)
    print(f"Inserted {added} new rows")

    log_run(len(games), added)
    print("Backfill run logged.")
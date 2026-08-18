\# Project Notes (raw — will become README.md later)



\## Phase 1 — Setup

\- SQLite vs CSV: SQLite pushes the "no duplicate rows" guarantee down into

&#x20; the database layer itself (PRIMARY KEY / UNIQUE constraint + INSERT OR IGNORE),

&#x20; instead of hand-rolling dedupe logic in Python every run. CSVs require loading

&#x20; the whole file into memory and rewriting it to safely dedupe — no native

&#x20; "insert if not exists" at the row level.

\- .gitignore: excluded .env (secrets), venv/ (environment, not code),

&#x20; \_\_pycache\_\_/ and \*.pyc (Python's compiled cache, not source).

\- Verified .gitignore actually works by checking `git status` shows only

&#x20; intended files staged — writing the file isn't enough, you have to confirm it.

\- pandas 3.0.5 installed (newer than most tutorials assume — watch for

&#x20; syntax differences vs pandas 2.x docs online).

## Phase 2 — API auth surprise
- The project plan assumed balldontlie required no API key — this changed.
  As of 2026, balldontlie requires an API key on ALL requests (free tier still
  exists, just needs signup), and the URL structure changed from
  /v1/games to /nba/v1/games (sport-scoped paths, since they expanded
  beyond NBA).
- Lesson: API docs/tutorials go stale. Always verify against the current
  official docs before assuming a plan written months ago still holds.
- Debugging note: a 401 response body often isn't valid JSON, so calling
  response.json() on it throws a confusing second error on top of the real
  one. Always check response.status_code before parsing .json().

## Phase 2 — First successful call, data shape observations
- Endpoint: GET https://api.balldontlie.io/nba/v1/games (auth required via
  Authorization header)
- With no query params, the API returns its OLDEST records first (games from
  Nov 1946) rather than defaulting to recent/today. Must explicitly pass
  date or season filters to get current data.
- Data quality note: some historical games show 0-0 scores, likely
  postponed/no-result entries rather than real final scores -- something
  to filter or flag, not treat as real data.
- Some early-era teams (1946-47 season) have blank conference/division
  fields since that league structure didn't exist yet.

## Phase 2 — Schema design decision
- Used the API's own `id` field as the SQLite PRIMARY KEY (game_id), rather
  than a composite key like (date, home_team, away_team).
- Reasoning: composite keys built from text fields are fragile (name
  formatting drift, e.g. "LA Lakers" vs "Los Angeles Lakers") and this
  API already guarantees uniqueness via `id`. Prefer the source's own
  identifier over deriving your own whenever one is available.
- Decision: keep 0-0 / postponed games in the DB as-is at ingestion time;
  filter them out later at the analysis/query stage instead of silently
  dropping data during fetch. Keeps ingestion "dumb" and reliable.

## Phase 3 — Append-only fetch: verified working
- Built fetch_data.py: pulls games from balldontlie for a date range,
  inserts via `INSERT OR IGNORE` keyed on game_id (PRIMARY KEY).
- Verification test: ran the script twice in a row, unchanged.
  Run 1: fetched 80 games, inserted 80 (empty table, everything new).
  Run 2: fetched 80 games, inserted 0 (all already present, correctly
  ignored via the PRIMARY KEY constraint).
- This is the core engineering proof of the project: safe to run on a
  recurring schedule without ever creating duplicate rows, because the
  database enforces uniqueness at the schema level rather than relying
  on hand-rolled dedup logic in Python.
- cursor.rowcount after INSERT OR IGNORE returns 1 for an actual insert,
  0 for a skipped duplicate -- that's how "new rows added" is counted
  honestly rather than just trusting len(games).

## Phase 3 — Rolling lookback window design
- fetch_data.py fetches a rolling 3-day window (today - 3 days -> today)
  on every run, rather than tracking a "last fetched" checkpoint.
- Why: API calls are cheap/generous rate limit, and INSERT OR IGNORE
  already makes re-fetching overlapping days free (duplicates silently
  skipped). Avoids the complexity/fragility of maintaining external
  state (a checkpoint file) to solve a problem that isn't actually costly.
- Known limitation: INSERT OR IGNORE will NOT update a row if a game's
  status changes after first insert (e.g. "in progress" -> "Final" on a
  later run) -- because game_id already exists, the whole incoming row
  is skipped, stale status and all. Accepted as a known edge case for
  this project's scope; a real production pipeline would likely use
  INSERT OR REPLACE or an explicit UPDATE for changed statuses.

## Phase 3 — Offseason edge case
- Ran fetch_data.py during the NBA offseason (August) with the rolling
  3-day window: correctly returned 0 games fetched, 0 inserted. Not a
  bug -- there simply are no games in this date range right now.
- This is a real edge case a scheduled pipeline needs to handle
  gracefully: "zero new data" is a valid, expected outcome sometimes,
  not always an error. The script's logging (run_log.txt) makes this
  visible/auditable rather than silent.
- Practical implication: to see the pipeline actually accumulate data
  day over day (Phase 4 goal), either wait for preseason games to start
  trickling in, or temporarily test against a known in-season historical
  date range to prove the automation works, then switch back to live
  dates once the season starts.

  ## Phase 4 — Task Scheduler + venv gotcha
- `where python` revealed 3 different Python installs on the system
  (venv, system Python 3.12, Windows Store stub). Task Scheduler doesn't
  activate venvs -- it runs whatever program path you give it explicitly.
- Had to point Task Scheduler directly at the venv's python.exe
  (venv\Scripts\python.exe), not just "python", or the scheduled run
  would use system Python and fail with ModuleNotFoundError since
  requests/pandas/python-dotenv aren't installed there.

  ## Phase 4 — Task Scheduler automation: verified working
- Configured a Windows Task Scheduler task pointing explicitly at the
  venv's python.exe (not system Python) with:
  - Program: venv\Scripts\python.exe
  - Arguments: scripts\fetch_data.py
  - Start in: project root (critical -- makes relative paths like
    data/sports_tracker.db resolve correctly; this field is hidden by
    default in the "Create Basic Task" wizard and needs to be set via
    the full task Properties > Actions > Edit dialog)
- Verified by manually triggering "Run" from Task Scheduler and
  confirming a new timestamped line appeared in run_log.txt --
  proof the scheduled execution path (not just manual terminal runs)
  works end-to-end.

  ## Phase 3/4 — Rate limiting during backfill
- Backfilling a full season (1,300+ games across 13+ pages of cursor
  pagination) hit the API's per-minute rate limit (HTTP 429) repeatedly.
- Solved with two complementary strategies:
  1. Proactive: 1-second pause between successful page requests, to
     reduce the chance of tripping the limit at all.
  2. Reactive: on a 429 response, wait 10 seconds and retry the SAME
     request (via `continue`, not `break`) rather than skipping or
     restarting the whole fetch -- no data lost, no duplicate pages
     requested.
- Result: backfill completed successfully despite 10 rate-limit hits
  along the way, recovering automatically each time.
- This is a realistic production concern -- any pipeline pulling
  meaningful volume from a free-tier API needs to handle throttling
  gracefully rather than assuming every request succeeds.

  ## Dataset snapshot (after Phase 3/4 backfill)
- 1,322 games covering 2025-10-21 through 2026-06-13 (full 2025-26 NBA
  season, preseason through playoffs/Finals).
- Ongoing: Task Scheduler runs fetch_data.py daily with a rolling 3-day
  window to pick up new games as the next season begins.

  ## Phase 5 — Home vs Away split (first analysis query)
- Used UNION ALL to reshape the games table from "one row per game" into
  "one row per team-game" (each game contributes a home-perspective row
  and an away-perspective row), since the raw schema has home/away teams
  in separate columns but analysis needs a per-team view.
- Wrapped in a CTE (WITH ... AS) for readability, then GROUP BY team,
  location with CASE WHEN + SUM to count wins/losses.
- Filtered WHERE status = 'Final' to exclude postponed/0-0 games at the
  analysis stage (per the Phase 2 decision to keep ingestion "dumb" and
  filter at query time instead).
- Insight: home-court advantage is visible directly in the data --
  most teams have a notably better home record than away record
  (e.g. Cavaliers 33-17 home vs 27-23 away).

  ## Phase 5 — Rolling 5-game form (window functions)
- Used SQL window functions (SUM(...) OVER (PARTITION BY team ORDER BY
  date ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)) to compute each team's
  win count over their trailing 5 games, without collapsing individual
  game rows the way GROUP BY would.
- Verified correctness by hand-checking a real team's (Celtics) row-by-row
  output: wins_last_5 never exceeded 5, and only ever changed by +/-1
  between consecutive games -- confirming the sliding window logic
  (drop oldest game, add newest) behaves as expected.
- This is exactly the kind of query that's impossible on a one-time
  static CSV snapshot -- it only means something because the data
  accumulated chronologically over a real season.

  ## Phase 5 — Scoring trend (10-game rolling average)
- Reused the window-function pattern from the rolling-form query, swapping
  SUM(is_win) for AVG(team_score) and widening the window to 10 games
  (vs. 5 for win/loss form) -- scoring has more game-to-game variance than
  win/loss outcomes, so a slightly longer window produces a smoother,
  more readable trend line.
- Verified by inspecting one team's output: single outlier games (e.g. a
  147-point outburst) nudge the rolling average without causing large
  jumps -- confirms the averaging is dampening noise as intended, not
  just tracking the raw score.

  ## Phase 6 — Dashboard design
- Used a structured design guide (colors, layout, chart types) before
  opening Power BI, rather than winging the visual design -- kept the
  "sports-energy" style disciplined for a recruiter audience (2 accent
  colors: orange=home, blue=away, used consistently across every chart).
- Data path: SQL queries -> pandas -> CSV export -> Power BI import
  (SQLite doesn't have a first-class Power BI connector without ODBC
  setup, so CSV export was the simpler choice for this project's scope).

  ## Phase 6 — Dashboard KPI cards verified against source data
- Built 4 KPI cards in Power BI (Total Games Tracked, Teams Tracked,
  Season Start, Season End) sourced from the games_raw CSV export.
- Cross-checked all 4 numbers against the Phase 5 SQL verification
  query results (1,322 games, 30 teams, 2025-10-21 to 2026-06-13) --
  exact match, confirming the SQLite -> CSV -> Power BI pipeline
  doesn't lose or corrupt data at any step.

  ## Phase 6 — Page background fix
- Power BI's theme JSON applied the dark card/panel background correctly
  but left the page canvas itself white by default. Had to explicitly
  set Canvas background color (Format page, no visual selected) to
  match the theme's #0F1115 -- otherwise the dark KPI cards looked like
  disconnected boxes floating on a blank white page rather than a
  cohesive dark dashboard.

  ## Phase 6 — Home/away color convention enforced
- Power BI auto-assigns series colors alphabetically by default (away
  before home), which put them backwards from the design guide's
  intended orange=home / blue=away convention. Fixed via Format visual
  -> Columns -> Colors, overriding each series explicitly.
- Consistency matters here specifically because the whole dashboard
  relies on a reader learning "orange=home, blue=away" once and
  applying that instantly to every other chart -- an inconsistent
  chart breaks that shortcut.

  ## Phase 6 — DAX measure: "latest value per group" pattern
- Needed to show each team's CURRENT rolling 5-game form on the League
  Overview chart, but the rolling_form CSV has one row per team per
  game across the whole season -- a naive SUM/AVERAGE aggregation in
  Power BI would produce meaningless numbers.
- Solved with a DAX measure combining CALCULATE + ALLEXCEPT to find
  each team's max date (ignoring any other active filters except the
  team itself), then a second CALCULATE filtering to exactly that row
  to extract its wins_last_5 value.
- This is the "latest value per group" pattern -- common in BI tools
  when you have a time-series table but need a single current snapshot
  per category. Chose to solve it in DAX (rather than a separate SQL
  query) specifically to build real DAX skill, even though a SQL
  "latest row per team" query would have been simpler.

  ## Phase 6 — Page 1 complete: League Overview
- Built all 4 sections per the design guide wireframe: KPI cards
  (games/teams/date range), Home vs Away Wins chart, Current Form
  chart (DAX-driven), Team Comparison table with Win % data bars.
- Learned that clicking a data point/row in one visual cross-filters
  other visuals on the same page by default (Power BI's built-in
  interactivity) -- useful behavior for an interactive dashboard, but
  worth remembering when reviewing/screenshotting so a filtered state
  doesn't get mistaken for a bug.
- Cross-filtering is actually a feature worth highlighting in the
  README/demo: clicking a team in the table highlights their bars in
  both charts automatically, no extra code needed -- built into Power BI.

  ## Phase 6 — Proper data model: Teams dimension table
- Initial attempt to relate tables directly on `team` (e.g.
  home_away_split <-> rolling_form) produced a "many-to-many" cardinality
  warning from Power BI, since neither table has a unique team column --
  every table just repeats team names across many rows.
- Fixed by building a proper `Teams` dimension table (DAX: DISTINCT +
  UNION + SELECTCOLUMNS across all 3 source tables) containing exactly
  30 unique team names, then relating each source table to Teams as
  "many-to-one" -- Teams as the single "one" side, everything else
  as "many".
- This is a basic star-schema pattern: a small dimension table (Teams)
  that fact/detail tables relate to, rather than tables relating
  directly to each other. Cleaner, more predictable filter propagation
  than many-to-many relationships, and the textbook-correct approach
  for this kind of "same entity appears in multiple tables" situation.

  ## Phase 6 — DAX debugging: ALLEXCEPT vs LASTDATE for "latest value per group"
- Original Current Form measure (using CALCULATE + ALLEXCEPT on
  rolling_form[team]) worked correctly on Page 1, where the filter
  context came directly from a chart axis on rolling_form[team].
- Same measure returned (Blank) on Page 2, where the filter instead
  came from a slicer on a separate Teams dimension table, propagating
  into rolling_form via a relationship -- ALLEXCEPT only preserves
  filters directly on the named column, not ones arriving indirectly
  through a relationship from a different table.
- First fix attempt (ALLEXCEPT(rolling_form, Teams[team])) failed with
  a DAX error: ALLEXCEPT's table argument and column argument must
  belong to the same table.
- Real fix: replaced the whole ALLEXCEPT-based approach with LASTDATE(),
  a DAX time-intelligence function that finds the latest date within
  whatever filter context is currently active, regardless of which
  table/relationship that context came from. Simpler and more robust
  than manually managing filter removal with ALLEXCEPT.
- Lesson: when a measure needs to work correctly across multiple pages
  with different filter sources (chart axis vs. slicer vs. relationship),
  prefer DAX functions that respect "current filter context" generically
  (ALLSELECTED, LASTDATE, etc.) over ones that require explicitly naming
  which column's filter to preserve.

  ## Phase 6 — Date hierarchy bug on line chart
- Power BI auto-expands date fields into a Year/Quarter/Month/Day
  hierarchy by default when dragged onto an axis. Left at the "Year"
  level, the scoring trend chart only had 2 X-axis points (2025, 2026),
  producing a meaningless straight diagonal line instead of a real
  season-long trend.
- Fixed by removing the hierarchy levels (Year/Quarter/Month/Day) from
  the X-axis well, leaving only the raw `date` field -- restores one
  point per actual game date and the correct noisy/bumpy trend shape.
- Good general lesson: always sanity-check a new chart's shape against
  known characteristics of the underlying data (e.g. "this should be
  noisy, not perfectly smooth") rather than assuming a rendered chart
  is automatically correct just because it didn't error.

  ## Phase 6 — Page 2 complete: Team Deep-Dive
- Built team selector slicer (on the Teams dimension table), 4 KPI
  cards (Current Form, Home/Away/Overall Win %), 10-game scoring trend
  line chart, and a sortable game log table -- all correctly filtered
  by the slicer thanks to the Teams relationship fix from earlier.
- Hit the same "date auto-expands into Year/Quarter/Month/Day hierarchy"
  bug twice (once on the line chart, once on the table) before turning
  off Power BI's "Auto date/time" option globally (File > Options >
  Current File > Data Load) to stop it happening on every new date
  field going forward.
- General lesson reinforced twice: fields representing "one value per
  row" (dates, pre-computed per-game stats) need "Don't summarize" or
  raw/ungrouped treatment in detail visuals -- Power BI's default
  aggregation will silently group things you didn't intend otherwise.
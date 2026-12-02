# RPS Chaos — project record (IS218 Creative Extravaganza)

## Project and current status

- **Audience:** classmates and Demo Day visitors who want a quick, keyboard-friendly
  2–5 minute boss run, and a reason to come back and beat their best.
- **Dream:** a full boss gauntlet with talking bosses, unlockable challengers,
  online duels and a season leaderboard.
- **Promise (this term):** one complete journey: sign up → play a Boss Ladder run →
  the finished run is saved to my account → private dashboard → change my display
  name and password → sign out.
- **Experiment:** LLM-written boss taunts (see below), with the current hand-written
  lines as the fallback.
- **Stack:** Flask (already used here, and I can explain it) · Flask-Login for sessions
  · Werkzeug password hashing · Flask-SQLAlchemy + SQLite · Flask-WTF CSRF · pytest +
  Flask test client · pytest-playwright · GitHub Actions (existing `python.yml`).
- **Deferred:** saved results for Endless, Same Device and Online modes (they keep
  working, unscored); hosted database on Render; public leaderboard; password
  recovery; email.
- **Repository:** https://github.com/GaretJax6905/rps-chaos · demo:
  https://rps-chaos.onrender.com (accounts live from Review 2).
- **Stage:** Review 1 · Plan. Checks run: existing unit/integration suite, 115 passed
  locally on Nov 5, 2026 (e2e browser tests not run for this plan). No account,
  persistence or account-browser checks exist yet.

## Baseline (already built)

- Rules for RPS and RPS-Lizard-Spock (`rules.py`), five bosses with phase-2 strategies
  (`bosses.py`), ORACLE's pattern predictor (`brain.py`), power-ups and scoring
  (`battle.py`).
- The server already decides every round: a run lives in Flask's signed session
  cookie, and `/api/play` validates the move and computes the outcome.
- Endless high scores live in the browser's `localStorage`. The course brief says
  browser storage alone cannot count as saved scores, so this plan moves results to a
  server database tied to an account.

## 1 · Plan

### Evidence and assumptions

- Evidence: RPS Chaos is deployed and playable; classmates already know RPS rules.
- Assumption to check: players care more about "my best run and how far I got" than
  about lifetime win/loss totals. Ask two classmates on Nov 11.

### Two concepts

| | A · Boss Ladder with accounts (chosen) | B · Read My Mind |
|---|---|---|
| Idea | Save every finished ladder run to your account; the dashboard shows your best score, furthest boss and recent runs | A single opponent that learns your habits; the dashboard shows how predictable you are |
| Audience | Demo Day players who want quick replayable runs | Players curious about "AI" opponents |
| Decision | Chosen: the game core already works, so the term goes into the required account journey | ORACLE already covers this idea inside the ladder |

Presentation compared: (1) ladder map first, or (2) straight into the duel, with
ladder progress on the dashboard. Choosing (2): fastest path to play, and the
dashboard becomes meaningful. Tradeoff: less up-front spectacle.

### Unit of a saved result

**One finished Boss Ladder run** (won or lost): mode, bosses beaten, rounds won, final
score, outcome, finished time. Totals, dashboard and tests all use this unit.

### Five stories

| Story | Observable check |
|---|---|
| Join and return | Register, sign out, sign in. A duplicate email and a wrong password show clear errors. The database stores only a password hash. |
| Play and save | A signed-in player finishes a run and the server saves it once for that player. Re-sending the finishing request, or refreshing, does not add a second result. The client never sends its own score. |
| See my progress | The private dashboard shows best score, furthest boss, runs played and the last 10 runs. A new account sees a friendly empty state. Data survives a server restart. |
| Maintain my account | Change display name. Change password only by entering the current one. The old password then fails, and other signed-in sessions are signed out. |
| Leave safely | After logout, `/dashboard` and `/api/results` redirect or return 401. Account B cannot read or change account A's results by editing an ID. |

### Architecture sketch

```
Browser (templates/ + static/app.js)
  │  POST /api/new · POST /api/play · GET /dashboard · /account
  ▼
Flask routes (app.py) ──► auth: Flask-Login current_user, CSRF
  │
  ├─► game core (pure Python): rules.py · bosses.py · brain.py · battle.py   ◄ rules live here
  │
  └─► ResultStore (new) ──► SQLite via SQLAlchemy
        users(id, email UNIQUE, display_name, password_hash, session_version)
        runs(id UUID, user_id FK, mode, bosses_beaten, rounds_won, score,
             outcome, finished_at)
```

- The run id is created by the server at `/api/new`; saving uses it as the primary
  key, so a duplicate save is rejected by the database.
- Session revocation: `session_version` is stored in the login session. A password
  change increments it, and any session holding the old number is signed out.

### Pattern experiment

- Problem: routes will need to save and read runs. Where should that code live?
- A) SQL/ORM calls written directly inside the Flask routes (simpler).
- B) Repository: a small `ResultStore` with `save_run`, `runs_for` and `summary_for`,
  plus an in-memory fake for tests.
- Planned comparison: build the save and dashboard routes both ways. Compare how many
  tests need a real database, and what changes when "furthest boss" is added. Keep
  whichever is simpler to test and explain.
- Note: bosses already use function-based Strategy (`bosses.py`), so that pattern is
  part of the baseline, not this experiment.

### Creative experiment: LLM boss taunts

- Idea: each boss's post-round "thought" line is written by a model in that boss's
  voice, using only the move history.
- Stopping point: 2 work sessions. Drop it if replies take longer than 1.5 s, break
  character, or the API key cannot be kept out of the repo.
- Fallback: the current hand-written lines. Game outcomes never depend on the model.

### AI coding experiment

- Prediction: a coding agent will scaffold Flask-Login, the forms and the dashboard
  correctly. It will miss (1) duplicate-save protection and (2) signing out other
  sessions after a password change.
- Check: write those two tests from the stories above first, then run them against
  the agent's code. Record what passed, what failed and what I changed.

## 2 · First working slice

Shipped in PR #6 (merged Nov 20, 2026).

- **Built:** `/register`, `/login`, `/logout`; a finished Boss Ladder run is saved by
  the server from its own session state; private `/dashboard` and `/api/results`.
- **Decision changed from the plan:** a small `accounts.py` module over Python's
  `sqlite3` plus Flask's signed session, instead of Flask-SQLAlchemy + Flask-Login.
  Fewer dependencies, and the module already acts as the planned repository boundary.
- **Checks run (`tests/test_accounts.py`):** duplicate email, wrong password, hash
  only stored, saved once + reopen, survives restart, client cannot send its own
  score, signed-out runs not saved, players only see their own runs, empty state.

## 3 · Integrated build

**One journey:** sign up → finish a Boss Ladder run → the server saves it once →
sign out → sign in again and find it on the private dashboard → change display name
and password → other devices are signed out.

- **App:** https://rps-chaos.onrender.com · **Repo:** https://github.com/GaretJax6905/rps-chaos
- **Change:** [PR #7](https://github.com/GaretJax6905/rps-chaos/pull/7):
  what changed, what was checked, and what's next.

### What was built

- `/account` page (linked from the dashboard): change display name; change password
  only after entering the current one.
- `users.session_version` is copied into the login session. A password change bumps
  it, so every *other* signed-in session no longer matches and is treated as signed
  out (the device that made the change stays signed in). Older databases gain the
  column on startup.
- A stale session can no longer save a finished run to the account.
- CSRF protection on every HTML form (register, sign in, sign out, account) with a
  per-session token, no new dependency. JSON game calls are not affected.

### Required checks and what happened

| Check | What happened | How it was checked |
|---|---|---|
| Wrong password | Sign-in shows "Wrong email or password" (401). On `/account`, a wrong *current* password is refused (400) and the old password still works afterward. | `test_accounts.py`, `test_account_maintenance.py` |
| Second user's access | Account B sees none of A's runs. B's `/account` only changes B. Pointing a session at A's user id without A's session version gets 401. | `test_players_only_see_their_own_runs`, `test_second_user_cannot_change_first_users_account`, `test_editing_the_session_user_id_is_not_enough` |
| Expired session | After a password change on device 1, device 2 gets a redirect on `/dashboard`, 401 on `/api/results`, and its finished run is **not** saved. | `test_other_device_is_signed_out_after_password_change`, `test_stale_session_cannot_save_a_run` |
| Repeated save of the same result | Re-sending the finishing move returns `saved` false/none and the run count stays 1 (UNIQUE `user_id, run_id`). | `test_repeated_finish_request_saves_once`, `test_finished_run_is_saved_once_and_reopens` |
| Forged form post | A form post without the page's token is refused (400); the real token works. | `test_form_post_without_csrf_token_is_rejected`, `test_form_post_with_page_token_is_accepted` |

### Labeled: checked vs. still to test

- **Checked (Dec 1, 2026, local):** `python check.py --fast` → Black PASS, Pylint
  PASS, **140 non-browser tests passed** (16 new in
  `tests/test_account_maintenance.py`). A scripted run through every form with the
  CSRF check on (register → rename → change password → sign out → sign in with the
  new password; sign out without a token → 400).
- **Real-browser tests:** not runnable locally (Chromium could not be installed),
  so they ran in GitHub Actions on PR #7: **Python checks passed**, including the
  new `tests/e2e/test_account.py` journey with the CSRF check on.
- **Pull request:** https://github.com/GaretJax6905/rps-chaos/pull/7 (merged Dec 1).
- **Live persistence (decided):** the free plan wiped the SQLite file on every
  redeploy or restart. `render.yaml` now puts the service on the Starter plan with a
  1 GB persistent disk at `/var/data` (`DATABASE_PATH=/var/data/rps_chaos.db`).
  Chosen over Render Postgres because the free database expires and the code would
  need a second SQL dialect. **Checked on the live site (Dec 1, 2026):** signed
  up, finished a Boss Ladder run (Champion, 5 bosses, score 680), closed the browser,
  triggered a manual redeploy on Render, signed in again: the dashboard still showed
  the run (Runs played 1).

### Presentation

Kept choice (2) from the plan: the home page goes straight into the duel, with
"My runs · Sign in" links at the top; ladder progress and account settings live on
the dashboard. Fastest path to play; tradeoff is less up-front spectacle.

### Experiments: outcome

- **AI coding experiment.** Prediction: the agent would miss (1) duplicate-save
  protection and (2) signing out other sessions after a password change.
  **Result: the prediction was wrong on both.** The agent's Review 2 code saved each
  run under a UNIQUE (user_id, run_id) constraint, and its Review 3 code added
  `session_version` so a password change signs out other devices. The tests for both
  passed. I confirmed it by hand on the live site: signed out, reopened the site
  in an incognito window, triggered a manual redeploy on Render, signed back in,
  and the saved run was still on my dashboard.
  **What I changed or caught:**
  - The agent wrote the code and its tests in the same pass, so the tests were not
    written independently first as I planned. I checked the key behavior myself in
    the browser instead.
  - The Nov 20 Review 3 branch was committed locally by the agent but never pushed,
    so it had to be rebuilt on Dec 1. Lesson: confirm work actually landed on GitHub
    (branch, PR, green CI) before treating it as done.
  - The agent flagged a risk I had not planned for: Render's free plan wipes the
    SQLite file on redeploy. I decided to move to a Starter instance with a
    persistent disk.
- **Pattern experiment (routes vs. repository).** Only the repository side was
  built: `accounts.py` holds every save/read query, and the routes call it. The
  side-by-side comparison was **not run**. Observed so far: the new Review 3 rules
  (session version, password change) were added in `accounts.py` and tested there
  without touching the game routes. **Planned for Review 4:** build one route the
  other way and compare.
- **LLM boss taunts.** **Not tried this term.** The account journey took priority.
  The hand-written boss lines remain in place as the planned fallback, and game
  outcomes never depended on a model.

### Links

- Career research / portfolio: https://github.com/GaretJax6905/portfolio
- Peer review: **planned for Review 4**: Mo files a GitHub Issue, I fix it and
  record the re-check here.
- **Next:** Review 4: peer review, pattern comparison, hand-off notes.

## 4 · Improve and hand off

_Not started._

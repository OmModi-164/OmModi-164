# Setup and maintenance

This repository is Om Modi's GitHub profile (`OmModi-164/OmModi-164`). It has two parts:

| Part | Lives on | Built by | Changes when |
|---|---|---|---|
| Static cards (hero, buttons, impact, key achievements, experience, core competencies, interests, tech stack, projects, education) | `main`, `assets/cards/` | `python -m cards` (run by you) | you edit `src/cards/content.py` |
| Pac-Man arcade + GitHub metrics dashboard + GitHub activity card | `output` branch | `.github/workflows/pacman.yml` | daily, on demand, or when `src/pacman/` changes |

Every image exists in a dark and a light version. The README picks between them with `<picture>` and `prefers-color-scheme`, which GitHub maps to the viewer's GitHub appearance setting.

## Repository layout

```
README.md                     profile page
SETUP.md                      this file
requirements.txt              test-only dependencies (the generator uses the standard library only)
.gitignore
.github/workflows/
  pacman.yml                  builds the arcade + stats from the GitHub API, publishes to `output`
  validation.yml              tests + checks that committed cards match their source
src/pacman/
  config.py                   timing, ghost personalities, output file names
  themes.py                   dark/light colour palettes (shared with the cards)
  contribution_data.py        GraphQL fetch, validation, streak/metric calculations
  animation.py                random maze; Pac-Man and the ghosts simulated together (chase + escape)
  svg_generator.py            renders the arcade as animated SVG (SMIL, no scripts)
  stats.py                    renders the self-hosted metrics dashboard (contribution profile chart, 3D calendar, ...)
  activity.py                 renders the activity card (community, coding habits, repos, recent activity)
  __main__.py                 CLI used by the workflow
src/cards/
  content.py                  all profile text for the static cards; edit this
  render.py                   hero, buttons, impact, achievements, experience, competencies,
                              interests, stack, projects, education
  __main__.py                 writes assets/cards/*.svg (or --check)
assets/cards/                 generated static cards (committed)
tests/                        pytest suite (synthetic calendars only)
```

## First-time setup

1. **Upload the files to `main`.** Replace the existing `README.md` and `.github/workflows/pacman.yml`, and add everything else, keeping the folder structure.
2. **Check Actions settings:** *Settings → Actions → General*.
   - *Actions permissions*: any option that allows GitHub-authored actions works. These workflows use only `actions/checkout` and `actions/setup-python`, pinned to commit SHAs.
   - *Workflow permissions*: the default ("Read repository contents") is fine. `pacman.yml` asks for `contents: write` itself, and nothing else does.
3. **Run the arcade once:** *Actions → Pac-Man Contribution Arcade → Run workflow* (on `main`). It takes about 30 seconds. When it goes green, an `output` branch appears containing eight SVGs.
4. **Open your profile.** The arcade and metrics dashboard appear within a few minutes (GitHub caches images briefly).
5. **Optional:** to count private work, enable *Settings → Public profile → Contributions & activity → Include private contributions on my profile*. Private contributions then appear as anonymous counts.

No secrets need to be created. The workflow uses the built-in `GITHUB_TOKEN`.

## Running locally

```bash
python -m pip install -r requirements.txt
export PYTHONPATH=src

python -m pytest -q                      # full test suite
python -m cards                          # regenerate static cards after editing content.py
python -m cards --check                  # verify cards are up to date (CI runs this)

# Build the arcade from your real data (needs a token with no scopes, e.g. a fine-grained PAT):
GITHUB_TOKEN=... python -m pacman --user OmModi-164 --out dist
```

## How the arcade works

- **Data:** one GraphQL call to `contributionsCollection.contributionCalendar` returns the same calendar your profile shows: weeks as columns, Sunday–Saturday as rows, with the exact count and intensity level of every day. The data is validated (contiguous dates, correct weekdays, levels consistent with counts) before anything is drawn.
- **Maze:** built over the real calendar, which keeps GitHub's layout: weeks as columns, Sunday–Saturday as rows. A random spanning tree guarantees every square can be reached. Extra random openings then leave scattered horizontal and vertical road blocks rather than a dense labyrinth. The pattern is seeded from the date, so the maze changes every day. The gutter is 4px instead of GitHub's 3px to make room for the walls.
- **Pac-Man (slow, but smart):** he moves at 0.55 squares per step (about 7 squares a second), slower than every ghost, so he can't simply outrun them. Before every turn he works out which squares he can reach before any ghost, and heads for a coin inside that safe zone: not always the nearest one, but one picked at random among the few nearby (`wander`, `look_ahead`), so he roams the calendar in patches instead of sweeping it in one line. When a ghost cuts him off he changes his path. He picks another corridor, runs for the most open part of the maze, or turns back mid-corridor. About one turn in two he takes a risk and slips past a ghost to grab a coin, and after a few seconds without a coin he braves the ghosts (`brave_after`).
- **Coins:** every day with contributions shows a coin on its square, like the dots in the arcade game. The square keeps its real intensity colour, and the coin disappears when Pac-Man eats it. Empty days have no coin.
- **Power pellets:** up to four of your highest-count days (kept apart along the route). After Pac-Man eats one, the ghosts turn blue, slow down, flee and flash before recovering.
- **Ghosts (fast, and hunting):** they start in a ghost house in the middle of the calendar and leave one by one. All four are a little faster than Pac-Man (0.6–0.68 squares per step) and hunt him by the shortest route through the maze, though not relentlessly: at junctions they sometimes turn at random instead.
  - **Blinky** chases him directly, and speeds up when few coins are left.
  - **Pinky** aims four squares ahead of him to ambush him.
  - **Inky** flanks, aiming for the far side of Pac-Man from Blinky.
  - **Clyde** chases when he is far away and wanders when close.

  As in the arcade, they hunt for 120 steps (9.6 s) and then break off to their corners for 50 steps (4 s). That rhythm gives Pac-Man room to breathe. Ghosts can close to within one square of him but never touch him, so every round ends with LEVEL CLEAR or TIME UP, never with Pac-Man caught.

  Their eyes look in the direction they're moving, and their skirts wiggle.
- **Round:** READY! → play → end screen → repeat, about 2 minutes at most (`round_seconds` = 125), enough to clear a full year at the normal slow pace. If he is falling behind the clock he speeds up just enough to finish (`cells_per_coin`, `finish_buffer_steps`), never above 1 square per step. On a quiet year Pac-Man enters a short walk before your first active day (`start_lead`), on the same side of the ghost house, instead of crossing months of empty squares; a busy year starts on the first square. If Pac-Man eats every coin in time the round ends early with **LEVEL CLEAR**. Otherwise it ends with **TIME UP** and how many active days he cleared, and the next loop starts fresh. Every animation shares one clock, so the loop is seamless.
- **Publishing:** the workflow builds the SVGs into a temp folder, creates a fresh orphan commit containing only those files, and force-pushes it to `output`. `main` and your README are never modified.

## How the metrics dashboard works

Built in the same workflow run, from the same single GraphQL call, and published as `github-stats-dark.svg` / `github-stats-light.svg` (file names kept so nothing else had to change):

- **Summary tiles:** contributions over the last 12 months, current streak (the ring shows it against your longest), longest streak with its dates, public repositories, stars and how many repositories you contributed to.
- **Contribution profile (spider chart):** six shares from your real calendar over rolling windows, so they change every day: this week and this month (against your best 7 and 30 days of the year), intensity (average per active day over the last 30 days against your busiest day), momentum (last 14 days against the 14 before; 50% = steady), weekends (weekend pace against weekday pace, last 90 days) and consistency (active days in the last 90). The year's commits, pull requests, issues and code reviews are listed beneath it.
- **Contributions calendar · 3D:** your real calendar as towers; the taller the tower, the more contributions that day.
- **Contributions per weekday**, **the last 14 days**, and **languages** across your public repositories (this profile repository excluded).

No extra token or permission is needed: followers, join date and the contribution counts are public profile data that the built-in `GITHUB_TOKEN` can read.

## How the trophies card works

Published as `github-highlights-dark.svg` / `github-highlights-light.svg`. Eight trophies rank real numbers from the API: contributions, commits, active days, longest streak, repositories, stars, pull requests and followers. Ranks go C → B → A → S → SS (thresholds in `TROPHIES` in `src/pacman/highlights.py`); each trophy shows progress to its next rank, and one not earned yet is shown locked with what unlocks it. Below them, a line graph shows your contributions per day over the last 31 days.

## The typing headline

`assets/cards/typing-*.svg` types out the lines in `TYPING` (`src/cards/content.py`) one after another under the hero card. Edit the lines, then run `python -m cards`.

## How the activity card works

Published as `github-activity-dark.svg` / `github-activity-light.svg`, in the same run:

- **Community:** stars, forks, watchers, releases and disk used, summed over your public repositories, plus how many repositories you contributed to.
- **Commits per hour of the day (IST):** the times of your own commits on the default branch of your 20 most recently pushed public repositories (up to 100 commits each), with the busiest stretch of the day named (early bird, daytime, evening or night owl) and the busiest hour. Change the zone with `LOCAL_TZ_NAME` / `LOCAL_TZ_OFFSET_MINUTES` in `src/pacman/config.py`.
- **Repositories:** a pinned-style list of up to 4 public repositories, most starred first, with description, main language and last push. Add a description to each repository on GitHub (the gear next to *About*) so it shows here.
- **Recent activity:** your latest public events (pushes, new repositories, pull requests, issues, reviews, releases, stars), newest first. Several pushes to one repository on one day show as one line.

Both extra lookups are optional: if one fails, the run still succeeds, the card says that part was not available, and the workflow log shows a warning. Profile views are not shown, because GitHub only exposes them to repository admins and the workflow's token cannot read them; a views badge would need a third-party service.

## Customising

| Want to change | Edit |
|---|---|
| Text, achievements, competencies, experience, impact figures, tech stack (`STACK`), projects, education, links | `src/cards/content.py`, then `python -m cards` and commit `assets/cards/` |
| Colours | `src/pacman/themes.py` (then `python -m cards`; the arcade picks it up on its next run) |
| Round length (`round_seconds`), Pac-Man's speed (`pac_speed`), ghost speeds and aggression (`speed`, `bias` in `GHOSTS`), how cautious he is (`safety_margin`, `risk_chance`), chase/scatter rhythm, maze openness, pellet count | `src/pacman/config.py` |
| Schedule | `cron` in `.github/workflows/pacman.yml` |

To link a project card to a repository, the simplest option is a text link under the projects image in `README.md`, because a single image can only carry one link.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Arcade/stats show as broken images | `output` branch not created yet | Run the workflow manually (step 3) |
| Workflow fails at *Generate SVGs* with `Bad credentials` or `401` | Token problem | Re-run. If it persists, check that *Settings → Actions → General* does not block `GITHUB_TOKEN` |
| Fails with `rate limited` / `403` | Temporary API limit | The script already retries with backoff. Re-run later. The previous images stay live |
| Fails at *Publish* with `permission denied` | `contents: write` blocked by an org policy | Allow workflow write permissions in repository settings |
| Validate workflow fails at *Check static cards* | You edited `content.py` but didn't regenerate | Run `python -m cards` and commit `assets/cards/` |
| Arcade stopped updating | GitHub disables scheduled workflows in repos with no activity for 60 days | *Actions → Pac-Man Contribution Arcade → Enable workflow* |
| Image looks out of date | GitHub image cache | Wait a few minutes or hard-refresh |

When a run fails, the last good images on `output` keep being served, so the profile never breaks.

## Known limitations

- GitHub strips JavaScript and custom CSS from READMEs, so a theme switch cannot toggle the page in place. The **Theme** button opens GitHub's appearance settings, and the page follows whatever the viewer chooses there.
- SVGs inside a README can't load web fonts, so text uses each viewer's system font (Segoe UI, San Francisco, etc.). Layouts leave room for the small width differences between fonts.
- The calendar covers the last 12 months, as on your profile. Day boundaries come from GitHub's API and can differ by a day from your local time around midnight.
- Private contributions are included only if you enable them in your profile settings, and then only as counts.
- The ghosts never catch Pac-Man: they close in to one square and then back off.
- Pac-Man plans one move at a time (nearest safe coin), not the shortest possible tour, so he often crosses cleared squares again while dodging.
- Language stats cover your public, non-fork repositories and exclude this profile repository (which holds the generator's Python code).

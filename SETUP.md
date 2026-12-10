# Setup and maintenance

This repository is Om Modi's GitHub profile (`OmModi-164/OmModi-164`). It has two parts:

| Part | Lives on | Built by | Changes when |
|---|---|---|---|
| Static cards (hero, buttons, impact, experience, interests, skills, projects, education) | `main`, `assets/cards/` | `python -m cards` (run by you) | you edit `src/cards/content.py` |
| Pac-Man arcade + GitHub stats card | `output` branch | `.github/workflows/pacman.yml` | daily, on demand, or when `src/pacman/` changes |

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
  animation.py                random maze, Pac-Man's coin hunt, power pellets, roaming ghosts
  svg_generator.py            renders the arcade as animated SVG (SMIL, no scripts)
  stats.py                    renders the self-hosted stats card
  __main__.py                 CLI used by the workflow
src/cards/
  content.py                  all profile text for the static cards; edit this
  render.py                   hero, buttons, impact, experience, interests, skills, projects, education
  __main__.py                 writes assets/cards/*.svg (or --check)
assets/cards/                 generated static cards (committed)
tests/                        pytest suite (synthetic calendars only)
```

## First-time setup

1. **Upload the files to `main`.** Replace the existing `README.md` and `.github/workflows/pacman.yml`, and add everything else, keeping the folder structure.
2. **Check Actions settings:** *Settings → Actions → General*.
   - *Actions permissions*: any option that allows GitHub-authored actions works. These workflows use only `actions/checkout` and `actions/setup-python`, pinned to commit SHAs.
   - *Workflow permissions*: the default ("Read repository contents") is fine. `pacman.yml` asks for `contents: write` itself, and nothing else does.
3. **Run the arcade once:** *Actions → Pac-Man Contribution Arcade → Run workflow* (on `main`). It takes about 30 seconds. When it goes green, an `output` branch appears containing four SVGs.
4. **Open your profile.** The arcade and stats card appear within a few minutes (GitHub caches images briefly).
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
- **Pac-Man's route:** from where he stands, he walks the shortest path through the maze to the nearest uneaten coin, then repeats. His route mixes horizontal and vertical moves and sometimes doubles back, as in the arcade.
- **Coins:** every day with contributions shows a coin on its square, like the dots in the arcade game. The square keeps its real intensity colour, and the coin disappears when Pac-Man eats it. Empty days have no coin.
- **Power pellets:** up to four of your highest-count days (kept apart along the route). After Pac-Man eats one, the ghosts turn blue, slow down, flee and flash before recovering.
- **Ghosts:** they start in a ghost house in the middle of the calendar and leave one by one. Then they roam the maze freely: at each junction they pick a new direction, never walk through walls and only reverse when trapped. Each has a small bias:
  - **Blinky** often turns towards Pac-Man.
  - **Pinky** aims a few squares ahead of him.
  - **Inky** is pure chance.
  - **Clyde** only chases when he is far away.

  Their eyes look in the direction they're moving, and their skirts wiggle.
- **Loop:** READY! → full run → LEVEL CLEAR → repeat. Total length is about 40 seconds. Every animation shares one clock, so the loop is seamless.
- **Publishing:** the workflow builds the SVGs into a temp folder, creates a fresh orphan commit containing only those files, and force-pushes it to `output`. `main` and your README are never modified.

## Customising

| Want to change | Edit |
|---|---|
| Text, experience, impact figures, skills, projects, education, links | `src/cards/content.py`, then `python -m cards` and commit `assets/cards/` |
| Colours | `src/pacman/themes.py` (then `python -m cards`; the arcade picks it up on its next run) |
| Speed, maze openness, pellet count, ghost behaviour | `src/pacman/config.py` |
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
- The ghosts never catch Pac-Man: they steer around him so every run completes.
- Pac-Man's route is a greedy nearest-coin hunt, not the shortest possible tour, so he sometimes crosses cleared squares again.
- Language stats cover your public, non-fork repositories and exclude this profile repository (which holds the generator's Python code).

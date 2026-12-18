"""Tunable settings for the arcade. Change values here, not in the renderer."""

from __future__ import annotations

from dataclasses import dataclass, field

GRAPHQL_URL = "https://api.github.com/graphql"

# File names published to the `output` branch. README.md and tests reference these.
OUTPUT_FILES = {
    "arcade": "pacman-contribution-{theme}.svg",
    "stats": "github-stats-{theme}.svg",
    "activity": "github-activity-{theme}.svg",
    "highlights": "github-highlights-{theme}.svg",
}

# Times on the activity card (coding habits, recent activity) are shown in this zone.
LOCAL_TZ_NAME = "IST"
LOCAL_TZ_OFFSET_MINUTES = 330  # UTC+05:30


@dataclass(frozen=True)
class GhostSpec:
    key: str
    name: str
    nickname: str
    release_step: int      # steps after READY! before the ghost leaves the ghost house
    speed: float           # cells per step (Pac-Man moves ArcadeConfig.pac_speed)
    personality: str       # "chaser" | "ambusher" | "flanker" | "shy"
    bias: float            # chance of hunting Pac-Man at a junction instead of turning at random


# Every ghost is a little faster than Pac-Man (0.55), so he survives by out-thinking them, not out-running them.
GHOSTS: tuple[GhostSpec, ...] = (
    GhostSpec("blinky", "Blinky", "Shadow", release_step=0, speed=0.68, personality="chaser", bias=0.7),
    GhostSpec("pinky", "Pinky", "Speedy", release_step=8, speed=0.66, personality="ambusher", bias=0.6),
    GhostSpec("inky", "Inky", "Bashful", release_step=18, speed=0.62, personality="flanker", bias=0.4),
    GhostSpec("clyde", "Clyde", "Pokey", release_step=30, speed=0.6, personality="shy", bias=0.5),
)


@dataclass(frozen=True)
class ArcadeConfig:
    cell: int = 10                 # contribution squares, as on GitHub ...
    gap: int = 4                   # ... with a 4px gutter (GitHub: 3) to hold maze walls
    maze_openness: float = 0.6     # share of non-essential walls removed (higher = fewer road blocks)
    step_seconds: float = 0.08     # length of one animation step
    round_seconds: float = 125.0   # one round at most (~2 min), READY! to restart: enough to clear a full year
    maze_attempts: int = 4         # if a day's maze cannot be cleared in time, try the next random maze
    pac_speed: float = 0.55        # cells per step (about 7 squares a second); slower than every ghost
    cells_per_coin: float = 2.0    # rough walk per remaining coin, to tell if he is behind the clock
    finish_buffer_steps: int = 40  # aim to finish this many steps (3.2 s) before the round ends
    exact_walk_below: int = 150    # with fewer coins left, measure the real walk to them instead
    brave_after: int = 40          # steps without a coin before he starts braving the ghosts
    walk_slack: float = 1.4        # extra walking allowed for dodging ghosts on the way
    ready_steps: int = 10          # "READY!" pause before the run
    clear_steps: int = 18          # end-screen pause after the run
    start_lead: int = 40           # Pac-Man enters about this many squares' walk before the first active day
    power_pellets: int = 4         # highest-count days become power pellets
    pellet_min_spacing: int = 20   # minimum maze distance between pellets
    frightened_steps: int = 30     # how long ghosts stay blue
    frightened_flash_steps: int = 7
    frightened_speed: float = 0.4  # blue ghosts are slower than Pac-Man
    safety_margin: float = 0.3     # steps of head start Pac-Man wants before entering a square (brave)
    wander: float = 2.5            # how strongly he picks a random nearby coin over the nearest one
    wander_period: int = 40        # steps (3.2 s) a coin's random weight holds before it is re-rolled
    look_ahead: int = 4            # how many squares past the nearest coin he considers
    risk_chance: float = 0.5       # chance he ignores most of that margin to grab a coin
    chase_steps: int = 120         # ghosts hunt Pac-Man for this long ...
    scatter_steps: int = 50        # ... then break off to their corners for this long (arcade rhythm)
    min_gap: float = 1.0           # ghosts never get closer than this (cells): Pac-Man always escapes
    ghosts: tuple[GhostSpec, ...] = field(default=GHOSTS)

    @property
    def stride(self) -> int:
        return self.cell + self.gap

    @property
    def play_steps(self) -> int:
        """Steps Pac-Man may play before TIME UP, leaving room for READY! and the end screen."""
        return max(1, round(self.round_seconds / self.step_seconds) - self.ready_steps - self.clear_steps)


# Skill profile on the metrics dashboard: eight skills from Om's resume, each with a
# SELF-RATED level from 0 to 100. These are not computed from GitHub. Edit freely; the
# tests keep every level at 40 or more and at most one above 90.

# ---------------------------------------------------------------------------
# PROFESSIONAL SKILL PROFILE
# Five core parameters combining professional and GitHub capabilities.
#
# Self-assessed scores:
# - Exactly one score above 90
# - No score below 40
# - Scale: 0 to 100
# ---------------------------------------------------------------------------

SKILL_PROFILE: tuple[tuple[str, int], ...] = (
    ("Business Analysis", 92),
    ("Power BI & DAX", 89),
    ("SQL & Python & Data Analysis", 86),
    ("KPI & Performance", 88),
    ("GitHub Collaboration", 72),
)

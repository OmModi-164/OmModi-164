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
    maze_openness: float = 0.55    # share of non-essential walls removed (higher = fewer road blocks)
    step_seconds: float = 0.08     # length of one animation step
    round_seconds: float = 20.0    # one round, READY! to restart; ends early with LEVEL CLEAR, else TIME UP
    pac_speed: float = 0.55        # cells per step (about 7 squares a second); slower than every ghost
    ready_steps: int = 10          # "READY!" pause before the run
    clear_steps: int = 18          # end-screen pause after the run
    start_lead: int = 40           # Pac-Man enters about this many squares' walk before the first active day
    power_pellets: int = 4         # highest-count days become power pellets
    pellet_min_spacing: int = 20   # minimum maze distance between pellets
    frightened_steps: int = 30     # how long ghosts stay blue
    frightened_flash_steps: int = 7
    frightened_speed: float = 0.4  # blue ghosts are slower than Pac-Man
    safety_margin: float = 1.0     # steps of head start Pac-Man wants before entering a square
    risk_chance: float = 0.25      # chance he ignores most of that margin to grab a coin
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

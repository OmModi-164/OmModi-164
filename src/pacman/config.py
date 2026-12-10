"""Tunable settings for the arcade. Change values here, not in the renderer."""

from __future__ import annotations

from dataclasses import dataclass, field

GRAPHQL_URL = "https://api.github.com/graphql"

# File names published to the `output` branch. README.md and tests reference these.
OUTPUT_FILES = {
    "arcade": "pacman-contribution-{theme}.svg",
    "stats": "github-stats-{theme}.svg",
}


@dataclass(frozen=True)
class GhostSpec:
    key: str
    name: str
    nickname: str
    release_step: int      # steps after READY! before the ghost leaves the ghost house
    speed: float           # cells per step (Pac-Man moves 1.0)
    personality: str       # "chaser" | "ambusher" | "random" | "shy"
    bias: float            # chance of steering by personality instead of pure chance


GHOSTS: tuple[GhostSpec, ...] = (
    GhostSpec("blinky", "Blinky", "Shadow", release_step=0, speed=0.85, personality="chaser", bias=0.45),
    GhostSpec("pinky", "Pinky", "Speedy", release_step=10, speed=0.85, personality="ambusher", bias=0.35),
    GhostSpec("inky", "Inky", "Bashful", release_step=24, speed=0.8, personality="random", bias=0.0),
    GhostSpec("clyde", "Clyde", "Pokey", release_step=40, speed=0.75, personality="shy", bias=0.4),
)


@dataclass(frozen=True)
class ArcadeConfig:
    cell: int = 10                 # contribution squares, as on GitHub ...
    gap: int = 4                   # ... with a 4px gutter (GitHub: 3) to hold maze walls
    maze_openness: float = 0.55    # share of non-essential walls removed (higher = fewer road blocks)
    step_seconds: float = 0.08     # time Pac-Man takes to move one cell
    ready_steps: int = 14          # "READY!" pause before the run
    clear_steps: int = 22          # "LEVEL CLEAR" pause after the run
    power_pellets: int = 4         # highest-count days become power pellets
    pellet_min_spacing: int = 45   # minimum path distance between pellets
    frightened_steps: int = 18     # how long ghosts stay blue
    frightened_flash_steps: int = 5
    ghosts: tuple[GhostSpec, ...] = field(default=GHOSTS)

    @property
    def stride(self) -> int:
        return self.cell + self.gap

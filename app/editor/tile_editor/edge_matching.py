"""Directional pixel matching, using the FE8 edge demo's hybrid distance."""
from dataclasses import dataclass

from app.constants import TILEWIDTH, TILEHEIGHT

DIRECTIONS = {'N': (0, -1), 'E': (1, 0), 'S': (0, 1), 'W': (-1, 0)}
OPPOSITE = {'N': 'S', 'E': 'W', 'S': 'N', 'W': 'E'}


@dataclass(frozen=True)
class EdgeFeatures:
    raw: tuple
    smooth: tuple
    gradient: tuple


@dataclass(frozen=True)
class EdgeTile:
    tileset_nid: str
    position: tuple
    pixels: bytes
    blank: bool
    edges: dict


@dataclass(frozen=True)
class EdgeMatch:
    tile: EdgeTile
    score: float
    raw: float
    smooth: float
    gradient: float


def make_tile(tileset_nid, position, pixels):
    """pixels is a row-major 16x16 RGB image, composited onto black."""
    if len(pixels) != TILEWIDTH * TILEHEIGHT * 3:
        raise ValueError('Expected one 16x16 RGB tile')
    edges = {}
    for direction in DIRECTIONS:
        points = [(0 if direction == 'W' else TILEWIDTH - 1, i)
                  if direction in ('W', 'E') else
                  (i, 0 if direction == 'N' else TILEHEIGHT - 1)
                  for i in range(TILEWIDTH)]
        colors = [pixels[(y * TILEWIDTH + x) * 3:(y * TILEWIDTH + x) * 3 + 3]
                  for x, y in points]
        prefix = [(0, 0, 0)]
        for color in colors:
            prefix.append(tuple(prefix[-1][c] + color[c] for c in range(3)))
        smoothed = []
        for i in range(16):
            lo, hi = max(0, i - 2), min(16, i + 3)
            smoothed.append(tuple((prefix[hi][c] - prefix[lo][c]) / (hi - lo) for c in range(3)))
        edges[direction] = EdgeFeatures(
            tuple(v for color in colors for v in color),
            tuple(v for color in smoothed for v in color),
            tuple(smoothed[i + 1][c] - smoothed[i][c] for i in range(15) for c in range(3)))
    blank = sum(max(pixels[i:i + 3]) < 24 for i in range(0, len(pixels), 3)) >= 0.95 * 256
    return EdgeTile(tileset_nid, position, pixels, blank, edges)


def _distance(first, second, scale=255):
    return 100 * sum(abs(a - b) for a, b in zip(first, second)) / (len(first) * scale)


def rank_candidates(reference, candidates, direction, *, method='hybrid', skip_blank=True, limit=24):
    """Deduplicate full tile images across sheets before ranking opposite edges."""
    source = reference.edges[direction]
    seen, matches = set(), []
    for tile in candidates:
        if (skip_blank and tile.blank) or tile.pixels in seen:
            continue
        seen.add(tile.pixels)
        target = tile.edges[OPPOSITE[direction]]
        raw = _distance(source.raw, target.raw)
        smooth = _distance(source.smooth, target.smooth)
        gradient = _distance(source.gradient, target.gradient, 510)
        score = raw if method == 'raw' else smooth if method == 'smooth' else .35 * raw + .5 * smooth + .15 * gradient
        matches.append(EdgeMatch(tile, score, raw, smooth, gradient))
    # Python's stable sort keeps sheet order, then row-major tile order on ties.
    matches.sort(key=lambda match: match.score)
    return matches[:limit]

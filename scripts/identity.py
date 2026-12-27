"""Regenerate the ASCII artwork. Only needed by maintainers, no imaging libraries."""

import html
import itertools
import random

W, H = 104, 57


def cube(shift):
    grid = [[(" ", "") for _ in range(W)] for _ in range(H)]
    rng = random.Random(22)
    blocks = sorted(itertools.product(range(3), repeat=3), key=sum)
    marked = (2, 0, 2)
    blocks.remove(marked)
    for i, j, k in [*blocks, marked]:
        hot = (i, j, k) == marked
        cx = 43 + (i - j) * 14 + (shift if hot else 0)
        cy = 16 + (i + j) * 3.5 + (2 - k) * 8 - (shift * 0.65 if hot else 0)
        for y in range(H):
            for x in range(W):
                dx, dy = abs(x - cx), y - cy
                if dx > 13 or dy < dx / 4 - 3.3 or dy > 10.5 - dx / 4:
                    continue
                if dx == 13 or dy <= dx / 4 - 2.68 or dy >= 9.84 - dx / 4:
                    grid[y][x] = (" ", "")
                    continue
                if abs(dy - (3.25 - dx / 4)) < 0.25 or dx < 0.5 and dy > 3:
                    grid[y][x] = (" ", "")
                    continue
                face = 0 if dy <= 3.25 - dx / 4 else 1 if x < cx else 2
                chars = (
                    ("+x%=+x", "*MM#%W@", "#@88Q@@") if hot else (":-+==++x", "x*#%M#X", "8@@#WMM")
                )
                grid[y][x] = (rng.choice(chars[face]), ("o" if hot else "v") + str(face))
    result = []
    for line in grid:
        row = ""
        for style, group in itertools.groupby(line, key=lambda p: p[1]):
            value = html.escape("".join(t for t, _ in group))
            row += f'<span class="{style}">{value}</span>' if style else value
        result.append(row.rstrip())
    return "\n".join(result).rstrip()


if __name__ == "__main__":
    import re

    print(re.sub("<[^>]*>", "", cube(14)))

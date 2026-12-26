"""Draw ecenn's Wisp Open golf card: bytes counted as strokes.

Pure standard library, deterministic. Writes a 1024x1024 PNG to
/output/entry.png (ENTRY_OUTPUT overrides, for local tests).
"""
import os
import struct
import zlib
from pathlib import Path

W = H = 1024
CREAM = (247, 243, 225)
GREEN = (18, 77, 52)
GREEN2 = (28, 110, 72)
GOLD = (232, 184, 75)
INK = (24, 38, 32)
WHITE = (255, 255, 255)
ROW = (238, 232, 205)
RED = (198, 52, 48)

# 5x7 bitmap glyphs, rows joined by '/'.
GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".####/#..../#..../#..../#..../#..../.####",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".####/#..../#..../#.###/#...#/#...#/.###.",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": "#####/..#../..#../..#../..#../..#../#####",
    "J": "..###/...#./...#./...#./...#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    "X": "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "0": ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    "1": "..#../.##../..#../..#../..#../..#../#####",
    "2": ".###./#...#/....#/...#./..#../.#.../#####",
    "3": "#####/...#./..#../...#./....#/#...#/.###.",
    "4": "...#./..##./.#.#./#..#./#####/...#./...#.",
    "5": "#####/#..../####./....#/....#/#...#/.###.",
    "6": ".###./#..../#..../####./#...#/#...#/.###.",
    "7": "#####/....#/...#./..#../..#../..#../..#..",
    "8": ".###./#...#/#...#/.###./#...#/#...#/.###.",
    "9": ".###./#...#/#...#/.####/....#/....#/.###.",
    " ": "...../...../...../...../...../...../.....",
    ".": "...../...../...../...../...../.##../.##..",
    ":": "...../.##../.##../...../.##../.##../.....",
    "-": "...../...../...../#####/...../...../.....",
    "/": "....#/....#/...#./..#../.#.../#..../#....",
    "'": "..#../..#../.#.../...../...../...../.....",
    "&": ".##../#..#./#.#../.#.../#.#.#/#..#./.##.#",
    "!": "..#../..#../..#../..#../..#../...../..#..",
}

HOLES = [
    ("1 SUM", 170), ("2 FIZZ", 234), ("3 LETTERS", 227),
    ("4 SAY", 250), ("5 ROMAN", 406), ("6 SPIRAL", 238),
    ("7 LIFE", 511), ("8 FACTORS", 315), ("9 MAZE", 596),
    ("10 CALC", 593),
]


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def rect(self, x, y, w, h, color):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, color)

    def line(self, x0, y0, x1, y1, color, thick=3):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            x = x0 + (x1 - x0) * i // steps
            y = y0 + (y1 - y0) * i // steps
            self.circle(x, y, thick, color)

    def text(self, x, y, s, scale, color):
        cx = x
        for ch in s.upper():
            glyph = GLYPHS.get(ch, GLYPHS[" "]).split("/")
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "#":
                        self.rect(cx + gx * scale, y + gy * scale,
                                  scale, scale, color)
            cx += 6 * scale
        return cx

    def text_width(self, s, scale):
        return len(s) * 6 * scale - scale

    def centered(self, y, s, scale, color):
        x = (self.w - self.text_width(s, scale)) // 2
        return self.text(x, y, s, scale, color)

    def png(self):
        raw = b"".join(
            b"\x00" + bytes(self.px[y * self.w * 3:(y + 1) * self.w * 3])
            for y in range(self.h))

        def chunk(kind, data):
            body = kind + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(raw, 9))
                + chunk(b"IEND", b""))


def draw():
    c = Canvas(W, H, CREAM)
    # Fairway sweep along the bottom, clubhouse green header.
    c.circle(512, 1560, 760, GREEN2)
    c.circle(512, 1600, 760, GREEN)
    c.rect(0, 0, W, 196, GREEN)
    c.rect(0, 196, W, 10, GOLD)
    c.centered(40, "THE WISP OPEN", 10, WHITE)
    c.centered(128, "GOLF CARD", 6, GOLD)
    # Flag and ball, top right of the header.
    c.line(918, 150, 918, 44, WHITE, 3)
    for i in range(44):
        c.line(918, 44 + i // 2, 918 + 58 - i, 44 + i // 2, RED, 2)
    c.circle(884, 158, 17, WHITE)
    c.circle(878, 152, 3, GREEN)
    c.circle(890, 160, 3, GREEN)
    # Golfer name plate.
    c.rect(70, 228, 884, 64, WHITE)
    c.rect(70, 228, 884, 6, GOLD)
    c.text(96, 244, "ECENN", 5, INK)
    right = "10 HOLES"
    c.text(928 - c.text_width(right, 5), 244, right, 5, GREEN)
    # Scorecard table: hole, bytes as strokes.
    y = 312
    c.rect(70, y, 884, 48, GREEN)
    c.text(96, y + 10, "HOLE", 4, WHITE)
    c.text(928 - c.text_width("BYTES", 4), y + 10, "BYTES", 4, GOLD)
    y += 48
    for i, (name, byte_count) in enumerate(HOLES):
        if i % 2 == 0:
            c.rect(70, y, 884, 52, ROW)
        else:
            c.rect(70, y, 884, 52, WHITE)
        c.circle(112, y + 26, 15, GREEN2)
        c.text(150, y + 11, name, 4, INK)
        num = str(byte_count)
        c.text(928 - c.text_width(num, 5), y + 8, num, 5, GREEN)
        y += 52
    # Total bar over the fairway.
    c.rect(70, y + 14, 884, 72, INK)
    c.text(96, y + 32, "TOTAL", 5, GOLD)
    total = str(sum(n for _, n in HOLES))
    c.text(928 - c.text_width(total, 6), y + 26, total, 6, WHITE)
    c.centered(962, "BYTES AS STROKES", 4, WHITE)
    return c


def main():
    dest = Path(os.environ.get("ENTRY_OUTPUT", "/output/entry.png"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = draw().png()
    if len(data) > 1024 * 1024:
        raise ValueError("image over the 1 MiB gate")
    dest.write_bytes(data)
    print(dest, len(data))


if __name__ == "__main__":
    main()

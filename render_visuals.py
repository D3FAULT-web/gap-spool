"""Render a blueprint and replay the actual CLI using Pillow alone."""

from pathlib import Path
import subprocess, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
INK = "#081726"
MINT = "#57e4c6"
WHITE = "#edf5ff"
GOLD = "#ffb457"


def font(size):
    for name in (
        "DejaVuSansMono.ttf",
        "consola.ttf",
        "Menlo.ttc",
        "LiberationMono-Regular.ttf",
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def cover():
    im = Image.new("RGB", (1600, 900), INK)
    d = ImageDraw.Draw(im)
    for x in range(0, 1600, 50):
        d.line((x, 0, x, 900), "#102c40")
    for y in range(0, 900, 50):
        d.line((0, y, 1600, y), "#102c40")
    d.text((100, 90), "[OPEN-SOURCE SECURITY SYSTEM]", MINT, font(30))
    d.text((90, 190), "Gap Spool", WHITE, font(152))
    d.text((100, 410), "Audit log sequence reconciliation", WHITE, font(53))
    for n in range(20):
        x = 100 + 70 * n
        gap = n in (6, 7, 16)
        d.rounded_rectangle(
            (x, 575, x + 50, 660), 6, INK if gap else MINT, GOLD if gap else MINT, 4
        )
        if gap:
            d.line((x + 12, 617, x + 38, 617), GOLD, 4)
    d.text(
        (100, 760),
        "Python 3.12  •  Asyncio  •  Typer  •  FastAPI  •  Docker",
        MINT,
        font(31),
    )
    im.save(ROOT / "cover_article.png")


def replay():
    args = ["cli.py", "audit", "--simulate", "--last", "30"]
    lines = (
        subprocess.check_output([sys.executable, *args], cwd=ROOT, text=True)
        .strip()
        .splitlines()
    )
    frames = []
    cmd = "$ python " + " ".join(args)
    for step in range(12 + len(lines)):
        im = Image.new("RGB", (1000, 540), INK)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 1000, 63), "#112f45")
        d.text((36, 18), "GAP SPOOL    /    SYNTHETIC REPLAY", MINT, font(22))
        d.text((35, 88), cmd[: 4 * (step + 1)], WHITE, font(25))
        for j, line in enumerate(lines[: max(0, step - 11)]):
            d.text(
                (36, 148 + j * 37),
                line,
                GOLD if line.startswith(("missing", "duplicates")) else MINT,
                font(23),
            )
        frames.append(im.quantize(64))
    frames[0].save(
        ROOT / "cli_demo.gif",
        save_all=True,
        append_images=frames[1:],
        loop=0,
        duration=[110] * (len(frames) - 1) + [2800],
        optimize=True,
    )


if __name__ == "__main__":
    cover()
    replay()

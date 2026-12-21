"""Draw the phone app's home-screen icons (Pillow, already a dependency). Workstation:
    .venv/bin/python scripts/make_icons.py      -> app/static/icons/*.png
A white photo frame with a red sun and hills on black: the screen's black-and-white theme with its red accent."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "app" / "static" / "icons"
BG, FG, RED = (17, 17, 17), (250, 250, 250), (229, 57, 53)


def draw(size: int, scale: float = 1.0) -> Image.Image:
    """scale < 1 shrinks the artwork towards the centre (maskable icons keep it inside the 80 % safe circle)."""
    S = 1024
    im = Image.new("RGB", (S, S), BG)
    d = ImageDraw.Draw(im)
    def p(x, y):  # artwork coordinates (0..1024) -> canvas, scaled about the centre
        return (S / 2 + (x - S / 2) * scale, S / 2 + (y - S / 2) * scale)
    w = 54 * scale
    l, t, r, b = 176, 236, 848, 748
    d.rounded_rectangle([*p(l, t), *p(r, b)], radius=70 * scale, outline=FG, width=round(w))
    d.ellipse([*p(612, 318), *p(744, 450)], fill=RED)                     # the sun: the app's red accent
    hills = [p(l + 40, b - 40), p(372, 474), p(500, 600), p(600, 520), p(r - 40, b - 40)]
    d.polygon(hills, fill=FG)
    d.rounded_rectangle([*p(440, b + 30), *p(584, b + 30 + 36)], radius=18 * scale, fill=FG)   # stand
    return im.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for size in (180, 192, 512):
        draw(size).save(OUT / f"icon-{size}.png", optimize=True)
    draw(512, scale=0.78).save(OUT / "icon-maskable-512.png", optimize=True)
    draw(64).save(OUT / "favicon-64.png", optimize=True)
    print("icons written to", OUT)


if __name__ == "__main__":
    main()

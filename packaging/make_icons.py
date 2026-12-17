"""Make packaging/icons/ursosync.ico and ursosync.icns from one PNG (needs Pillow; works on every OS).

    python packaging/make_icons.py                       # uses packaging/icons/ursosync.png
    python packaging/make_icons.py path/to/logo.png      # or any square PNG (1024x1024 is ideal)

If there is no PNG yet, a simple placeholder icon is drawn so the installers can still be built.
Replace packaging/icons/ursosync.png with your own artwork and build again.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ICONS = HERE / "icons"


def placeholder(size: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((size * 0.06, size * 0.06, size * 0.94, size * 0.94), radius=size * 0.2, fill=(30, 30, 30, 255))
    d.rounded_rectangle((size * 0.06, size * 0.06, size * 0.94, size * 0.94), radius=size * 0.2,
                        outline=(0, 122, 204, 255), width=int(size * 0.025))
    w = int(size * 0.07)
    # two arrows chasing each other: a sync symbol
    d.line([(size * 0.26, size * 0.40), (size * 0.72, size * 0.40)], fill=(255, 255, 255, 255), width=w)
    d.polygon([(size * 0.72, size * 0.28), (size * 0.84, size * 0.40), (size * 0.72, size * 0.52)], fill=(255, 255, 255, 255))
    d.line([(size * 0.74, size * 0.62), (size * 0.28, size * 0.62)], fill=(0, 122, 204, 255), width=w)
    d.polygon([(size * 0.28, size * 0.50), (size * 0.16, size * 0.62), (size * 0.28, size * 0.74)], fill=(0, 122, 204, 255))
    return img


def main() -> None:
    ICONS.mkdir(exist_ok=True)
    if len(sys.argv) == 1 and (ICONS / "ursosync.ico").exists() and (ICONS / "ursosync.icns").exists():
        print("ursosync.ico and ursosync.icns already exist: nothing to do")
        return
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ICONS / "ursosync.png"
    if src.exists():
        img = Image.open(src).convert("RGBA")
        side = max(img.size)  # pad to a square so nothing is stretched
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
        img = square
        print("using", src)
    else:
        img = placeholder()
        img.save(ICONS / "placeholder.png")
        print("no icon found: drew a placeholder at", ICONS / "placeholder.png")
    big = img.resize((1024, 1024), Image.LANCZOS)
    big.save(ICONS / "ursosync.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    big.save(ICONS / "ursosync.icns")
    print("wrote", ICONS / "ursosync.ico", "and", ICONS / "ursosync.icns")


if __name__ == "__main__":
    main()

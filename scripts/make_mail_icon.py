"""Generate assets/mail_icon.ico -- an envelope in the brand navy.

Run once:  python scripts/make_mail_icon.py
Requires Pillow, which is a build-time dependency only.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw                  # noqa: E402

from dsml.gui.palette import BRAND, BRAND_DEEP    # noqa: E402

SIZES = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
CANVAS = 256


def build() -> Image.Image:
    image = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((24, 56, 232, 200), radius=18, fill=BRAND_DEEP)
    # The flap is two strokes rather than a filled triangle so it still reads
    # at 16px, where a filled shape turns into a solid navy block.
    draw.line((24, 56, 128, 140), fill=BRAND, width=16)
    draw.line((232, 56, 128, 140), fill=BRAND, width=16)
    return image


def main() -> int:
    target = Path(__file__).resolve().parent.parent / "assets" / "mail_icon.ico"
    build().save(target, format="ICO", sizes=SIZES)
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

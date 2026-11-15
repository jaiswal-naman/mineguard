"""Draw the MineGuard AI icon (a safety helmet with a lamp) and build MineGuard.icns."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent


def draw(size: int) -> Image.Image:
    s = size / 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([int(40 * s), int(40 * s), int(984 * s), int(984 * s)], radius=int(220 * s), fill=(27, 31, 36))
    amber, light = (245, 158, 11), (251, 191, 36)
    d.pieslice([int(200 * s), int(250 * s), int(824 * s), int(874 * s)], 180, 360, fill=amber)
    d.rounded_rectangle([int(150 * s), int(540 * s), int(874 * s), int(640 * s)], radius=int(50 * s), fill=amber)
    d.rounded_rectangle([int(472 * s), int(230 * s), int(552 * s), int(420 * s)], radius=int(40 * s), fill=light)
    d.ellipse([int(432 * s), int(440 * s), int(592 * s), int(600 * s)], fill=(27, 31, 36))
    d.ellipse([int(475 * s), int(483 * s), int(549 * s), int(557 * s)], fill=(253, 230, 138))
    for i in range(6):
        x = int((200 + i * 110) * s)
        d.rectangle([x, int(760 * s), x + int(70 * s), int(800 * s)], fill=amber)
    return img


def main() -> None:
    iconset = HERE / "MineGuard.iconset"
    shutil.rmtree(iconset, ignore_errors=True)
    iconset.mkdir()
    for px in (16, 32, 64, 128, 256, 512, 1024):
        draw(px).save(iconset / f"icon_{px}x{px}.png")
        if px <= 512:
            draw(px * 2).save(iconset / f"icon_{px}x{px}@2x.png")
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(HERE / "MineGuard.icns")], check=True)
    draw(1024).save(HERE / "MineGuard.png")
    shutil.rmtree(iconset)
    print("wrote", HERE / "MineGuard.icns")


if __name__ == "__main__":
    main()

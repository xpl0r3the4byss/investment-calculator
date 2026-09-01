"""Generate PWA home-screen icons for Acorns Early Tracker."""
from PIL import Image, ImageDraw
import os


def create_icon(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), "#2E7D32")
    draw = ImageDraw.Draw(img)
    cx = size / 2

    # Stem — tall thin rounded rectangle
    sw = size * 0.08
    draw.rounded_rectangle(
        [cx - sw / 2, size * 0.38, cx + sw / 2, size * 0.80],
        radius=size * 0.04,
        fill="white",
    )

    # Left leaf — oval angled up-left
    draw.ellipse(
        [cx - size * 0.40, size * 0.24, cx - size * 0.01, size * 0.56],
        fill="white",
    )

    # Right leaf — oval angled down-right, slightly lower
    draw.ellipse(
        [cx + size * 0.01, size * 0.36, cx + size * 0.40, size * 0.66],
        fill="white",
    )

    # Top bud — small rounded oval at tip of stem
    br = size * 0.10
    draw.ellipse(
        [cx - br, size * 0.16, cx + br, size * 0.40],
        fill="white",
    )

    # Subtle mid-rib on left leaf (green line)
    lv_x1 = cx - size * 0.21
    lv_y1 = size * 0.30
    lv_x2 = cx - size * 0.20
    lv_y2 = size * 0.50
    draw.line([(lv_x1, lv_y1), (lv_x2, lv_y2)], fill="#2E7D32", width=max(1, int(size * 0.025)))

    return img


if __name__ == "__main__":
    os.makedirs("static", exist_ok=True)
    for px in (192, 512):
        path = f"static/icon-{px}.png"
        create_icon(px).save(path)
        print(f"✓ {path}")

"""Generate placeholder provider icons with brand colors and initials."""

from PIL import Image, ImageDraw, ImageFont
import os

PROVIDERS = {
    "tiscali": ("#004aad", "T"),
    "libero": ("#ff6600", "L"),
    "virgilio": ("#e4002b", "V"),
    "alice": ("#00457c", "A"),
    "outlook": ("#0078d4", "O"),
    "yahoo": ("#6001d2", "Y"),
    "gmail": ("#ea4335", "G"),
    "generic_imap": ("#666666", "+"),
}

SIZE = 64
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "mailstore", "ui", "assets", "providers")
os.makedirs(OUT_DIR, exist_ok=True)

for provider_id, (color, letter) in PROVIDERS.items():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded rectangle background
    draw.rounded_rectangle([(0, 0), (SIZE - 1, SIZE - 1)], radius=12, fill=color)

    # Letter centered
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), letter, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (SIZE - text_w) / 2 - bbox[0]
    y = (SIZE - text_h) / 2 - bbox[1]
    draw.text((x, y), letter, fill="white", font=font)

    out_path = os.path.join(OUT_DIR, f"{provider_id}.png")
    img.save(out_path)
    print(f"Generated: {out_path}")

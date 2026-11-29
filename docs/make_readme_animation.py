"""Generate the README's lightweight animated workflow graphic (requires Pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

font = ImageFont.load_default()
steps = ("CONSENT", "CAPTURE", "APPROVE", "REVIEW", "LEARN")
frames = []
for active in range(len(steps)):
    image = Image.new("RGB", (800, 115), "#203f32")
    draw = ImageDraw.Draw(image)
    for i, label in enumerate(steps):
        x = 20 + i * 157
        draw.rounded_rectangle((x, 30, x + 120, 80), radius=12,
                               fill="#d58c61" if i == active else "#355d4b")
        box = draw.textbbox((0, 0), label, font=font)
        draw.text((x + (120 - box[2]) / 2, 50), label, font=font, fill="white")
        if i < len(steps) - 1:
            draw.text((x + 132, 50), ">", font=font, fill="#d7e6d7")
    frames.append(image)
frames[0].save(Path(__file__).with_name("workflow.gif"), save_all=True,
               append_images=frames[1:], duration=650, loop=0, optimize=True)

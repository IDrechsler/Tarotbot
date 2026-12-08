from PIL import Image, ImageDraw
import os

CARDS = [
    ("0", "THE FOOL"), ("I", "THE MAGICIAN"), ("II", "HIGH PRIESTESS"),
    ("III", "THE EMPRESS"), ("IV", "THE EMPEROR"), ("V", "THE HIEROPHANT"),
    ("VI", "THE LOVERS"), ("VII", "THE CHARIOT"), ("VIII", "STRENGTH"),
    ("IX", "THE HERMIT"), ("X", "WHEEL OF FORTUNE"), ("XI", "JUSTICE"),
    ("XII", "THE HANGED MAN"), ("XIII", "DEATH"), ("XIV", "TEMPERANCE"),
    ("XV", "THE DEVIL"), ("XVI", "THE TOWER"), ("XVII", "THE STAR"),
    ("XVIII", "THE MOON"), ("XIX", "THE SUN"), ("XX", "JUDGEMENT"), ("XXI", "THE WORLD")
]

os.makedirs("cards", exist_ok=True)
for idx, (num, en_name) in enumerate(CARDS):
    img = Image.new("RGB", (400, 650), (24, 16, 42))
    d = ImageDraw.Draw(img)
    d.rectangle([18, 18, 382, 632], outline=(212, 175, 55), width=4)
    d.rectangle([28, 28, 372, 622], outline=(140, 110, 45), width=1)
    d.ellipse([110, 210, 290, 390], outline=(212, 175, 55), width=3)
    d.polygon([(200, 170), (235, 300), (200, 430), (165, 300)], outline=(212, 175, 55), width=2)
    d.text((200, 75), num, fill=(245, 215, 110), anchor="mm")
    d.text((200, 540), en_name, fill=(245, 215, 110), anchor="mm")
    d.text((200, 580), "ARCANA TAROT", fill=(160, 140, 180), anchor="mm")
    img.save(f"cards/card_{idx}.png")
print("22_CARDS_OK")

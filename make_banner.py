import os, glob
from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 350
img = Image.new("RGB", (W, H), (232, 74, 74))
draw = ImageDraw.Draw(img)

# Иконка слева
icon_size = 180
ix, iy = 140, (H - icon_size) // 2
draw.rounded_rectangle([ix, iy, ix + icon_size, iy + icon_size], radius=42, fill=(205, 45, 45))

cx, cy = ix + icon_size // 2, iy + icon_size // 2
cursor = [(cx, cy - 52), (cx + 46, cy + 44), (cx, cy + 26), (cx - 46, cy + 44)]
draw.polygon(cursor, fill=(255, 255, 255))

# Автопоиск рабочего системного шрифта
fonts = glob.glob("/system/fonts/*Bold*.ttf") + glob.glob("/system/fonts/*.ttf")
font_path = fonts[0] if fonts else None

try:
    font_title = ImageFont.truetype(font_path, 96)
    font_sub = ImageFont.truetype(font_path, 38)
except Exception:
    font_title = ImageFont.load_default(size=96)
    font_sub = ImageFont.load_default(size=38)

tx = ix + icon_size + 55
draw.text((tx, iy + 18), "bloczigram", font=font_title, fill=(255, 255, 255))
draw.text((tx + 4, iy + 128), "a Telegram fork for Android", font=font_sub, fill=(245, 245, 245))

out = os.path.expanduser("~/storage/downloads/bloczigram_banner.png")
img.save(out)
print("ГОТОВО! Использован шрифт:", font_path)

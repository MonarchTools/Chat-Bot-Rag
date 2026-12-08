from PIL import Image

# باز کردن عکس
img = Image.open("icon.png")

# ذخیره به فرمت ICO با سایزهای استاندارد
img.save("icon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

print("✅ فایل icon.ico با موفقیت ساخته شد!")
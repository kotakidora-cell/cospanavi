# コスパナビ favicon 生成: オレンジ角丸 + 白い「コ」。PNG/ICO/SVG を site/ に出力。
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(BASE, "site")
FONT = "C:/Windows/Fonts/BIZ-UDGothicB.ttc"
ORANGE = (255, 90, 31, 255)   # --accent #ff5a1f
WHITE = (255, 255, 255, 255)
CHAR = "コ"

def render(size):
    S = size * 4  # 4x でレンダ→縮小でアンチエイリアス
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(S * 0.22)  # 角丸
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=r, fill=ORANGE)
    # 「コ」を中央に。文字をやや大きめに。
    fs = int(S * 0.72)
    f = ImageFont.truetype(FONT, fs)
    bb = d.textbbox((0, 0), CHAR, font=f)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    x = (S - w) / 2 - bb[0]
    y = (S - h) / 2 - bb[1] - int(S * 0.02)
    d.text((x, y), CHAR, font=f, fill=WHITE)
    return img.resize((size, size), Image.LANCZOS)

# PNG各サイズ
png180 = render(180)
png180.save(os.path.join(SITE, "favicon-180.png"))
render(32).save(os.path.join(SITE, "favicon-32.png"))
render(192).save(os.path.join(SITE, "favicon-192.png"))
# ICO (16/32/48 マルチ)
render(48).save(os.path.join(SITE, "favicon.ico"),
                sizes=[(16, 16), (32, 32), (48, 48)])

# SVG (フォント非依存: 「コ」を角丸バー3本=⊐ で描画)
svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
<rect width="100" height="100" rx="22" fill="#ff5a1f"/>
<g fill="#fff">
<rect x="24" y="24" width="52" height="15" rx="7"/>
<rect x="61" y="24" width="15" height="52" rx="7"/>
<rect x="24" y="61" width="52" height="15" rx="7"/>
</g>
</svg>
'''
open(os.path.join(SITE, "favicon.svg"), "w", encoding="utf-8").write(svg)
print("生成:", "favicon.ico / favicon.svg / favicon-32/180/192.png ->", SITE)

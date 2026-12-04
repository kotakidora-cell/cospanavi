# 楽天スーパーSALE「コスパナビ厳選おすすめTOP3」のYouTube Short(縦型1080x1920)。
# 自動カテゴリではなく手選びのキュレーション → コスパ値ではなく推しポイント＋SALE価格で見せる。
# YouTube専用(期間限定アップ想定)。声=青山龍星(男,13)。使い方: python make_supersale_short.py
import os, tempfile
from PIL import ImageDraw
from make_furusato_short import (font, ctext, tsize, wrap, vgrad, rrect, paste_card, dl_image,
                                 build_video, W, H, ORANGE, PINK, YEL, NAVY, WHITE)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RED = (224, 36, 58)            # 楽天SALEの赤系
SALE_PERIOD = "12/4(金)20:00〜12/11(月)01:59"

# rank順(1位が一番おすすめ)。動画は3位→2位→1位の順で出す。
ITEMS = {
    1: {"name": "Anker Power Bank 10000mAh 30W コンセント一体型", "disp": "Ankerモバイルバッテリー", "price": 5990,
        "img": "https://shop.r10s.jp/anker/cabinet/deal/202612ss/a1637_12ss.jpg",
        "point": "コンセント一体型でこれ1台", "point2": "30W急速でスマホもノートPCも",
        "say": "第1位は、アンカーのコンセント一体型モバイルバッテリー。1万ミリアンペアアワーで30ワット急速充電。これ一台でスマホもノートパソコンも充電できて、スーパーセール価格5990円です。"},
    2: {"name": "ロジクール ERGO M575SP ワイヤレストラックボール", "disp": "ロジクール ERGO M575SP", "price": 7980,
        "img": "https://shop.r10s.jp/akindo/cabinet/l42/m575spbk.jpg",
        "point": "親指だけで操作、手首がラク", "point2": "在宅ワークの定番トラックボール",
        "say": "第2位は、ロジクールのトラックボール、エルゴM575。マウスを動かさず親指だけで操作できるので、手首が疲れにくい定番モデル。7980円です。"},
    3: {"name": "Anker Solix C1000 Gen2 ポータブル電源 1024Wh 防水バッグ付", "disp": "Anker Solix C1000 Gen2", "price": 66945,
        "img": "https://shop.r10s.jp/anker/cabinet/images/ankersolix/b1763_normal2.jpg",
        "point": "1024Wh 大容量ポータブル電源", "point2": "防災・車中泊に。防水バッグ付きセット",
        "say": "第3位は、アンカー ソリックス C1000 ジェネレーション2。1024ワットアワーの大容量ポータブル電源。防災や車中泊に心強い、防水バッグ付きセットで6万6945円です。"},
}


def bg(c1, c2):
    img = vgrad(c1, c2)
    return img, ImageDraw.Draw(img)


def scene_intro():
    img, d = bg(RED, (150, 14, 32))
    # 「楽天スーパーSALE」帯(自動伸縮で文字切れ防止)
    cap = "楽天スーパーSALE"
    fs = 70
    while tsize(d, cap, font(fs))[0] > 960 and fs > 40:
        fs -= 2
    hw = max(300, tsize(d, cap, font(fs))[0] / 2 + 46)
    rrect(d, [W/2-hw, 150, W/2+hw, 285], 60, fill=WHITE)
    ctext(d, W/2, 176, cap, font(fs), RED)
    ctext(d, W/2, 440, "コスパナビ厳選", font(96), WHITE, stroke=6, sfill=NAVY)
    ctext(d, W/2, 630, "おすすめ", font(120), YEL, stroke=8, sfill=NAVY)
    ctext(d, W/2, 820, "TOP3", font(240), WHITE, stroke=10, sfill=RED)
    rrect(d, [W/2-470, 1180, W/2+470, 1320], 40, fill=NAVY)
    ctext(d, W/2, 1210, SALE_PERIOD, font(44), YEL)
    ctext(d, W/2, 1440, "この期間だけのお得な3つ", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1520, "買って損しないのはコレ", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1770, "コスパナビ", font(60), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_rank(rank):
    it = ITEMS[rank]
    cols = {3: ((120, 170, 255), (90, 130, 220)), 2: ((190, 195, 205), (150, 155, 170)),
            1: ((255, 200, 70), (255, 150, 40))}
    img, d = bg(*cols[rank])
    bx, by = 175, 240
    d.ellipse([bx-130, by-130, bx+130, by+130], fill=NAVY)
    ctext(d, bx, by-95, "第", font(48), WHITE)
    ctext(d, bx, by-55, str(rank), font(150), YEL)
    ctext(d, bx, by+78, "位", font(40), WHITE)
    if rank == 1:
        d.polygon([(W/2-140, 430), (W/2-70, 520), (W/2, 430), (W/2+70, 520), (W/2+140, 430),
                   (W/2+110, 580), (W/2-110, 580)], fill=YEL, outline=NAVY)
    paste_card(img, it["_img"], W/2, 740, 500)
    # 商品名(短い表示名を自動縮小で1行に。文字切れ防止)
    nm = it.get("disp", it["name"])
    fs = 52
    while tsize(d, nm, font(fs))[0] > W - 120 and fs > 34:
        fs -= 2
    ctext(d, W/2, 1055, nm, font(fs), NAVY)
    # 推しポイント2行
    rrect(d, [70, 1180, W-70, 1330], 36, fill=WHITE)
    ctext(d, W/2, 1200, it["point"], font(48), RED)
    ctext(d, W/2, 1262, it["point2"], font(42), (70, 70, 80))
    # スーパーSALE価格(主役)
    rrect(d, [90, 1400, W-90, 1660], 44, fill=NAVY)
    ctext(d, W/2, 1420, "スーパーSALE価格", font(46), YEL)
    pr = f"{it['price']:,}"
    ctext(d, W/2, 1470, pr, font(150), WHITE)
    pw, _ = tsize(d, pr, font(150))
    d.text((W/2 + pw/2 + 14, 1545), "円", font=font(60), fill=YEL)
    ctext(d, W/2, 1740, "▼ リンクは概要欄から", font(50), NAVY, stroke=3, sfill=WHITE)
    return img


def scene_outro():
    img, d = bg(RED, (150, 14, 32))
    ctext(d, W/2, 330, "気になった商品は", font(70), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 460, "概要欄のリンクから！", font(86), WHITE, stroke=6, sfill=NAVY)
    rrect(d, [60, 720, W-60, 1010], 50, fill=WHITE)
    ctext(d, W/2, 760, "楽天スーパーSALE", font(70), RED)
    ctext(d, W/2, 870, SALE_PERIOD, font(50), NAVY)
    rrect(d, [W/2-430, 1150, W/2+430, 1290], 40, fill=NAVY)
    ctext(d, W/2, 1180, "エントリー＆買い回りでお得", font(46), YEL)
    ctext(d, W/2, 1470, "もっとコスパ比較は", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1560, "cospa-navi.com", font(84), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 1770, "コスパナビ", font(56), WHITE, stroke=4, sfill=NAVY)
    return img


def main():
    outdir = os.path.join(BASE, "shorts"); os.makedirs(outdir, exist_ok=True)
    for r in ITEMS:
        ITEMS[r]["_img"] = dl_image(ITEMS[r]["img"])
    scenes = [(scene_intro(), 4.0),
              (scene_rank(3), 6.5), (scene_rank(2), 6.0), (scene_rank(1), 7.5),
              (scene_outro(), 5.0)]
    tmp = tempfile.mkdtemp(); pngs, durs = [], []
    for i, (im, du) in enumerate(scenes):
        p = os.path.join(tmp, f"s{i}.png"); im.save(p); pngs.append(p); durs.append(du)
    scenes[3][0].save(os.path.join(outdir, "supersale-frame1.png"))
    bgm = os.path.join(outdir, "bgm.mp3")
    bgmp = bgm if os.path.exists(bgm) else None
    out = os.path.join(outdir, "supersale-top3.mp4")
    texts = [
        "楽天スーパーセール開催中。コスパナビが選んだ、この期間だけのおすすめトップ3を紹介します。",
        ITEMS[3]["say"], ITEMS[2]["say"], ITEMS[1]["say"],
        "気になった商品は概要欄のリンクから。楽天スーパーセールは12月11日の深夜1時59分まで。買い回りでさらにお得です。",
    ]
    speaker = int(os.environ["VV_SPEAKER"]) if os.environ.get("VV_SPEAKER") else 13
    import narrate
    if narrate.available():
        narrate.build_narrated_video(pngs, texts, out, bgm=bgmp, speaker=speaker)
        print(f"生成(ナレーション付 話者{speaker}): {out}")
    else:
        build_video(pngs, durs, out, bgm=bgmp)
        print(f"生成(BGMのみ/VOICEVOX未起動): {out}")


if __name__ == "__main__":
    main()

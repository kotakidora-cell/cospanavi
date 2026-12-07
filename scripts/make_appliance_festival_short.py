# 楽天スーパーSALE「家電まつり コスパナビ厳選TOP3」のYouTube Short(縦型1080x1920)。
# 手選びのキュレーション(アイリスオーヤマ大幅値引き家電)。YouTube専用・期間限定アップ想定。声=青山龍星(男,13)。
# 使い方: python make_appliance_festival_short.py
import os, tempfile
from PIL import ImageDraw
from make_furusato_short import (font, ctext, tsize, wrap, vgrad, rrect, paste_card, dl_image,
                                 build_video, W, H, ORANGE, PINK, YEL, NAVY, WHITE)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RED = (224, 36, 58)            # 楽天SALEの赤系
SALE_PERIOD = "12/4(金)20:00〜12/11(金)01:59"

# rank順(1位が一番おすすめ)。動画は3位→2位→1位の順。価格は実ページで確認済み(2026-12-07)。
ITEMS = {
    1: {"name": "アイリスオーヤマ セラミックヒーター ACH-KD12A", "disp": "アイリス セラミックヒーター", "price": 3820, "off": "61%OFF",
        "img": "https://shop.r10s.jp/irisplaza-r/cabinet/12113165/imgrc0114683341.jpg",
        "point": "脱衣所・足元をすぐ暖める", "point2": "自動電源オフ付きで小型・安心",
        "say": "第1位は、アイリスオーヤマのセラミックヒーター。なんと61パーセントオフの3820円。脱衣所やデスクの足元をすぐ暖める小型モデルで、自動電源オフ付きだから安心です。"},
    2: {"name": "アイリスオーヤマ サイクロンスティッククリーナー SCD-124PD-NH", "disp": "アイリス 自動ゴミ回収クリーナー", "price": 29800, "off": "40%OFF",
        "img": "https://shop.r10s.jp/irisplaza-r/cabinet/12113165/imgrc0126136307.jpg",
        "point": "ドックが自動でゴミ回収", "point2": "ゴミ捨ての手間が激減・軽量コードレス",
        "say": "第2位は、アイリスオーヤマのサイクロンスティッククリーナー、マジカリーナ。40パーセントオフの2万9800円。充電ドックがゴミを自動で回収してくれるので、ゴミ捨ての手間がぐっと減ります。"},
    3: {"name": "アイリスオーヤマ スチーム式加湿器 AHM-MHU", "disp": "アイリス スチーム式加湿器", "price": 12800, "off": "",
        "img": "https://shop.r10s.jp/irisplaza-r/cabinet/12113165/imgrc0132542021.jpg",
        "point": "上から給水でお手入れ簡単", "point2": "加熱式で清潔・冬の乾燥対策に",
        "say": "第3位は、アイリスオーヤマのスチーム式加湿器、オヤスミスト。上から給水できて丸洗いもできるお手入れ簡単モデル。加熱式で清潔に使えて、冬の乾燥対策にぴったりです。"},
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
    rrect(d, [W/2-hw, 140, W/2+hw, 275], 60, fill=WHITE)
    ctext(d, W/2, 166, cap, font(fs), RED)
    ctext(d, W/2, 360, "家電まつり", font(130), YEL, stroke=8, sfill=NAVY)
    ctext(d, W/2, 560, "コスパナビ厳選", font(84), WHITE, stroke=6, sfill=NAVY)
    ctext(d, W/2, 760, "TOP3", font(240), WHITE, stroke=10, sfill=RED)
    rrect(d, [W/2-470, 1130, W/2+470, 1270], 40, fill=NAVY)
    ctext(d, W/2, 1160, SALE_PERIOD, font(44), YEL)
    ctext(d, W/2, 1400, "最大61%OFFの大幅値引き家電", font(52), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1490, "買って損しないのはコレ", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1770, "コスパナビ", font(60), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_rank(rank):
    it = ITEMS[rank]
    img, d = bg(RED, (150, 14, 32))   # 全順位とも赤基調で統一(順位はバッジ＋1位の王冠で区別)
    bx, by = 175, 240
    d.ellipse([bx-130, by-130, bx+130, by+130], fill=NAVY, outline=WHITE, width=6)
    ctext(d, bx, by-95, "第", font(48), WHITE)
    ctext(d, bx, by-55, str(rank), font(150), YEL)
    ctext(d, bx, by+78, "位", font(40), WHITE)
    # 割引率チップ(右上・黄地に赤)。大幅値引きの訴求が主役なので目立たせる
    if it.get("off"):
        ow = max(150, tsize(d, it["off"], font(66))[0] / 2 + 40)
        rrect(d, [W-ow*2-40, 150, W-40, 300], 36, fill=YEL)
        ctext(d, W-ow-40, 185, it["off"], font(66), RED)
    if rank == 1:
        d.polygon([(W/2-140, 430), (W/2-70, 520), (W/2, 430), (W/2+70, 520), (W/2+140, 430),
                   (W/2+110, 580), (W/2-110, 580)], fill=YEL, outline=NAVY)
    paste_card(img, it["_img"], W/2, 740, 500)
    # 商品名(短い表示名を自動縮小で1行に。赤背景なので白文字＋紺縁)
    nm = it.get("disp", it["name"])
    fs = 52
    while tsize(d, nm, font(fs))[0] > W - 120 and fs > 34:
        fs -= 2
    ctext(d, W/2, 1055, nm, font(fs), WHITE, stroke=5, sfill=NAVY)
    # 推しポイント2行(白ピル)
    rrect(d, [70, 1180, W-70, 1330], 36, fill=WHITE)
    ctext(d, W/2, 1200, it["point"], font(48), RED)
    ctext(d, W/2, 1262, it["point2"], font(40), (70, 70, 80))
    # スーパーSALE価格(主役・紺パネル)
    rrect(d, [90, 1400, W-90, 1660], 44, fill=NAVY)
    ctext(d, W/2, 1420, "スーパーSALE価格", font(46), YEL)
    pr = f"{it['price']:,}"
    ctext(d, W/2, 1470, pr, font(150), WHITE)
    pw, _ = tsize(d, pr, font(150))
    d.text((W/2 + pw/2 + 14, 1545), "円", font=font(60), fill=YEL)
    ctext(d, W/2, 1740, "▼ リンクは概要欄から", font(50), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_outro():
    img, d = bg(RED, (150, 14, 32))
    ctext(d, W/2, 330, "気になった商品は", font(70), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 460, "概要欄のリンクから！", font(86), WHITE, stroke=6, sfill=NAVY)
    rrect(d, [60, 720, W-60, 1010], 50, fill=WHITE)
    ctext(d, W/2, 755, "楽天スーパーSALE 家電まつり", font(52), RED)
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
              (scene_rank(3), 6.5), (scene_rank(2), 6.5), (scene_rank(1), 7.5),
              (scene_outro(), 5.0)]
    tmp = tempfile.mkdtemp(); pngs, durs = [], []
    for i, (im, du) in enumerate(scenes):
        p = os.path.join(tmp, f"s{i}.png"); im.save(p); pngs.append(p); durs.append(du)
    scenes[3][0].save(os.path.join(outdir, "appliance-festival-frame1.png"))
    scenes[0][0].save(os.path.join(outdir, "appliance-festival-intro.png"))
    bgm = os.path.join(outdir, "bgm.mp3")
    bgmp = bgm if os.path.exists(bgm) else None
    out = os.path.join(outdir, "appliance-festival-top3.mp4")
    texts = [
        "楽天スーパーセールの家電まつり。コスパナビが選んだ、最大61パーセントオフの大幅値引き家電トップ3を紹介します。",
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

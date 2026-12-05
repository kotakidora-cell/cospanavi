# 冬の暖房コスパ特集「電気代が安い順の3タイプ」ショート(縦型1080x1920・赤テイスト)。
# 電気毛布/こたつ/セラミックファンヒーターの各コスパ1位を、電気代の目安で見せる特集。
# 使い方: python make_winter_heating_short.py [youtube|threads]  (既定=youtube)
import os, sys, tempfile
from PIL import ImageDraw
from make_furusato_short import (font, ctext, tsize, wrap, vgrad, rrect, paste_card, dl_image,
                                 build_video, W, H, ORANGE, PINK, YEL, NAVY, WHITE)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RED = (224, 36, 58)

# rank=電気代が安い順(1位=一番省エネ)。動画は3位→1位の順で出す。
ITEMS = {
    1: {"type": "電気毛布", "cost": "1時間 約1円", "price": 4999,
        "img": "https://shop.r10s.jp/ksk-store/cabinet/jrt6042-hs.jpg",
        "use": "寝る前・デスクのピンポイント暖房", "min": "最安 ¥4,999〜",
        "say": "電気代が一番安いのは電気毛布。1時間あたりおよそ1円。寝る前やデスクのピンポイント暖房に最強で、コスパ1位は最安4999円からです。"},
    2: {"type": "こたつ", "cost": "1時間 約3円", "price": 8480,
        "img": "https://shop.r10s.jp/seikotsu/cabinet/25kotatu/10000800.jpg",
        "use": "下半身からぽかぽか・冬の定番", "min": "最安 ¥8,480〜",
        "say": "次に安いのがこたつ。1時間あたりおよそ3円。下半身からしっかり暖まる冬の定番で、1人用の60センチなら8480円から買えます。"},
    3: {"type": "セラミックファンヒーター", "cost": "1時間 約20円〜", "price": 3180,
        "img": "https://shop.r10s.jp/snailax-shop/cabinet/23570-2880.jpg",
        "use": "2秒速暖・脱衣所や足元の即暖に", "min": "最安 ¥3,180〜",
        "say": "速暖ならセラミックファンヒーター。電気代は1時間20円ほどと高めですが、2秒で温風が出るので、脱衣所や足元を短時間だけ暖めるのに便利。本体は3180円からと手頃です。"},
}


def bg(c1, c2):
    img = vgrad(c1, c2)
    return img, ImageDraw.Draw(img)


def scene_intro():
    img, d = bg(RED, (150, 14, 32))
    cap = "冬の暖房 コスパ比較"
    fs = 60
    while tsize(d, cap, font(fs))[0] > 940 and fs > 36:
        fs -= 2
    hw = max(300, tsize(d, cap, font(fs))[0] / 2 + 46)
    rrect(d, [W/2-hw, 150, W/2+hw, 278], 58, fill=WHITE)
    ctext(d, W/2, 174, cap, font(fs), RED)
    ctext(d, W/2, 430, "電気代が安い", font(104), WHITE, stroke=6, sfill=NAVY)
    ctext(d, W/2, 600, "暖房は？", font(120), YEL, stroke=8, sfill=NAVY)
    ctext(d, W/2, 820, "3タイプ", font(200), WHITE, stroke=10, sfill=RED)
    ctext(d, W/2, 1120, "つけっぱなしでも", font(60), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1210, "電気代が安いのはコレ", font(60), WHITE, stroke=4, sfill=NAVY)
    rrect(d, [W/2-430, 1420, W/2+430, 1560], 40, fill=NAVY)
    ctext(d, W/2, 1452, "電気代が安い順にランキング", font(46), YEL)
    ctext(d, W/2, 1770, "コスパナビ", font(60), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_rank(rank):
    it = ITEMS[rank]
    img, d = bg(RED, (150, 14, 32))
    bx, by = 175, 240
    d.ellipse([bx-130, by-130, bx+130, by+130], fill=NAVY, outline=WHITE, width=6)
    ctext(d, bx, by-95, "第", font(48), WHITE)
    ctext(d, bx, by-55, str(rank), font(150), YEL)
    ctext(d, bx, by+78, "位", font(40), WHITE)
    if rank == 1:
        d.polygon([(W/2-140, 430), (W/2-70, 520), (W/2, 430), (W/2+70, 520), (W/2+140, 430),
                   (W/2+110, 580), (W/2-110, 580)], fill=YEL, outline=NAVY)
    paste_card(img, it["_img"], W/2, 730, 480)
    # タイプ名(自動縮小・白文字＋紺縁)
    nm = it["type"]
    fs = 58
    while tsize(d, nm, font(fs))[0] > W - 110 and fs > 34:
        fs -= 2
    ctext(d, W/2, 1035, nm, font(fs), WHITE, stroke=5, sfill=NAVY)
    # 電気代の目安(主役・紺パネル)
    rrect(d, [90, 1160, W-90, 1420], 44, fill=NAVY)
    ctext(d, W/2, 1180, "電気代の目安", font(46), YEL)
    ctext(d, W/2, 1235, it["cost"], font(104), WHITE)
    # 用途＋最安(白ピル)
    rrect(d, [70, 1480, W-70, 1630], 36, fill=WHITE)
    ctext(d, W/2, 1500, it["use"], font(44), RED)
    ctext(d, W/2, 1560, it["min"], font(46), (70, 70, 80))
    ctext(d, W/2, 1740, "▼ 比較はコスパナビで", font(50), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_outro(yt):
    img, d = bg(RED, (150, 14, 32))
    ctext(d, W/2, 320, "電気毛布・こたつ・", font(66), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 420, "ヒーターを徹底比較！", font(72), WHITE, stroke=5, sfill=NAVY)
    rrect(d, [60, 660, W-60, 1010], 50, fill=WHITE)
    ctext(d, W/2, 710, "コスパナビ", font(72), RED)
    ctext(d, W/2, 820, "cospa-navi.com", font(92), NAVY)
    rrect(d, [W/2-470, 1150, W/2+470, 1300], 40, fill=NAVY)
    link = "▼ リンクは 概要欄・コメント欄" if yt else "▼ リンクは プロフィール"
    ctext(d, W/2, 1178, link, font(48), YEL)
    ctext(d, W/2, 1470, "満足度×価格で選べる", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1560, "コスパ比較ツール", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1780, "コスパナビ", font(54), WHITE, stroke=4, sfill=NAVY)
    return img


def main():
    yt = (sys.argv[1] if len(sys.argv) > 1 else "youtube") != "threads"
    outdir = os.path.join(BASE, "shorts"); os.makedirs(outdir, exist_ok=True)
    for r in ITEMS:
        ITEMS[r]["_img"] = dl_image(ITEMS[r]["img"])
    scenes = [(scene_intro(), 4.0),
              (scene_rank(3), 6.5), (scene_rank(2), 6.0), (scene_rank(1), 7.0),
              (scene_outro(yt), 5.0)]
    tmp = tempfile.mkdtemp(); pngs, durs = [], []
    for i, (im, du) in enumerate(scenes):
        p = os.path.join(tmp, f"s{i}.png"); im.save(p); pngs.append(p); durs.append(du)
    scenes[3][0].save(os.path.join(outdir, "winter-heating-frame1.png"))
    bgm = os.path.join(outdir, "bgm.mp3")
    bgmp = bgm if os.path.exists(bgm) else None
    out = os.path.join(outdir, f"winter-heating-top3{'' if yt else '-threads'}.mp4")
    texts = [
        "冬の暖房、つけっぱなしでも電気代が安いのはどれ？人気の3タイプを、電気代の安い順に比べました。",
        ITEMS[3]["say"], ITEMS[2]["say"], ITEMS[1]["say"],
        "電気毛布・こたつ・ヒーターのコスパ比較はコスパナビで。" + ("概要欄のリンクからどうぞ。" if yt else "プロフィールのリンクからどうぞ。"),
    ]
    speaker = int(os.environ["VV_SPEAKER"]) if os.environ.get("VV_SPEAKER") else (13 if yt else 8)
    import narrate
    if narrate.available():
        narrate.build_narrated_video(pngs, texts, out, bgm=bgmp, speaker=speaker)
        print(f"生成(ナレーション付 話者{speaker}): {out}")
    else:
        build_video(pngs, durs, out, bgm=bgmp)
        print(f"生成(BGMのみ/VOICEVOX未起動): {out}")


if __name__ == "__main__":
    main()

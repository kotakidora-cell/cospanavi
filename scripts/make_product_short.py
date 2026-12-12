# 家電コスパランキングのYouTube Short(縦型1080x1920,約23秒)を生成。
# 家電は「最安値・コスパ値」主役(ふるさと版の円/kgとは別)。描画部品はmake_furusato_shortを再利用。
# 使い方: python make_product_short.py <slug(例:microwave)>
import json, os, sys, tempfile, html, re
from PIL import ImageDraw
from make_furusato_short import (font, ctext, tsize, wrap, vgrad, rrect, paste_card, dl_image,
                                 build_video, W, H, ORANGE, PINK, YEL, NAVY, WHITE)

# 赤基調テイストに統一(2026-12-06ユーザー指定)。VIDEO_STYLE.md 参照。
RED = (224, 36, 58)
RED2 = (150, 14, 32)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")

# 商品名の先頭に付く楽天のセール煽り文言(【】【20%OFF】◯日迄 クーポン等)を除去して、実際の商品名から始める
_BRACKET = re.compile(r'[【［\[＜〈].*?[】］\]＞〉]|＼.*?／')
_PROMO_LEAD = re.compile(
    r'^[\s　]*(?:'
    r'\d{1,3}[%％]OFF|最大\d+[%％]OFF|TIME\s*SALE|タイムセール|期間限定|本日限定|限定\d+[^\s　]*|'
    r'\d+\s*\([^)]*\)\s*\d{1,2}[:：]\d{2}\s*迄|[0-9/()月日木金土日水火：:]+迄|レビュー[^\s　]*|'
    r'クーポン[^\s　]*|ポイント\d+倍|P\d+倍|送料無料|即納|当日発送|あす楽|新品|正規品|'
    r'楽天[0-9一１]位|第?[0-9一１]位|話題[^\s　]*|SALE|セール|先着[^\s　]*|数量限定'
    r')[\s　!！・、,\-]*'
)

def clean_name(s):
    s = _BRACKET.sub(' ', s)
    prev = None
    while prev != s:   # 先頭のプロモ語を繰り返し除去
        prev = s
        s = _PROMO_LEAD.sub('', s).lstrip(' 　/／\\!！★☆・')
    s = ' '.join(s.split())
    return s
PCATS = {"microwave": "電子レンジ", "hair-dryer": "ドライヤー", "humidifier": "加湿器",
         "tablet": "タブレット", "air-purifier": "空気清浄機", "robot-cleaner": "ロボット掃除機",
         "earbuds": "ワイヤレスイヤホン", "monitor": "モニター", "kettle": "電気ケトル",
         "portable-power": "ポータブル電源", "stick-cleaner": "スティック掃除機",
         "refrigerator": "冷蔵庫", "washer": "洗濯機", "rice-cooker": "炊飯器", "tv": "テレビ",
         "smartwatch": "スマートウォッチ", "coffee-maker": "コーヒーメーカー", "kotatsu": "こたつ",
         "printer": "プリンター", "fan": "扇風機"}

def bg_scene(c1, c2):
    from PIL import Image
    img = vgrad(c1, c2)
    return img, ImageDraw.Draw(img)

def scene_intro(label, sec_label="家電", unit="台"):
    img, d = bg_scene(RED, RED2)
    # 見出し帯はテキスト幅に合わせて自動伸縮(長いsec_labelでも文字切れしない)
    cap = f"{sec_label}のコスパ比較"
    fs = 48
    while tsize(d, cap, font(fs))[0] > 940 and fs > 30:
        fs -= 2
    hw = max(260, tsize(d, cap, font(fs))[0] / 2 + 44)
    rrect(d, [W/2-hw, 150, W/2+hw, 250], 50, fill=WHITE)
    ctext(d, W/2, 168, cap, font(fs), RED)
    ctext(d, W/2, 430, "コスパ", font(170), WHITE, stroke=8, sfill=NAVY)
    ctext(d, W/2, 620, "ランキング", font(150), YEL, stroke=8, sfill=NAVY)
    lbl = f"【{label}編】"
    fs = 92
    while tsize(d, lbl, font(fs))[0] > 980 and fs > 48:
        fs -= 4
    ctext(d, W/2, 900, lbl, font(fs), WHITE, stroke=7, sfill=NAVY)
    ctext(d, W/2, 1080, "TOP3", font(240), WHITE, stroke=10, sfill=RED)
    ctext(d, W/2, 1420, "安くて満足度が高いのは？", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1500, f"損しない1{unit}はコレ", font(56), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1760, "コスパナビ", font(60), WHITE, stroke=4, sfill=NAVY)
    return img

def scene_rank(rank, m, usuf=None):
    img, d = bg_scene(RED, RED2)   # 全順位とも赤基調で統一(順位はバッジ＋1位の王冠で区別)
    bx, by = 175, 250
    d.ellipse([bx-130, by-130, bx+130, by+130], fill=NAVY, outline=WHITE, width=6)
    ctext(d, bx, by-95, "第", font(48), WHITE)
    ctext(d, bx, by-55, str(rank), font(150), YEL)
    ctext(d, bx, by+78, "位", font(40), WHITE)
    if rank == 1:
        d.polygon([(W/2-140, 470), (W/2-70, 560), (W/2, 470), (W/2+70, 560), (W/2+140, 470),
                   (W/2+110, 620), (W/2-110, 620)], fill=YEL, outline=NAVY)
    paste_card(img, m["_img"], W/2, 800, 520)
    # ブランド(ノーブランドは非表示)。赤背景なので白文字＋紺縁
    y = 1110
    br = m["brand"]
    if "ノーブランド" not in br:
        ctext(d, W/2, y, br[:16], font(44), WHITE, stroke=3, sfill=NAVY); y += 60
    for line in wrap(m["name"], 15):
        y = ctext(d, W/2, y, line, font(48), WHITE, stroke=4, sfill=NAVY) + 8
    # ヒーロー(白パネル)。単価カテゴリ(日用品・ペット)は「1枚あたり単価」を主役に、総額は補足で添える
    if usuf and m.get("unit"):
        rrect(d, [90, 1300, W-90, 1545], 44, fill=WHITE)
        ctext(d, W/2, 1312, f"1{usuf}あたり", font(42), (120, 120, 130))
        pr = f"{m['unit']:,}"
        ctext(d, W/2, 1356, pr, font(150), RED)
        pw, _ = tsize(d, pr, font(150))
        d.text((W/2 + pw/2 + 12, 1430), "円", font=font(54), fill=NAVY)
        amt = m.get("amt")
        sub = f"{round(amt):,}{usuf}で ¥{m['minPrice']:,}" if amt else f"最安 ¥{m['minPrice']:,}"
        ctext(d, W/2, 1575, sub, font(44), WHITE, stroke=4, sfill=NAVY)
        sy, cy = 1650, 1730
    else:
        rrect(d, [90, 1310, W-90, 1560], 44, fill=WHITE)
        ctext(d, W/2, 1325, "最安値", font(42), (120, 120, 130))
        pr = f"{m['minPrice']:,}"
        ctext(d, W/2, 1372, pr, font(160), RED)
        pw, _ = tsize(d, pr, font(160))
        d.text((W/2 + pw/2 + 12, 1450), "円〜", font=font(56), fill=NAVY)
        sy, cy = 1620, 1710
    # コスパ値 + レビュー
    star = "★" * round(m['review'])
    ctext(d, W/2, sy, f"{star} {m['review']:.2f}（{m['reviewCount']:,}件）", font(48), YEL, stroke=3, sfill=NAVY)
    rrect(d, [W/2-160, cy, W/2+160, cy+85], 42, fill=NAVY)
    ctext(d, W/2, cy+12, f"コスパ {round(m['cospa'])}", font(50), YEL)
    return img

def scene_outro(label, slug, sec_label="家電", yt=True):
    img, d = bg_scene(RED, RED2)
    ctext(d, W/2, 300, f"全順位＆他の{sec_label}も", font(64), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 400, "コチラ！", font(120), WHITE, stroke=6, sfill=NAVY)
    rrect(d, [50, 650, W-50, 1010], 50, fill=WHITE)
    ctext(d, W/2, 700, "コスパナビ", font(72), NAVY)
    ctext(d, W/2, 810, "cospa-navi.com", font(100), RED)
    rrect(d, [W/2-470, 1150, W/2+470, 1300], 40, fill=NAVY)
    link = "▼ リンクは 概要欄・コメント欄" if yt else "▼ リンクは プロフィール・スレッド"
    ctext(d, W/2, 1178, link, font(50), YEL)
    ctext(d, W/2, 1420, "満足度×価格で選べる", font(58), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1500, "調整できるコスパ比較ツール", font(52), WHITE, stroke=4, sfill=NAVY)
    return img

def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else "microwave"
    yt = (sys.argv[2] if len(sys.argv) > 2 else "youtube") != "threads"   # 既定=YouTube。threads指定でプロフィール誘導
    outdir = os.path.join(BASE, "shorts"); os.makedirs(outdir, exist_ok=True)
    try:
        from categories import CATEGORIES
        label = CATEGORIES[slug]["label"]
        sec = CATEGORIES[slug].get("section", "kaden")
    except Exception:
        label, sec = PCATS.get(slug, slug), "kaden"
    sec_label = {"nichiyo": "日用品", "pet": "ペット用品"}.get(sec, "家電")
    usuf = ""   # 単価カテゴリ(日用品・ペット)の単位(枚/ロール/kg等)。あれば「1◯あたり単価」を主役にする
    try:
        sec_label = CATEGORIES[slug].get("short_sec", sec_label)   # カテゴリ別の見出し上書き(例:ゲーミング家具)
        usuf = CATEGORIES[slug].get("unit_suffix", "")
    except Exception:
        pass
    unit = usuf or ("つ" if sec == "nichiyo" else "台")   # 助数詞。単価カテゴリは単位(枚等)、飲料日用品は「つ」、家電は「台」
    try:
        unit = CATEGORIES[slug].get("short_unit", unit)   # カテゴリ別の助数詞上書き(例:スマホケース=個)
    except Exception:
        pass
    data = json.load(open(os.path.join(DATA, f"{slug}.json"), encoding="utf-8"))
    top = sorted(data, key=lambda z: -z["cospa"])[:3]
    for m in top:
        raw = html.unescape(m["name"])   # Yahoo由来の &lt; 等を実体化
        cn = clean_name(raw)
        m["name"] = cn if len(cn) >= 6 else raw   # 短くなりすぎたら元名にフォールバック
        m["brand"] = html.unescape(m["brand"])
        m["_img"] = dl_image(m.get("image", ""))
    scenes = [(scene_intro(label, sec_label, unit), 3.0),
              (scene_rank(3, top[2], usuf), 5.0), (scene_rank(2, top[1], usuf), 5.0),
              (scene_rank(1, top[0], usuf), 7.0), (scene_outro(label, slug, sec_label, yt), 5.0)]
    tmp = tempfile.mkdtemp(); pngs, durs = [], []
    for i, (im, du) in enumerate(scenes):
        p = os.path.join(tmp, f"s{i}.png"); im.save(p); pngs.append(p); durs.append(du)
    bgm = os.path.join(outdir, "bgm.mp3")
    out = os.path.join(outdir, f"{slug}-top3{'' if yt else '-threads'}.mp4")
    bgmp = bgm if os.path.exists(bgm) else None
    scenes[3][0].save(os.path.join(outdir, f"{slug}-frame1.png"))
    def bp(m):  # ブランド読み上げ(ノーブランドは省略)
        return f"{m['brand']}、" if "ノーブランド" not in m["brand"] else ""
    def pv(m):  # 価格読み上げ: 単価カテゴリは「1枚あたり約X円」、それ以外は「最安X円」
        if usuf and m.get("unit"):
            return f"1{usuf}あたり約{m['unit']:,}円"
        return f"最安{m['minPrice']:,}円"
    texts = [
        f"{label}のコスパ最強ランキング、トップ3！安くて満足度が高いのはどれ？",
        f"第3位。{bp(top[2])}{pv(top[2])}、コスパ{round(top[2]['cospa'])}。",
        f"第2位。{bp(top[1])}{pv(top[1])}、コスパ{round(top[1]['cospa'])}。",
        f"そして第1位は、{bp(top[0])}{pv(top[0])}、コスパ{round(top[0]['cospa'])}！これが今いちばんお得です。",
        "全順位とコスパ比較はコスパナビで。" + ("概要欄のリンクからどうぞ。" if yt else "プロフィールのリンクからどうぞ。"),
    ]
    # 声の出し分け: YouTube=青山龍星(男,13) / Threads=春日部つむぎ(女,8)。VV_SPEAKER指定時はそれを優先
    speaker = int(os.environ["VV_SPEAKER"]) if os.environ.get("VV_SPEAKER") else (13 if yt else 8)
    import narrate
    if narrate.available():
        narrate.build_narrated_video(pngs, texts, out, bgm=bgmp, speaker=speaker)
        print(f"生成(ナレーション付 話者{speaker}): {out}")
    else:
        build_video(pngs, durs, out, bgm=bgmp)
        print(f"生成(BGMのみ/VOICEVOX未起動): {out} ({sum(durs):.0f}秒)")

if __name__ == "__main__":
    main()

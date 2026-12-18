# シフクラ(飲食店〜夜のお店向けシフト管理SaaS)の紹介ショート(縦型1080x1920)。
# 実際のアプリ操作画面(公開LPの操作デモ=ログイン不要・サンプルデータ)を赤テイストのフレームに埋め込む。
# 画面キャプチャは scripts/shifkura_assets/ に保存済み(localhost:3100 の公開LPから取得)。
# 訴求(ユーザー指定): クリックで予定/希望を集めて共有/10人まで無料/飲食・ガールズバー等 各業態対応。
# 使い方: python make_shifkura_intro_short.py [youtube|threads]
import os, sys, tempfile
from PIL import Image, ImageDraw
from make_furusato_short import (font, ctext, tsize, wrap, vgrad, rrect, build_video,
                                 W, H, YEL, NAVY, WHITE)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AST = os.path.join(BASE, "scripts", "shifkura_assets")
RED = (224, 36, 58)
RED2 = (150, 14, 32)
SIGNUP = "shift.rankingsjp.org"


def bg():
    img = vgrad(RED, RED2)
    return img, ImageDraw.Draw(img)


def fit(d, text, fs0, maxw, lo=36):
    fs = fs0
    while tsize(d, text, font(fs))[0] > maxw and fs > lo:
        fs -= 2
    return fs


def pill(d, cx, cy, text, fs, fill, fg, h=116):
    hw = max(h * 1.1, tsize(d, text, font(fs))[0] / 2 + 46)
    rrect(d, [cx - hw, cy, cx + hw, cy + h], h // 2, fill=fill)
    ctext(d, cx, cy + (h - fs) // 2 - 4, text, font(fs), fg)


def paste_shot(base, name, cx, cy, target_w, border=10, radius=28):
    """実アプリのスクショを、角丸＋白フチ＋影つきで中央(cx,cy)に貼る。"""
    im = Image.open(os.path.join(AST, name)).convert("RGBA")
    scale = target_w / im.width
    tw, th = int(target_w), int(im.height * scale)
    im = im.resize((tw, th), Image.LANCZOS)
    # 角丸マスク
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw-1, th-1], radius=radius, fill=255)
    x, y = int(cx - tw/2), int(cy - th/2)
    # 影
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x+8, y+12, x+tw+8, y+th+12], radius=radius, fill=(0, 0, 0, 90))
    base.alpha_composite(sh) if base.mode == "RGBA" else base.paste(Image.alpha_composite(base.convert("RGBA"), sh).convert("RGB"), (0, 0))
    # 白フチ
    d = ImageDraw.Draw(base)
    rrect(d, [x-border, y-border, x+tw+border, y+th+border], radius+border, fill=WHITE)
    base.paste(im, (x, y), mask)
    return th


def caption(img, d, no, title, sub):
    pill(d, W/2, 120, no, 56, YEL, RED, h=104)
    fs = fit(d, title, 76, W-110, 44)
    ctext(d, W/2, 250, title, font(fs), WHITE, stroke=6, sfill=NAVY)
    if sub:  # 1行に自動縮小(URL等が途中改行で割れないように)
        sfs = fit(d, sub, 52, W-80, 30)
        ctext(d, W/2, 1580, sub, font(sfs), WHITE, stroke=4, sfill=NAVY)


def scene_intro():
    img, d = bg()
    pill(d, W/2, 150, "飲食店〜夜のお店まで", 46, WHITE, RED, h=104)
    ctext(d, W/2, 360, "そのシフト作り", font(70), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 462, "まだ手書き・Excel？", font(70), YEL, stroke=6, sfill=NAVY)
    ctext(d, W/2, 700, "シフクラ", font(230), WHITE, stroke=10, sfill=NAVY)
    rrect(d, [W/2-490, 1060, W/2+490, 1200], 40, fill=NAVY)
    ctext(d, W/2, 1090, "出勤希望 → シフト表が1クリック", font(46), YEL)
    ctext(d, W/2, 1370, "キャバ・ラウンジ・スナックから", font(54), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1450, "飲食・小売・サロンまで対応", font(54), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1760, "シフクラ", font(54), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_phone():
    img = vgrad(RED, RED2); d = ImageDraw.Draw(img)
    caption(img, d, "POINT ①", "出勤希望はURLで集めるだけ",
            "キャストはアプリ不要。配ったURLから入れるだけ")
    img = img.convert("RGBA")
    paste_shot(img, "phone.png", W/2, 870, 620)
    return img.convert("RGB")


def scene_grid():
    img = vgrad(RED, RED2); d = ImageDraw.Draw(img)
    caption(img, d, "POINT ②", "クリックで予定を置くだけ",
            "7〜L・同伴・深夜もそのまま。1クリックでシフト表に")
    img = img.convert("RGBA")
    paste_shot(img, "demo_after.png", W/2, 900, 1000)
    return img.convert("RGB")


def scene_price():
    img, d = bg()
    pill(d, W/2, 120, "POINT ③", 56, YEL, RED, h=104)
    ctext(d, W/2, 300, "10人まで", font(96), WHITE, stroke=7, sfill=NAVY)
    ctext(d, W/2, 440, "ずっと0円", font(150), YEL, stroke=9, sfill=NAVY)
    rrect(d, [90, 680, W-90, 930], 44, fill=WHITE)
    ctext(d, W/2, 720, "11人目〜", font(56), (90, 90, 100))
    ctext(d, W/2, 790, "1人 100円/月", font(104), RED)
    # 料金早見表(白パネル・実際の金額)
    rrect(d, [120, 1020, W-120, 1470], 40, fill=WHITE)
    ctext(d, W/2, 1050, "人数ごとの月額（税込）", font(42), NAVY)
    rows = [("13人", "300円"), ("20人", "1,000円"), ("30人", "2,000円")]
    y = 1150
    for ppl, price in rows:
        d.text((190, y), ppl, font=font(58), fill=(40, 40, 50))
        pw, _ = tsize(d, price, font(58))
        d.text((W-190-pw, y), price, font=font(58), fill=RED)
        if (ppl, price) != rows[-1]:
            d.line([160, y+90, W-160, y+90], fill=(225, 228, 235), width=2)
        y += 108
    ctext(d, W/2, 1560, "店舗・管理者が増えても料金そのまま", font(50), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1760, "シフクラ", font(52), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_more():
    img = vgrad(RED, RED2); d = ImageDraw.Draw(img)
    ctext(d, W/2, 150, "まだまだ、ラクになる", font(66), WHITE, stroke=5, sfill=NAVY)
    img = img.convert("RGBA")
    paste_shot(img, "cards.png", W/2, 760, 1000)
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(["先月コピー・固定シフト一括入力",
                            "確定したらURLで配る・スマホで直せる"]):
        ctext(d, W/2, 1240 + i*72, ln, font(50), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1470, "飲食・ガールズバー・ラウンジ…", font(50), YEL, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1550, "どんなお店の書き方でも", font(50), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1760, "シフクラ", font(52), WHITE, stroke=4, sfill=NAVY)
    return img.convert("RGB")


def scene_outro(yt=True):
    img, d = bg()
    ctext(d, W/2, 300, "まずは無料で", font(78), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 410, "試してみて！", font(96), WHITE, stroke=6, sfill=NAVY)
    rrect(d, [60, 660, W-60, 1000], 50, fill=WHITE)
    ctext(d, W/2, 700, "シフクラ", font(84), NAVY)
    ctext(d, W/2, 820, SIGNUP, font(66), RED)
    rrect(d, [W/2-470, 1120, W/2+470, 1260], 40, fill=NAVY)
    ctext(d, W/2, 1150, "カード登録なし・すぐ使える", font(48), YEL)
    ctext(d, W/2, 1440, "10人まで0円で、", font(58), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1520, "今夜のシフトから軽くなる", font(54), WHITE, stroke=4, sfill=NAVY)
    link = "▼ リンクは 概要欄から" if yt else "▼ リンクは プロフィールから"
    ctext(d, W/2, 1740, link, font(50), WHITE, stroke=4, sfill=NAVY)
    return img


def main():
    yt = (sys.argv[1] if len(sys.argv) > 1 else "youtube") != "threads"
    outdir = os.path.join(BASE, "shorts"); os.makedirs(outdir, exist_ok=True)
    scenes = [
        (scene_intro(), 4.5),
        (scene_phone(), 6.0),
        (scene_grid(), 6.5),
        (scene_price(), 6.0),
        (scene_more(), 6.0),
        (scene_outro(yt), 5.0),
    ]
    tmp = tempfile.mkdtemp(); pngs, durs = [], []
    for i, (im, du) in enumerate(scenes):
        p = os.path.join(tmp, f"s{i}.png"); im.save(p); pngs.append(p); durs.append(du)
    scenes[2][0].save(os.path.join(outdir, "shifkura-grid.png"))
    scenes[1][0].save(os.path.join(outdir, "shifkura-phone-frame.png"))
    bgm = os.path.join(outdir, "bgm.mp3")
    bgmp = bgm if os.path.exists(bgm) else None
    out = os.path.join(outdir, f"shifkura-intro{'' if yt else '-threads'}.mp4")
    texts = [
        "キャバクラ・ラウンジから飲食店まで。そのシフト作り、まだ手書きやエクセルで消耗していませんか？シフクラなら全部ラクになります。",
        "ポイント1。出勤希望はURLで集めるだけ。キャストはアプリもログインも不要。配ったURLから入れるだけです。",
        "ポイント2。あとはクリックで予定を置くだけ。7からエル、同伴、深夜のシフトも、現場の書き方のまま1クリックで表にできます。",
        "ポイント3。料金は10人までずっと0円。11人目からは1人あたり月100円だけ。店舗や管理者が増えても追加料金はありません。",
        "さらに、先月のコピーや固定シフトの一括入力、確定したらURLで配って、スマホでも直せます。どんなお店の書き方にも合います。",
        "まずは無料で、今夜のシフトから試してみてください。シフト、ランキングジェイピー、ドット、オルグ。" if yt
        else "まずは無料で、今夜のシフトから試してみてください。リンクはプロフィールから。",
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

# 飲食店向けシフト管理システム比較のShort(縦型1080x1920,約25秒)を生成。
# 楽天商品ではなく手選びの3サービス(楽々シフト#1/アシフト#2/ジョブカン勤怠#3)を紹介し、cospa-navi.com/shiftへ誘導。
# 使い方: python make_shift_short.py [youtube|threads]
#   youtube(既定)=青山龍星(男,13)・概要欄誘導 / threads=春日部つむぎ(女,8)・プロフィール誘導
import os, sys, tempfile
from PIL import ImageDraw
from make_furusato_short import (font, ctext, tsize, wrap, vgrad, rrect,
                                 build_video, W, H, ORANGE, PINK, YEL, NAVY, WHITE)

RED = (224, 36, 58); RED2 = (150, 14, 32)   # 赤基調テイストに統一(2026-12-06)。VIDEO_STYLE.md参照

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 3サービスのカード内容(上から1位→色は順位で切替)
SERVICES = {
    1: {"name": "楽々シフト", "tag": "水商売〜飲食に強い", "free": "10人まで 0円",
        "lines": ["11人〜は1人50〜100円/月と激安", "7〜L表記・同伴/体入まで対応", "スタッフは登録不要・URLで提出"],
        "say": "第1位は楽々シフト。10人までは0円、増えても1人50円からと激安。7からエルの夜シフト表記や同伴・体入にも対応していて、水商売や飲食にいちばん強いです。"},
    2: {"name": "アシフト", "tag": "シンプル重視", "free": "10名まで 無料",
        "lines": ["登録不要でまず試せる", "勤務可能日からシフト自動作成", "機能は最小限でシンプル"],
        "say": "第2位はアシフト。10名まで無料で、登録不要。機能は最小限でシンプルなので、とにかく手軽に使いたいお店向けです。"},
    3: {"name": "ジョブカン勤怠", "tag": "勤怠もまとめたい", "free": "無料プランあり",
        "lines": ["シフト＋打刻＋休暇管理まで", "大手で導入実績が豊富", "多機能ゆえ設定はやや重め"],
        "say": "第3位はジョブカン勤怠。無料プランがあり、シフトだけでなく打刻や休暇管理までまとめて使えます。勤怠も一緒に管理したいお店向けです。"},
}


def bg(c1, c2):
    img = vgrad(c1, c2)
    return img, ImageDraw.Draw(img)


def scene_intro():
    img, d = bg(RED, RED2)
    cap = "小規模飲食店オーナー必見"
    fs = 52
    while tsize(d, cap, font(fs))[0] > 940 and fs > 30:
        fs -= 2
    hw = max(260, tsize(d, cap, font(fs))[0] / 2 + 44)
    rrect(d, [W/2-hw, 150, W/2+hw, 258], 54, fill=WHITE)
    ctext(d, W/2, 172, cap, font(fs), RED)
    ctext(d, W/2, 420, "シフト管理", font(150), WHITE, stroke=8, sfill=NAVY)
    ctext(d, W/2, 610, "システム比較", font(132), YEL, stroke=8, sfill=NAVY)
    ctext(d, W/2, 900, "無料で使える", font(78), WHITE, stroke=5, sfill=NAVY)
    ctext(d, W/2, 1060, "TOP3", font(240), WHITE, stroke=10, sfill=RED)
    ctext(d, W/2, 1420, "Excelのシフト作りがしんどい…", font(52), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1500, "10名まで無料で始められる3選", font(52), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1760, "コスパナビ", font(60), WHITE, stroke=4, sfill=NAVY)
    return img


def scene_rank(rank):
    s = SERVICES[rank]
    img, d = bg(RED, RED2)   # 全順位とも赤基調で統一(順位はバッジ＋1位の王冠で区別)
    bx, by = 175, 250
    d.ellipse([bx-130, by-130, bx+130, by+130], fill=NAVY, outline=WHITE, width=6)
    ctext(d, bx, by-95, "第", font(48), WHITE)
    ctext(d, bx, by-55, str(rank), font(150), YEL)
    ctext(d, bx, by+78, "位", font(40), WHITE)
    if rank == 1:
        d.polygon([(W/2-140, 470), (W/2-70, 560), (W/2, 470), (W/2+70, 560), (W/2+140, 470),
                   (W/2+110, 620), (W/2-110, 620)], fill=YEL, outline=NAVY)
    # サービス名(赤背景なので白文字＋紺縁)
    ctext(d, W/2, 700, s["name"], font(120), WHITE, stroke=6, sfill=NAVY)
    # タグ(ピル)
    tw = tsize(d, s["tag"], font(46))[0]
    rrect(d, [W/2-tw/2-34, 850, W/2+tw/2+34, 930], 40, fill=NAVY)
    ctext(d, W/2, 864, s["tag"], font(46), YEL)
    # 無料枠(主役・白パネル)
    rrect(d, [90, 1010, W-90, 1210], 44, fill=WHITE)
    ctext(d, W/2, 1030, "無料で使える範囲", font(42), (120, 120, 130))
    ctext(d, W/2, 1085, s["free"], font(104), RED)
    # ポイント3行(赤背景なので白文字＋紺縁)
    y = 1300
    for ln in s["lines"]:
        ctext(d, 150, y, "●", font(44), YEL)
        fs = 50   # 右端(W-40)まではみ出さないよう自動縮小(文字切れ防止)
        while 230 + tsize(d, ln, font(fs))[0] > W - 40 and fs > 34:
            fs -= 2
        ctext(d, 230 + tsize(d, ln, font(fs))[0] / 2, y, ln, font(fs), WHITE, stroke=3, sfill=NAVY)
        y += 120
    return img


def scene_outro(yt):
    img, d = bg(RED, RED2)
    ctext(d, W/2, 300, "料金も機能も", font(64), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 410, "まるごと比較！", font(104), WHITE, stroke=6, sfill=NAVY)
    rrect(d, [50, 650, W-50, 1020], 50, fill=WHITE)
    ctext(d, W/2, 700, "コスパナビ", font(72), NAVY)
    ctext(d, W/2, 810, "cospa-navi.com", font(92), RED)
    ctext(d, W/2, 925, "/shift", font(72), NAVY)
    rrect(d, [W/2-470, 1150, W/2+470, 1300], 40, fill=NAVY)
    link = "▼ リンクは 概要欄・コメント欄" if yt else "▼ リンクは プロフィール・スレッド"
    ctext(d, W/2, 1178, link, font(50), YEL)
    ctext(d, W/2, 1420, "無料で試せる3選を", font(58), WHITE, stroke=4, sfill=NAVY)
    ctext(d, W/2, 1500, "料金・機能で徹底比較", font(58), WHITE, stroke=4, sfill=NAVY)
    return img


def main():
    yt = (sys.argv[1] if len(sys.argv) > 1 else "youtube") != "threads"
    outdir = os.path.join(BASE, "shorts"); os.makedirs(outdir, exist_ok=True)
    scenes = [(scene_intro(), 3.5),
              (scene_rank(3), 6.0), (scene_rank(2), 6.0), (scene_rank(1), 8.0),
              (scene_outro(yt), 5.0)]
    tmp = tempfile.mkdtemp(); pngs, durs = [], []
    for i, (im, du) in enumerate(scenes):
        p = os.path.join(tmp, f"s{i}.png"); im.save(p); pngs.append(p); durs.append(du)
    scenes[3][0].save(os.path.join(outdir, "shift-frame1.png"))
    bgm = os.path.join(outdir, "bgm.mp3")
    bgmp = bgm if os.path.exists(bgm) else None
    out = os.path.join(outdir, f"shift-top3{'' if yt else '-threads'}.mp4")
    texts = [
        "小規模飲食店の経営者さん必見。シフト管理システムのコスパ比較、トップ3！10名まで無料で始められる3つを正直に比べました。",
        SERVICES[3]["say"],
        SERVICES[2]["say"],
        SERVICES[1]["say"],
        "料金も機能もまるごと比較はコスパナビで。" + ("概要欄のリンクからどうぞ。" if yt else "プロフィールのリンクからどうぞ。"),
    ]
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

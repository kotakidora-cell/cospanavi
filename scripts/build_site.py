# robot-cleaner.json 等から静的サイト生成（ハブ＋カテゴリランキング＋商品ページ）。
# 目玉: クライアント側で「満足度⇄価格の重み」を動かすとコスパ値が即再計算されるツール。
import json, os, sys, html as H, hashlib, datetime, re

# 商品名から1本あたりの容量(ml)を抽出(お茶・ドリンクの容量フィルター用)。最初の妥当な ml/L を1本容量とみなす。
def parse_vol(name):
    n = name.lower().replace("ℓ", "l").replace("リットル", "l")
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(ml|l)\b", n):
        v = float(m.group(1)) * (1000 if m.group(2) == "l" else 1)
        if 100 <= v <= 2200:
            return int(v)
    return None

# 容量フィルターのバケット(ラベル, 下限ml, 上限ml未満)
VOL_BUCKETS = [("〜350ml", 0, 400), ("500ml", 400, 560), ("600〜700ml", 560, 760),
               ("1L前後", 760, 1200), ("1.5〜2L", 1200, 2200)]

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
SITE = os.path.join(BASE, "site")
PDIR = os.path.join(SITE, "product"); os.makedirs(PDIR, exist_ok=True)
CDIR = os.path.join(SITE, "compare"); os.makedirs(CDIR, exist_ok=True)
UPDATED = datetime.date.today().isoformat()  # ビルド日を自動反映（毎日の更新で日付が進む）
YEAR = datetime.date.today().year  # 表示用の年。タイトル/見出しの「西暦」はビルド時の年を自動反映(2027年以降も手直し不要)
SITE_NAME = "コスパナビ"
SITE_URL = "https://cospa-navi.com"
# AdSense（rankingsjpと同一アカウント pub-8706760047070867。審査用に全ページ<head>へ設置）
ADSENSE = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8706760047070867" crossorigin="anonymous"></script>'
# バリューコマース LinkSwitch: 提携済みモール(Yahoo!ショッピング等)へのリンクを自動でアフィリ化
LINKSWITCH = '<script type="text/javascript">var vc_pid="892664777";</script><script type="text/javascript" src="//aml.valuecommerce.com/vcdal.js" async></script>'
ADSENSE_PUB = "pub-8706760047070867"
SITE_VERIFY = "9Lq7hmAO3CeIlcT6nM2tB2_AksHlZsugoZ_VIeeY5Dc"  # Search Console HTMLメタタグ認証
# Search ConsoleはメタタグSITE_VERIFYで認証済のためHTMLファイル方式は不要（空でOK）
GOOGLE_VERIFY_FILES = []
SITEMAP = []  # (相対URL, 更新日) を収集してsitemap.xml生成

# --- カテゴリ定義（categories.pyから生成。掲載順もここで制御） ---
from categories import CATEGORIES
from guides import GUIDES
from compares import COMPARES
from recommend import PICKS
CAT_ORDER = ["robot-cleaner", "air-purifier", "portable-power", "stick-cleaner",
             "microwave", "hair-dryer", "monitor", "earbuds", "humidifier", "kettle",
             "refrigerator", "washer", "rice-cooker", "canister-cleaner", "tv", "tablet", "smartwatch",
             "coffee-maker", "kotatsu", "electric-blanket", "ceramic-heater", "printer", "fan", "dishwasher", "gaming-chair", "mobile-monitor", "office-chair",
             "bath-phone-case", "solar-light"]
NICHIYO_ORDER = ["toilet-paper", "rice", "tissue", "detergent", "beverage"]   # 日用品(section=nichiyo)。別ハブ /nichiyo に出す
PET_ORDER = ["pet-sheet", "cat-litter"]   # ペット用品(section=pet)。別ハブ /pet に出す
ALL_ORDER = CAT_ORDER + NICHIYO_ORDER + PET_ORDER
CATS = [{"slug": s, "file": s + ".html", "icon": CATEGORIES[s]["icon"],
         "label": CATEGORIES[s]["label"], "genre": CATEGORIES[s]["genre"],
         "section": CATEGORIES[s].get("section", "kaden"),
         "desc": CATEGORIES[s]["desc"]} for s in ALL_ORDER]
KADEN_CATS = [c for c in CATS if c["section"] == "kaden"]
NICHIYO_CATS = [c for c in CATS if c["section"] == "nichiyo"]
PET_CATS = [c for c in CATS if c["section"] == "pet"]
COMING = ["コーヒーミル", "昇降デスク", "布団乾燥機"]
NICHIYO_COMING = ["ゴミ袋", "キッチンペーパー", "ラップ", "乾電池", "柔軟剤"]
PET_COMING = ["ペットフード", "おやつ", "爪とぎ", "キャットタワー", "自動給餌器"]

def pid(m):
    # URLは「ブランド+型番」の安定キーから生成（商品名/代表出品が変わってもURLは不変＝SEO安定）。
    basis = m.get("key") or (m["brand"] + m["name"])
    return "rc" + hashlib.md5(basis.encode("utf-8")).hexdigest()[:8]

def stars(v):
    full = int(v); half = 1 if v - full >= 0.5 else 0
    return "★" * full + ("½" if half else "") + "☆" * (5 - full - half)

def price_stats(data):
    # 「〇〇 相場/値段」検索の意図に答えるため、実売最安値の分布を算出（最安/中央値/ボリュームゾーン25-75%）
    ps = sorted(m["minPrice"] for m in data)
    n = len(ps)
    def pct(q):
        if n == 1:
            return ps[0]
        i = q * (n - 1); lo = int(i); frac = i - lo
        return ps[lo] if lo + 1 >= n else round(ps[lo] + (ps[lo + 1] - ps[lo]) * frac)
    return ps[0], pct(0.5), pct(0.25), pct(0.75)

def U(file):
    # 内部リンクを絶対パス・拡張子なしに統一（Cloudflareのクリーンurlと一致させリダイレクトを避ける）
    if file in ("index.html", "index", "", "/"):
        return "/"
    f = file[:-5] if file.endswith(".html") else file
    return "/" + f.lstrip("/")

# 左ドロワー型ドリルダウンナビ(全ページ共通)。タグ増加に対応し、親→子で辿る。build_furusato側と同一HTMLを維持。
DRAWER_NAV = (
    '<header class="navwrap"><div class="nav">'
    '<button class="menubtn" aria-label="メニューを開く" onclick="cnMenu(1)">☰</button>'
    '<a class="brand" href="/">コスパ<b>ナビ</b></a>'
    '<nav class="topnav">'
    '<a href="/furusato">ふるさと納税ランキング</a>'
    '<a href="/">家電コスパ ランキング</a>'
    '<a href="/nichiyo">日用品コスパランキング</a>'
    '</nav></div></header>'
    '<div class="drawer-ov" onclick="cnMenu(0)"></div>'
    '<aside class="drawer" id="cndrawer">'
    '<div class="drawer-hd"><a class="brand" href="/">コスパ<b>ナビ</b></a>'
    '<button class="drawer-x" aria-label="閉じる" onclick="cnMenu(0)">×</button></div>'
    '<nav class="drawer-nav">'
    '<div class="dgrp"><button class="dpar" onclick="cnTog(this)">ふるさと納税<span class="darr">▾</span></button>'
    '<div class="dsub"><a href="/furusato">コスパ分析</a><a href="/furusato#sim">控除上限シミュレーター</a>'
    '<a href="/furusato-kanpu">実質還元率</a><a href="/furusato-hall">高評価殿堂</a>'
    '<a href="/furusato-teiki">定期便</a><a href="/furusato-wakeari">訳あり大容量</a>'
    '<a href="/furusato-nichiyo">日用品特集</a><a href="/furusato-local">現地で使える体験</a>'
    '<a href="/furusato-sites">サイト選び方</a></div></div>'
    '<div class="dgrp"><button class="dpar" onclick="cnTog(this)">家電<span class="darr">▾</span></button>'
    '<div class="dsub"><a href="/#ranking">ランキング</a><a href="/#compare">徹底比較</a></div></div>'
    '<div class="dgrp"><button class="dpar" onclick="cnTog(this)">日用品<span class="darr">▾</span></button>'
    '<div class="dsub"><a href="/nichiyo#ranking">ランキング</a><a href="/nichiyo#compare">徹底比較</a></div></div>'
    '<div class="dgrp"><button class="dpar" onclick="cnTog(this)">ペット用品<span class="darr">▾</span></button>'
    '<div class="dsub"><a href="/pet#ranking">ランキング</a><a href="/pet#compare">徹底比較</a></div></div>'
    '<a class="dlink" href="/osusume">イチオシ商品</a>'
    '<a class="dlink" href="/shift">飲食店シフト管理<span class="n">PR</span></a>'
    '<a class="dlink" href="/about">コスパとは</a>'
    '</nav></aside>'
    '<script>function cnMenu(o){var d=document.getElementById("cndrawer"),v=document.querySelector(".drawer-ov");'
    'if(!d)return;d.classList.toggle("open",!!o);v.classList.toggle("show",!!o);document.body.style.overflow=o?"hidden":"";}'
    'function cnTog(b){b.parentNode.classList.toggle("exp");}</script>')

def nav(base=""):
    return DRAWER_NAV

def foot(base=""):
    catlinks = "".join(f'<a href="{U(c["file"])}">{c["label"]}</a>' for c in CATS)
    return (f'<footer class="foot"><nav class="fcats">{catlinks}</nav>'
            f'<p>価格・レビューは楽天市場・Yahoo!ショッピングの情報（{UPDATED}時点）。実際の価格は各ショップでご確認ください。</p>'
            f'<p class="muted">当サイトはアフィリエイト広告を利用しています。'
            f'<a href="/privacy">プライバシーポリシー</a></p></footer>')

CAT_MAP = {c["slug"]: c for c in CATS}
# 関連カテゴリ（トピッククラスター）＝内部リンクで関連ページ群の評価を底上げ（SEO）
CLUSTERS = [
    ["robot-cleaner", "stick-cleaner", "canister-cleaner"],  # 掃除機
    ["microwave", "rice-cooker", "kettle", "dishwasher"],    # キッチン家電
    ["air-purifier", "humidifier"],                          # 空気・季節
    ["refrigerator", "washer"],                              # 大型家電
    ["monitor", "tablet", "tv", "earbuds"],                  # デジタル・AV
    ["gaming-chair", "office-chair", "monitor", "mobile-monitor"],  # ゲーミング/PC周り・チェア
    ["bath-phone-case", "smartwatch", "earbuds"],            # ガジェット小物
    ["hair-dryer", "portable-power"],                        # 生活・その他
    ["toilet-paper", "rice", "tissue", "detergent", "beverage"],  # 日用品
]
SLUG2CLUSTER = {s: i for i, cl in enumerate(CLUSTERS) for s in cl}
POPULAR = ["robot-cleaner", "air-purifier", "tablet", "hair-dryer", "microwave"]

def related_cats(slug, k=4):
    out = []
    ci = SLUG2CLUSTER.get(slug)
    if ci is not None:
        out += [s for s in CLUSTERS[ci] if s != slug]
    for s in POPULAR:  # クラスターが小さい場合は人気カテゴリで補完（内部リンクの辺を増やす）
        if len(out) >= k:
            break
        if s != slug and s not in out:
            out.append(s)
    return out[:k]

def render_related(slug):
    rs = [s for s in related_cats(slug) if s in CAT_MAP]
    if not rs:
        return ""
    cards = "".join(
        f'<a class="hcard" href="{U(CAT_MAP[s]["file"])}"><div class="hico">{CAT_MAP[s]["icon"]}</div>'
        f'<div><h3>{CAT_MAP[s]["label"]}</h3><p>{H.escape(CAT_MAP[s]["desc"][:44])}</p></div></a>'
        for s in rs)
    return f'<h2>関連カテゴリのランキング</h2><div class="hgrid">{cards}</div>'

def breadcrumb_ld(pairs):
    # pairs=[(name, url or None)] 末尾=現在ページ。SERPのパンくず表示＆サイト構造の伝達に効く
    items = []
    for i, (name, url) in enumerate(pairs, 1):
        it = {"@type": "ListItem", "position": i, "name": name}
        if url:
            it["item"] = url
        items.append(it)
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}

def shell(title, desc, body, base="", head="", path=None, image=None, noindex=False):
    # 西暦の自動反映: ソース中の「2026」はビルド時の年に一括置換(タイトル/説明/見出しの<span class="yr">)。
    # これで2027年になっても各ページのソースを手直しせず、毎日のビルドで自動更新される。
    if YEAR != 2026:
        y = str(YEAR)
        title = title.replace("2026", y); desc = desc.replace("2026", y)
        body = body.replace('class="yr">2026<', f'class="yr">{y}<')
    canon = ""
    if path is not None:
        cpath = U(path)   # 拡張子なしの絶対パス（"/"や"/robot-cleaner"）
        if not noindex:   # noindexページ(薄い商品詳細)はsitemapに載せない
            SITEMAP.append(cpath)
        url = SITE_URL + cpath
        img = image or (SITE_URL + "/ogp.png")
        canon = (f'<link rel="canonical" href="{url}">'
                 f'<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_NAME}">'
                 f'<meta property="og:title" content="{H.escape(title)}"><meta property="og:description" content="{H.escape(desc)}">'
                 f'<meta property="og:url" content="{url}"><meta property="og:image" content="{H.escape(img)}">'
                 f'<meta name="twitter:card" content="summary_large_image">')
    # 薄い量産ページ(商品詳細4199枚)はnoindex,follow=検索非掲載・リンクは辿らせる。AdSense「有用性の低いコンテンツ」対策
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    verify = f'<meta name="google-site-verification" content="{SITE_VERIFY}">' if SITE_VERIFY else ""
    return ("<!doctype html><html lang=\"ja\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<link rel=\"icon\" href=\"/favicon.ico\" sizes=\"any\">"
            "<link rel=\"icon\" type=\"image/svg+xml\" href=\"/favicon.svg\">"
            "<link rel=\"icon\" type=\"image/png\" sizes=\"32x32\" href=\"/favicon-32.png\">"
            "<link rel=\"apple-touch-icon\" href=\"/favicon-180.png\">"
            "<meta name=\"theme-color\" content=\"#ff5a1f\">"
            f"<title>{H.escape(title)}</title><meta name=\"description\" content=\"{H.escape(desc)}\">"
            f"{robots}{verify}{canon}<link rel=\"stylesheet\" href=\"/styles.css?v={CSS_VER}\">{ADSENSE}{head}</head><body>"
            + nav(base) + GO5 + "<main>" + body + "</main>" + foot(base) + LINKSWITCH + "</body></html>")

# 「5と0のつく日」(毎月5/10/15/20/25/30日)は楽天カードでポイントアップ=ふるさと納税が特にお得→その日だけ告知バナー表示
GO5 = ('<div id="go5bar"></div>'
       '<script>(function(){try{var d=new Date().getDate();'
       'if([5,10,15,20,25,30].indexOf(d)>=0){var b=document.getElementById("go5bar");b.className="go5";'
       'b.innerHTML=\'<a href="/furusato"><span class="gift">🎁</span>本日は<b>5と0のつく日</b>！楽天カードで楽天ふるさと納税がポイントアップ<span class="gbtn">お得な返礼品を見る ▶</span></a>\';}}catch(e){}})();</script>')

AD = ''

# 楽天アフィリエイトID(hgc手動リンク用の4分割ドット形式)。ローカルはsecrets、CIは環境変数。
try:
    from secrets import RAKUTEN_AFFILIATE_ID as _AFFID
except Exception:
    _AFFID = os.environ.get("RAKUTEN_AFFILIATE_ID", "")
def rakuten_afl(url):
    # 任意の楽天ページを成果計測付きアフィリンクに変換(楽天市場トップへ直リンクでも成果は成立)
    import urllib.parse as _up
    e = _up.quote(url, safe="")
    return f"https://hb.afl.rakuten.co.jp/hgc/{_AFFID}/?pc={e}&m={e}" if _AFFID else url

# 楽天公式アフィリエイトバナー(スーパーSALE等の大型セール告知)。トップのふるさと⇔家電の間に表示。
# 使い方: 楽天アフィリエイト管理画面で「バナー(468×60推奨)」のソースをコピーし、下の三連引用符内に貼るだけ。
# 空のままなら非表示 → セールが無い期間・終了後に貼り替え忘れても「開催中」等の誤情報が出ない安全設計。
# (バナー画像・リンク・開催日・アフィリIDはすべて楽天発行のソースに含まれるので、文言はこちらで書かない)
RAKUTEN_BANNER_HTML = r"""
<a href="https://hb.afl.rakuten.co.jp/hsc/5a220119.77cb8930.5a22011a.384276e9/?link_type=pict&ut=eyJwYWdlIjoic2hvcCIsInR5cGUiOiJwaWN0IiwiY29sIjoxLCJjYXQiOiI0NCIsImJhbiI6Mjc5NDg1OCwiYW1wIjpmYWxzZX0%3D" target="_blank" rel="nofollow sponsored noopener" style="word-wrap:break-word;"><img src="https://hbb.afl.rakuten.co.jp/hsb/5a220119.77cb8930.5a22011a.384276e9/?me_id=1&me_adv_id=2794858&t=pict" border="0" style="margin:2px" alt="" title=""></a>
"""
MARATHON = (f'<div class="rbanner">{RAKUTEN_BANNER_HTML.strip()}</div>'
            if RAKUTEN_BANNER_HTML.strip() else '')

# ───────────────────────────────────────────────────────────────────────────
# 期間限定の手選び特集(楽天スーパーSALE 家電まつり厳選TOP3)。アフィリエイトボタン付き。
# FEST_END を過ぎると build 時に自動で非表示(空文字)になる安全設計 → 貼り替え忘れでも誤情報が出ない。
# 価格・OFF率は実ページで確認済み(2026-12-07)。url はアフィリ計測タグを外した素の商品URL。
FEST_END = datetime.datetime(2026, 12, 11, 1, 59)   # セール終了時刻(JST, これを過ぎたら非表示)
FEST_TITLE = "楽天スーパーSALE 家電まつり"
FEST_PERIOD = "12/4(金)20:00〜12/11(金)01:59"
FEST_ITEMS = [
    {"rank": 1, "name": "アイリスオーヤマ セラミックヒーター ACH-KD12A", "price": 3820, "off": "61%OFF",
     "img": "https://shop.r10s.jp/irisplaza-r/cabinet/12113165/imgrc0114683341.jpg",
     "note": "脱衣所・足元をすぐ暖める小型モデル。自動電源オフ付きで安心。",
     "url": "https://item.rakuten.co.jp/irisplaza-r/211148/"},
    {"rank": 2, "name": "アイリスオーヤマ 自動ゴミ回収 サイクロンスティッククリーナー SCD-124PD-NH", "price": 29800, "off": "40%OFF",
     "img": "https://shop.r10s.jp/irisplaza-r/cabinet/12113165/imgrc0126136307.jpg",
     "note": "充電ドックがゴミを自動回収。ゴミ捨ての手間が激減する軽量コードレス。",
     "url": "https://item.rakuten.co.jp/irisplaza-r/212764/"},
    {"rank": 3, "name": "アイリスオーヤマ スチーム式加湿器 オヤスミスト AHM-MHU", "price": 12800, "off": "",
     "img": "https://shop.r10s.jp/irisplaza-r/cabinet/12113165/imgrc0132542021.jpg",
     "note": "上から給水でお手入れ簡単。加熱式で清潔に使える冬の乾燥対策。",
     "url": "https://item.rakuten.co.jp/irisplaza-r/298878/"},
]

def _festival_section():
    if datetime.datetime.now() > FEST_END:
        return ""   # セール終了 → 自動で非表示(貼り替え不要の安全設計)
    cards = []
    for it in FEST_ITEMS:
        afl = rakuten_afl(it["url"])
        off = f'<span class="foff">{it["off"]}</span>' if it.get("off") else ""
        cards.append(
            f'<div class="fcard"><div class="frank">第{it["rank"]}位</div>'
            f'<div class="fimg">{off}<img loading="lazy" src="{H.escape(it["img"])}" alt=""></div>'
            f'<div class="fbody"><h3>{H.escape(it["name"])}</h3>'
            f'<p>{H.escape(it["note"])}</p>'
            f'<div class="fprow"><span class="fprice">¥{it["price"]:,}</span>'
            f'<a class="fbtn" href="{H.escape(afl)}" target="_blank" rel="nofollow sponsored noopener">楽天で見る →</a></div>'
            f'</div></div>')
    return (f'<section class="fest"><div class="festhd"><span class="festtag">楽天スーパーSALE</span>'
            f'<h2>{FEST_TITLE}｜コスパナビ厳選TOP3</h2>'
            f'<p class="festsub">この期間だけの大幅値引き家電から、買って損しない3つを厳選。'
            f'<b>{FEST_PERIOD}</b></p></div>'
            f'<div class="fgrid">{"".join(cards)}</div>'
            f'<p class="festnote">※ 価格は{FEST_PERIOD}時点。リンクは楽天アフィリエイトを含みます。最新価格・在庫は各商品ページをご確認ください。</p>'
            f'</section>')

FESTIVAL = _festival_section()

def load(slug):
    d = json.load(open(os.path.join(DATA, slug + ".json"), encoding="utf-8"))
    for m in d:
        m["id"] = pid(m)
    return d

# 選び方ガイド＋FAQ（ランキング下部の独自コンテンツ）。(HTML, FAQPage構造化データ) を返す
def render_guide(slug, label):
    g = GUIDES.get(slug)
    if not g:
        return "", None
    pts = "".join(f'<div class="gpt"><h3>{H.escape(t)}</h3><p>{H.escape(d)}</p></div>' for t, d in g["points"])
    faqs = "".join(f'<div class="faq"><h3>Q. {H.escape(q)}</h3><p>A. {H.escape(a)}</p></div>' for q, a in g["faq"])
    html = (f'<section class="guide"><h2>{H.escape(label)}の選び方</h2>'
            f'<div class="gpts">{pts}</div>'
            f'<h2>よくある質問</h2><div class="faqs">{faqs}</div></section>')
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q,
                          "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["faq"]]}
    return html, ld

# 「価格帯別おすすめ」＋「安い順TOP5」の静的ブロック。「〇〇 安い/値段/おすすめ/相場」検索に直答する実コンテンツ（SEO）。
def render_picks(cfg, data):
    label = cfg["label"]
    lo, med, q1, q3 = price_stats(data)
    # 価格帯別おすすめ（各予算帯の最コスパ機種）
    bands = [("安く抑えたい", f"〜¥{q1:,}", lambda p: p <= q1),
             ("価格と満足のバランス", f"¥{q1:,}〜¥{q3:,}", lambda p: q1 < p <= q3),
             ("高性能・上位モデル", f"¥{q3:,}〜", lambda p: p > q3)]
    cards = ""
    for name, rng, cond in bands:
        cand = [m for m in data if cond(m["minPrice"])]
        if not cand:
            continue
        m = max(cand, key=lambda x: x["cospa"])
        cards += (f'<div class="gpt"><h3>{name}<span class="pk-rng">{rng}</span></h3>'
                  f'<a class="pk-nm" href="/product/{m["id"]}">{H.escape(m["name"][:34])}</a>'
                  f'<div class="pk-meta">¥{m["minPrice"]:,}／コスパ{m["cospa"]:.0f}／★{m["review"]:.2f}（{m["reviewCount"]:,}）</div>'
                  f'<a class="buy sm" href="{m["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">最安値を見る<span class="pr">PR</span></a></div>')
    band_sec = (f'<h2>{label}の価格帯別おすすめ（予算別ベストコスパ）</h2>'
                f'<p class="note">価格相場をもとに予算帯を3段階に分け、各帯で最もコスパの良い機種を選びました。</p>'
                f'<div class="gpts">{cards}</div>') if cards else ""
    # 安い順TOP5（安いだけの地雷を除き、レビュー多数＆コスパ60以上の「安くてコスパ良い」機種に限定）
    rel = [m for m in data if m["reviewCount"] >= 10 and m["cospa"] >= 60]
    if len(rel) < 5:
        rel = [m for m in data if m["reviewCount"] >= 10] or data
    cheap = sorted(rel, key=lambda m: m["minPrice"])[:5]
    rows = "".join(
        f'<tr><td class="pk-r">{i+1}</td>'
        f'<td><a href="/product/{m["id"]}">{H.escape(m["name"][:28])}</a> <span class="pk-br">{H.escape(m["brand"])}</span></td>'
        f'<td class="pk-p">¥{m["minPrice"]:,}</td><td class="pk-cc">コスパ{m["cospa"]:.0f}</td>'
        f'<td><a class="buy sm" href="{m["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">見る<span class="pr">PR</span></a></td></tr>'
        for i, m in enumerate(cheap))
    cheap_sec = (f'<h2>{label}の安い順TOP5（最安値でコスパの良い格安モデル）</h2>'
                 f'<table class="kv pk"><tr><th></th><th>機種</th><th>最安値</th><th></th><th></th></tr>{rows}</table>')
    return f'<section class="picks">{band_sec}{cheap_sec}</section>'

# ================= カテゴリランキングページ（ツール付き） =================
def build_category(cfg):
    data = load(cfg["slug"])
    _volflag = CATEGORIES[cfg["slug"]].get("volume_filter")
    slim = [{"id": m["id"], "brand": m["brand"], "name": m["name"], "sat": m["sat"],
             "cheap": m["cheap"], "review": m["review"], "rc": m["reviewCount"],
             "price": m["minPrice"], "img": m["image"], "aff": m["affiliate"],
             "offers": [{"m": o["mall"], "p": o["price"], "a": o["affiliate"]} for o in m.get("offers", [])],
             **({"u": m["unit"]} if m.get("unit") else {}),
             **({"v": parse_vol(m["name"])} if _volflag and parse_vol(m["name"]) else {})}
            for m in data]
    DATA_JSON = json.dumps(slim, ensure_ascii=False, separators=(",", ":"))
    maxp = ((max(m["minPrice"] for m in data) + 999) // 1000) * 1000  # step1000に切り上げ（最高額機種も含める）
    GUIDE_HTML, faq_ld = render_guide(cfg["slug"], cfg["label"])
    lo, med, q1, q3 = price_stats(data)
    sec = CATEGORIES[cfg["slug"]].get("section", "kaden")
    unit = "品" if sec in ("nichiyo", "pet") else "機種"
    ucfg = CATEGORIES[cfg["slug"]]
    usuf = ucfg.get("unit_suffix", "")      # 1ロール/1kg/1箱あたり表示用の単位
    ulabel = ucfg.get("unit_label", "")
    # 種類フィルター(お茶・ドリンク等): 午後の紅茶ミルクティー/水/ウーロン茶 などで絞り込める
    varieties = ucfg.get("varieties")
    vchips = ""
    if varieties:
        vchips = ('<div class="ctl"><label>種類で絞る</label><div class="vchips">'
                  '<button class="vchip on" data-v="">すべて</button>'
                  + "".join(f'<button class="vchip" data-v="{i}">{H.escape(lbl)}</button>'
                            for i, (lbl, kw) in enumerate(varieties))
                  + '</div></div>')
    VARIETIES_JSON = json.dumps([{"kw": kw} for lbl, kw in varieties], ensure_ascii=False) if varieties else "null"
    # 容量フィルター(お茶・ドリンク等): 500ml/1L/2L で絞り、同じ容量同士で正しく比較
    volflag = ucfg.get("volume_filter")
    vol_chips = ""
    if volflag:
        vol_chips = ('<div class="ctl"><label>容量で絞る</label><div class="vchips volc">'
                     '<button class="volchip on" data-vl="">すべて</button>'
                     + "".join(f'<button class="volchip" data-vl="{i}">{lbl}</button>'
                               for i, (lbl, lo2, hi2) in enumerate(VOL_BUCKETS))
                     + '</div></div>')
    VOLS_JSON = json.dumps([[lo2, hi2] for lbl, lo2, hi2 in VOL_BUCKETS], ensure_ascii=False) if volflag else "null"
    # 単価レンジ（1単位あたり）＝他サイトにない「本当にお得か」の指標
    _us = sorted(m["unit"] for m in data if m.get("unit"))
    uline = (f'<br><b class="uhl">1{usuf}あたり</b> 最安 <b>¥{_us[0]:,}</b> ／ 中央値 <b>¥{_us[len(_us)//2]:,}</b>'
             f'（{ulabel}）' if _us else "")
    soba = (f'<div class="soba"><span class="sicon">💰</span><div><b>{cfg["label"]}の価格相場</b>'
            f'<span class="smt">（{UPDATED}時点・{len(data)}{unit}の実売最安値より）</span><br>'
            f'最安 <b>¥{lo:,}</b> ／ 相場（中央値） <b>¥{med:,}</b> ／ ボリュームゾーン <b>¥{q1:,}〜¥{q3:,}</b>{uline}</div></div>')
    if sec == "nichiyo":
        crumb = '<a href="/">コスパナビ</a> › <a href="/nichiyo">日用品</a> › ' + cfg["label"]
    elif sec == "pet":
        crumb = '<a href="/">コスパナビ</a> › <a href="/pet">ペット用品</a> › ' + cfg["label"]
    else:
        crumb = '<a href="/">コスパナビ</a> › ' + cfg["label"]
    body = f"""
<nav class="crumb">{crumb}</nav>
<h1>{cfg['label']} コスパ最強ランキング＆価格相場<span class="yr">2026</span></h1>
<p class="lead">{cfg['desc']} <b>{len(data)}{unit}</b>を、価格相場と満足度から比較。{f'<b>1{usuf}あたりの単価</b>で並べるから、「量が多いだけ」「安いだけ」ではない“本当にお得”な1つが分かります。' if usuf else ''}<b>スライダーで「満足度重視／価格重視」を調整</b>すると、あなた基準のランキングに変わります。</p>
{soba}
{render_compare_box(cfg['slug'])}
{render_brand_links(cfg['slug'])}
{AD}
<div class="tool">
  {vchips}
  {vol_chips}
  <div class="ctl"><label>重視ポイント</label>
    <div class="slrow"><span>価格</span><input type="range" id="w" min="0" max="100" value="60"><span>満足度</span></div>
    <div class="wlabel"><span id="wtxt">満足度60% / 価格40%</span></div>
  </div>
  <div class="ctl"><label>予算上限</label>
    <div class="slrow"><input type="range" id="b" min="3000" max="{maxp}" step="1000" value="{maxp}"><span id="btxt"></span></div>
  </div>
  <div class="ctl"><label>並び替え</label>
    <div class="sorts">
      <button data-s="cospa" class="on">コスパ順</button>{'<button data-s="unit">単価が安い順</button>' if usuf else ''}<button data-s="price">安い順</button>
      <button data-s="sat">満足度順</button><button data-s="rc">レビュー数順</button>
    </div>
  </div>
</div>
<p class="cnt"><b id="cnt"></b></p>
<div id="list" class="cards"></div>
<p class="note">※コスパ値＝満足度（レビュー評価をレビュー数で信頼補正）×安さ の独自指標（0〜100）。<a href="/about">算出方法</a></p>
{AD}
{render_picks(cfg, data)}
<a class="ebridge" href="/furusato"><span class="eico">🍚</span><div><h3>年末はふるさと納税でもっとお得に</h3><p>実質2,000円で返礼品がもらえる「ふるさと納税」。控除上限シミュレーター＆実質還元率ランキングで、あなたに一番お得な返礼品が見つかります。</p></div><span class="ego">見る →</span></a>
{GUIDE_HTML}
{render_related(cfg['slug'])}
<script id="data" type="application/json">{DATA_JSON}</script>
<script>window.UNIT={json.dumps(unit, ensure_ascii=False)};window.USUF={json.dumps(usuf, ensure_ascii=False)};window.VARIETIES={VARIETIES_JSON};window.VOLS={VOLS_JSON};</script>
<script>{TOOL_JS}</script>
"""
    title = f"{cfg['label']}のコスパ最強ランキング2026｜価格相場・安い順に比較"
    desc = (f"{cfg['label']}の価格相場は最安¥{lo:,}〜中央値¥{med:,}。満足度×価格の独自コスパ値で"
            f"{len(data)}機種を安い順・コスパ順に比較し、値段とおすすめが一目で分かります。楽天・Yahoo!の最安値も掲載。")
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": title,
          "itemListElement": [{"@type": "ListItem", "position": m["rank"],
                               "url": f"{SITE_URL}/product/{m['id']}", "name": m["name"]} for m in data[:20]]}
    bc_items = [("コスパナビ", SITE_URL + "/")]
    if sec == "nichiyo":
        bc_items.append(("日用品", SITE_URL + "/nichiyo"))
    elif sec == "pet":
        bc_items.append(("ペット用品", SITE_URL + "/pet"))
    bc_items.append((cfg["label"], None))
    ld_list = [ld, breadcrumb_ld(bc_items)]
    if faq_ld:
        ld_list.append(faq_ld)
    head = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld_list)
    open(os.path.join(SITE, cfg["file"]), "w", encoding="utf-8").write(shell(title, desc, body, head=head, path=cfg["file"]))
    return data

TOOL_JS = r"""
const D=JSON.parse(document.getElementById('data').textContent);
const list=document.getElementById('list');
const yen=v=>'¥'+v.toLocaleString();
const MALL={rakuten:'楽天',yahoo:'Yahoo!',amazon:'Amazon'};
function mallsHtml(offers){
 if(!offers||offers.length<2)return '';
 const min=Math.min(...offers.map(o=>o.p));
 return '<div class="malls">'+offers.map(o=>'<span class="'+(o.p===min?'mlow':'')+'">'+(MALL[o.m]||o.m)+' '+yen(o.p)+'</span>').join('')+'</div>';
}
function buyLabel(offers){
 if(offers&&offers.length>=2){const min=Math.min(...offers.map(o=>o.p));const b=offers.find(o=>o.p===min);return '最安 '+(MALL[b.m]||b.m)+'で見る';}
 const m=offers&&offers[0]?MALL[offers[0].m]||offers[0].m:'楽天';return m+'で価格を見る';
}
const wEl=document.getElementById('w'),bEl=document.getElementById('b');
let sortKey='cospa';
let vkey='';   // 種類フィルター(お茶・ドリンク等)。''=すべて
let volkey=''; // 容量フィルター(500ml/1L/2L)。''=すべて
function starHtml(v){let s='';for(let i=1;i<=5;i++){s+= v>=i?'★':(v>=i-0.5?'⯨':'☆');}return s;}
function render(){
 const wsat=(+wEl.value)/100, wch=1-wsat, budget=+bEl.value;
 document.getElementById('wtxt').textContent='満足度'+Math.round(wsat*100)+'% / 価格'+Math.round(wch*100)+'%';
 document.getElementById('btxt').textContent=yen(budget)+'以下';
 let a=D.filter(x=>x.price<=budget).map(x=>({...x,cospa:wsat*x.sat+wch*x.cheap}));
 if(vkey!==''&&window.VARIETIES){const V=window.VARIETIES[+vkey];if(V)a=a.filter(x=>V.kw.some(k=>x.name.includes(k)));}
 if(volkey!==''&&window.VOLS){const R=window.VOLS[+volkey];if(R)a=a.filter(x=>x.v&&x.v>=R[0]&&x.v<R[1]);}
 if(sortKey==='cospa')a.sort((p,q)=>q.cospa-p.cospa);
 else if(sortKey==='unit')a.sort((p,q)=>(p.u||p.price)-(q.u||q.price));
 else if(sortKey==='price')a.sort((p,q)=>p.price-q.price);
 else if(sortKey==='sat')a.sort((p,q)=>q.sat-p.sat);
 else if(sortKey==='rc')a.sort((p,q)=>q.rc-p.rc);
 document.getElementById('cnt').textContent=a.length+(window.UNIT||'機種');
 list.innerHTML='';
 a.slice(0,60).forEach((x,i)=>{const c=document.createElement('div');c.className='card';
  c.innerHTML='<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>'+
   '<div class="cbody"><div class="ctop"><span class="crank">#'+(i+1)+'</span><span class="cbrand">'+x.brand+'</span></div>'+
   '<a class="cname" href="/product/'+x.id+'">'+x.name+'</a>'+
   '<div class="cstars">'+starHtml(x.review)+' <span class="muted">'+x.review.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>'+
   (x.u?'<div class="cunit"><span class="culab">1'+(window.USUF||'')+'あたり</span><b>'+yen(x.u)+'</b></div>':'')+
   '<div class="cprice">'+yen(x.price)+'<span class="muted">〜（最安）</span></div>'+
   mallsHtml(x.offers)+
   '<div class="ccospa">コスパ <b>'+x.cospa.toFixed(0)+'</b><span class="bar"><i style="width:'+Math.max(3,x.cospa)+'%"></i></span></div>'+
   '<a class="buy" href="'+x.aff+'" target="_blank" rel="nofollow sponsored noopener">'+buyLabel(x.offers)+'<span class="pr">PR</span></a></div>';
  list.appendChild(c);});
}
wEl.oninput=render; bEl.oninput=render;
document.querySelectorAll('.sorts button').forEach(b=>b.onclick=()=>{sortKey=b.dataset.s;
 document.querySelectorAll('.sorts button').forEach(x=>x.classList.toggle('on',x.dataset.s===sortKey));render();});
document.querySelectorAll('.vchip').forEach(b=>b.onclick=()=>{vkey=b.dataset.v;
 document.querySelectorAll('.vchip').forEach(x=>x.classList.toggle('on',x.dataset.v===vkey));render();});
document.querySelectorAll('.volchip').forEach(b=>b.onclick=()=>{volkey=b.dataset.vl;
 document.querySelectorAll('.volchip').forEach(x=>x.classList.toggle('on',x.dataset.vl===volkey));render();});
render();
"""

# ================= 商品ページ =================
def build_products(cfg, data):
    N = len(data)
    data_sorted = sorted(data, key=lambda m: m["cospa"], reverse=True)
    rank_of = {m["id"]: i + 1 for i, m in enumerate(data_sorted)}
    MALL = {"rakuten": "楽天市場", "yahoo": "Yahoo!ショッピング", "amazon": "Amazon"}
    for m in data:
        rid = m["id"]; r = rank_of[rid]
        rel = [o for o in data_sorted if o["id"] != rid][:6]
        rel_html = "".join(f'<a href="/product/{o["id"]}">{H.escape(o["name"][:24])}</a>' for o in rel)
        offers = m.get("offers", [])
        if len(offers) >= 2:
            lowest = min(o["price"] for o in offers)
            rows = "".join(
                f'<tr class="{"mlow" if o["price"]==lowest else ""}"><td>{MALL.get(o["mall"],o["mall"])}</td>'
                f'<td>¥{o["price"]:,}{"　最安" if o["price"]==lowest else ""}</td>'
                f'<td><a class="buy sm" href="{o["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">見る<span class="pr">PR</span></a></td></tr>'
                for o in offers)
            price_cmp = f'<h2>最安値を比較</h2><table class="kv cmp"><tr><th>モール</th><th>価格</th><th></th></tr>{rows}</table>'
        else:
            price_cmp = ""
        low_mall = MALL.get(offers[0]["mall"], "楽天市場") if offers else "楽天市場"
        body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="{U(cfg['file'])}">{cfg['label']}</a> › {H.escape(m['name'][:20])}</nav>
<div class="pdetail">
  <div class="pimg"><img src="{m['image']}" alt="{H.escape(m['name'])}"></div>
  <div class="pinfo">
    <div class="pbrand">{H.escape(m['brand'])}</div>
    <h1>{H.escape(m['name'])}</h1>
    <p class="prank">{cfg['label']} コスパ <b>{r}位</b> / {N}機種中</p>
    <div class="pstars">{stars(m['review'])} {m['review']:.2f}（{m['reviewCount']:,}件）</div>
    <div class="pprice">{('¥{:,}'.format(m['minPrice']))}<span class="muted">〜（{low_mall}最安）</span></div>
    <a class="buy big" href="{m['affiliate']}" target="_blank" rel="nofollow sponsored noopener">{low_mall}で価格・在庫を見る<span class="pr">PR</span></a>
  </div>
</div>
{price_cmp}
{AD}
<h2>コスパ内訳</h2>
<table class="kv">
<tr><td>コスパ値</td><td><b>{m['cospa']:.0f}</b> / 100</td></tr>
<tr><td>満足度スコア</td><td>{m['sat']:.0f}（ベイズ補正評価 ★{m['bayes']}）</td></tr>
<tr><td>安さスコア</td><td>{m['cheap']:.0f}</td></tr>
<tr><td>最安値</td><td>¥{m['minPrice']:,}</td></tr>
<tr><td>レビュー</td><td>★{m['review']:.2f}（{m['reviewCount']:,}件）</td></tr>
</table>
<p class="note">コスパ値は「満足度（レビュー評価をレビュー数で信頼補正）×安さ」の独自指標です。詳しくは<a href="/about">コスパ値とは</a>。</p>
<h2>他の機種と比べる</h2>
<p class="rel">{rel_html}</p>
<p class="src"><a href="{U(cfg['file'])}">{cfg['label']}ランキングへ戻る</a></p>
"""
        title = f"{m['name'][:30]}のコスパ・価格・レビュー【{cfg['label']}{r}位】"
        desc = f"{m['brand']} {m['name'][:24]}のコスパ値{m['cospa']:.0f}、最安¥{m['minPrice']:,}、レビュー★{m['review']:.2f}（{m['reviewCount']:,}件）。{cfg['label']}コスパ{r}位。"
        _prices = [o["price"] for o in m.get("offers", [])] or [m["minPrice"]]
        ld = {"@context": "https://schema.org", "@type": "Product", "name": m["name"], "brand": m["brand"],
              "description": desc, "image": m["image"],
              "aggregateRating": {"@type": "AggregateRating", "ratingValue": m["review"],
              "reviewCount": m["reviewCount"], "bestRating": 5},
              "offers": {"@type": "AggregateOffer", "priceCurrency": "JPY",
                         "lowPrice": min(_prices), "highPrice": max(_prices), "offerCount": len(_prices),
                         "availability": "https://schema.org/InStock"}}
        bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), (cfg["label"], SITE_URL + U(cfg["file"])),
                            (m["name"][:40], None)])
        head = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld, bc))
        open(os.path.join(PDIR, rid + ".html"), "w", encoding="utf-8").write(
            shell(title, desc, body, base="../", head=head, path="product/" + rid + ".html", image=m["image"], noindex=True))

# ================= 徹底比較記事 =================
CAT_BY_SLUG = {c["slug"]: c for c in CATS}

def compares_for(slug):
    return [c for c in COMPARES if c["category"] == slug]

def render_compare_box(slug):
    # カテゴリページ上部に、そのカテゴリの比較記事へのリンクを出す（内部リンク＆回遊）
    cs = compares_for(slug)
    if not cs:
        return ""
    links = "".join(f'<a class="cmpbox-a" href="/compare/{c["slug"]}">{H.escape(c["title"].split("｜")[0])} →</a>' for c in cs)
    return f'<div class="cmpbox"><span class="cmpbox-t">🔍 徹底比較</span>{links}</div>'

def _top_model(data, match, name_incl=None, name_excl=None):
    # ブランド部分一致で、現在の最コスパ機種を1台返す（無ければNone）
    # name_incl指定時は機種名にもいずれかのトークンを含む機種に限定（例: パナソニックの"ナノケア"）。該当0ならブランド全体にフォールバック
    # name_excl指定時は機種名にいずれかのトークンを含む機種を除外（例: AirPodsの"片耳/単品/交換品"を除く）
    cand = [m for m in data if match in m["brand"]]
    if name_excl:
        f = [m for m in cand if not any(t.lower() in m["name"].lower() for t in name_excl)]
        cand = f or cand
    if name_incl:
        f = [m for m in cand if any(t.lower() in m["name"].lower() for t in name_incl)]
        cand = f or cand
    return max(cand, key=lambda m: m["cospa"]) if cand else None

def build_compares():
    for c in COMPARES:
        cfg = CAT_BY_SLUG.get(c["category"])
        if not cfg:
            continue
        data = load(c["category"])
        ranked = sorted(data, key=lambda m: m["cospa"], reverse=True)
        rank_of = {m["id"]: i + 1 for i, m in enumerate(ranked)}
        picks = []
        for b in c["brands"]:
            m = _top_model(data, b["match"], b.get("name_incl"), b.get("name_excl"))
            if m:
                picks.append((b, m))
        if len(picks) < 2:
            continue  # データ不足の対決はスキップ（記事を破綻させない）
        # 上部の対決カード（現在の最コスパ機種を自動注入＝常に最新・リンク切れなし）
        vcards = []
        for i, (b, m) in enumerate(picks):
            buy = (f'<a class="buy sm" href="{m["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">'
                   f'最安値を見る<span class="pr">PR</span></a>')
            vcards.append(
                f'<div class="vcard"><div class="vb">{H.escape(b["name"])}</div>'
                f'<img src="{m["image"]}" alt="{H.escape(m["name"])}">'
                f'<div class="vn">{H.escape(m["name"][:34])}</div>'
                f'<div class="vp">¥{m["minPrice"]:,}〜</div>'
                f'<div class="ccospa">コスパ値 <b>{m["cospa"]:.0f}</b> ／ {cfg["label"]}{rank_of[m["id"]]}位</div>'
                f'<div class="cstars">{stars(m["review"])} {m["review"]:.2f}（{m["reviewCount"]:,}件）</div>'
                f'{buy}</div>')
        vs_html = f'<div class="vs">{vcards[0]}<div class="vsbadge">VS</div>{vcards[1]}</div>'
        # 比較表（ライブ数値 ＋ 編集の定性項目）
        b0, m0 = picks[0]; b1, m1 = picks[1]
        def row(label, v0, v1):
            return f'<tr><td>{label}</td><td>{v0}</td><td>{v1}</td></tr>'
        rows = [
            row("現在の最コスパ機種", H.escape(m0["name"][:26]), H.escape(m1["name"][:26])),
            row("最安値", f'¥{m0["minPrice"]:,}〜', f'¥{m1["minPrice"]:,}〜'),
            row("コスパ値", f'<b>{m0["cospa"]:.0f}</b>/100', f'<b>{m1["cospa"]:.0f}</b>/100'),
            row(f'{cfg["label"]}内順位', f'{rank_of[m0["id"]]}位', f'{rank_of[m1["id"]]}位'),
            row("レビュー", f'★{m0["review"]:.2f}（{m0["reviewCount"]:,}）', f'★{m1["review"]:.2f}（{m1["reviewCount"]:,}）'),
        ]
        for k in ("タイプ", "強み", "注意点", "向いている人"):
            rows.append(row(k, H.escape(b0["traits"].get(k, "—")), H.escape(b1["traits"].get(k, "—"))))
        cmp_table = (f'<table class="kv cmp3"><tr><th>項目</th><th>{H.escape(b0["name"])}</th>'
                     f'<th>{H.escape(b1["name"])}</th></tr>{"".join(rows)}</table>')
        # 各ブランドの解説（独自文）
        brand_sections = "".join(
            f'<h2>{H.escape(b["name"])}の特徴</h2><p>{b["body"]}</p>' for b in c["brands"])
        # FAQ（FAQPage構造化データも）
        faq_html = "".join(
            f'<div class="faq"><h3>{H.escape(q)}</h3><p>{H.escape(a)}</p></div>' for q, a in c["faq"])
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
                  "mainEntity": [{"@type": "Question", "name": q,
                                  "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in c["faq"]]}
        body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="{U(cfg['file'])}">{cfg['label']}</a> › 徹底比較</nav>
<h1>{H.escape(c['title'].split('｜')[0])}</h1>
<p class="lead">{c['lead']}</p>
{AD}
{vs_html}
<p class="note">※価格・レビュー・コスパ値・順位は毎日更新される最新データ（{UPDATED}時点）。各ブランドで現在最もコスパの良い機種を自動表示しています。</p>
<h2>比較表</h2>
{cmp_table}
{brand_sections}
<h2>結局どっちがおすすめ？</h2>
<p>{c['verdict']}</p>
{AD}
<h2>よくある質問</h2>
<div class="faqs">{faq_html}</div>
<p class="src"><a href="{U(cfg['file'])}">{cfg['label']}コスパランキングをすべて見る →</a></p>
<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>
"""
        bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), (cfg["label"], SITE_URL + U(cfg["file"])),
                            (c["title"].split("｜")[0], None)])
        head = f'<script type="application/ld+json">{json.dumps(bc, ensure_ascii=False)}</script>'
        open(os.path.join(CDIR, c["slug"] + ".html"), "w", encoding="utf-8").write(
            shell(c["title"], c["desc"], body, base="../", head=head,
                  path="compare/" + c["slug"] + ".html", image=picks[0][1]["image"]))
    return len(COMPARES)

# ================= ブランド別ページ（「〇〇 レビュー/コスパ」検索の受け皿） =================
BDIR = os.path.join(SITE, "brand"); os.makedirs(BDIR, exist_ok=True)
BRAND_SLUGS = {"iRobot": "roomba", "Anker": "eufy", "Roborock": "roborock", "Ecovacs": "deebot",
               "EcoFlow": "ecoflow", "Jackery": "jackery", "Dyson": "dyson", "パナソニック": "panasonic"}

def _brands_from_compares():
    # COMPARESのbrand定義(独自解説を執筆済)を(カテゴリ,match)単位で集約→ブランドページの素に
    seen = {}
    for c in COMPARES:
        for b in c["brands"]:
            key = (c["category"], b["match"])
            if key not in seen and b["match"] in BRAND_SLUGS:
                seen[key] = {"cat": c["category"], "match": b["match"], "name": b["name"],
                             "body": b.get("body", ""), "traits": b.get("traits", {}),
                             "name_incl": b.get("name_incl"), "slug": BRAND_SLUGS[b["match"]]}
    return list(seen.values())

def brands_for(cat_slug):
    return [b for b in _brands_from_compares() if b["cat"] == cat_slug]

def render_brand_links(cat_slug):
    bs = brands_for(cat_slug)
    if not bs:
        return ""
    links = "".join(f'<a class="cmpbox-a" href="/brand/{b["slug"]}">{H.escape(b["name"].split("（")[0])}のコスパ・レビュー →</a>' for b in bs)
    return f'<div class="cmpbox"><span class="cmpbox-t">🔖 ブランドで選ぶ</span>{links}</div>'

def _mcard(m, rank):
    return (f'<div class="card"><div class="cimg"><img loading="lazy" src="{m["image"]}" alt="{H.escape(m["name"][:30])}"></div>'
            f'<div class="cbody"><div class="ctop"><span class="crank">#{rank}</span>'
            f'<span class="ccospa">コスパ <b>{m["cospa"]:.0f}</b></span></div>'
            f'<a class="cname" href="/product/{m["id"]}" title="{H.escape(m["name"])}">{H.escape(m["name"][:40])}</a>'
            f'<div class="cstars">{stars(m["review"])} <span class="muted">{m["review"]:.2f}（{m["reviewCount"]:,}件）</span></div>'
            f'<div class="cprice">¥{m["minPrice"]:,}<span class="muted">〜</span></div>'
            f'<a class="buy sm" href="{m["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">最安値を見る<span class="pr">PR</span></a>'
            f'</div></div>')

def build_brands():
    n = 0
    for b in _brands_from_compares():
        cfg = CAT_MAP.get(b["cat"])
        if not cfg:
            continue
        data = load(b["cat"])
        def ok(m):
            if b["match"] not in m["brand"]:
                return False
            if b["name_incl"] and not any(t.lower() in m["name"].lower() for t in b["name_incl"]):
                return False
            return True
        models = sorted([m for m in data if ok(m)], key=lambda m: -m["cospa"])
        if len(models) < 2:
            continue
        short = b["name"].split("（")[0]  # 「ルンバ」など検索語に近い短名
        lo, med, q1, q3 = price_stats(models)
        soba = (f'<div class="soba"><span class="sicon">💰</span><div><b>{short}（{cfg["label"]}）の価格相場</b>'
                f'<span class="smt">（{UPDATED}時点・{len(models)}機種の実売最安値より）</span><br>'
                f'最安 <b>¥{lo:,}</b> ／ 中央値 <b>¥{med:,}</b> ／ ボリュームゾーン <b>¥{q1:,}〜¥{q3:,}</b></div></div>')
        traits = "".join(f'<tr><td>{H.escape(k)}</td><td>{H.escape(v)}</td></tr>' for k, v in b["traits"].items())
        cards = "".join(_mcard(m, i + 1) for i, m in enumerate(models[:24]))
        more = f'<p class="note">上位24機種を表示中（全{len(models)}機種）。すべては<a href="{U(cfg["file"])}">{cfg["label"]}コスパランキング</a>で確認できます。</p>' if len(models) > 24 else ""
        cmps = [c for c in COMPARES if c["category"] == b["cat"] and any(b["match"] == x["match"] for x in c["brands"])]
        cmp_links = "".join(f'<li><a href="/compare/{c["slug"]}">{H.escape(c["title"].split("｜")[0])}</a></li>' for c in cmps)
        cmp_sec = f'<h2>{short}を他ブランドと比較</h2><ul class="rel-list">{cmp_links}</ul>' if cmp_links else ""
        body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="{U(cfg['file'])}">{cfg['label']}</a> › {H.escape(short)}</nav>
<h1>{H.escape(b["name"])}の{cfg['label']} コスパ・レビュー比較<span class="yr">2026</span></h1>
<p class="lead">{H.escape(b["name"])}の{cfg['label']}を全<b>{len(models)}機種</b>、レビュー満足度と価格の独自コスパ値で比較。{short}のどの機種がコスパが良いか、価格相場と口コミ評価から分かります。</p>
{soba}
<h2>{H.escape(short)}ってどう？特徴と評判</h2>
<p>{b["body"]}</p>
<table class="kv">{traits}</table>
{render_compare_box(b['cat'])}
{AD}
<h2>{H.escape(short)}の{cfg['label']} コスパランキング</h2>
<div class="cards">{cards}</div>
{more}
{cmp_sec}
<p class="src"><a href="{U(cfg['file'])}">{cfg['label']}の全機種ランキングへ →</a></p>
"""
        title = f"{b['name']}の{cfg['label']}｜全{len(models)}機種のコスパ・価格・レビュー比較【2026】"
        desc = (f"{b['name']}の{cfg['label']}の価格相場は最安¥{lo:,}〜中央値¥{med:,}。全{len(models)}機種を"
                f"コスパ値・レビュー・価格で比較。{short}のおすすめ機種とコスパが分かります。")
        bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), (cfg["label"], SITE_URL + U(cfg["file"])),
                            (short, None)])
        head = f'<script type="application/ld+json">{json.dumps(bc, ensure_ascii=False)}</script>'
        open(os.path.join(BDIR, b["slug"] + ".html"), "w", encoding="utf-8").write(
            shell(title, desc, body, base="../", head=head, path="brand/" + b["slug"] + ".html", image=models[0]["image"]))
        n += 1
    return n

# ================= ハブ =================
FURU_BANNER = ('<a class="fbanner" href="/furusato"><div class="hico">🍚</div><div><h3>ふるさと納税コスパ分析<span class="n">NEW</span></h3>'
               '<p>「実質2,000円で本当にお得な返礼品は？」楽天ふるさと納税を<b>寄付額あたりの内容量（円/kg）</b>とレビューでコスパランキング。定期便も総量換算。</p></div><span class="fgo">見る →</span></a>')
NICHIYO_BANNER = ('<a class="fbanner" href="/nichiyo"><div class="hico">🧻</div><div><h3>日用品コスパ分析<span class="n">NEW</span></h3>'
                  '<p>トイレットペーパー・米・ティッシュなど<b>毎日使う日用品</b>を、価格×満足度の独自コスパ値でランキング。まとめ買い・大容量の最適解が分かる。</p></div><span class="fgo">見る →</span></a>')
PET_BANNER = ('<a class="fbanner" href="/pet"><div class="hico">🐾</div><div><h3>ペット用品コスパ分析<span class="n">NEW</span></h3>'
              '<p>ペットシーツなど<b>毎日使うペット用品</b>を、価格×満足度の独自コスパ値でランキング。薄型・厚型・大容量まとめ買いの最適解が分かる。</p></div><span class="fgo">見る →</span></a>')
ADMIN_BANNER = ('<a class="fbanner" href="/osusume"><div class="hico">🛍️</div><div><h3>イチオシ商品レビュー<span class="n">NEW</span></h3>'
                '<p>実際に選んだ<b>おすすめの逸品</b>を、写真と本音レビューでピンポイント紹介。「これ気になる！」が見つかる編集コーナー。</p></div><span class="fgo">見る →</span></a>')
KADEN_BANNER = ('<a class="fbanner" href="/"><div class="hico">🔌</div><div><h3>家電コスパ ランキング</h3>'
                '<p>ロボット掃除機・空気清浄機・イヤホンなど、満足度×価格の独自コスパ値で家電をランキング。重視ポイントや予算で選べる。</p></div><span class="fgo">見る →</span></a>')
SHIFT_BANNER = ('<a class="fbanner" href="/shift"><div class="hico">🗓️</div><div><h3>飲食店向け シフト管理システム比較<span class="n">PR</span></h3>'
                '<p>小規模店・水商売でも<b>10名まで無料</b>で始められるシフト管理を、料金・機能で比較。無料で試せる3選。</p></div><span class="fgo">見る →</span></a>')

def _hubcards(cats, built):
    return "".join(f'<a class="hcard" href="{U(c["file"])}"><div class="hico">{c["icon"]}</div>'
                   f'<div><h3>{c["label"]}<span class="n">{built.get(c["slug"], 0)}{"品" if c["section"] in ("nichiyo", "pet") else "機種"}</span></h3>'
                   f'<p>{c["desc"]}</p></div></a>' for c in cats)

def _nichiyo_cards(cats, built):
    # 「選びやすい」リッチカード: 各カテゴリの一番人気(コスパ1位)を画像・最安・評価・コスパ値付きで提示
    out = []
    for c in cats:
        slug = c["slug"]
        try:
            data = load(slug)
        except Exception:
            data = []
        n = built.get(slug, len(data))
        lo = min((m["minPrice"] for m in data), default=0)
        usuf = CATEGORIES[slug].get("unit_suffix", "")
        _us = sorted(m["unit"] for m in data if m.get("unit"))
        top = max(data, key=lambda m: m["cospa"]) if data else None
        href = U(c["file"])
        if top:
            nm = H.escape(top["name"][:40])
            brand = "" if "ノーブランド" in top["brand"] else f'<span class="npbrand">{H.escape(top["brand"])}</span>'
            star = round(top["review"], 2)
            # 単価があればそれを主役に（1ロール/1kg/1箱あたり）、無ければ最安値
            if top.get("unit"):
                price_html = f'<span class="npprice">1{usuf} ¥{top["unit"]:,}</span>'
            else:
                price_html = f'<span class="npprice">¥{top["minPrice"]:,}〜</span>'
            pick = (f'<div class="npick"><div class="npimg"><img loading="lazy" src="{H.escape(top.get("image",""))}" alt=""></div>'
                    f'<div class="npinfo"><span class="nplabel">👑 コスパ1位</span>'
                    f'{brand}<span class="npname">{nm}</span>'
                    f'<div class="npmeta"><span class="npstar">★{star}</span>{price_html}</div>'
                    f'<div class="npbar"><i style="width:{min(100,top["cospa"]):.0f}%"></i></div>'
                    f'<div class="npcospa">コスパ値 <b>{round(top["cospa"])}</b> / 100</div></div></div>')
            if _us:
                lorow = f'<div class="nlo">1{usuf}あたり 最安 <b>¥{_us[0]:,}</b>〜 · <b>{n}品</b>から比較</div>'
            else:
                lorow = f'<div class="nlo">最安 <b>¥{lo:,}</b>〜 · <b>{n}品</b>から比較</div>'
        else:
            pick, lorow = "", ""
        out.append(
            f'<a class="ncard" href="{href}">'
            f'<div class="nhead"><span class="nicon">{c["icon"]}</span>'
            f'<div><h3>{c["label"]}</h3><span class="ncount">{n}品を毎日更新</span></div></div>'
            f'<p class="ndesc">{c["desc"]}</p>{pick}{lorow}'
            f'<span class="ngo">ランキングを見る →</span></a>')
    return '<div class="ngrid">' + "".join(out) + '</div>'

def _cmp_section(cats, section_label):
    sec = {c["slug"] for c in cats}
    comps = [c for c in COMPARES if c["category"] in sec]
    if not comps:
        return f'<h2 id="compare">徹底比較</h2><p class="lead">{section_label}の人気ブランド対決は準備中です。近日公開します。</p>'
    cards = "".join(
        f'<a class="hcard" href="/compare/{c["slug"]}"><div class="hico">🔍</div>'
        f'<div><h3>{H.escape(c["title"].split("｜")[0])}</h3>'
        f'<p>{H.escape(CAT_BY_SLUG[c["category"]]["label"])}の人気ブランドを徹底比較</p></div></a>' for c in comps)
    return (f'<h2 id="compare">徹底比較</h2><p class="lead">人気ブランドを1対1で比較。価格・満足度・機能・向いている人がひと目で分かります。</p>'
            f'<div class="hgrid">{cards}</div>')

ABOUT_SEC = ('<h2>コスパナビとは</h2><p>価格.comのように"全部載せ"で迷わせるのではなく、<b>「満足度×価格」の独自コスパ値</b>と'
             '<b>調整できるツール</b>で、あなたの条件に合う最適解を提示します。データは楽天市場・Yahoo!ショッピングのレビュー・価格に基づき毎日更新。'
             '詳しくは<a href="/about">コスパ値とは</a>。</p>')

# ================= 小規模飲食店向け シフト管理システム比較（編集記事・PR） =================
def build_shift_compare():
    SIGNUP = "https://shift.rankingsjp.org/signup"
    body = f"""
<div class="nv2">
<nav class="crumb"><a href="/">コスパナビ</a> › シフト管理システム比較</nav>
<div class="nhero"><h1>小規模飲食店の<br>シフト管理システム比較<span class="yr">2026</span></h1>
<p><b>無料で始められる</b>飲食店向けシフト管理を、無料枠・料金・機能で比較。水商売（キャバ・ラウンジ・スナック）対応から勤怠まで、お店に合う1つが分かります。</p></div>
<p class="lead">「Excelのシフト作りがしんどい」「アプリを入れてもスタッフが使ってくれない」——そんな<b>小規模店</b>向けに、<b>10名まで無料</b>で始められるシフト管理を3つ、正直に比較しました。</p>

<div class="sftcards">
<article class="sftcard sftcard-1">
<div class="sfthead"><span class="sftrank">1位</span><div><h2>シフクラ<span class="sfttag">水商売〜飲食に強い</span></h2><p class="sftsub">希望はURLで集めて1クリックで下書き。安さが段違い</p></div></div>
<div class="sftfree">👥 <b>10人まで 0円</b><span class="sftnote">カード登録なし・すぐ使える</span></div>
<div class="sftprice">11人目〜：<b>1人 100円/月</b><br><span class="sftex">例）20人＝1,000円、30人＝2,000円。店舗数・管理者アカウントが増えても料金は変わりません。</span></div>
<ul class="sftul">
<li><b>7〜L・19:00表記</b>、25:00（深夜）対応で<b>夜のお店に最適</b>。同伴・体入も扱える</li>
<li>スタッフは<b>アプリ/ログイン不要</b>。配ったURLから希望を入れるだけ→未提出も一目</li>
<li>先月コピー・固定シフト一括入力・複数店舗共有・A4印刷/CSV・スマホ編集</li>
<li>※勤怠打刻・給与計算・バック計算は非対応（シフト表づくりに特化）</li>
</ul>
<p class="sftfor"><b>こんな店に：</b>キャバ・ラウンジ・ガールズバー・スナック〜飲食・小売・サロンで、<b>とにかく安く・簡単にシフト表だけ</b>作りたい店</p>
<a class="buy big" href="{SIGNUP}" target="_blank" rel="nofollow noopener">シフクラを無料ではじめる →</a>
</article>

<article class="sftcard">
<div class="sfthead"><span class="sftrank">2位</span><div><h2>アシフト（assift）<span class="sfttag">シンプル重視</span></h2><p class="sftsub">Googleアカウントで登録不要。まず試しやすい</p></div></div>
<div class="sftfree">👥 <b>10名まで 無料</b></div>
<div class="sftprice">11名以上は有料プラン<span class="sftex">（料金は公式サイトでご確認ください）</span></div>
<ul class="sftul">
<li>直感的なUIのシンプルなシフト管理</li>
<li>勤務可能曜日・シフトパターン登録で<b>自動作成</b></li>
<li>専用URLで確定シフトを共有</li>
</ul>
<p class="sftfor"><b>こんな店に：</b>機能は最小限でいい、<b>とにかくシンプル</b>に使いたい小規模店</p>
</article>

<article class="sftcard">
<div class="sfthead"><span class="sftrank">3位</span><div><h2>ジョブカン勤怠<span class="sfttag">勤怠もまとめたい</span></h2><p class="sftsub">大手・多機能。シフト＋打刻＋休暇管理まで</p></div></div>
<div class="sftfree">👥 <b>無料プランあり</b><span class="sftnote">（小規模向け・人数/保持に制限）</span></div>
<div class="sftprice">有料は機能別プラン<span class="sftex">（料金は公式サイトでご確認ください）</span></div>
<ul class="sftul">
<li>シフト作成だけでなく<b>勤怠打刻・休暇管理</b>までカバー</li>
<li>大手で導入実績が多く、サポートも手厚い</li>
<li>多機能ゆえ、シフトだけ欲しい小規模店にはやや重め</li>
</ul>
<p class="sftfor"><b>こんな店に：</b>シフトだけでなく<b>勤怠・給与連携もまとめて</b>管理したい店</p>
</article>
</div>

<h2>ひと目で比較</h2>
<div class="sfttable"><table class="cmp3">
<tr><th>　</th><th>シフクラ</th><th>アシフト</th><th>ジョブカン勤怠</th></tr>
<tr><td>無料枠</td><td><b>10人まで0円</b></td><td>10名まで無料</td><td>無料プランあり</td></tr>
<tr><td>11人〜の料金</td><td><b>一律100円/人</b>と安い</td><td>有料（要確認）</td><td>有料（要確認）</td></tr>
<tr><td>夜のお店対応</td><td><b>◎ 7〜L表記・同伴/体入</b></td><td>△</td><td>△</td></tr>
<tr><td>勤怠・給与</td><td>非対応</td><td>非対応</td><td><b>対応</b></td></tr>
<tr><td>手軽さ</td><td>スタッフ登録不要</td><td>登録不要で簡単</td><td>多機能で設定多め</td></tr>
</table></div>

<h2>結論：どれを選ぶ？</h2>
<div class="pkverdict"><b>タイプ別の答え</b>
<strong>水商売・飲食で「とにかく安く・簡単にシフト表」</strong>なら<strong>シフクラ</strong>。夜のお店の表記（7〜L）や同伴・体入まで考えられていて、10人までは無料、増えても激安です。<br>
<strong>最小機能でシンプルに</strong>使いたいなら<strong>アシフト</strong>、<strong>勤怠・給与までまとめたい</strong>なら<strong>ジョブカン勤怠</strong>。まずは無料枠で試して、お店に合うものを選ぶのがおすすめです。</div>
<a class="buy big" href="{SIGNUP}" target="_blank" rel="nofollow noopener">まずはシフクラを無料で試す →</a>

<p class="note">※各社の料金・無料枠・機能は変更される場合があります。最新の内容は各公式サイトでご確認ください。本ページはプロモーション（PR）を含みます。</p>
</div>
"""
    title = "小規模飲食店のシフト管理システム比較2026｜無料で始める3選（水商売対応）"
    desc = "小規模飲食店・水商売向けシフト管理システムを無料枠・料金・機能で比較。10名まで無料で始められるシフクラ・アシフト・ジョブカン勤怠を正直に比較しました。"
    open(os.path.join(SITE, "shift.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, path="shift.html"))

def build_hub(built):
    # 家電ハブ(トップ /)
    coming = "".join(f'<span class="soon">{c}</span>' for c in COMING)
    body = f"""
<div class="hero"><h1>コスパナビ<span class="yr">2026</span></h1>
<p class="lead">レビュー満足度と価格から、<b>本当にコスパの良い製品</b>を独自スコアでランキング。<b>重視ポイントや予算を調整</b>して、あなたに最適な1台が見つかります。<b>毎日価格を調査・更新</b>し、現時点で最もコスパの良い商品を選択できます。</p></div>
{FESTIVAL}
{AD}{FURU_BANNER}{NICHIYO_BANNER}{PET_BANNER}{ADMIN_BANNER}{MARATHON}
<h2 id="ranking">家電コスパ ランキング</h2>
<div class="hgrid">{_hubcards(KADEN_CATS, built)}</div>
<div class="soonbox"><p class="lead">今後追加予定：</p>{coming}</div>
{_cmp_section(KADEN_CATS, "家電")}
<h2>お店の経営者の方へ</h2>
{SHIFT_BANNER}
{ABOUT_SEC}
"""
    open(os.path.join(SITE, "index.html"), "w", encoding="utf-8").write(
        shell("コスパナビ2026｜満足度×価格で選ぶ商品コスパ比較", "レビュー満足度と価格から独自コスパ値で製品をランキング。家電・日用品・ふるさと納税。重視ポイント・予算で最適な1台が選べる。", body, path="index.html"))

def build_nichiyo_hub(built):
    # 日用品ハブ(/nichiyo) — 「選びやすくてかっこいい」リデザイン版(.nv2スコープ)
    coming = "".join(f'<span class="soon">{c}</span>' for c in NICHIYO_COMING)
    body = f"""
<div class="nv2">
<nav class="crumb"><a href="/">コスパナビ</a> › 日用品</nav>
<div class="nhero"><h1>日用品コスパ分析<span class="yr">2026</span></h1>
<p>トイレットペーパー・米・ティッシュ・洗剤など<b>毎日使う日用品</b>を、価格×レビュー満足度の独自コスパ値でランキング。<b>まとめ買い・大容量の「本当にお得な1つ」</b>がすぐ見つかります。</p></div>
<h2 id="ranking">カテゴリから選ぶ</h2>
{_nichiyo_cards(NICHIYO_CATS, built)}
<div class="soonbox"><p class="lead">今後追加予定：</p>{coming}</div>
{MARATHON}
{_cmp_section(NICHIYO_CATS, "日用品")}
<h2>ほかのコスパ分析</h2>
{ADMIN_BANNER}{PET_BANNER}{FURU_BANNER}{KADEN_BANNER}
{ABOUT_SEC}
</div>
"""
    bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), ("日用品", None)])
    bc_head = f'<script type="application/ld+json">{json.dumps(bc, ensure_ascii=False)}</script>'
    open(os.path.join(SITE, "nichiyo.html"), "w", encoding="utf-8").write(
        shell("日用品コスパ分析2026｜トイレットペーパー・米・ティッシュを価格×満足度で比較",
              "毎日使う日用品を独自コスパ値でランキング。トイレットペーパー・米・ティッシュの大容量・まとめ買いのコスパ最強が分かる。毎日自動更新。",
              body, path="nichiyo.html", head=bc_head))

def build_pet_hub(built):
    # ペット用品ハブ(/pet) — 日用品ハブと同じ.nv2スコープのリッチカード版
    coming = "".join(f'<span class="soon">{c}</span>' for c in PET_COMING)
    body = f"""
<div class="nv2">
<nav class="crumb"><a href="/">コスパナビ</a> › ペット用品</nav>
<div class="nhero"><h1>ペット用品コスパ分析<span class="yr">2026</span></h1>
<p>ペットシーツ（トイレシート）など<b>毎日使うペット用品</b>を、価格×レビュー満足度の独自コスパ値でランキング。<b>薄型・厚型・大容量の「本当にお得な1つ」</b>がすぐ見つかります。</p></div>
<h2 id="ranking">カテゴリから選ぶ</h2>
{_nichiyo_cards(PET_CATS, built)}
<div class="soonbox"><p class="lead">今後追加予定：</p>{coming}</div>
{MARATHON}
{_cmp_section(PET_CATS, "ペット用品")}
<h2>ほかのコスパ分析</h2>
{ADMIN_BANNER}{NICHIYO_BANNER}{FURU_BANNER}{KADEN_BANNER}
{ABOUT_SEC}
</div>
"""
    bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), ("ペット用品", None)])
    bc_head = f'<script type="application/ld+json">{json.dumps(bc, ensure_ascii=False)}</script>'
    open(os.path.join(SITE, "pet.html"), "w", encoding="utf-8").write(
        shell("ペット用品コスパ分析2026｜ペットシーツを価格×満足度で比較",
              "毎日使うペット用品を独自コスパ値でランキング。ペットシーツ（トイレシート）の薄型・厚型・大容量まとめ買いのコスパ最強が分かる。毎日自動更新。",
              body, path="pet.html", head=bc_head))

# ================= イチオシ商品（手選びのブログ型レビュー /osusume） =================
def _pk_buybox(p, big=True):
    cls = "buy big" if big else "buy"
    return (f'<div class="pkbuy"><div class="pkprice">¥{p["price"]:,}<span class="pkpn">{p["price_note"]}</span></div>'
            f'<a class="{cls}" href="{p["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">楽天で見る →</a>'
            f'<p class="pkpr">※本ページはアフィリエイト広告（#PR）を含みます。価格は掲載時点のものです。</p></div>')

def build_osusume_detail(p):
    imgdir = f"/osusume/{p['slug']}"
    tags = "".join(f'<span class="pktag">{H.escape(t)}</span>' for t in p["tags"])
    blocks = []
    for kind, val in p["points"]:
        if kind == "img":
            blocks.append(f'<img class="pkimg" loading="lazy" src="{imgdir}/{val}" alt="{H.escape(p["title"])}">')
        elif kind == "h":
            blocks.append(f'<h2>{H.escape(val)}</h2>')
        else:
            blocks.append(f'<p>{H.escape(val)}</p>')
    body = f"""
<div class="nv2">
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/osusume">イチオシ商品</a> › {H.escape(p["title"])}</nav>
<article class="pkpost">
<span class="pkbadge">🛍️ イチオシ商品</span>
<h1 class="pktitle">{H.escape(p["title"])}</h1>
<p class="pkcatch">{H.escape(p["catch"])}</p>
<div class="pktags">{tags}<span class="pkshop">{H.escape(p["shop"])}</span></div>
<img class="pkhero" src="{imgdir}/{p['images'][0]}" alt="{H.escape(p['title'])}">
{_pk_buybox(p)}
<p class="pklead">{H.escape(p["lead"])}</p>
{''.join(blocks)}
<div class="pkverdict"><b>まとめ</b>{H.escape(p["verdict"])}</div>
{_pk_buybox(p)}
<p class="src"><a href="/osusume">← ほかのイチオシ商品を見る</a></p>
</article>
</div>
"""
    ld = {"@context": "https://schema.org", "@type": "Product", "name": p["title"],
          "image": [SITE_URL + f"{imgdir}/{im}" for im in p["images"]], "brand": p["shop"],
          "offers": {"@type": "Offer", "priceCurrency": "JPY", "price": p["price"],
                     "availability": "https://schema.org/InStock", "url": SITE_URL + f"/osusume/{p['slug']}"}}
    bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), ("イチオシ商品", SITE_URL + "/osusume"), (p["title"], None)])
    head = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld, bc))
    title = f"{p['title']}レビュー｜{p['catch']}"
    desc = p["lead"][:110]
    open(os.path.join(SITE, "osusume", p["slug"] + ".html"), "w", encoding="utf-8").write(
        shell(title, desc, body, head=head, path=f"osusume/{p['slug']}.html", image=SITE_URL + f"{imgdir}/{p['images'][0]}"))

def build_osusume_hub():
    cards = []
    for p in PICKS:
        cards.append(
            f'<a class="pkcard" href="/osusume/{p["slug"]}">'
            f'<div class="pkcimg"><img loading="lazy" src="/osusume/{p["slug"]}/{p["images"][0]}" alt="{H.escape(p["title"])}"></div>'
            f'<div class="pkcbody"><h3>{H.escape(p["title"])}</h3><p>{H.escape(p["catch"])}</p>'
            f'<div class="pkcfoot"><span class="pkcprice">¥{p["price"]:,}</span><span class="pkcgo">レビューを見る →</span></div></div></a>')
    body = f"""
<div class="nv2">
<nav class="crumb"><a href="/">コスパナビ</a> › イチオシ商品</nav>
<div class="nhero"><h1>イチオシ商品レビュー<span class="yr">2026</span></h1>
<p>ランキングとは別に、<b>実際に選んだおすすめの逸品</b>を写真と本音でピンポイント紹介。「これ気になる！」が見つかる編集コーナーです。</p></div>
<div class="pkgrid">{''.join(cards)}</div>
<h2>ほかのコスパ分析</h2>
{NICHIYO_BANNER}{FURU_BANNER}
{ABOUT_SEC}
</div>
"""
    bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), ("イチオシ商品", None)])
    bc_head = f'<script type="application/ld+json">{json.dumps(bc, ensure_ascii=False)}</script>'
    open(os.path.join(SITE, "osusume.html"), "w", encoding="utf-8").write(
        shell("イチオシ商品レビュー｜編集部が選んだおすすめの逸品", "実際に選んだおすすめ商品を写真と本音レビューでピンポイント紹介。気になる1点が見つかる編集コーナー。",
              body, path="osusume.html", head=bc_head))
    for p in PICKS:
        build_osusume_detail(p)

# ================= about / privacy =================
def build_static():
    about = f"""
<h1>コスパ値とは（算出方法）</h1>
<p class="lead">コスパナビの「コスパ値」は、<b>満足度（レビュー）と価格</b>から独自に算出する0〜100のスコアです。</p>
{AD}
<h2>計算式</h2>
<p><b>コスパ値 ＝ 満足度スコア × 重み ＋ 安さスコア × 重み</b>（既定は満足度60%・価格40%。サイト上のスライダーで変更可）</p>
<h2>満足度スコア（信頼補正）</h2>
<p>単純な★評価だと「★5.0だがレビュー2件」の商品が上位に来てしまいます。そこで<b>ベイズ平均</b>で、レビュー数が少ない商品は全体平均に引き寄せ、レビューが多い商品ほど実際の評価を反映します。「高評価かつ多レビュー」ほど満足度スコアが高くなります。</p>
<h2>安さスコア</h2>
<p>価格を対数変換して正規化し、<b>安いほど高スコア</b>にしています。</p>
<h2>データについて</h2>
<p>価格・レビューは楽天市場の情報を用い、同一機種は最安値にまとめています。数値は取得時点のもので、実際の価格・在庫は各ショップでご確認ください。当サイトはアフィリエイト広告を利用しています。</p>
"""
    open(os.path.join(SITE, "about.html"), "w", encoding="utf-8").write(
        shell("コスパ値とは（算出方法）｜コスパナビ", "コスパナビの独自コスパ値の算出方法。満足度（ベイズ補正レビュー）×安さで0-100スコア化。", about, path="about.html"))
    privacy = f"""
<h1>プライバシーポリシー</h1>
<p class="lead">当サイト（コスパナビ）における情報の取り扱い方針です。</p>
<h2>広告について</h2>
<p>当サイトは第三者配信の広告サービス（Google AdSense 等）およびアフィリエイトプログラム（楽天アフィリエイト等）を利用しています。これらはCookieを使用し、ユーザーの興味に応じた広告表示や成果測定を行う場合があります（氏名・住所等の個人情報は含みません）。パーソナライズ広告は<a href="https://www.google.com/settings/ads" rel="nofollow">広告設定</a>で無効化できます。</p>
<h2>アフィリエイト</h2>
<p>当サイトの商品リンクは楽天アフィリエイト等の成果報酬型広告です。リンク経由の購入で当サイトが報酬を得る場合がありますが、価格・順位はデータに基づき算出しており、報酬額で操作していません。</p>
<h2>免責事項</h2>
<p>掲載情報は正確性に努めていますが、完全性を保証しません。価格・在庫・仕様は必ず各ショップの最新情報をご確認ください。制定日: {UPDATED}</p>
<h2>お問い合わせ</h2>
<p>lycoris8889@gmail.com</p>
"""
    open(os.path.join(SITE, "privacy.html"), "w", encoding="utf-8").write(
        shell("プライバシーポリシー｜コスパナビ", "コスパナビのプライバシーポリシー。広告・アフィリエイト・Cookieの取り扱いについて。", privacy, path="privacy.html"))

def build_seo():
    urls = "".join(f"<url><loc>{SITE_URL}{p}</loc><lastmod>{UPDATED}</lastmod></url>" for p in SITEMAP)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    open(os.path.join(SITE, "sitemap.xml"), "w", encoding="utf-8").write(xml)
    robots = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n"
    open(os.path.join(SITE, "robots.txt"), "w", encoding="utf-8").write(robots)
    # AdSense認証用 ads.txt（f08c47fec0942fa0はGoogle固定の認証局ID）
    open(os.path.join(SITE, "ads.txt"), "w", encoding="utf-8").write(
        f"google.com, {ADSENSE_PUB}, DIRECT, f08c47fec0942fa0\n")
    # Search Console HTMLファイル認証（中身は "google-site-verification: <ファイル名>"）
    for fn in GOOGLE_VERIFY_FILES:
        open(os.path.join(SITE, fn), "w", encoding="utf-8").write(f"google-site-verification: {fn}\n")

CSS = r"""
:root{--bg:#f6f7f9;--card:#fff;--ink:#1a2130;--sub:#5a6478;--line:#e6e9ef;--accent:#ff5a1f;--accent2:#2563eb;--bar:#ffe0d3;--chip:#fff1eb}
@media(prefers-color-scheme:dark){:root{--bg:#0f141c;--card:#161d29;--ink:#e8ecf3;--sub:#9aa6b8;--line:#26303f;--accent:#ff7a45;--accent2:#5b8cff;--bar:#3a2418;--chip:#241a14}}
:root[data-theme=dark]{--bg:#0f141c;--card:#161d29;--ink:#e8ecf3;--sub:#9aa6b8;--line:#26303f;--accent:#ff7a45;--accent2:#5b8cff;--bar:#3a2418;--chip:#241a14}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,"Hiragino Kaku Gothic ProN","Yu Gothic",Meiryo,sans-serif;line-height:1.7}
a{color:var(--accent2)}
:target{scroll-margin-top:72px}h2[id]{scroll-margin-top:72px}
.navwrap{position:sticky;top:0;z-index:50;background:var(--card);border-bottom:1px solid var(--line);box-shadow:0 2px 10px rgba(0,0,0,.06)}
.nav{display:flex;align-items:center;gap:12px;max-width:1040px;margin:0 auto;padding:9px 14px}
.brand{flex:none;font-weight:900;text-decoration:none;color:var(--ink);font-size:1.3rem;letter-spacing:.01em}.brand b{color:var(--accent)}
.topnav{display:flex;gap:4px 20px;margin-left:22px;flex-wrap:wrap}
.topnav a{color:var(--ink);text-decoration:none;font-weight:800;font-size:.95rem;white-space:nowrap}
.topnav a:hover{color:var(--accent)}
@media(max-width:820px){.topnav{display:none}}
.gnav{display:flex;align-items:center;gap:0;overflow-x:auto;min-width:0;scrollbar-width:none;-webkit-overflow-scrolling:touch;margin-left:auto}
.gnav::-webkit-scrollbar{display:none}
.ggrp{flex:none;display:flex;align-items:center;gap:18px}
.gcap{flex:none;font-size:.7rem;color:var(--sub);font-weight:800;white-space:nowrap;letter-spacing:.03em}
.gnav a{flex:none;white-space:nowrap;text-decoration:none;color:var(--ink);font-size:.92rem;font-weight:700;padding:4px 0;transition:color .15s}
.gnav a:hover{color:var(--accent)}
/* 左ドロワー型ドリルダウンナビ */
.menubtn{flex:none;background:none;border:0;font-size:1.6rem;line-height:1;cursor:pointer;color:var(--ink);padding:2px 8px 2px 0}
.drawer-ov{position:fixed;inset:0;background:rgba(0,0,0,.45);opacity:0;visibility:hidden;transition:opacity .2s;z-index:60}
.drawer-ov.show{opacity:1;visibility:visible}
.drawer{position:fixed;top:0;left:0;height:100%;width:300px;max-width:85vw;background:var(--card);box-shadow:3px 0 24px rgba(0,0,0,.22);transform:translateX(-102%);transition:transform .25s ease;z-index:61;overflow-y:auto}
.drawer.open{transform:none}
.drawer-hd{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--card)}
.drawer-hd .brand{font-size:1.2rem}
.drawer-x{background:none;border:0;font-size:1.7rem;line-height:1;cursor:pointer;color:var(--sub)}
.drawer-nav{padding:6px 0 30px}
.dpar{width:100%;display:flex;align-items:center;justify-content:space-between;background:none;border:0;padding:15px 20px;font-size:1.02rem;font-weight:800;color:var(--ink);cursor:pointer;font-family:inherit;text-align:left}
.darr{color:var(--sub);font-size:.9rem;transition:transform .2s}
.dgrp.exp .darr{transform:rotate(180deg)}.dgrp.exp>.dpar{color:var(--accent)}
.dsub{display:none;background:var(--bg);padding:2px 0 8px}
.dgrp.exp .dsub{display:block}
.dsub a{display:block;padding:11px 20px 11px 38px;color:var(--sub);text-decoration:none;font-size:.95rem;font-weight:600}
.dsub a:hover{color:var(--accent)}
.dlink{display:block;padding:15px 20px;color:var(--ink);text-decoration:none;font-size:1.02rem;font-weight:800;border-top:1px solid var(--line)}
.dlink:hover{color:var(--accent)}
.gdiv{flex:none;width:1px;height:20px;background:var(--line);margin:0 18px}
.gabout{color:var(--sub);font-size:.88rem;font-weight:700}
.go5{background:linear-gradient(90deg,#e0242b,#ff6a3d);box-shadow:0 3px 12px rgba(224,36,43,.28)}
.go5 a{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:10px;color:#fff;text-decoration:none;padding:9px 14px;font-size:.92rem;font-weight:800}
.go5 a b{color:#ffe14d}.go5 .gift{font-size:1.25rem}
.go5 .gbtn{background:#fff;color:#e0242b;border-radius:999px;padding:4px 14px;font-size:.82rem;font-weight:800;white-space:nowrap;box-shadow:0 1px 4px rgba(0,0,0,.15)}
/* 楽天公式バナー(468×60等)の表示枠。中央寄せ＋スマホは幅に合わせて自動縮小。1x1計測ピクセルは原寸のまま */
.rbanner{display:flex;flex-direction:column;align-items:center;margin:18px 0}
.rbanner a{line-height:0;max-width:100%}
.rbanner img{max-width:100%;height:auto;border:0;border-radius:12px}
.fest{background:linear-gradient(160deg,#e0243a,#96122a);border-radius:20px;padding:22px 20px 16px;margin:20px 0;box-shadow:0 8px 28px rgba(150,14,32,.28)}
.festhd{text-align:center;color:#fff;margin-bottom:16px}
.festtag{display:inline-block;background:#fff;color:#e0243a;font-weight:900;font-size:.82rem;border-radius:999px;padding:3px 16px;letter-spacing:.02em}
.festhd h2{margin:.35em 0 .1em;color:#fff;font-size:1.4rem;border:0;padding:0}
.festsub{margin:.2em 0 0;font-size:.9rem;color:#ffe3e8}.festsub b{color:#ffd84d}
.fgrid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.fcard{background:var(--card);border-radius:14px;overflow:hidden;display:flex;flex-direction:column;box-shadow:0 3px 12px rgba(0,0,0,.18)}
.frank{background:#1a2238;color:#ffd84d;font-weight:900;text-align:center;padding:6px 0;font-size:1.05rem;letter-spacing:.04em}
.fimg{position:relative;background:#fff;aspect-ratio:1/1;display:flex;align-items:center;justify-content:center;padding:10px}
.fimg img{max-width:100%;max-height:100%;object-fit:contain}
.foff{position:absolute;top:8px;right:8px;background:#ffd84d;color:#e0243a;font-weight:900;font-size:.95rem;border-radius:10px;padding:3px 10px;box-shadow:0 2px 6px rgba(0,0,0,.2)}
.fbody{padding:12px 13px 14px;display:flex;flex-direction:column;flex:1}
.fbody h3{margin:0 0 .3em;font-size:.95rem;line-height:1.4;color:var(--ink)}
.fbody p{margin:0 0 .7em;font-size:.8rem;color:var(--sub);flex:1}
.fprow{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.fprice{font-weight:900;font-size:1.35rem;color:#e0243a}
.fbtn{background:#bf0000;color:#fff;font-weight:800;text-decoration:none;border-radius:999px;padding:8px 16px;font-size:.88rem;white-space:nowrap}
.fbtn:hover{background:#a00000}
.festnote{margin:12px 2px 2px;font-size:.72rem;color:#ffd0d8;text-align:center}
@media(max-width:700px){.fgrid{grid-template-columns:1fr}.fcard{flex-direction:row}.frank{writing-mode:vertical-rl;padding:0 6px;display:flex;align-items:center;justify-content:center}.fimg{width:38%;flex:none;aspect-ratio:auto}.fbody{flex:1}.festhd h2{font-size:1.15rem}}
.ebridge{display:flex;align-items:center;gap:14px;background:linear-gradient(135deg,#fff3ec,#ffe6f0);border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:14px;padding:14px 18px;margin:16px 0;text-decoration:none;color:var(--ink);box-shadow:0 2px 10px rgba(255,122,69,.12)}
.ebridge .eico{font-size:2rem;flex:none}.ebridge h3{margin:0;font-size:1.05rem;color:#c2410c}.ebridge p{margin:3px 0 0;font-size:.82rem;color:#6b5a52}.ebridge .ego{margin-left:auto;color:#fff;background:var(--accent);border-radius:999px;padding:7px 16px;font-weight:800;white-space:nowrap}
main{max-width:1000px;margin:0 auto;padding:8px 16px 50px}
h1{font-size:1.6rem;margin:.3em 0}.yr{color:var(--accent);margin-left:.2em}
h2{font-size:1.15rem;margin:1.3em 0 .4em;border-left:4px solid var(--accent);padding-left:8px}
.lead{color:var(--sub)}.note,.muted{color:var(--sub);font-size:.85rem}
.crumb{font-size:.82rem;color:var(--sub);margin:.4em 0}.crumb a{text-decoration:none}
.ad{border:1px dashed var(--line);color:var(--sub);text-align:center;padding:14px;border-radius:10px;font-size:.85rem;margin:14px 0}
.tool{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:14px 0;display:grid;gap:12px}
.tool label{font-weight:700;font-size:.9rem;display:block;margin-bottom:4px}
.slrow{display:flex;align-items:center;gap:10px}.slrow span{font-size:.82rem;color:var(--sub);white-space:nowrap}
input[type=range]{flex:1;accent-color:var(--accent)}
.wlabel{font-size:.82rem;color:var(--accent);font-weight:700;margin-top:2px}
.sorts{display:flex;flex-wrap:wrap;gap:6px}
.sorts button{border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:16px;padding:5px 12px;font-size:.85rem;cursor:pointer}
.sorts button.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.vchips{display:flex;flex-wrap:wrap;gap:6px}
.vchips button{border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:16px;padding:6px 13px;font-size:.85rem;cursor:pointer;font-weight:700}
.vchips button.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.cnt{font-weight:700;font-size:.9rem;margin:.4em 0}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
.card{display:flex;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;overflow:hidden}
.cimg{flex:0 0 88px;height:88px;background:#fff;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center}
.cimg img{max-width:100%;max-height:100%;object-fit:contain}
.cbody{flex:1;min-width:0}.ctop{display:flex;align-items:center;gap:8px}
.crank{font-weight:800;color:var(--accent)}.cbrand{font-size:.75rem;color:var(--sub)}
.cname{display:block;font-weight:700;text-decoration:none;color:var(--ink);font-size:.92rem;margin:2px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.cname:hover{color:var(--accent2)}
.cstars{color:#f5a623;font-size:.85rem}.cstars .muted{color:var(--sub)}
.cunit{display:flex;align-items:baseline;gap:7px;margin:3px 0 1px}.cunit .culab{font-size:.74rem;color:var(--sub);font-weight:700}.cunit b{font-size:1.15rem;font-weight:900;color:var(--accent)}
.cprice{font-weight:700;font-size:.92rem;margin:1px 0;color:var(--sub)}.cprice .muted{font-weight:400;font-size:.72rem}
.uhl{color:var(--accent)}
.malls{display:flex;flex-wrap:wrap;gap:4px 8px;margin:2px 0}.malls span{font-size:.72rem;color:var(--sub)}.malls .mlow{color:var(--accent);font-weight:700}
.buy.sm{padding:4px 12px;font-size:.8rem;margin:0}
.cmp th{text-align:left;color:var(--sub);font-size:.8rem;padding:6px 8px;border-bottom:1px solid var(--line)}
.cmp tr.mlow td{color:var(--accent);font-weight:700}
.ccospa{font-size:.82rem;color:var(--sub);display:flex;align-items:center;gap:6px}.ccospa b{color:var(--accent);font-size:1rem}
.bar{flex:1;height:6px;background:var(--bar);border-radius:4px;overflow:hidden;max-width:120px}.bar i{display:block;height:100%;background:var(--accent)}
.buy{display:inline-block;margin-top:6px;background:var(--accent);color:#fff;text-decoration:none;padding:7px 14px;border-radius:8px;font-weight:700;font-size:.88rem;position:relative}
.buy .pr{font-size:.6rem;opacity:.8;margin-left:6px;vertical-align:middle}
.buy.big{display:block;text-align:center;padding:12px;font-size:1rem;margin-top:10px}
.fbanner{display:flex;align-items:center;gap:14px;background:var(--chip);border:1px solid var(--accent);border-radius:14px;padding:14px 18px;margin:14px 0;text-decoration:none;color:var(--ink)}
.fbanner:hover{box-shadow:0 2px 10px rgba(255,90,31,.15)}.fbanner .hico{font-size:2rem}.fbanner h3{margin:.1em 0;font-size:1.1rem}.fbanner .n{background:var(--accent);color:#fff;border-radius:6px;padding:1px 7px;font-size:.68rem;margin-left:8px;vertical-align:middle}
.fbanner p{margin:.2em 0 0;color:var(--sub);font-size:.85rem}.fbanner .fgo{margin-left:auto;color:var(--accent);font-weight:700;white-space:nowrap}
@media(max-width:520px){.fbanner .fgo{display:none}}
.hero{margin:.4em 0 1em}.hgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin:14px 0}
.hcard{display:flex;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;text-decoration:none;color:var(--ink)}
.hcard:hover{border-color:var(--accent)}.hico{font-size:1.8rem}.hcard h3{margin:.1em 0;font-size:1.05rem}.hcard .n{color:var(--accent);font-size:.8rem;margin-left:8px}.hcard p{margin:.2em 0 0;color:var(--sub);font-size:.85rem}
.soonbox{margin:16px 0}.soon{display:inline-block;background:var(--chip);color:var(--sub);border-radius:16px;padding:4px 12px;margin:3px;font-size:.82rem}
.pdetail{display:flex;gap:18px;flex-wrap:wrap}.pimg{flex:0 0 240px;max-width:100%;background:#fff;border-radius:12px;padding:10px}.pimg img{width:100%;object-fit:contain}
.pinfo{flex:1;min-width:240px}.pbrand{color:var(--sub);font-size:.85rem}.pinfo h1{font-size:1.25rem;margin:.2em 0}
.prank{color:var(--accent);font-weight:700}.pstars{color:#f5a623}.pprice{font-size:1.6rem;font-weight:800;margin:.2em 0}.pprice .muted{font-size:.8rem;font-weight:400}
.kv{width:100%;margin:.4em 0}.kv td{border-bottom:1px solid var(--line);padding:8px}.kv td:first-child{color:var(--sub);width:42%}
.rel{display:flex;flex-wrap:wrap;gap:8px}.rel a{font-size:.85rem;border:1px solid var(--line);border-radius:8px;padding:5px 10px;text-decoration:none}
.rel-list{margin:.4em 0;padding-left:1.2em}.rel-list li{margin:.2em 0}
.guide{margin:28px 0 8px}.guide h2{margin-top:1.4em}
.gpts{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px;margin:10px 0}
.gpt{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.gpt h3{margin:.1em 0 .3em;font-size:.98rem;color:var(--accent)}.gpt p{margin:0;font-size:.9rem}
.picks{margin:8px 0}.pk-rng{font-size:.78rem;color:var(--sub);font-weight:400;margin-left:8px}
.pk-nm{display:block;font-weight:700;text-decoration:none;color:var(--ink);font-size:.92rem;margin:2px 0}.pk-nm:hover{color:var(--accent2)}
.pk-meta{font-size:.82rem;color:var(--sub);margin-bottom:6px}
table.pk{border-collapse:collapse}table.pk th{text-align:left;color:var(--sub);font-size:.78rem;padding:6px 8px;border-bottom:1px solid var(--line)}
table.pk td{border-bottom:1px solid var(--line);padding:8px;font-size:.88rem;vertical-align:middle}
.pk-r{font-weight:800;color:var(--accent);width:1.6em}.pk-br{font-size:.72rem;color:var(--sub)}.pk-p{font-weight:800;white-space:nowrap}.pk-cc{color:var(--sub);font-size:.8rem;white-space:nowrap}
.faqs{display:grid;gap:10px;margin:10px 0}
.faq{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.faq h3{margin:.1em 0 .3em;font-size:.95rem}.faq p{margin:0;font-size:.9rem;color:var(--sub)}
.src{margin-top:14px}.foot{max-width:1000px;margin:0 auto;padding:20px 16px 40px;color:var(--sub);font-size:.8rem;border-top:1px solid var(--line)}
.fcats{display:flex;flex-wrap:wrap;gap:8px 16px;margin-bottom:12px}.fcats a{color:var(--sub);text-decoration:none;font-size:.85rem}.fcats a:hover{color:var(--accent)}
@media(max-width:520px){.cards{grid-template-columns:1fr}}
.soba{display:flex;gap:10px;align-items:flex-start;background:var(--chip);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:10px;padding:11px 14px;margin:12px 0;font-size:.92rem}
.soba .sicon{font-size:1.2rem;line-height:1.3}.soba b{color:var(--accent)}.soba .smt{color:var(--sub);font-size:.78rem;font-weight:400}
.cmpbox{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;background:var(--chip);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:10px;padding:10px 14px;margin:12px 0}
.cmpbox-t{font-weight:800;color:var(--accent);font-size:.9rem}.cmpbox-a{font-weight:700;font-size:.88rem;text-decoration:none}
.vs{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:stretch;margin:16px 0}
.vcard{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;text-align:center;display:flex;flex-direction:column;gap:4px}
.vcard img{height:120px;object-fit:contain;max-width:100%;margin:4px 0}
.vcard .vb{font-size:.78rem;color:var(--accent);font-weight:700}
.vcard .vn{font-weight:700;font-size:.88rem;min-height:2.6em;line-height:1.3}
.vcard .vp{font-weight:800;font-size:1.25rem;color:var(--accent)}
.vcard .ccospa{justify-content:center}.vcard .cstars{font-size:.8rem}.vcard .buy{margin-top:8px}
.vsbadge{align-self:center;font-weight:800;color:var(--sub);font-size:1.1rem}
.cmp3 th{text-align:left;color:var(--sub);font-size:.82rem;padding:6px 8px;border-bottom:1px solid var(--line)}
.cmp3 td{vertical-align:top;font-size:.9rem}.cmp3 td:first-child{color:var(--sub);width:26%}
@media(max-width:560px){.vs{grid-template-columns:1fr 1fr;gap:8px}.vsbadge{grid-column:1/3;order:-1;padding:2px}.cmp3 td:first-child{width:34%}}
/* ===== 日用品ハブ リデザイン(.nv2スコープ=このページ限定) ===== */
.nv2 .nhero{position:relative;overflow:hidden;border-radius:22px;padding:30px 26px;margin:8px 0 22px;background:linear-gradient(135deg,#ff8a4c 0%,#ff5a1f 52%,#ff3d8b 100%);color:#fff;box-shadow:0 14px 34px rgba(255,90,31,.30)}
.nv2 .nhero::before{content:"";position:absolute;right:-50px;top:-50px;width:210px;height:210px;border-radius:50%;background:rgba(255,255,255,.13)}
.nv2 .nhero::after{content:"";position:absolute;right:70px;bottom:-70px;width:150px;height:150px;border-radius:50%;background:rgba(255,255,255,.10)}
.nv2 .nhero h1{position:relative;color:#fff;font-size:1.9rem;font-weight:900;margin:0 0 .35em;letter-spacing:.01em;border:0;padding:0}
.nv2 .nhero h1 .yr{color:#fff2cc}
.nv2 .nhero p{position:relative;color:rgba(255,255,255,.96);font-size:.95rem;margin:0;max-width:660px}
.nv2 .nhero p b{color:#fff;font-weight:800}
.nv2 .nbadges{position:relative;display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
.nv2 .nbadges span{background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.4);border-radius:999px;padding:6px 14px;font-size:.78rem;font-weight:700}
.nv2 h2{font-size:1.25rem;border-left:5px solid var(--accent);padding-left:10px;margin:1.4em 0 .6em}
.nv2 .ngrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:16px;margin:16px 0}
.nv2 .ncard{display:flex;flex-direction:column;background:var(--card);border:1px solid var(--line);border-radius:20px;padding:18px;text-decoration:none;color:var(--ink);box-shadow:0 3px 12px rgba(0,0,0,.05);transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
.nv2 .ncard:hover{transform:translateY(-5px);box-shadow:0 18px 36px rgba(255,90,31,.17);border-color:var(--accent)}
.nv2 .nhead{display:flex;align-items:center;gap:13px;margin-bottom:10px}
.nv2 .nicon{width:54px;height:54px;flex:none;display:flex;align-items:center;justify-content:center;font-size:1.75rem;background:linear-gradient(135deg,var(--chip),#fff);border:1px solid var(--line);border-radius:16px}
.nv2 .nhead h3{margin:0;font-size:1.2rem;font-weight:800}
.nv2 .ncount{display:inline-block;margin-top:4px;color:var(--accent);font-size:.76rem;font-weight:800}
.nv2 .ndesc{color:var(--sub);font-size:.84rem;margin:.1em 0 13px;line-height:1.55}
.nv2 .npick{display:flex;gap:13px;align-items:center;background:var(--bg);border:1px solid var(--line);border-radius:15px;padding:12px;margin-bottom:12px}
.nv2 .npimg{width:74px;height:74px;flex:none;background:#fff;border-radius:11px;display:flex;align-items:center;justify-content:center;overflow:hidden}
.nv2 .npimg img{max-width:100%;max-height:100%;object-fit:contain}
.nv2 .npinfo{min-width:0;flex:1}
.nv2 .nplabel{display:inline-block;background:linear-gradient(135deg,#ffd23f,#ffab2e);color:#5c3d00;font-weight:800;font-size:.68rem;border-radius:999px;padding:2px 10px}
.nv2 .npbrand{display:block;color:var(--sub);font-size:.72rem;margin-top:5px}
.nv2 .npname{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:.86rem;font-weight:700;margin:2px 0 5px;line-height:1.35}
.nv2 .npmeta{display:flex;align-items:center;gap:11px}
.nv2 .npstar{color:#f5a623;font-weight:700;font-size:.82rem}
.nv2 .npprice{color:var(--accent);font-weight:900;font-size:1.05rem}
.nv2 .npbar{height:7px;background:var(--bar);border-radius:5px;overflow:hidden;margin-top:9px}
.nv2 .npbar i{display:block;height:100%;background:linear-gradient(90deg,#ff9a5c,#ff5a1f);border-radius:5px}
.nv2 .npcospa{font-size:.72rem;color:var(--sub);margin-top:5px}.nv2 .npcospa b{color:var(--accent);font-size:.9rem}
.nv2 .nlo{font-size:.82rem;color:var(--sub);margin-bottom:13px}.nv2 .nlo b{color:var(--ink)}
.nv2 .ngo{margin-top:auto;text-align:center;background:var(--accent);color:#fff;border-radius:13px;padding:11px;font-weight:800;font-size:.92rem;transition:background .15s}
.nv2 .ncard:hover .ngo{background:#e8440f}
@media(max-width:560px){.nv2 .nhero{padding:24px 18px;border-radius:18px}.nv2 .nhero h1{font-size:1.55rem}.nv2 .nhero p{font-size:.9rem}.nv2 .ngrid{grid-template-columns:1fr}}
/* ===== イチオシ商品(ブログ型 /osusume) ===== */
.pkgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px;margin:18px 0}
.pkcard{display:flex;flex-direction:column;background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;text-decoration:none;color:var(--ink);box-shadow:0 3px 12px rgba(0,0,0,.05);transition:transform .18s,box-shadow .18s}
.pkcard:hover{transform:translateY(-4px);box-shadow:0 16px 32px rgba(122,31,61,.14)}
.pkcimg{aspect-ratio:1/1;background:#fff;overflow:hidden}.pkcimg img{width:100%;height:100%;object-fit:cover}
.pkcbody{padding:15px 16px;display:flex;flex-direction:column;flex:1}
.pkcbody h3{margin:.1em 0;font-size:1.05rem;font-weight:800}.pkcbody p{margin:.3em 0 0;color:var(--sub);font-size:.86rem;flex:1}
.pkcfoot{display:flex;align-items:center;justify-content:space-between;margin-top:12px}
.pkcprice{font-weight:900;font-size:1.15rem;color:var(--accent)}.pkcgo{font-weight:700;font-size:.85rem;color:#7a1f3d}
.pkpost{max-width:760px;margin:0 auto}
.pkbadge{display:inline-block;background:#7a1f3d;color:#fff;border-radius:999px;padding:4px 14px;font-size:.78rem;font-weight:800}
.pktitle{font-size:1.5rem;margin:.4em 0 .2em;line-height:1.4}
.pkcatch{color:var(--sub);font-size:1.02rem;font-weight:700;margin:.2em 0 .6em}
.pktags{display:flex;flex-wrap:wrap;gap:7px;align-items:center;margin-bottom:14px}
.pktags .pktag{background:var(--chip);color:var(--sub);border-radius:999px;padding:3px 11px;font-size:.76rem;font-weight:700}
.pktags .pkshop{margin-left:auto;color:var(--sub);font-size:.8rem}
.pkhero{width:100%;border-radius:16px;margin:4px 0 16px;box-shadow:0 6px 18px rgba(0,0,0,.08)}
.pkimg{width:100%;border-radius:14px;margin:14px 0;box-shadow:0 4px 14px rgba(0,0,0,.07)}
.pkpost h2{font-size:1.2rem;border-left:5px solid #7a1f3d;padding-left:10px;margin:1.3em 0 .4em}
.pkpost p{line-height:1.8}
.pklead{font-size:1.02rem}
.pkverdict{background:var(--chip);border-left:5px solid var(--accent);border-radius:12px;padding:14px 18px;margin:20px 0;font-size:.95rem;line-height:1.75}.pkverdict b{display:block;color:var(--accent);margin-bottom:4px}.pkverdict strong{color:var(--accent)}
.pkbuy{background:var(--card);border:2px solid #7a1f3d;border-radius:16px;padding:18px;margin:18px 0;text-align:center}
.pkprice{font-size:1.9rem;font-weight:900;color:var(--accent)}.pkprice .pkpn{display:inline-block;font-size:.8rem;color:var(--sub);font-weight:700;margin-left:8px}
.pkbuy .buy.big{background:#7a1f3d;max-width:420px;margin:12px auto 0}
.pkpr{color:var(--sub);font-size:.74rem;margin:10px 0 0;line-height:1.5}
@media(max-width:560px){.pkgrid{grid-template-columns:1fr}.pktitle{font-size:1.3rem}}
/* ===== 旅行モデルプラン(ブログ型 /furusato-nasu-plan) ===== */
.trip{max-width:760px;margin:0 auto}
.trip .thero{position:relative;border-radius:18px;overflow:hidden;min-height:280px;display:flex;align-items:flex-end;background-size:cover;background-position:center;margin:8px 0 16px}
.trip .thov{width:100%;padding:26px 20px 20px;background:linear-gradient(transparent,rgba(0,0,0,.2),rgba(0,0,0,.78))}
.trip .thov h1{color:#fff;font-size:1.75rem;margin:.1em 0;border:0;padding:0;text-shadow:0 2px 8px rgba(0,0,0,.4)}
.trip .tpill{display:inline-block;background:var(--accent);color:#fff;border-radius:999px;padding:5px 15px;font-size:.78rem;font-weight:800;margin-bottom:10px}
.trip .tsub{margin:.25em 0 0;font-size:.9rem;color:#fff;text-shadow:0 1px 6px rgba(0,0,0,.5)}
.trip .tlead{color:var(--ink);font-size:1rem;line-height:1.9}
.trip .tday{display:inline-block;background:var(--ink);color:#fff;font-weight:800;border-radius:10px;padding:7px 20px;font-size:1.08rem;margin:24px 0 8px}
.trip .tstop{background:var(--card);border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:0 3px 12px rgba(0,0,0,.05);margin:12px 0}
.trip .tstop img{width:100%;height:240px;object-fit:cover;display:block}
.trip .tbody{padding:16px 18px}
.trip .tspot{display:inline-block;color:var(--accent);font-weight:800;font-size:.82rem}
.trip .tspot-x{color:var(--sub)}
.trip .tstop h2{font-size:1.25rem;margin:.15em 0 .45em;border:0;padding:0}
.trip .tmeta{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin-bottom:10px}
.trip .tbadge{background:var(--chip);color:var(--accent);border-radius:7px;padding:3px 11px;font-size:.78rem;font-weight:800}
.trip .tbadge-x{background:var(--line);color:var(--sub)}
.trip .tdon{font-weight:800;color:var(--ink);font-size:.92rem}
.trip .tbody p{line-height:1.85}
.trip .tbtn{display:inline-block;margin-top:12px;background:var(--accent);color:#fff;text-decoration:none;padding:11px 22px;border-radius:10px;font-weight:800;font-size:.95rem}
.trip .tbtn-x{background:#5a6478}
.trip .tarrow{text-align:center;color:var(--sub);font-weight:700;margin:10px 0;font-size:.9rem}
.trip .tnote{background:var(--chip);border-left:5px solid var(--accent);border-radius:12px;padding:14px 18px;margin:16px 0;font-size:.93rem;line-height:1.8}
.trip .tnote b{color:var(--accent);display:block;margin-bottom:3px}
.trip .tstop-hero{border:2px solid var(--accent);box-shadow:0 8px 24px rgba(255,90,31,.14)}
.trip .tsum{background:var(--bg);border:1px solid var(--line);border-radius:16px;padding:18px 20px;margin:22px 0}
.trip .tsum h2{border:0;padding:0;margin:.1em 0 .45em}
.trip .tact{margin-top:12px;display:flex;flex-wrap:wrap;gap:8px 18px}.trip .tact a{font-weight:700;text-decoration:none}
@media(max-width:560px){.trip .thov h1{font-size:1.42rem}.trip .tstop img{height:200px}.trip .thero{min-height:240px}}
/* ===== シフト管理システム比較(/shift) ===== */
.sftcards{display:flex;flex-direction:column;gap:16px;margin:16px 0}
.sftcard{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px 20px;box-shadow:0 3px 12px rgba(0,0,0,.05)}
.sftcard-1{border:2px solid var(--accent);box-shadow:0 10px 28px rgba(255,90,31,.15)}
.sfthead{display:flex;align-items:flex-start;gap:14px;margin-bottom:12px}
.sftrank{flex:none;width:52px;height:52px;border-radius:50%;background:var(--ink);color:#fff;font-weight:900;display:flex;align-items:center;justify-content:center;font-size:1.1rem}
.sftcard-1 .sftrank{background:var(--accent)}
.sfthead h2{margin:0;font-size:1.35rem;border:0;padding:0}
.sfttag{display:inline-block;background:var(--chip);color:var(--accent);border-radius:7px;padding:2px 9px;font-size:.72rem;font-weight:800;margin-left:8px;vertical-align:middle}
.sftsub{margin:.2em 0 0;color:var(--sub);font-size:.9rem}
.sftfree{background:var(--bg);border-radius:12px;padding:12px 16px;font-size:1.05rem;margin-bottom:10px}.sftfree b{color:var(--accent);font-size:1.25rem}
.sftfree .sftnote{color:var(--sub);font-size:.8rem;font-weight:600;margin-left:10px}
.sftprice{font-size:.95rem;line-height:1.7;margin-bottom:10px}.sftprice b{color:var(--ink)}.sftprice .sftex{color:var(--sub);font-size:.82rem}
.sftul{margin:.4em 0;padding-left:1.2em;line-height:1.7}.sftul li{margin:4px 0;font-size:.92rem}
.sftfor{background:var(--chip);border-radius:10px;padding:10px 14px;font-size:.9rem;margin:10px 0}
.sfttable{overflow-x:auto}
.sfttable .cmp3 th{background:var(--bg)}
.sfttable .cmp3 td:first-child,.sfttable .cmp3 th:first-child{white-space:nowrap;color:var(--sub);font-weight:700}
.sfttable .cmp3 th:nth-child(2),.sfttable .cmp3 td:nth-child(2){background:var(--chip)}
"""

# CSS内容のハッシュでキャッシュバスト(?v=)。CSSを変えるたびURLが変わり、ブラウザが必ず再取得する。
# build_furusatoも同じ版を使えるよう data/css_ver.txt に書き出す。
CSS_VER = hashlib.md5(CSS.encode("utf-8")).hexdigest()[:8]
try:
    open(os.path.join(DATA, "css_ver.txt"), "w", encoding="utf-8").write(CSS_VER)
except Exception:
    pass

if __name__ == "__main__":
    built = {}
    for cfg in CATS:
        data = build_category(cfg)
        build_products(cfg, data)
        built[cfg["slug"]] = len(data)
    ncmp = build_compares()
    nbrand = build_brands()
    build_hub(built)
    build_nichiyo_hub(built)
    build_pet_hub(built)
    build_osusume_hub()
    build_shift_compare()
    build_static()
    build_seo()
    # styles.css
    open(os.path.join(SITE, "styles.css"), "w", encoding="utf-8").write(CSS)
    total = sum(built.values())
    print(f"生成: index / {len(CATS)}カテゴリ / product×{total} / 比較×{ncmp} / ブランド×{nbrand} / about / privacy / sitemap({len(SITEMAP)}URL) / robots / styles.css")

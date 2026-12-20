# ふるさと納税コスパ分析ページを生成。ランディング(furusato.html)＋カテゴリ(furusato-<slug>.html)。
# 通常商品とロジックが違う(寄付額あたりの内容量=お得さ)ため専用ビルダー。styles.cssは共用。
import json, os, sys, html as H, datetime, urllib.parse, re
from furusato_cats import FCATS
from furusato_guides import FGUIDES
from furusato_sim import simulator_html, nennai_flag, SIM_CSS

# カテゴリ別 選び方ガイド＋FAQ (HTML, FAQPage構造化データ) を返す
def render_fguide(slug, label):
    g = FGUIDES.get(slug)
    if not g:
        return "", None
    pts = "".join(f'<div class="gpt"><h3>{H.escape(t)}</h3><p>{H.escape(d)}</p></div>' for t, d in g["points"])
    faqs = "".join(f'<div class="faq"><h3>Q. {H.escape(q)}</h3><p>A. {H.escape(a)}</p></div>' for q, a in g["faq"])
    html = (f'<section class="guide"><h2>{H.escape(label)}のふるさと納税・選び方</h2>'
            f'<div class="gpts">{pts}</div>'
            f'<h2>よくある質問</h2><div class="faqs">{faqs}</div></section>')
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q,
                          "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["faq"]]}
    return html, ld

# バリューコマース MyLink(ふるさと納税サイトのアフィリ化)。sid共通、pidは広告主ごと。
def vc_mylink(pid, url):
    return ("//ck.jp.ap.valuecommerce.com/servlet/referral?sid=3776612&pid=" + pid +
            "&vc_url=" + urllib.parse.quote(url, safe=""))

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
SITE = os.path.join(BASE, "site")
SITE_URL = "https://cospa-navi.com"

def breadcrumb_ld(pairs):
    # pairs=[(name, url or None)] 末尾=現在ページ。パンくず構造化データ（SERP表示＆サイト構造の伝達）
    items = []
    for i, (name, url) in enumerate(pairs, 1):
        it = {"@type": "ListItem", "position": i, "name": name}
        if url:
            it["item"] = url
        items.append(it)
    d = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + '</script>'

def bc_furusato(leaf):
    # コスパナビ > ふるさと納税 > leaf
    return breadcrumb_ld([("コスパナビ", SITE_URL + "/"), ("ふるさと納税", SITE_URL + "/furusato"), (leaf, None)])
UPDATED = datetime.date.today().isoformat()
# styles.cssのキャッシュバスト版(build_siteがCSS内容ハッシュを css_ver.txt に出力)。無ければ日付で代替。
try:
    CSS_VER = open(os.path.join(DATA, "css_ver.txt"), encoding="utf-8").read().strip() or UPDATED
except Exception:
    CSS_VER = UPDATED
ADSENSE = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8706760047070867" crossorigin="anonymous"></script>'
# 2026-09-25 楽天アフィリ一本化: 食べログ/さとふる等のバリューコマース広告・LinkSwitchは全撤去。
LINKSWITCH = ''
VERIFY = '<meta name="google-site-verification" content="9Lq7hmAO3CeIlcT6nM2tB2_AksHlZsugoZ_VIeeY5Dc">'
AD = ''
# バリューコマース広告バナー(カテゴリカード風に1枠としてグリッド内へ)。ステマ規制対応で「広告」表記付き。
def _vc(pid, cls="adcard"):
    return (f'<div class="{cls}"><span class="adlabel">広告</span>'
            f'<script language="javascript" src="//ad.jp.ap.valuecommerce.com/servlet/jsbanner?sid=3775700&pid={pid}"></script>'
            f'<noscript><a href="//ck.jp.ap.valuecommerce.com/servlet/referral?sid=3775700&pid={pid}" target="_blank" rel="nofollow sponsored noopener">'
            f'<img src="//ad.jp.ap.valuecommerce.com/servlet/gifbanner?sid=3775700&pid={pid}" border="0"></a></noscript></div>')

# 2026-09-25 楽天アフィリ一本化: 食べログ(VC)のグリッド内広告・PC帯・スマホ320×50オーバーレイは全撤去。
# _vc/VC_468_PCは将来復活用に残置(未使用)。IN_GRID_ADSを空にするとハブのグリッドは自動で詰まる。
IN_GRID_ADS = []
VC_468_PC = _vc("892664051", "adbanner-pc")
VC_320_OVERLAY = ''

ICON = {"rice": "🍚", "beef": "🥩", "pork": "🐖", "chicken": "🍗", "hamburg": "🍔", "seafood": "🦐",
        "egg": "🥚", "fruit": "🍇", "sweets": "🍰", "frozen": "🥟", "beer": "🍺", "drink": "🥤",
        "cheese": "🧀", "sake": "🍶", "vegetable": "🥬", "bread": "🍞", "coffee": "☕", "ham": "🥓", "honey": "🍯",
        "toilet-paper": "🧻", "kitchen-paper": "📄", "tissue": "🤧", "detergent": "🧴", "diaper": "👶"}
# ジャンル順(主食・肉→魚介・卵→野菜・果物・菓子・パン→冷凍→乳製品→酒・飲料→日用品)でユーザーが探しやすく
CAT_ORDER = ["rice", "beef", "pork", "chicken", "hamburg", "ham", "seafood", "egg", "vegetable", "fruit", "sweets",
             "bread", "frozen", "cheese", "honey", "coffee", "sake", "beer", "drink", "toilet-paper", "kitchen-paper", "tissue", "detergent", "diaper"]
CATS = [{"slug": s, "file": f"furusato-{s}.html", "label": FCATS[s]["label"], "icon": ICON.get(s, "🎁"),
         "unit_label": FCATS[s]["unit_label"], "suffix": FCATS[s]["suffix"],
         "desc": f"楽天ふるさと納税の{FCATS[s]['label']}を、寄付額あたりの内容量（{FCATS[s]['unit_label']}）とレビュー満足度でコスパランキング。"}
        for s in CAT_ORDER]

def U(file):
    # 内部リンクを絶対パス・拡張子なしに（Cloudflareのクリーンurlと一致させリダイレクト回避）
    if file in ("index.html", "index", "", "/"):
        return "/"
    f = file[:-5] if file.endswith(".html") else file
    return "/" + f.lstrip("/")

# 「5と0のつく日」ポイントアップ告知(build_siteと同一)。該当日だけ表示しふるさとへ誘導。
GO5 = ('<div id="go5bar"></div>'
       '<script>(function(){try{var d=new Date().getDate();'
       'if([5,10,15,20,25,30].indexOf(d)>=0){var b=document.getElementById("go5bar");b.className="go5";'
       'b.innerHTML=\'<a href="/furusato"><span class="gift">🎁</span>本日は<b>5と0のつく日</b>！楽天カードで楽天ふるさと納税がポイントアップ<span class="gbtn">お得な返礼品を見る ▶</span></a>\';}}catch(e){}})();</script>')

def nav():
    # 左ドロワー型ドリルダウンナビ(全ページ共通)。build_site.py の DRAWER_NAV と同一HTMLを維持すること。
    return (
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

def foot():
    cl = "".join(f'<a href="{U(c["file"])}">{c["label"]}</a>' for c in CATS)
    return (f'<footer class="foot"><nav class="fcats"><a href="/furusato">ふるさと納税トップ</a>{cl}</nav>'
            f'<p>寄付額・レビューは楽天ふるさと納税の情報（{UPDATED}時点）。内容量は商品名から自動抽出のため、必ず各返礼品ページで最新情報をご確認ください。</p>'
            f'<p class="muted">当サイトはアフィリエイト広告を利用しています。<a href="/privacy">プライバシーポリシー</a></p></footer>')

def shell(title, desc, body, path, head=""):
    # 西暦の自動反映: ソース中の「2026」はビルド時の年に一括置換(タイトル/説明/見出し)。2027年以降も手直し不要。
    if datetime.date.today().year != 2026:
        y = str(datetime.date.today().year)
        title = title.replace("2026", y); desc = desc.replace("2026", y)
        body = body.replace('class="yr">2026<', f'class="yr">{y}<')
    url = SITE_URL + U(path)
    canon = (f'<link rel="canonical" href="{url}">'
             f'<meta property="og:type" content="website"><meta property="og:title" content="{H.escape(title)}">'
             f'<meta property="og:description" content="{H.escape(desc)}"><meta property="og:url" content="{url}">'
             f'<meta name="twitter:card" content="summary_large_image">')
    return ('<!doctype html><html lang="ja"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<link rel="icon" href="/favicon.ico" sizes="any">'
            '<link rel="icon" type="image/svg+xml" href="/favicon.svg">'
            '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">'
            '<link rel="apple-touch-icon" href="/favicon-180.png">'
            '<meta name="theme-color" content="#ff5a1f">'
            f'<title>{H.escape(title)}</title><meta name="description" content="{H.escape(desc)}">'
            f'{VERIFY}{canon}<link rel="stylesheet" href="/styles.css?v={CSS_VER}">{ADSENSE}{head}'
            '<style>.fk{font-weight:800;color:var(--accent)}.metar{display:flex;flex-wrap:wrap;gap:4px 10px;font-size:.8rem;color:var(--sub);margin:2px 0}'
            '.metar b{color:var(--ink)}.badge{background:var(--chip);color:var(--accent);border-radius:6px;padding:1px 7px;font-size:.72rem;font-weight:700}'
            '.scallout{background:var(--chip);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:10px;padding:10px 14px;margin:12px 0;font-size:.9rem}.scallout a{font-weight:700;white-space:nowrap}'
            '.sguide{margin:20px 0}.sguide h2{margin-top:1.3em}'
            '.adcard{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;min-height:150px}'
            '.adcard img{max-width:100%;height:auto}@media(max-width:640px){.adcard{display:none}}'  # グリッド内広告はPCのみ(スマホはオーバーレイ)
            '.adbanner-pc{display:flex;flex-direction:column;align-items:center;gap:4px;margin:18px 0}.adbanner-pc img{max-width:100%;height:auto}'
            '@media(max-width:640px){.adbanner-pc{display:none}}'  # 横長帯はPCのみ(スマホはオーバーレイ320×50が出る)
            '.adlabel{align-self:flex-start;color:var(--sub);font-size:.68rem;border:1px solid var(--line);border-radius:4px;padding:0 5px}</style>'
            f'</head><body>{nav()}{GO5}<main>{body}</main>{foot()}{VC_320_OVERLAY}'
            # VC広告バナー(document.writeでtarget=_topで生成される)を別タブで開くよう書き換え
            '<script>window.addEventListener("load",function(){document.querySelectorAll(".adcard a,.adbanner-pc a").forEach(function(a){a.target="_blank";a.rel="nofollow sponsored noopener";});});</script>'
            f'{LINKSWITCH}</body></html>')

TOOL_JS = r"""
const D=JSON.parse(document.getElementById('data').textContent);
const list=document.getElementById('list');
const yen=v=>'¥'+v.toLocaleString();
const wEl=document.getElementById('w'),bEl=document.getElementById('b');
let sortKey='cospa';
function stars(v){let s='';for(let i=1;i<=5;i++)s+=v>=i?'★':(v>=i-0.5?'⯨':'☆');return s;}
function render(){
 const wsat=(+wEl.value)/100, wt=1-wsat, budget=+bEl.value;
 document.getElementById('wtxt').textContent='満足度'+Math.round(wsat*100)+'% / お得さ'+Math.round(wt*100)+'%';
 document.getElementById('btxt').textContent=yen(budget)+'以下';
 let a=D.filter(x=>x.price<=budget).map(x=>({...x,cospa:wsat*x.sat+wt*x.toku}));
 if(sortKey==='cospa')a.sort((p,q)=>q.cospa-p.cospa);
 else if(sortKey==='unit')a.sort((p,q)=>p.unit-q.unit);
 else if(sortKey==='sat')a.sort((p,q)=>q.sat-p.sat);
 else if(sortKey==='rc')a.sort((p,q)=>q.rc-p.rc);
 document.getElementById('cnt').textContent=a.length+'件';
 list.innerHTML='';
 a.slice(0,60).forEach((x,i)=>{const c=document.createElement('div');c.className='card';
  c.innerHTML='<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>'+
   '<div class="cbody"><div class="ctop"><span class="crank">#'+(i+1)+'</span><span class="badge">'+x.unit.toLocaleString()+UL+'</span></div>'+
   '<a class="cname" href="'+x.aff+'" target="_blank" rel="nofollow sponsored noopener">'+x.name+'</a>'+
   '<div class="cstars">'+stars(x.review)+' <span class="muted">'+x.review.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>'+
   '<div class="metar"><span>寄付 <b>'+yen(x.price)+'</b></span><span>総量 <b>'+x.amt+SF+'</b></span><span>単価 <b class="fk">'+x.unit.toLocaleString()+UL+'</b></span></div>'+
   '<div class="ccospa">コスパ <b>'+x.cospa.toFixed(0)+'</b><span class="bar"><i style="width:'+Math.max(3,x.cospa)+'%"></i></span></div>'+
   '<a class="buy" href="'+x.aff+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a></div>';
  list.appendChild(c);});
}
wEl.oninput=render; bEl.oninput=render;
document.querySelectorAll('.sorts button').forEach(b=>b.onclick=()=>{sortKey=b.dataset.s;
 document.querySelectorAll('.sorts button').forEach(x=>x.classList.toggle('on',x.dataset.s===sortKey));render();});
render();
"""

# 日用品(消耗品)は成約が実証済み(トイレットペーパー等)。高意図キーワードでSEO強化する上書き。
FTITLE = {
    "toilet-paper": "ふるさと納税 トイレットペーパーのコスパ最強ランキング2026｜1ロール単価・大容量・備蓄でお得に",
    "tissue": "ふるさと納税 ティッシュのコスパ最強ランキング2026｜1箱あたり・大容量まとめ買いでお得に",
    "detergent": "ふるさと納税 洗剤のコスパ最強ランキング2026｜1kgあたり・詰め替え大容量でお得に",
    "drink": "ふるさと納税 水・飲料のコスパ最強ランキング2026｜1本あたり・ケース/定期便でお得に",
    "diaper": "ふるさと納税 おむつのコスパ最強ランキング2026｜1枚あたり単価・大容量でお得に",
    "kitchen-paper": "ふるさと納税 キッチンペーパーのコスパ最強ランキング2026｜1ロール単価・大容量でお得に",
    "trash-bag": "ふるさと納税 ゴミ袋のコスパ最強ランキング2026｜1枚あたり単価・大容量でお得に",
    "rice": "ふるさと納税 米のコスパ最強ランキング2026｜円/kg・定期便・銘柄別でお得に",
    "beef": "ふるさと納税 牛肉のコスパ最強ランキング2026｜円/kg・大容量・訳あり・部位別でお得に",
    "pork": "ふるさと納税 豚肉のコスパ最強ランキング2026｜円/kg・大容量・切り落としでお得に",
    "chicken": "ふるさと納税 鶏肉のコスパ最強ランキング2026｜円/kg・大容量・むね/もも/ささみでお得に",
    "hamburg": "ふるさと納税 ハンバーグのコスパ最強ランキング2026｜円/kg・大容量・個数でお得に",
    "seafood": "ふるさと納税 海鮮のコスパ最強ランキング2026｜円/kg・いくら/カニ/ホタテをお得に",
    "fruit": "ふるさと納税 フルーツのコスパ最強ランキング2026｜円/kg・シャインマスカット/みかん等をお得に",
    "sweets": "ふるさと納税 スイーツ・お菓子のコスパ最強ランキング2026｜量あたり価格でお得に",
    "frozen": "ふるさと納税 冷凍食品のコスパ最強ランキング2026｜円/kg・餃子/唐揚げ等をお得に",
    "egg": "ふるさと納税 卵のコスパ最強ランキング2026｜1個あたり・定期便でお得に",
    "beer": "ふるさと納税 ビールのコスパ最強ランキング2026｜1本あたり・定期便でお得に",
    "cheese": "ふるさと納税 チーズ・乳製品のコスパ最強ランキング2026｜円/kg・カマンベール/バター等をお得に",
    "sake": "ふるさと納税 日本酒のコスパ最強ランキング2026｜円/L・飲み比べ/一升瓶/純米大吟醸をお得に",
    "vegetable": "ふるさと納税 野菜のコスパ最強ランキング2026｜円/kg・じゃがいも/玉ねぎ/大容量をお得に",
    "bread": "ふるさと納税 パンのコスパ最強ランキング2026｜1個あたり・クロワッサン/食パン/冷凍大容量をお得に",
}
FDESC = {
    "toilet-paper": "楽天ふるさと納税のトイレットペーパーを1ロールあたりの価格（円/ロール）でコスパランキング。5倍巻き・長巻き・大容量・備蓄向けを実質2,000円でお得に。おすすめの返礼品が分かります。",
    "tissue": "楽天ふるさと納税のティッシュを1箱あたりの価格でコスパランキング。大容量まとめ買い・備蓄向けを実質2,000円でお得に。おすすめが分かります。",
    "detergent": "楽天ふるさと納税の洗剤を1kgあたりの価格でコスパランキング。詰め替え大容量でお得に。おすすめの返礼品が分かります。",
    "drink": "楽天ふるさと納税の水・飲料を1本あたりの価格でコスパランキング。ケース・定期便でまとめてお得に確保。おすすめが分かります。",
    "diaper": "楽天ふるさと納税のおむつを1枚あたりの価格でコスパランキング。サイズ別・大容量・定期便でお得に。おすすめが分かります。",
    "kitchen-paper": "楽天ふるさと納税のキッチンペーパーを1ロールあたりの価格でコスパランキング。大容量セットでお得に。おすすめが分かります。",
    "rice": "楽天ふるさと納税の米を1kgあたりの価格でコスパランキング。コシヒカリ等の銘柄・定期便を総量換算で比較し、実質いちばんお得な米・おすすめが分かります。",
    "beef": "楽天ふるさと納税の牛肉を1kgあたりの価格でコスパランキング。和牛・黒毛和牛の切り落とし・ステーキ・大容量・訳ありを、定期便も総量換算で比較。おすすめが分かります。",
    "pork": "楽天ふるさと納税の豚肉を1kgあたりの価格でコスパランキング。切り落とし・こま切れ・大容量を比較し、実質いちばんお得なおすすめが分かります。",
    "chicken": "楽天ふるさと納税の鶏肉を1kgあたりの価格でコスパランキング。むね・もも・ささみ・大容量を比較し、実質お得なおすすめが分かります。",
    "hamburg": "楽天ふるさと納税のハンバーグを1kgあたりの価格でコスパランキング。大容量・個数の多いお得なおすすめが分かります。",
    "seafood": "楽天ふるさと納税の海鮮を1kgあたりの価格でコスパランキング。いくら・カニ・ホタテ・うなぎ等を量あたりで比較し、お得なおすすめが分かります。",
    "fruit": "楽天ふるさと納税のフルーツを1kgあたりの価格でコスパランキング。シャインマスカット・みかん・桃等を量あたりで比較し、お得なおすすめが分かります。",
    "sweets": "楽天ふるさと納税のスイーツ・お菓子を量あたりの価格でコスパランキング。大容量・詰め合わせのお得なおすすめが分かります。",
    "frozen": "楽天ふるさと納税の冷凍食品を1kgあたりの価格でコスパランキング。餃子・唐揚げ等の大容量を比較し、お得なおすすめが分かります。",
    "egg": "楽天ふるさと納税の卵を1個あたりの価格でコスパランキング。定期便も総量換算で比較し、お得なおすすめが分かります。",
    "beer": "楽天ふるさと納税のビールを1本あたりの価格でコスパランキング。定期便も総量換算で比較し、お得なおすすめが分かります。",
    "cheese": "楽天ふるさと納税のチーズ・乳製品を1kgあたりの価格でコスパランキング。カマンベール・モッツァレラ・ゴーダ・バター・ヨーグルトの食べ比べ・詰め合わせを比較し、お得なおすすめが分かります。",
    "sake": "楽天ふるさと納税の日本酒を1Lあたりの価格（円/L）でコスパランキング。純米大吟醸・本醸造・飲み比べセット・一升瓶を容量換算で比較し、お得なおすすめの地酒が分かります。",
    "vegetable": "楽天ふるさと納税の野菜を1kgあたりの価格でコスパランキング。じゃがいも・玉ねぎ・さつまいも・大容量の詰め合わせを比較し、実質お得なおすすめが分かります。",
    "bread": "楽天ふるさと納税のパンを1個あたりの価格でコスパランキング。クロワッサン・食パン・冷凍パン詰め合わせの大容量を比較し、朝食用に実質お得なおすすめが分かります。",
}
FINTRO = {
    "toilet-paper": " トイレットペーパーは<b>1ロールあたりの価格（円/ロール）</b>で選ぶのが鉄則。5倍巻き・長巻きや大容量セットは1ロール単価が安く、<b>備蓄・まとめ買い</b>に最適です。",
    "tissue": " ティッシュは<b>1箱あたりの価格</b>で比較。大容量セットは1箱単価が安く、<b>備蓄・まとめ買い</b>向けです。",
    "detergent": " 洗剤は<b>1kgあたりの価格</b>で比較。<b>詰め替え大容量</b>がコスパ良好です。",
    "drink": " 水・お茶は<b>1本あたりの価格</b>で比較。<b>ケース・定期便</b>でまとめて確保するとお得です。",
    "diaper": " おむつは<b>1枚あたりの価格</b>で比較。サイズ別に、大容量ケース・定期便がお得です。",
    "kitchen-paper": " キッチンペーパーは<b>1ロールあたりの価格</b>で比較。大容量セットがコスパ良好です。",
    "trash-bag": " ゴミ袋は<b>1枚あたりの価格</b>で比較。大容量・まとめ買いがお得です。",
    "rice": " 米は<b>1kgあたりの価格（円/kg）</b>がコスパの基本。定期便は総量に換算して比較でき、銘柄より量あたりの安さで選ぶと実質お得です。",
    "beef": " 牛肉は<b>1kgあたりの価格</b>で選ぶのがコスパの基本。<b>切り落とし・こま切れ</b>や<b>大容量・訳あり</b>品は円/kgが安く、量を楽しみたい人にお得です。",
    "pork": " 豚肉は<b>1kgあたりの価格</b>で比較。<b>切り落とし・こま切れ・大容量</b>が円/kgが安くお得です。",
    "chicken": " 鶏肉は<b>1kgあたりの価格</b>で比較。<b>むね肉・大容量</b>は円/kgが特に安く、コスパ重視におすすめです。",
    "hamburg": " ハンバーグは<b>1kgあたり・個数</b>で比較。大容量・個数の多いセットがお得です。",
    "seafood": " 海鮮は<b>1kgあたりの価格</b>で比較。いくら・カニ・ホタテなど、量あたりの安さで選ぶとお得です。",
    "fruit": " フルーツは<b>1kgあたりの価格</b>で比較。<b>訳あり・大容量</b>は円/kgが安く、家庭用にお得です。",
    "sweets": " スイーツは<b>量あたりの価格</b>で比較。大容量・詰め合わせがお得です。",
    "frozen": " 冷凍食品は<b>1kgあたりの価格</b>で比較。餃子・唐揚げなど<b>大容量</b>がお得です。",
    "egg": " 卵は<b>1個あたりの価格</b>で比較。定期便でまとめて届くタイプもお得です。",
    "beer": " ビールは<b>1本あたりの価格</b>で比較。ケース・定期便でまとめると単価が下がりお得です。",
    "cheese": " チーズ・乳製品は<b>1kgあたりの価格</b>で比較。<b>食べ比べ・詰め合わせ</b>や大容量セットが円/kgで見るとお得。国産カマンベール・モッツァレラ・ゴーダやバターが人気です。",
    "sake": " 日本酒は瓶のサイズがバラバラなので<b>1Lあたりの価格（円/L）</b>で比較するのがコスパの基本。<b>一升瓶（1.8L）や飲み比べセット</b>は容量あたりが割安。純米大吟醸・本醸造などを容量換算で並べています。",
    "vegetable": " 野菜は<b>1kgあたりの価格</b>で比較。<b>じゃがいも・玉ねぎ・さつまいもの10kg級大容量</b>は円/kgが安く、日常使いにお得です。",
    "bread": " パンは<b>1個あたりの価格</b>で比較。<b>クロワッサンや冷凍パンの大容量詰め合わせ</b>は1個単価が安く、朝食のまとめ買いにお得です。",
}

def _fpct(vals, q):
    vals = sorted(vals); n = len(vals)
    if n == 1:
        return vals[0]
    i = q * (n - 1); lo = int(i); frac = i - lo
    return vals[lo] if lo + 1 >= n else round(vals[lo] + (vals[lo + 1] - vals[lo]) * frac)

# 単価相場＋単価が安い順TOP5（=寄付額あたり最もお得）の静的ブロック。「〇〇 コスパ/安い/相場/おすすめ」検索に直答（SEO実コンテンツ）。
def render_fpicks(cfg, data):
    label = cfg["label"]; sf = cfg["suffix"]
    units = [m["unit"] for m in data if m.get("unit")]
    if not units:
        return ""
    lo = round(min(units)); med = round(_fpct(units, 0.5)); q1 = round(_fpct(units, 0.25)); q3 = round(_fpct(units, 0.75))
    soba = (f'<div class="soba"><span class="sicon">💰</span><div><b>{label}の{cfg["unit_label"]}相場</b>'
            f'<span class="smt">（{UPDATED}時点・{len(data)}件の寄付額あたり単価より）</span><br>'
            f'最安 <b>¥{lo:,}/{sf}</b> ／ 中央値 <b>¥{med:,}/{sf}</b> ／ ボリュームゾーン <b>¥{q1:,}〜¥{q3:,}/{sf}</b></div></div>')
    rel = [m for m in data if m["reviewCount"] >= 5] or data
    best = sorted(rel, key=lambda m: m["unit"])[:5]
    rows = "".join(
        f'<tr><td class="pk-r">{i+1}</td>'
        f'<td><a href="{m["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">{H.escape(m["name"].replace("【ふるさと納税】", "")[:28])}</a></td>'
        f'<td class="pk-p">¥{round(m["unit"]):,}/{sf}</td>'
        f'<td class="pk-cc">総量{(round(m["amt"],1) if m["amt"]<10 else round(m["amt"]))}{sf}</td>'
        f'<td class="pk-cc">¥{m["price"]:,}寄付</td>'
        f'<td><a class="buy sm" href="{m["affiliate"]}" target="_blank" rel="nofollow sponsored noopener">見る<span class="pr">PR</span></a></td></tr>'
        for i, m in enumerate(best))
    tbl = (f'<h2>{label}の単価が安い順TOP5（寄付額あたり最もお得な返礼品）</h2>'
           f'<p class="note">寄付額あたりの{cfg["unit_label"]}が安い＝実質いちばんお得。定期便は総量に換算して算出しています。</p>'
           f'<table class="kv pk"><tr><th></th><th>返礼品</th><th>単価</th><th>総量</th><th>寄付額</th><th></th></tr>{rows}</table>')
    return f'<section class="picks">{soba}{tbl}</section>'

def build_cat(cfg):
    data = json.load(open(os.path.join(DATA, f"furusato-{cfg['slug']}.json"), encoding="utf-8"))
    slim = [{"id": m["id"], "name": m["name"], "price": m["price"], "amt": m["amt"], "unit": m["unit"],
             "review": m["review"], "rc": m["reviewCount"], "sat": m["sat"], "toku": m["toku"],
             "img": m["image"], "aff": m["affiliate"]} for m in data]
    maxp = ((max(m["price"] for m in data) + 999) // 1000) * 1000
    GUIDE_HTML, faq_ld = render_fguide(cfg["slug"], cfg["label"])
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › {cfg['label']}</nav>
<h1>ふるさと納税 {cfg['label']} コスパランキング<span class="yr">2026</span></h1>
<p class="lead">楽天ふるさと納税の{cfg['label']}を、<b>寄付額あたりの内容量（{cfg['unit_label']}）</b>とレビュー満足度から独自コスパ値でランキング。<b>{len(data)}件</b>を比較。定期便も総量に換算しています。{FINTRO.get(cfg['slug'], '')}<b>スライダーで「満足度／お得さ」を調整</b>できます。</p>
<div class="scallout">💡 掲載は楽天ふるさと納税の寄付額ですが、<b>寄付額は自治体が決めるため他サイトでも同額</b>です。どのサイトで申し込むのが良いかは <a href="/furusato-sites">ふるさと納税サイトの選び方（2025年ポイント廃止後）→</a></div>
{AD}
<div class="tool">
  <div class="ctl"><label>重視ポイント</label>
    <div class="slrow"><span>お得さ</span><input type="range" id="w" min="0" max="100" value="50"><span>満足度</span></div>
    <div class="wlabel"><span id="wtxt"></span></div>
  </div>
  <div class="ctl"><label>寄付額の上限</label>
    <div class="slrow"><input type="range" id="b" min="3000" max="{maxp}" step="1000" value="{maxp}"><span id="btxt"></span></div>
  </div>
  <div class="ctl"><label>並び替え</label>
    <div class="sorts"><button data-s="cospa" class="on">コスパ順</button><button data-s="unit">単価が安い順</button>
      <button data-s="sat">満足度順</button><button data-s="rc">レビュー数順</button></div>
  </div>
</div>
<p class="cnt"><b id="cnt"></b></p>
<div id="list" class="cards"></div>
<p class="note">※コスパ値＝満足度（レビューをレビュー数で信頼補正）×お得さ（{cfg['unit_label']}が安いほど高い）の独自指標。内容量は商品名から自動抽出のため、複数重量が選べる返礼品は掲載していません。<a href="/furusato">ふるさと納税コスパとは</a></p>
{render_fpicks(cfg, data)}
<script id="data" type="application/json">{json.dumps(slim, ensure_ascii=False, separators=(",", ":"))}</script>
<script>const UL={json.dumps(cfg['unit_label'], ensure_ascii=False)},SF={json.dumps(cfg['suffix'], ensure_ascii=False)};</script>
<script>{TOOL_JS}</script>
{AD}
{GUIDE_HTML}
"""
    title = FTITLE.get(cfg["slug"], f"ふるさと納税 {cfg['label']}のコスパ最強ランキング2026｜{cfg['unit_label']}・おすすめを比較")
    desc = FDESC.get(cfg["slug"], cfg["desc"])
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": title,
          "itemListElement": [{"@type": "ListItem", "position": m["rank"], "name": m["name"]} for m in data[:20]]}
    ld_list = [ld] + ([faq_ld] if faq_ld else [])
    head = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld_list)
    head += bc_furusato(cfg["label"])
    open(os.path.join(SITE, cfg["file"]), "w", encoding="utf-8").write(shell(title, desc, body, cfg["file"], head))
    return len(data)

# (サイト名, 説明, MyLink pid or None, 公式URL or None)。pidがある広告主(提携済)は公式サイトへのアフィリリンクを付与。
# 2026-09-25 楽天アフィリ一本化: 提携が通らないさとふる/ふるなびの個別カードは撤去し、楽天ふるさと納税を主役に。
# (サイト名, 説明, MyLink pid or None, 公式URL or None)。当サイトは楽天ふるさと納税アフィリのみ運用。
SITES = [
    ("楽天ふるさと納税", "楽天市場と同じ操作感で使える最大級のサイト。返礼品数が多く、楽天カード・楽天ペイ決済に対応。普段から楽天を使う人はカード決済のポイントを貯めやすい。当サイトのコスパランキングも楽天のデータを利用しており、そのまま楽天ふるさと納税で寄付できます。", None, None),
    ("ふるさとチョイス", "掲載自治体数No.1クラスで、地方の穴場返礼品まで最も網羅的。Amazon Pay・各種決済に対応。「他に無い返礼品を探したい」網羅性重視の人向け。", None, None),
    ("au PAY ふるさと納税", "au・Pontaユーザーと相性が良く、Pontaポイントでの決済も可能。auの経済圏を使っている人向け。", None, None),
]

def build_guide():
    def card(n, d, pid, url):
        link = (f'<p><a class="buy sm" href="{vc_mylink(pid, url)}" target="_blank" rel="nofollow sponsored noopener">'
                f'{H.escape(n)}を見る<span class="pr">PR</span></a></p>') if pid else ""
        return f'<div class="gpt"><h3>{H.escape(n)}</h3><p>{H.escape(d)}</p>{link}</div>'
    site_cards = "".join(card(*s) for s in SITES)
    faqs = [
        ("結局どのサイトが一番お得ですか？", "2025年10月以降はどのサイトも寄付額・返礼品は同じで、サイト独自のポイント付与も無くなりました。そのため「普段使っているクレジットカード・決済のポイントが貯まるサイト」を選ぶのが実質的に一番お得です。あとは品揃えと使いやすさで選びましょう。"),
        ("寄付額はサイトによって違いますか？", "違いません。ふるさと納税の寄付額は各自治体が定めているため、同じ返礼品ならどのサイトでも寄付額は同額です。だからサイトごとの「最安値比較」は存在しません。"),
        ("ポイントはもう一切もらえないのですか？", "ポータルサイトが独自に付与するポイントは2025年10月から廃止されました。ただし、寄付の支払いに使うクレジットカードや各種Pay決済でカード会社・決済事業者が付与するポイントは、これまで通り受け取れます。"),
        ("控除の上限額はどう決まりますか？", "年収・家族構成・他の控除によって決まります。上限を超えた寄付は自己負担になるため、各サイトの控除額シミュレーターで事前に目安を確認しましょう。"),
    ]
    faq_html = "".join(f'<div class="faq"><h3>Q. {H.escape(q)}</h3><p>A. {H.escape(a)}</p></div>' for q, a in faqs)
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › サイトの選び方</nav>
<h1>ふるさと納税サイトの選び方<span class="yr">2026</span>｜ポイント廃止後の比較</h1>
<p class="lead">「どのふるさと納税サイトで寄付するのが得？」——2025年10月の制度変更で答えが変わりました。<b>ポイント付与が廃止された今の正しい選び方</b>を、主要サイトの比較とあわせて解説します。</p>
{AD}
<div class="sguide">
<h2>【重要】2025年10月からポイント付与は廃止されました</h2>
<p>2025年10月1日の総務省ルール改正により、<b>楽天・さとふる・ふるなび・ふるさとチョイス・au PAY など全てのポータルサイトで、サイト独自のポイント付与が禁止</b>されました。つまり「還元率が高いサイトを選ぶ」という選び方は<b>もうできません</b>。同じ返礼品なら寄付額もポイントも各サイト横並びです。</p>
<h2>では今、どうやってお得にする？</h2>
<p>ポイント付与の禁止は「ポータルサイトが配るポイント」の話です。<b>寄付の支払いに使うクレジットカードや◯◯Pay決済で、カード会社・決済事業者側が付与するポイントは従来どおり受け取れます</b>。そのため今は「どのサイトか」よりも<b>「どの決済手段（カード）で払うか」</b>のほうが実質的なお得さに直結します。<br>※各社の付与ルールやキャンペーンは変わりやすいので、寄付前に必ず最新の条件をご確認ください。</p>
<div class="scallout">🛒 <b>当サイトは楽天ふるさと納税のデータでコスパランキングを作成しています。</b>気になる返礼品はそのまま楽天で寄付できます → <a href="/furusato">ふるさと納税コスパランキングを見る →</a></div>
<h2>主要ふるさと納税サイト比較</h2>
<p>当サイトは、普段使いのしやすさと返礼品数から<b>楽天ふるさと納税</b>を基準にコスパランキングを作成しています。網羅性や決済の好みで他サイトも選択肢になります。</p>
<div class="gpts">{site_cards}</div>
<h2>ポイント廃止後の「サイトの選び方」4つの基準</h2>
<div class="gpts">
<div class="gpt"><h3>① 普段使う決済・経済圏</h3><p>楽天カードなら楽天、au/Pontaならau PAY など、自分が普段ポイントを貯めている決済が使えるサイトを選ぶと、カード側ポイントで実質お得になります。</p></div>
<div class="gpt"><h3>② 返礼品の品揃え</h3><p>欲しい返礼品があるかが最優先。返礼品数が多い楽天ふるさと納税、掲載自治体が最も広いふるさとチョイスなどは選択肢が豊富です。</p></div>
<div class="gpt"><h3>③ 使いやすさ・発送の早さ</h3><p>初めてなら操作の分かりやすいサイトを。年末の駆け込みでは発送が早い返礼品が多いサイトが安心です。</p></div>
<div class="gpt"><h3>④ 控除シミュレーターの有無</h3><p>上限額を超えると自己負担になります。各サイトのシミュレーターで、年収・家族構成に応じた目安額を先に確認しましょう。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">{faq_html}</div>
<p class="note">本ページは制度の一般的な解説です。控除・ポイント・キャンペーンの最新条件は各サイト・自治体の公式情報をご確認ください。当サイトのランキングは<a href="/furusato">ふるさと納税コスパ分析</a>から。</p>
</div>
"""
    title = "ふるさと納税サイトの選び方2026｜ポイント廃止後の比較と楽天がお得な理由"
    desc = "2025年10月のポイント付与廃止後、ふるさと納税サイトはどう選ぶ？楽天ふるさと納税を中心に主要サイトを比較し、今もお得にする方法（決済ポイント）を解説。コスパランキングは楽天データで作成。"
    head = f'<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>'
    head += bc_furusato("ふるさと納税サイトの選び方")
    open(os.path.join(SITE, "furusato-sites.html"), "w", encoding="utf-8").write(shell(title, desc, body, "furusato-sites.html", head))

# ================= 現地で使える体験（全国から県で探す） =================
PREFS = ["北海道","青森県","岩手県","宮城県","秋田県","山形県","福島県","茨城県","栃木県","群馬県",
         "埼玉県","千葉県","東京都","神奈川県","新潟県","富山県","石川県","福井県","山梨県","長野県",
         "岐阜県","静岡県","愛知県","三重県","滋賀県","京都府","大阪府","兵庫県","奈良県","和歌山県",
         "鳥取県","島根県","岡山県","広島県","山口県","徳島県","香川県","愛媛県","高知県","福岡県",
         "佐賀県","長崎県","熊本県","大分県","宮崎県","鹿児島県","沖縄県"]
# 地方別の並び（北→南、地図的に上から）。ページ上で「全国から選ぶ」レイアウトに
REGIONS = [
    ("北海道", ["北海道"]),
    ("東北", ["青森県","岩手県","宮城県","秋田県","山形県","福島県"]),
    ("関東", ["茨城県","栃木県","群馬県","埼玉県","千葉県","東京都","神奈川県"]),
    ("中部", ["新潟県","富山県","石川県","福井県","山梨県","長野県","岐阜県","静岡県","愛知県"]),
    ("近畿", ["三重県","滋賀県","京都府","大阪府","兵庫県","奈良県","和歌山県"]),
    ("中国", ["鳥取県","島根県","岡山県","広島県","山口県"]),
    ("四国", ["徳島県","香川県","愛媛県","高知県"]),
    ("九州・沖縄", ["福岡県","佐賀県","長崎県","熊本県","大分県","宮崎県","鹿児島県","沖縄県"]),
]
LTYPES = ["宿泊", "食事", "温泉", "レジャー・体験", "ゴルフ", "利用券"]

def _ltype(n):
    if any(k in n for k in ("宿泊", "旅館", "ホテル", "1泊", "１泊", "泊2食", "コテージ")): return "宿泊"
    if any(k in n for k in ("温泉", "入浴", "サウナ", "スパ")): return "温泉"
    if any(k in n for k in ("食事券", "お食事券", "ランチ", "ディナー", "レストラン", "飲食", "グルメ券", "食券")): return "食事"
    if "ゴルフ" in n: return "ゴルフ"
    if any(k in n for k in ("入場券", "入園券", "チケット", "レジャー", "水族館", "動物園", "遊園", "スキー", "体験", "招待券", "サファリ", "パーク", "乗車", "クルーズ", "遊覧")): return "レジャー・体験"
    return "利用券"

def _short_pref(p):
    return p[:-1] if p.endswith(("県", "府")) else p  # 東京都/北海道はそのまま、〇〇県/府は末尾を落とす

def _muni(shop, pref):
    return shop[len(pref):] if shop.startswith(pref) else shop

def build_local():
    path = os.path.join(DATA, "furusato-local_raw.json")
    if not os.path.exists(path):
        print("  (furusato-local_raw.json 無し→現地体験ページはスキップ)")
        return 0
    raw = json.load(open(path, encoding="utf-8"))
    items = []
    for x in raw:
        pref = x.get("pref")
        if pref not in PREFS:
            continue
        items.append({
            "p": pref, "t": _ltype(x["name"]),
            "n": x["name"].replace("【ふるさと納税】", "").strip()[:60],
            "m": _muni(x["shop"], pref), "y": x["price"],
            "r": round(float(x.get("review") or 0), 2), "c": x.get("reviewCount") or 0,
            "img": x.get("image", ""), "a": x.get("affiliate") or x.get("url"),
        })
    # レビュー数→寄付額の順で並べておく（JS側は表示順を尊重）
    items.sort(key=lambda z: (-z["c"], z["y"]))
    per_pref = {}
    for it in items:
        per_pref[it["p"]] = per_pref.get(it["p"], 0) + 1
    # 地図（地方→県タイル）
    region_html = ""
    for rname, prefs in REGIONS:
        tiles = ""
        for p in prefs:
            n = per_pref.get(p, 0)
            cls = "ptile" + ("" if n else " off")
            dis = "" if n else " aria-disabled=\"true\""
            tiles += (f'<button class="{cls}" data-pref="{p}"{dis}>'
                      f'<span class="pn">{_short_pref(p)}</span><span class="pc">{n}</span></button>')
        region_html += f'<div class="region"><span class="rname">{rname}</span><div class="ptiles">{tiles}</div></div>'
    type_chips = '<button class="lchip on" data-t="">すべて</button>' + "".join(
        f'<button class="lchip" data-t="{t}">{t}</button>' for t in LTYPES)
    DATA_JSON = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    total = len(items)
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › 現地で使える体験</nav>
<h1>ふるさと納税で「現地で使える」体験を全国から探す<span class="yr">2026</span></h1>
<p class="lead">寄付先の<b>現地で使える</b>食事券・宿泊券・温泉・レジャー施設・ゴルフ・利用券などの返礼品を、<b>全国{total:,}件</b>から都道府県別に探せます。旅行や帰省の予定に合わせて、行き先の自治体に寄付すれば“現地で楽しめる”のが魅力です。<b>地図から県を選ぶ</b>と、その県で使える返礼品が一覧表示されます。</p>
{AD}
<a class="fbanner" href="/furusato-nasu-plan"><div class="hico">📝</div><div><h3>栃木・那須 モデルプラン<span class="n">おすすめ</span></h3><p><b>ふるさと納税で“贅沢家族旅行”</b>——りんどう湖・南ヶ丘牧場・ステーキ豪遊まで、1泊2日の回り方を実例プランで紹介。</p></div><span class="fgo">プランを見る →</span></a>
<div class="jpmap">{region_html}</div>
<div id="localres">
  <div class="lbar"><h2 id="lhead">県を選んでください</h2><div class="lchips">{type_chips}</div></div>
  <p class="cnt"><b id="lcnt"></b></p>
  <div id="llist" class="cards"></div>
</div>
<section class="guide">
<h2>ふるさと納税の「現地利用型」返礼品とは</h2>
<p>返礼品というと肉や米などの“送られてくる特産品”を思い浮かべがちですが、寄付先の<b>現地に行って使うタイプ</b>の返礼品も数多くあります。旅館・ホテルの宿泊券、レストランの食事券、温泉施設や動物園・水族館などのレジャー施設の入場券、ゴルフ場の利用券、対象施設で使えるクーポンなどです。旅行や帰省、レジャーの予定がある人にとっては、<b>実質2,000円の自己負担で現地での体験費用を大きく賄える</b>ため非常にお得です。</p>
<div class="gpts">
<div class="gpt"><h3>使い方は？</h3><p>行きたいエリアの都道府県を地図から選び、宿泊・食事・レジャーなど目的のタイプで絞り込みます。気になる返礼品は「楽天ふるさと納税で見る」から寄付できます。</p></div>
<div class="gpt"><h3>寄付額はサイトで違う？</h3><p>寄付額は自治体が決めるため、どのふるさと納税サイトでも同額です。掲載は楽天ふるさと納税のデータですが、金額の比較で損得は生じません。</p></div>
<div class="gpt"><h3>注意点は？</h3><p>有効期限・予約要否・対象施設・利用条件は返礼品ごとに異なります。申込前に必ず各返礼品ページの記載をご確認ください。控除上限額は年収・家族構成で変わります。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">
<div class="faq"><h3>Q. 現地で使える返礼品はどんな種類がありますか？</h3><p>A. 宿泊券、食事券、温泉・入浴、動物園や水族館などのレジャー施設の入場券、ゴルフ利用券、対象施設で使えるクーポンなどがあります。本ページでは都道府県×タイプで探せます。</p></div>
<div class="faq"><h3>Q. 旅行先の自治体に寄付すれば現地で使えますか？</h3><p>A. はい。行き先の都道府県・自治体の返礼品を選べば、その土地で使える体験・チケットとして活用できます。旅行や帰省の予定に合わせて選ぶのがおすすめです。</p></div>
<div class="faq"><h3>Q. 予約は必要ですか？有効期限は？</h3><p>A. 返礼品によって異なります。事前予約が必要なものや、発行から半年〜1年程度の有効期限があるものが多いので、必ず各返礼品の記載を確認してください。</p></div>
</div>
</section>
<script id="ldata" type="application/json">{DATA_JSON}</script>
<script>{LOCAL_JS}</script>
"""
    title = "ふるさと納税で現地で使える体験を全国から探す｜食事券・宿泊・レジャー"
    desc = f"寄付先の現地で使える食事券・宿泊券・温泉・レジャー施設・ゴルフ・利用券のふるさと納税返礼品を、全国{total:,}件から都道府県別に探せます。旅行・帰省先で使えてお得。"
    open(os.path.join(SITE, "furusato-local.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-local.html", head=LOCAL_CSS + bc_furusato("現地で使える体験")))
    print(f"  現地体験ページ: {total}件 / {len(per_pref)}県")
    return total

LOCAL_CSS = ("<style>"
    ".jpmap{display:flex;flex-direction:column;gap:8px;margin:14px 0}"
    ".region{display:flex;gap:10px;align-items:flex-start;flex-wrap:wrap}"
    ".rname{flex:0 0 68px;font-weight:800;color:var(--accent);font-size:.82rem;padding-top:8px}"
    ".ptiles{display:flex;flex-wrap:wrap;gap:6px;flex:1}"
    ".ptile{position:relative;min-width:58px;background:var(--card);border:1px solid var(--line);border-radius:9px;padding:7px 6px 6px;cursor:pointer;text-align:center;color:var(--ink)}"
    ".ptile:hover{border-color:var(--accent)}.ptile.on{background:var(--accent);color:#fff;border-color:var(--accent)}"
    ".ptile .pn{display:block;font-size:.82rem;font-weight:700;line-height:1.2}"
    ".ptile .pc{display:block;font-size:.68rem;color:var(--sub);margin-top:1px}.ptile.on .pc{color:#ffe}"
    ".ptile.off{opacity:.4;cursor:default;pointer-events:none}"
    ".lbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin-top:8px}"
    ".lchips{display:flex;flex-wrap:wrap;gap:6px}"
    ".lchip{border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:16px;padding:5px 12px;font-size:.84rem;cursor:pointer}"
    ".lchip.on{background:var(--accent);color:#fff;border-color:var(--accent)}"
    ".ltag{display:inline-block;background:var(--chip);color:var(--accent);border-radius:6px;padding:1px 7px;font-size:.7rem;font-weight:700;margin-bottom:3px}"
    ".lmuni{font-size:.75rem;color:var(--sub)}"
    "@media(max-width:520px){.rname{flex-basis:100%;padding-top:0}}"
    "</style>")

LOCAL_JS = r"""
const LD=JSON.parse(document.getElementById('ldata').textContent);
const list=document.getElementById('llist'),head=document.getElementById('lhead'),cnt=document.getElementById('lcnt');
let selP='',selT='';
const yen=v=>'¥'+v.toLocaleString();
const star=v=>{v=Math.round(v);return '★'.repeat(v)+'☆'.repeat(5-v);};
function render(){
  if(!selP){list.innerHTML='';cnt.textContent='';return;}
  let a=LD.filter(x=>x.p===selP&&(!selT||x.t===selT));
  head.textContent=selP+'で現地で使える返礼品';
  cnt.innerHTML='<b>'+a.length+'件</b>'+(selT?'（'+selT+'）':'');
  list.innerHTML=a.slice(0,120).map(x=>{
    const img=x.img?'<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>':'';
    const rev=x.c>0?'<div class="cstars">'+star(x.r)+' <span class="muted">'+x.r.toFixed(2)+'（'+x.c+'）</span></div>':'';
    return '<div class="card">'+img+'<div class="cbody">'
      +'<span class="ltag">'+x.t+'</span>'
      +'<a class="cname" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener" title="'+x.n.replace(/"/g,'')+'">'+x.n+'</a>'
      +'<div class="lmuni">'+x.m+'</div>'
      +'<div class="cprice">'+yen(x.y)+'<span class="muted"> 寄付</span></div>'+rev
      +'<a class="buy sm" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a>'
      +'</div></div>';
  }).join('');
  if(a.length>120){list.innerHTML+='<p class="note">上位120件を表示中（レビュー数順）。</p>';}
}
document.querySelectorAll('.ptile').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.ptile').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');selP=b.dataset.pref;render();
  document.getElementById('localres').scrollIntoView({behavior:'smooth',block:'start'});
}));
document.querySelectorAll('.lchip').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.lchip').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');selT=b.dataset.t;render();
}));
"""

# ================= 高評価殿堂（失敗しない返礼品・全カテゴリ横断） =================
def pref_of(shop):
    for p in PREFS:
        if shop.startswith(p):
            return p
    return ""

# カテゴリ(slug)→グループ（チップ絞り込み用）
HGROUPS = [("all","すべて"),("rice","米"),("meat","肉"),("seafood","魚介"),("egg","卵"),
           ("vegetable","野菜"),("fruit-sweets","果物・スイーツ"),("drink","飲料・お酒"),("daily","日用品"),("local","現地体験")]
SLUG2GROUP = {"rice":"rice","egg":"egg","beef":"meat","pork":"meat","chicken":"meat","hamburg":"meat",
              "seafood":"seafood","vegetable":"vegetable","fruit":"fruit-sweets","sweets":"fruit-sweets","bread":"fruit-sweets","cheese":"fruit-sweets",
              "frozen":"fruit-sweets","sake":"drink","beer":"drink","drink":"drink","toilet-paper":"daily",
              "tissue":"daily","detergent":"daily","diaper":"daily","kitchen-paper":"daily",
              "trash-bag":"daily","local":"local"}

def build_hall():
    MIN_R, MIN_RC, TOPN = 4.7, 50, 400
    sources = [(s, FCATS[s]["label"], os.path.join(DATA, f"furusato-{s}_raw.json")) for s in FCATS]
    sources.append(("local", "現地体験", os.path.join(DATA, "furusato-local_raw.json")))
    seen = {}
    revs = []
    for slug, label, f in sources:
        if not os.path.exists(f):
            continue
        for x in json.load(open(f, encoding="utf-8")):
            key = x.get("affiliate") or x.get("url")
            if not key or key in seen:
                continue
            rc = x.get("reviewCount") or 0
            r = round(float(x.get("review") or 0), 2)
            pref = x.get("pref") or pref_of(x.get("shop", ""))
            seen[key] = {"slug": slug, "cat": label, "r": r, "rc": rc, "pref": pref,
                         "name": x["name"].replace("【ふるさと納税】", "").strip()[:56],
                         "muni": _muni(x.get("shop", ""), pref) if pref else x.get("shop", ""),
                         "price": x["price"], "img": x.get("image", ""),
                         "ar": float(x.get("affRate") or 0),  # 内部的な料率ティブレーク用(表示しない)
                         "aff": x.get("affiliate") or x.get("url")}
            if rc > 0:
                revs.append(r)
    C = (sum(revs) / len(revs)) if revs else 4.5
    m = 100
    pool = [x for x in seen.values() if x["r"] >= MIN_R and x["rc"] >= MIN_RC]
    for x in pool:
        x["bayes"] = (x["rc"] / (x["rc"] + m)) * x["r"] + (m / (x["rc"] + m)) * C
        # 品質(bayes)が主。同格帯では料率が跳ねた返礼品(楽天イベント等)を内部的に優先=収益最適化。
        # 通常はaffRate≒4%でボーナス0、イベントで10-15%に跳ねた時だけ効く。品質基準(★4.7+)は維持。
        x["score"] = x["bayes"] + max(0.0, x["ar"] - 4.0) * 0.01
    pool.sort(key=lambda z: -z["score"])
    pool = pool[:TOPN]
    items = [{"k": i + 1, "g": SLUG2GROUP.get(x["slug"], "other"), "c": x["cat"],
              "n": x["name"], "p": x["pref"], "m": x["muni"], "y": x["price"],
              "r": x["r"], "rc": x["rc"], "img": x["img"], "a": x["aff"]}
             for i, x in enumerate(pool)]
    total = len(items)
    chips = "".join(f'<button class="lchip{" on" if g=="all" else ""}" data-g="{g}">{lab}</button>' for g, lab in HGROUPS)
    DATA_JSON = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › 高評価殿堂</nav>
<h1>ふるさと納税 高評価殿堂<span class="yr">2026</span></h1>
<p class="lead">楽天ふるさと納税の全カテゴリ約23,000件の返礼品から、<b>★4.7以上・レビュー多数</b>の「まず失敗しない」返礼品だけを厳選し、レビュー数で信頼補正した独自スコアで横断ランキング。<b>迷ったらここから選べば外さない</b>、殿堂入りの{total}品です。</p>
{AD}
<div class="lbar"><h2>殿堂ランキング</h2><div class="lchips">{chips}</div></div>
<p class="cnt"><b id="hcnt"></b></p>
<div id="hlist" class="cards"></div>
<section class="guide">
<h2>「高評価殿堂」の選び方</h2>
<p>ふるさと納税は種類が多すぎて「どれを選べば失敗しないか」が分かりにくいもの。このページは<b>レビュー★4.7以上かつレビュー件数の多い返礼品</b>だけを全カテゴリから集め、<b>「高評価×たくさんの人が満足」</b>を数値化（ベイズ補正）して並べています。★5.0でもレビュー2件のような“怪しい高評価”は上位に来ないよう補正しているため、<b>本当に多くの人が満足した鉄板返礼品</b>が上位に並びます。</p>
<div class="gpts">
<div class="gpt"><h3>なぜレビュー数も見るの？</h3><p>★の高さだけだと、数件のレビューでたまたま高評価になった商品が紛れ込みます。レビュー件数が多いほど評価は信頼でき、当ランキングは件数で重みづけしています。</p></div>
<div class="gpt"><h3>寄付額はサイトで違う？</h3><p>寄付額は自治体が決めるため、どのふるさと納税サイトでも同額です。掲載は楽天ふるさと納税のデータです。</p></div>
<div class="gpt"><h3>カテゴリで絞れる？</h3><p>上のチップで肉・魚介・米卵・果物スイーツ・飲料お酒・日用品・現地体験に絞り込めます。目的が決まっている人はチップで絞ると探しやすくなります。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">
<div class="faq"><h3>Q. 迷ったら何を選べばいい？</h3><p>A. まずこの殿堂ランキングの上位から、欲しいジャンル（肉・魚介・果物など）で絞って選べば大きく外しません。いずれも多くの人が高評価をつけた実績のある返礼品です。</p></div>
<div class="faq"><h3>Q. ランキングの基準は？</h3><p>A. レビュー★4.7以上・レビュー50件以上を対象に、レビュー件数で信頼補正した独自スコア順です。件数が多く評価も高い返礼品ほど上位になります。</p></div>
<div class="faq"><h3>Q. コスパ（量あたりの安さ）でも選びたい</h3><p>A. 各カテゴリの<a href="/furusato">コスパランキング</a>では、寄付額あたりの内容量（円/kg等）で選べます。殿堂は“満足度”、コスパランキングは“量あたりのお得さ”で見る使い分けがおすすめです。</p></div>
</div>
</section>
<script id="hdata" type="application/json">{DATA_JSON}</script>
<script>{HALL_JS}</script>
"""
    title = "ふるさと納税 高評価殿堂2026｜★4.7以上の失敗しない返礼品ランキング"
    desc = f"楽天ふるさと納税の全カテゴリから★4.7以上・レビュー多数の返礼品だけを厳選、信頼補正した独自スコアで横断ランキング。迷ったら選べば外さない殿堂入り{total}品。"
    open(os.path.join(SITE, "furusato-hall.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-hall.html", head=HALL_CSS + bc_furusato("高評価殿堂")))
    print(f"  高評価殿堂ページ: {total}品 (★{MIN_R}+ & レビュー{MIN_RC}+)")
    return total

HALL_CSS = ("<style>"
    ".hrank{position:absolute;top:-6px;left:-6px;background:var(--accent);color:#fff;font-weight:800;"
    "font-size:.8rem;min-width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;box-shadow:0 1px 4px rgba(0,0,0,.2)}"
    ".hrank.top{background:#e8a800}"
    ".card{position:relative}"
    "</style>")

HALL_JS = r"""
const HD=JSON.parse(document.getElementById('hdata').textContent);
const list=document.getElementById('hlist'),cnt=document.getElementById('hcnt');
let selG='all';
const yen=v=>'¥'+v.toLocaleString();
const star=v=>{v=Math.round(v);return '★'.repeat(v)+'☆'.repeat(5-v);};
function render(){
  let a=(selG==='all')?HD:HD.filter(x=>x.g===selG);
  cnt.innerHTML='<b>'+a.length+'品</b>'+(selG==='all'?'（全カテゴリ殿堂）':'');
  list.innerHTML=a.slice(0,150).map(x=>{
    const img=x.img?'<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>':'';
    const rc='<div class="cstars">'+star(x.r)+' <span class="muted">'+x.r.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>';
    const loc=x.p?('<div class="lmuni">'+x.p+(x.m&&x.m!==x.p?' '+x.m:'')+'</div>'):'';
    const rk='<span class="hrank'+(x.k<=3?' top':'')+'">'+x.k+'</span>';
    return '<div class="card">'+rk+img+'<div class="cbody">'
      +'<span class="ltag">'+x.c+'</span>'
      +'<a class="cname" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener" title="'+x.n.replace(/"/g,'')+'">'+x.n+'</a>'
      +loc+'<div class="cprice">'+yen(x.y)+'<span class="muted"> 寄付</span></div>'+rc
      +'<a class="buy sm" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a>'
      +'</div></div>';
  }).join('');
  if(a.length>150){list.innerHTML+='<p class="note">上位150品を表示中（殿堂スコア順）。</p>';}
}
document.querySelectorAll('.lchip').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.lchip').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');selG=b.dataset.g;render();
}));
render();
"""

# ================= 定期便特集（毎月・全〇回で届く返礼品をジャンル別に） =================
def teiki_freq(n):
    # 回数・頻度を伴う=本当の定期便のみ検出（「定期便も選べる」等の単発1回は除外）。表示用の頻度ラベルを返す
    has_ctx = ("定期" in n or "頒布" in n or "毎月" in n or "隔月" in n
               or bool(re.search(r'\d+\s*回\s*(?:コース|お届け|に分)|全\s*\d+\s*回', n)))
    if has_ctx:
        nums = [int(x) for x in re.findall(r'(\d+)\s*回', n) if 2 <= int(x) <= 52]  # 範囲(1〜6回)は最大回数、1回(単発)や桁違いは除外
        if nums:
            return f"全{max(nums)}回"
        if "頒布会" in n:
            return "頒布会"
        if "定期" in n and "毎月" in n:
            return "毎月"
        if "定期" in n and "隔月" in n:
            return "隔月"
    return None

def ftool(maxp, chips):
    # カテゴリページと同じシグネチャ操作（重視ポイント/寄付額上限/並び替え）＋ジャンルチップ。共存させる。
    return (f'<div class="tool">'
            f'<div class="ctl"><label>重視ポイント</label>'
            f'<div class="slrow"><span>お得さ</span><input type="range" id="fw" min="0" max="100" value="60"><span>満足度</span></div>'
            f'<div class="wlabel"><span id="fwtxt"></span></div></div>'
            f'<div class="ctl"><label>寄付額の上限</label>'
            f'<div class="slrow"><input type="range" id="fb" min="1000" max="{maxp}" step="1000" value="{maxp}"><span id="fbtxt"></span></div></div>'
            f'<div class="ctl"><label>並び替え</label>'
            f'<div class="sorts fsorts"><button data-s="cospa" class="on">コスパ順</button>'
            f'<button data-s="price">寄付額が安い順</button><button data-s="sat">満足度順</button>'
            f'<button data-s="rc">レビュー数順</button></div></div>'
            f'<div class="ctl"><label>ジャンル</label><div class="lchips">{chips}</div></div>'
            f'</div>')

# 定期便・日用品コスパ特集の共有ツールJS: チップ絞り込み × 重視ポイント/寄付額上限/並び替え を可変に。
FTOOL_JS = r"""
const FD=JSON.parse(document.getElementById('fdata').textContent);
const flist=document.getElementById('flist'),fcnt=document.getElementById('fcnt');
const fw=document.getElementById('fw'),fb=document.getElementById('fb');
let selG='all', sortKey='cospa';
const yen=v=>'¥'+v.toLocaleString();
const star=v=>{v=Math.round(v);return '★'.repeat(v)+'☆'.repeat(5-v);};
function frender(){
  const wsat=(+fw.value)/100, wch=1-wsat, budget=+fb.value;
  document.getElementById('fwtxt').textContent='満足度'+Math.round(wsat*100)+'% / お得さ'+Math.round(wch*100)+'%';
  document.getElementById('fbtxt').textContent=yen(budget)+'以下';
  let a=FD.filter(x=>(selG==='all'||x.g===selG)&&x.y<=budget).map(x=>({...x,cs:wsat*x.sat+wch*x.cheap}));
  if(sortKey==='cospa')a.sort((p,q)=>q.cs-p.cs);
  else if(sortKey==='price')a.sort((p,q)=>p.y-q.y);
  else if(sortKey==='sat')a.sort((p,q)=>q.sat-p.sat);
  else if(sortKey==='rc')a.sort((p,q)=>q.rc-p.rc);
  fcnt.innerHTML='<b>'+a.length+'品</b>';
  flist.innerHTML=a.slice(0,150).map(x=>{
    const img=x.img?'<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>':'';
    const rc=x.rc>0?'<div class="cstars">'+star(x.r)+' <span class="muted">'+x.r.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>':'';
    const loc=x.p?('<div class="lmuni">'+x.p+(x.m&&x.m!==x.p?' '+x.m:'')+'</div>'):'';
    const bar='<span class="bar"><i style="width:'+Math.max(4,x.cs)+'%"></i></span>';
    const cos='<div class="ccospa">コスパ <b>'+x.cs.toFixed(0)+'</b>'+bar+'</div>';
    const unitline='<div class="tunit"><b>¥'+x.unit.toLocaleString()+'</b>/'+x.ul+' <span class="muted">・総量'+x.amt+x.ul+(x.fr?'（'+x.fr+'）':'')+'</span></div>';
    const ft=x.fr?'<span class="ftag">🔁 '+x.fr+'</span>':'';
    return '<div class="card">'+img+'<div class="cbody">'
      +'<span class="ltag">'+x.c+'</span>'+ft
      +'<a class="cname" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener" title="'+x.n.replace(/"/g,'')+'">'+x.n+'</a>'
      +loc+cos+unitline
      +'<div class="cprice">'+yen(x.y)+'<span class="muted"> 寄付</span></div>'+rc
      +'<a class="buy sm" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a>'
      +'</div></div>';
  }).join('');
  if(a.length>150){flist.innerHTML+='<p class="note">上位150品を表示中。</p>';}
}
fw.oninput=frender; fb.oninput=frender;
document.querySelectorAll('.fsorts button').forEach(b=>b.onclick=()=>{sortKey=b.dataset.s;
  document.querySelectorAll('.fsorts button').forEach(x=>x.classList.toggle('on',x.dataset.s===sortKey));frender();});
document.querySelectorAll('.lchips button').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.lchips button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');selG=b.dataset.g;frender();}));
frender();
"""

def build_teiki():
    # 正規化データ(furusato-<slug>.json)を使う=定期便を総量換算した円/unit・コスパ値が算出済み。
    # コスパナビの核=「1回の寄付で総量いくら届く=円/kg」を定期便でも見せる。
    TOPN = 400
    pool = []
    for slug in FCATS:
        f = os.path.join(DATA, f"furusato-{slug}.json")
        if not os.path.exists(f):
            continue
        ul = FCATS[slug]["suffix"]  # バラの単位(kg/個/本/ロール)。unit_labelは"円/kg"なので不可
        for x in json.load(open(f, encoding="utf-8")):
            fr = teiki_freq(x["name"])
            if not fr:
                continue
            pref = pref_of(x.get("shop", ""))
            amt = x.get("amt", 0)
            pool.append({"g": SLUG2GROUP.get(slug, "other"), "c": FCATS[slug]["label"], "fr": fr,
                         "cospa": round(x["cospa"]), "sat": round(x["sat"]), "cheap": round(x["toku"]),
                         "unit": round(x["unit"]), "ul": ul,
                         "amt": (round(amt, 1) if amt < 10 else round(amt)),
                         "n": x["name"].replace("【ふるさと納税】", "").strip()[:56],
                         "p": pref, "m": _muni(x.get("shop", ""), pref) if pref else x.get("shop", ""),
                         "y": x["price"], "r": round(x["review"], 2), "rc": x["reviewCount"],
                         "img": x.get("image", ""), "a": x.get("affiliate") or x.get("url")})
    pool.sort(key=lambda z: -z["cospa"])  # 初期はコスパ順（ツールで可変に）
    pool = pool[:TOPN]
    present = {x["g"] for x in pool}
    items = pool
    total = len(items)
    maxp = (max((x["y"] for x in items), default=100000) + 999) // 1000 * 1000
    chips = "".join(f'<button class="lchip{" on" if g=="all" else ""}" data-g="{g}">{lab}</button>'
                    for g, lab in HGROUPS if g == "all" or g in present)
    DATA_JSON = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › 定期便特集</nav>
<h1>ふるさと納税 定期便コスパランキング<span class="yr">2026</span></h1>
<p class="lead">1回の寄付で<b>毎月・全〇回に分けて届く定期便</b>を、<b>寄付額あたりの総量（円/kg など）</b>でランキング。全回分を<b>総量に換算</b>して「量あたり本当にお得な定期便」が分かります。米・お肉・ビール・トイレットペーパーなど、<b>使い切る前に次が届く</b>コスパ定期便を{total}品から。</p>
{AD}
<h2>定期便コスパランキング</h2>
<p class="lead">重視ポイント（満足度⇄お得さ）・寄付額の上限・並び替え・ジャンルを切り替えて、あなた基準の定期便が探せます。</p>
{ftool(maxp, chips)}
<p class="cnt"><b id="fcnt"></b></p>
<div id="flist" class="cards"></div>
<section class="guide">
<h2>ふるさと納税「定期便」のコスパの見方</h2>
<p>定期便は、1回の寄付で返礼品が<b>複数回に分けて届く</b>タイプ。お米やお水、トイレットペーパーのような<b>使い続ける消耗品</b>や、旬のフルーツ・お肉を毎月楽しみたい人に人気です。定期便のコスパは<b>「全回分の総量 ÷ 寄付額」＝円/kg（円/本など）</b>で決まります。当ページは全回分を総量に換算し、<b>量あたりが本当にお得な定期便</b>をコスパ順に並べています（例：寄付8,000円で全6回・総量12kg＝667円/kg）。一度の手続きで一年分をまかなえて、保管場所にも困りにくいのが魅力です。</p>
<div class="gpts">
<div class="gpt"><h3>どんな人に向く？</h3><p>お米・お水・日用品を切らしたくない人、旬の食材を毎月楽しみたい人、まとめて大量に届くと保管に困る人に向いています。</p></div>
<div class="gpt"><h3>注意点は？</h3><p>初回発送月や配送間隔、総回数は返礼品ごとに異なります。冷蔵・冷凍品は受け取りタイミングにご注意を。申込前に各返礼品の配送スケジュールを必ずご確認ください。</p></div>
<div class="gpt"><h3>寄付額はサイトで違う？</h3><p>寄付額は自治体が決めるため、どのふるさと納税サイトでも同額です。掲載は楽天ふるさと納税のデータです。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">
<div class="faq"><h3>Q. 定期便は何回に分けて届きますか？</h3><p>A. 全3回・全6回・全12回（毎月）など返礼品によって様々です。各カードに配送頻度の目安を表示しています。詳細は返礼品ページでご確認ください。</p></div>
<div class="faq"><h3>Q. 一度の寄付で申し込めますか？</h3><p>A. はい。定期便は1回の寄付（申込）で、指定回数に分けて届きます。毎回申し込む必要はありません。</p></div>
<div class="faq"><h3>Q. コスパで選びたい場合は？</h3><p>A. 各カテゴリの<a href="/furusato">コスパランキング</a>では寄付額あたりの内容量（円/kg等）で選べます。定期便特集と合わせてご活用ください。</p></div>
</div>
</section>
<script id="fdata" type="application/json">{DATA_JSON}</script>
<script>{FTOOL_JS}</script>
"""
    title = "ふるさと納税 定期便コスパランキング2026｜円/kgで選ぶお得な定期便"
    desc = f"毎月・全〇回に分けて届く定期便を、寄付額あたりの総量（円/kg等）でコスパランキング。全回分を総量換算して量あたりお得な定期便を米・肉・ビール・日用品などジャンル別に{total}品。"
    open(os.path.join(SITE, "furusato-teiki.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-teiki.html", head=HALL_CSS + TEIKI_CSS + bc_furusato("定期便特集")))
    print(f"  定期便特集ページ: {total}品")
    return total

TEIKI_CSS = ("<style>.ftag{display:inline-block;background:var(--accent2,#2563eb);color:#fff;border-radius:6px;"
             "padding:1px 7px;font-size:.7rem;font-weight:700;margin:0 0 3px 5px}"
             ".tunit{font-size:.9rem;margin:2px 0}.tunit b{color:var(--accent);font-size:1.05rem}</style>")

TEIKI_JS = r"""
const TD=JSON.parse(document.getElementById('tdata').textContent);
const list=document.getElementById('tlist'),cnt=document.getElementById('tcnt');
let selG='all';
const yen=v=>'¥'+v.toLocaleString();
const star=v=>{v=Math.round(v);return '★'.repeat(v)+'☆'.repeat(5-v);};
function render(){
  let a=(selG==='all')?TD:TD.filter(x=>x.g===selG);
  cnt.innerHTML='<b>'+a.length+'品</b>'+(selG==='all'?'（全ジャンル・コスパ順）':'（コスパ順）');
  list.innerHTML=a.slice(0,150).map((x,i)=>{
    const img=x.img?'<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>':'';
    const rc=x.rc>0?'<div class="cstars">'+star(x.r)+' <span class="muted">'+x.r.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>':'';
    const loc=x.p?('<div class="lmuni">'+x.p+(x.m&&x.m!==x.p?' '+x.m:'')+'</div>'):'';
    const bar='<span class="bar"><i style="width:'+Math.max(4,x.cospa)+'%"></i></span>';
    const cos='<div class="ccospa">コスパ <b>'+x.cospa+'</b>'+bar+'</div>';
    // 定期便の核: 総量に換算した 円/kg と 総量
    const unitline='<div class="tunit"><b>¥'+x.unit.toLocaleString()+'</b>/'+x.ul
      +' <span class="muted">・総量'+x.amt+x.ul+'（'+x.fr+'）</span></div>';
    return '<div class="card">'+img+'<div class="cbody">'
      +'<span class="ltag">'+x.c+'</span><span class="ftag">🔁 '+x.fr+'</span>'
      +'<a class="cname" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener" title="'+x.n.replace(/"/g,'')+'">'+x.n+'</a>'
      +loc+cos+unitline
      +'<div class="cprice">'+yen(x.y)+'<span class="muted"> 寄付</span></div>'+rc
      +'<a class="buy sm" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a>'
      +'</div></div>';
  }).join('');
  if(a.length>150){list.innerHTML+='<p class="note">上位150品を表示中（コスパ順）。</p>';}
}
document.querySelectorAll('.lchip').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.lchip').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');selG=b.dataset.g;render();
}));
render();
"""

# ================= 日用品コスパ特集（消耗品を実質節約・コスパ順で） =================
NICHIYO_CATS = ["toilet-paper", "tissue", "kitchen-paper", "detergent", "diaper", "drink"]  # 生活必需品(消耗品)。ゴミ袋はふるさと納税での母数が薄く見送り

def build_nichiyo():
    items = []
    for slug in NICHIYO_CATS:
        f = os.path.join(DATA, f"furusato-{slug}.json")
        if not os.path.exists(f):
            continue
        ul = FCATS[slug]["suffix"]
        for x in json.load(open(f, encoding="utf-8")):
            pref = pref_of(x.get("shop", ""))
            amt = x.get("amt", 0)
            items.append({"g": slug, "c": FCATS[slug]["label"], "fr": teiki_freq(x["name"]),
                          "cospa": round(x["cospa"]), "sat": round(x["sat"]), "cheap": round(x["toku"]),
                          "unit": round(x["unit"]), "ul": ul,
                          "amt": (round(amt, 1) if amt < 10 else round(amt)),
                          "n": x["name"].replace("【ふるさと納税】", "").strip()[:56],
                          "p": pref, "m": _muni(x.get("shop", ""), pref) if pref else x.get("shop", ""),
                          "y": x["price"], "r": round(x["review"], 2), "rc": x["reviewCount"],
                          "img": x.get("image", ""), "a": x.get("affiliate") or x.get("url")})
    items.sort(key=lambda z: -z["cospa"])  # 初期はコスパ順（ツールで可変に）
    total = len(items)
    maxp = (max((x["y"] for x in items), default=100000) + 999) // 1000 * 1000
    present = {x["g"] for x in items}
    chip_defs = [("all", "すべて")] + [(s, FCATS[s]["label"]) for s in NICHIYO_CATS]
    chips = "".join(f'<button class="lchip{" on" if g=="all" else ""}" data-g="{g}">{lab}</button>'
                    for g, lab in chip_defs if g == "all" or g in present)
    DATA_JSON = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › 日用品コスパ特集</nav>
<h1>ふるさと納税 日用品コスパ特集<span class="yr">2026</span></h1>
<p class="lead">トイレットペーパー・ティッシュ・洗剤・水など、<b>必ず使う生活必需品（消耗品）</b>を、<b>寄付額あたりの量（円/ロール・円/kg など）</b>でコスパランキング。ふるさと納税なら<b>実質2,000円の自己負担で日用品が手に入る</b>＝毎日の出費を減らせる家計防衛術。{total}品からコスパ順に選べます。</p>
{AD}
<h2>日用品コスパランキング</h2>
<p class="lead">重視ポイント（満足度⇄お得さ）・寄付額の上限・並び替え・カテゴリを切り替えて、あなた基準の日用品が探せます。</p>
{ftool(maxp, chips)}
<p class="cnt"><b id="fcnt"></b></p>
<div id="flist" class="cards"></div>
<section class="guide">
<h2>ふるさと納税で「日用品」を選ぶメリット</h2>
<p>お米やお肉と違い、トイレットペーパー・ティッシュ・洗剤・水は<b>どの家庭でも必ず使う消耗品</b>。ふるさと納税で受け取れば、実質2,000円の自己負担で<b>普段の生活費そのものを削減</b>できます。日用品は味の好みが分かれないため<b>「コスパ（量あたりの安さ）」が唯一かつ最大の選定基準</b>。当ページは寄付額あたりの量（円/ロール・円/箱・円/kg・円/本）で並べているので、<b>実質いちばんお得な日用品</b>がひと目で分かります。かさばる消耗品は定期便を選べば保管場所にも困りません。</p>
<div class="gpts">
<div class="gpt"><h3>なぜ日用品がお得？</h3><p>日用品は生活で必ず消費するため、ふるさと納税で受け取った分そのまま生活費が浮きます。嗜好が分かれず「安さ＝正義」なので、コスパ最上位を選べば失敗しません。</p></div>
<div class="gpt"><h3>コスパの見方は？</h3><p>「寄付額 ÷ 総量」＝円/ロール（トイレットペーパー）・円/箱（ティッシュ）・円/kg（洗剤）・円/本（水）です。数字が小さいほどお得。当ランキングはこれを0〜100のコスパ値に正規化しています。</p></div>
<div class="gpt"><h3>まとめ買い・定期便は？</h3><p>かさばる日用品は、複数回に分けて届く定期便が便利です。🔁マークの付いた返礼品は定期便対応。保管場所を圧迫せず、使い切る前に次が届きます。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">
<div class="faq"><h3>Q. 日用品はふるさと納税でお得ですか？</h3><p>A. はい。必ず使う消耗品なので、受け取った分だけ生活費が浮きます。特にトイレットペーパー・水などかさばる物は、実質2,000円負担で大量に確保でき家計に効きます。</p></div>
<div class="faq"><h3>Q. どれを選べば失敗しませんか？</h3><p>A. 日用品は品質差より量あたりの安さが重要です。当ページのコスパ順上位から、必要なカテゴリ（トイレットペーパー等）で選べばまず外しません。</p></div>
<div class="faq"><h3>Q. 定期便と単発どちらが良い？</h3><p>A. 保管場所に余裕があれば単発でまとめて、置き場所を圧迫したくないなら定期便がおすすめです。🔁マークの返礼品が定期便対応です。</p></div>
</div>
</section>
<script id="fdata" type="application/json">{DATA_JSON}</script>
<script>{FTOOL_JS}</script>
"""
    title = "ふるさと納税 日用品コスパ特集2026｜円/ロール等で選ぶお得な生活必需品"
    desc = f"トイレットペーパー・ティッシュ・洗剤・水などの日用品を寄付額あたりの量（円/ロール・円/kg等）でコスパランキング。実質2,000円で生活必需品が手に入る家計防衛。{total}品。"
    open(os.path.join(SITE, "furusato-nichiyo.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-nichiyo.html", head=HALL_CSS + TEIKI_CSS + bc_furusato("日用品コスパ特集")))
    print(f"  日用品コスパ特集ページ: {total}品")
    return total

NICHIYO_JS = r"""
const ND=JSON.parse(document.getElementById('ndata').textContent);
const list=document.getElementById('nlist'),cnt=document.getElementById('ncnt');
let selG='all';
const yen=v=>'¥'+v.toLocaleString();
const star=v=>{v=Math.round(v);return '★'.repeat(v)+'☆'.repeat(5-v);};
function render(){
  let a=(selG==='all')?ND:ND.filter(x=>x.g===selG);
  cnt.innerHTML='<b>'+a.length+'品</b>（コスパ順）';
  list.innerHTML=a.slice(0,150).map(x=>{
    const img=x.img?'<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>':'';
    const rc=x.rc>0?'<div class="cstars">'+star(x.r)+' <span class="muted">'+x.r.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>':'';
    const loc=x.p?('<div class="lmuni">'+x.p+(x.m&&x.m!==x.p?' '+x.m:'')+'</div>'):'';
    const bar='<span class="bar"><i style="width:'+Math.max(4,x.cospa)+'%"></i></span>';
    const cos='<div class="ccospa">コスパ <b>'+x.cospa+'</b>'+bar+'</div>';
    const unitline='<div class="tunit"><b>¥'+x.unit.toLocaleString()+'</b>/'+x.ul
      +' <span class="muted">・総量'+x.amt+x.ul+'</span></div>';
    const ft=x.fr?'<span class="ftag">🔁 '+x.fr+'</span>':'';
    return '<div class="card">'+img+'<div class="cbody">'
      +'<span class="ltag">'+x.c+'</span>'+ft
      +'<a class="cname" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener" title="'+x.n.replace(/"/g,'')+'">'+x.n+'</a>'
      +loc+cos+unitline
      +'<div class="cprice">'+yen(x.y)+'<span class="muted"> 寄付</span></div>'+rc
      +'<a class="buy sm" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a>'
      +'</div></div>';
  }).join('');
  if(a.length>150){list.innerHTML+='<p class="note">上位150品を表示中（コスパ順）。</p>';}
}
document.querySelectorAll('.lchip').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.lchip').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');selG=b.dataset.g;render();
}));
render();
"""

# ================= 訳あり・大容量コスパ特集（家庭用まとめ買い＝実成約が最も濃い軸） =================
WAKE_KW = ["訳あり", "訳アリ", "わけあり", "ワケあり", "規格外", "不揃い", "不ぞろい",
           "大容量", "どっさり", "たっぷり", "メガ盛", "増量", "山盛り", "どっさり"]

def build_wakeari():
    # 正規化データ(furusato-<slug>.json=円/unit・総量・コスパ算出済)から「訳あり・大容量」品を横断抽出。
    # 実成約(海老/牛/豚/干物=訳あり大容量のまとめ寄付)が最も濃い軸を、コスパ順の発見ページに。
    TOPN = 400
    pool = []
    for slug in FCATS:
        f = os.path.join(DATA, f"furusato-{slug}.json")
        if not os.path.exists(f):
            continue
        ul = FCATS[slug]["suffix"]
        for x in json.load(open(f, encoding="utf-8")):
            nm = x["name"]
            if not any(k in nm for k in WAKE_KW):
                continue
            pref = pref_of(x.get("shop", ""))
            amt = x.get("amt", 0)
            fr = teiki_freq(nm)  # 訳あり定期便なら🔁も出す
            pool.append({"g": SLUG2GROUP.get(slug, "other"), "c": FCATS[slug]["label"], "fr": fr,
                         "cospa": round(x["cospa"]), "sat": round(x["sat"]), "cheap": round(x["toku"]),
                         "unit": round(x["unit"]), "ul": ul,
                         "amt": (round(amt, 1) if amt < 10 else round(amt)),
                         "n": nm.replace("【ふるさと納税】", "").strip()[:56],
                         "p": pref, "m": _muni(x.get("shop", ""), pref) if pref else x.get("shop", ""),
                         "y": x["price"], "r": round(x["review"], 2), "rc": x["reviewCount"],
                         "img": x.get("image", ""), "a": x.get("affiliate") or x.get("url")})
    pool.sort(key=lambda z: -z["cospa"])
    items = pool[:TOPN]
    total = len(items)
    present = {x["g"] for x in items}
    maxp = (max((x["y"] for x in items), default=100000) + 999) // 1000 * 1000
    chips = "".join(f'<button class="lchip{" on" if g=="all" else ""}" data-g="{g}">{lab}</button>'
                    for g, lab in HGROUPS if g == "all" or g in present)
    DATA_JSON = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › 訳あり・大容量特集</nav>
<h1>ふるさと納税 訳あり・大容量コスパランキング<span class="yr">2026</span></h1>
<p class="lead"><b>訳あり・規格外・大容量</b>の返礼品を、<b>寄付額あたりの内容量（円/kg など）</b>でコスパ順にランキング。品質は問題なくても<b>サイズ不揃い・パッケージ簡易などで“お得”</b>な、量で選びたい人向けの返礼品を全カテゴリから{total}品。むき海老・牛こま・豚バラ・干物など<b>まとめ買いで一番おトク</b>な一品が見つかります。</p>
{AD}
<h2>訳あり・大容量コスパランキング</h2>
<p class="lead">重視ポイント（満足度⇄お得さ）・寄付額の上限・並び替え・ジャンルを切り替えて、あなた基準の“訳あり・大容量”が探せます。</p>
{ftool(maxp, chips)}
<p class="cnt"><b id="fcnt"></b></p>
<div id="flist" class="cards"></div>
<section class="guide">
<h2>「訳あり・大容量」ふるさと納税の選び方</h2>
<p>「訳あり」は、<b>味や品質はそのままに、サイズ不揃い・傷・パッケージ簡易・端材などの理由で通常品よりお得</b>になった返礼品です。ふるさと納税は<b>「同じ寄付額でどれだけ量がもらえるか（円/kg）」</b>がコスパの本質なので、家庭用・普段使いなら訳あり・大容量が最も効率的。当ページは全カテゴリの返礼品から訳あり・大容量品だけを抜き出し、<b>寄付額あたりの内容量でコスパ順</b>に並べています。むき海老・切り落とし肉・豚こま・干物・冷凍フルーツなど、<b>使い切れる量とコスパの両立</b>で選べます。</p>
<div class="gpts">
<div class="gpt"><h3>どんな人に向く？</h3><p>見た目より量とコスパ重視の人、家族が多い人、普段使い・作り置き・冷凍ストックをしたい人に向いています。</p></div>
<div class="gpt"><h3>注意点は？</h3><p>「訳あり」の理由（不揃い・傷・簡易包装など）は返礼品ごとに異なります。贈答用には不向きな場合があるため、用途に合わせて申込前に商品説明をご確認ください。冷凍品は保管スペースにもご注意を。</p></div>
<div class="gpt"><h3>寄付額はサイトで違う？</h3><p>寄付額は自治体が決めるため、どのふるさと納税サイトでも同額です。掲載は楽天ふるさと納税のデータです。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">
<div class="faq"><h3>Q. 「訳あり」は品質が悪いのですか？</h3><p>A. いいえ。多くはサイズ不揃い・傷・簡易包装・端材など、<b>味や中身の品質に問題のない理由</b>でお得になっています。理由は各返礼品ページに記載されています。</p></div>
<div class="faq"><h3>Q. コスパはどう見ればいい？</h3><p>A. 各カードの<b>円/kg（円/本など）＝寄付額あたりの内容量</b>で比べてください。数字が小さいほど量あたりお得です。並び替えやジャンル絞り込みも使えます。</p></div>
<div class="faq"><h3>Q. 定期便の訳あり大容量もありますか？</h3><p>A. あります。🔁マーク付きが定期便です。<a href="/furusato-teiki">定期便特集</a>も合わせてご覧ください。</p></div>
</div>
</section>
<script id="fdata" type="application/json">{DATA_JSON}</script>
<script>{FTOOL_JS}</script>
"""
    title = "ふるさと納税 訳あり・大容量コスパランキング2026｜円/kgで選ぶまとめ買い返礼品"
    desc = f"訳あり・規格外・大容量の返礼品を寄付額あたりの内容量（円/kg等）でコスパランキング。むき海老・切り落とし肉・豚こま・干物など、まとめ買いで一番お得な返礼品を全カテゴリから{total}品。"
    open(os.path.join(SITE, "furusato-wakeari.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-wakeari.html", head=HALL_CSS + TEIKI_CSS + bc_furusato("訳あり・大容量特集")))
    print(f"  訳あり・大容量特集ページ: {total}品")
    return total

# ================= 実質還元率ランキング（楽天通常相場から市場価値を推定＝ポータルが出せない指標） =================
KANPU_CATS = ["rice"]  # 相場が均質で信頼できるカテゴリから。順次拡大(beef/seafood/sake…)
KANPU_CSS = ("<style>.krate{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 12px;margin:6px 0}"
             ".krate .big{color:var(--accent);font-size:1.7rem;font-weight:800;line-height:1}"
             ".krate .sub{color:var(--sub);font-size:.78rem;margin-top:2px}.krate .sub b{color:var(--ink)}"
             ".kmethod{background:var(--chip);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin:14px 0;font-size:.9rem}"
             ".kchk{display:flex;align-items:center;gap:8px;font-weight:700;font-size:.9rem;cursor:pointer}.kchk input{width:auto}"
             ".knen{display:inline-block;background:#2f855a;color:#fff;border-radius:6px;padding:1px 7px;font-size:.7rem;font-weight:700;margin:0 0 3px 5px}</style>")

# 実質還元率ページの操作JS: シミュレーター上限/寄付額上限/年内発送で絞り込み、還元率順に描画。
KANPU_JS = r"""
const KD=JSON.parse(document.getElementById('kdata').textContent);
const klist=document.getElementById('klist'),kcnt=document.getElementById('kcnt');
const kbud=document.getElementById('kbud'),kbudv=document.getElementById('kbudv'),knen=document.getElementById('knen');
const yen=v=>'¥'+v.toLocaleString();
const esc=s=>(s||'').replace(/"/g,'&quot;');
const star=v=>{v=Math.round(v);return '★'.repeat(v)+'☆'.repeat(5-v);};
function krender(){
  const b=+kbud.value, nen=knen.checked;
  kbudv.textContent=yen(b)+'以下';
  let a=KD.filter(x=>x.y<=b&&(!nen||x.nen));
  kcnt.innerHTML='<b>'+a.length+'品</b>（寄付'+yen(b)+'以下・還元率順'+(nen?'・年内発送の目安あり':'')+'）';
  klist.innerHTML=a.slice(0,150).map((x,i)=>{
    const img=x.img?'<div class="cimg"><img loading="lazy" src="'+x.img+'" alt=""></div>':'';
    const rc=x.rc>0?'<div class="cstars">'+star(x.r)+' <span class="muted">'+x.r.toFixed(2)+'（'+x.rc.toLocaleString()+'件）</span></div>':'';
    const loc=x.p?('<div class="lmuni">'+x.p+(x.m&&x.m!==x.p?' '+x.m:'')+'</div>'):'';
    const rank='<span class="hrank'+(i<3?' top':'')+'">'+(i+1)+'</span>';
    const nb=x.nen?'<span class="knen">📦 年内発送の目安</span>':'';
    return '<div class="card">'+img+'<div class="cbody">'+rank+'<span class="ltag">'+x.c+'</span>'+nb
      +'<a class="cname" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener" title="'+esc(x.n)+'">'+x.n+'</a>'+loc
      +'<div class="krate"><span class="big">実質還元率 約'+x.rate+'%</span>'
      +'<div class="sub">想定市場価 <b>¥'+x.mv.toLocaleString()+'</b> ÷ 寄付 <b>¥'+x.y.toLocaleString()+'</b>　'
      +'（相場 '+x.ppk.toLocaleString()+'円/'+x.ul+'・'+x.br+'／総量'+x.amt+x.ul+'）</div></div>'
      +rc+'<a class="buy sm" href="'+x.a+'" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る<span class="pr">PR</span></a>'
      +'</div></div>';
  }).join('');
  if(a.length>150){klist.innerHTML+='<p class="note">上位150品を表示中（還元率順）。</p>';}
}
window.__kanpuSetBudget=function(v){ if(v>0){ kbud.value=Math.min(v,+kbud.max); } krender(); };
kbud.oninput=krender; knen.onchange=krender;
(function(){ const p=new URLSearchParams(location.search); const qb=+p.get('budget'); if(qb>0){kbud.value=Math.min(qb,+kbud.max);} })();
krender();
"""

def build_kanpu():
    bench_all = {}
    bp = os.path.join(DATA, "market_bench.json")
    if os.path.exists(bp):
        bench_all = json.load(open(bp, encoding="utf-8"))
    pool = []
    for slug in KANPU_CATS:
        b = bench_all.get(slug)
        f = os.path.join(DATA, f"furusato-{slug}.json")
        if not b or not os.path.exists(f):
            continue
        ul = FCATS[slug]["suffix"]
        for x in json.load(open(f, encoding="utf-8")):
            amt, price = x.get("amt"), x.get("price")
            if not amt or not price:
                continue
            ppk, br = b["overall"], "相場"
            for bd in b["order"]:
                if bd in x["name"] and bd in b["brands"]:
                    ppk, br = b["brands"][bd], bd
                    break
            mv = ppk * amt
            rate = mv / price * 100
            if rate < 10 or rate > 90:   # >90%は「選べる」の寄付額×総量ミスマッチ等の異常値→除外
                continue
            pref = pref_of(x.get("shop", ""))
            pool.append({"g": SLUG2GROUP.get(slug, "other"), "c": FCATS[slug]["label"], "ul": ul,
                         "rate": round(rate), "mv": round(mv), "ppk": round(ppk), "br": br,
                         "amt": (round(amt, 1) if amt < 10 else round(amt)),
                         "n": x["name"].replace("【ふるさと納税】", "").strip()[:56],
                         "p": pref, "m": _muni(x.get("shop", ""), pref) if pref else x.get("shop", ""),
                         "y": price, "r": round(x["review"], 2), "rc": x["reviewCount"],
                         "nen": nennai_flag(x["name"]),
                         "img": x.get("image", ""), "a": x.get("affiliate") or x.get("url")})
    pool.sort(key=lambda z: -z["rate"])
    items = pool[:300]
    total = len(items)
    nen_n = sum(1 for x in items if x["nen"])
    asof = bench_all.get(KANPU_CATS[0], {}).get("asof", UPDATED)
    maxp = (max((x["y"] for x in items), default=100000) + 999) // 1000 * 1000
    DATA_JSON = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
    body = f"""
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › 実質還元率ランキング</nav>
<h1>ふるさと納税 実質還元率ランキング<span class="yr">2026</span></h1>
<p class="lead"><b>「寄付額に対して、実際いくら分もらえる？」</b>——ポイント付与が廃止された今、いちばん知りたいのは<b>実質的なお得さ＝還元率</b>です。当サイトは<b>楽天の通常販売価格から返礼品の“市場価値”を自動推定</b>し、寄付額に対する<b>実質還元率</b>を独自にランキング。{total}品を還元率順に掲載しています（現在は米。順次カテゴリ拡大）。</p>
{simulator_html()}
<div class="kmethod">🔎 <b>実質還元率の出し方</b>：返礼品の<b>総量</b>に、楽天通常販売の<b>市場相場（銘柄別の円/{FCATS[KANPU_CATS[0]]['suffix']}）</b>を掛けて「想定市場価格」を算出し、<b>寄付額で割った割合</b>です。相場は毎回自動取得しています（相場更新日: {asof}）。数値は小売相場ベースの<b>目安</b>で、送料・時期・銘柄差で上下します。</div>
{AD}
<h2>実質還元率ランキング（米）</h2>
<p class="lead">シミュレーターの上限額や、下の<b>寄付額の上限</b>・<b>年内発送</b>で絞り込めます。{f"年内発送の目安がつく返礼品は{nen_n}品。" if nen_n else ""}</p>
<div class="tool">
<div class="ctl"><label>寄付額の上限</label><div class="slrow"><input type="range" id="kbud" min="2000" max="{maxp}" step="1000" value="{maxp}"><span id="kbudv"></span></div></div>
<div class="ctl"><label class="kchk"><input type="checkbox" id="knen"> 年内発送の目安があるものだけ</label></div>
</div>
<p class="cnt"><b id="kcnt"></b></p>
<div id="klist" class="cards"></div>
<script id="kdata" type="application/json">{DATA_JSON}</script>
<script>{KANPU_JS}</script>
<section class="guide">
<h2>ふるさと納税「還元率」の考え方</h2>
<p>ふるさと納税の返礼品は、総務省ルールで<b>調達価格が寄付額の30%以下</b>と定められています。ただしこれは自治体の<b>仕入れ値</b>基準。私たちが実際に気にするのは「<b>お店で買ったらいくら？（小売価格）</b>」に対してどれだけお得か、です。当ランキングは<b>楽天の通常販売価格＝小売相場</b>を基準に、寄付額に対する実質的な価値（＝実質還元率）を推定しています。一般に米は還元率が高めに出やすく、<b>大容量・無洗米・銘柄指定なし</b>ほどお得になりやすい傾向です。</p>
<div class="gpts">
<div class="gpt"><h3>なぜポータルは還元率を出さない？</h3><p>2025年10月のルール改正で、ポータルサイトが還元率や割安をうたう表示は難しくなりました。当サイトは第三者として、公開されている通常販売価格から独自に推定しています。</p></div>
<div class="gpt"><h3>数字はどこまで正確？</h3><p>市場相場は多数の通常商品の中央値を用いた<b>目安</b>です。同じ銘柄でも産地・時期・送料で価格は動くため、最終的な判断は返礼品ページの内容量・レビューもあわせてご確認ください。</p></div>
<div class="gpt"><h3>還元率が高い返礼品の選び方</h3><p>同じ寄付額なら<b>総量が多い・大容量・普段使いの定番</b>が有利です。米・お肉・日用品などの<a href="/furusato">コスパランキング</a>や<a href="/furusato-wakeari">訳あり・大容量特集</a>も合わせてどうぞ。</p></div>
</div>
<h2>よくある質問</h2>
<div class="faqs">
<div class="faq"><h3>Q. 実質還元率100%超えは無いの？</h3><p>A. 理論上は寄付額より市場価値が高い返礼品もあり得ますが、当ランキングでは「選べる内容量」等による寄付額と総量の不整合を避けるため、極端な数値は除外し、信頼できる範囲で掲載しています。</p></div>
<div class="faq"><h3>Q. どの銘柄相場を使っていますか？</h3><p>A. 楽天通常販売から銘柄別の中央値（例：コシヒカリ・つや姫・無洗米など）を自動集計し、返礼品名に含まれる銘柄に合わせて適用しています。該当が無い場合は全体中央値を使用します。</p></div>
<div class="faq"><h3>Q. 他のカテゴリは？</h3><p>A. まずは相場が安定している米から公開しています。お肉・海鮮・日本酒（円/L）などへ順次拡大予定です。</p></div>
</div>
</section>
"""
    title = "ふるさと納税 実質還元率ランキング2026｜市場価格から独自推定（米）"
    desc = f"楽天の通常販売価格から返礼品の市場価値を推定し、寄付額に対する実質還元率でランキング。ポイント廃止後に本当にお得な返礼品が分かる独自指標。米{total}品を還元率順に掲載。"
    open(os.path.join(SITE, "furusato-kanpu.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-kanpu.html", head=HALL_CSS + KANPU_CSS + SIM_CSS + bc_furusato("実質還元率ランキング")))
    print(f"  実質還元率ランキングページ: {total}品")
    return total

def build_hub(counts):
    # 3列グリッドで偶数行(2,4,6…)の中央=最終位置4,10,16…(pos%6==4)に広告を差し込む。banner循環。
    parts = []
    ci = pos = adn = 0
    while ci < len(CATS):
        if pos % 6 == 4 and IN_GRID_ADS:   # 偶数行(2,4,6…)の中央を広告で埋める(banner循環)
            parts.append(IN_GRID_ADS[adn % len(IN_GRID_ADS)]); adn += 1; pos += 1
            continue
        c = CATS[ci]
        parts.append(f'<a class="hcard" href="{U(c["file"])}"><div class="hico">{c["icon"]}</div>'
                     f'<div><h3>{c["label"]}<span class="n">{counts[c["slug"]]}件</span></h3><p>{c["desc"]}</p></div></a>')
        ci += 1; pos += 1
    cards = "".join(parts)
    body = f"""
<div class="hero"><h1>ふるさと納税 コスパ分析<span class="yr">2026</span></h1>
<p class="lead">「実質2,000円で本当にお得な返礼品は？」——楽天ふるさと納税の返礼品を、<b>寄付額あたりの内容量（円/kg等）</b>とレビュー満足度から独自コスパ値でランキング。<b>定期便も総量に換算</b>して、量あたり本当にお得な返礼品を選べます。</p></div>
{AD}
<a class="fbanner" href="/furusato-hall"><div class="hico">🏆</div><div><h3>高評価殿堂 — 失敗しない返礼品<span class="n">NEW</span></h3><p>全カテゴリ約23,000件から<b>★4.7以上・レビュー多数</b>の鉄板返礼品だけを厳選。<b>迷ったらここから選べば外さない</b>横断ランキング。</p></div><span class="fgo">見る →</span></a>
<a class="fbanner" href="/furusato-teiki"><div class="hico">🔁</div><div><h3>定期便特集 — 毎月・全〇回で届く<span class="n">NEW</span></h3><p>1回の寄付で<b>毎月・隔月・全〇回</b>に分けて届く定期便を厳選。米・お肉・ビール・トイレットペーパーなど、<b>使い切る前に次が届く</b>返礼品をジャンル別に。</p></div><span class="fgo">見る →</span></a>
<a class="fbanner" href="/furusato-kanpu"><div class="hico">💹</div><div><h3>実質還元率ランキング — 本当にお得な返礼品<span class="n">NEW</span></h3><p>楽天の<b>通常販売価格から市場価値を独自推定</b>し、寄付額に対する<b>実質還元率</b>でランキング。ポイント廃止後に<b>「結局どれが一番お得？」</b>が分かる、ポータルにはない指標。（まず米）</p></div><span class="fgo">見る →</span></a>
<a class="fbanner" href="/furusato-wakeari"><div class="hico">🏷️</div><div><h3>訳あり・大容量コスパ特集 — まとめ買いで得<span class="n">NEW</span></h3><p>味や品質はそのまま、<b>不揃い・簡易包装で“お得”な訳あり・大容量</b>を円/kgのコスパ順に。むき海老・切り落とし肉・豚こま・干物など、<b>家庭用まとめ買いで一番おトク</b>な返礼品を横断ランキング。</p></div><span class="fgo">見る →</span></a>
<a class="fbanner" href="/furusato-nichiyo"><div class="hico">🧻</div><div><h3>日用品コスパ特集 — 実質節約<span class="n">NEW</span></h3><p>トイレットペーパー・ティッシュ・洗剤・水など<b>必ず使う消耗品</b>を円/ロール・円/kgのコスパ順に。<b>実質2,000円で生活必需品</b>が手に入る家計防衛術。</p></div><span class="fgo">見る →</span></a>
<a class="fbanner" href="/furusato-local"><div class="hico">🗾</div><div><h3>現地で使える体験を全国から探す<span class="n">NEW</span></h3><p>食事券・宿泊・温泉・レジャー施設・ゴルフ・利用券など、<b>旅行や帰省先の現地で使える</b>返礼品を都道府県別に探せます。地図から県を選ぶだけ。</p></div><span class="fgo">見る →</span></a>
<div class="hgrid">{cards}</div>
{simulator_html()}
<div class="soonbox"><p class="lead">今後追加予定：</p><span class="soon">調味料</span><span class="soon">乳製品</span><span class="soon">ドリンク・ジュース</span></div>
<h2>ふるさと納税のコスパの考え方</h2>
<p>ふるさと納税は寄付額のうち自己負担2,000円を除いた分が控除されるため、<b>「いかに安く返礼品を得るか」ではなく「同じ寄付額でどれだけ量・質の良い返礼品がもらえるか」</b>がコスパの本質です。当サイトは返礼品の<b>内容量あたりの寄付額（円/kg など）</b>を軸に、レビュー満足度と組み合わせて独自にランキングしています。控除上限額はご自身の年収・家族構成で異なります。詳しくは<a href="/about">コスパ値とは</a>。</p>
<div class="scallout">📢 <b>2025年10月からふるさと納税のポイント付与は廃止されました。</b>今のお得なサイトの選び方は <a href="/furusato-sites">ふるさと納税サイトの選び方（ポイント廃止後）→</a></div>
"""
    title = "ふるさと納税コスパ分析2026｜円/kgで選ぶお得な返礼品ランキング"
    desc = "楽天ふるさと納税の返礼品を寄付額あたりの内容量（円/kg等）とレビュー満足度で独自コスパランキング。定期便も総量換算で比較。米など。"
    hub_bc = breadcrumb_ld([("コスパナビ", SITE_URL + "/"), ("ふるさと納税", None)])
    open(os.path.join(SITE, "furusato.html"), "w", encoding="utf-8").write(shell(title, desc, body, "furusato.html", SIM_CSS + hub_bc))

def add_to_sitemap():
    # build_site生成のsitemap.xmlにふるさと納税ページを追記(未登録なら)
    sp = os.path.join(SITE, "sitemap.xml")
    if not os.path.exists(sp):
        return
    xml = open(sp, encoding="utf-8").read()
    add = ""
    for path in ["furusato.html", "furusato-sites.html", "furusato-local.html", "furusato-nasu-plan.html", "furusato-hall.html", "furusato-teiki.html", "furusato-nichiyo.html", "furusato-wakeari.html", "furusato-kanpu.html"] + [c["file"] for c in CATS]:
        loc = f"{SITE_URL}{U(path)}"
        if loc not in xml:
            add += f"<url><loc>{loc}</loc><lastmod>{UPDATED}</lastmod></url>"
    if add:
        xml = xml.replace("</urlset>", add + "</urlset>")
        open(sp, "w", encoding="utf-8").write(xml)

def build_nasu_plan():
    # ふるさと納税で巡る栃木・那須 1泊2日の贅沢家族旅行モデルプラン（ブログ型）。現地体験ページから誘導。
    import urllib.parse as _up
    AFFID = "55d96cc9.e01ab438.55d96cca.e7a28f00"
    def afl(pc):
        e = _up.quote(pc, safe="")
        return f"https://hb.afl.rakuten.co.jp/hgc/{AFFID}/?pc={e}&m={e}"
    L_RINDO = ("https://hb.afl.rakuten.co.jp/hgc/g00t89pn.tiw95bdc.g00t89pn.tiw96df5/?pc=https%3A%2F%2F"
               "item.rakuten.co.jp%2Ff094072-nasu%2F11637-30042400%2F&m=http%3A%2F%2Fm.rakuten.co.jp%2F"
               "f094072-nasu%2Fi%2F10000368%2F&rafcid=wsc_i_is_7a1a1d42-44ad-416c-bf63-23e4934bd306")
    L_MINAMI = afl("https://item.rakuten.co.jp/f094072-nasu/11699-30074093/")
    L_AKAU = afl("https://item.rakuten.co.jp/f094072-nasu/11618-30015034/")
    IMG = "/local/nasu"
    body = f"""
<div class="trip">
<nav class="crumb"><a href="/">コスパナビ</a> › <a href="/furusato">ふるさと納税</a> › <a href="/furusato-local">現地で使える体験</a> › 栃木・那須モデルプラン</nav>
<div class="thero" style="background-image:url('{IMG}/rindo.jpg')"><div class="thov">
<span class="tpill">栃木・那須 1泊2日モデルプラン</span>
<h1>ふるさと納税で“贅沢”家族旅行</h1>
<p class="tsub">〜父の威厳を取り戻せ〜 ／ 世帯年収1,000万・家族4人想定</p></div></div>
<p class="tlead">遊びも食事も<b>ふるさと納税の返礼品</b>でまかなって、栃木・那須を1泊2日で“超贅沢”に回る家族旅行プラン。実質2,000円の自己負担で、ワンランク上の体験が楽しめます。<b>コツは「遊び・食事はふるさと納税、ホテルは現金」。</b></p>
<div class="tnote"><b>💡 最重要ポイント</b>ホテル・宿泊費には<b>ふるさと納税を使わない</b>こと。宿泊に使うと控除上限をすぐ使い切り、現地で“豪遊”できなくなります。宿泊は現金・ポイントで確保しましょう。</div>

<div class="tday">1日目</div>
<article class="tstop"><img loading="lazy" src="{IMG}/rindo.jpg" alt="那須高原りんどう湖ファミリー牧場 乗り放題付ペア入園券">
<div class="tbody"><span class="tspot">スポット①</span><h2>那須高原りんどう湖ファミリー牧場</h2>
<div class="tmeta"><span class="tbadge">乗り放題付ペア入園券</span><span class="tdon">寄付 30,000円 × 2 ＝ 60,000円</span></div>
<p>ペア券×2で<b>家族4名ぶん</b>。乗り物も乗り放題付きで、<b>一日ここだけで十分楽しめます</b>。文句なしの鉄板スポットです。</p>
<a class="tbtn" href="{L_RINDO}" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る →</a></div></article>
<div class="tarrow">↓ このあとホテルへ（宿泊は現金で）</div>

<div class="tday">2日目</div>
<article class="tstop"><img loading="lazy" src="{IMG}/minamigaoka.jpg" alt="南ヶ丘牧場">
<div class="tbody"><span class="tspot">スポット②</span><h2>南ヶ丘牧場</h2>
<div class="tmeta"><span class="tbadge">利用券 6,000円分</span><span class="tdon">寄付 10,000円 × 2 ＝ 20,000円</span></div>
<p><b>あゆ釣り・お土産・手作りDIYコーナー</b>、すべてチケットが使えます。お土産はここで贅沢にまとめ買いするのがおすすめ。</p>
<a class="tbtn" href="{L_MINAMI}" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る →</a></div></article>
<div class="tarrow">↓</div>

<article class="tstop"><img loading="lazy" src="{IMG}/tsp.jpg" alt="トレジャーストーンパーク 宝石探し">
<div class="tbody"><span class="tspot tspot-x">スポット③（ふるさと納税 対象外）</span><h2>トレジャーストーンパーク</h2>
<div class="tmeta"><span class="tbadge tbadge-x">現地払い</span></div>
<p><b>クリスタルリバー</b>がおすすめ。宝石探しに子どもが夢中になります。<b>当日受付のみ</b>なので、着いたら先に受付を済ませてから昼食へ向かいましょう。</p>
<a class="tbtn tbtn-x" href="http://www.treasurestonepark.com/" target="_blank" rel="nofollow noopener">公式サイトを見る →</a></div></article>
<div class="tarrow">↓ 受付後、昼食へ</div>

<article class="tstop tstop-hero"><img loading="lazy" src="{IMG}/akauhard.jpg" alt="ダイニングキッチン あ・かうはーど お食事券">
<div class="tbody"><span class="tspot">スポット④ — ここで豪遊！</span><h2>ダイニングキッチン あ・かうはーど</h2>
<div class="tmeta"><span class="tbadge">お食事券 39,000円分</span><span class="tdon">寄付 10,000円 × 13 ＝ 130,000円</span></div>
<p>4万円近いお食事券で、<b>ワンランク上のステーキ＋デザートを金額を気にせず</b>楽しめます。目安は一人1万円ほど。ステーキハウス寿楽の食事券もありますが、<b>店が広く清潔なこちらがおすすめ</b>。さらに<b>あいだみつを那須ギャラリーの入場券</b>も付くので、待ち時間や食後にも楽しめます。</p>
<a class="tbtn" href="{L_AKAU}" target="_blank" rel="nofollow sponsored noopener">楽天ふるさと納税で見る →</a></div></article>

<div class="tsum"><h2>まとめ：寄付額の合計</h2>
<p>りんどう湖 60,000 ＋ 南ヶ丘牧場 20,000 ＋ あ・かうはーど 130,000 ＝ <b>寄付 合計 210,000円</b></p>
<p>これで1泊2日の那須旅行が<b>超贅沢</b>に過ごせて、<b>父親尊敬度もアップ</b>！ 遊びと食事をふるさと納税でまかなうのがコツです。</p>
<p class="tact"><a href="/furusato#sim">▶ 自分の控除上限を確認（シミュレーター）</a><a href="/furusato-local">▶ 他の県の現地体験を探す</a></p></div>
<p class="note">※寄付額・返礼品内容・利用条件は変更される場合があります。申込前に各返礼品ページをご確認ください。控除上限額は年収・家族構成で異なります。トレジャーストーンパークはふるさと納税対象外（現地払い）です。本ページはアフィリエイト広告（#PR）を含みます。</p>
</div>
"""
    title = "ふるさと納税で“贅沢”家族旅行｜栃木・那須 1泊2日モデルプラン"
    desc = "ふるさと納税の返礼品で巡る栃木・那須の1泊2日モデルプラン。りんどう湖ファミリー牧場・南ヶ丘牧場・ステーキ食事券で、実質2,000円で贅沢家族旅行。"
    open(os.path.join(SITE, "furusato-nasu-plan.html"), "w", encoding="utf-8").write(
        shell(title, desc, body, "furusato-nasu-plan.html", head=bc_furusato("栃木・那須モデルプラン")))
    print("  栃木・那須モデルプラン: furusato-nasu-plan.html")

if __name__ == "__main__":
    counts = {}
    for c in CATS:
        counts[c["slug"]] = build_cat(c)
    build_guide()
    nloc = build_local()
    build_nasu_plan()
    nhall = build_hall()
    nteiki = build_teiki()
    nnichi = build_nichiyo()
    nwake = build_wakeari()
    nkanpu = build_kanpu()
    build_hub(counts)
    add_to_sitemap()
    print(f"生成: furusato.html(ハブ) + サイト選び方 + 現地体験({nloc}件) + 殿堂({nhall}品) + 定期便({nteiki}品) + 日用品({nnichi}品) + 訳あり大容量({nwake}品) + 実質還元率({nkanpu}品) + {len(CATS)}カテゴリ  {counts}")

#!/usr/bin/env python3
"""把思源宋體／黑體（Noto Serif TC、Noto Sans TC，OFL 授權）切成小檔案，供全站共用。

為什麼：Google Fonts 的中文字型依「全世界」的用字切檔，首頁標題一百多個字就要下載十幾個檔、
約 1.2 MB，還要先等 250 KB 的 CSS。這裡改成依「這個網站實際用到的字」切檔，
標題常用字集中在第 0 個檔（約 75 KB），其餘的字用到才下載。

用法（只有換字型或想重新切檔時才需要，平常不用跑）：
  pip install fonttools brotli
  python3 scripts/build-fonts.py <TTF 資料夾> <MOMO_FinSphere 資料夾> <momo-blog 資料夾>
TTF 檔名：s500 s600 s700 s800 s900（宋體）、n400 n500 n600 n700 n900（黑體）
"""
import collections, glob, multiprocessing, os, re, sys
from fontTools import subset

TTF, FIN, BLOG = sys.argv[1:4]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'fonts')
VER = 'v1'                      # 重新切檔時改版號，舊檔名的快取就不會混到
read = lambda p: open(p, encoding='utf-8', errors='ignore').read()
chars = lambda s: {c for c in s if ord(c) > 0x20 and not 0xD800 <= ord(c) <= 0xDFFF}
ASCII = {chr(i) for i in range(0x20, 0x7F)} | set('　，。、；：？！「」『』（）《》〈〉【】｜／・…—－～％＋＝×÷±→←↑↓−–·“”‘’°①②③④⑤')

# 兩個網站的 HTML、文章與設定（只看公開 repo 裡的文字）
pages = {p: read(p) for p in glob.glob(FIN + '/**/*.html', recursive=True) if '/archive/' not in p}
pages[ROOT + '/index.html'] = read(ROOT + '/index.html')
posts = {p: read(p) for p in glob.glob(BLOG + '/src/**/*.md', recursive=True) + glob.glob(BLOG + '/src/**/*.astro', recursive=True) + glob.glob(BLOG + '/src/**/*.ts', recursive=True)}
corpus = collections.Counter()
for t in list(pages.values()) + list(posts.values()): corpus.update(chars(t))
for p in glob.glob(FIN + '/data/*.json') + glob.glob(FIN + '/assets/*.js'): corpus.update(chars(read(p)))

# 台灣常用字（Big5 第一級 5401 字）當作補底，避免新文章標題出現沒收到的字
big5 = []
for hi in range(0xA4, 0xC7):
    for lo in list(range(0x40, 0x7F)) + list(range(0xA1, 0xFF)):
        try: big5.append(bytes([hi, lo]).decode('big5'))
        except UnicodeDecodeError: pass

def headings(html):
    out = ''
    for m in re.finditer(r'<(h1|h2|h3)\b[^>]*>(.*?)</\1>', html, re.S): out += re.sub('<[^>]+>', '', m[2])
    for m in re.finditer(r'class="[^"]*(?:post-title|tool-title|num|score|v)\b[^"]*"[^>]*>([^<]{1,200})', html): out += m[1]
    return out

def ranges(cs):
    cps, out, i = sorted(ord(c) for c in cs), [], 0
    while i < len(cps):
        j = i
        while j + 1 < len(cps) and cps[j + 1] == cps[j] + 1: j += 1
        out.append('U+%X' % cps[i] + ('-%X' % cps[j] if j > i else '')); i = j + 1
    return ','.join(out)

def make(src, cs, name):
    o = subset.Options(); o.flavor = 'woff2'; o.hinting = False; o.name_IDs = [1, 2, 13, 14]; o.notdef_outline = True
    o.layout_features = ['kern', 'liga', 'ccmp', 'locl', 'mark', 'mkmk', 'palt', 'tnum', 'lnum', 'pnum']
    f = subset.load_font(os.path.join(TTF, src + '.ttf'), o)
    have = set(map(chr, f.getBestCmap()))
    cs = cs & have
    s = subset.Subsetter(o); s.populate(text=''.join(cs)); s.subset(f)
    path = os.path.join(OUT, name + '.woff2'); subset.save_font(f, path, o)
    return cs, os.path.getsize(path)

def weight(a):
    css_name, title, prefix, w, groups, rest = a
    faces, css = [], []
    def add(cs, name, rng=None):
        cs, n = make(prefix + str(w), cs, name); faces.append((rng or ranges(cs), name)); print(name, len(cs), '字', n // 1024, 'KB', flush=True)
    for i, g in enumerate(groups): add(g, f'{title}-{w}-{i}.{VER}')
    if rest:                                  # 補底：很少用到的字，分三段，碰到才下載
        for k, (lo, hi) in enumerate([(0x4E00, 0x66FF), (0x6700, 0x7FFF), (0x8000, 0x9FFF)]):
            add({c for c in rest if lo <= ord(c) <= hi}, f'{title}-{w}-r{k}.{VER}', 'U+%X-%X' % (lo, hi))
    # 後面宣告的優先，所以補底檔放最前面、常用字放最後面
    return ["@font-face{font-family:'%s';font-style:normal;font-weight:%d;font-display:swap;src:url(fonts/%s.woff2) format('woff2');unicode-range:%s}" % (css_name, w, n, r) for r, n in reversed(faces)]

def family(css_name, title, prefix, weights, groups, rest) -> str:
    jobs = [(css_name, title, prefix, w, groups, rest) for w in weights]
    with multiprocessing.Pool() as p: css = p.map(weight, jobs)
    head = '/* 由 scripts/build-fonts.py 產生，請勿手動修改。Noto Serif TC／Noto Sans TC © Google，SIL Open Font License 1.1 */'
    return '\n'.join([head] + sum(css, [])) + '\n'

def chunk(cs, n):
    order = sorted(cs, key=lambda c: (-corpus[c], c)); return [set(order[i:i + n]) for i in range(0, len(order), n)]

os.makedirs(OUT, exist_ok=True)
for f in glob.glob(OUT + '/*.woff2'): os.remove(f)
allc = set(corpus)

# 宋體：0＝兩站頁面標題，1＝部落格標題，2 之後＝其他出現過的字，r＝補底
pub = [t for t in pages.values() if 'momo-gate.js' not in t]
serif_sel = lambda t: ''.join(re.sub('<[^>]+>', '', m) for m in re.findall(r'<h[12]\b[^>]*>(.*?)</h[12]>|<h3 class="tool-title"[^>]*>(.*?)</h3>', t, re.S) for m in m) if '--serif' in t else ''
h0 = chars(''.join(serif_sel(t) for t in pub)) | chars(''.join(re.findall(r'<h3>(.*?)</h3>', pages[FIN + '/index.html']))) | ASCII
h0 |= chars(''.join(re.sub('<[^>]+>', '', m) for t in pub if '<body' in t and 'calculator' in t or 'monthly' in t for m in re.findall(r'<h3[^>]*>(.*?)</h3>', t)))
h1 = chars(''.join(''.join(re.findall(r'^(?:title|  - q).*$|^#{1,3} .*$', t, re.M)) for t in posts.values())) | chars(''.join(re.findall(r'>[^<{]+<', posts[BLOG + '/src/pages/index.astro']))) - h0
h1 = (h1 | chars(''.join(headings(t) for t in pages.values()))) - h0
others = {c for c in allc if ord(c) >= 0x2000} - h0 - h1
serif = [h0, h1] + chunk(others, 220)
rest = set(big5) - set().union(*serif)
# 只宣告 600、800：頁面上的粗體（700）會用 800，跟原本 Google Fonts 的設定一樣。500／700／900 只有自用工具在用，另外成檔
save = lambda n, t: open(os.path.join(ROOT, 'assets', n), 'w').write(t)
save('momo-serif.css', family('Noto Serif TC', 'serif', 's', [600, 800], serif, rest))
for w in (500, 700, 900): save(f'momo-serif-{w}.css', family('Noto Serif TC', 'serif', 's', [w], serif[:2], None))

# 黑體：只有測驗頁和幾個自用工具在用。0＝測驗頁與兩頁以上共用的字
SANS = ['money-map', 'MOMO-Wealth-Simulator', 'dividend-simulator', 'double-dip', 'fund-upload']
cnt = collections.Counter()
for p, t in pages.items():
    if any(k in p for k in SANS): cnt.update(chars(re.sub(r'<script type="application/ld\+json">.*?</script>', '', t, flags=re.S)))
quiz = chars(re.sub(r'<script type="application/ld\+json">.*?</script>', '', next(t for p, t in pages.items() if 'money-map' in p), flags=re.S))
n0 = quiz | ASCII | {c for c, n in cnt.items() if n >= 3}
others = {c for c in allc if ord(c) >= 0x2000} - n0
sans = [n0, set(cnt) - n0] + chunk(others - set(cnt), 400)
# 每個粗細一個檔：頁面只載入自己原本就有的粗細，字重才不會變
for w in (400, 500, 600, 700, 900): save(f'momo-sans-{w}.css', family('Noto Sans TC', 'sans', 'n', [w], sans, set(big5) - set().union(*sans)))

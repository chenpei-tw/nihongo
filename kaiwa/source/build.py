# 把 src/*.txt 解析成網站資料 data.js，並輸出錄音清單 tts.json
import json, re, sys, os

BASE = os.path.dirname(os.path.abspath(__file__))
KANJI = r'[々〆ヵヶ㐀-鿿豈-﫿]'
RUBY = re.compile(r'(' + KANJI + r'+)\{([^}]+)\}')
NUM = set('一二三四五六七八九十百千万何')
FORCE_READING = {'明日', '水', '何', '十分'}  # 這些詞錄音時改用讀音，避免 TTS 唸錯
errors = []

def check(s, where):
    # 檢查：大括號成對、讀音全是假名、標記前一定有漢字
    for m in re.finditer(r'\{([^}]*)\}', s):
        start = m.start()
        if start == 0 or not re.match(KANJI, s[start-1]):
            errors.append(f'{where}: 讀音前面沒有漢字 → {s}')
        if not re.fullmatch(r'[ぁ-ゖー]+', m.group(1)):
            errors.append(f'{where}: 讀音不是平假名 {m.group(1)}')
    if s.count('{') != s.count('}'):
        errors.append(f'{where}: 大括號不成對')

def plain(s):
    return RUBY.sub(r'\1', s)

def tts_text(s):
    # 含數字漢字或易誤讀的詞 → 用讀音；其他保留漢字讓語調自然
    def rep(m):
        k, r = m.group(1), m.group(2)
        if any(c in NUM for c in k) or k in FORCE_READING:
            return r
        return k
    return RUBY.sub(rep, s)

tts = []  # [audio_id, text]

# ---------- 對話 ----------
dialogs = []
cur = None
for n, raw in enumerate(open(os.path.join(BASE, 'src/dialogues.txt'), encoding='utf-8'), 1):
    line = raw.strip()
    if not line or line.startswith('# 格式') or line.startswith('# 行') or line.startswith('# @'):
        continue
    if line.startswith('# d'):
        p = [x.strip() for x in line[2:].split('|')]
        cur = dict(id=p[0], cat=p[1], title=p[2], grammar=p[3].split(','), desc=p[4], lines=[])
        dialogs.append(cur)
        continue
    if line.startswith('@'):
        cur['lines'].append(dict(scene=line[1:].strip()))
        continue
    sp, rest = line.split(':', 1)
    p = [x.strip() for x in rest.split(' | ')]
    jp, zh = p[0], p[1]
    note = p[2] if len(p) > 2 else ''
    check(jp, f'對話 {cur["id"]} 第{n}行')
    idx = sum(1 for l in cur['lines'] if 'jp' in l) + 1
    aid = f'{cur["id"]}-{idx:02d}'
    fixed = note.startswith('固定句')
    if fixed:
        note = note[len('固定句'):].lstrip('：:')
    cur['lines'].append(dict(s=sp.strip(), jp=jp, zh=zh, note=note, fixed=fixed, a=aid))
    tts.append([aid, tts_text(jp)])

# ---------- 文法 ----------
grammar = []
g = None
for n, raw in enumerate(open(os.path.join(BASE, 'src/grammar.txt'), encoding='utf-8'), 1):
    line = raw.strip()
    if not line or line.startswith('# '):
        continue
    if line.startswith('## '):
        p = [x.strip() for x in line[3:].split('|')]
        g = dict(id=p[0], level=p[1], title=p[2], mean=p[3], form='', desc='', ex=[], q=[])
        grammar.append(g)
        continue
    key, val = line.split(':', 1)
    val = val.strip()
    if key in ('form', 'desc'):
        check(val, f'文法 {g["id"]} {key}')
        g[key] = val
    elif key == 'ex':
        jp, zh = [x.strip() for x in val.split(' | ')]
        check(jp, f'文法 {g["id"]} 例句')
        aid = f'{g["id"]}-e{len(g["ex"])+1}'
        g['ex'].append(dict(jp=jp, zh=zh, a=aid))
        tts.append([aid, tts_text(jp)])
    elif key == 'q':
        p = [x.strip() for x in val.split(' | ')]
        if len(p) != 6:
            errors.append(f'文法 {g["id"]} 題目欄位數 {len(p)}：{val}')
            continue
        for x in p[:5]:
            check(x, f'文法 {g["id"]} 題目')
        g['q'].append(dict(q=p[0], opts=p[1:5], exp=p[5]))

gids = {x['id'] for x in grammar}
for d in dialogs:
    for x in d['grammar']:
        if x not in gids:
            errors.append(f'對話 {d["id"]} 連到不存在的文法 {x}')
for x in grammar:
    x['dialogs'] = [d['id'] for d in dialogs if x['id'] in d['grammar']]

# ---------- 單字 ----------
vocab = []
cat = sub = None
seen = {}
for n, raw in enumerate(open(os.path.join(BASE, 'src/vocab.txt'), encoding='utf-8'), 1):
    line = raw.strip()
    if not line or line.startswith('# '):
        continue
    if line.startswith('## '):
        cat, sub = [x.strip() for x in line[3:].split('|')]
        continue
    p = [x.strip() for x in line.split('|')]
    if len(p) != 5:
        errors.append(f'單字第{n}行欄位數 {len(p)}：{line}')
        continue
    w, r, zh, ex, exzh = p
    if w in seen:
        errors.append(f'單字重複：{w}（第{seen[w]}行、第{n}行）')
    seen[w] = n
    if not re.fullmatch(r'[ぁ-ゖァ-ヺー〜]+', r):
        errors.append(f'單字 {w} 讀音含非假名：{r}')
    check(ex, f'單字 {w} 例句')
    vid = f'v{len(vocab)+1:03d}'
    vocab.append(dict(id=vid, cat=cat, sub=sub, w=w, r=r, zh=zh, ex=ex, exzh=exzh))
    tts.append([vid + 'w', r])
    tts.append([vid + 'e', tts_text(ex)])

if errors:
    print('\n'.join(errors))
    sys.exit(1)

data = dict(dialogs=dialogs, grammar=grammar, vocab=vocab)
os.makedirs(os.path.join(BASE, 'site'), exist_ok=True)
with open(os.path.join(BASE, 'site/data.js'), 'w', encoding='utf-8') as f:
    f.write('window.DATA=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
json.dump(tts, open(os.path.join(BASE, 'tts.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(f'對話 {len(dialogs)} 段／{sum(1 for d in dialogs for l in d["lines"] if "jp" in l)} 句；'
      f'文法 {len(grammar)} 個／練習 {sum(len(x["q"]) for x in grammar)} 題；單字 {len(vocab)} 個；音檔 {len(tts)} 個')

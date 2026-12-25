"""Builds the dictionary of root words the app offers for download.

  packs/strongs.dictionary     a zip holding dictionary.db
  packs/dictionaries.json      the list the app reads (host both next to the Bible packs)

dictionary.db:
  meta(key, value)                                id, format, pack_version, name, abbr, licence, source
  words(num, word, sound, say, origin, meaning, kjv, uses)
        num: "H7225" or "G26"; word: in Hebrew or Greek letters; sound: in ours; say: how to pronounce it; origin, meaning, kjv: Strong's words;
        uses: the IDs of the verses that have it, "10,20,350"
  verses(id, words)                               verse ID -> "0:16:H7225;17:20:H430": which characters of the KJV's text are which word;
                                                  "21:28:H853,H1254" when they are several

The sources are fetched once into tools/sources, which is not committed:
  James Strong's dictionaries (1890, 1894; public domain), JSON edition of Open Scriptures (CC BY-SA)
  which word is which: the SWORD module KJV of the CrossWire Bible Society (GPL)
  how to say the Greek words: the SWORD module StrongsGreek (public domain)
That is why this is a download with its own licence and not a part of the app.

Usage:  python build_strongs.py
"""
import difflib
import hashlib
import html
import json
import os
import re
import sqlite3
import struct
import zipfile
import zlib

from build_commentaries import CATALOG_BASE, OUT, SWORD, Verses, fetch, read_sword

FORMAT = 1            # bump when the schema changes (the app refuses newer formats)
PACK_VERSION = 1
OPEN_SCRIPTURES = 'https://raw.githubusercontent.com/openscriptures/strongs/master/{0}/strongs-{0}-dictionary.js'
INFO = dict(id='strongs', name="Strong's Hebrew and Greek Dictionaries", abbr="Strong's",
            licence="James Strong's text: public domain. JSON edition: Open Scriptures, CC BY-SA. Word numbers of the KJV: CrossWire Bible Society, GPL.",
            source='github.com/openscriptures/strongs; SWORD modules KJV 3.1 and StrongsGreek 2.0, crosswire.org')
OBJECT = 'H853'         # only marks the object of a verb and is not translated: left out beside the word that is
TOKEN = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def tidy(s):
    s = re.sub(r'\[idiom\]\s*', '', s or '').replace('{', '').replace('}', '').replace('[phrase]', '+')
    s = re.sub(r'\b([HG])0+(\d)', r'\1\2', s)
    return re.sub(r'\s+', ' ', s).strip(' ;')


def entries():
    """{num: (word, sound, origin, meaning, kjv)}"""
    out = {}
    for name in ('hebrew', 'greek'):
        with open(fetch(OPEN_SCRIPTURES.format(name), f'strongs-{name}.js'), encoding='utf-8') as f:
            text = f.read()
        text = text[text.index('= {') + 2:]
        for num, e in json.loads(text[:text.rindex('}') + 1]).items():
            out[num] = (e.get('lemma', ''), e.get('xlit') or e.get('translit') or '', e.get('pron', ''), tidy(e.get('derivation')), tidy(e.get('strongs_def')),
                        tidy(e.get('kjv_def')).rstrip('.'))
    return out


def greek_sounds():
    """{"G26": "ag-ah'-pay"}"""
    with zipfile.ZipFile(fetch(SWORD + 'StrongsGreek.zip', 'StrongsGreek.zip')) as z:
        idx, dat, zdx, zdt = (z.read(f'modules/lexdict/zld/strongsgreek/dict.{e}') for e in ('idx', 'dat', 'zdx', 'zdt'))
    out, blocks = {}, {}
    for i in range(len(idx) // 8):
        at, size = struct.unpack_from('<II', idx, i * 8)
        key, rest = re.split(rb'\r?\n', dat[at:at + size], maxsplit=1)
        if not key.isdigit():
            continue
        block, n = struct.unpack('<II', rest[:8])
        if block not in blocks:
            o, l = struct.unpack_from('<II', zdx, block * 8)
            blocks[block] = zlib.decompress(zdt[o:o + l])
        o, l = struct.unpack_from('<II', blocks[block], 4 + n * 8)
        m = re.search(r'<pron[^>]*>\{?([^<}]*)', blocks[block][o:o + l].decode('utf-8', 'replace'))
        if m:
            out[f'G{int(key)}'] = m[1].strip()
    return out


def tagged(osis):
    """The verse's words, each with the numbers of what it translates: [(word, group, nums)]; words of one group belong together."""
    osis = re.sub(r'<note\b.*?</note>', '', osis, flags=re.S)
    out, group, nums, stack = [], 0, (), []
    for part in re.split(r'(<[^>]+>)', osis):
        if part.startswith('<w '):
            group += 1
            lemma = re.search(r'lemma="([^"]*)"', part)
            nums = tuple(dict.fromkeys(f'{a}{int(b)}' for a, b in re.findall(r'strong:([HG])0*(\d+)', lemma[1] if lemma else '')))
            nums = tuple(n for n in nums if n != OBJECT) or nums
        elif part == '</w>':
            nums = ()
        elif not part.startswith('<'):
            out += [(w, group, nums) for w in TOKEN.findall(html.unescape(part))]
    return out


def align(text, words):
    """[(start, end, nums)] in [text], which may spell or divide a word differently from the module."""
    here = [(m[0], m.start(), m.end()) for m in TOKEN.finditer(text)]
    a, b = [w.lower() for w, *_ in here], [w.lower() for w, *_ in words]
    pairs = []
    if a == b:
        pairs = [(i, i) for i in range(len(a))]
    else:
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == 'equal' or op == 'replace' and i2 - i1 == j2 - j1:
                pairs += zip(range(i1, i2), range(j1, j2))
            elif op == 'replace':
                pairs += [(i, min(j1 + i - i1, j2 - 1)) for i in range(i1, i2)]
    out = []
    for i, j in pairs:
        _, group, nums = words[j]
        if not nums:
            continue
        if out and out[-1][3] == group:
            out[-1][1] = here[i][2]
        else:
            out.append([here[i][1], here[i][2], nums, group])
    return [(s, e, n) for s, e, n, _ in out], len(pairs), len(here)


def main():
    vs = Verses()
    db = sqlite3.connect(os.path.join(OUT, 'en-kjv.db'))
    texts = dict(db.execute('SELECT id, text FROM verses'))
    db.close()
    said = {}
    for (b, c, v), osis in read_sword('KJV', False, vs).items():
        if c and v:
            said.setdefault(vs.id(b, c, v), []).append((v, osis))
        elif c and b == 19 and '<title' in osis:                # a psalm's own heading, which the app has in its first verse
            said.setdefault(vs.id(b, c, 1), []).append((0, osis))
    known, say = entries(), greek_sounds()
    verses, uses, matched, total = [], {}, 0, 0
    for vid, parts in sorted(said.items()):
        spans, m, n = align(texts[vid], [w for i, (_, o) in enumerate(sorted(parts)) for w in tagged(o.replace('<w ', f'<w n="{i}" '))])
        matched, total = matched + m, total + n
        spans = [(s, e, [x for x in nums if x in known]) for s, e, nums in spans]
        spans = [x for x in spans if x[2]]
        if spans:
            verses.append((vid, ';'.join(f"{s}:{e}:{','.join(nums)}" for s, e, nums in spans)))
        for *_, nums in spans:
            for x in nums:
                uses.setdefault(x, []).append(vid)
    assert matched / total > 0.99, (matched, total)

    path = os.path.join(OUT, 'dictionary.db')
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.executescript('''
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE words(num TEXT PRIMARY KEY, word TEXT NOT NULL, sound TEXT NOT NULL, say TEXT NOT NULL, origin TEXT NOT NULL, meaning TEXT NOT NULL,
                           kjv TEXT NOT NULL, uses TEXT NOT NULL) WITHOUT ROWID;
        CREATE TABLE verses(id INTEGER PRIMARY KEY, words TEXT NOT NULL);
    ''')
    db.executemany('INSERT INTO meta VALUES(?,?)', [(k, str(v)) for k, v in dict(INFO, format=FORMAT, pack_version=PACK_VERSION, lang='en').items()])
    db.executemany('INSERT INTO words VALUES(?,?,?,?,?,?,?,?)', [
        (num, word, sound, pron or say.get(num, ''), origin, meaning, kjv, ','.join(map(str, dict.fromkeys(uses.get(num, [])))))
        for num, (word, sound, pron, origin, meaning, kjv) in known.items()])
    db.executemany('INSERT INTO verses VALUES(?,?)', verses)
    db.commit()
    db.execute('VACUUM')
    db.close()
    packed = os.path.join(OUT, 'strongs.dictionary')
    with zipfile.ZipFile(packed, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(path, 'dictionary.db')
    size = os.path.getsize(path)
    os.remove(path)
    with open(packed, 'rb') as f:
        data = f.read()
    entry = dict(id=INFO['id'], name=INFO['name'], abbr=INFO['abbr'], language='English', lang='en', pack_version=PACK_VERSION, format=FORMAT,
                 licence=INFO['licence'], size=len(data), sha256=hashlib.sha256(data).hexdigest(), url=CATALOG_BASE + 'strongs.dictionary')
    with open(os.path.join(OUT, 'dictionaries.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'format': FORMAT, 'dictionaries': [entry]}, f, ensure_ascii=False, indent=1)
    print(f'strongs: {len(known)} words, {len(uses)} of them used, in {len(verses)} verses; {matched} of {total} words of the text matched; '
          f'{size / 1048576:.1f} MB, {len(data) / 1048576:.1f} MB zipped')


if __name__ == '__main__':
    main()

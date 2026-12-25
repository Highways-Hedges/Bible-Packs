"""Builds the commentaries the app offers for download.

  packs/<id>.commentary     a zip holding commentary.db
  packs/commentaries.json   the list the app reads (host both next to the Bible packs)

Each commentary is one SQLite database:

  meta(key, value)                  id, format, pack_version, name, abbr, author, licence, source
  entries(id, title, text)          text is deflated UTF-8: paragraphs a blank line apart, with only
                                    <h>, <b> and <i> for marks, and &amp; &lt; &gt; for those three signs
  spans(entry, first, last)         the verses an entry is on, as verse IDs of the app (see study_data.py)

The sources are public domain. They are fetched once into tools/sources, which is not committed:

  Adam Clarke and Matthew Henry    the SWORD modules Clarke and MHC of the CrossWire Bible Society
  John Gill                        the Free Use Bible API (bible.helloao.org), dataset john-gill
  Isaac Newton                     Project Gutenberg ebook 16878

Usage:  python build_commentaries.py [ids...]      (no ids = all)
"""
import hashlib
import json
import os
import re
import sqlite3
import struct
import sys
import urllib.request
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
SOURCES = os.path.join(HERE, 'sources')
OUT = os.path.join(APP, 'packs')
KJV = os.path.join(OUT, 'en-kjv.db')

FORMAT = 1            # bump when the schema changes (the app refuses newer formats)
PACK_VERSION = 1      # bump to offer an update of a commentary's content
CATALOG_BASE = 'https://raw.githubusercontent.com/Highways-Hedges/Bible-Packs/main/'   # as in build_packs.py

SWORD = 'https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/'
GILL = 'https://bible.helloao.org/api/c/john-gill/complete.simple.json'
GUTENBERG = 'https://www.gutenberg.org/cache/epub/16878/pg16878.txt'

DANIEL, REVELATION = 27, 66
# The chapters of Newton's book, in order, and the passages each one treats: (book, chapter, verse, chapter, verse).
# The first two of each part introduce the whole book, and stand at its head.
NEWTON = [
    [(DANIEL, 1, 1, 1, 1)],                                  # the compilers of the Old Testament
    [(DANIEL, 1, 1, 1, 1)],                                  # the prophetic language
    [(DANIEL, 2, 31, 2, 45)],                                # the image of four metals
    [(DANIEL, 7, 1, 7, 28)],                                 # the four beasts
    [(DANIEL, 2, 40, 2, 43)],                                # the feet of iron and clay
    [(DANIEL, 7, 7, 7, 8), (DANIEL, 7, 23, 7, 24)],          # the ten horns
    [(DANIEL, 7, 8, 7, 8), (DANIEL, 7, 20, 7, 25)],          # the eleventh horn
    [(DANIEL, 7, 25, 7, 27)],                                # its power to change times and laws
    [(DANIEL, 8, 1, 8, 27)],                                 # the ram and the he-goat
    [(DANIEL, 9, 24, 9, 27)],                                # the seventy weeks
    [(DANIEL, 9, 24, 9, 27)],                                # the times of the birth and passion of Christ
    [(DANIEL, 10, 1, 11, 35)],                               # the scripture of truth
    [(DANIEL, 11, 36, 11, 39)],                              # the king who did according to his will
    [(DANIEL, 11, 38, 11, 39)],                              # the Mahuzzims
    [(REVELATION, 1, 1, 1, 20)],                             # when the Apocalypse was written
    [(REVELATION, 4, 1, 8, 13)],                             # the law of Moses and the worship of the temple
    [(REVELATION, 8, 1, 17, 18)],                            # its relation to Daniel, and its subject
]

COMMENTARIES = {
    'clarke': dict(name="Commentary and Critical Notes on the Bible", abbr='Clarke', author='Adam Clarke', year='1810 to 1826',
                   licence='Public domain', source='SWORD module Clarke 2.0, CrossWire Bible Society; text from Wikisource'),
    'henry': dict(name="Commentary on the Whole Bible", abbr='Henry', author='Matthew Henry', year='1706 to 1721',
                  licence='Public domain', source='SWORD module MHC 2.2, CrossWire Bible Society; text from the Christian Classics Ethereal Library'),
    'gill': dict(name="Exposition of the Entire Bible", abbr='Gill', author='John Gill', year='1746 to 1763',
                 licence='Public domain', source='Free Use Bible API, bible.helloao.org'),
    'newton': dict(name="Observations upon the Prophecies of Daniel, and the Apocalypse of St. John", abbr='Newton', author='Isaac Newton', year='1733',
                   licence='Public domain', source='Project Gutenberg ebook 16878'),
}


def fetch(url, name):
    os.makedirs(SOURCES, exist_ok=True)
    path = os.path.join(SOURCES, name)
    if not os.path.exists(path):
        print('  fetching', url)
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})) as r, open(path + '.part', 'wb') as f:
            f.write(r.read())
        os.replace(path + '.part', path)
    return path


class Verses:
    """The verse IDs of the app, by book, chapter and verse of the King James Version."""

    def __init__(self):
        db = sqlite3.connect(KJV)
        self.ids, self.counts = {}, {}
        for vid, b, c, v, v2 in db.execute('SELECT id, b, c, v, v2 FROM verses ORDER BY id'):
            for n in range(v, (v2 or v) + 1):
                self.ids[b, c, n] = vid
            self.counts.setdefault(b, {})[c] = max(self.counts.get(b, {}).get(c, 0), v2 or v)
        self.books = sorted(self.counts)
        db.close()

    def id(self, b, c, v):
        return self.ids[b, c, min(v, self.counts[b][c])]


# ---- SWORD ------------------------------------------------------------------------------------

def read_sword(module, wide, vs):
    """{(book, chapter, verse): text} of a zCom (wide: zCom4) module. Chapter 0 is a book's introduction, verse 0 a chapter's."""
    with zipfile.ZipFile(fetch(SWORD + module + '.zip', module + '.zip')) as z:
        files = {os.path.basename(n): z.read(n) for n in z.namelist() if '/modules/' in '/' + n}
    out, rec = {}, 12 if wide else 10
    for part, books in (('ot', vs.books[:39]), ('nt', vs.books[39:])):
        bzs, bzv, bzz = (files[f'{part}.{ext}'] for ext in ('bzs', 'bzv', 'bzz'))
        keys = [None, None]                      # the headings of the module and of the testament
        for b in books:
            keys.append((b, 0, 0))
            for c in sorted(vs.counts[b]):
                keys += [(b, c, v) for v in range(0, vs.counts[b][c] + 1)]
        assert len(bzv) // rec >= len(keys), (module, part)
        held = (None, b'')
        for i, key in enumerate(keys):
            if key is None:
                continue
            block, start, size = struct.unpack_from('<III' if wide else '<IIH', bzv, i * rec)
            if not size:
                continue
            if held[0] != block:
                off, length, _ = struct.unpack_from('<III', bzs, block * 12)
                held = (block, zlib.decompress(bzz[off:off + length]))
            out[key] = held[1][start:start + size].decode('utf-8')
    return out


MARKS = {'bold': 'b', 'super': 'b', 'italic': 'i'}


def from_osis(text):
    """(title, text) in the app's few marks."""
    text = re.sub(r'<note\b.*?</note>', '', text, flags=re.S)
    text = re.sub(r'<title\b[^>]*>(.*?)</title>', lambda m: '\n\n<h>' + re.sub(r'<[^>]+>', '', m[1]).strip() + '</h>\n\n', text, flags=re.S)

    def hi(m):
        mark = MARKS.get(m[1])
        return f'<{mark}>{m[2]}</{mark}>' if mark else m[2]
    for _ in range(3):                           # a mark may hold another
        text = re.sub(r'<hi type="([^"]*)">((?:(?!<hi\b).)*?)</hi>', hi, text, flags=re.S)
    text = re.sub(r'<l\b[^>]*\beID[^>]*/>', '\n', text)              # the end of a line of verse
    text = re.sub(r'<(?:div|lg|chapter)\b[^>]*/>', '\n\n', text)
    text = re.sub(r'<(?!/?[hbi]>)[^>]*>', '', text)                   # references keep their words
    paras = [re.sub(r'[ \t]+', ' ', '\n'.join(l.strip() for l in p.split('\n') if l.strip())).strip() for p in re.split(r'\n\s*\n', text)]
    paras = [p for p in paras if re.sub(r'<[^>]+>', '', p).strip()]
    title = next((re.sub(r'<[^>]+>', '', p) for p in paras if p.startswith('<h>')), '')
    return title, '\n\n'.join(paras)


def sword_entries(module, wide, vs):
    """Entries in the order of the Bible. A text that stands on several verses in a row is one entry on all of them."""
    raw = read_sword(module, wide, vs)
    entries = []
    for key in sorted(raw):
        b, c, v = key
        first = vs.id(b, max(c, 1), max(v, 1))   # an introduction stands on the first verse of what it introduces
        if entries and entries[-1][0] == raw[key] and c and v:
            entries[-1][2] = first
            continue
        entries.append([raw[key], first, first, not (c and v)])
    out = []
    for text, first, last, introduces in entries:
        title, body = from_osis(text)
        if body:
            out.append((title or ('Introduction' if introduces else ''), body, [(first, last)]))
    return out


# ---- Gill -------------------------------------------------------------------------------------

def gill_text(text):
    """Paragraphs in the app's marks. The words he explains, which he ends with four dots, are bold."""
    text = re.sub(r'\s*Next: [\w ]+ Chapter \d+\s*$', '', text)
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    paras = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n', text)]
    paras = [re.sub(r'^(.{1,300}?)[,;:]?\.{4}', r'<b>\1.</b>', p) for p in paras if p]
    return '\n\n'.join(f'<h>{p}</h>' if re.fullmatch(r'INTRODUCTION TO [\w ]+', p) else p for p in paras)


def gill_entries(vs):
    with open(fetch(GILL, 'gill.json'), encoding='utf-8') as f:
        books = json.load(f)['books']
    out = []
    for b, book in enumerate(books, 1):
        intro = gill_text(book.get('introduction') or '')
        if intro:
            out.append(('Introduction', intro, [(vs.id(b, 1, 1),) * 2]))
        for chapter in book['chapters']:
            c = int(chapter['chapter']['number'])
            for v in chapter['chapter']['content']:
                body = gill_text(v['text'])
                if len(re.sub(r'<h>.*?</h>', '', body).strip()) > 3 and body != 'See Chapter Introduction':   # nothing but a heading
                    out.append(('', body, [(vs.id(b, c, v['number']),) * 2]))
    return out


# ---- Newton -----------------------------------------------------------------------------------

def italics(text):
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return re.sub(r'_([^_\n]+)_', r'<i>\1</i>', text).replace('_', '')


def newton_entries(vs):
    with open(fetch(GUTENBERG, 'newton.txt'), encoding='utf-8-sig') as f:
        lines = f.read().replace('\r', '').split('\n')
    end = next(i for i, l in enumerate(lines) if l.startswith('*** END OF'))
    starts = [i for i, l in enumerate(lines[:end]) if re.fullmatch(r'CHAP\. [IVX]+\.', l.strip())]
    assert len(starts) == len(NEWTON), len(starts)
    out = []
    for n, (at, passages) in enumerate(zip(starts, NEWTON)):
        chunk = lines[at + 1:starts[n + 1] if n + 1 < len(starts) else end]
        cut = next((i for i, l in enumerate(chunk) if l.startswith(('PART ', '_The end of the first Part', 'FINIS', '_FINIS'))), len(chunk))
        paras = [' '.join(l.strip() for l in p.split('\n')) for p in re.split(r'\n\s*\n', '\n'.join(chunk[:cut]))]
        paras = [p for p in paras if p.strip() and not re.fullmatch(r'[* ]+', p)]
        title = re.sub(r'\.$', '', paras[0].replace('_', '')).strip()
        part = 'Daniel' if passages[0][0] == DANIEL else 'The Apocalypse'
        body = [f'<h>{italics(title)}</h>'] + [f'<h>{italics(p)}</h>' if p.startswith('Notes to Chap') else italics(p) for p in paras[1:]]
        out.append((f'{part}: {title}', '\n\n'.join(body), [(vs.id(b, c1, v1), vs.id(b, c2, v2)) for b, c1, v1, c2, v2 in passages]))
    return out


# ---- Writing ----------------------------------------------------------------------------------

def write(cid, entries):
    info = COMMENTARIES[cid]
    path = os.path.join(OUT, cid + '.commentary.db')
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.executescript('''
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE entries(id INTEGER PRIMARY KEY, title TEXT NOT NULL, text BLOB NOT NULL);
        CREATE TABLE spans(entry INTEGER NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL);
    ''')
    meta = dict(info, id=cid, format=FORMAT, pack_version=PACK_VERSION, lang='en')
    db.executemany('INSERT INTO meta VALUES(?,?)', [(k, str(v)) for k, v in meta.items()])
    for i, (title, text, spans) in enumerate(entries, 1):
        deflate = zlib.compressobj(9, zlib.DEFLATED, -15)            # raw deflate, as java.util.zip.Inflater(true) reads it
        db.execute('INSERT INTO entries VALUES(?,?,?)', (i, title, deflate.compress(text.encode('utf-8')) + deflate.flush()))
        db.executemany('INSERT INTO spans VALUES(?,?,?)', [(i, a, b) for a, b in spans])
    db.execute('CREATE INDEX spans_first ON spans(first)')
    db.commit()
    db.execute('VACUUM')
    db.close()
    packed = os.path.join(OUT, cid + '.commentary')
    with zipfile.ZipFile(packed, 'w', zipfile.ZIP_STORED) as z:      # the text is deflated already
        z.write(path, 'commentary.db')
    os.remove(path)
    with open(packed, 'rb') as f:
        data = f.read()
    print(f'  {cid}: {len(entries)} entries, {len(data) / 1048576:.1f} MB')
    return dict(id=cid, name=info['name'], abbr=info['abbr'], author=info['author'], language='English', lang='en',
                pack_version=PACK_VERSION, format=FORMAT, licence=info['licence'], size=len(data),
                sha256=hashlib.sha256(data).hexdigest(), url=CATALOG_BASE + cid + '.commentary')


def main(ids):
    vs = Verses()
    builders = {
        'clarke': lambda: sword_entries('Clarke', False, vs),
        'henry': lambda: sword_entries('MHC', True, vs),
        'gill': lambda: gill_entries(vs),
        'newton': lambda: newton_entries(vs),
    }
    cat_path = os.path.join(OUT, 'commentaries.json')
    catalog = {}
    if os.path.exists(cat_path):
        with open(cat_path, encoding='utf-8') as f:
            catalog = {c['id']: c for c in json.load(f)['commentaries']}
    for cid in ids or COMMENTARIES:
        catalog[cid] = write(cid, builders[cid]())
    with open(cat_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'format': FORMAT, 'commentaries': [catalog[k] for k in COMMENTARIES if k in catalog]}, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])

"""Write the Final Award of the Brcko Arbitral Tribunal (5 March 1999) as reference text.

    python -X utf8 tools/constitution/brcko.py <download dir> <out dir> [--check]

Downloads the page of the Office of the High Representative carrying the Final Award (SOURCE), keeps its sha256 in
the output, and writes one Markdown file per part of the award: front.md (title, parties, contents), one file per
section (section-01.md ... section-10.md, headed as printed, e.g. "I. THE ISSUE BEFORE THE TRIBUNAL"), signatures.md
(the place, date and arbitrators), notes.md (the award's footnotes; references in the text are written [^n]) and
annex.md. Paragraphs are the page's paragraphs and list items. --check compares every paragraph, ignoring
whitespace, with the page's text and prints "N/N match". Amendment I to the Constitution (Article VI.4) refers to
this award.
"""
import hashlib, html, os, re, sys, urllib.request

SOURCE = 'https://www.ohr.int/final-award/'


def blocks(fragment):
    out = []
    for m in re.finditer(r'<(h\d|p|li)\b[^>]*>(.*?)</\1>', fragment, flags=re.S):
        x = m.group(2)
        x = re.sub(r'<a href="#_ftn(\d+)"[^>]*>\d*</a>', r'[^\1]', x)        # reference in the text
        x = re.sub(r'<a href="#_ftnref(\d+)"[^>]*>\d*</a>\s*', r'[^\1]: ', x)  # the note itself
        x = re.sub(r'<br\s*/?>', '\n', x)
        x = html.unescape(re.sub(r'<[^>]+>', '', x))
        x = '\n'.join(re.sub(r'[ \t\xa0]+', ' ', l).strip() for l in x.split('\n')).strip()
        if x and x != '[^1]:':
            out.append((m.group(1), x))
    return out


def build(page):
    i = page.find('entry-content')
    j = page.find('</div><!-- .entry-content -->', i)
    bl = blocks(page[i:j])
    files, cur, name = {}, [], 'front.md'
    heads = 0

    def flush():
        if cur:
            files[name] = '\n\n'.join(cur) + '\n'

    for tag, x in bl:
        if tag.startswith('h') and re.match(r'^[A-H]\. ', x):         # sub-heading A., B., ... within a section
            cur.append('## ' + x)
            continue
        if tag.startswith('h') or x == 'ANNEX' and heads >= 10:
            flush()
            heads += 1
            name = 'section-%02d.md' % heads if x != 'ANNEX' else 'annex.md'
            cur = ['# ' + x]
            continue
        if x == 'Notes:':
            flush()
            name, cur = 'notes.md', ['# Notes']
            continue
        if re.match(r'^Robe(rt)? B\.', x) and name == 'section-10.md':
            flush()
            name, cur = 'signatures.md', ['# Signatures']
        cur.append(x)
    flush()
    return files


def norm(s):
    return re.sub(r'\s+', '', s)


def main():
    d, out = sys.argv[1], sys.argv[2]
    src = os.path.join(d, 'brcko-final-award.html')
    if not os.path.exists(src):
        req = urllib.request.Request(SOURCE, headers={'User-Agent': 'Mozilla/5.0'})
        open(src, 'wb').write(urllib.request.urlopen(req, timeout=60).read())
    raw = open(src, 'rb').read()
    print('sha256', hashlib.sha256(raw).hexdigest())
    page = raw.decode('utf-8')
    files = build(page)
    os.makedirs(out, exist_ok=True)
    for p, t in files.items():
        open(os.path.join(out, p), 'w', encoding='utf-8', newline='\n').write(t)
    print(len(files), 'files:', ' '.join(sorted(files)))
    if '--check' in sys.argv:
        plain = norm(html.unescape(re.sub(r'<[^>]+>', '', page)))
        ok = n = 0
        for p, t in files.items():
            for para in t.split('\n\n'):
                para = re.sub(r'^#+ ', '', para)
                para = re.sub(r'\[\^(\d+)\](: )?', r'\1', para)
                if para in ('Notes', 'Signatures'):
                    continue
                n += 1
                ok += norm(para) in plain
                if norm(para) not in plain:
                    print('MISMATCH', p, para[:80])
        print('%d/%d match' % (ok, n))


if __name__ == '__main__':
    main()

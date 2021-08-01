"""Write the European Convention on Human Rights (English) as reference text under international/.

    python -X utf8 tools/constitution/echr.py <download dir> <out dir> [--check]

Downloads the official text published by the European Court of Human Rights (SOURCE: the Convention as amended by
Protocols Nos. 11, 14 and 15, supplemented by Protocols Nos. 1, 4, 6, 7, 12, 13 and 16), checks its sha256 and
extracts its text with `pdftotext -enc UTF-8 -raw` (xpdf/poppler), which keeps the booklet's reading order. It
writes <out dir>/convention/ (preamble, one file per article, structure.md with the sections) and one folder per
protocol (protocol-01, protocol-04, ...), each with its preamble and articles, and the closing formulae.
--check compares every file with an independent extraction (pypdfium2, page by page and column by column),
after whitespace normalisation, and prints "N/N match". The README.md of the folder is written by the caller.
"""
import hashlib, os, re, subprocess, sys, urllib.request

SOURCE = 'https://www.echr.coe.int/documents/d/echr/convention_ENG'
SHA256 = 'f4608f7ed2d505de'  # prefix; the full digest is printed and recorded in README.md

DOCS = [  # (folder, first line of its title block, title)
    ('convention', 'Convention for the Protection', 'Convention for the Protection of Human Rights and Fundamental '
     'Freedoms (Rome, 4.XI.1950)'),
    ('protocol-01', 'Protocol', 'Protocol to the Convention (Paris, 20.III.1952)'),
    ('protocol-04', 'Protocol No. 4', 'Protocol No. 4 to the Convention (Strasbourg, 16.IX.1963)'),
    ('protocol-06', 'Protocol No. 6', 'Protocol No. 6 to the Convention (Strasbourg, 28.IV.1983)'),
    ('protocol-07', 'Protocol No. 7', 'Protocol No. 7 to the Convention (Strasbourg, 22.XI.1984)'),
    ('protocol-12', 'Protocol No. 12', 'Protocol No. 12 to the Convention (Rome, 4.XI.2000)'),
    ('protocol-13', 'Protocol No. 13', 'Protocol No. 13 to the Convention (Vilnius, 3.V.2002)'),
    ('protocol-16', 'Protocol No. 16', 'Protocol No. 16 to the Convention (Strasbourg, 2.X.2013)'),
]
PAGENO = re.compile(r'^\d{1,3}( \d{1,3})?$')


def paragraphs(lines):
    out = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if out and not re.match(r'^(\d+\.|\([a-z]+\)) |In witness whereof|Done at ', ln) and not out[-1].endswith((':', ';')):
            out[-1] += ('' if out[-1].endswith('-') and out[-1][-2:-1].isalpha() and out[-1][-4:-1] == 'non'
                        else ' ') + ln
        else:
            out.append(ln)
    return out


def split(text):
    lines = [l for l in text.split('\n') if not PAGENO.match(l.strip()) and l.strip() != '\f']
    lines = [l.replace('\f', '') for l in lines]
    back = max(i for i, l in enumerate(lines) if l.strip() == 'European Convention')   # back cover
    lines = lines[:back]
    # locate the documents (the Convention's title block; then each protocol heading line followed by "to the Convention")
    starts = []
    for i, l in enumerate(lines):
        if l.strip() == 'Convention for the Protection' and lines[i + 1].strip() == 'of Human Rights':
            starts.append(('convention', i))
        m = re.match(r'^Protocol( No\. (\d+))?$', l.strip())
        if m and lines[i + 1].strip().startswith('to the Convention'):
            starts.append(('protocol-%02d' % int(m.group(2) or 1), i))
    assert [s[0] for s in starts] == [d[0] for d in DOCS], starts
    files = {}
    for k, (folder, i) in enumerate(starts):
        end = starts[k + 1][1] if k + 1 < len(starts) else len(lines)
        block = lines[i:end]
        # title block ends at the place/date line
        t = next(j for j, l in enumerate(block) if re.search(r'\d+\.[IVX]+\.\d{4}$', l.strip()))
        heads = [j for j, l in enumerate(block) if re.match(r'^ARTICLE \d+$', l.strip())]
        files[folder + '/preamble.md'] = '# Preamble\n\n' + '\n\n'.join(paragraphs(block[t + 1:heads[0]])) + '\n'
        sections = []
        for n, j in enumerate(heads):
            stop = heads[n + 1] if n + 1 < len(heads) else len(block)
            body = block[j + 1:stop]
            # section headings sit between articles: "SECTION I" + its title
            for s, l in enumerate(body):
                if re.match(r'^SECTION [IVX]+$', l.strip()):
                    sections.append((l.strip(), body[s + 1].strip(), int(block[heads[n + 1]].split()[1])))
                    body = body[:s]
                    break
            num = int(block[j].split()[1])
            title, rest = body[0].strip(), body[1:]
            paras = paragraphs(rest)
            closing = []
            if n + 1 == len(heads):
                c = next((q for q, p in enumerate(paras) if p.startswith(('Done at', 'In witness whereof'))), None)
                if c is not None:
                    paras, closing = paras[:c], paras[c:]
            files['%s/article-%02d.md' % (folder, num)] = '# Article %d\n\n%s\n\n%s\n' % (num, title,
                                                                                           '\n\n'.join(paras))
            if closing:
                files[folder + '/closing.md'] = '# Closing formula\n\n' + '\n\n'.join(closing) + '\n'
        if sections:
            files[folder + '/structure.md'] = '# Structure\n\n' + '\n'.join(
                '%s – %s (from Article %d)' % s for s in sections) + '\n'
    return files


def flat(s):
    return re.sub(r'\s+', '', s.replace('\x02', '-').replace('￾', '-'))


def check(pdf, files):
    import pypdfium2
    d = pypdfium2.PdfDocument(pdf)
    cols = []
    for i in range(len(d)):
        pg = d[i]
        w, h = pg.get_size()
        tp = pg.get_textpage()
        cols += [tp.get_text_bounded(0, 0, w / 2, h), tp.get_text_bounded(w / 2, 0, w, h)]
    other = flat('\n'.join(re.sub(r'(?m)^\s*\d+\s*$', '', c) for c in cols))
    ok = 0
    for p, t in sorted(files.items()):
        body = re.sub(r'^# .*\n', '', t)
        if p.endswith('structure.md'):
            parts = [flat(x) for x in re.sub(r' \(from Article \d+\)', '', body).replace(' – ', '\n').split('\n')]
            if all(x in other for x in parts):
                ok += 1
            else:
                print('MISMATCH', p)
            continue
        if flat(body) in other:
            ok += 1
        else:
            a = flat(body)
            k = next(i for i in range(len(a)) if a[:i + 1] not in other)
            print('MISMATCH', p, a[max(0, k - 40):k + 20])
    print('%d/%d match' % (ok, len(files)))


def main():
    d, out = sys.argv[1], sys.argv[2]
    pdf = os.path.join(d, 'echr-convention-eng.pdf')
    if not os.path.exists(pdf):
        urllib.request.urlretrieve(SOURCE, pdf)
    sha = hashlib.sha256(open(pdf, 'rb').read()).hexdigest()
    print('sha256', sha)
    if not sha.startswith(SHA256):
        sys.exit('sha256 differs')
    text = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-raw', pdf, '-'], capture_output=True,
                          check=True).stdout.decode('utf-8')
    files = split(text)
    for p, t in files.items():
        os.makedirs(os.path.dirname(os.path.join(out, p)), exist_ok=True)
        open(os.path.join(out, p), 'w', encoding='utf-8', newline='\n').write(t)
    print(len(files), 'files')
    if '--check' in sys.argv:
        check(pdf, files)


if __name__ == '__main__':
    main()

"""Write the General Framework Agreement for Peace in Bosnia and Herzegovina and its Annexes 6 and 7 as reference text.

    python -X utf8 tools/constitution/gfap.py <download dir> <out dir> [--check]

Downloads the English text published by the OSCE (SOURCE; the Agreement initialled in Dayton on 21 November 1995
and signed in Paris on 14 December 1995, with its eleven annexes), checks its sha256 and extracts its text with
`pdftotext -enc UTF-8 -layout`. It writes three folders: framework-agreement/, annex-06-human-rights/ and
annex-07-refugees-and-displaced-persons/, each with preamble.md, one file per article (the article heading as
printed, e.g. "Article I: Fundamental Rights and Freedoms"), structure.md (chapters) where the text has chapters, and
signatures.md; Annex 6 also appendix.md (its list of human rights agreements). Lines are joined into paragraphs as
printed (blank lines separate paragraphs); a word broken across lines with a hyphen is joined. List numbers are kept
as the source prints them. --check compares each file, ignoring whitespace and hyphens, with the source text and
prints "N/N match". Annex 4 (the Constitution) is in constitution/.
"""
import hashlib, os, re, subprocess, sys, urllib.request

SOURCE = 'https://www.osce.org/sites/default/files/f/documents/e/0/126173.pdf'
SHA256 = '0948fe8c218106c5'
PARTS = [('framework-agreement', r'^The General Framework Agreement$', r'^Annexes$'),
         ('annex-06-human-rights', r'^Annex 6:$', r'^Annex 7:$'),
         ('annex-07-refugees-and-displaced-persons', r'^Annex 7:$', r'^Annex 8:$')]
ROMAN = {r: i for i, r in enumerate('I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX'.split(), 1)}


def paras(lines):
    out, cur = [], ''
    for ln in lines + ['']:
        s = ln.strip()
        if not s:
            if cur:
                out.append(cur)
            cur = ''
            continue
        if re.match(r'^(\d+\.|\([a-z]+\)|[a-z]\)|For the |Witnessed by|European Union Special|Appendix)', s) and cur:
            out.append(cur)
            cur = ''
        if cur.endswith('-') and cur[-2:-1].isalpha():
            cur = cur[:-1] + s
        else:
            cur = (cur + ' ' + s).strip()
    return out


def build(text):
    lines = text.replace('\f', '\n').split('\n')
    files = {}
    for folder, a, b in PARTS:
        i = next(k for k, l in enumerate(lines) if re.match(a, l.strip()))
        j = next(k for k, l in enumerate(lines) if k > i and re.match(b, l.strip()))
        block = lines[i:j]
        heads = [k for k, l in enumerate(block) if re.match(r'^Article [IVX]+(:|$)', l.strip())]
        chap = [(k, l.strip()) for k, l in enumerate(block) if re.match(r'^Chapter \w+:', l.strip())]
        title_end = next(k for k, l in enumerate(block) if l.strip().startswith(('The Republic of', 'The Republic')))
        title = ' '.join(l.strip() for l in block[:title_end] if l.strip())
        pre_end = min([heads[0]] + [k for k, _ in chap])
        files[folder + '/preamble.md'] = '# %s\n\n%s\n' % (title, '\n\n'.join(paras(block[title_end:pre_end])))
        if chap:
            st = []
            for k, c in chap:
                first = next(h for h in heads if h > k)
                st.append('%s (from %s)' % (c, block[first].strip().split(':')[0]))
            files[folder + '/structure.md'] = '# Structure\n\n' + '\n'.join(st) + '\n'
        for n, h in enumerate(heads):
            end = heads[n + 1] if n + 1 < len(heads) else len(block)
            body = block[h + 1:end]
            body = [l for l in body if not re.match(r'^Chapter \w+:', l.strip())]
            head = block[h].strip()
            if not head.endswith(':') and body and body[0].strip() and not re.match(r'^Article', head + ':') is None:
                pass
            # a heading wrapped onto a second line ("... International Moni-" / "tors")
            if head.endswith('-') and body and body[0].strip():
                head = head[:-1] + body[0].strip()
                body = body[1:]
            ps = paras(body)
            tail = []
            if n + 1 == len(heads):
                c = next((q for q, p in enumerate(ps) if p.startswith(('DONE at', 'For the '))), None)
                if c is not None:
                    ps, tail = ps[:c], ps[c:]
            num = ROMAN[re.match(r'^Article ([IVX]+)', head).group(1)]
            files['%s/article-%02d.md' % (folder, num)] = '# %s\n\n%s\n' % (head, '\n\n'.join(ps))
            if tail:
                app = next((q for q, p in enumerate(tail) if p.startswith('Appendix')), None)
                sig = tail if app is None else tail[:app]
                files[folder + '/signatures.md'] = '# Signatures\n\n' + '\n\n'.join(sig) + '\n'
                if app is not None:
                    files[folder + '/appendix.md'] = '# %s\n\n%s\n' % (tail[app], '\n\n'.join(tail[app + 1:]))
    return files


def flat(s):
    return re.sub(r'[\s\-]+', '', s)


def check(text, files):
    src = flat(text)
    ok = 0
    for p, t in sorted(files.items()):
        if p.endswith('structure.md'):
            parts = [flat(re.sub(r' \(from Article \w+\)$', '', l)) for l in t.split('\n')[2:] if l]
        else:
            parts = [flat(x) for x in re.sub(r'^# (Signatures\n)?', '', t).split('\n\n') if x.strip()]
        bad = [x for x in parts if x not in src]
        if bad:
            print('MISMATCH', p, bad[0][:80])
        else:
            ok += 1
    print('%d/%d match' % (ok, len(files)))


def main():
    d, out = sys.argv[1], sys.argv[2]
    pdf = os.path.join(d, 'gfap-osce.pdf')
    if not os.path.exists(pdf):
        urllib.request.urlretrieve(SOURCE, pdf)
    sha = hashlib.sha256(open(pdf, 'rb').read()).hexdigest()
    print('sha256', sha)
    if not sha.startswith(SHA256):
        sys.exit('sha256 differs')
    text = subprocess.run(['pdftotext', '-enc', 'UTF-8', '-layout', pdf, '-'], capture_output=True,
                          check=True).stdout.decode('utf-8')
    files = build(text)
    for p, t in files.items():
        os.makedirs(os.path.dirname(os.path.join(out, p)), exist_ok=True)
        open(os.path.join(out, p), 'w', encoding='utf-8', newline='\n').write(t)
    print(len(files), 'files')
    if '--check' in sys.argv:
        check(text, files)


if __name__ == '__main__':
    main()

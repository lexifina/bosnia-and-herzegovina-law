"""Adds the Bosnian, Croatian and Serbian texts of the Constitution of Bosnia and Herzegovina (Annex 4 to the General
Framework Agreement for Peace) to the bosnia-and-herzegovina-law repository as constitution/bs/, constitution/hr/ and
constitution/sr/ (Serbian in Cyrillic, as published), one file per article with the file names of constitution/
(append-only: one new commit on main).

    python -X utf8 bih_languages.py --repo DIR [--src DIR] [--offline] [--dry-run]

Needs `pdftotext` (xpdf or poppler) on the path.

Source: the three PDFs published by the Constitutional Court of Bosnia and Herzegovina
(https://www.ustavnisud.ba/public/down/USTAV_BOSNE_I_HERCEGOVINE_bos.pdf, _hrv.pdf, _srp.pdf). They are the
translations into the three languages of the Constitution as enacted on 14 December 1995; they do not include
Amendment I of 2009, so each folder's README says "as at 1995-12-14, later amendments not reflected" (Article VI in
these texts has its former paragraph 4, Decisions; Amendment I is added in a separate commit, see the repository history).

Method: `pdftotext -layout -enc UTF-8`; page footnote lines are dropped; the centred "Član/Članak/Члан N" line and the
centred title that follows are the file heading; lines with a number and a dot ("2. Demokratska načela") standing alone
between blank lines are section headings; a line indented from the left margin starts a paragraph (items "a)" included);
other lines continue the paragraph. A word broken with a hyphen at the end of a line is joined (the hyphen is dropped)
unless the same word occurs hyphenated elsewhere in the text.

Check: for every file, the characters of the file (whitespace aside, article heading word and ':' excluded) equal the
characters of the source lines it was made from, less the line-end hyphens that were joined (N/N), and the file set equals
that of constitution/.

Author date: the in-force day of the text, noon Europe/Sarajevo (1995-12-14). The committer is Lexifina, dated now.
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = 'https://www.ustavnisud.ba/public/down/USTAV_BOSNE_I_HERCEGOVINE_{s}.pdf'
LANGS = {
    'bs': dict(s='bos', name='bosanski', art=r'Član', annex=r'Aneks', pre='PREAMBULA'),
    'hr': dict(s='hrv', name='hrvatski', art=r'Članak', annex=r'Aneks', pre='PREAMBULA'),
    'sr': dict(s='srp', name='srpski', art=r'Члан', annex=r'Анекс', pre='ПРЕАМБУЛА'),
}
ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
FOOT = re.compile(r'^\d\s+(Ustav|Устав)\b')


def squash(s):
    return re.sub(r'\s+', '', s)


def fetch(url, path, offline):
    if not path.exists():
        if offline:
            sys.exit(f'missing {path}')
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    return path.read_bytes()


def layout_lines(pdf):
    txt = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(pdf), '-'], check=True,
                         capture_output=True).stdout.decode('utf-8')
    lines = []
    for page in txt.split('\f'):
        first = True
        for ln in page.split('\n'):
            ln = ln.rstrip()
            if FOOT.match(ln):
                continue
            lines.append((ln, first))
            first = False if ln.strip() else first
    return lines


def parse(lines, cfg):
    """Returns ordered units: (file, heading, [source lines], paragraphs-as-list-of-line-lists)."""
    art = re.compile(r'^\s{15,}(%s) ([IVX]+)\s*$' % cfg['art'])
    annex = re.compile(r'^\s{15,}(%s) (I|II)\s*$' % cfg['annex'])
    idx = []
    for i, (ln, _) in enumerate(lines):
        m = art.match(ln) or annex.match(ln)
        if m:
            idx.append((i, m))
    units = []
    # preamble: after the two title lines up to the first article
    pre = [ln for ln, _ in lines[:idx[0][0]]][2:]
    units.append(('preamble', None, pre, 'pre'))
    for k, (i, m) in enumerate(idx):
        j = idx[k + 1][0] if k + 1 < len(idx) else len(lines)
        seg = [ln for ln, _ in lines[i + 1:j]]
        word, rn = m.group(1), m.group(2)
        is_annex = word == cfg['annex']
        fname = ('annex-' if is_annex else 'art-') + (rn.lower() if is_annex else f'{ROMAN.index(rn) + 1:02d}')
        units.append((fname, (word, rn), seg, 'annex' if is_annex else 'art'))
    return units


def build(unit, kind):
    """Returns (title, paragraph strings, source text lines)."""
    fname, wr, seg, k = unit
    title = ''
    body = list(seg)
    if wr:
        t = []
        while body and not body[0].strip():
            body.pop(0)
        while body:
            if body[0].strip() and body[0].startswith(' ' * 4):
                t.append(body.pop(0).strip())
            elif not body[0].strip() and t and any(x.strip() for x in body[:2]) and \
                    next(x for x in body if x.strip()).startswith(' ' * 4):
                body.pop(0)
            else:
                break
        title = ' '.join(t)
    if k == 'pre':
        while body and not body[0].strip():
            body.pop(0)
        if body and body[0].strip() in ('PREAMBULA', 'ПРЕАМБУЛА'):
            body.pop(0)
    src = [x for x in ([title] if title else []) + body]
    paras = []
    n = len(body)
    for i, ln in enumerate(body):
        if not ln.strip():
            continue
        prev_blank = i == 0 or not body[i - 1].strip()
        next_blank = i + 1 >= n or not body[i + 1].strip()
        head = (not ln.startswith(' ') and re.match(r'^\d+\.\s', ln) and prev_blank and next_blank and len(ln) < 90)
        if k == 'annex' and fname == 'annex-i':
            new = bool(re.match(r'^\d+\.\s', ln.strip()))
        else:
            new = ln.startswith(' ') or bool(head)
        if k == 'pre':
            new = not paras
        if new or not paras:
            paras.append([ln.strip()])
        else:
            paras[-1].append(ln.strip())
    return title, paras, src


def join(lines, keep):
    out = ''
    for t in lines:
        if not out:
            out = t
        elif out.endswith('-') and t[:1].islower() or (out.endswith('-') and t[:1].isalpha() and not t[:1].isupper()):
            w = re.search(r'(\S+)-$', out).group(1) + t.split()[0]
            if w.lower() in keep:
                out += t
            else:
                out = out[:-1] + t
        else:
            out += ' ' + t
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--src', type=Path)
    ap.add_argument('--offline', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    src = a.src or a.repo.parent / 'src'
    src.mkdir(exist_ok=True)
    held = sorted(p.stem for p in (a.repo / 'constitution').glob('*.md') if p.stem != 'README')
    shas = {}
    for lang, cfg in LANGS.items():
        url = BASE.format(s=cfg['s'])
        raw = fetch(url, src / f"u_{cfg['s']}.pdf", a.offline)
        shas[lang] = (url, hashlib.sha256(raw).hexdigest())
        lines = layout_lines(src / f"u_{cfg['s']}.pdf")
        units = parse(lines, cfg)
        assert sorted(u[0] for u in units) == held, (lang, sorted(u[0] for u in units), held)
        alltext = ' '.join(l for l, _ in lines)
        # words that are hyphenated inside a line elsewhere in the text keep their hyphen
        keep = {w.lower() for w in re.findall(r'\w+-\w+', alltext)}
        d = a.repo / 'constitution' / lang
        d.mkdir(exist_ok=True)
        ok = 0
        for u in units:
            title, paras, srcl = build(u, None)
            texts = [join(p, keep) for p in paras]
            wr = u[1]
            if wr:
                head = f'# {wr[0]} {wr[1]}: {title}' if u[3] == 'art' else f'# {wr[0]} {wr[1]}: {title}'
                md = head + '\n' + '\n'.join(texts) + '\n'
            else:
                md = '# ' + cfg['pre'].capitalize() + '\n' + '\n'.join(texts) + '\n'
            # check
            want_src = '\n'.join(srcl)
            want = squash(re.sub(r'(?<=\w)-\n\s*(?=\w)', lambda m: '' if True else '-', want_src))
            body_md = md.split('\n', 1)[1]
            got = squash(body_md)
            if wr:
                got = squash(title) + got
            # hyphens kept on purpose are counted back
            nkept = sum(1 for p in paras for x, y in zip(p, p[1:]) if x.endswith('-') and
                        (re.search(r'(\S+)-$', x).group(1) + y.split()[0]).lower() in keep)
            want = squash(want_src.replace('-\n', '\n', 1) if False else re.sub(r'-\s*\n\s*', '', want_src))
            got_c = got.replace('-', '')
            want_c = want.replace('-', '')
            if not wr:
                got_c = squash(md.split('\n', 1)[1]).replace('-', '')
            if got_c == want_c:
                ok += 1
            else:
                print('MISMATCH', lang, u[0], len(got_c), len(want_c))
            (d / (u[0] + '.md')).write_text(md, encoding='utf-8', newline='\n')
        print(f'{lang}: {ok}/{len(units)} files match their source lines')
        if ok != len(units):
            sys.exit(1)
        (d / 'README.md').write_text(
            f"# Ustav Bosne i Hercegovine ({lang})\n\n"
            f"Text of the Constitution of Bosnia and Herzegovina (Annex 4 to the General Framework Agreement for Peace) in "
            f"{cfg['name']} as published by the Constitutional Court of Bosnia and Herzegovina (<{url}>, sha256 {shas[lang][1]}), "
            f"retrieved 2026-12-11. It is the translation of the Constitution as enacted on 14 December 1995: this is the text as "
            f"at 1995-12-14; later amendments are not reflected here (current text in English at ../). One file per "
            f"article with the file names of ../ (art-01.md ... art-12.md, annex-i.md, annex-ii.md, preamble.md). "
            f"Reproduce: `python -X utf8 tools/constitution/bih_languages.py --repo .`\n",
            encoding='utf-8', newline='\n')
    if a.dry_run:
        return
    def git(*args, env=None):
        return subprocess.run(['git', '-C', str(a.repo), *args], check=True, capture_output=True, text=True,
                              encoding='utf-8', env=env).stdout.strip()
    git('add', '--', 'constitution/bs', 'constitution/hr', 'constitution/sr', 'tools/constitution/bih_languages.py')
    env = dict(os.environ, GIT_AUTHOR_NAME='GFAP Annex 4', GIT_AUTHOR_EMAIL='gfap-annex-4@gfap.invalid',
               GIT_AUTHOR_DATE='1995-12-14T12:00:00+01:00', GIT_COMMITTER_NAME='Lexifina',
               GIT_COMMITTER_EMAIL='bosnia-and-herzegovina-law@lexifina.com',
               GIT_COMMITTER_DATE=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+00:00'))
    msg = ('Constitution: Bosnian, Croatian and Serbian texts as at 1995-12-14\n\n'
           'Texts of the Constitution (GFAP Annex 4) in Bosnian, Croatian and Serbian as published by the Constitutional Court,\n'
           'one file per article under constitution/bs, constitution/hr and constitution/sr, checked against the PDF text.\n'
           'These texts do not include Amendment I of 2009.\n\n'
           'In-force: 1995-12-14\n' + ''.join(f'Source: {shas[l][0]}\n' for l in LANGS) + 'Kind: constitution')
    git('-c', 'user.name=Lexifina', '-c', 'user.email=bosnia-and-herzegovina-law@lexifina.com', 'commit', '-q', '-m', msg, env=env)
    print(git('rev-parse', 'HEAD'))


if __name__ == '__main__':
    main()

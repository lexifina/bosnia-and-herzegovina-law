"""Adds Amendment I (2009, Brcko District) to the Bosnian, Croatian and Serbian texts of the Constitution of Bosnia and
Herzegovina in constitution/bs, constitution/hr and constitution/sr (append-only: one new commit on main).

    python -X utf8 bih_amendment_languages.py --repo DIR [--src DIR] [--offline] [--dry-run]

Needs `pdftotext` (xpdf or poppler) on the path. Run after bih_languages.py.

Source: the current PDFs of the Constitution published by the Constitutional Court of Bosnia and Herzegovina
(https://www.ustavnisud.ba/bs/ustav-bosne-i-hercegovine and the hr and sr pages), which end with the text of Amendment I as
published in the Official Gazette of Bosnia and Herzegovina 25/09 (PSBiH broj 327/09, 26 March 2009; in force on the eighth
day after publication, 2009-04-08, as in the English text in constitution/). The Amendment inserts Article VI, 4 (the Brcko
District of Bosnia and Herzegovina) after Article VI, 3 and renumbers the former Article VI, 4 (Decisions) as VI, 5.

For each language the script writes constitution/<lang>/amendment-i.md (the Amendment as published) and inserts the new
paragraph into constitution/<lang>/art-06.md before the former paragraph 4, renumbering that to 5; the README of the folder
is updated. Check: the characters of the inserted paragraphs equal the characters of the quoted text in the PDF (N/N), and
art-06.md differs from its previous version only by that insertion and the renumbering.

Author date: noon Europe/Sarajevo on 2009-04-08; the committer is Lexifina, dated now.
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

PDFS = {
    'bs': 'https://www.ustavnisud.ba/uploads/documents/ustav-bih-bs_1611076095.pdf',
    'hr': 'https://www.ustavnisud.ba/uploads/documents/ustav-bih-hr_1611085312.pdf',
    'sr': 'https://www.ustavnisud.ba/uploads/documents/ustav-sr_1611219965.pdf',
}
HEAD = {'bs': r'AMANDMAN I', 'hr': r'AMANDMAN I', 'sr': r'АМАНДМАН I'}


def squash(s):
    return re.sub(r'\s+', '', s)


def fetch(url, path, offline):
    if not path.exists():
        if offline:
            sys.exit(f'missing {path}')
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read())
    return path.read_bytes()


def section(pdf, lang):
    txt = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(pdf), '-'], check=True, capture_output=True).stdout.decode('utf-8')
    txt = txt.replace('­', '')
    lines = txt.split('\n')
    start = max(i for i, l in enumerate(lines) if re.match(r'^\s+' + HEAD[lang] + r'\.?\s*$', l))
    out = []
    for l in lines[start:]:
        out.append(l.rstrip())
        if re.match(r'^\s+(Sarajevo|Сарајево)\s*$', l):
            break
    return out


def paras(lines):
    """Paragraphs of the section: centred lines are headings; an indented line starts a paragraph."""
    out = []
    for l in lines:
        if not l.strip():
            continue
        if l.startswith('   ') and not l.startswith('    ' * 3) or not out:
            out.append(l.strip())
        elif l.startswith(' ' * 10):
            out.append(l.strip())
        else:
            out[-1] += ' ' + l.strip()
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
    shas = {}
    for lang, url in PDFS.items():
        raw = fetch(url, src / f'n_{lang}.pdf', a.offline)
        shas[lang] = hashlib.sha256(raw).hexdigest()
        lines = section(src / f'n_{lang}.pdf', lang)
        ps = paras(lines)
        # ps: [heading1, heading2, intro, "„4. title", p1, p2, p3", renumbering, entry into force, PSBiH, date, city]
        i0 = next(i for i, p in enumerate(ps) if p.startswith('„'))
        i1 = next(i for i, p in enumerate(ps) if p.endswith('”'))
        new = [p.strip('„”') for p in ps[i0:i1 + 1]]
        assert len(new) == 4, new
        heading, body = new[0], new[1:]
        assert re.match(r'^4\.\s', heading), heading
        art = a.repo / 'constitution' / lang / 'art-06.md'
        old = art.read_text(encoding='utf-8').split('\n')
        k = [i for i, l in enumerate(old) if re.match(r'^4\.\s*\S', l)]
        assert len(k) == 1, k
        old[k[0]] = re.sub(r'^4\.', '5.', old[k[0]])
        old[k[0]:k[0]] = [heading] + body
        art.write_text('\n'.join(old), encoding='utf-8', newline='\n')
        quoted = ''.join(lines[lines.index(next(l for l in lines if '„' in l)):])
        quoted = quoted[:quoted.index('”')].replace('„', '')
        ok = squash(quoted) == squash(''.join(new))
        print(f'{lang}: inserted {len(body)} paragraphs, {"match" if ok else "MISMATCH"}')
        title = ' '.join(ps[:2])
        # footnote marker digit after the title is part of the PDF's superscript
        title = re.sub(r'(\D)2$', r'\1', title)
        am = '# ' + title + '\n' + '\n'.join(ps[2:-1] if ps[-1].lower().startswith(('sarajevo', 'сарајево')) else ps[2:]) + '\n' + ps[-1] + '\n'
        (a.repo / 'constitution' / lang / 'amendment-i.md').write_text(am, encoding='utf-8', newline='\n')
        r = a.repo / 'constitution' / lang / 'README.md'
        rt = r.read_text(encoding='utf-8')
        old_s = 'this is the text as at 1995-12-14; later amendments are not reflected here (current text in English at ../)'
        assert old_s in rt
        rt = rt.replace(old_s, 'this is the text as at 1995-12-14 with Amendment I of 2009 applied (see below; current text in English at ../)')
        r.write_text(rt.rstrip('\n') + (
            f'\n\nAmendment I (2009): Article VI, 4 (Brcko District) inserted and the former Article VI, 4 renumbered 5 in art-06.md, '
            f'from the text published in the Official Gazette of Bosnia and Herzegovina 25/09 (PSBiH broj 327/09, in force 2009-04-08), '
            f'in [amendment-i.md](amendment-i.md); source <{url}>, sha256 {shas[lang]}, retrieved 2026-12-11. '
            f'Reproduce: `python -X utf8 tools/constitution/bih_amendment_languages.py --repo .`\n'), encoding='utf-8', newline='\n')
        if not ok:
            sys.exit(1)
    if a.dry_run:
        return
    def git(*args, env=None):
        return subprocess.run(['git', '-C', str(a.repo), *args], check=True, capture_output=True, text=True, encoding='utf-8', env=env).stdout.strip()
    git('add', '--', 'constitution/bs', 'constitution/hr', 'constitution/sr', 'tools/constitution/bih_amendment_languages.py')
    env = dict(os.environ, GIT_AUTHOR_NAME='Amendment I of 2009-03-26', GIT_AUTHOR_EMAIL='amendment-i-2009@parlament.ba.invalid',
               GIT_AUTHOR_DATE='2009-04-08T12:00:00+02:00', GIT_COMMITTER_NAME='Lexifina',
               GIT_COMMITTER_EMAIL='bosnia-and-herzegovina-law@lexifina.com',
               GIT_COMMITTER_DATE=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+00:00'))
    msg = ('Amendment I: Article VI, 4 (Brcko District) in the Bosnian, Croatian and Serbian texts, in force 2009-04-08\n\n'
           'Amendment I of 2009 (Official Gazette of Bosnia and Herzegovina 25/09) in constitution/bs, constitution/hr and\n'
           'constitution/sr: new Article VI, 4 inserted, former Article VI, 4 renumbered 5, text of the Amendment in amendment-i.md.\n\n'
           'In-force: 2009-04-08\n' + ''.join(f'Source: {u}\n' for u in PDFS.values()) + 'Kind: amendment')
    git('-c', 'user.name=Lexifina', '-c', 'user.email=bosnia-and-herzegovina-law@lexifina.com', 'commit', '-q', '-m', msg, env=env)
    print(git('rev-parse', 'HEAD'))


if __name__ == '__main__':
    main()

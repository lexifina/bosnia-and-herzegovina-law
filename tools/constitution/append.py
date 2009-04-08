"""Appends Amendment I (2009, Brcko District) to the Constitution of Bosnia and Herzegovina in constitution/.

    python -X utf8 append.py --repo DIR [--src DIR] [--dry-run]

The Constitution (GFAP Annex 4) is held in English, its authentic language, one file per Article. Its only
amendment, Amendment I, was adopted by the Parliamentary Assembly on 25 and 26 March 2009 in Bosnian, Croatian and
Serbian, published in Sluzbeni glasnik BiH 25/09 of 31 March 2009 and in force on the eighth day after publication
(2009-04-08). It inserts a new Article VI, 4 (the Brcko District) after Article VI, 3, and the existing Article VI, 4
becomes Article VI, 5.

The English wording below is the translation published by the Office of the High Representative (OHR, Department
for Legal Affairs), with its translator's footnotes and bracketed notes on punctuation left out; the official
Croatian text is the Parliamentary Assembly's PDF. Both PDFs are downloaded (or read from --src) and checked against
the sha256 recorded below before anything is written. The script rewrites constitution/art-06.md and
constitution/README.md and makes one commit dated noon Europe/Sarajevo on 2009-04-08, committer Lexifina, with
In-force, Source and Kind trailers. Run it on a clean checkout of main; it refuses if Article VI already holds
paragraph 5.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SOURCES = {
    'ohr_amend1.pdf': ('https://www.ohr.int/wp-content/uploads/2015/12/Amendment-I-to-the-Constitution-of-Bosnia-and-'
                       'Herzegovina.pdf', '53ce1f16f5dd5483a20948abd1be0f87a1f7e6181ccc696c110f26eb74fd6054'),
    'parl_h.pdf': ('https://www.parlament.ba/data/dokumenti/pdf/Amandman%20I%20na%20Ustav%20BiH-2009.-H%20.pdf',
                   '76f2d230ad7366d4577f6e189a98e6a80c57088fc52643e35f27cc605508d3a2'),
}

NEW_PARA = """4. The Brcko District of Bosnia and Herzegovina
The Brcko District of Bosnia and Herzegovina, which exists under the sovereignty of Bosnia and Herzegovina and is \
subject to the responsibilities of the institutions of Bosnia and Herzegovina, as those responsibilities derive from \
this Constitution, whose territory is held in condominium by the Entities, is a unit of local self-government with \
its own institutions, laws and regulations, and with powers and status definitively prescribed by the awards of the \
Arbitral Tribunal for the Dispute over the Inter-Entity Boundary in the Brcko Area. The relationship between the \
Brcko District of Bosnia and Herzegovina and the institutions of Bosnia and Herzegovina and the Entities may be \
further regulated by law adopted by the Parliamentary Assembly.
The Constitutional Court of Bosnia and Herzegovina shall have jurisdiction to decide in any dispute relating to \
protection of the determined status and powers of the Brcko District of Bosnia and Herzegovina that may arise \
between an Entity or more Entities and the Brcko District of Bosnia and Herzegovina or between Bosnia and \
Herzegovina and the Brcko District of Bosnia and Herzegovina, under this Constitution and the awards of the \
Arbitral Tribunal.
Any such dispute may also be referred by a majority of the councilors of the Assembly of the Brcko District of \
Bosnia and Herzegovina, including at least one-fifth of the elected councilors from among each of the constituent \
peoples.
"""

README_NOTE = """
## Amendment I (2009)

Amendment I to the Constitution of Bosnia and Herzegovina (PSBiH broj 327/09 of 26 March 2009; Sluzbeni glasnik BiH
25/09 of 31 March 2009), in force 2009-04-08, inserts Article VI, 4 (the Brcko District of Bosnia and Herzegovina);
the former Article VI, 4 (Decisions) becomes Article VI, 5.

- Official text (Croatian, Parliamentary Assembly): <{parl}>, sha256 `{parl_sha}`
- English: translation by the Office of the High Representative, Department for Legal Affairs, without its
  translator's notes: <{ohr}>, sha256 `{ohr_sha}`
- Retrieved 2026-12-10; recreated by `tools/constitution/append.py`.
"""

MSG = """Amendment I: Article VI, 4 (Brcko District) inserted, in force 2009-04-08

Constitution of Bosnia and Herzegovina as amended by Amendment I (Sluzbeni glasnik BiH 25/09 of 31 March 2009),
in force on the eighth day after publication. A new Article VI, 4 places the Brcko District under the sovereignty
of Bosnia and Herzegovina and gives the Constitutional Court jurisdiction over disputes on its status and powers;
the former Article VI, 4 becomes Article VI, 5.

The amendment was adopted in Bosnian, Croatian and Serbian. The English wording is the translation published by
the Office of the High Representative; the official Croatian text is the Parliamentary Assembly's.

Law: Amendment I
Kind: constitution
Enacted: 2009-03-26
Published: 2009-03-31
In-force: 2009-04-08
Source: {parl}
Translation: {ohr}
Act: Const.
"""


def fetch(src, name):
    url, sha = SOURCES[name]
    p = src / name
    if not p.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/pdf,*/*'})
        p.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f'{name}: sha256 {got} != {sha}')
    return url, sha


def git(repo, *a, env=None):
    return subprocess.run(['git', '-C', str(repo), *a], check=True, capture_output=True, text=True,
                          env=env).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--src', type=Path, default=Path('src'))
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    ohr, ohr_sha = fetch(a.src, 'ohr_amend1.pdf')
    parl, parl_sha = fetch(a.src, 'parl_h.pdf')

    art = a.repo / 'constitution' / 'art-06.md'
    t = art.read_text(encoding='utf-8')
    if '\n5. Decisions\n' in t or 'Brcko District' in t:
        sys.exit('art-06.md already holds Amendment I')
    old = '\n4. Decisions\n'
    if t.count(old) != 1:
        sys.exit('art-06.md: paragraph 4 (Decisions) not found once')
    t = t.replace(old, '\n' + NEW_PARA + '5. Decisions\n')
    readme = a.repo / 'constitution' / 'README.md'
    r = readme.read_text(encoding='utf-8')
    r = r.replace('Const. · 1 versions, from 1995-12-14 (latest in force: 1995-12-14)',
                  'Const. · 2 versions, from 1995-12-14 (latest in force: 2009-04-08)')
    r = r.replace('| Article VI | [art-06.md](art-06.md) | 0 |  |', '| Article VI | [art-06.md](art-06.md) | 1 | 2009-04-08 |')
    r = r.rstrip('\n') + '\n' + README_NOTE.format(parl=parl, parl_sha=parl_sha, ohr=ohr, ohr_sha=ohr_sha)
    if a.dry_run:
        print(t)
        return
    art.write_bytes(t.encode('utf-8'))
    readme.write_bytes(r.encode('utf-8'))
    git(a.repo, 'add', 'constitution/art-06.md', 'constitution/README.md', 'tools/constitution/append.py')
    env = dict(os.environ, GIT_AUTHOR_NAME='Amendment I of 2009-03-26',
               GIT_AUTHOR_EMAIL='amendment-i-2009@parlament.ba.invalid',
               GIT_AUTHOR_DATE='2009-04-08T12:00:00+02:00',
               GIT_COMMITTER_DATE=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+00:00'))
    git(a.repo, '-c', 'user.name=Lexifina', '-c', 'user.email=bosnia-and-herzegovina-law@lexifina.com', 'commit',
        '-q', '-m', MSG.format(parl=parl, ohr=ohr), env=env)
    print(git(a.repo, 'rev-parse', 'HEAD'))


if __name__ == '__main__':
    main()

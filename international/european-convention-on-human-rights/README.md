# European Convention on Human Rights

Reference text: an international instrument named by the Constitution, not law of this state's own making.

- Instrument: Convention for the Protection of Human Rights and Fundamental Freedoms (Rome, 4 November 1950), Council of Europe (ETS No. 5), as amended by Protocols Nos. 11, 14 and 15, with Protocols Nos. 1, 4, 6, 7, 12, 13 and 16.
- Version: the text as amended by Protocol No. 15, in force since 1 August 2021.
- Language: English, one of the two authentic languages (English and French).
- Named by: Constitution of Bosnia and Herzegovina, Article II.2 (constitution/art-02.md): "The rights and freedoms set forth in the European Convention for the Protection of Human Rights and Fundamental Freedoms and its Protocols shall apply directly in Bosnia and Herzegovina. These shall have priority over all other law."
- Source: European Court of Human Rights, official text, <https://www.echr.coe.int/documents/d/echr/convention_ENG> (sha256 `f4608f7ed2d505debc85866f02290cf1e1c386eb1a605833bd6a3ee4ffb3febe`), retrieved 10 December 2026.
- Layout: `convention/` (preamble, one file per article, structure, closing formula) and one folder per protocol. Which protocols bind this state depends on its ratifications.
- `tools/constitution/echr.py` recreates these files from the source PDF and checks them against a second extraction of it.

# Bible Packs

Downloadable Bible translations for the Highways & Hedges Bible app. The app reads
`catalog.json` and downloads each `.biblepack` file from this repository.

Each pack contains the Bible text and the app's own additions: section headings,
chain references, chapter dates and Bible maps. Each pack other than English also carries
the translations of the app's timeline, character cards and family trees into its language, and the names on the
maps of the app's atlas, the titles of its charts, the words of its Illustrations screens and the headings of its boxes of prophecy and fulfilment.

## Packs and licences

| Pack | Language | Translation | Licence |
|---|---|---|---|
| `en-kjv` | English | King James Version | Public domain |
| `en-bsb` | English | Berean Standard Bible | Public domain ⁴ |
| `en-web` | English | World English Bible | Public domain ⁵ |
| `en-asv` | English | American Standard Version (1901) | Public domain ⁵ |
| `en-rv` | English | Revised Version (1895) | Public domain ⁵ |
| `en-ylt` | English | Young's Literal Translation | Public domain ⁵ |
| `en-darby` | English | Darby Translation | Public domain ⁵ |
| `en-webster` | English | Webster Bible (1833) | Public domain ⁵ |
| `ta-union` | Tamil (தமிழ்) | Tamil Union Version | Public domain ¹ |
| `hi-ov` | Hindi (हिन्दी) | Hindi O.V. (Old Version) | Public domain ² |
| `te-ov` | Telugu (తెలుగు) | Telugu O.V. (Old Version) | Public domain ² |
| `kn-ov` | Kannada (ಕನ್ನಡ) | Kannada O.V. (Old Version) | Public domain ² |
| `ml-ov` | Malayalam (മലയാളം) | Sathyavedapusthakam 1910 (modern script) | Public domain ² |
| `or-ov` | Odia (ଓଡ଼ିଆ) | Odia Bible 1958 | Public domain ² |
| `gu-irv` | Gujarati (ગુજરાતી) | Indian Revised Version (IRV) | CC BY-SA 4.0 ³ |
| `mr-irv` | Marathi (मराठी) | Indian Revised Version (IRV) | CC BY-SA 4.0 ³ |
| `bn-irv` | Bengali (বাংলা) | Indian Revised Version (IRV) | CC BY-SA 4.0 ³ |
| `pa-irv` | Punjabi (ਪੰਜਾਬੀ) | Indian Revised Version (IRV) | CC BY-SA 4.0 ³ |
| `as-irv` | Assamese (অসমীয়া) | Indian Revised Version (IRV) | CC BY-SA 4.0 ³ |

¹ Held to be in the public domain by the Madras High Court in *Mohan C. Lazarus &
A. Appadurai v. Bible Society of India*, C.S. 603/2014 (2019).

² Published before 1966. Later spelling-only revisions do not renew copyright
(cf. the same judgment).

³ **Indian Revised Version (IRV)**

- Gujarati: Copyright © 2019 Bridge Connectivity Solutions.
- Marathi: Copyright © 2017, 2019 Bridge Connectivity Solutions.
- Bengali: Copyright © 2018, 2019 Bridge Connectivity Solutions Pvt. Ltd.
- Punjabi: Copyright © 2017, 2019 Bridge Connectivity Solutions.
- Assamese: Copyright © 2017, 2018 Bridge Connectivity Solutions.

These texts are licensed under the
[Creative Commons Attribution-ShareAlike 4.0 International licence](https://creativecommons.org/licenses/by-sa/4.0/)
and were obtained from [eBible.org](https://ebible.org).

⁴ Dedicated to the public domain by its publisher in 2023; text from
[BereanBible.com](https://bereanbible.com).

⁵ Texts from [eBible.org](https://ebible.org). Brackets around words the translators
supplied are left out (those around doubtful passages stay), as is Darby's `*` before
"word", and a few words doubled by a slip in the Webster file are written once.

**Changes made:** the IRV texts are repackaged in the app's pack format, and section
headings, chain references, chapter dates and maps have been added. These adapted
IRV packs are shared under the same CC BY-SA 4.0 licence.

## Maps

The maps in every pack are built from:

- [Natural Earth](https://www.naturalearthdata.com) (public domain).
- Place locations from [OpenBible.info](https://www.openbible.info/geo/),
  licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Fonts

The `fonts` folder holds the app's downloadable fonts for the Indian languages, unchanged
from [Google Fonts](https://github.com/google/fonts). Each is under the SIL Open Font
Licence 1.1; its copyright and licence are in `fonts/OFL-<font>.txt`.

## Commentaries

The app reads `commentaries.json` and downloads each `.commentary` file. Built by
`tools/build_commentaries.py` in the app's repository. All are public domain.

| File | Commentary | Source |
|---|---|---|
| `clarke` | Adam Clarke, Commentary and Critical Notes on the Bible | CrossWire module `Clarke` (text from Wikisource) |
| `gill` | John Gill, Exposition of the Old and New Testament | [Free Use Bible API](https://bible.helloao.org) |
| `henry` | Matthew Henry, Commentary on the Whole Bible | CrossWire module `MHC` (text from the Christian Classics Ethereal Library) |
| `newton` | Isaac Newton, Observations upon the Prophecies of Daniel, and the Apocalypse of St. John | Project Gutenberg ebook 16878 |

## Dictionary

The app reads `dictionaries.json` and downloads `strongs.dictionary`: Strong's Hebrew and
Greek dictionaries, with the word of each that stands behind every phrase of the King James
Version. It is not public domain as a whole, and is shared under the terms of its sources:

- James Strong's dictionaries (1890, 1894): public domain. JSON edition by
  [Open Scriptures](https://github.com/openscriptures/strongs), CC BY-SA.
- Which word stands where: the `KJV` module of the
  [CrossWire Bible Society](https://crosswire.org), GPL.
- How the Greek words are said: the CrossWire module `StrongsGreek`, public domain.

The file is a zip holding an SQLite database, which is its own editable form. The scripts that
build it from those sources are in `source/`: `python build_strongs.py`, with `en-kjv.db`
(the `pack.db` inside `en-kjv.biblepack`) in `packs/`.

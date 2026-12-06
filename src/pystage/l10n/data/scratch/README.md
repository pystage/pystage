# Snapshot of Scratch's translations

The files `<lang>.json` contain the texts of the Scratch editor that pystage needs to generate the
`Scratch block:` lines of the help texts (see `pystage/l10n/scratch.py`): the block texts, the menu entries and the
default texts of the inputs, and the `label` that stands in front of the line in that language (set when the
language is added, it is not part of Scratch). `blocks.json` says which texts a method needs.

Source: https://github.com/scratchfoundation/scratch-l10n, the files `editor/blocks/<lang>.json`, `editor/extensions/<lang>.json` and
`editor/interface/<lang>.json`. The translations are those of the Scratch Foundation and its translators; the
repository is licensed under AGPL-3.0 (see THIRD-PARTY-NOTICES.md).

Snapshots:

| language | commit | date |
| --- | --- | --- |
| de | 1f15b503fc3f2e055a9ea760466d1e2e0bcfb4c7 | 2026-12-05 |
| en | 1f15b503fc3f2e055a9ea760466d1e2e0bcfb4c7 | 2026-12-05 |
| lt | 1f15b503fc3f2e055a9ea760466d1e2e0bcfb4c7 | 2026-12-05 |

Refresh a language (needs network; keeps the label)::

    python -m pystage.l10n.review scratch-fetch <lang>
    python -m pystage.l10n.review scratch-fetch <new lang> --label "Scratch ..."   # a new language

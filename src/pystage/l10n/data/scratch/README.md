# Snapshot of Scratch's translations

The files `<lang>.json` contain the texts of the Scratch editor that pystage needs to generate the
`Scratch block:` lines of the help texts (see `pystage/l10n/scratch.py`): the block texts, the menu entries and the
default texts of the inputs, and the `label` that stands in front of the line in that language (set when the
language is added, it is not part of Scratch). `blocks.json` says which texts a method needs.

Source: https://github.com/scratchfoundation/scratch-l10n, the files `editor/blocks/<lang>.json`, `editor/extensions/<lang>.json` and
`editor/interface/<lang>.json`, at the commit `5f3433176a5bfcd9cdbbe4ed0433eca86f1d3cf5` (2024-11-24).

**Licence: only this commit may be used.** scratch-l10n was licensed under BSD-3-Clause (Copyright (c) 2016,
Massachusetts Institute of Technology) up to this commit; the next commit (f98e5bb7fa, 2024-11-25) changed the licence of
the repository to AGPL-3.0-only. Newer commits are AGPL and must not be used for the snapshots. `scratch-fetch`
refuses every other commit unless `--allow-other-commit` is given. The BSD notice is in THIRD-PARTY-NOTICES.md.

Snapshots:

| language | commit | date |
| --- | --- | --- |
| de | 5f3433176a5bfcd9cdbbe4ed0433eca86f1d3cf5 | 2024-11-24 |
| en | 5f3433176a5bfcd9cdbbe4ed0433eca86f1d3cf5 | 2024-11-24 |
| lt | 5f3433176a5bfcd9cdbbe4ed0433eca86f1d3cf5 | 2024-11-24 |

Refresh a language (needs network; keeps the label)::

    python -m pystage.l10n.review scratch-fetch <lang>
    python -m pystage.l10n.review scratch-fetch <new lang> --label "Scratch ..."   # a new language

"""The "Scratch block:" line of the help texts, generated from Scratch's own translations.

The line shows the original Scratch block in the documentation (it is scratchblocks syntax, rendered to a block
image by Sphinx). It is not translated by us: it is built from

* ``data/scratch/blocks.json``, the *specification*: for every method that corresponds to a Scratch block the key
  of the block text (``MOTION_GOTO`` = ``go to %1``) and what goes into the placeholders,
* ``data/scratch/<lang>.json``, the *snapshot* of Scratch's translations of that language (only the needed keys,
  taken from the scratch-l10n repository, see the README next to the files) and the label in front of the line.

Specification: ``{"<core method>": {"block": key, "args": [...], "wrap": "()"}}``; a method that has a different
block in sprite and stage has the keys ``sprite/<core>`` and ``stage/<core>`` instead. ``args`` holds one scratchblocks
fragment per placeholder (``%1``, ``%2``, ... in the order of the list; for the named placeholders ``[NAME]`` of
Scratch's extensions a dict); in a fragment ``{KEY}`` is replaced by Scratch's text for KEY, everything else is
kept (a block text without placeholders gets the arguments appended, as ``stop`` and ``[all v]``;
``(10)`` a number input, ``[Hello!]`` a text input, ``({KEY} v)`` a dropdown with the entry KEY selected).
``{KEY|index=2}`` fills the placeholder ``{index}`` of a text (Scratch's ``costume{index}``). ``{KEY|a>b}`` is Scratch's text for KEY in which its text for the key ``a`` is replaced by that for ``b`` (the stop
block of the stage: "other scripts in sprite" with "sprite" replaced by "stage"; left unchanged if the text
does not contain it, as in Lithuanian). An argument can also be a dict ``{"en": ..., "*": ...}`` with a fragment per language. ``wrap`` puts the block in
``()`` (reporter) or ``<>`` (boolean). Where a block exists once in Scratch but is split into several methods
by its dropdown (``motion_goto_random``, ``motion_goto_sprite``), every method has its own entry with the same
``block`` and the menu entry in ``args``.

A key that the snapshot of a language lacks is taken from the English snapshot (Scratch itself does this).
"""

import json
import os
import re
import sys

from pystage.core import i18n

SCRATCH_DIR = os.path.join(i18n._DATA_DIR, "scratch")
SOURCE_REPO = "scratchfoundation/scratch-l10n"
# The last commit of scratch-l10n under the BSD-3-Clause licence (2024-11-24). The commit f98e5bb7fa of the next day
# changed the licence of the repository to AGPL-3.0-only: newer commits must not be used for the snapshots.
PINNED_COMMIT = "5f3433176a5bfcd9cdbbe4ed0433eca86f1d3cf5"
PINNED_DATE = "2024-11-24"
SOURCE_FILES = ("blocks", "extensions", "interface")  # editor/<name>/<lang>.json
_TOKEN = re.compile(r"%(\d+)")
_NAMED = re.compile(r"\[([A-Z][A-Z_]*)\]")
_REFERENCE = re.compile(r"\{([^{}]+)\}")


class ScratchError(ValueError):
    """A line cannot be generated."""


def spec_path():
    return os.path.join(SCRATCH_DIR, "blocks.json")


def snapshot_path(lang):
    return os.path.join(SCRATCH_DIR, lang + ".json")


def load_spec():
    with open(spec_path(), encoding="utf-8") as f:
        return json.load(f)


def load_snapshot(lang):
    """The snapshot of a language as ``{"label": ..., "texts": {...}, "source": {...}}``, or None."""
    path = snapshot_path(lang)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def snapshot_languages():
    if not os.path.isdir(SCRATCH_DIR):
        return []
    return sorted(f[:-5] for f in os.listdir(SCRATCH_DIR) if f.endswith(".json") and f != "blocks.json")


def entry_for(spec, kind, core):
    """The specification of a facade method (class-specific first), or None."""
    return spec.get(f"{kind}/{core}") or spec.get(core)


def _fragments(entry):
    args = entry.get("args", [])
    for a in (args.values() if isinstance(args, dict) else args):
        yield from (a.values() if isinstance(a, dict) else [a])


def entry_keys(entry):
    """All snapshot keys an entry needs."""
    keys = {entry["block"]}
    for fragment in _fragments(entry):
        for reference in _REFERENCE.findall(fragment):
            key, _, change = reference.partition("|")
            keys.update([key] + change.split(">") if ">" in change else [key])
    return keys


def spec_keys(spec):
    return set().union(*(entry_keys(e) for e in spec.values())) if spec else set()


def escape(text):
    """Text from Scratch as scratchblocks text: the brackets are escaped."""
    return re.sub(r"([\\()\[\]])", r"\\\1", text)


def render(entry, lang, snapshot, english, missing=None):
    """The scratchblocks text (without label) of a specification entry.

    ``snapshot`` and ``english`` are the snapshots of the language and of English; keys that only the English one
    has are added to the set ``missing``. Raises :class:`ScratchError`."""
    def text(key):
        if key in snapshot["texts"]:
            return snapshot["texts"][key]
        if key in english["texts"]:
            if missing is not None:
                missing.add(key)
            return english["texts"][key]
        raise ScratchError(f"the key '{key}' is not in the English snapshot")

    def reference(spec):
        key, _, change = spec.partition("|")
        result = text(key).strip()
        if change.startswith("index="):  # {KEY|index=2}: the text has a placeholder {index} ("costume{index}")
            result = result.replace("{index}", change[len("index="):])
        elif change:  # {KEY|from>to}: Scratch's text for KEY, with its text for the key "from" replaced by that of "to"
            old, _, new = change.partition(">")
            if text(old).strip() in result:  # (a language whose text does not contain it keeps Scratch's text)
                result = result.replace(text(old).strip(), text(new).strip())
        return escape(result)

    def fragment(value):
        if isinstance(value, dict):
            value = value.get(lang, value["*"])
        return _REFERENCE.sub(lambda m: reference(m.group(1)), value)

    args = entry.get("args", [])
    named = isinstance(args, dict)
    pattern = _NAMED if named else _TOKEN
    template = text(entry["block"])
    if not named and args and not _TOKEN.search(template):
        template += " %1" + "".join(f" %{n}" for n in range(2, len(args) + 1))  # stop + dropdown: Scratch appends the menu
    used = set()
    out = []
    for i, part in enumerate(pattern.split(template)):
        if i % 2 == 0:
            out.append(escape(part))
            continue
        try:
            value = args[part] if named else args[int(part) - 1]
        except (KeyError, IndexError):
            raise ScratchError(f"the text of '{entry['block']}' has a placeholder '{part}' that the specification does not fill") from None
        used.add(part)
        out.append(fragment(value))
    expected = set(args) if named else {str(n) for n in range(1, len(args) + 1)}
    if used != expected:
        raise ScratchError(f"the text of '{entry['block']}' lacks the placeholder(s) {', '.join(sorted(expected - used))}")
    result = "".join(out)
    result = re.sub(r"([)\]])%", r"\1 %", result)  # a percent sign after an input is separated by a blank
    result = re.sub(r" {2,}", " ", result).strip()
    wrap = entry.get("wrap", "")
    return wrap[:1] + result + wrap[1:] if wrap else result


def render_line(spec, kind, core, lang, missing=None):
    """The complete Scratch line of a facade method (``Scratch block: go to (random position v)``), None if the
    method has no Scratch block or the language has no snapshot. Raises :class:`ScratchError`."""
    entry = entry_for(spec, kind, core)
    snapshot, english = load_snapshot(lang), load_snapshot("en")
    if entry is None or snapshot is None or english is None:
        return None
    if not snapshot.get("label"):
        raise ScratchError(f"{_rel(snapshot_path(lang))} has no label")
    return f"{snapshot['label']}: {render(entry, lang, snapshot, english, missing)}"


def _rel(path):
    rel = os.path.relpath(path)
    return path if rel.startswith("..") else rel


##
# Refreshing a snapshot from the scratch-l10n repository (needs network)
#

README = """# Snapshot of Scratch's translations

The files `<lang>.json` contain the texts of the Scratch editor that pystage needs to generate the
`Scratch block:` lines of the help texts (see `pystage/l10n/scratch.py`): the block texts, the menu entries and the
default texts of the inputs, and the `label` that stands in front of the line in that language (set when the
language is added, it is not part of Scratch). `blocks.json` says which texts a method needs.

Source: https://github.com/{repo}, the files `editor/blocks/<lang>.json`, `editor/extensions/<lang>.json` and
`editor/interface/<lang>.json`, at the commit `{pinned}` ({pinned_date}).

**Licence: only this commit may be used.** scratch-l10n was licensed under BSD-3-Clause (Copyright (c) 2016,
Massachusetts Institute of Technology) up to this commit; the next commit (f98e5bb7fa, 2024-11-25) changed the licence of
the repository to AGPL-3.0-only. Newer commits are AGPL and must not be used for the snapshots. `scratch-fetch`
refuses every other commit unless `--allow-other-commit` is given. The BSD notice is in THIRD-PARTY-NOTICES.md.

Snapshots:

{table}

Refresh a language (needs network; keeps the label)::

    python -m pystage.l10n.review scratch-fetch <lang>
    python -m pystage.l10n.review scratch-fetch <new lang> --label "Scratch ..."   # a new language
"""


def _get_json(url):
    import requests
    response = requests.get(url, timeout=30)
    if response.status_code != 200:
        raise ScratchError(f"{url}: HTTP {response.status_code}")
    return json.loads(response.text)


def fetch(langs, labels=None, commit=None, allow_other_commit=False):
    """Write the snapshots of the languages from scratch-l10n at the pinned commit. Returns the written paths.

    Another ``commit`` is only accepted with ``allow_other_commit``: commits after the pinned one are AGPL-3.0."""
    labels = labels or {}
    sha = commit or PINNED_COMMIT
    if sha != PINNED_COMMIT and not allow_other_commit:
        raise ScratchError(f"only the commit {PINNED_COMMIT} is allowed: it is the last one of scratch-l10n under the "
                           "BSD-3-Clause licence, later commits are AGPL-3.0 and must not be used "
                           "(--allow-other-commit overrides this)")
    date = PINNED_DATE if sha == PINNED_COMMIT else _get_json(
        f"https://api.github.com/repos/{SOURCE_REPO}/commits/{sha}")["commit"]["committer"]["date"][:10]
    needed = spec_keys(load_spec())
    written = []
    for lang in langs:
        old = load_snapshot(lang) or {}
        label = labels.get(lang) or old.get("label")
        if not label:
            raise ScratchError(f"'{lang}' has no snapshot yet: give its label with --label (e.g. \"Scratch block\")")
        available = {}
        for name in SOURCE_FILES:
            url = f"https://raw.githubusercontent.com/{SOURCE_REPO}/{sha}/editor/{name}/{lang}.json"
            try:
                available.update(_get_json(url))
            except ScratchError:
                if lang == "en" or name == "blocks":
                    raise
        texts = {k: available[k] for k in sorted(needed) if k in available}
        data = {"label": label, "source": {"repo": SOURCE_REPO, "commit": sha, "date": date}, "texts": texts}
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        with open(snapshot_path(lang), "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        written.append(snapshot_path(lang))
    write_readme()
    return written


def write_readme():
    rows = ["| language | commit | date |", "| --- | --- | --- |"]
    for lang in snapshot_languages():
        source = load_snapshot(lang)["source"]
        rows.append(f"| {lang} | {source['commit']} | {source['date']} |")
    with open(os.path.join(SCRATCH_DIR, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(README.format(repo=SOURCE_REPO, pinned=PINNED_COMMIT, pinned_date=PINNED_DATE, table="\n".join(rows)))

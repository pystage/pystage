"""Tools for the review of translations.

The translations of a language live in ``pystage/l10n/data/<lang>/`` (see
TRANSLATING.md in the repository): ``messages.xlf`` and ``aliases.xlf`` are
bilingual XLIFF 1.2 files that are reviewed on Hosted Weblate, ``api.tsv`` is a
tab-separated table. The English templates with all units and no translations
are ``pystage/l10n/data/messages.xlf`` and ``aliases.xlf``::

    python -m pystage.l10n.review check <lang>     # find mistakes in the files
    python -m pystage.l10n.review todo <lang>      # list what still needs a review
    python -m pystage.l10n.review update [<lang>]  # regenerate the templates, bring the language files in line
    python -m pystage.l10n.review normalize <lang> # rewrite the files in canonical form
    python -m pystage.l10n.review apply <lang>     # rename facade methods to the names in api.tsv

``<lang>`` is a language code like ``de`` or ``lt``; everything except ``apply``
also accepts ``all``. English is the authoritative source: the English source
of every unit is compared with the current English texts and method names.
The XLIFF files are written in the style of Weblate, so that a file that is
read and written again is byte-identical (see :func:`format_xliff`).
"""

import argparse
import importlib
import inspect
import keyword
import os
import re
import sys
import xml.etree.ElementTree as ET

from pystage.core import i18n
from pystage.l10n.api import _get_core_names

DATA_DIR = i18n._DATA_DIR
ORIGINS = ("scratch", "adapted", "new")
STATUSES = ("todo", "ok")
CLASSES = ("sprite", "stage")

TABLES = {
    "api": ["class", "core_method", "english", "name", "scratch", "origin", "status", "comment"],
}
XLIFF_TABLES = ("messages", "aliases")
XLIFF_STATES = ("final", "needs-adaptation", "needs-l10n", "needs-review-adaptation", "needs-review-l10n",
                "needs-review-translation", "needs-translation", "new", "signed-off", "translated")
INTRO = "One alias per line. All of them are accepted in programs."
ORIGIN_TEXT = {"scratch": "taken from Scratch's translation",
               "adapted": "adapted from Scratch's translation",
               "new": "no Scratch text exists, newly translated"}

_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")


def languages():
    """The language codes that have a data directory."""
    if not os.path.isdir(DATA_DIR):
        return []
    return sorted(d for d in os.listdir(DATA_DIR) if os.path.isdir(os.path.join(DATA_DIR, d)))


def _shown(path):
    """A path as short as possible for messages."""
    rel = os.path.relpath(path)
    return path if rel.startswith("..") else rel


class Report:
    """Collects the problems found in the tables."""

    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, path, line, text):
        self.errors.append(f"{_shown(path)}" + (f", line {line}" if line else "") + f": {text}")

    def warn(self, path, line, text):
        self.warnings.append(f"{_shown(path)}" + (f", line {line}" if line else "") + f": {text}")


def _read(lang, table, report):
    """Read a table; returns a list of (line number, dict) with well-formed rows only."""
    path = os.path.join(DATA_DIR, lang, table + ".tsv")
    if not os.path.isfile(path):
        report.error(path, None, "this file is missing.")
        return path, []
    try:
        header, rows = i18n.read_table(path)
    except UnicodeDecodeError:
        report.error(path, None, "the file is not saved as UTF-8. Please save it again as UTF-8 text.")
        return path, []
    _check_format(path, report)
    expected = TABLES[table]
    if header != expected:
        report.error(path, 1, "the first line must be the column names: " + " <TAB> ".join(expected)
                     + ". Do not rename, remove or reorder columns.")
        return path, []
    result = []
    for number, fields in rows:
        if len(fields) != len(expected):
            report.error(path, number, f"this line has {len(fields)} columns, but there must be {len(expected)}. "
                         "Check for a missing or an extra tab, and do not put line breaks or tabs inside a cell.")
            continue
        result.append((number, dict(zip(expected, fields))))
    return path, result


def _check_format(path, report):
    """Warn if the file is not in canonical form (a spreadsheet may have saved it)."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
        header, rows = i18n.read_table(path)
    except (OSError, UnicodeDecodeError):
        return
    if raw != i18n.format_table(header, [fields for number, fields in rows]).encode("utf-8"):
        report.warn(path, None, "the file is not in the canonical form (BOM, CRLF line endings, quotes or empty "
                    "lines). Saved by a spreadsheet? Run 'python -m pystage.l10n.review normalize <lang>'.")


def _check_common(path, number, row, report):
    if row["origin"] not in ORIGINS:
        report.error(path, number, f"origin is '{row['origin']}', but must be one of: {', '.join(ORIGINS)}.")
    if row["status"] not in STATUSES:
        report.error(path, number, f"status is '{row['status']}', but must be one of: {', '.join(STATUSES)}.")


def _placeholders(text):
    return sorted(_PLACEHOLDER.findall(text.replace("{{", "").replace("}}", "")))


##
# XLIFF: writing (in the style of Weblate), generating the templates, updating
#

def _esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _esc_attr(text):
    return _esc(text).replace('"', "&quot;")


def _attrs(pairs):
    return "".join(f' {k}="{_esc_attr(v)}"' for k, v in pairs)


def format_xliff(xliff):
    """The text of an XLIFF file in the style Weblate writes.

    XML declaration with ``UTF-8``, ``xmlns`` before ``version``, two blanks of
    indentation, only ``&``, ``<`` and ``>`` escaped in texts, the attributes of
    every element in the order they were read (new units: ``id``, ``resname``,
    ``approved``, ``xml:space``). Reading a file with
    :func:`pystage.core.i18n.read_xliff` and formatting it gives the same text.
    """
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n',
           '<xliff xmlns="urn:oasis:names:tc:xliff:document:1.2" version="1.2">\n',
           f"  <file{_attrs(xliff.file_attrs)}>\n", "    <body>\n"]
    for unit in xliff.units:
        out.append(f"      <trans-unit{_attrs(unit.attrs)}>\n")
        out.append(f"        <source>{_esc(unit.source)}</source>\n")
        if unit.target is not None:
            out.append(f"        <target{_attrs(unit.target_attrs)}>{_esc(unit.target)}</target>\n")
        for purpose, contexts in unit.contexts:
            out.append(f"        <context-group{_attrs([('purpose', purpose)] if purpose else [])}>\n")
            for kind, text in contexts:
                out.append(f'          <context context-type="{_esc_attr(kind)}">{_esc(text)}</context>\n')
            out.append("        </context-group>\n")
        for origin, text in unit.notes:
            out.append(f"        <note{_attrs([('from', origin)] if origin else [])}>{_esc(text)}</note>\n")
        out.append("      </trans-unit>\n")
    out += ["    </body>\n", "  </file>\n", "</xliff>\n"]
    return "".join(out)


def write_xliff(path, xliff):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(format_xliff(xliff).encode("utf-8"))


def make_unit(uid, source, target=None, approved=False, notes=()):
    """A new unit: no target (untranslated), or a translated one, approved or not."""
    attrs = [("id", uid), ("resname", uid)]
    if target is not None and approved:
        attrs.append(("approved", "yes"))
    attrs.append(("xml:space", "preserve"))
    target_attrs = [] if target is None else [("state", "final" if approved else "translated")]
    return i18n.Unit(attrs, source, target, target_attrs, [("developer", n) for n in notes if n])


def make_file(name, lang, units):
    attrs = [("original", name), ("source-language", "en")]
    if lang:
        attrs.append(("target-language", lang))
    attrs.append(("datatype", "plaintext"))
    return i18n.XliffFile(attrs, units)


def _set_state(unit, state, approved):
    """Set the state of the target and the approved attribute of a unit."""
    unit.target_attrs = [(k, v) for k, v in unit.target_attrs if k != "state"] + [("state", state)]
    unit.attrs = [(k, v) for k, v in unit.attrs if k != "approved"]
    if approved:
        index = next((i for i, (k, v) in enumerate(unit.attrs) if k == "xml:space"), len(unit.attrs))
        unit.attrs.insert(index, ("approved", "yes"))


def alias_source(table, canonical):
    """The readable English text of an alias unit (the internal codes are not shown to translators)."""
    special = {"sprites": {"_mouse_": "mouse-pointer", "_random_": "random position / random direction",
                           "_edge_": "edge", "_myself_": "myself", "_stage_": i18n.MESSAGES["en"]["stage_name"]}}
    if canonical in special.get(table, {}):
        return special[table][canonical]
    if table == "reporters":
        return i18n.MESSAGES["en"].get("reporter:" + canonical, canonical)
    return canonical


def template_path(table):
    return os.path.join(DATA_DIR, table + ".xlf")


def language_path(lang, table):
    return os.path.join(DATA_DIR, lang, table + ".xlf")


def _read_xliff(path, report):
    """Read an XLIFF file; reports a missing or invalid file and returns None."""
    if not os.path.isfile(path):
        report.error(path, None, "this file is missing.")
        return None
    try:
        return i18n.read_xliff(path)
    except (ET.ParseError, ValueError, UnicodeDecodeError) as e:
        where = f" (line {e.position[0]}, column {e.position[1]})" if isinstance(e, ET.ParseError) else ""
        report.error(path, None, f"this is not a valid XLIFF file{where}: {e}.")
    except OSError as e:
        report.error(path, None, f"cannot be read: {e}.")
    return None


def generate_templates():
    """The templates as ``{table: XliffFile}``, from the English source.

    Messages: one unit per key of the English catalogue. Aliases: one unit per
    ``<table>/<canonical value>``; the canonical values are those of the English
    alias tables plus the units that the current template already has (for the
    other values the code has no list, they are added to the template by hand).
    """
    messages = [make_unit(key, text) for key, text in i18n.MESSAGES["en"].items()]
    ids = []
    path = template_path("aliases")
    if os.path.isfile(path):
        try:
            ids = [u.id for u in i18n.read_xliff(path).units]
        except (OSError, ET.ParseError, ValueError):
            pass
    for table, languages in i18n.ALIASES.items():
        ids += [f"{table}/{canonical}" for canonical in languages.get("en", {})]
    tables = list(i18n.ALIASES)
    ids = sorted(dict.fromkeys(ids), key=lambda uid: tables.index(uid.partition("/")[0])
                 if uid.partition("/")[0] in tables else len(tables))
    aliases = [make_unit(uid, alias_source(*uid.split("/", 1)), notes=[INTRO]) for uid in ids]
    return {"messages": make_file("messages", None, messages), "aliases": make_file("aliases", None, aliases)}


def sync_language(template, current, lang, table):
    """A language file brought in line with the template.

    New units are added without target, units that are not in the template are
    removed, the order is that of the template. If the English source of a
    translated unit changed, the unit gets the state ``needs-review-translation``
    and is no longer approved.
    """
    if current is None:
        current = make_file(table, lang, [])
    have = {u.id: u for u in current.units}
    units = []
    for t in template.units:
        unit = have.get(t.id)
        if unit is None:
            unit = make_unit(t.id, t.source, notes=[n for o, n in t.notes])
        elif unit.source != t.source:
            unit.source = t.source
            if unit.target is not None and unit.target.strip():
                _set_state(unit, "needs-review-translation", False)
        units.append(unit)
    return i18n.XliffFile(current.file_attrs, units)


def update(lang=None):
    """Regenerate the templates and bring the language files in line (all languages if ``lang`` is None).

    Returns the paths that changed.
    """
    changed = []

    def store(path, xliff):
        text = format_xliff(xliff).encode("utf-8")
        old = open(path, "rb").read() if os.path.isfile(path) else None
        if old != text:
            write_xliff(path, xliff)
            changed.append(path)

    templates = generate_templates()
    for table, xliff in templates.items():
        store(template_path(table), xliff)
    for code in languages() if lang is None else [lang]:
        for table in XLIFF_TABLES:
            path = language_path(code, table)
            current = None
            if os.path.isfile(path):
                current = i18n.read_xliff(path)
            store(path, sync_language(templates[table], current, code, table))
    return changed


def normalize(lang):
    """Rewrite the files of a language in canonical form. Returns the paths that changed."""
    changed = []
    for table in XLIFF_TABLES:
        path = language_path(lang, table)
        if os.path.isfile(path):
            raw = open(path, "rb").read()
            new = format_xliff(i18n.read_xliff(path)).encode("utf-8")
            if new != raw:
                with open(path, "wb") as f:
                    f.write(new)
                changed.append(path)
    for table in TABLES:
        path = os.path.join(DATA_DIR, lang, table + ".tsv")
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as f:
            raw = f.read()
        header, rows = i18n.read_table(path)
        new = i18n.format_table(header, [fields for number, fields in rows]).encode("utf-8")
        if new != raw:
            with open(path, "wb") as f:
                f.write(new)
            changed.append(path)
    return changed


##
# XLIFF: checks
#

def check_templates(report):
    """The templates must be what ``update`` would generate."""
    for table, xliff in generate_templates().items():
        path = template_path(table)
        if not os.path.isfile(path):
            report.error(path, None, "the template is missing. Run 'python -m pystage.l10n.review update'.")
        elif open(path, "rb").read() != format_xliff(xliff).encode("utf-8"):
            report.error(path, None, "the template does not match the English source in the code (a text was "
                         "added, removed or changed, or the file is not in canonical form). "
                         "Run 'python -m pystage.l10n.review update'.")


def _check_file(path, lang, table, xliff, template, report):
    """Checks common to messages and aliases. Returns {id: unit} (first unit of every id)."""
    if xliff.attr("source-language") != "en":
        report.error(path, None, f"source-language is '{xliff.attr('source-language')}', but must be 'en'.")
    if xliff.attr("target-language") != lang:
        report.error(path, None, f"target-language is '{xliff.attr('target-language')}', but must be '{lang}'.")
    known = {u.id: u for u in template.units} if template else {}
    seen = {}
    for unit in xliff.units:
        uid = unit.id
        if not uid:
            report.error(path, None, "a unit has no id.")
        elif uid in seen:
            report.error(path, None, f"unit '{uid}': appears twice.")
        elif uid not in known:
            report.error(path, None, f"unit '{uid}': does not exist in the template. Units must not be changed "
                         "or added; run 'python -m pystage.l10n.review update' if the English source changed.")
        else:
            seen[uid] = unit
            if unit.source != known[uid].source:
                report.error(path, None, f"unit '{uid}': English changed, translation may be outdated. The file "
                             f"has '{unit.source}', the current English is '{known[uid].source}'. Check the "
                             "translation; 'update' marks it as needing a review.")
        if unit.state is not None and unit.state not in XLIFF_STATES:
            report.error(path, None, f"unit '{uid}': the state '{unit.state}' is unknown. "
                         f"Known states: {', '.join(XLIFF_STATES)}.")
    missing = [u for u in known if u not in seen]
    if missing:
        report.warn(path, None, "units missing (English is used instead; run 'python -m pystage.l10n.review "
                    "update'): " + ", ".join(missing))
    open_units = [u.id for u in seen.values() if not (u.target and u.target.strip())]
    if open_units:
        report.warn(path, None, "not translated yet (English is used instead): " + ", ".join(open_units))
    if open(path, "rb").read() != format_xliff(xliff).encode("utf-8"):
        report.warn(path, None, "the file is not in the canonical form. Run "
                    f"'python -m pystage.l10n.review normalize {lang}'.")
    return seen


def _template(table, report):
    path = template_path(table)
    if not os.path.isfile(path):
        return None  # check_templates reports it
    try:
        return i18n.read_xliff(path)
    except (OSError, ET.ParseError, ValueError):
        return None


def check_messages(lang, report):
    path = language_path(lang, "messages")
    xliff = _read_xliff(path, report)
    if xliff is None:
        return
    english = i18n.MESSAGES["en"]
    for uid, unit in _check_file(path, lang, "messages", xliff, _template("messages", report), report).items():
        if uid not in english or not unit.target or not unit.target.strip():
            continue
        text = unit.target
        if _placeholders(text) != _placeholders(english[uid]):
            report.error(path, None, f"unit '{uid}': the placeholders in curly braces must be exactly the same as "
                         f"in English ({', '.join('{' + p + '}' for p in _placeholders(english[uid])) or 'none'}). "
                         "They are replaced by values while the program runs; do not translate them.")
        else:
            try:
                text.format(**{p: "" for p in _placeholders(text)})
            except (ValueError, IndexError, KeyError):
                report.error(path, None, f"unit '{uid}': curly braces are not used correctly; a literal brace "
                             "must be doubled.")


def check_aliases(lang, report):
    path = language_path(lang, "aliases")
    xliff = _read_xliff(path, report)
    if xliff is None:
        return
    seen = {}
    units = _check_file(path, lang, "aliases", xliff, _template("aliases", report), report)
    for uid, unit in units.items():
        table, _, canonical = uid.partition("/")
        if table not in i18n.ALIASES:
            report.error(path, None, f"unit '{uid}': the table '{table}' does not exist. Known tables: "
                         f"{', '.join(sorted(i18n.ALIASES))}.")
            continue
        for line in (unit.target or "").split("\n"):
            if not line.strip():
                continue
            if line != line.strip():
                report.error(path, None, f"unit '{uid}': the alias '{line}' starts or ends with a blank.")
            folded = (table, line.strip().casefold())
            if folded in seen:
                report.error(path, None, f"unit '{uid}': the alias '{line.strip()}' is already used in unit "
                             f"'{seen[folded]}'.")
                continue
            seen[folded] = uid
    # collisions with the other languages
    for other in languages() + ["en"]:
        if other == lang:
            continue
        for tbl, langs in i18n.ALIASES.items():
            for canonical, names in langs.get(other, {}).items():
                for name in names:
                    mine = seen.get((tbl, name.strip().casefold()))
                    if mine and mine != f"{tbl}/{canonical}":
                        report.error(path, None, f"unit '{mine}': the alias '{name}' means '{mine}' here, but "
                                     f"'{tbl}/{canonical}' in the language '{other}'. An alias must mean the "
                                     "same in all languages.")


def _facade(lang):
    module = importlib.import_module(f"pystage.{lang}")
    return {"sprite": module.sprite_class, "stage": module.stage_class}


def facade_files(lang):
    return {kind: inspect.getsourcefile(cls) for kind, cls in _facade(lang).items()}


def check_api(lang, report):
    path, rows = _read(lang, "api", report)
    try:
        mine = _facade(lang)
    except ImportError:
        report.error(path, None, f"there is no Python package pystage.{lang} for this language.")
        return
    english = _facade("en")
    mapping = {kind: _get_core_names(cls) for kind, cls in mine.items()}  # name -> core
    to_name = {kind: {core: name for name, core in names.items()} for kind, names in mapping.items()}
    to_english = {kind: {core: name for name, core in _get_core_names(cls).items()}
                  for kind, cls in english.items()}
    seen = {}
    names_used = {kind: {} for kind in CLASSES}
    for number, row in rows:
        _check_common(path, number, row, report)
        kind, core, name = row["class"], row["core_method"], row["name"]
        if kind not in CLASSES:
            report.error(path, number, f"class is '{kind}', but must be sprite or stage.")
            continue
        if core not in to_english[kind]:
            report.error(path, number, f"the core method '{core}' does not exist for {kind}. "
                         "Do not change this column.")
            continue
        if (kind, core) in seen:
            report.error(path, number, f"'{core}' appears twice (first in line {seen[(kind, core)]}).")
            continue
        seen[(kind, core)] = number
        if row["english"] != to_english[kind][core]:
            report.error(path, number, f"English changed, translation may be outdated. The table has "
                         f"'{row['english']}', the English method is now '{to_english[kind][core]}'. "
                         "Check the translation, then copy the new English name into the english column.")
        if not name.isidentifier() or keyword.iskeyword(name):
            report.error(path, number, f"'{name}' cannot be used as a method name. Use only letters, digits and "
                         "underscores, no blanks, and do not start with a digit.")
            continue
        if name in names_used[kind]:
            report.error(path, number, f"the name '{name}' is already used in line {names_used[kind][name]}. "
                         "Every name must be unique.")
            continue
        names_used[kind][name] = number
        actual = to_name[kind].get(core)
        if actual != name:
            report.error(path, number, f"the table says '{name}', but the code calls this method '{actual}'. "
                         f"The maintainer must run 'python -m pystage.l10n.review apply {lang}' to change the code.")
    for kind in CLASSES:
        for core in sorted(to_name[kind]):
            if (kind, core) not in seen:
                report.error(path, None, f"the {kind} method '{to_name[kind][core]}' ({core}) has no row in the table.")


def check(lang):
    """Check all tables of a language, returns a Report."""
    report = Report()
    if lang not in languages():
        report.error(os.path.join(DATA_DIR, lang), None, f"there is no data directory for '{lang}'. "
                     f"Available: {', '.join(languages())}.")
        return report
    check_templates(report)
    check_messages(lang, report)
    check_aliases(lang, report)
    check_api(lang, report)
    return report


def apply(lang):
    """Rename the facade methods to the names in api.tsv. Returns (renames, errors)."""
    report = Report()
    path, rows = _read(lang, "api", report)
    if report.errors:
        return [], report.errors
    files = facade_files(lang)
    classes = _facade(lang)
    renames = []
    errors = []
    for kind in CLASSES:
        mapping = _get_core_names(classes[kind])
        to_name = {core: name for name, core in mapping.items()}
        wanted = {}
        for number, row in rows:
            if row["class"] == kind and row["core_method"] in to_name and row["name"] != to_name[row["core_method"]]:
                new = row["name"]
                if not new.isidentifier() or keyword.iskeyword(new):
                    errors.append(f"{_shown(path)}, line {number}: '{new}' cannot be used as a method name.")
                else:
                    wanted[to_name[row["core_method"]]] = (new, number)
        if not wanted:
            continue
        final = [wanted[n][0] if n in wanted else n for n in mapping]
        for new in set(final):
            if final.count(new) > 1:
                errors.append(f"{_shown(path)}: the name '{new}' would be used twice in the {kind} class.")
        existing = set(dir(classes[kind])) - set(mapping)
        for old, (new, number) in wanted.items():
            if new in existing:
                errors.append(f"{_shown(path)}, line {number}: '{new}' is already a different member of the {kind} class.")
        if errors:
            continue
        source = open(files[kind], encoding="utf-8").read()
        for old, (new, number) in wanted.items():
            pattern = re.compile(rf"^(\s+def ){re.escape(old)}(\s*\()", re.M)
            if len(pattern.findall(source)) != 1:
                errors.append(f"{_shown(files[kind])}: could not find the definition of '{old}'.")
        if errors:
            continue
        pattern = re.compile(r"^(\s+def )(\w+)(\s*\()", re.M)

        def sub(match):
            name = match.group(2)
            return match.group(1) + (wanted[name][0] if name in wanted else name) + match.group(3)

        with open(files[kind], "w", encoding="utf-8", newline="") as f:
            f.write(pattern.sub(sub, source))
        for old, (new, number) in wanted.items():
            renames.append(f"{_shown(files[kind])}: {old} -> {new}")
    return renames, errors


def _open_units(lang, report):
    """The units of messages.xlf and aliases.xlf that need work: {table: [(kind, unit)]}."""
    result = {}
    for table in XLIFF_TABLES:
        xliff = _read_xliff(language_path(lang, table), report)
        entries = []
        for unit in xliff.units if xliff else []:
            if not (unit.target and unit.target.strip()):
                entries.append(("untranslated", unit))
            elif (unit.state or "").startswith("needs-"):
                entries.append((unit.state, unit))
            elif not unit.approved:
                entries.append(("to review", unit))
        result[table] = entries
    return result


def todo(lang):
    """What needs work in a language, as text lines.

    messages.xlf and aliases.xlf: units that are translated but not approved,
    units without target and units in a ``needs-*`` state. api.tsv: rows with status ``todo``.
    """
    report = Report()
    out = []
    for table, entries in _open_units(lang, report).items():
        out.append(f"{table}.xlf: {len(entries)} open")
        for kind, unit in entries:
            line = f"  [{kind}] {unit.id}"
            if unit.target and unit.target.strip():
                line += "  |  " + unit.target.replace("\n", " / ")
            else:
                line += "  |  " + unit.source
            out.append(line)
        out.append("")
    path, rows = _read(lang, "api", report)
    open_rows = [(n, r) for n, r in rows if r["status"] == "todo"]
    out.append(f"api.tsv: {len(open_rows)} open")
    for number, row in open_rows:
        line = f"  line {number}: " + "  |  ".join(row[c] for c in ("class", "core_method", "name")) + f"  [{row['origin']}]"
        if row["comment"]:
            line += f"  -- {row['comment']}"
        out.append(line)
    out.append("")
    return out + [f"Problems while reading: {e}" for e in report.errors]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m pystage.l10n.review", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (("check", "check the files of a language (or 'all')"),
                       ("apply", "rename the facade methods to the names in api.tsv"),
                       ("todo", "list the units and rows that still need a review (or translation)"),
                       ("update", "regenerate the templates from the English source and bring the language "
                                  "files in line: new units are added, removed ones dropped, changed sources "
                                  "marked as needing a review (default: all languages)"),
                       ("normalize", "rewrite the files in canonical form (Weblate style)")):
        p = sub.add_parser(name, help=text)
        if name == "update":
            p.add_argument("lang", nargs="?", default="all", help="language code, e.g. de or lt, or 'all' (default)")
        else:
            p.add_argument("lang", help="language code, e.g. de or lt" + ("" if name == "apply" else ", or 'all'"))
    args = parser.parse_args(argv)
    langs = languages() if args.lang == "all" and args.command != "apply" else [args.lang]
    status = 0
    if args.command == "update":
        changed = update(None if args.lang == "all" else args.lang)
        for path in changed:
            print("Wrote " + _shown(path))
        if not changed:
            print("Nothing to change, everything is up to date.")
        return 0
    if args.command == "normalize":
        for lang in langs:
            changed = normalize(lang)
            for path in changed:
                print("Rewrote " + _shown(path))
            if not changed:
                print(f"{lang}: nothing to change, the files are already in canonical form.")
        return 0
    if args.command == "check":
        shown = set()
        for lang in langs:
            report = check(lang)
            for text in report.warnings:
                if text not in shown:
                    print("Note: " + text)
                    shown.add(text)
            for text in report.errors:
                if text not in shown:
                    print("Error: " + text)
                    shown.add(text)
            if report.errors:
                print(f"{lang}: {len(report.errors)} problem(s) found.")
                status = 1
            else:
                print(f"{lang}: the files are fine.")
    elif args.command == "apply":
        renames, errors = apply(args.lang)
        for text in renames:
            print("Renamed " + text)
        for text in errors:
            print("Error: " + text)
        if errors:
            status = 1
        elif not renames:
            print("Nothing to do, the code already uses the names of the table.")
    else:
        for lang in langs:
            print(f"== {lang} ==")
            print("\n".join(todo(lang)))
    return status


if __name__ == "__main__":
    sys.exit(main())

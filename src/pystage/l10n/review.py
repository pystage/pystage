"""Tools for the review of translations.

The translations of a language live in ``pystage/l10n/data/<lang>/`` (see
TRANSLATING.md in the repository): ``messages.xlf``, ``aliases.xlf`` and
``methods.xlf`` are bilingual XLIFF 1.2 files that are reviewed on Hosted
Weblate. The English templates with all units and no translations are
``pystage/l10n/data/messages.xlf``, ``aliases.xlf`` and ``methods.xlf``::

    python -m pystage.l10n.review check <lang>     # find mistakes in the files
    python -m pystage.l10n.review todo <lang>      # list what still needs a review
    python -m pystage.l10n.review update [<lang>]  # regenerate the templates, bring the language files in line
    python -m pystage.l10n.review normalize <lang> # rewrite the files in canonical form
    python -m pystage.l10n.review apply <lang>     # rename facade methods to the names in methods.xlf

``<lang>`` is a language code like ``de`` or ``lt``; everything except ``apply``
also accepts ``all``. English is the authoritative source: the English source
of every unit is compared with the current English texts and method names.
The XLIFF files are written in the style of Weblate, so that a file that is
read and written again is byte-identical (see :func:`format_xliff`).

Method names (``methods.xlf``): the unit id is the core method name (see
:func:`method_unit_id`). Renaming a method in the facade code breaks the
programs of its users, so for the released languages in ``STABLE_LANGUAGES``
a name in ``methods.xlf`` that differs from the code is an error of ``check``,
and ``apply`` renames only with ``--force``. For all other (pre-release)
languages the difference is only a note; ``apply`` renames the methods in the
code (the GitHub action ``apply-translations`` does this after a merge).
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
CLASSES = ("sprite", "stage")
# Released languages: their method names must not change (programs of users depend on them).
STABLE_LANGUAGES = {"de"}
XLIFF_TABLES = ("messages", "aliases", "methods")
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
    ``<table>/<canonical value>``; methods: one unit per core method (see
    :func:`method_unit_id`), from the English facades; the canonical values are those of the English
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
    methods = [make_unit(uid, source, notes=[used_in(kinds)]) for uid, source, kinds in method_layout()]
    return {"messages": make_file("messages", None, messages), "aliases": make_file("aliases", None, aliases),
            "methods": make_file("methods", None, methods)}


def _heir(template_unit, units):
    """A methods unit whose id changed (shared <-> class-specific) takes over the translation of the old unit(s).

    The translation is kept, but must be reviewed again.
    """
    core = template_unit.id.rpartition("/")[2]
    old = [u for u in units if u.id.rpartition("/")[2] == core and u.target and u.target.strip()]
    if not old:
        return None
    unit = make_unit(template_unit.id, old[0].source, old[0].target, False, [n for o, n in old[0].notes])
    _set_state(unit, "needs-review-translation", False)
    return unit


def _refresh_used_in(unit, template_unit):
    """Keep the "Used in" line of the note in line with the template."""
    line = next((n for o, n in template_unit.notes if n.startswith("Used in: ")), None)
    if line is None:
        return
    if not unit.notes:
        unit.notes = [("developer", line)]
        return
    origin, text = unit.notes[0]
    lines = [l for l in text.split("\n") if not l.startswith("Used in: ")] + [line]
    unit.notes[0] = (origin, "\n".join(lines))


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
        if unit is None and table == "methods":
            unit = _heir(t, current.units)
        if unit is None:
            unit = make_unit(t.id, t.source, notes=[n for o, n in t.notes])
        elif unit.source != t.source:
            unit.source = t.source
            if unit.target is not None and unit.target.strip():
                _set_state(unit, "needs-review-translation", False)
        if table == "methods":
            _refresh_used_in(unit, t)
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


def _check_file(path, lang, table, xliff, template, report, fallback="English is used instead"):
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
        report.warn(path, None, f"not translated yet ({fallback}): " + ", ".join(open_units))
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


##
# Method names (methods.xlf)
#

def _core_to_name(cls):
    return {core: name for name, core in _get_core_names(cls).items()}


def english_methods():
    """The method names of the English facade: ``{kind: {core method: name}}``."""
    return {kind: _core_to_name(cls) for kind, cls in _facade("en").items()}


def method_unit_id(kind, core, shared):
    """The id (and resname) of the unit of a method in ``methods.xlf``.

    The id is the core method name (e.g. ``motion_goto_random``): one unit for
    sprite and stage together if the method exists in both classes with the
    same English name, and for a method of only one class. If sprite and stage
    have the same core method with different English names (``control_stop_other``),
    there are two units, ``sprite/<core>`` and ``stage/<core>``.
    """
    return core if shared else f"{kind}/{core}"


def method_layout(english=None):
    """The units of the methods template: ``[(unit id, English name, [classes])]``, sorted by core method."""
    english = english or english_methods()
    layout = []
    for core in sorted(set().union(*(names for names in english.values()))):
        kinds = [k for k in CLASSES if core in english[k]]
        if len(kinds) == 2 and english["sprite"][core] != english["stage"][core]:
            layout += [(method_unit_id(k, core, False), english[k][core], [k]) for k in kinds]
        else:
            layout.append((method_unit_id(kinds[0], core, True), english[kinds[0]][core], kinds))
    return layout


def used_in(kinds):
    return "Used in: " + " and ".join(kinds) + "."


def method_names(lang, english=None):
    """The translated method names of a language: ``{kind: {core method: name}}``.

    Read from ``methods.xlf``; units without target are left out (the code keeps its name).
    """
    path = language_path(lang, "methods")
    names = {kind: {} for kind in CLASSES}
    if not os.path.isfile(path):
        return names
    units = {u.id: u for u in i18n.read_xliff(path).units}
    for uid, source, kinds in method_layout(english):
        unit = units.get(uid)
        if unit is not None and unit.target and unit.target.strip():
            core = uid.rpartition("/")[2]
            for kind in kinds:
                names[kind][core] = unit.target.strip()
    return names


def _valid_name(name):
    return name.isidentifier() and not keyword.iskeyword(name)


def check_methods(lang, report):
    path = language_path(lang, "methods")
    xliff = _read_xliff(path, report)
    try:
        mine = _facade(lang)
    except ImportError:
        report.error(path, None, f"there is no Python package pystage.{lang} for this language.")
        return
    if xliff is None:
        return
    english = english_methods()
    layout = {uid: kinds for uid, source, kinds in method_layout(english)}
    to_name = {kind: _core_to_name(cls) for kind, cls in mine.items()}
    units = _check_file(path, lang, "methods", xliff, _template("methods", report), report,
                        "the code keeps the current name")
    for kind in CLASSES:
        for core in sorted(set(to_name[kind]) ^ set(english[kind])):
            report.error(path, None, f"the core method '{core}' exists only in the {'English' if core in english[kind] else lang} "
                         f"{kind} class. The facades must have the same methods.")
    stable = lang in STABLE_LANGUAGES
    used = {kind: {} for kind in CLASSES}
    wanted = {kind: dict(to_name[kind]) for kind in CLASSES}
    for uid, unit in units.items():
        if uid not in layout or not (unit.target and unit.target.strip()):
            continue
        name, core = unit.target, uid.rpartition("/")[2]
        if not _valid_name(name):
            report.error(path, None, f"unit '{uid}': '{name}' cannot be used as a method name. Use only letters, "
                         "digits and underscores, no blanks or line breaks, and do not start with a digit.")
            continue
        for kind in layout[uid]:
            if name in used[kind]:
                report.error(path, None, f"unit '{uid}': the name '{name}' is already used by '{used[kind][name]}' "
                             f"in the {kind} class. Every name must be unique.")
                continue
            used[kind][name] = uid
            wanted[kind][core] = name
            actual = to_name[kind].get(core)
            if actual is not None and actual != name:
                if stable:
                    report.error(path, None, f"unit '{uid}': the file says '{name}', but the released language "
                                 f"'{lang}' calls this method '{actual}' in the code. Renaming breaks the programs "
                                 f"of the users. Revert the name, or the maintainer renames deliberately with "
                                 f"'python -m pystage.l10n.review apply {lang} --force'.")
                else:
                    report.warn(path, None, f"unit '{uid}': the file says '{name}', the code still calls this method "
                                f"'{actual}' (will be applied after the merge).")
    for kind in CLASSES:
        other = set(dir(mine[kind])) - set(_get_core_names(mine[kind]))
        for core, name in wanted[kind].items():
            if name in other:
                report.error(path, None, f"the name '{name}' ({core}) is already a different member of the {kind} class.")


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
    check_methods(lang, report)
    return report


def apply(lang, force=False):
    """Rename the facade methods to the names in methods.xlf. Returns (renames, errors).

    A stable language (``STABLE_LANGUAGES``) is only renamed with ``force``.
    """
    path = language_path(lang, "methods")
    report = Report()
    xliff = _read_xliff(path, report)
    if xliff is None:
        return [], report.errors
    files = facade_files(lang)
    classes = _facade(lang)
    names = method_names(lang)
    plan = {}
    errors = []
    for kind in CLASSES:
        mapping = _get_core_names(classes[kind])
        to_name = {core: name for name, core in mapping.items()}
        wanted = {}
        for core, new in names[kind].items():
            if core in to_name and new != to_name[core]:
                if not _valid_name(new):
                    errors.append(f"{_shown(path)}: '{new}' cannot be used as a method name.")
                else:
                    wanted[to_name[core]] = new
        if not wanted:
            continue
        final = [wanted.get(n, n) for n in mapping]
        for new in sorted(set(final)):
            if final.count(new) > 1:
                errors.append(f"{_shown(path)}: the name '{new}' would be used twice in the {kind} class.")
        existing = set(dir(classes[kind])) - set(mapping)
        for old, new in wanted.items():
            if new in existing:
                errors.append(f"{_shown(path)}: '{new}' is already a different member of the {kind} class.")
        plan[kind] = wanted
    if plan and lang in STABLE_LANGUAGES and not force:
        errors.append(f"'{lang}' is a released language, renaming its methods breaks the programs of its users. "
                      "Nothing was changed. Use --force if this is intended.")
    if errors:
        return [], errors
    renames = []
    for kind, wanted in plan.items():
        source = open(files[kind], encoding="utf-8").read()
        for old in wanted:
            pattern = re.compile(rf"^(\s+def ){re.escape(old)}(\s*\()", re.M)
            if len(pattern.findall(source)) != 1:
                errors.append(f"{_shown(files[kind])}: could not find the definition of '{old}'.")
        if errors:
            return [], errors
        pattern = re.compile(r"^(\s+def )(\w+)(\s*\()", re.M)

        def sub(match):
            name = match.group(2)
            return match.group(1) + wanted.get(name, name) + match.group(3)

        with open(files[kind], "w", encoding="utf-8", newline="") as f:
            f.write(pattern.sub(sub, source))
        renames += [f"{_shown(files[kind])}: {old} -> {new}" for old, new in wanted.items()]
    return renames, errors


def _open_units(lang, report):
    """The units of the XLIFF files that need work: {table: [(kind, unit)]}."""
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
    units without target and units in a ``needs-*`` state (all three files).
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
    return out + [f"Problems while reading: {e}" for e in report.errors]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m pystage.l10n.review", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (("check", "check the files of a language (or 'all')"),
                       ("apply", "rename the facade methods to the names in methods.xlf (a released language only with --force)"),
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
        if name == "apply":
            p.add_argument("--force", action="store_true",
                           help="rename the methods of a released language, too (breaks the programs of its users)")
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
        renames, errors = apply(args.lang, args.force)
        for text in renames:
            print("Renamed " + text)
        for text in errors:
            print("Error: " + text)
        if errors:
            status = 1
        elif not renames:
            print("Nothing to do, the code already uses the names of methods.xlf.")
    else:
        for lang in langs:
            print(f"== {lang} ==")
            print("\n".join(todo(lang)))
    return status


if __name__ == "__main__":
    sys.exit(main())

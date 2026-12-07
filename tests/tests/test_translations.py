"""The translation tables must be consistent (see TRANSLATING.md).

The behaviour tests work on temporary copies of the real data. Reviewers change that data on Weblate, so these tests
must locate units by id and use roles (STABLE, PRERELEASE) instead of language codes, and never rely on translated
text. A small synthetic fixture language under tests/src/ is planned to decouple them completely.
"""
import importlib
import os
import re

import pytest

from pystage.core import i18n

from pystage.l10n import helptexts, review, scratch

# The roles of the languages: a released language (method names must not change) and one that is still in
# development. Tests of the tool behaviour use the role, never a language code.
STABLE = next(iter(sorted(review.STABLE_LANGUAGES & set(review.languages()))), None)
PRERELEASE = next(iter(sorted(set(review.languages()) - review.STABLE_LANGUAGES)), None)
needs_stable = pytest.mark.skipif(STABLE is None, reason="there is no released language")
needs_prerelease = pytest.mark.skipif(PRERELEASE is None, reason="there is no language that is not released yet")
needs_both = pytest.mark.skipif(STABLE is None or PRERELEASE is None, reason="needs a released and another language")


@pytest.mark.parametrize("lang", review.languages())
def test_tables_are_valid(lang):
    report = review.check(lang)
    assert not report.errors, "\n" + "\n".join(report.errors)


def test_languages_found():
    assert review.STABLE_LANGUAGES <= set(review.languages())
    assert "scratch" not in review.languages()  # the snapshots of Scratch's translations are no language


def _copy_data(tmp_path, monkeypatch):
    import shutil
    shutil.copytree(review.DATA_DIR, tmp_path / "data")
    monkeypatch.setattr(review, "DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def _edit_unit(path, uid, edit):
    """Change one unit of an XLIFF file, found by its id."""
    xliff = i18n.read_xliff(str(path))
    unit = next(u for u in xliff.units if u.id == uid)
    edit(unit)
    review.write_xliff(str(path), xliff)


def _unit(path, uid):
    return next(u for u in i18n.read_xliff(str(path)).units if u.id == uid)


def _set_target(path, uid, target, state="translated", approved=False):
    """Set the target (None removes it) and the state of a unit; the unit is not approved unless asked for."""
    def edit(unit):
        unit.target = target
        unit.target_attrs = []
        if target is not None:
            review._set_state(unit, state, approved)
        else:
            unit.attrs = [(k, v) for k, v in unit.attrs if k != "approved"]
    _edit_unit(path, uid, edit)


def _set_state(path, uid, state, approved=False):
    """Set state and approval of a unit and keep its target (the English text if it has none)."""
    def edit(unit):
        if unit.target is None:
            unit.target = unit.source
        review._set_state(unit, state, approved)
    _edit_unit(path, uid, edit)


def _set_source(path, uid, source):
    _edit_unit(path, uid, lambda unit: setattr(unit, "source", source))


def _rename_unit(path, old, new):
    _edit_unit(path, old, lambda unit: setattr(
        unit, "attrs", [(k, new if k in ("id", "resname") else v) for k, v in unit.attrs]))


@needs_prerelease
def test_check_reports_damage(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "messages.xlf"
    # a changed placeholder, an unknown unit and a bad state
    _set_target(path, "variable_missing", "Test {other_name}")
    _rename_unit(path, "list_missing", "list_gone")
    _set_state(path, "list_exists", "maybe")
    report = review.check(PRERELEASE)
    errors = "\n".join(report.errors)
    assert "unit 'variable_missing': the placeholders" in errors
    assert "unit 'list_gone': does not exist in the template" in errors
    assert "state 'maybe' is unknown" in errors
    assert any("list_missing" in w for w in report.warnings)  # unit missing


@needs_prerelease
def test_check_reports_outdated_source(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    _set_source(data / PRERELEASE / "messages.xlf", "list_missing", "The list {name} is gone.")
    assert any("English changed" in e for e in review.check(PRERELEASE).errors)


@needs_stable
def test_check_reports_bad_aliases(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / STABLE / "aliases.xlf"
    by_table = {}
    for unit in i18n.read_xliff(str(path)).units:
        if i18n.alias_lines(unit.target):
            by_table.setdefault(unit.id.partition("/")[0], []).append(unit)
    first, second = next(units[:2] for units in by_table.values() if len(units) >= 2)
    other = i18n.alias_lines(second.target)[0]
    # a blank at the end of a line, and the alias of another unit
    _set_target(path, first.id, i18n.alias_lines(first.target)[0] + " \n" + other)
    errors = "\n".join(review.check(STABLE).errors)
    assert "starts or ends with a blank" in errors
    assert f"'{other}' is already used in unit" in errors


@needs_prerelease
def test_check_reports_invalid_xml(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "aliases.xlf"
    path.write_text(path.read_text(encoding="utf-8").replace("</body>", ""), encoding="utf-8")
    errors = review.check(PRERELEASE).errors
    assert any("not a valid XLIFF file (line" in e for e in errors)


@needs_prerelease
def test_check_reports_stale_template(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    (data / "messages.xlf").unlink()
    assert any("template is missing" in e for e in review.check(PRERELEASE).errors)
    review.update()
    assert not review.check(PRERELEASE).errors
    monkeypatch.setitem(i18n.MESSAGES["en"], "new_message", "A new message {x}.")
    assert any("template does not match" in e for e in review.check(PRERELEASE).errors)


@needs_prerelease
def test_todo(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "messages.xlf"
    _set_target(path, "list_missing", "Test {name}", state="needs-review-translation")
    _set_target(path, "svg_notice", "Test notice", state="translated")  # translated, but not approved
    _set_target(path, "variable_missing", None)
    out = "\n".join(review.todo(PRERELEASE))
    assert "[needs-review-translation] list_missing" in out
    assert "[to review] svg_notice" in out
    assert "methods.xlf:" in out
    assert not any("variable_missing" in line and "[untranslated]" not in line for line in review.todo(PRERELEASE))


@needs_both
def test_update(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    review.update()  # pending renames in methods.xlf change the notes of helptexts.xlf: bring the copy up to date
    assert review.update() == []
    path = data / PRERELEASE / "messages.xlf"
    _set_target(path, "list_missing", "Test {name}", state="final", approved=True)
    _set_target(path, "variable_missing", "Test {name}", state="final", approved=True)
    # work on a copy: monkeypatch would restore a deleted key at the end and change the order of the catalogue
    english = dict(i18n.MESSAGES["en"])
    monkeypatch.setitem(i18n.MESSAGES, "en", english)
    english["new_message"] = "A new message {x}."
    english["list_missing"] = "The list {name} is gone."
    del english["list_exists"]
    changed = review.update(PRERELEASE)
    assert str(data / "messages.xlf") in changed and str(path) in changed
    assert str(data / STABLE / "messages.xlf") not in changed  # only the template and one language
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert units["new_message"].target is None and units["new_message"].source == "A new message {x}."
    assert "list_exists" not in units
    unit = units["list_missing"]
    assert unit.source == "The list {name} is gone." and unit.state == "needs-review-translation"
    assert not unit.approved and unit.target == "Test {name}"
    assert units["variable_missing"].approved
    # the template has no targets, update of all languages brings the others in line, and then nothing is left to do
    template = i18n.read_xliff(str(data / "messages.xlf"))
    assert all(u.target is None for u in template.units)
    review.update()
    assert review.update() == []
    # a new language folder gets files from the templates
    (data / "xx").mkdir()
    assert str(data / "xx" / "aliases.xlf") in review.update("xx")
    xx = i18n.read_xliff(str(data / "xx" / "aliases.xlf"))
    assert xx.attr("target-language") == "xx" and all(u.target is None for u in xx.units)


def test_update_alias_sources():
    template = {u.id: u for u in i18n.read_xliff(os.path.join(review.DATA_DIR, "aliases.xlf")).units}
    assert template["sprites/_mouse_"].source == "mouse-pointer"
    assert template["sprites/_stage_"].source == "Stage"
    assert template["reporters/motion_xposition"].source == "x position"
    assert template["keys/space"].source == "space"


def _xliff_files():
    found = []
    for root, dirs, files in os.walk(review.DATA_DIR):
        found += [os.path.join(root, f) for f in files if f.endswith(".xlf")]
    return sorted(found + [WEBLATE_FIXTURE])


WEBLATE_FIXTURE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src", "translations",
                               "weblate-lt-aliases.xlf")


@pytest.mark.parametrize("path", _xliff_files(), ids=lambda p: os.path.relpath(p, os.path.dirname(WEBLATE_FIXTURE)))
def test_xliff_roundtrip_is_byte_identical(path):
    # the fixture was written by Weblate: our writer reproduces its style exactly
    with open(path, "rb") as f:
        raw = f.read()
    assert review.format_xliff(i18n.read_xliff(path)).encode("utf-8") == raw


def test_repository_has_all_xliff_files():
    names = {os.path.relpath(p, review.DATA_DIR) for p in _xliff_files() if review.DATA_DIR in p}
    assert {"messages.xlf", "aliases.xlf", "methods.xlf"} <= names
    for lang in review.languages():
        assert {f"{lang}/messages.xlf", f"{lang}/aliases.xlf", f"{lang}/methods.xlf"} <= names


def test_loader_reads_targets(tmp_path):
    path = tmp_path / "a.xlf"
    path.write_text(review.format_xliff(review.make_file("aliases", "xx", [
        review.make_unit("keys/space", "space", "Spatium\n\n  Leer \n", False),
        review.make_unit("keys/enter", "enter"),
    ])), encoding="utf-8")
    units = i18n.read_xliff(str(path)).units
    assert [u.id for u in units] == ["keys/space", "keys/enter"]
    assert i18n.alias_lines(units[0].target) == ["Spatium", "Leer"]
    assert units[1].target is None and units[0].state == "translated"


def _read_aliases(lang):
    """What the loader must make of aliases.xlf of a language: {table: {canonical value: [aliases]}}."""
    expected = {}
    for unit in i18n.read_xliff(os.path.join(review.DATA_DIR, lang, "aliases.xlf")).units:
        table, _, canonical = unit.id.partition("/")
        if table in i18n.ALIASES and canonical and i18n.alias_lines(unit.target):
            expected.setdefault(table, {})[canonical] = i18n.alias_lines(unit.target)
    return expected


@needs_both
def test_loader_survives_damaged_files(tmp_path, monkeypatch):
    import shutil
    expected = _read_aliases(STABLE)
    shutil.copytree(review.DATA_DIR, tmp_path / "data")
    (tmp_path / "data" / PRERELEASE / "messages.xlf").write_text("<xliff><oops>", encoding="utf-8")
    (tmp_path / "data" / PRERELEASE / "aliases.xlf").write_bytes(b"\xff\xfe not xml")
    (tmp_path / "data" / STABLE / "messages.xlf").unlink()
    saved = ({k: dict(v) for k, v in i18n.MESSAGES.items()},
             {t: {l: dict(e) for l, e in langs.items()} for t, langs in i18n.ALIASES.items()}, i18n._DATA_DIR)
    try:
        for langs in i18n.ALIASES.values():
            for lang in [l for l in langs if l != "en"]:
                del langs[lang]
        for lang in [l for l in i18n.MESSAGES if l != "en"]:
            del i18n.MESSAGES[lang]
        monkeypatch.setattr(i18n, "_DATA_DIR", str(tmp_path / "data"))
        i18n._load_languages()  # must not raise
        assert i18n.MESSAGES[PRERELEASE] == {} and STABLE not in i18n.MESSAGES
        assert all(PRERELEASE not in langs for langs in i18n.ALIASES.values())
        assert {t: langs[STABLE] for t, langs in i18n.ALIASES.items() if STABLE in langs} == expected
    finally:
        i18n.MESSAGES.clear()
        i18n.MESSAGES.update(saved[0])
        for t, langs in saved[1].items():
            i18n.ALIASES[t].clear()
            i18n.ALIASES[t].update(langs)


@pytest.mark.parametrize("lang", review.languages())
def test_loaded_values(lang):
    # the loader makes what the files say of the translations: the targets as they are, the aliases split per line
    for unit in i18n.read_xliff(os.path.join(review.DATA_DIR, lang, "messages.xlf")).units:
        if unit.target and unit.target.strip():
            assert i18n.MESSAGES[lang][unit.id] == unit.target
    expected = _read_aliases(lang)
    assert {t: langs[lang] for t, langs in i18n.ALIASES.items() if lang in langs} == expected


##
# Method names (methods.xlf)
#

def _method_uid(kind, core):
    """The id of the unit of a method in methods.xlf."""
    return next(uid for uid, source, kinds in review.method_layout() if kind in kinds and uid.rpartition("/")[2] == core)


def _set_method_name(path, kind, core, name):
    _set_target(path, _method_uid(kind, core), name)


def _facade_names(lang):
    from pystage.l10n.api import _get_core_names
    module = importlib.import_module(f"pystage.{lang}")
    return {kind: {core: name for name, core in _get_core_names(cls).items()}
            for kind, cls in (("sprite", module.sprite_class), ("stage", module.stage_class))}


def test_method_units_layout():
    layout = review.method_layout()
    ids = [uid for uid, source, kinds in layout]
    assert len(ids) == len(set(ids)) == 198
    by_id = {uid: kinds for uid, source, kinds in layout}
    assert by_id["control_create_clone_of_myself"] == ["sprite"]
    assert by_id["motion_goto_random"] == ["sprite"]
    assert by_id["control_create_clone_of_sprite"] == ["sprite", "stage"]  # same English name in both classes
    shared = [uid for uid, kinds in by_id.items() if len(kinds) == 2]
    assert len(shared) == 118  # 119 methods are in both classes, control_stop_other has two units
    assert by_id["sprite/control_stop_other"] == ["sprite"] and by_id["stage/control_stop_other"] == ["stage"]
    assert "control_stop_other" not in by_id
    assert review.method_unit_id("stage", "x", True) == "x" and review.method_unit_id("stage", "x", False) == "stage/x"


@pytest.mark.parametrize("lang", review.languages())
def test_method_names_cover_the_facade(lang):
    names = review.method_names(lang)
    english = review.english_methods()
    for kind in review.CLASSES:
        assert set(names[kind]) <= set(english[kind]), (lang, kind)
        assert len(set(names[kind].values())) == len(names[kind])  # unique per class
        if lang in review.STABLE_LANGUAGES:  # released: the file is complete and exactly what the code has
            assert set(names[kind]) == set(english[kind]), (lang, kind)
            assert names[kind] == _facade_names(lang)[kind]


def test_methods_template_has_no_targets():
    template = i18n.read_xliff(os.path.join(review.DATA_DIR, "methods.xlf"))
    assert all(u.target is None and u.source.isidentifier() for u in template.units)


@needs_stable
def test_stable_rename_is_an_error(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    old = _facade_names(STABLE)["sprite"]["motion_movesteps"]
    _set_method_name(data / STABLE / "methods.xlf", "sprite", "motion_movesteps", "test_name_one")
    report = review.check(STABLE)
    assert any(f"released language '{STABLE}'" in e and "'test_name_one'" in e and f"'{old}'" in e for e in report.errors)


@needs_prerelease
def test_non_stable_rename_is_a_note(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    _set_method_name(data / PRERELEASE / "methods.xlf", "sprite", "motion_movesteps", "test_name_one")
    report = review.check(PRERELEASE)
    assert not report.errors
    assert any("'test_name_one'" in w and "will be applied after the merge" in w for w in report.warnings)


@needs_prerelease
def test_check_reports_bad_method_names(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "methods.xlf"
    _set_method_name(path, "sprite", "motion_movesteps", "test name blank")  # blank
    _set_method_name(path, "sprite", "motion_turnright", "class")  # keyword
    _set_method_name(path, "sprite", "motion_gotoxy", "test_name_dup")
    _set_method_name(path, "sprite", "motion_turnleft", "test_name_dup")  # duplicate
    errors = "\n".join(review.check(PRERELEASE).errors)
    assert "'test name blank' cannot be used as a method name" in errors
    assert "'class' cannot be used as a method name" in errors
    assert "the name 'test_name_dup' is already used by 'motion_gotoxy' in the sprite class" in errors


@needs_prerelease
def test_check_reports_english_drift(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "methods.xlf"
    _set_source(path, "motion_movesteps", "move_some_steps")
    errors = "\n".join(review.check(PRERELEASE).errors)
    assert "English changed" in errors and "move_some_steps" in errors
    # units that are not in the template
    _rename_unit(path, "motion_movesteps", "motion_walk")
    errors = "\n".join(review.check(PRERELEASE).errors)
    assert "unit 'motion_walk': does not exist in the template" in errors


@needs_prerelease
def test_update_marks_changed_english_method(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    # a language file with an older English name (as after a rename of the English method) is marked as
    # needing a review by update
    path = data / PRERELEASE / "methods.xlf"
    _set_target(path, "motion_movesteps", "test_name_one", state="final", approved=True)
    _set_source(path, "motion_movesteps", "move_steps")
    before = {u.id: u.approved for u in i18n.read_xliff(str(path)).units}
    review.update(PRERELEASE)
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert all(units[uid].approved == a for uid, a in before.items() if uid != "motion_movesteps")
    unit = units["motion_movesteps"]
    assert unit.source == {uid: source for uid, source, kinds in review.method_layout()}["motion_movesteps"]
    assert unit.state == "needs-review-translation" and not unit.approved
    assert unit.target == "test_name_one"
    assert review.update(PRERELEASE) == []
    assert not review.check(PRERELEASE).errors


@needs_prerelease
def test_update_keeps_translation_when_unit_ids_change(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "methods.xlf"
    _set_target(path, "sprite/control_stop_other", "test_name_one", state="final", approved=True)
    xliff = i18n.read_xliff(str(path))
    unit = next(u for u in xliff.units if u.id == "sprite/control_stop_other")
    unit.attrs = [(k, "control_stop_other" if k in ("id", "resname") else v) for k, v in unit.attrs]
    xliff.units = [u for u in xliff.units if u.id != "stage/control_stop_other"]
    review.write_xliff(str(path), xliff)
    review.update(PRERELEASE)
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert "control_stop_other" not in units
    assert units["sprite/control_stop_other"].target == "test_name_one"
    assert units["sprite/control_stop_other"].state == "needs-review-translation"
    # both new units take over the translation of the old one; it has to be reviewed again
    assert units["stage/control_stop_other"].target == "test_name_one"
    assert units["stage/control_stop_other"].state == "needs-review-translation"


def _copy_facades(tmp_path, monkeypatch):
    """Apply works on the source files of the facades: let the module of a language point to copies."""
    import shutil
    for lang in review.languages():
        module = importlib.import_module(f"pystage.{lang}")
        target = tmp_path / "facades" / lang
        shutil.copytree(os.path.dirname(module.__file__), target, ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path / "facades"


@needs_prerelease
def test_apply_renames_non_stable_language(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _copy_facades(tmp_path, monkeypatch)
    old = _facade_names(PRERELEASE)["sprite"]["motion_movesteps"]
    _set_method_name(data / PRERELEASE / "methods.xlf", "sprite", "motion_movesteps", "test_name_one")
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    renames, errors = review.apply(PRERELEASE)
    # the repository data may hold pending renames of its own: look at the one of this test only
    mine = [r for r in renames if "test_name_one" in r]
    assert not errors and len(mine) == 1 and f"{old} -> test_name_one" in mine[0]
    source = (facades / PRERELEASE / "sprite.py").read_text(encoding="utf-8")
    assert "def test_name_one(" in source and f"def {old}(" not in source
    assert not review.check(PRERELEASE).errors  # facade copies are not what check imports: only the note remains


@needs_prerelease
def test_apply_renames_shared_method_in_both_classes(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _copy_facades(tmp_path, monkeypatch)
    names = _facade_names(PRERELEASE)
    # one unit for a method that has the same English name in both classes
    shared = next(uid for uid, source, kinds in review.method_layout()
                  if len(kinds) == 2 and uid in names["sprite"] and uid in names["stage"])
    _set_method_name(data / PRERELEASE / "methods.xlf", "sprite", shared, "test_name_shared")
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    renames, errors = review.apply(PRERELEASE)
    assert not errors and len([r for r in renames if "test_name_shared" in r]) == 2
    for kind in review.CLASSES:
        assert "def test_name_shared(" in (facades / PRERELEASE / f"{kind}.py").read_text(encoding="utf-8")


@needs_stable
def test_apply_refuses_stable_language_without_force(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _copy_facades(tmp_path, monkeypatch)
    _set_method_name(data / STABLE / "methods.xlf", "sprite", "motion_movesteps", "test_name_one")
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    before = (facades / STABLE / "sprite.py").read_bytes()
    renames, errors = review.apply(STABLE)
    assert renames == [] and any("released language" in e for e in errors)
    assert (facades / STABLE / "sprite.py").read_bytes() == before
    renames, errors = review.apply(STABLE, force=True)
    assert not errors and len([r for r in renames if "test_name_one" in r]) == 1
    assert "def test_name_one(" in (facades / STABLE / "sprite.py").read_text(encoding="utf-8")


@needs_stable
def test_apply_command_line(tmp_path, monkeypatch, capsys):
    data = _copy_data(tmp_path, monkeypatch)
    _set_method_name(data / STABLE / "methods.xlf", "sprite", "motion_movesteps", "test_name_one")
    assert review.main(["apply", STABLE]) == 1
    assert "released language" in capsys.readouterr().out


##
# Help texts (helptexts.xlf)
#

def _patch_facades(tmp_path, monkeypatch):
    facades = _copy_facades(tmp_path, monkeypatch)
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    return facades


def _help_unit(lang, uid):
    return {u.id: u for u in i18n.read_xliff(review.language_path(lang, "helptexts")).units}[uid]


def _facade_docs(facades, lang):
    """The methods of the facade copies of a language: {kind: {core method: helptexts.Method}}."""
    result = {}
    for kind in review.CLASSES:
        source = (facades / lang / f"{kind}.py").read_text(encoding="utf-8")
        result[kind] = {m.core: m for m in helptexts.read_methods(source).values() if m.core}
    return result


def _code_only(facades, lang):
    """The facade files with all docstrings replaced: what must stay the same when help texts are applied."""
    result = {}
    for kind in review.CLASSES:
        source = (facades / lang / f"{kind}.py").read_text(encoding="utf-8")
        result[kind] = helptexts.replace_docstrings(source, {n: "x" for n in helptexts.read_methods(source)})
    return result


def _scratch_line(kind, core, lang):
    return scratch.render_line(scratch.load_spec(), kind, core, lang, set())


@pytest.mark.parametrize("lang", ["en"] + review.languages())
def test_docstrings_parse_and_render_exactly(lang):
    for path in review.facade_files(lang).values():
        with open(path, encoding="utf-8") as f:
            source = f.read()
        methods = helptexts.read_methods(source)
        assert len(methods) in (190, 126)
        for m in methods.values():
            assert helptexts.render_docstring(helptexts.parse_docstring(m.docstring)) == m.docstring, m.name
        # the source text of the literals is reproduced, too
        assert helptexts.replace_docstrings(source, {n: m.docstring for n, m in methods.items()}) == source


def test_helptext_template_layout():
    template = i18n.read_xliff(os.path.join(review.DATA_DIR, "helptexts.xlf"))
    ids = [u.id for u in template.units]
    assert len(ids) == len(set(ids)) == 491
    assert all(u.target is None for u in template.units)
    assert not any("scratch" in i for i in ids)  # the Scratch line is not translated on Weblate
    assert {"type/number", "type/str or int", "control_create_clone_of_sprite/description",
            "control_create_clone_of_sprite/param/sprite", "operator_round/details", "data_itemoflist/returns"} <= set(ids)
    # sprite and stage text differ in English: class-specific units
    assert "sprite/control_stop_other/description" in ids and "stage/control_stop_other/description" in ids
    assert "control_stop_other/description" not in ids and "control_stop_all/description" in ids
    assert "pen_clear/description" in ids and not any("/pen_clear/" in i for i in ids)  # the same text in both classes
    unit = next(u for u in template.units if u.id == "control_create_clone_of_sprite/param/sprite")
    assert unit.notes[0][1] == "Method: create_clone_of_sprite\nParameter: sprite\nUsed in: sprite and stage."


@pytest.mark.parametrize("lang", review.languages())
def test_conversion_is_lossless(lang, tmp_path, monkeypatch):
    # the committed file may have been reviewed since: convert the facade docstrings into a copy of the data ...
    data = _copy_data(tmp_path, monkeypatch)
    path = review.language_path(lang, "helptexts")
    assert str(path).startswith(str(data))
    with open(path, "wb") as f:
        f.write(review.format_xliff(review.import_helptexts(lang)).encode("utf-8"))
    # ... and applying it reproduces the facade files byte for byte
    facades = _patch_facades(tmp_path, monkeypatch)
    before = {k: (facades / lang / f"{k}.py").read_bytes() for k in review.CLASSES}
    assert review.apply_helptexts(lang) == ([], [])
    assert before == {k: (facades / lang / f"{k}.py").read_bytes() for k in review.CLASSES}
    docs, errors = review.help_docstrings(lang)
    assert not errors and (len(docs["sprite"]), len(docs["stage"])) == (190, 126)


@pytest.mark.parametrize("lang", review.languages())
def test_converted_units_are_not_approved(lang):
    # the committed files may have been reviewed and approved since: look at a fresh conversion
    assert review.HELP_APPROVED is False
    xliff = review.import_helptexts(lang)
    units = {u.id: u for u in xliff.units}
    assert not any(u.approved for u in xliff.units)
    origin = review.HELP_ORIGIN.get(lang, review.HELP_ORIGIN_DEFAULT)
    for unit in xliff.units:
        note = unit.notes[0][1].split("\n")
        flagged = review.HELP_SCRATCH_COMMENT in note  # a text that is only the one of the Scratch block
        assert unit.state == ("needs-translation" if flagged else "translated"), unit.id
        assert (note[0] == origin) == (unit.target is not None), unit.id
    assert units["type/number"].target and units["type/number"].notes[0][1].startswith("Origin: ")
    unit = units["operator_join/description"]
    assert unit.target and unit.state in ("translated", "needs-translation")
    assert "Method: " in unit.notes[0][1]


@needs_stable
def test_apply_writes_helptexts_and_keeps_scratch_lines(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    assert not review.apply_helptexts(STABLE)[1]  # the copies are in line with the committed data
    before, code = _facade_docs(facades, STABLE), _code_only(facades, STABLE)
    path = data / STABLE / "helptexts.xlf"
    _set_target(path, "control_stop_all/description", "Test text one.")
    _set_target(path, "control_wait/param/secs", "Test text two.")
    _set_target(path, "type/number", "test_type")
    changed, errors = review.apply_helptexts(STABLE)
    assert not errors and len(changed) == 2
    after = _facade_docs(facades, STABLE)
    for kind in review.CLASSES:
        stop = helptexts.parse_docstring(after[kind]["control_stop_all"].docstring)
        assert stop.description == "Test text one."
        assert stop.scratch == helptexts.parse_docstring(before[kind]["control_stop_all"].docstring).scratch
        param = helptexts.parse_docstring(after[kind]["control_wait"].docstring).params[0]
        assert (param.type, param.description) == ("test_type", "Test text two.")
    # only docstrings changed, the code did not
    assert _code_only(facades, STABLE) == code
    assert review.apply_helptexts(STABLE) == ([], [])  # nothing left to do


@needs_prerelease
def test_apply_helptexts_falls_back_to_english(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    path = data / PRERELEASE / "helptexts.xlf"
    _set_target(path, "control_stop_all/description", None)
    _set_target(path, "type/number", "")
    review.apply_helptexts(PRERELEASE)
    docs = _facade_docs(facades, PRERELEASE)["sprite"]
    en = review._english_docs()[1]["sprite"]
    stop = helptexts.parse_docstring(docs["control_stop_all"].docstring)
    assert stop.description == en["control_stop_all"].description
    assert stop.scratch == _scratch_line("sprite", "control_stop_all", PRERELEASE)
    wait = helptexts.parse_docstring(docs["control_wait"].docstring).params[0]
    assert wait.type == en["control_wait"].params[0].type
    # the Scratch line is generated from Scratch's translations, also where the facade had none
    join = helptexts.parse_docstring(docs["operator_join"].docstring)
    assert join.scratch == _scratch_line("sprite", "operator_join", PRERELEASE)


@needs_prerelease
def test_apply_helptexts_puts_generated_scratch_line_between_paragraphs(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    _set_target(data / PRERELEASE / "helptexts.xlf", "operator_round/details", "Test details.")
    review.apply_helptexts(PRERELEASE)
    docstring = _facade_docs(facades, PRERELEASE)["sprite"]["operator_round"].docstring
    line = _scratch_line("sprite", "operator_round", PRERELEASE)
    assert line is not None
    assert f"\n\n        {line}\n\n        Test details.\n\n        Parameters" in docstring
    assert helptexts.parse_docstring(docstring).details == "Test details."


@needs_prerelease
def test_apply_command_line_helptexts_flags(tmp_path, monkeypatch, capsys):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    _set_method_name(data / PRERELEASE / "methods.xlf", "sprite", "motion_movesteps", "test_name_one")
    _set_target(data / PRERELEASE / "helptexts.xlf", "control_stop_all/description", "Test text one.")
    assert review.main(["apply", PRERELEASE, "--helptexts-only"]) == 0
    source = (facades / PRERELEASE / "sprite.py").read_text(encoding="utf-8")
    assert "Test text one." in source and "test_name_one" not in source
    _set_target(data / PRERELEASE / "helptexts.xlf", "control_stop_all/description", "Test text two.")
    assert review.main(["apply", PRERELEASE, "--names-only"]) == 0
    source = (facades / PRERELEASE / "sprite.py").read_text(encoding="utf-8")
    assert "test_name_one" in source and "Test text two." not in source


@needs_stable
def test_apply_helptexts_for_stable_language_keeps_names(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    _set_target(data / STABLE / "helptexts.xlf", "control_stop_all/description", "Test text one.")
    assert review.main(["apply", STABLE]) == 0
    assert "Test text one." in (facades / STABLE / "sprite.py").read_text(encoding="utf-8")


@needs_prerelease
def test_check_notes_pending_helptexts(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    review.apply_helptexts(PRERELEASE)  # the copies are in line with the committed data
    assert not any("help text" in w for w in review.check(PRERELEASE).warnings)
    _set_target(data / PRERELEASE / "helptexts.xlf", "control_stop_all/description", "Test text for the note.")
    _set_target(data / PRERELEASE / "helptexts.xlf", "type/bool", "test_bool")
    report = review.check(PRERELEASE)
    assert not report.errors
    note = next(w for w in report.warnings if "help text" in w)
    assert "will be applied after the merge" in note and "helptexts.xlf" in note
    assert re.search(r"\b\d+ help text\(s\)", note)


@needs_prerelease
def test_check_reports_bad_helptexts(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "helptexts.xlf"
    _set_target(path, "type/bool", "test\nbool")
    _rename_unit(path, "control_stop_all/description", "control_stop_all/summary")
    errors = "\n".join(review.check(PRERELEASE).errors)
    assert "a type must be on one line" in errors
    assert "unit 'control_stop_all/summary': does not exist in the template" in errors


@needs_stable
def test_check_reports_stale_helptext_template(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    (data / "helptexts.xlf").unlink()
    assert any("template is missing" in e for e in review.check(STABLE).errors)
    review.update()
    assert not review.check(STABLE).errors


@needs_prerelease
def test_update_marks_changed_english_helptext(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "helptexts.xlf"
    uid = "control_stop_all/description"
    old = _unit(data / "helptexts.xlf", uid).source
    _set_target(path, uid, "Test text one.", state="final", approved=True)
    _set_source(path, uid, "Stops all scripts.")
    assert any("English changed" in e for e in review.check(PRERELEASE).errors)
    before = {u.id: u.state for u in i18n.read_xliff(str(path)).units}
    review.update(PRERELEASE)
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    unit = units[uid]
    assert unit.source == old and unit.state == "needs-review-translation" and not unit.approved
    assert unit.target == "Test text one."
    assert all(units[i].state == state for i, state in before.items() if i != uid)  # the others are untouched
    assert review.update(PRERELEASE) == [] and not review.check(PRERELEASE).errors


@needs_prerelease
def test_update_adds_and_removes_helptext_units(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "helptexts.xlf"
    xliff = i18n.read_xliff(str(path))
    xliff.units = [u for u in xliff.units if u.id != "control_wait/description"]
    stray = review.make_unit("control_wait/gone", "x")
    xliff.units.append(stray)
    review.write_xliff(str(path), xliff)
    changed = review.update(PRERELEASE)
    assert str(path) in changed
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert "control_wait/gone" not in units
    assert units["control_wait/description"].target is None
    assert units["control_wait/description"].notes[0][1].startswith("Method: ")  # notes are generated
    assert len(units) == 491


@needs_prerelease
def test_update_keeps_translation_when_unit_ids_split(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "helptexts.xlf"
    _set_target(path, "sprite/control_stop_other/description", "Test text one.")
    _rename_unit(path, "sprite/control_stop_other/description", "control_stop_other/description")
    review.update(PRERELEASE)
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert units["sprite/control_stop_other/description"].target == "Test text one."
    assert units["sprite/control_stop_other/description"].state == "translated"
    assert "control_stop_other/description" not in units


@needs_stable
def test_normalize_covers_helptexts(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / STABLE / "helptexts.xlf"
    original = path.read_bytes()
    path.write_bytes(original.replace(b"\n        <note", b"\n          <note", 1))
    assert review.normalize(STABLE) == [str(path)]
    assert path.read_bytes() == original


@needs_prerelease
def test_todo_groups_helptexts_per_method(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / PRERELEASE / "helptexts.xlf"
    _set_target(path, "control_wait/description", None)
    _set_target(path, "control_wait/param/secs", "Test text one.")
    _set_target(path, "type/None", "test_none")
    _set_target(path, "sprite/control_stop_other/description", "Test text two.")
    units = i18n.read_xliff(str(path)).units
    open_units = [u for u in units if not (u.target and u.target.strip()) or (u.state or "").startswith("needs-")
                  or not u.approved]
    out = "\n".join(review.todo(PRERELEASE))
    assert f"helptexts.xlf: {len(open_units)} open" in out
    assert "  control_wait: [untranslated] description; [to review] param/secs" in out
    assert any(line.startswith("  types: ") and "[to review] " in line and "None" in line for line in out.split("\n"))
    assert "  sprite/control_stop_other: [to review] description" in out


@pytest.mark.parametrize("lang", ["en"] + review.languages())
def test_facade_helptext_methods_match_core_names(lang):
    from pystage.l10n.api import _get_core_names
    for kind, methods in review._facade_methods(lang).items():
        cls = review._facade(lang)[kind]
        assert {m.name: m.core for m in methods.values()} == {n: c for n, c in _get_core_names(cls).items() if n != "__init__"}

"""The translation tables must be consistent (see TRANSLATING.md)."""
import importlib
import os
import re

import pytest

from pystage.core import i18n

from pystage.l10n import review


@pytest.mark.parametrize("lang", review.languages())
def test_tables_are_valid(lang):
    report = review.check(lang)
    assert not report.errors, "\n" + "\n".join(report.errors)


def test_languages_found():
    assert {"de", "lt"} <= set(review.languages())


def _copy_data(tmp_path, monkeypatch):
    import shutil
    shutil.copytree(review.DATA_DIR, tmp_path / "data")
    monkeypatch.setattr(review, "DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def test_check_reports_damage(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "messages.xlf"
    text = path.read_text(encoding="utf-8")
    # a changed placeholder, an unknown unit and a bad state
    text = text.replace("Kintamojo {name} nėra.", "Kintamojo {vardas} nėra.")
    text = text.replace('id="list_missing" resname="list_missing"', 'id="list_gone" resname="list_gone"')
    text = text.replace('<target state="final">Sąrašo', '<target state="maybe">Sąrašo')
    path.write_text(text, encoding="utf-8")
    report = review.check("lt")
    errors = "\n".join(report.errors)
    assert "unit 'variable_missing': the placeholders" in errors
    assert "unit 'list_gone': does not exist in the template" in errors
    assert "state 'maybe' is unknown" in errors
    assert any("list_missing" in w for w in report.warnings)  # unit missing


def test_check_reports_outdated_source_and_aliases(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "messages.xlf"
    path.write_text(path.read_text(encoding="utf-8").replace("<source>The list {name} does not exist.",
                                                             "<source>The list {name} is gone."), encoding="utf-8")
    path = data / "de" / "aliases.xlf"
    text = path.read_text(encoding="utf-8")
    assert "<target state=\"final\">Leertaste" in text
    # a blank at the end of a line, and the alias of another unit
    text = text.replace(">Leertaste</target>", ">Leertaste \nPfeil nach oben</target>", 1)
    path.write_text(text, encoding="utf-8")
    assert any("English changed" in e for e in review.check("lt").errors)
    errors = "\n".join(review.check("de").errors)
    assert "starts or ends with a blank" in errors
    assert "'Pfeil nach oben' is already used in unit" in errors


def test_check_reports_invalid_xml(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "aliases.xlf"
    path.write_text(path.read_text(encoding="utf-8").replace("</body>", ""), encoding="utf-8")
    errors = review.check("lt").errors
    assert any("not a valid XLIFF file (line" in e for e in errors)


def test_check_reports_stale_template(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    (data / "messages.xlf").unlink()
    assert any("template is missing" in e for e in review.check("lt").errors)
    review.update()
    assert not review.check("lt").errors
    monkeypatch.setitem(i18n.MESSAGES["en"], "new_message", "A new message {x}.")
    assert any("template does not match" in e for e in review.check("lt").errors)


def test_todo(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "messages.xlf"
    text = path.read_text(encoding="utf-8")
    text = text.replace('<target state="final">Sąrašo {name} nėra.</target>',
                        '<target state="needs-review-translation">Sąrašo {name} nėra.</target>')
    text = text.replace('<target state="final">Kintamojo {name} nėra.</target>\n        <note from="developer">'
                        'Origin: no Scratch text exists, newly translated.</note>', '', 1)
    path.write_text(text, encoding="utf-8")
    out = "\n".join(review.todo("lt"))
    assert "[needs-review-translation] list_missing" in out
    assert "[to review] svg_notice" in out
    assert "methods.xlf:" in out
    assert not any("variable_missing" in line and "[untranslated]" not in line for line in review.todo("lt"))


def test_update(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    review.update()  # pending renames in methods.xlf change the notes of helptexts.xlf: bring the copy up to date
    assert review.update() == []
    # work on a copy: monkeypatch would restore a deleted key at the end and change the order of the catalogue
    english = dict(i18n.MESSAGES["en"])
    monkeypatch.setitem(i18n.MESSAGES, "en", english)
    english["new_message"] = "A new message {x}."
    english["list_missing"] = "The list {name} is gone."
    del english["list_exists"]
    changed = review.update("lt")
    assert str(data / "messages.xlf") in changed and str(data / "lt" / "messages.xlf") in changed
    assert str(data / "de" / "messages.xlf") not in changed  # only the template and one language
    units = {u.id: u for u in i18n.read_xliff(str(data / "lt" / "messages.xlf")).units}
    assert units["new_message"].target is None and units["new_message"].source == "A new message {x}."
    assert "list_exists" not in units
    unit = units["list_missing"]
    assert unit.source == "The list {name} is gone." and unit.state == "needs-review-translation"
    assert not unit.approved and unit.target == "Sąrašo {name} nėra."
    assert units["variable_missing"].approved
    # the template has no targets, update of all languages brings de in line, and then nothing is left to do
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


def test_loader_survives_damaged_files(tmp_path, monkeypatch):
    import shutil
    import importlib
    shutil.copytree(review.DATA_DIR, tmp_path / "data")
    (tmp_path / "data" / "lt" / "messages.xlf").write_text("<xliff><oops>", encoding="utf-8")
    (tmp_path / "data" / "lt" / "aliases.xlf").write_bytes(b"\xff\xfe not xml")
    (tmp_path / "data" / "de" / "messages.xlf").unlink()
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
        assert i18n.MESSAGES["lt"] == {} and "de" not in i18n.MESSAGES
        assert "lt" not in i18n.ALIASES["keys"] and "Leertaste" in i18n.ALIASES["keys"]["de"]["space"]
    finally:
        i18n.MESSAGES.clear()
        i18n.MESSAGES.update(saved[0])
        for t, langs in saved[1].items():
            i18n.ALIASES[t].clear()
            i18n.ALIASES[t].update(langs)


def test_loaded_values():
    assert i18n.MESSAGES["lt"]["svg_notice"].startswith("\nĮSPĖJIMAS")
    assert i18n.ALIASES["backdrops"]["lt"]["next backdrop"] == ["kitas fonas", "kitas  fonas"]
    assert i18n.ALIASES["keys"]["de"]["space"][0] == "Leertaste"


##
# Method names (methods.xlf)
#

def _rename_in_xlf(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert f">{old}</target>" in text
    path.write_text(text.replace(f">{old}</target>", f">{new}</target>", 1), encoding="utf-8")


def _xlf_name(lang, kind, core):
    return review.method_names(lang)[kind][core]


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
        assert set(names[kind]) == set(english[kind]), (lang, kind)
        assert len(set(names[kind].values())) == len(names[kind])  # unique per class
        if lang == "de":  # released: the file is exactly what the code has
            assert names[kind] == _facade_names(lang)[kind]


def test_methods_template_has_no_targets():
    template = i18n.read_xliff(os.path.join(review.DATA_DIR, "methods.xlf"))
    assert all(u.target is None and u.source.isidentifier() for u in template.units)


def test_stable_rename_is_an_error(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    old = _facade_names("de")["sprite"]["motion_movesteps"]
    _rename_in_xlf(data / "de" / "methods.xlf", _xlf_name("de", "sprite", "motion_movesteps"), "gehe_los")
    report = review.check("de")
    assert any("released language 'de'" in e and "'gehe_los'" in e and f"'{old}'" in e for e in report.errors)


def test_non_stable_rename_is_a_note(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    old = _facade_names("lt")["sprite"]["motion_movesteps"]
    _rename_in_xlf(data / "lt" / "methods.xlf", _xlf_name("lt", "sprite", "motion_movesteps"), "testinis_pavadinimas")
    report = review.check("lt")
    assert not report.errors
    assert any("'testinis_pavadinimas'" in w and "will be applied after the merge" in w for w in report.warnings)


def test_check_reports_bad_method_names(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    sprite = {c: _xlf_name("lt", "sprite", c) for c in ("motion_movesteps", "motion_turnright", "motion_turnleft", "motion_gotoxy")}
    path = data / "lt" / "methods.xlf"
    _rename_in_xlf(path, sprite["motion_movesteps"], "eik pirmyn")  # blank
    _rename_in_xlf(path, sprite["motion_turnright"], "class")  # keyword
    _rename_in_xlf(path, sprite["motion_turnleft"], sprite["motion_gotoxy"])  # duplicate
    errors = "\n".join(review.check("lt").errors)
    assert "'eik pirmyn' cannot be used as a method name" in errors
    assert "'class' cannot be used as a method name" in errors
    assert f"the name '{sprite['motion_gotoxy']}' is already used by 'motion_gotoxy' in the sprite class" in errors


def test_check_reports_english_drift(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "methods.xlf"
    path.write_text(path.read_text(encoding="utf-8").replace("<source>move</source>",
                                                             "<source>move_some_steps</source>", 1), encoding="utf-8")
    errors = "\n".join(review.check("lt").errors)
    assert "English changed" in errors and "move_some_steps" in errors
    # units that are not in the template
    path = data / "lt" / "methods.xlf"
    path.write_text(path.read_text(encoding="utf-8").replace('id="motion_movesteps" resname="motion_movesteps"',
                                                             'id="motion_walk" resname="motion_walk"', 1), encoding="utf-8")
    errors = "\n".join(review.check("lt").errors)
    assert "unit 'motion_walk': does not exist in the template" in errors


def test_update_marks_changed_english_method(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    # a language file with an older English name (as after a rename of the English method) is marked as
    # needing a review by update
    path = data / "lt" / "methods.xlf"
    path.write_text(path.read_text(encoding="utf-8").replace("<source>move</source>",
                                                             "<source>move_steps</source>", 1), encoding="utf-8")
    before = {u.id: u.approved for u in i18n.read_xliff(str(path)).units}
    review.update("lt")
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert all(units[uid].approved == a for uid, a in before.items() if uid != "motion_movesteps")
    unit = units["motion_movesteps"]
    assert unit.source == "move" and unit.state == "needs-review-translation" and not unit.approved
    assert unit.target
    assert review.update("lt") == []
    assert not review.check("lt").errors


def test_update_keeps_translation_when_unit_ids_change(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "methods.xlf"
    xliff = i18n.read_xliff(str(path))
    unit = next(u for u in xliff.units if u.id == "sprite/control_stop_other")
    unit.attrs = [(k, "control_stop_other" if k in ("id", "resname") else v) for k, v in unit.attrs]
    xliff.units = [u for u in xliff.units if u.id != "stage/control_stop_other"]
    review.write_xliff(str(path), xliff)
    review.update("lt")
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert "control_stop_other" not in units
    assert units["sprite/control_stop_other"].target == "sustok_kitus_veikėjo_scenarijus"
    assert units["sprite/control_stop_other"].state == "needs-review-translation"
    # both new units take over the translation of the old one; it has to be reviewed again
    assert units["stage/control_stop_other"].target == "sustok_kitus_veikėjo_scenarijus"
    assert units["stage/control_stop_other"].state == "needs-review-translation"


def _copy_facades(tmp_path, monkeypatch):
    """Apply works on the source files of the facades: let the module of a language point to copies."""
    import shutil
    for lang in ("lt", "de"):
        module = importlib.import_module(f"pystage.{lang}")
        target = tmp_path / "facades" / lang
        shutil.copytree(os.path.dirname(module.__file__), target, ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path / "facades"


def test_apply_renames_non_stable_language(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _copy_facades(tmp_path, monkeypatch)
    old = _facade_names("lt")["sprite"]["motion_movesteps"]
    _rename_in_xlf(data / "lt" / "methods.xlf", _xlf_name("lt", "sprite", "motion_movesteps"), "testinis_pavadinimas")
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    renames, errors = review.apply("lt")
    # the repository data may hold pending renames of its own: look at the one of this test only
    mine = [r for r in renames if "testinis_pavadinimas" in r]
    assert not errors and len(mine) == 1 and f"{old} -> testinis_pavadinimas" in mine[0]
    source = (facades / "lt" / "sprite.py").read_text(encoding="utf-8")
    assert "def testinis_pavadinimas(" in source and f"def {old}(" not in source
    assert not review.check("lt").errors  # facade copies are not what check imports: only the note remains


def test_apply_renames_shared_method_in_both_classes(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _copy_facades(tmp_path, monkeypatch)
    names = _facade_names("lt")
    shared = next(c for c in names["sprite"] if c in names["stage"] and names["sprite"][c] == names["stage"][c])
    _rename_in_xlf(data / "lt" / "methods.xlf", _xlf_name("lt", "sprite", shared), "pervadinta_bendrai")
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    renames, errors = review.apply("lt")
    assert not errors and len([r for r in renames if "pervadinta_bendrai" in r]) == 2
    for kind in review.CLASSES:
        assert "def pervadinta_bendrai(" in (facades / "lt" / f"{kind}.py").read_text(encoding="utf-8")


def test_apply_refuses_stable_language_without_force(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _copy_facades(tmp_path, monkeypatch)
    old = _facade_names("de")["sprite"]["motion_movesteps"]
    _rename_in_xlf(data / "de" / "methods.xlf", _xlf_name("de", "sprite", "motion_movesteps"), "gehe_los")
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    before = (facades / "de" / "sprite.py").read_bytes()
    renames, errors = review.apply("de")
    assert renames == [] and any("released language" in e for e in errors)
    assert (facades / "de" / "sprite.py").read_bytes() == before
    renames, errors = review.apply("de", force=True)
    assert not errors and len(renames) == 1
    assert "def gehe_los(" in (facades / "de" / "sprite.py").read_text(encoding="utf-8")


def test_apply_command_line(tmp_path, monkeypatch, capsys):
    data = _copy_data(tmp_path, monkeypatch)
    _rename_in_xlf(data / "de" / "methods.xlf", _xlf_name("de", "sprite", "motion_movesteps"), "gehe_los")
    assert review.main(["apply", "de"]) == 1
    assert "released language" in capsys.readouterr().out


##
# Help texts (helptexts.xlf)
#

from pystage.l10n import helptexts


def _patch_facades(tmp_path, monkeypatch):
    facades = _copy_facades(tmp_path, monkeypatch)
    monkeypatch.setattr(review, "facade_files", lambda lang: {k: str(facades / lang / f"{k}.py") for k in review.CLASSES})
    return facades


def _help_unit(lang, uid):
    return {u.id: u for u in i18n.read_xliff(review.language_path(lang, "helptexts")).units}[uid]


def _set_target(path, uid, target, state="translated"):
    xliff = i18n.read_xliff(str(path))
    unit = next(u for u in xliff.units if u.id == uid)
    unit.target = target
    unit.target_attrs = [("state", state)] if target is not None else []
    review.write_xliff(str(path), xliff)


@pytest.mark.parametrize("lang", ["en", "de", "lt"])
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


@pytest.mark.parametrize("lang", ["de", "lt"])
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


def test_converted_units_are_not_approved(tmp_path, monkeypatch):
    # the committed files may have been reviewed and approved since: look at a fresh conversion
    assert review.HELP_APPROVED is False
    fresh = {}
    for lang in ("de", "lt"):
        xliff = review.import_helptexts(lang)
        assert not any(u.approved for u in xliff.units)
        assert all(u.state == "translated" for u in xliff.units)
        fresh[lang] = {u.id: u for u in xliff.units}
    notes = fresh["de"]["type/number"].notes[0][1]
    assert notes.startswith("Origin: written with AI assistance together with the English text.")
    assert fresh["lt"]["type/number"].notes[0][1].startswith("Origin: machine translation (AI), please check")
    assert fresh["de"]["type/number"].target == "Zahl" and fresh["lt"]["type/Sprite"].target == "Veikėjas"
    unit = fresh["lt"]["operator_join/description"]
    assert unit.target == "Sujungia du tekstus į vieną." and unit.state == "translated"
    assert "Method: " in unit.notes[0][1] and "Comment" not in unit.notes[0][1]
    assert fresh["de"]["type/int or str"].target == "int oder str"
    assert fresh["de"]["operator_join/description"].state == "translated"


def test_apply_writes_helptexts_and_keeps_scratch_lines(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    path = data / "de" / "helptexts.xlf"
    _set_target(path, "control_stop_all/description", "Stoppt alles, wirklich alles.")
    _set_target(path, "control_wait/param/secs", "Die Wartezeit in Sekunden.")
    _set_target(path, "type/number", "Nummer")
    before = (facades / "de" / "stage.py").read_text(encoding="utf-8")
    changed, errors = review.apply_helptexts("de")
    assert not errors and len(changed) == 2
    for kind in review.CLASSES:
        source = (facades / "de" / f"{kind}.py").read_text(encoding="utf-8")
        assert '"""Stoppt alles, wirklich alles.\n\n        Scratch-Block: stoppe [alles v]\n        """' in source
        assert "secs : Nummer\n            Die Wartezeit in Sekunden." in source
    # only these docstrings changed, the code and the Scratch lines did not
    after = (facades / "de" / "stage.py").read_text(encoding="utf-8")
    assert after.count("\n") == before.count("\n")
    assert review.apply_helptexts("de") == ([], [])  # nothing left to do


def test_apply_helptexts_falls_back_to_english(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    path = data / "lt" / "helptexts.xlf"
    _set_target(path, "control_stop_all/description", None)
    _set_target(path, "type/skaičius".replace("skaičius", "number"), "")
    review.apply_helptexts("lt")
    source = (facades / "lt" / "sprite.py").read_text(encoding="utf-8")
    assert '"""Stops all scripts of all sprites and the stage, removes all clones, and stops all sounds.\n\n' \
           '        Scratch blokas: sustok [visiškai v]' in source
    assert "secs : number\n" in source and "secs : skaičius" not in source
    # the Scratch line is generated from Scratch's translations, also where the facade had none
    assert "Scratch blokas: (sujunk [obuolys] ir [bananas])" in source


def test_apply_helptexts_puts_generated_scratch_line_between_paragraphs(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    _set_target(data / "lt" / "helptexts.xlf", "operator_round/details", "Kitas tekstas.")
    review.apply_helptexts("lt")
    source = (facades / "lt" / "sprite.py").read_text(encoding="utf-8")
    assert '"""Suapvalina skaičių iki artimiausio sveikojo skaičiaus.\n\n        Scratch blokas: (suapvalinta (3.5))\n\n' \
           '        Kitas tekstas.\n\n        Parameters' in source


def test_apply_command_line_helptexts_flags(tmp_path, monkeypatch, capsys):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    _rename_in_xlf(data / "lt" / "methods.xlf", _xlf_name("lt", "sprite", "motion_movesteps"), "testinis_pavadinimas")
    _set_target(data / "lt" / "helptexts.xlf", "control_stop_all/description", "Sustabdo viską.")
    assert review.main(["apply", "lt", "--helptexts-only"]) == 0
    source = (facades / "lt" / "sprite.py").read_text(encoding="utf-8")
    assert "Sustabdo viską." in source and "testinis_pavadinimas" not in source
    _set_target(data / "lt" / "helptexts.xlf", "control_stop_all/description", "Sustabdo viską!")
    assert review.main(["apply", "lt", "--names-only"]) == 0
    source = (facades / "lt" / "sprite.py").read_text(encoding="utf-8")
    assert "testinis_pavadinimas" in source and "Sustabdo viską!" not in source


def test_apply_helptexts_for_stable_language_keeps_names(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    facades = _patch_facades(tmp_path, monkeypatch)
    _set_target(data / "de" / "helptexts.xlf", "control_stop_all/description", "Alles stoppen.")
    assert review.main(["apply", "de"]) == 0
    assert "Alles stoppen." in (facades / "de" / "sprite.py").read_text(encoding="utf-8")


def test_check_notes_pending_helptexts(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    assert not any("help text" in w for w in review.check("lt").warnings)
    _set_target(data / "lt" / "helptexts.xlf", "control_stop_all/description", "Sustabdo viską.")
    _set_target(data / "lt" / "helptexts.xlf", "type/bool", "taip/ne")
    report = review.check("lt")
    assert not report.errors
    note = next(w for w in report.warnings if "help text" in w)
    assert "will be applied after the merge" in note and "helptexts.xlf" in note
    assert re.search(r"\b\d+ help text\(s\)", note)


def test_check_reports_bad_helptexts(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "helptexts.xlf"
    _set_target(path, "type/bool", "taip\nne")
    text = path.read_text(encoding="utf-8").replace('id="control_stop_all/description" resname="control_stop_all/description"',
                                                    'id="control_stop_all/summary" resname="control_stop_all/summary"')
    path.write_text(text, encoding="utf-8")
    errors = "\n".join(review.check("lt").errors)
    assert "a type must be on one line" in errors
    assert "unit 'control_stop_all/summary': does not exist in the template" in errors


def test_check_reports_stale_helptext_template(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    (data / "helptexts.xlf").unlink()
    assert any("template is missing" in e for e in review.check("de").errors)
    review.update()
    assert not review.check("de").errors


def test_update_marks_changed_english_helptext(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "helptexts.xlf"
    text = path.read_text(encoding="utf-8")
    old = "Stops all scripts of all sprites and the stage, removes all clones, and stops all sounds."
    assert old in text
    path.write_text(text.replace(old, "Stops all scripts.", 1), encoding="utf-8")
    assert any("English changed" in e for e in review.check("lt").errors)
    review.update("lt")
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    unit = units["control_stop_all/description"]
    assert unit.source == old and unit.state == "needs-review-translation" and not unit.approved and unit.target
    assert units["control_wait/description"].state == "translated"
    assert review.update("lt") == [] and not review.check("lt").errors


def test_update_adds_and_removes_helptext_units(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "helptexts.xlf"
    xliff = i18n.read_xliff(str(path))
    xliff.units = [u for u in xliff.units if u.id != "control_wait/description"]
    stray = review.make_unit("control_wait/gone", "x")
    xliff.units.append(stray)
    review.write_xliff(str(path), xliff)
    changed = review.update("lt")
    assert str(path) in changed
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert "control_wait/gone" not in units
    assert units["control_wait/description"].target is None
    assert units["control_wait/description"].notes[0][1].startswith("Method: ")  # notes are generated
    assert len(units) == 491


def test_update_keeps_translation_when_unit_ids_split(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "lt" / "helptexts.xlf"
    xliff = i18n.read_xliff(str(path))
    target = next(u for u in xliff.units if u.id == "sprite/control_stop_other/description").target
    unit = next(u for u in xliff.units if u.id == "sprite/control_stop_other/description")
    unit.attrs = [(k, "control_stop_other/description" if k in ("id", "resname") else v) for k, v in unit.attrs]
    review.write_xliff(str(path), xliff)
    review.update("lt")
    units = {u.id: u for u in i18n.read_xliff(str(path)).units}
    assert units["sprite/control_stop_other/description"].target == target
    assert units["sprite/control_stop_other/description"].state == "translated"
    assert "control_stop_other/description" not in units


def test_normalize_covers_helptexts(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    path = data / "de" / "helptexts.xlf"
    original = path.read_bytes()
    path.write_bytes(original.replace(b"\n        <note", b"\n          <note", 1))
    assert review.normalize("de") == [str(path)]
    assert path.read_bytes() == original


def test_todo_groups_helptexts_per_method(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    _set_target(data / "lt" / "helptexts.xlf", "control_wait/description", None)
    out = "\n".join(review.todo("lt"))
    assert "helptexts.xlf: 491 open" in out
    assert "  control_wait: [untranslated] description; [to review] param/secs" in out
    assert "  types: [to review] None," in out
    assert "  sprite/control_stop_other: [to review] description" in out


def test_facade_helptext_methods_match_core_names():
    from pystage.l10n.api import _get_core_names
    for lang in ("en", "de", "lt"):
        for kind, methods in review._facade_methods(lang).items():
            cls = review._facade(lang)[kind]
            assert {m.name: m.core for m in methods.values()} == {n: c for n, c in _get_core_names(cls).items() if n != "__init__"}

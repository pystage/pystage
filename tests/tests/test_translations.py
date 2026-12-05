"""The translation tables must be consistent (see TRANSLATING.md)."""
import os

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
    assert "api.tsv:" in out
    assert not any("variable_missing" in line and "[untranslated]" not in line for line in review.todo("lt"))


def test_update(tmp_path, monkeypatch):
    data = _copy_data(tmp_path, monkeypatch)
    assert review.update() == []
    monkeypatch.setitem(i18n.MESSAGES["en"], "new_message", "A new message {x}.")
    monkeypatch.setitem(i18n.MESSAGES["en"], "list_missing", "The list {name} is gone.")
    monkeypatch.delitem(i18n.MESSAGES["en"], "list_exists")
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


FIXTURE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src", "translations", "messages.spreadsheet.tsv")


@pytest.mark.parametrize("lang", review.languages())
def test_api_table_is_canonical(lang):
    path = os.path.join(review.DATA_DIR, lang, "api.tsv")
    header, rows = i18n.read_table(path)
    with open(path, "rb") as f:
        assert f.read() == i18n.format_table(header, [r for n, r in rows]).encode("utf-8"), path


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
    assert {"messages.xlf", "aliases.xlf"} <= names
    for lang in review.languages():
        assert {f"{lang}/messages.xlf", f"{lang}/aliases.xlf"} <= names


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


def test_spreadsheet_export_is_read():
    # CRLF, quoted fields with doubled quotes (as exported by spreadsheets)
    header, rows = i18n.read_table(FIXTURE)
    assert header[0] == "key"
    assert [r[0] for n, r in rows] == ["variable_exists", "sprite_unknown"]
    assert rows[0][1][2] == 'Kintamasis vardu "{name}" jau yra.'
    assert rows[0][1][5] == '"quoted" start'
    assert rows[1][1][2] == "Žinomas {sprite}\\nantra"
    assert rows[1][0] == 3


def test_bom_and_lf(tmp_path):
    path = tmp_path / "t.tsv"
    path.write_bytes("\ufeffa\tb\nx\ty\n\nz\t\"q\"\n".encode("utf-8"))
    assert i18n.read_table(str(path)) == (["a", "b"], [(2, ["x", "y"]), (4, ["z", "q"])])


def test_format_roundtrip(tmp_path):
    rows = [['"start', "mid\"dle", "plain"], ["a\tb", "c\nd", ""]]
    text = i18n.format_table(["a", "b", "c"], rows)
    assert text.startswith("a\tb\tc\n") and "\r" not in text
    path = tmp_path / "t.tsv"
    path.write_text(text, encoding="utf-8", newline="")
    assert i18n.read_table(str(path))[1] == [(2, rows[0]), (3, rows[1])]

"""The Scratch line of the help texts is generated from Scratch's translations (pystage.l10n.scratch)."""
import json
import shutil

import pytest

from pystage.l10n import helptexts, review, scratch

from .test_translations import _patch_facades


def _english_lines():
    methods, docs = review._english_docs()
    return {(kind, core): d.scratch for kind in review.CLASSES for core, d in docs[kind].items()}


def _snapshot(texts, label="Scratch block"):
    return {"label": label, "texts": texts, "source": {}}


def test_render_en_equals_every_english_line():
    spec = scratch.load_spec()
    lines = _english_lines()
    assert sum(1 for line in lines.values() if line) == 281
    wrong = {}
    for (kind, core), line in lines.items():
        generated = scratch.render_line(spec, kind, core, "en") if line else None
        if generated != line:
            wrong[f"{kind} {core}"] = (line, generated)
    assert not wrong


def test_spec_is_complete():
    spec = scratch.load_spec()
    lines = _english_lines()
    with_line = {(k, c) for (k, c), line in lines.items() if line}
    # every method with a line has a specification, and nothing else has one
    assert all(scratch.entry_for(spec, k, c) is not None for k, c in with_line)
    assert all(scratch.entry_for(spec, k, c) is None for (k, c), line in lines.items() if not line)
    for uid in spec:
        kind, _, core = uid.rpartition("/")
        assert any((k, core) in with_line for k in ([kind] if kind else review.CLASSES)), uid
    # every key is in the English snapshot, and the snapshots have nothing else
    en = scratch.load_snapshot("en")
    assert scratch.spec_keys(spec) == set(en["texts"])
    assert len(spec) == 176


@pytest.mark.parametrize("lang", ["en", "de", "lt"])
def test_snapshot_has_label_and_source(lang):
    snapshot = scratch.load_snapshot(lang)
    assert snapshot["label"] and snapshot["source"]["repo"] == scratch.SOURCE_REPO
    assert len(snapshot["source"]["commit"]) == 40


def test_dropdown_variants_show_the_menu_entry_of_scratch():
    spec = scratch.load_spec()
    expected = {
        "de": {"motion_goto_random": "Scratch-Block: gehe zu (Zufallsposition v)",
               "motion_goto_pointer": "Scratch-Block: gehe zu (Mauszeiger v)",
               "motion_goto_sprite": "Scratch-Block: gehe zu (Figur v)"},
        "lt": {"motion_goto_random": "Scratch blokas: eik ten, kur (atsitiktinė pozicija v)"},
        "en": {"motion_goto_random": "Scratch block: go to (random position v)"}}
    for lang, lines in expected.items():
        for core, line in lines.items():
            assert scratch.render_line(spec, "sprite", core, lang) == line


def test_order_of_placeholders_comes_from_scratch():
    spec = scratch.load_spec()
    # Lithuanian writes "<sprite> : <property>"
    line = scratch.render_line(spec, "sprite", "sensing_of_direction", "lt")
    assert line.startswith("Scratch blokas: ((sprite v) : [")
    # the named placeholders of the pen extension
    assert scratch.render_line(spec, "sprite", "pen_setPenColorParamTo_color", "en") == \
        "Scratch block: set pen (color v) to (50)"


def test_flag_and_stage_special_cases():
    spec = scratch.load_spec()
    assert scratch.render_line(spec, "sprite", "event_whenflagclicked", "en") == "Scratch block: when flag clicked"
    assert scratch.render_line(spec, "sprite", "event_whenflagclicked", "de") == "Scratch-Block: Wenn @greenFlag angeklickt wird"
    assert scratch.render_line(spec, "stage", "control_stop_other", "de") == \
        "Scratch-Block: stoppe [andere Skripte der Bühne v]"


def test_escaping_of_scratch_texts():
    entry = {"block": "B", "args": ["({M} v)", "[{T}]"]}
    en = _snapshot({"B": "pick (%1) [x] %2 > 3", "M": "a (b) [c] \\d", "T": "x"})
    assert scratch.render(entry, "en", en, en) == "pick \\(({M} v)\\) \\[x\\] [x] > 3".replace("{M}", "a \\(b\\) \\[c\\] \\\\d")
    assert scratch.escape("(a)[b]\\") == "\\(a\\)\\[b\\]\\\\"


def test_percent_sign_after_an_input_gets_a_blank():
    en = _snapshot({"B": "volume %1%"})
    assert scratch.render({"block": "B", "args": ["(100)"]}, "en", en, en) == "volume (100) %"
    assert scratch.render({"block": "B", "args": ["(100)"], "wrap": "<>"}, "en", en, en) == "<volume (100) %>"


def test_missing_key_falls_back_to_english():
    en = _snapshot({"B": "go to %1", "M": "random position"})
    other = _snapshot({"B": "gehe zu %1"})
    missing = set()
    entry = {"block": "B", "args": ["({M} v)"]}
    assert scratch.render(entry, "de", other, en, missing) == "gehe zu (random position v)"
    assert missing == {"M"}
    with pytest.raises(scratch.ScratchError, match="English snapshot"):
        scratch.render({"block": "X"}, "de", other, en)


def test_placeholders_must_match_the_specification():
    en = _snapshot({"B": "a %1"})
    broken = _snapshot({"B": "a"})
    entry = {"block": "B", "args": ["(1)"]}
    assert scratch.render(entry, "en", en, en) == "a (1)"
    assert scratch.render(entry, "xx", broken, en) == "a (1)"  # no placeholder at all: the arguments follow (stop)
    with pytest.raises(scratch.ScratchError, match="placeholder"):
        scratch.render({"block": "B", "args": ["(1)", "(2)"]}, "en", en, en)


def test_replace_in_reference():
    en = _snapshot({"B": "stop %1", "O": "other scripts in sprite", "S": "sprite", "T": "stage"})
    entry = {"block": "B", "args": ["[{O|S>T} v]"]}
    assert scratch.render(entry, "en", en, en) == "stop [other scripts in stage v]"
    other = _snapshot({"O": "andere Skripte", "S": "Figur", "T": "Bühne", "B": "stoppe %1"})
    missing = set()
    assert scratch.render(entry, "de", other, en, missing) == "stoppe [andere Skripte v]"
    assert not missing  # a text without the word stays as Scratch has it


@pytest.mark.parametrize("lang", ["de", "lt"])
def test_facades_contain_the_generated_lines(lang):
    spec = scratch.load_spec()
    lines = _english_lines()
    methods = review._facade_methods(lang)
    for kind in review.CLASSES:
        for core, m in methods[kind].items():
            doc = helptexts.parse_docstring(m.docstring)
            expected = scratch.render_line(spec, kind, core, lang) if lines.get((kind, core)) else None
            assert doc.scratch == expected, (kind, core)


def test_lithuanian_methods_without_a_line_got_one():
    methods = review._facade_methods("lt")
    for core in ("operator_join", "data_addtolist", "motion_pointtowards_random", "event_whenstageclicked"):
        assert any(helptexts.parse_docstring(m.docstring).scratch for ms in methods.values()
                   for c, m in ms.items() if c == core)


def test_apply_generates_the_line_for_every_language(tmp_path, monkeypatch):
    facades = _patch_facades(tmp_path, monkeypatch)
    for lang, wrong, right in (("de", "gehe zu (Zufallsposition v)", "Scratch-Block: gehe zu (Zufallsposition v)"),
                               ("lt", "eik ten, kur (atsitiktinė pozicija v)", "Scratch blokas: eik ten, kur (atsitiktinė pozicija v)")):
        path = facades / lang / "sprite.py"
        source = path.read_text(encoding="utf-8")
        assert right in source
        path.write_text(source.replace(right, "Scratch block: " + wrong), encoding="utf-8")
        changed, errors = review.apply_helptexts(lang)
        assert not errors and changed
        assert right in path.read_text(encoding="utf-8")
        assert review.apply_helptexts(lang) == ([], [])


def _copy_scratch(tmp_path, monkeypatch):
    shutil.copytree(scratch.SCRATCH_DIR, tmp_path / "scratch")
    monkeypatch.setattr(scratch, "SCRATCH_DIR", str(tmp_path / "scratch"))
    return tmp_path / "scratch"


def _edit(path, change):
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def test_check_reports_spec_problems(tmp_path, monkeypatch):
    folder = _copy_scratch(tmp_path, monkeypatch)
    _edit(folder / "blocks.json", lambda d: (d.pop("motion_goto_random"), d.update({"no_such_method": {"block": "MOTION_GOTO"},
                                                                                 "motion_setx": {"block": "NOT_THERE"}})))
    errors = "\n".join(review.check("de").errors)
    assert "'no_such_method' is not a method with a Scratch line" in errors
    assert "'motion_goto_random' has a Scratch line but no specification" in errors
    assert "the key 'NOT_THERE' of the specification is missing" in errors


def test_check_notes_missing_texts_and_reports_missing_label(tmp_path, monkeypatch):
    folder = _copy_scratch(tmp_path, monkeypatch)
    _edit(folder / "lt.json", lambda d: d["texts"].pop("MOTION_GOTO_RANDOM"))
    report = review.check("lt")
    assert not report.errors
    assert any("missing for 'lt'" in w and "MOTION_GOTO_RANDOM" in w for w in report.warnings)
    _edit(folder / "lt.json", lambda d: d.update(label=""))
    assert any("label" in e for e in review.check("lt").errors)
    (folder / "lt.json").unlink()
    assert any("no snapshot" in w for w in review.check("lt").warnings)


def test_scratch_fetch_only_allows_the_bsd_commit(tmp_path, monkeypatch, capsys):
    _copy_scratch(tmp_path, monkeypatch)
    monkeypatch.setattr(scratch, "_get_json", lambda url: {"commit": {"committer": {"date": "2025-01-01T00:00:00Z"}}})
    assert review.main(["scratch-fetch", "de", "--commit", "b" * 40]) == 1
    assert "BSD-3-Clause" in capsys.readouterr().out
    assert review.main(["scratch-fetch", "de", "--commit", "b" * 40, "--allow-other-commit"]) == 0
    assert scratch.load_snapshot("de")["source"]["commit"] == "b" * 40


@pytest.mark.parametrize("lang", ["en", "de", "lt"])
def test_snapshots_use_the_bsd_commit(lang):
    assert scratch.load_snapshot(lang)["source"]["commit"] == scratch.PINNED_COMMIT


def test_default_names_come_from_scratch():
    spec = scratch.load_spec()
    assert scratch.render_line(spec, "sprite", "looks_switchcostumeto", "de") == "Scratch-Block: wechsle zu Kostüm (Kostüm2 v)"
    assert scratch.render_line(spec, "stage", "looks_switchbackdropto_backdrop", "de") == \
        "Scratch-Block: wechsle zu Bühnenbild (Hintergrund1 v)"
    assert scratch.render_line(spec, "sprite", "sound_play", "lt").endswith("(pokšt v)")


def test_scratch_fetch_command_needs_label_for_new_language(tmp_path, monkeypatch, capsys):
    _copy_scratch(tmp_path, monkeypatch)
    monkeypatch.setattr(scratch, "_get_json", lambda url: {})
    assert review.main(["scratch-fetch", "xx"]) == 1
    assert "--label" in capsys.readouterr().out


def test_index_placeholder_in_reference():
    en = _snapshot({"B": "switch costume to %1", "C": "costume{index}"})
    entry = {"block": "B", "args": ["({C|index=2})"]}
    assert scratch.render(entry, "en", en, en) == "switch costume to (costume2)"
    assert scratch.entry_keys(entry) == {"B", "C"}
    de = _snapshot({"B": "wechsle zu Kostüm %1", "C": "Kostüm{index}"})
    assert scratch.render(entry, "de", de, en) == "wechsle zu Kostüm (Kostüm2)"

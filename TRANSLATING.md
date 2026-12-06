# Translating PyStage

PyStage can be used in several languages (English, German, Lithuanian, ...). This page is for

- **language maintainers** who review and correct a translation (you do not need to be a programmer), and
- **project maintainers** who merge their work or add a new language.

The most important rule: **follow Scratch's official translation, and English is authoritative.**
Names of blocks in PyStage should be the words that kids see in the Scratch editor in their language.
Only where Scratch has no suitable text (or the same text for two different blocks), we use our own wording.
If the English text changes, the translations have to be checked again.

## For language maintainers

### Try your language

Install the current pre-release (this is how you get the newest translations before the official release):

```
pip install --pre pystage
```

or a specific version, e.g. `pip install pystage==0.3.0a1`. Then try a small program, here with the Lithuanian API:

```python
from pystage.lt import Scena, Veikėjas

scena = Scena()
katinas = scena.pridėk_veikėją()

def sveikink(katinas: Veikėjas):
    katinas.sakyk_sek("Labas!", 2)
    katinas.eik(50)

katinas.kai_spusteli_žalią_vėliavėlę(sveikink)
scena.paleisk()
```

Does it read well? Are the names what you would expect from the Scratch blocks? Then continue below.

### Where the translations are

Everything that is translated is in `src/pystage/l10n/data/<language>/` (e.g. `src/pystage/l10n/data/lt/`):

| File | What is in it | Reviewed on |
|---|---|---|
| `messages.xlf` | Messages that are shown while a program runs: error messages, warnings, labels of the monitors on the stage. | Weblate |
| `aliases.xlf` | Words that can be used as values in your language: key names (`space`), dropdown entries (mouse-pointer, next backdrop), names of reporters. | Weblate |
| `methods.xlf` | The names of all blocks (methods) of the sprite and the stage in your language. | Weblate |
| `helptexts.xlf` | The help texts (docstrings) of all methods: descriptions of the methods, of their parameters and return values, and the type words. | Weblate |

### Reviewing messages and aliases on Weblate

Messages and aliases are reviewed on **Hosted Weblate**: <https://hosted.weblate.org/projects/pystage/>.
Log in, choose your language and open the component *messages* or *aliases*. You see the English text and the current translation.

- **messages**: one entry per message. The English text is the source, the translation is what you edit. Words in curly braces like `{name}` are replaced by a value while the program runs: keep them exactly as they are. Texts with several lines keep their line breaks.
- **aliases**: one entry per value. The source is a readable English name of the value (for example *mouse-pointer*, *random position / random direction*, *x position*). The translation lists **all words that are accepted in programs, one per line** (for example `pelės žymeklis`, `pelės žymeklį`). Add a line for another accepted word; blank lines are ignored.
- The **notes** of an entry tell where the text comes from (taken word by word from Scratch's official translation, adapted from it, or newly translated by us) and contain remarks of earlier reviewers. In an alias entry every line has its own remark.
- **Approve** an entry when you have checked it (the status changes to *Approved*). Entries that are translated but not approved still need a review. If you change an entry, please approve it afterwards. *Zen mode* is a fast way to go through all entries and approve them.
- **Questions and comments**: write a Weblate comment in the normal editor (below the translation), or write in the review issue of your language on GitHub. Please do not delete comments of others.

If the English text changes, Weblate marks the translation as *Needs editing*; please check it and approve it again.
The translations are written back to the files in this repository by Weblate (or by the maintainer, see below), so you never have to edit the `.xlf` files yourself.

### Reviewing method names on Weblate

Method names are reviewed in the Weblate component **Methods**, like messages and aliases (<https://hosted.weblate.org/projects/pystage/>).

- One entry is one method. The source is the English method name (e.g. `go_to_random_position`), the translation is **the name in your language**. The entry id is the internal name of the method (e.g. `motion_goto_random`); never change it.
- Most methods exist for the sprite and the stage with the same English name and then form **one entry**: the translation is used for both. Where sprite and stage have different English names (`control_stop_other`), there are two entries, `sprite/control_stop_other` and `stage/control_stop_other`.
- The **notes** of an entry show the block text in the official Scratch translation (for comparison; missing if Scratch has no such block), where the name comes from (taken from Scratch's translation, adapted from it, or newly translated), remarks of earlier reviewers (*Comment*) and whether the method belongs to the sprite, the stage or both (*Used in*).
- A name can only contain letters (also with diacritics), digits and underscores, no blanks, and must not start with a digit or be a Python keyword. Use the underscore where a Scratch block has a blank. Every name must be unique within the sprite and within the stage. Weblate and the automatic check reject other names.
- **Approve** an entry when you have checked it. Write questions and answers as Weblate comments.

Please do not add or remove entries (write a comment or open an issue if a method is missing).

### What happens to a changed name

A name you change on Weblate is first only a change of the file `methods.xlf`. The Python code of the language (`src/pystage/<lang>/sprite.py` and `stage.py`) still uses the old name until the change is merged: after the merge, a GitHub action renames the methods in the code (together with the help texts, a commit by `github-actions[bot]` called *Apply translations*) and runs the tests.

**Released and pre-release languages.** Programs of users call the methods by name, so a released language cannot change its names without breaking these programs. German (released with pystage 0.2.0) is therefore *stable*: a changed name in `methods.xlf` makes the automatic check fail, and nobody renames the methods automatically. Pre-release languages (currently Lithuanian) can be changed freely until they are released. Which languages are stable is set in `STABLE_LANGUAGES` in `src/pystage/l10n/review.py`; a language becomes stable with its first release.

### Reviewing help texts on Weblate

Every method has a help text (docstring) that users see in their editor and in the online documentation. They are reviewed in the Weblate component **Help texts**, like the others (<https://hosted.weblate.org/projects/pystage/>). One entry is one part of a help text; the source is the English text:

- `<method>/description`: what the method does (the paragraphs before the Scratch block line). If a help text has more paragraphs after that line, they are the entry `<method>/details`. Blank lines between paragraphs are kept.
- `<method>/param/<name>`: the description of the parameter *name* (the parameter names themselves are not translated). `<method>/returns`: the description of the return value.
- `type/<type>`: a type word like `number` or `str or int`, translated once for all help texts. Keep the Python names (`str`, `int`, `bool`, ...) if your language has no better word; keep the words *or* / *oder* / *arba* of the phrases that contain them in the same style.
- The entry id starts with the internal name of the method (e.g. `motion_goto_random`); where sprite and stage have different English texts there are two entries, `sprite/<method>/...` and `stage/<method>/...`. Never change an id.
- The **notes** show the name of the method in your language (*Method*), the parameter (*Parameter*), whether it belongs to the sprite, the stage or both (*Used in*), and where the translation comes from (*Origin*). A help text may mention other methods by name (e.g. "see show_monitor"): use the name in your language, as in `methods.xlf`.
- **The line "Scratch block: ..." of a help text is not translated on Weblate and not written by hand.** It shows the original Scratch block (as a picture in the documentation) and is generated by `apply` from Scratch's own translation of the editor: the block text, the menu entries and the default texts of the inputs (`Hello!`, `message1`, ...) as Scratch shows them in your language. The texts are a snapshot of the scratch-l10n repository in `src/pystage/l10n/data/scratch/<lang>.json` (source and commit are in the file and in the README next to it); which texts a method needs is in `blocks.json` there. Where Scratch has no translation of a text yet, the English text is used, as in Scratch itself (`check` mentions it). Names of things that a user creates (a costume `costume2`, a sound `pop`, a list `my list`) are not translated by Scratch and stay as they are. If you find a mistake in such a line, it is a mistake in Scratch's translation: please correct it in Scratch's translation project and then refresh the snapshot. The only part that is pystage's own is the word in front of the line (`Scratch block`, `Scratch-Block`, `Scratch blokas`): it is the entry `label` in the snapshot file of the language and is set once when the language is added.
- **Refreshing the snapshot** (needs network): `python -m pystage.l10n.review scratch-fetch <lang>` fetches the `editor/blocks`, `editor/extensions` and `editor/interface` files of the language from scratch-l10n, keeps only the needed keys and records the commit. Only the pinned commit `5f34331` of scratch-l10n is allowed (the last one under the BSD-3-Clause licence; later commits are AGPL-3.0 and must not be used), so a refresh only adds the keys of newly specified blocks and a new language. Then run `apply <lang>` (the GitHub action does this, too, when something in `data/scratch/` changes).
- **Approve** an entry when you have checked it; write questions as Weblate comments.

An entry with the state *Needs editing* and the comment "this is only the text of the Scratch block" (a few Lithuanian entries) has no real description yet; please write one.

### What happens to a changed help text

Like a changed method name, a changed help text is first only a change of `helptexts.xlf`. After the merge, the GitHub action *apply translations* writes the help texts into `src/pystage/<language>/sprite.py` and `stage.py` (a commit by `github-actions[bot]` called *Apply translations*), for every language, also for released ones: a help text cannot break a program. Entries without translation show the English text. **Never edit the docstrings of a language in the `.py` files**: they are generated and your change would be overwritten; change the entry on Weblate. The help texts of the English facade are the source: they are edited in the code, and then `update` is run (see below).

## Naming rules for method names

The method names in `methods.xlf` follow these rules. The comments in the notes refer to these rules as "naming rule N" (for example "naming rule 2").

1. Start from the official Scratch block text in your language: remove the input slots, write in lower case, replace spaces, hyphens and slashes by `_`, drop punctuation. Keep letters with diacritics (they are valid Python names). Keep Scratch's word order and verb form.
2. Blocks with a dropdown are split into one method per dropdown value; the official dropdown text is inserted where it appears in the block (e.g. `sukurk_savęs_kloną`).
3. Abbreviations are written consistently (e.g. seconds: `sek`), and numbers are kept (`dienų_skaičius_nuo_2000`).
4. If the Scratch text cannot become a name (e.g. Lithuanian Scratch writes "set" blocks as equations like `x = %1`), use a verb pattern that Scratch itself uses in your language (Lithuanian: `nustatyk_x_į`).
5. Names must be unique within the sprite and within the stage. If the Scratch text is too short or the same for two blocks, add the smallest word that tells them apart (e.g. `slėpk` vs `slėpk_kintamąjį`).
6. Blocks without words in Scratch (operators like `+`, `>`, the green flag icon) get a short, natural name.
7. PyStage methods that are not Scratch blocks (adding costumes, monitors, …) get names built from Scratch's vocabulary in your language, as imperative verbs.

## For project maintainers

### Weblate

The Weblate project <https://hosted.weblate.org/projects/pystage/> has four components, *messages* (file mask `src/pystage/l10n/data/*/messages.xlf`, template `src/pystage/l10n/data/messages.xlf`), *aliases* (same with `aliases.xlf`), *methods* (same with `methods.xlf`) and *Help texts* (same with `helptexts.xlf`), all XLIFF files with the source language English.
Weblate commits the reviewed translations to a branch (or a pull request) of this repository; merge it like any other pull request.
The *methods* component needs the component flag `regex:^[^\W\d]\w*\Z` (translation flags in the component settings; quote it if Weblate asks to), so that Weblate itself rejects translations that are not Python identifiers (it cannot exclude keywords, `check` does).
Weblate writes the files in the same style as `python -m pystage.l10n.review normalize`, so a Weblate commit should not change anything but the translations, states and notes.

### The files

- `messages.xlf`, `aliases.xlf`, `methods.xlf`, `helptexts.xlf` (bilingual XLIFF 1.2). A unit of `messages.xlf` has the message key as id, the English text as source and the translation as target. A unit of `aliases.xlf` has the id `<table>/<canonical value>` (e.g. `sprites/_mouse_`), a readable English name as source (`mouse-pointer`; for reporters the English monitor label) and the accepted words as target, one per line. A unit of `helptexts.xlf` has an id like `<core method>/description`, `<core method>/param/<name>`, `<core method>/returns` or `type/<type>` (see above) and the English text of that part of the docstring as source; the structure of a docstring (which parts exist, the Scratch line, the parameter names and types) comes from the English code, the texts from the units. A unit without target is not translated yet (English is used at run time; for help texts when `apply` writes the docstrings). The state tells the review: `approved="yes"` with `state="final"` is approved by a native speaker, `state="translated"` is not reviewed yet, a `needs-*` state means that the English changed or that the entry has to be edited. At run time every non-empty target is used, whatever its state.
- The notes (`<note from="developer">`) carry the origin of the text (taken from Scratch's translation, adapted from it, or newly translated) and comments. A unit of `methods.xlf` has the core method name as id (`motion_goto_random`) and the English method name as source; the id is `sprite/<core method>` or `stage/<core method>` only where sprite and stage have different English names for the same core method (`control_stop_other`), see `method_unit_id` in `l10n/review.py`. The translation of a shared unit is the name in both classes.
- The templates `src/pystage/l10n/data/messages.xlf`, `aliases.xlf` and `methods.xlf` have all units and no targets. They must stay outside the language folders, because Weblate's file masks are `*/messages.xlf` etc.. The canonical values of the alias table are those of the English alias tables in `core/i18n.py` plus the units that already exist in the template; to add a new canonical value, add a unit to `aliases.xlf` (and to the readable-name logic `alias_source` in `l10n/review.py` if it is not plain English) and run `update`.

### Commands

```
python -m pystage.l10n.review check <lang>      # or "all"
python -m pystage.l10n.review todo <lang>       # units that are not approved, not translated or need editing
python -m pystage.l10n.review update [<lang>]   # regenerate the templates from the English source, bring the language files in line
python -m pystage.l10n.review normalize <lang>  # rewrite the files in the standard (Weblate) form
python -m pystage.l10n.review apply <lang> [--force] [--names-only|--helptexts-only]  # writes the names of methods.xlf and the help texts of helptexts.xlf into src/pystage/<lang>/sprite.py and stage.py; a stable language is renamed only with --force
python -m pytest
```

`check` validates the files: valid XML, `source-language` and `target-language`, unknown or duplicate units (compared with the template), the English source of every unit against the current English texts (if English changed, you get "English changed, translation may be outdated"), known states, placeholders identical to English, aliases (no blanks at the ends of a line, no alias used twice, an alias must not mean different things in different languages), that the templates match the English source in the code, and, for `methods.xlf`, method names that are valid identifiers (no keywords) and unique per class, and the difference between the names in the file and the facade code: for a stable language a changed name is an **error**, for other languages a note ("will be applied after the merge"). It warns about units that are missing or not translated and about files that are not in the standard form.
It prints the file and unit (or line) of every problem and exits with code 1 if there are any. The test suite runs the same check for every language (`tests/tests/test_translations.py`), so a broken edit fails the CI (the GitHub workflow `tests` runs `check all` and the test suite on every pull request). The tests also read and write every XLIFF file and require the result to be byte-identical.

**When English changes** (a message, an alias value, a method or a help text of the English facade is added, removed or changed in the code): run `update`. It regenerates the templates, adds new units without target to the language files, removes units that no longer exist and marks translated units whose English source changed with `state="needs-review-translation"` (no longer approved). Commit the result and let Weblate pick it up (the Weblate repository is updated from GitHub; resolve conflicts with Weblate's pending changes first by committing/merging them).
For method names, a renamed English method (same core method, new English name) is marked in the same way; a method that is added or removed in the English facade is added to or removed from all `methods.xlf` files, and a unit that changes between shared and class-specific keeps its translation (marked as needing a review).

**Applying renamed methods.** When a reviewer has changed a name in `methods.xlf` of a pre-release language, `check` only notes that the code still uses the old name. The workflow `apply-translations` (`.github/workflows/apply-translations.yml`) runs `python -m pystage.l10n.review apply <lang>` for every non-stable language after each push of a changed `methods.xlf` to `development` or a `feature-*` branch, runs the tests and, if they pass, pushes the commit *Apply translated method names* (only the `def` names are changed). You can do the same by hand: `python -m pystage.l10n.review apply <lang>`, then `check` and the tests. Remember that other code, examples and the documentation may use the old names. A stable language is never renamed automatically; after a deliberate decision use `apply <lang> --force` and update the examples, the converter golden files and the documentation, and mention the break in the release notes.
Help texts are applied by the same command (and the same action) for all languages, stable ones included; use `--helptexts-only` to leave the names alone and `--names-only` to leave the docstrings alone. `check` notes the number of help texts in the code that differ from `helptexts.xlf` ("will be applied after the merge"; not an error, because a Weblate pull request only changes the XLIFF files). `todo` lists the open help text units grouped per method.
Messages and aliases need no `apply`: they are loaded from the XLIFF files when pystage is imported.

Then merge. Commits in the language pull requests should only touch the files of the language. The data files are part of the package (`setup.cfg`, `package_data`).

### Adding a new language

1. Generate the facade from Scratch's translation: `python -m pystage.l10n -a -l xx` (needs network), and write the output into `src/pystage/xx/sprite.py` and `stage.py` with an `__init__.py`
   that exports `sprite_class` and `stage_class` (copy `src/pystage/lt/`). Translate the stage constructor and `__init__` signature. The docstrings of the methods are not written by hand: every method needs a docstring (the English one will do as a start; the Scratch line is generated from Scratch's translation, see step 2), and the translated help texts then come from `helptexts.xlf` (step 2).
   Every method must remain a direct `self._core.<name>(...)` call.
2. Create `src/pystage/l10n/data/xx/`. Copy the templates `src/pystage/l10n/data/messages.xlf`, `aliases.xlf`, `methods.xlf` and `helptexts.xlf` into it and set `target-language="xx"` in the `<file>` element of both
   (or create the empty folder and run `python -m pystage.l10n.review update xx`, which does this), then put the translations into the targets (or let the reviewers do it on Weblate). Everything is prefilled by AI translation, using Scratch's own texts where they exist (messages, aliases, method names); help texts are translated by AI, too. All these units stay **unapproved** until a native speaker has checked them on Weblate. Run `apply xx` to write the help texts into the facade. `methods.xlf` is created in the same way by `update` (the names then come from the generated facade; run `apply` only after the translators have worked on it). Missing messages and aliases fall back to English.
   Also create the snapshot of Scratch's translations for the language, with the word that stands in front of the Scratch line (once, it is not on Weblate): `python -m pystage.l10n.review scratch-fetch xx --label "Scratch block"` (needs network; use the word for "Scratch block" in the language), then `apply xx` writes the Scratch lines into the facade.
3. Run `python -m pystage.l10n.review check xx` until it is clean, and add tests like `tests/tests/test_lithuanian.py`. The language appears in the Weblate components of *messages*, *aliases*, *methods* and *Help texts* automatically, because of the file mask (add it there, if the component does not do so itself).
4. Add the language to the documentation (`docs/source/languages.rst` and a `pystage.xx.rst` page) and, if the converter should produce this language, to the converter.
5. Add a language card on the website (`pystage.github.io`) and a line in the languages list of `README.md`.
6. Open a review issue for the language, so that the maintainer can discuss docstrings and open questions, and point the maintainer to this page.

### Pre-releases

Set the version in `setup.cfg` (e.g. `0.3.0a1`), `python -m build`, `twine check dist/*`, test in a clean virtual environment, and upload with `python -m twine upload dist/pystage-0.3.0a1*`.
`pip install --pre pystage` finds pre-releases, a plain `pip install pystage` does not.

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
| `api.tsv` | The names of all blocks (methods) of the sprite and the stage in your language. | GitHub or a spreadsheet (see below) |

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

### api.tsv

`api.tsv` is a tab-separated text file: one line is one record, the first line contains the column names.

The columns:

- **origin** tells where the text comes from:
  - `scratch`: taken word by word from Scratch's official translation,
  - `adapted`: based on Scratch, but changed (for example because the Scratch text would be the same for two blocks, or because it contains an icon or a gap),
  - `new`: Scratch has no text for this.
- **status**: `todo` means that the line still needs a review, `ok` means a language expert has checked it.
  When you have reviewed a line, set it to `ok`.
- **comment**: free text. Use it to explain a change, to ask a question or to answer the question of someone else.
- `class` (sprite or stage), `core_method` (internal name, never change it), `english` (name in the English API, reference only), `name` (**the name in your language**), `scratch` (what the block says in the official Scratch translation, for comparison; empty if Scratch has no such block). Names can only contain letters, digits and underscores, no blanks, and every name must be unique within the sprite or the stage. Use the underscore where a Scratch block has a blank.

So you normally change **`name`, plus `status` and `comment`**. Please do not add or remove lines (ask in a comment or an issue if something is missing), and do not use tabs or line breaks inside a cell.

### Editing api.tsv on GitHub (no installation needed)

1. Open the file on GitHub, e.g. `src/pystage/l10n/data/lt/api.tsv`. GitHub shows it as a table.
2. Click the pencil icon (*Edit this file*). In the editor, the cells are separated by tabs; change the text of the cell you want to change and take care that the tabs stay.
3. Click *Commit changes...*, choose *Create a new branch for this commit and start a pull request*, and write a short description of what you changed.
4. Open the pull request. The automatic check tells you if something is wrong (for example a lost tab or a duplicate name); the message names the file and the line. You can fix it by editing the file again on the same branch.

### Editing api.tsv in a spreadsheet

You can also download the file and edit it in LibreOffice Calc, Excel or Google Sheets (File - Import).
Open it as **UTF-8** text with **tab** as the separator, and set all columns to *text* so that nothing is converted.
When saving, choose tab-separated text (*Text CSV* with tab in LibreOffice, *Download - Tab-separated values (.tsv)* in Google Sheets), UTF-8.
The usual quotes that a spreadsheet adds are fine, the maintainer cleans them up (with `normalize`, see below).
Then upload the file via a pull request (*Add file - Upload files* on GitHub), or send it to the maintainer.
Check that the file still has the same number of lines and columns and that Lithuanian, German, ... letters look right.

### What to write in `comment` (api.tsv)

- Why a text differs from Scratch's, so that the next reviewer understands it.
- Open questions ("Is this the word you use at school?").
- Answers to such questions. Please do not delete comments of others.

### Docstrings (the help texts)

Every method also has a help text (docstring) in your language, in `src/pystage/<language>/sprite.py` and `stage.py`
(for example `src/pystage/lt/sprite.py`). They are the text the users see in their editor and in the documentation.
You can edit these files on GitHub in the same way (pencil icon). Only change the text between the `"""` marks and leave the code
(everything with `def` and `return`) alone. If you prefer, write your remarks as comments in the review issue of your language, and the maintainer will include them.
If you change a method *name* in `api.tsv`, you do not have to change the Python file; the maintainer does that with a tool (see below).

## Naming rules for method names

The method names in `api.tsv` follow these rules. The `comment` column of `api.tsv` refers to these rules as "naming rule N" (for example "naming rule 2").

1. Start from the official Scratch block text in your language: remove the input slots, write in lower case, replace spaces, hyphens and slashes by `_`, drop punctuation. Keep letters with diacritics (they are valid Python names). Keep Scratch's word order and verb form.
2. Blocks with a dropdown are split into one method per dropdown value; the official dropdown text is inserted where it appears in the block (e.g. `sukurk_savęs_kloną`).
3. Abbreviations are written consistently (e.g. seconds: `sek`), and numbers are kept (`dienų_skaičius_nuo_2000`).
4. If the Scratch text cannot become a name (e.g. Lithuanian Scratch writes "set" blocks as equations like `x = %1`), use a verb pattern that Scratch itself uses in your language (Lithuanian: `nustatyk_x_į`).
5. Names must be unique within the sprite and within the stage. If the Scratch text is too short or the same for two blocks, add the smallest word that tells them apart (e.g. `slėpk` vs `slėpk_kintamąjį`).
6. Blocks without words in Scratch (operators like `+`, `>`, the green flag icon) get a short, natural name.
7. PyStage methods that are not Scratch blocks (adding costumes, monitors, …) get names built from Scratch's vocabulary in your language, as imperative verbs.

## For project maintainers

### Weblate

The Weblate project <https://hosted.weblate.org/projects/pystage/> has two components, *messages* (file mask `src/pystage/l10n/data/*/messages.xlf`, template `src/pystage/l10n/data/messages.xlf`) and *aliases* (same with `aliases.xlf`), both XLIFF files with the source language English.
Weblate commits the reviewed translations to a branch (or a pull request) of this repository; merge it like any other pull request.
Weblate writes the files in the same style as `python -m pystage.l10n.review normalize`, so a Weblate commit should not change anything but the translations, states and notes.

### The files

- `messages.xlf`, `aliases.xlf` (bilingual XLIFF 1.2). A unit of `messages.xlf` has the message key as id, the English text as source and the translation as target. A unit of `aliases.xlf` has the id `<table>/<canonical value>` (e.g. `sprites/_mouse_`), a readable English name as source (`mouse-pointer`; for reporters the English monitor label) and the accepted words as target, one per line. A unit without target is not translated yet (English is used at run time). The state tells the review: `approved="yes"` with `state="final"` is approved by a native speaker, `state="translated"` is not reviewed yet, a `needs-*` state means that the English changed or that the entry has to be edited. At run time every non-empty target is used, whatever its state.
- The notes (`<note from="developer">`) carry the origin of the text (`scratch`, `adapted`, `new` as described above) and comments.
- The templates `src/pystage/l10n/data/messages.xlf` and `aliases.xlf` have all units and no targets. They must stay outside the language folders, because Weblate's file mask is `*/messages.xlf`. The canonical values of the alias table are those of the English alias tables in `core/i18n.py` plus the units that already exist in the template; to add a new canonical value, add a unit to `aliases.xlf` (and to the readable-name logic `alias_source` in `l10n/review.py` if it is not plain English) and run `update`.

### Commands

```
python -m pystage.l10n.review check <lang>      # or "all"
python -m pystage.l10n.review todo <lang>       # units that are not approved, not translated or need editing; api.tsv rows that are todo
python -m pystage.l10n.review update [<lang>]   # regenerate the templates from the English source, bring the language files in line
python -m pystage.l10n.review normalize <lang>  # rewrite the files in the standard (Weblate) form
python -m pystage.l10n.review apply <lang>      # renames the methods in src/pystage/<lang>/sprite.py and stage.py to the names in api.tsv
python -m pytest
```

`check` validates the files: valid XML, `source-language` and `target-language`, unknown or duplicate units (compared with the template), the English source of every unit against the current English texts (if English changed, you get "English changed, translation may be outdated"), known states, placeholders identical to English, aliases (no blanks at the ends of a line, no alias used twice, an alias must not mean different things in different languages), that the templates match the English source in the code, and, for `api.tsv`, the number of columns, valid `origin` and `status` values, method names that are valid and unique, and
that `api.tsv` agrees with the methods in the facade code. It warns about units that are missing or not translated and about files that are not in the standard form.
It prints the file and unit (or line) of every problem and exits with code 1 if there are any. The test suite runs the same check for every language (`tests/tests/test_translations.py`), so a broken edit fails the CI. The tests also read and write every XLIFF file and require the result to be byte-identical.

**When English changes** (a message or an alias value is added, removed or changed in the code): run `update`. It regenerates the templates, adds new units without target to the language files, removes units that no longer exist and marks translated units whose English source changed with `state="needs-review-translation"` (no longer approved). Commit the result and let Weblate pick it up (the Weblate repository is updated from GitHub; resolve conflicts with Weblate's pending changes first by committing/merging them).
For method names the `english` column of `api.tsv` has to be updated in all languages (the check lists them), and the status of the affected lines set to `todo`.

When a reviewer has changed a `name` in `api.tsv`, `check` reports that the code still uses the old name. Run `apply` to rename the methods
(only the `def` name is changed, each rename is reported), then run `check` and the tests again. Remember that other code, examples and the documentation may use the old names.
Messages and aliases need no `apply`: they are loaded from the XLIFF files when pystage is imported.

Then merge. Commits in the language pull requests should only touch the files of the language. The data files are part of the package (`setup.cfg`, `package_data`).

### Adding a new language

1. Generate the facade from Scratch's translation: `python -m pystage.l10n -a -l xx` (needs network), and write the output into `src/pystage/xx/sprite.py` and `stage.py` with an `__init__.py`
   that exports `sprite_class` and `stage_class` (copy `src/pystage/lt/`). Translate the stage constructor and `__init__` signature, and the docstrings.
   Every method must remain a direct `self._core.<name>(...)` call.
2. Create `src/pystage/l10n/data/xx/`. Copy the templates `src/pystage/l10n/data/messages.xlf` and `aliases.xlf` into it and set `target-language="xx"` in the `<file>` element of both
   (or create the empty folder and run `python -m pystage.l10n.review update xx`, which does this), then put the translations into the targets (or let the reviewers do it on Weblate). For `api.tsv` copy the German or Lithuanian file as a template (same columns, same keys),
   set `origin` according to Scratch's translation (`scratch`, `adapted`, `new`) and `status` to `todo` for everything that nobody has reviewed. Missing messages and aliases fall back to English.
3. Run `python -m pystage.l10n.review check xx` until it is clean, and add tests like `tests/tests/test_lithuanian.py`. The language appears in the Weblate components of *messages* and *aliases* automatically, because of the file mask (add it there, if the component does not do so itself).
4. Add the language to the documentation (`docs/source/languages.rst` and a `pystage.xx.rst` page) and, if the converter should produce this language, to the converter.
5. Add a language card on the website (`pystage.github.io`) and a line in the languages list of `README.md`.
6. Open a review issue for the language, so that the maintainer can discuss docstrings and open questions, and point the maintainer to this page.

### Pre-releases

Set the version in `setup.cfg` (e.g. `0.3.0a1`), `python -m build`, `twine check dist/*`, test in a clean virtual environment, and upload with `python -m twine upload dist/pystage-0.3.0a1*`.
`pip install --pre pystage` finds pre-releases, a plain `pip install pystage` does not.

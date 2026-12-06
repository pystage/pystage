"""The help texts (docstrings) of the facade classes as a structure.

Every facade method has a docstring in numpydoc form, in this layout (the
indentation is that of the facade files, 8 blanks)::

    Runs the code when a key is pressed.            <- description (paragraphs)

    Scratch block: when [space v] key pressed       <- the Scratch line (generated, see below)

    More paragraphs (optional).                     <- details

    Parameters
    ----------
    key : str                                       <- name, type (both optional)
        The key, e.g. "a", ...                      <- description (optional)

    Returns
    -------
    bool                                            <- type, or only a description
        True, if ...

:func:`parse_docstring` turns the text into a :class:`Doc`, :func:`render_docstring`
writes it back; both are exact inverses for every docstring of the facades (the
tests check this). This module knows nothing about XLIFF: ``pystage.l10n.review``
makes translation units of the parts of a :class:`Doc` and generates the facades from them.
The names of the sections (``Parameters``, ``Returns``) stay English in every language,
because numpydoc tools need them. The Scratch line (label and block text in the language of the facade) is not
translated on Weblate; it is a fixed slot of the layout that ``pystage.l10n.scratch`` generates from Scratch's translations.
"""

import ast
import re
from dataclasses import dataclass, field
from typing import Optional

INDENT = " " * 8
SECTIONS = {"Parameters": "----------", "Returns": "-------"}
# the line that shows the Scratch block: label, colon, scratchblocks text ("Scratch block: when [space v] key pressed")
SCRATCH_LINE = re.compile(r"Scratch[\w -]*: .+")
# types a Returns section can consist of (a line that is not indented and has no description)
_TYPE_WORDS = {"int", "number", "bool", "str", "object", "float", "None", "list", "Sprite"}


class DocError(ValueError):
    """The docstring does not have the layout described above."""


@dataclass
class Param:
    name: str
    type: Optional[str] = None
    description: Optional[str] = None


@dataclass
class Returns:
    type: Optional[str] = None
    description: Optional[str] = None


@dataclass
class Doc:
    description: Optional[str] = None  # paragraphs before the Scratch line, separated by a blank line
    scratch: Optional[str] = None  # the complete Scratch line, with its label; None: the docstring has none
    details: Optional[str] = None  # paragraphs after the Scratch line (without a Scratch line: after the description)
    params: list = field(default_factory=list)
    returns: Optional[Returns] = None


def _paragraphs(lines, where):
    paragraphs, current = [], []
    for line in lines:
        if line == "":
            if not current:
                raise DocError(f"two blank lines in a row ({where})")
            paragraphs.append("\n".join(current))
            current = []
        else:
            current.append(line)
    if current:
        paragraphs.append("\n".join(current))
    return paragraphs


def parse_docstring(value, types=_TYPE_WORDS):
    """The :class:`Doc` of the text of a docstring (as in the source file). ``types`` are the words that can be the type of a Returns section
    without description. Raises :class:`DocError`."""
    if not value.endswith("\n" + INDENT):
        raise DocError("the closing quotes are not on a line of their own")
    raw = value[:-len(INDENT) - 1].split("\n")
    lines = [raw[0]]
    for line in raw[1:]:
        if line == "":
            lines.append("")
        elif line.startswith(INDENT):
            lines.append(line[len(INDENT):])
        else:
            raise DocError(f"the line {line!r} is not indented by 8 blanks")
    if any(line != line.rstrip() for line in lines):
        raise DocError("a line ends with a blank")
    starts = [i for i in range(1, len(lines)) if lines[i] in SECTIONS.values() and SECTIONS.get(lines[i - 1]) == lines[i]]
    head = lines[:starts[0] - 1] if starts else lines
    if starts:
        if head[-1] != "":
            raise DocError("no blank line before a section")
        head = head[:-1]
    at = [i for i, line in enumerate(head) if SCRATCH_LINE.fullmatch(line)]
    if len(at) > 1:
        raise DocError("two Scratch lines")
    doc = Doc()
    if at:
        before, after = head[:at[0]], head[at[0] + 1:]
        doc.scratch = head[at[0]]
        if before:
            if before[-1] != "":
                raise DocError("no blank line before the Scratch line")
            before = before[:-1]
        if after:
            if after[0] != "":
                raise DocError("no blank line after the Scratch line")
            after = after[1:]
    else:
        before, after = head, []
    doc.description = "\n\n".join(_paragraphs(before, "description")) or None
    doc.details = "\n\n".join(_paragraphs(after, "details")) or None
    for n, i in enumerate(starts):
        end = starts[n + 1] - 1 if n + 1 < len(starts) else len(lines)
        body = lines[i + 1:end]
        if n + 1 < len(starts):
            if not body or body[-1] != "":
                raise DocError("no blank line between the sections")
            body = body[:-1]
        if not body:
            raise DocError(f"the section {lines[i - 1]} is empty")
        if lines[i - 1] == "Parameters":
            for line in body:
                m = re.fullmatch(r"(\w+)(?: : (.+))?", line)
                if m:
                    doc.params.append(Param(m.group(1), m.group(2)))
                elif (line.startswith("    ") or line == "") and doc.params:
                    last = doc.params[-1]
                    last.description = (last.description + "\n" if last.description is not None else "") + line[4:]
                else:
                    raise DocError(f"unexpected line {line!r} in the parameters")
            if any(p.description is not None and p.description != p.description.strip("\n") for p in doc.params):
                raise DocError("a parameter description starts or ends with a blank line")
        else:
            if len(body) > 1 and body[1].startswith("    "):
                doc.returns = Returns(body[0], "\n".join(line[4:] for line in body[1:]))
            elif len(body) == 1 and body[0] in types:
                doc.returns = Returns(body[0], None)
            else:
                doc.returns = Returns(None, "\n".join(body))
    return doc


def render_docstring(doc):
    """The text of the docstring (as in the source file) for a :class:`Doc`."""
    chunks = [c for c in (doc.description, doc.scratch, doc.details) if c]
    text = "\n\n".join(chunks)
    if doc.params:
        entries = []
        for p in doc.params:
            entry = p.name if not p.type else f"{p.name} : {p.type}"
            if p.description is not None:
                entry += "\n" + "\n".join("    " + line if line else "" for line in p.description.split("\n"))
            entries.append(entry)
        text += "\n\nParameters\n----------\n" + "\n".join(entries)
    if doc.returns:
        body = []
        if doc.returns.type is not None:
            body.append(doc.returns.type)
        if doc.returns.description is not None:
            prefix = "    " if doc.returns.type is not None else ""
            body += [prefix + line if line else "" for line in doc.returns.description.split("\n")]
        text += "\n\nReturns\n-------\n" + "\n".join(body)
    lines = text.split("\n")
    return "\n".join([lines[0]] + [INDENT + line if line else "" for line in lines[1:]]) + "\n" + INDENT


##
# The facade source files
#

@dataclass
class Method:
    """A method of a facade class as found in the source file."""
    name: str
    core: Optional[str]  # name of the core method it delegates to
    args: list  # names of the parameters without self
    docstring: Optional[str]  # None: the method has no docstring
    span: Optional[tuple]  # (line, column, end line, end column) of the docstring literal, columns in bytes


def _core_name(func):
    """The core method a facade method delegates to: the first ``self._core.<name>`` in it."""
    found = []
    for node in ast.walk(func):
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute) and node.value.attr == "_core"
                and isinstance(node.value.value, ast.Name) and node.value.value.id == "self"):
            found.append((node.lineno, node.col_offset, node.attr))
    return min(found)[2] if found else None


def read_methods(source):
    """The methods of the facade classes in a source text: ``{name: Method}`` (without ``__init__``)."""
    methods = {}
    for cls in (n for n in ast.parse(source).body if isinstance(n, ast.ClassDef)):
        for func in (n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name != "__init__"):
            first = func.body[0]
            doc = isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
            args = [a.arg for a in func.args.posonlyargs + func.args.args + func.args.kwonlyargs][1:]
            methods[func.name] = Method(func.name, _core_name(func), args, first.value.value if doc else None,
                                        (first.lineno, first.col_offset, first.end_lineno, first.end_col_offset)
                                        if doc else None)
    return methods


def source_literal(value):
    """The source text of a docstring literal for a text."""
    return '"""' + value.replace("\\", "\\\\").replace('"""', '\\"\\"\\"') + '"""'


def replace_docstrings(source, new):
    """The source text with the docstrings of the methods in ``new`` (``{name: text}``) replaced."""
    methods = read_methods(source)
    lines = source.splitlines(keepends=True)
    for name in sorted(new, key=lambda n: methods[n].span, reverse=True):
        line, col, end_line, end_col = methods[name].span
        first, last = lines[line - 1], lines[end_line - 1]
        head = first.encode("utf-8")[:col].decode("utf-8")
        tail = last.encode("utf-8")[end_col:].decode("utf-8")
        lines[line - 1:end_line] = [head + source_literal(new[name]) + tail]
    return "".join(lines)

"""The two readers give the same neutral answer for the same code: each row is a Python text and a TypeScript text that
say the same thing on the same lines, read by FsSourceTree and by TreeSitterSourceTree, and one fact of the first file
of each, which both give as the row expects.

Not compared, since their meaning differs between the languages: call.keywords (TypeScript has no keyword argument,
so its reader gives none), a callback's receiver (whether the parameter called is a method's first, self or cls,
which TypeScript never binds as a parameter, so its reader never sets it), and shape values across languages (each
reader writes its own form of a body, so only two shapes of one language are compared). Two facts are compared on
texts written so that their meaning agrees: types, where both texts annotate the fields with classes of the project
(Python's int is TypeScript's number), and record, where the Python text has a top-level function return the class (a
Python class is a record when one does, a TypeScript class when it has no method but its constructor)."""
import sys
from importlib import resources
from pathlib import Path

import pytest
import yaml

from tests.modules.rules.adapters.ts_files import read_ts
from xarch.kernel.source import CommentSpan
from xarch.modules.rules.adapters.fs_source_tree import FsSourceTree
from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.platform.filesystem import FileSystem
from xarch.profile_values.language import InterfaceMark, RecordMark

PYTHON = yaml.safe_load(resources.files("xarch").joinpath("architectures", "presets", "language", "python.yaml")
                        .read_text(encoding="utf-8"))
"""Python's data file, as shipped."""
IMMUTABLE = (RecordMark(base=("typing", "NamedTuple")),
             RecordMark(decorator=("dataclasses", "dataclass"), keywords=(("frozen", "True"),)))
"""The marks of an immutable record Python's data file gives, as spec hands them."""
INTERFACE = (InterfaceMark(("typing", "Protocol")), InterfaceMark(("typing_extensions", "Protocol")))
"""The marks of an interface Python's data file gives, as spec hands them."""


def first(files: dict[str, str]) -> tuple[str, str]:
    """The root and the path below it of the first file of files, the one a row reads."""
    root, path = next(iter(files)).split("/", 1)
    return root, path


def written(project: Path, files: dict[str, str]) -> tuple[str, str]:
    """What first gives, once each file of files is written below project."""
    for name, content in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(content, encoding="utf-8")
    return first(files)


def read_python(project: Path, files: dict[str, str]) -> SourceFile:
    root, path = written(project, files)
    return FsSourceTree(FileSystem(), ReadCache(FileSystem())).read(
        project / root, [tuple(path.split("/"))], immutable=IMMUTABLE, interface=INTERFACE,
        standard=frozenset(sys.stdlib_module_names), private=PYTHON["private"], special=PYTHON["special"])[0]


def read_typescript(project: Path, files: dict[str, str]) -> SourceFile:
    root, path = first(files)
    return read_ts(project, files, path, root)


@pytest.mark.parametrize("python, typescript, fact, expected", [
    pytest.param({"app/a.py": "from .b import x\n", "app/b.py": "x = 1\n"},
                 {"src/a.ts": 'import { x } from "./b.ts";\n', "src/b.ts": "export const x = 1;\n"},
                 lambda f: f.imports[0].module, ("b",), id="a sibling's steps"),
    pytest.param({"tests/t.py": "from app.core.m import x\n", "app/core/m.py": ""},
                 {"test/t.test.ts": 'import { x } from "../src/core/m.ts";\n', "src/core/m.ts": ""},
                 lambda f: f.imports[0].module[1:], ("core", "m"), id="a test's import of the app"),
    pytest.param({"app/a.py": "class A:\n    a: Alpha\n    b: Beta\n"},
                 {"src/a.ts": "class A {\n  a: Alpha;\n  b: Beta;\n}\n"},
                 lambda f: (f.classes[0].fields, f.classes[0].types), (("a", "b"), ("Alpha", "Beta")),
                 id="two typed fields"),
    pytest.param({"app/a.py": "from typing import Protocol\nclass Port(Protocol):\n    def get(self) -> Alpha: ...\n"},
                 {"src/a.ts": "export type Id = string;\ninterface Port {\n  get(): Alpha;\n}\n"},
                 lambda f: f.classes[0].interface, True, id="a Protocol with a method and an interface with a method"),
    pytest.param({"app/a.py": ("from dataclasses import dataclass\n@dataclass(frozen=True)\nclass R:\n    a: Alpha\n"
                               "    b: Beta\ndef made() -> R: ...\n")},
                 {"src/a.ts": ("export type Id = string;\n\nclass R {\n  readonly a: Alpha;\n  readonly b: Beta;\n}\n"
                               "function made(): R { return new R(); }\n")},
                 lambda f: (f.classes[0].immutable, f.classes[0].record), (True, True),
                 id="a frozen dataclass and all-readonly fields"),
    pytest.param({"app/a.py": "def f(a):\n    if a:\n        return 1\n    return 2\n"},
                 {"src/a.ts": "function f(a) {\n  if (a) {\n    return 1;\n  }\n  return 2;\n}\n"},
                 lambda f: f.functions[0].blocks, ((2, "if"),), id="one if"),
    pytest.param({"app/a.py": "x = 1 # note.\n"}, {"src/a.ts": "x = 1 // note\n"},
                 lambda f: f.comments[0].span, CommentSpan(1, 6, 13), id="a comment's span"),
    pytest.param({"app/a.py": "class S:\n    def get(self, a):\n        return self.repo.get(a)\n"},
                 {"src/a.ts": "class S {\n  get(a) {\n    return this.repo.get(a);\n  }\n}\n"},
                 lambda f: f.functions[0].forwards.split(".")[1:], ["repo", "get"], id="forwarding through self or this"),
    pytest.param({"app/a.py": "def f(a):\n    b = a + 1\n    return b\n\n\ndef g(x):\n    y = x + 1\n    return y\n"},
                 {"src/a.ts": ("function f(a) {\n  const b = a + 1;\n  return b;\n}\n\nfunction g(x) {\n"
                               "  const y = x + 1;\n  return y;\n}\n")},
                 lambda f: f.functions[0].shape == f.functions[1].shape, True,
                 id="local names only differ: one shape within each language"),
])
def test_both_readers_give_the_same_neutral_answer(tmp_path, python, typescript, fact, expected):
    answers = (fact(read_python(tmp_path / "python", python)), fact(read_typescript(tmp_path / "typescript", typescript)))
    assert answers == (expected, expected)

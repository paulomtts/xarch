"""The TypeScript sources the reader's tests read, and how they read them: what spec hands the reader of the language,
from its data file, and a file written below a project and read below its root, or a text in no file."""
from importlib import resources
from pathlib import Path

import yaml

from xarch.kernel.logic.names import outside_steps
from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.adapters.tree_sitter_source_tree import TreeSitterSourceTree
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.platform.filesystem import FileSystem
from xarch.platform.jsonc import JsoncReader
from xarch.profile_values.language import InterfaceMark, RecordMark
from xarch.profile_values.testing import Place, TestForm

DATA = yaml.safe_load(resources.files("xarch").joinpath("architectures", "presets", "language", "typescript.yaml")
                      .read_text(encoding="utf-8"))
"""The language's data file, as shipped."""
STANDARD = frozenset(DATA["standard"]["modules"])
"""The modules spec hands the reader as the standard library."""
PREDEFINED = frozenset(DATA["standard"]["builtins"])
"""The names spec hands the reader as those the language binds without an import."""
IMMUTABLE = (RecordMark(fields="readonly"), RecordMark(type=("globalThis", "Readonly")))
"""The marks of an immutable record the data file gives, as spec hands them."""
INTERFACE = (InterfaceMark(keyword="interface"),)
"""The marks of an interface the data file gives, as spec hands them."""
_NODE_TEST = yaml.safe_load(resources.files("xarch").joinpath("architectures", "presets", "testing", "node-test.yaml")
                            .read_text(encoding="utf-8"))["declared"][0]
NODE_TEST = TestForm(call=tuple(outside_steps(name, DATA["member"]) for name in _NODE_TEST["call"]),
                     title=Place(**_NODE_TEST["title"]), body=Place(**_NODE_TEST["body"]))
"""The call form of the preset node-test, as spec hands it."""


def tree() -> TreeSitterSourceTree:
    """The reader over the local file system, keeping nothing."""
    return TreeSitterSourceTree(FileSystem(), ReadCache(FileSystem()), JsoncReader())


def read_ts(project: Path, files: dict[str, str | bytes], path: str, root: str = "src", **more) -> SourceFile:
    """The file at path below root, read after every file of files is written below project (bytes as they are);
    more passes declared, tables and globals to the read."""
    for name, content in files.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            (project / name).write_bytes(content)
        else:
            (project / name).write_text(content, encoding="utf-8")
    return tree().read(project / root, [tuple(path.split("/"))], immutable=IMMUTABLE, interface=INTERFACE,
                       standard=STANDARD, private="", special="", language="typescript", predefined=PREDEFINED,
                       **more)[0]


def parsed_ts(text: str) -> SourceFile:
    """A text in no file, parsed as a file of the language is."""
    return tree().parsed(text, STANDARD, private="", special="", immutable=IMMUTABLE, interface=INTERFACE,
                         language="typescript", predefined=PREDEFINED)

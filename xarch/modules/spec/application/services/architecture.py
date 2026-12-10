from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from xarch.kernel.source import CommentSpan, Import
from xarch.modules.spec.application.logic.docs_files import doc_files
from xarch.modules.spec.application.logic.example_imports import (
    Read,
    checked_examples,
    example_problems,
    shipped_problems,
)
from xarch.modules.spec.application.logic.file_types import file_types_of, with_languages
from xarch.modules.spec.application.logic.language_file import first_language, language_of
from xarch.modules.spec.application.logic.looseness import origin_of
from xarch.modules.spec.application.logic.profile_chain import Link, based_on_a_file, refuse_loop, resolved, unloaded
from xarch.modules.spec.application.logic.profile_file import source_of
from xarch.modules.spec.application.logic.profile_files import pointed_files
from xarch.modules.spec.application.logic.profile_listing import listing, referenced
from xarch.modules.spec.application.logic.profile_parsing import parse_profile
from xarch.modules.spec.application.logic.project_files import entries, project_files, with_app
from xarch.modules.spec.application.ports.architecture_files import ArchitectureFiles
from xarch.modules.spec.application.ports.example_reader import ExampleReader
from xarch.modules.spec.application.ports.runtime import Runtime
from xarch.modules.spec.domain.errors import AgainstUnloaded, InvalidArchitecture
from xarch.modules.spec.domain.published import EXAMPLE_APP, DocFile, Origin, ProjectFile
from xarch.modules.spec.domain.values import Architecture, ArchitectureSource, FileType, Language, StandardLists


class ArchitectureService:
    def __init__(self, files: ArchitectureFiles, runtime: Runtime, reader: ExampleReader):
        self._files, self._runtime, self._reader = files, runtime, reader
        self._bundled: dict[str, tuple[ArchitectureSource, Architecture]] = {}
        self._testing: dict[str, Any] | None = None
        self._languages: dict[str, Language] | None = None
        self._types: dict[str, FileType] | None = None

    def load(self, location: str | Path) -> Architecture:
        """The architecture in a bundled file, by name, or in a file at a path; raises InvalidArchitecture."""
        return self._load(location)[1]

    def check_examples(self, location: str | Path) -> tuple[str, ...]:
        """Every import of the architecture's examples that its rules forbid and every example in no part; raises
        InvalidArchitecture if the file cannot be loaded or an example read."""
        source, architecture = self._load(location)
        return tuple(example_problems(architecture, self._reads(architecture, self._example_texts(source, architecture))))

    def placed(self, location: str | Path) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]], str]:
        """The files placement is held to, each its path below the app, the part it lies in and its code: the clean
        ones (the docs' examples lying in a part, then `evals.placement.examples.clean`) and the flagged ones, with the
        name of the language the profile names, so that the profile is loaded once; raises InvalidArchitecture if the
        file cannot be loaded or an example read."""
        source, architecture = self._load(location)
        texts = self._example_texts(source, architecture)
        docs = [(name, example.part, texts[name]) for name, example in architecture.examples.items() if example.part]
        flagged, clean = architecture.placed
        return (docs + [(path, self._part(architecture, path), code) for path, code in clean],
                [(path, self._part(architecture, path), code) for path, code in flagged], architecture.language.name)

    def imports(self, text: str, language: str) -> tuple[Import, ...]:
        """The imports of a text, as the reader of the language the profile names reads them; none when it does not
        parse."""
        found = self._reader.imports(text, language)
        return found if isinstance(found, tuple) else ()

    def comments(self, text: str, language: str) -> tuple[CommentSpan, ...]:
        """Where each comment of a text lies, as the reader of the language the profile names finds them; none when it
        does not parse."""
        found = self._reader.comments(text, language)
        return found if isinstance(found, tuple) else ()

    @staticmethod
    def _part(architecture: Architecture, path: str) -> str:
        return architecture.place_of(tuple(path.split("/"))).part or ""

    def pointed(self, location: str | Path) -> tuple[str, ...]:
        """Every file next to the profile that it points to, as pointed_files lists them; raises InvalidArchitecture."""
        source, architecture = self._load(location)
        return pointed_files(architecture, {entry.source: self._files.files_under(source, entry.source)
                                            for entry in architecture.files if entry.folder})

    def parse_copy(self, document: Any, source: str, outputs: Mapping[str, bytes]) -> Architecture:
        """The architecture a profile about to be written describes, its files being outputs, by their path from it;
        raises InvalidArchitecture."""
        return parse_profile(document, source, tuple(outputs), self._presets(), self._files.bundled(),
                             self._language_presets())

    def docs(self, location: str | Path) -> list[DocFile]:
        """The project docs the architecture declares, by their path below the docs root, each filled from its
        template; raises InvalidArchitecture or InvalidTemplate. A bundled architecture's examples must also pass the
        example check."""
        source, architecture = self._load(location)
        texts = {doc.source: self._files.read_text(source, doc.source) for doc in architecture.docs if doc.source}
        examples = self._example_texts(source, architecture)
        tier_examples = self._tier_example_texts(source, architecture)
        problems = shipped_problems(architecture, self._reads(architecture, examples), source.bundled)
        if problems:
            raise InvalidArchitecture(source.location, problems)
        return list(doc_files(architecture, texts, examples, tier_examples, file_types=self._file_types(architecture.language.name)))

    def files(self, location: str | Path, app: str, presets: bool = True) -> list[ProjectFile]:
        """The project files the architecture declares for an app folder called app, each filled from its template
        unless it says otherwise, a folder entry as every file under its folder but those the language's tools compile
        (unless presets is off, which leaves those unread); raises InvalidArchitecture."""
        source, architecture = self._load(location)
        kept = entries(architecture, presets)
        listing = {file.source: [name for name in self._files.files_under(source, file.source)
                                 if not architecture.language.compiled(name)] for file in kept if file.folder}
        contents = {file.source: self._files.read_bytes(source, file.source) for file in kept if not file.folder}
        contents.update({f"{folder}/{name}": self._files.read_bytes(source, f"{folder}/{name}")
                         for folder, names in listing.items() for name in names})
        return list(project_files(replace(architecture, files=kept), contents, app, source.location, listing))

    def origin(self, location: str | Path, against: str | None = None) -> Origin:
        """Where the architecture comes from, the guards it leaves off and how it is looser than the profile it is
        compared with: the one against names, bundled or a file, for a bundled architecture too; else, for a custom
        file, the profile file its based_on names, or the bundled architecture it resembles. Raises
        InvalidArchitecture when the architecture does not load, when a profile file of the chain its based_on starts
        does not, or when the chain comes back to a file of it; and, once those load, AgainstUnloaded when the one
        against names does not."""
        source, architecture = self._load(location)
        chain = self._chain(source.location, architecture)
        if against is not None:
            return origin_of(source.location, architecture, source.bundled, {against: self._against(against)}, against)
        others = {} if source.bundled else {name: self.load(name) for name in self._files.bundled()}
        return origin_of(source.location, architecture, source.bundled, others, chain=chain)

    def _against(self, location: str) -> Architecture:
        """The architecture --against names; raises AgainstUnloaded with every problem when it does not load."""
        try:
            return self.load(location)
        except InvalidArchitecture as e:
            raise AgainstUnloaded(e.problems) from e

    def _chain(self, location: str, architecture: Architecture) -> tuple[Architecture, ...]:
        """The profile files the architecture at location is based on, one after another while each one's based_on is
        a path, each read from the folder of the file that names it; raises InvalidArchitecture, said from the file
        that names it, when one does not load or is a file of the chain already."""
        links: list[Link] = [(location, architecture.based_on)]
        chain: list[Architecture] = []
        while based_on_a_file(links[-1][1]):
            writer, based_on = links[-1]
            target = resolved(writer, based_on)
            refuse_loop(links, target)
            try:
                found = self.load(Path(target))
            except InvalidArchitecture as e:
                raise InvalidArchitecture(writer, [unloaded(based_on, e.problems)]) from e
            chain.append(found)
            links.append((target, found.based_on))
        return tuple(chain)

    def _example_texts(self, source: ArchitectureSource, architecture: Architecture) -> dict[str, str]:
        return {name: self._files.read_text(source, example.file) for name, example in architecture.examples.items()}

    def _reads(self, architecture: Architecture, texts: Mapping[str, str]) -> dict[str, Read]:
        """Each example the check reads, as the reader of the app's language reads its text, by name."""
        language = architecture.language.name
        return {example.name: self._reader.imports(texts[example.name], language)
                for example in checked_examples(architecture)}

    def _tier_example_texts(self, source: ArchitectureSource, architecture: Architecture) -> dict[str, str]:
        """A helper is keyed by its file; the app folder's placeholder is filled as the docs' example project has it."""
        texts = {tier.name: self._files.read_text(source, tier.example.file)
                 for tier in architecture.tiers if tier.example is not None}
        texts.update({helper.file: self._files.read_text(source, helper.file)
                      for tier in architecture.tiers for helper in tier.helpers})
        return {key: with_app(text, EXAMPLE_APP) for key, text in texts.items()}

    def _presets(self) -> dict[str, Any]:
        """The `testing` presets, read once: they ship with xarch and cannot change while it runs."""
        if self._testing is None:
            self._testing = self._files.testing_presets()
        return self._testing

    def _file_types(self, app: str) -> dict[str, FileType]:
        """The kinds of file the docs quote besides the language of the app: those of their data file, read once, and
        the endings of the other languages xarch ships."""
        if self._types is None:
            self._types = file_types_of(self._files.file_types())
        return with_languages(self._types, self._language_presets(), app)

    def default_language(self) -> Language:
        """The language of an app whose profile names none: the first the data files of the languages give, by name."""
        found = self._language_presets()
        return found.get(first_language(found), Language())

    def _language_presets(self) -> dict[str, Language]:
        """The languages xarch ships, read once, each with the names of its standard library, its reserved words and the
        names it binds without an import (see _named)."""
        if self._languages is None:
            self._languages = {name: self._named(language_of(name, document))
                               for name, document in self._files.language_presets().items()}
        return self._languages

    def _named(self, language: Language) -> Language:
        """The language with the names its data file lists, or, for INTERPRETER, the runtime's, the runtime asked then
        and only then; the standard modules the reader is handed are the very set of its standard names."""
        if isinstance(language.standard, StandardLists):
            standard = frozenset(language.standard.modules)
            reserved = frozenset(language.standard.reserved)
            bound = frozenset(language.standard.builtins)
        else:
            standard = self._runtime.standard_library(language.standard)
            reserved = self._runtime.reserved_words(language.standard)
            bound = self._runtime.builtin_names(language.standard)
        checked = replace(language.checked, standard_modules=standard, name=language.name, predefined=bound)
        return replace(language, checked=checked, standard_names=standard, reserved_names=reserved, builtin_names=bound)

    def _load(self, location: str | Path) -> tuple[ArchitectureSource, Architecture]:
        """The source and its architecture; a bundled one is read once, since it cannot change while xarch runs."""
        source = source_of(location, self._files.bundled())
        if source.bundled and source.location in self._bundled:
            return self._bundled[source.location]
        raw = self._files.read(source)
        named, folders = referenced(raw.document)
        files = listing((name for name in named if self._files.has_file(source, name)),
                        {folder: self._files.files_under(source, folder) for folder in folders})
        loaded = source, parse_profile(raw.document, raw.source, files, self._presets(), self._files.bundled(),
                                              self._language_presets())
        if source.bundled:
            self._bundled[source.location] = loaded
        return loaded

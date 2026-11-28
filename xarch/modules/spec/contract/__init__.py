"""What the spec module publishes, each command with the Results it answers: which app folder and which profile are in
force; a profile's skeleton as flat lists of entries, its docs, the files `init` writes, the profile as the checks read
it and where it comes from; checks written as a profile writes them; and what explaining, viewing, checking
and copying a profile found."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from xarch.kernel.source import CommentSpan, Import
from xarch.modules.spec.domain.published import (
    AGAINST,
    BASED_ON,
    CHOICE,
    CLOSEST,
    DEFAULT_APP,
    DEFAULT_TESTS,
    EXAMPLE_APP,
    KINDS,
    LINE,
    LITMUS,
    READS,
    SCORE,
    YES_LINE,
    YES_NO,
    AcceptedPath,
    Counterpart,
    DocFile,
    Entry,
    Eval,
    Held,
    Loosened,
    Origin,
    PathPattern,
    ProjectFile,
)
from xarch.profile_values.capabilities import Shortfall, Supply
from xarch.profile_values.checks import WrittenCheck
from xarch.profile_values.excluded import Excluded
from xarch.profile_values.language import CheckedLanguage
from xarch.profile_values.litmus import Litmus
from xarch.profile_values.placement import AcceptedCycle, AcceptedImport, LeftOut, Repeat, Target
from xarch.profile_values.testing import Fakes, Framework, ScenarioCoverage, StandIns
from xarch.profile_values.tiers import CheckedTier

__all__ = ["CHOICE", "READS", "SCORE", "YES_NO", "Eval", "Held", "KINDS", "ExampleFile", "ExamplesRead", "ExamplesResult",
           "DEFAULT_APP", "DEFAULT_TESTS", "EXAMPLE_APP", "LINE", "YES_LINE", "Entry", "Repeating", "Skeleton", "DocFile", "Docs",
           "ProjectFile", "ProjectFiles",
           "FilesResult", "SkeletonResult", "ProfileResult", "DocsResult", "OriginResult", "PartView",
           "GuardsView", "ProfileView", "ChooseApp", "AppChosen", "ChooseAppResult",
           "SelectProfile", "ProfileSelected", "ProfileRefused",
           "NoProfileChosen", "SelectResult", "Origin", "Loosened", "LITMUS", "BASED_ON", "CLOSEST", "AGAINST",
           "FilesTaken", "Shown", "Symbol", "Explain", "FormatExplained", "KeyExplained", "UnknownKey",
           "ExplainResult", "Need", "ViewProfile", "ProfileViewed", "ViewResult", "CheckProfile", "LOAD", "EXAMPLES",
           "Problem", "ProfileChecked",
           "CheckResult", "KnownProfiles", "KnownResult", "WriteChecks", "ChecksWritten", "NewProfile", "ProfileCreated",
           "NewResult", "Supply", "Shortfall", "Counterpart", "PathPattern"]


@dataclass(frozen=True)
class Repeating:
    """One repeating folder of the layout: word, what one instance is called (the word between `<` and `>` in a
    path); root, the folder holding the instances; entries, what every instance holds."""
    word: str
    root: tuple[str, ...]
    entries: tuple[Entry, ...]


@dataclass(frozen=True)
class Skeleton:
    """The layout as entries: top_level below the app root, with every repeating folder empty; repeating, the
    repeating folders in the order of the profile; and what the layout and the scaffold read of the language of the
    app: how a message names it (title), the file it has stand for each folder, which a folder of the layout holds
    (package_file), how a name private to its folder starts (private), the words no name may be (reserved) and what a
    name may be in it (names, a regular expression); "" for any of them: the language does not say; and whether
    every test of a part sits beside the code it tests (beside, testing.beside), the patterns of a test file's name
    (test_files), and the folders below the tests root whose tests stay there under beside (kept: each tier's folder,
    then the fakes' folder); and the findings of the layout the profile accepts (accepted, structure.accepted); and
    what it says lies with what (counterparts)."""
    top_level: tuple[Entry, ...]
    repeating: tuple[Repeating, ...]
    title: str = ""
    package_file: str = ""
    private: str = ""
    reserved: frozenset[str] = frozenset()
    names: str = ""
    beside: bool = False
    test_files: tuple[str, ...] = ()
    kept: tuple[tuple[str, ...], ...] = ()
    accepted: tuple[AcceptedPath, ...] = ()
    counterparts: tuple[Counterpart, ...] = ()


@dataclass(frozen=True)
class Docs:
    """The project docs of a profile; folders exist because the template files inside them do.

    root: below the folder holding the app, e.g. ("docs", "project")
    """
    root: tuple[str, ...]
    files: tuple[DocFile, ...]


@dataclass(frozen=True)
class ProjectFiles:
    """The files a profile has `init` write beside an app folder, besides the docs, in the profile's order."""
    files: tuple[ProjectFile, ...]


@dataclass(frozen=True)
class PartView:
    """One part of a profile as a check reads it: its name; its path as a pattern, `*` standing for the instance of a
    repeating folder; what it may import besides itself; its role, litmus test, how the docs name it (shown) and why no
    tier tests it; the names it may not use; what each of its files must import one of; the kinds its files may
    define at the top level, each with its settings (holds; empty: every kind); the targets it may use as types only;
    for a part there to be shared, the fewest users each of its public names must have; the imports its
    imports.may does not allow that it accepts, each with why; the entries of its litmus when it is written as a
    list (litmus is then ""); and whether it is optional (`optional: true`)."""
    name: str
    pattern: tuple[str, ...]
    imports_may: tuple[Target, ...]
    role: str = ""
    litmus: str = ""
    shown: str = ""
    untested: str = ""
    uses_never: tuple[tuple[str, ...], ...] = ()
    imports_must: tuple[Target, ...] = ()
    holds: tuple[Held, ...] = ()
    imports_types_only: tuple[Target, ...] = ()
    shared: int | None = None
    imports_accepted: tuple[AcceptedImport, ...] = ()
    litmus_list: tuple[Litmus, ...] = ()
    optional: bool = False


@dataclass(frozen=True)
class GuardsView:
    """The guards a profile switches on, None or False when off: the package-only parts, scenario coverage, no
    comments, stand-ins, the closed tree, the fewest statements of a duplicate, the fewest fields of a twin (and of a
    renamed copy and of a partial one, and the parts whose files translate a pair, which is then no twin), dead code
    (and with it the files no test of their tier reaches, the public names only the tests use, and those of them the
    profile accepts, and those something outside the app calls, each `<file below the app>:<name>`), the parts whose
    forwarding methods are listed, the parts
    whose functions call none of their parameters annotated as callables, and private imports."""
    package_only: tuple[str, ...] = ()
    scenarios: ScenarioCoverage | None = None
    no_comments: bool = False
    stand_ins: StandIns | None = None
    closed_tree: bool = False
    no_duplicates: int | None = None
    no_twins: int | None = None
    no_twins_renamed: int | None = None
    no_twins_subset: int | None = None
    no_twins_translated: tuple[str, ...] = ()
    dead_code: bool = False
    untested: bool = False
    tests_only: bool = False
    tests_only_known: tuple[str, ...] = ()
    tests_only_entry_points: tuple[str, ...] = ()
    pass_through: tuple[str, ...] = ()
    no_callbacks: tuple[str, ...] = ()
    private_imports: bool = False


@dataclass(frozen=True)
class ProfileView:
    """A profile as the checks read it, everything they need already worked out: its parts in order; every folder of
    the layout as a pattern; its tiers in order; the outside packages each part may import (None: unchecked); its
    repeating folders; the guards switched on; the fakes and the test framework (None: none); the excluded folders;
    the project's own advice for a rule, by rule id; the language of the app; the standard-library modules a part
    imports only when its libraries list them, each with why; the keys whose check reads a fact the language
    supplies only partly; the checks the profile writes itself, by id, each as its slots are read (the words of
    the vocabulary in them are the rules module's to read); and what review may send, which no check reads: the path
    patterns below the app of the files it never sends (`review.never`) and the text patterns it hides
    (`review.mask`), each as written; and the line of each part the profile writes one for under
    `evals.placement.lines`, by part (any other part's is LINE); the evals of its own, by id, which review asks
    and rules holds to their examples; and the groups of parts one file cannot tell apart (`evals.placement.alike`),
    each its parts by name, which review reads a file of on the sum of the group's probabilities; and the line at or
    above which review reads an entry of a litmus list as answering yes (YES_LINE unless written: not measured); and
    the groups of the cycles graph the profile accepts (`cycles.accepted`) and the nodes it leaves out of it
    (`cycles.left_out`), each in the order written; and what the profile says lies with what (`counterparts`),
    which `xarch where` names for a path."""
    parts: tuple[PartView, ...]
    folders: tuple[tuple[str, ...], ...] = ()
    tiers: tuple[CheckedTier, ...] = ()
    imports_libraries: dict[str, tuple[str, ...]] | None = None
    repeats: tuple[Repeat, ...] = ()
    guards: GuardsView = GuardsView()
    fakes: Fakes | None = None
    framework: Framework | None = None
    excluded: tuple[Excluded, ...] = ()
    hints: dict[str, str] = field(default_factory=dict)
    language: CheckedLanguage = CheckedLanguage()
    reserved: dict[str, str] = field(default_factory=dict)
    approximate: tuple[Shortfall, ...] = ()
    checks: dict[str, WrittenCheck] = field(default_factory=dict)
    never: tuple[str, ...] = ()
    mask: tuple[str, ...] = ()
    lines: dict[str, float] = field(default_factory=dict)
    evals: dict[str, Eval] = field(default_factory=dict)
    alike: tuple[tuple[str, ...], ...] = ()
    yes_line: float = YES_LINE
    cycles_accepted: tuple[AcceptedCycle, ...] = ()
    cycles_left_out: tuple[LeftOut, ...] = ()
    counterparts: tuple[Counterpart, ...] = ()


@dataclass(frozen=True)
class ChooseApp:
    """Choose the app folder to work on: the one the caller gives, read from the folder start when relative, else the
    one the project around start records, else the default one in start."""
    start: Path
    given: Path | None = None


@dataclass(frozen=True)
class AppChosen:
    app: Path


@dataclass(frozen=True)
class SelectProfile:
    """Choose the architecture for an app folder, given in full, whose project's pyproject.toml may configure it:
    override is a choice the caller makes, tests a tests root the caller gives."""
    app: Path
    override: str | None = None
    tests: Path | None = None


@dataclass(frozen=True)
class ProfileSelected:
    """The architecture in force, as a bundled name or a path, and the tests root chosen: the one asked for, else the
    one configured, else tests/ beside the app folder when there is one (None: none)."""
    name: str
    tests: Path | None = None


@dataclass(frozen=True)
class ProfileRefused:
    """A refusal; reason is safe to show the user as-is."""
    reason: str


@dataclass(frozen=True)
class NoProfileChosen:
    """No profile was asked for and the project configures none, so none is in force; known: the bundled profiles,
    one of which may be asked for."""
    known: tuple[str, ...]


FilesResult = ProjectFiles | ProfileRefused
SkeletonResult = Skeleton | ProfileRefused
ProfileResult = ProfileView | ProfileRefused


@dataclass(frozen=True)
class ExampleFile:
    """A file placement is held to: its path below the app; the part it lies in, by its path ("" for none); its code;
    its imports, as the reader of the profile's language reads them, and where each of its comments lies, as it finds
    them (none of either when it does not parse)."""
    path: str
    part: str
    text: str
    imports: tuple[Import, ...] = ()
    comments: tuple[CommentSpan, ...] = ()


@dataclass(frozen=True)
class ExamplesRead:
    """The files placement is held to: the clean ones, every file of the docs' example projects lying in a part and
    then those `evals.placement.examples.clean` writes; and the flagged ones, those it writes under `flagged`, each
    lying in a part it does not belong in; each in the order of the profile."""
    clean: tuple[ExampleFile, ...]
    flagged: tuple[ExampleFile, ...]


ExamplesResult = ExamplesRead | ProfileRefused
DocsResult = Docs | ProfileRefused
OriginResult = Origin | ProfileRefused
SelectResult = ProfileSelected | NoProfileChosen | ProfileRefused
ChooseAppResult = AppChosen | ProfileRefused


@dataclass(frozen=True)
class FilesTaken:
    """A profile that would be written over files that exist, which are named, in the order written: nothing was
    written."""
    taken: tuple[Path, ...]


@dataclass(frozen=True)
class Shown:
    """One key of the format, as a line: key is its address as a person types it (parts.imports.may), depth how far
    below the keys of the file it sits; read_by the command other than `check` that alone reads it ("" for none)."""
    key: str
    depth: int
    meaning: str
    required: bool
    enforced: bool
    read_by: str = ""


@dataclass(frozen=True)
class Symbol:
    symbol: str
    meaning: str


@dataclass(frozen=True)
class Explain:
    """Explain the format of a profile: the whole of it, or the key at an address such as parts.imports.may."""
    key: str | None = None


@dataclass(frozen=True)
class FormatExplained:
    """The whole format: the keys as a tree (shape), the symbols, and the smallest valid profile (as text)."""
    shape: tuple[Shown, ...]
    symbols: tuple[Symbol, ...]
    smallest: str


@dataclass(frozen=True)
class Need:
    """A fact of the source a key's check reads: its name, what it is, and how the default language's reader supplies
    it (None: it does not supply it, or, when the key is not graded, its data file does not say)."""
    fact: str
    meaning: str
    supply: Supply | None = None


@dataclass(frozen=True)
class KeyExplained:
    """One key: its address as typed, the scope it sits in, what it means and accepts, whether the profile needs it,
    whether `check` enforces it and through which rule ids, an example, what it may be set to from a list xarch ships
    (choices), the keys it holds, the facts of the source its check reads and the language they were graded for, and
    whether that language's data file grades the facts its reader supplies (graded); its own name, what holds it when
    it is set on each of a kind of thing (part or tier, "" for neither), and the facts it needs that the language
    supplies partly or not at all (short); and the command other than `check` that alone reads it (read_by, "" for
    none)."""
    key: str
    where: str
    meaning: str
    accepts: str
    required: bool
    enforced: bool
    rules: tuple[str, ...]
    example: str
    choices: tuple[str, ...]
    keys: tuple[Shown, ...]
    needs: tuple[Need, ...] = ()
    language: str = ""
    graded: bool = False
    name: str = ""
    holder: str = ""
    short: tuple[Shortfall, ...] = ()
    read_by: str = ""


@dataclass(frozen=True)
class UnknownKey:
    """A key the format does not have, with the nearest ones that exist, and the fixed text of the entry of the table
    of retired names at its address ("" when none is there)."""
    key: str
    nearest: tuple[str, ...]
    retired: str = ""


ExplainResult = FormatExplained | KeyExplained | UnknownKey | ProfileRefused


@dataclass(frozen=True)
class ViewProfile:
    """Show a profile at a glance: the profile chosen as `select` does, from target (a bundled name or a path), else
    the one configured for the project holding app."""
    app: Path
    target: str | None = None


@dataclass(frozen=True)
class ProfileViewed:
    """A profile's folder tree (with the role of each folder) and its import table, as text; bundled: it ships with
    xarch; and what only some profiles write, each in the order of the file: the parts marked optional, as the docs
    name them; the counterparts; and the imports each part accepts (imports.accepted), each its part and entry."""
    location: str
    name: str
    tree: str
    imports: str
    bundled: bool
    optional: tuple[str, ...] = ()
    counterparts: tuple[Counterpart, ...] = ()
    accepted: tuple[tuple[str, AcceptedImport], ...] = ()


ViewResult = ProfileViewed | NoProfileChosen | ProfileRefused


@dataclass(frozen=True)
class CheckProfile:
    """Validate a profile without an app: target as for ViewProfile; against, when given, the profile it is compared
    with for this run, a bundled name or a path."""
    app: Path
    target: str | None = None
    against: str | None = None


LOAD, EXAMPLES = "load", "examples"
"""The checks a Problem names: the loader, which finds every problem at once, and the examples' imports."""


@dataclass(frozen=True)
class Problem:
    """One thing wrong with a profile, by the check that found it: load (the loader, every problem at once, which
    includes the files it points to) or examples (an example imports what its part may not). The checks the profile
    writes itself are held to their examples by the module that knows what their words mean."""
    check: str
    text: str


@dataclass(frozen=True)
class ProfileChecked:
    """What validating a profile found, its own checks aside: its problems (none: valid), how many files it points to
    (when it loads), and, when it loads, its origin: how it differs from the profile it is compared with, as
    information."""
    location: str
    problems: tuple[Problem, ...]
    files: int
    origin: Origin | None

    @property
    def ok(self) -> bool:
        return not self.problems


CheckResult = ProfileChecked | NoProfileChosen | ProfileRefused


@dataclass(frozen=True)
class KnownProfiles:
    """The profiles a project knows: the one in force for it, which loads, and the bundled ones."""
    in_force: str
    bundled: tuple[str, ...]


KnownResult = KnownProfiles | NoProfileChosen | ProfileRefused


@dataclass(frozen=True)
class WriteChecks:
    """Write checks as the `checks` of a profile: each under its id, with its examples when it has any."""
    checks: dict[str, WrittenCheck]


@dataclass(frozen=True)
class ChecksWritten:
    """The checks as a profile writes its `checks`, in the format spec reads them."""
    text: str


@dataclass(frozen=True)
class NewProfile:
    """Write a custom profile named name as a copy of the bundled profile source, with every file it points to, in
    folder out (default: architecture/<name>/ beside app, the app folder); nothing is overwritten. cwd is the working
    folder, in full, that a relative app or out is read from."""
    name: str
    source: str
    app: Path
    cwd: Path
    out: Path | None = None


@dataclass(frozen=True)
class ProfileCreated:
    """The copy: its folder, its profile file, every file written (the profile first, paths relative to the folder),
    and the profile file as the project's settings record it, to put it in force."""
    folder: Path
    profile: Path
    files: tuple[str, ...]
    location: str


NewResult = ProfileCreated | FilesTaken | ProfileRefused

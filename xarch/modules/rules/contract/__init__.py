"""What the rules module promises: check an app, its imports, its tests and its structure against a profile; say what a
path is and what code there may do; explain the words a check is written in and the rules a key expands to; and check
a profile without an app, its own checks held to their examples."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from xarch.kernel.source import CommentSpan, Import, Unparsable
from xarch.kernel.violations import Violation
from xarch.modules.rules.domain.published import (
    APPROXIMATE,
    BASELINE,
    DYNAMIC,
    EXCLUDED,
    GUARDS_OFF,
    IN_NO_PART,
    IN_PART,
    IN_PROJECT,
    IN_TESTS,
    INIT_FILES,
    LINKED_OUT,
    NOT_SOURCE,
    NOT_THERE,
    SECTIONS,
    SKIPPED,
    UNGOVERNED,
    UNPLACED,
    UNRESOLVED,
    VACUOUS,
    WEAK,
    AcceptedEdge,
    At,
    BaselineStanding,
    Drift,
    Excused,
    KeyFacts,
    KnownName,
    Loosened,
    Piece,
    Recorded,
    Resemblance,
    Reviewed,
    RuleCeiling,
    Slot,
    Translation,
    Unresolved,
    Weak,
)
from xarch.profile_values.litmus import ALL, ANY, Litmus

__all__ = ["Litmus", "ANY", "ALL",
           "At", "Weak", "Piece", "AcceptedEdge", "Excused", "KnownName", "Translation", "Slot", "KeyFacts", "SECTIONS",
           "BASELINE", "Recorded", "RuleCeiling", "BaselineStanding", "WriteBaseline", "BaselineWritten",
           "WriteBaselineResult",
           "GUARDS_OFF", "UNGOVERNED",
           "INIT_FILES", "SKIPPED", "DYNAMIC", "UNRESOLVED", "Unresolved",
           "WEAK", "APPROXIMATE", "VACUOUS", "UNPLACED", "ChecksCannotRun", "CheckRefused", "OwnCheckView",
           "Drift", "FindingView", "ExcludedView", "UnresolvedView", "EnforcementView", "ReachView", "NearestView", "TierInfoView",
           "PartShown", "CounterpartView", "AcceptedImportView",
           "CoveringTest", "Untested", "InPart", "InStructure", "Ungoverned", "InTests", "Support", "Fake",
           "WhereAnswer", "NotADirectory", "CheckApp", "Partial", "AppChecked",
           "CheckAppResult", "Locate", "Located", "Outside", "LocateResult", "ExplainWords", "NoWords",
           "WordLine", "CategoryShown", "ChecksShown", "WordsShown", "FieldShown", "WordShown", "UnknownWords",
           "WordsResult", "ExplainRule", "RuleShown", "KeyUnset", "NoRuleShown", "RuleResult", "ApproximateView",
           "Loosened", "Resemblance", "Reviewed", "CheckProfile", "ChecksHeld", "ProfileHeld", "ProfileUnloaded",
           "NoProfileChosen", "ProfileCheckResult", "ReadSources", "SourceRead", "SourcesRead", "SourcesResult",
           "KeepFacts", "FactKept", "FileKept", "FactsKept", "KeptResult", "AskHolds", "HoldsOf", "HoldsAsked",
           "HoldsResult",
           "IN_PART", "NOT_THERE", "NOT_SOURCE", "IN_TESTS", "IN_PROJECT", "EXCLUDED", "IN_NO_PART",
           "LINKED_OUT"]


@dataclass(frozen=True)
class FindingView:
    """A finding `--strict` fails on: the key of the enforcement section it is under (one of SECTIONS), and what, in
    words."""
    key: str
    detail: str


@dataclass(frozen=True)
class ExcludedView:
    """A folder the profile leaves out of every check, as shown below the folder holding the app, and why."""
    folder: str
    reason: str


@dataclass(frozen=True)
class ApproximateView:
    """A key whose check reads a fact the language's reader supplies only partly: its address, the fact, what the
    reader misses, and all of it in words."""
    key: str
    fact: str
    note: str
    sentence: str


@dataclass(frozen=True)
class OwnCheckView:
    """A check the profile writes itself, or a counterpart: its id, how many facts (matches of its source) it read in
    the project (none: it passes for want of anything to check), and that in words."""
    id: str
    read: int
    said: str


@dataclass(frozen=True)
class UnresolvedView:
    """An import the reader could not follow, as the enforcement section shows it: the import (its file as shown, its
    first line and its module as the source writes it), and all of it in words."""
    item: Unresolved
    sentence: str


@dataclass(frozen=True)
class EnforcementView:
    """The state of the check's own enforcement, beside its violations, as the enforcement section shows it: the
    files no part governs, and the top folders holding them (each once, in order); the init
    files missing or changed; the skipped tests and dynamic imports; the checks met to the letter only; the findings
    `--strict` fails on; the folders the profile excludes; how the language of the app is named; the keys whose
    check reads a fact the language supplies only partly, each in words; the checks the profile writes itself,
    each with how many facts it read in the project; the public names only the tests use that the profile
    accepts; the pairs of classes no-twins accepts as translations; the imports of the files read that the
    reader could not follow, each in words; the imports the parts accept by imports.accepted; the findings the
    profile's other entries accept (checks.<id>.accepted, structure.accepted, tiers.<tier>.accepted,
    counterparts.<id>.accepted); the counterparts, each with how many matches of its source it read; and the public
    names the profile says something outside the app calls (guards.dead-code.entry_points)."""
    ungoverned: tuple[str, ...] = ()
    ungoverned_folders: tuple[str, ...] = ()
    init_files: tuple[Drift, ...] = ()
    skipped: tuple[At, ...] = ()
    dynamic: tuple[At, ...] = ()
    weak: tuple[Weak, ...] = ()
    strict: tuple[FindingView, ...] = ()
    excluded: tuple[ExcludedView, ...] = ()
    language: str = ""
    approximate: tuple[ApproximateView, ...] = ()
    checks: tuple[OwnCheckView, ...] = ()
    known: tuple[KnownName, ...] = ()
    translated: tuple[Translation, ...] = ()
    unresolved: tuple[UnresolvedView, ...] = ()
    accepted: tuple[AcceptedEdge, ...] = ()
    excused: tuple[Excused, ...] = ()
    baseline: BaselineStanding | None = None
    counterparts: tuple[OwnCheckView, ...] = ()
    entry_points: tuple[KnownName, ...] = ()


@dataclass(frozen=True)
class ReachView:
    """One thing a place may import: a part, its scope (own, any, none), the part as the docs name it, and its folder
    below the project root."""
    part: str
    scope: str
    folder: str
    path: str


@dataclass(frozen=True)
class NearestView:
    """A part near a place no part claims: the part, as the docs name it, and its folder below the project root."""
    part: str
    folder: str
    path: str


@dataclass(frozen=True)
class TierInfoView:
    """A kind of test: its name, and the profile's words for what it proves, may touch and its litmus test, with the
    entries of its litmus when it is written as a list (litmus is then "")."""
    name: str
    proves: str = ""
    may_touch: str = ""
    litmus: str = ""
    litmus_list: tuple[Litmus, ...] = ()


@dataclass(frozen=True)
class PartShown:
    """The part claiming a place, or the one a test mirrors: its name, its name as the docs show it (folder), the
    instance of its repeating folder the place is in ("" for none) and the word one instance is called by, and its
    role and litmus test, with the entries of its litmus when it is written as a list (litmus is then ""), and
    whether it is optional."""
    name: str
    folder: str
    instance: str = ""
    singular: str = ""
    role: str = ""
    litmus: str = ""
    litmus_list: tuple[Litmus, ...] = ()
    optional: bool = False


@dataclass(frozen=True)
class CounterpartView:
    """A counterpart that applies to a place: its id, the path its matches are written by (for) and the path of what
    each needs (has), as the profile writes them, and what the place needs, has with the words of for bound."""
    id: str
    source: str
    has: str
    needs: str


@dataclass(frozen=True)
class AcceptedImportView:
    """An import a part's imports.accepted accepts in a file: what it imports, as the entry writes it, and why."""
    written: str
    why: str


@dataclass(frozen=True)
class CoveringTest:
    """The tier that tests a place and where its test lives: the folder below the project root, the file's name (a
    name pattern when the file is not its own, "" when the place is no source file), and the two as one path."""
    tier: TierInfoView
    folder: str
    file: str
    path: str


@dataclass(frozen=True)
class Untested:
    """No tier tests a place, and the profile says why."""
    reason: str


@dataclass(frozen=True)
class InPart:
    """A place in a part: its path below the folder holding the app and whether it is there now; the part; what its
    code may import, as places and in the docs' words; the outside packages it may import (None: not checked); the
    names it may not use; and what tests it: CoveringTest, Untested, or None when no tier does and the profile says
    nothing."""
    kind: ClassVar[str] = "part"
    path: str
    exists: bool
    part: PartShown
    may_import: tuple[ReachView, ...]
    may_import_text: str
    libraries: tuple[str, ...] | None
    uses_never: tuple[str, ...]
    tested: CoveringTest | Untested | None
    counterparts: tuple[CounterpartView, ...] = ()
    accepted: tuple[AcceptedImportView, ...] = ()


@dataclass(frozen=True)
class InStructure:
    """A folder of the layout no part claims: its path, whether it is there now, and the parts below it."""
    kind: ClassVar[str] = "structure"
    path: str
    exists: bool
    nearest: tuple[NearestView, ...]
    counterparts: tuple[CounterpartView, ...] = ()


@dataclass(frozen=True)
class Ungoverned:
    """A place in no part and no folder of the layout, below a folder the profile excludes, or outside the app and its
    tests: its path, whether it is there now, the parts near it, whether a file there is a violation (None when no
    part is near), and why it is ungoverned when that is not plain ("" for nothing to say)."""
    kind: ClassVar[str] = "ungoverned"
    path: str
    exists: bool
    nearest: tuple[NearestView, ...]
    closed_tree: bool | None
    note: str
    counterparts: tuple[CounterpartView, ...] = ()


@dataclass(frozen=True)
class InTests:
    """A test file, or the folder of one, below the tests root: its path, whether it is there now; the part it mirrors
    (None: none); what it may import, as places and in the docs' words; the parts it may use as types only; the names
    it may not use; its tier (None: it lies in none); whether it may import the fakes and where they live; the one
    folder it may import test code from; why it lies in no tier ("" for nothing to say); and the shared test code it
    may import besides (testing.shared), each a folder ending in / or a file, from the project root."""
    kind: ClassVar[str] = "test"
    path: str
    exists: bool
    mirrors: PartShown | None
    may_import: tuple[ReachView, ...]
    may_import_text: str
    types_only: tuple[str, ...]
    uses_never: tuple[str, ...]
    tier: TierInfoView | None
    may_use_fakes: bool
    fakes_path: str
    code_from: str
    note: str
    shared: tuple[str, ...] = ()
    counterparts: tuple[CounterpartView, ...] = ()


@dataclass(frozen=True)
class Support(InTests):
    """A file below the tests root that is no test, such as a helper: told as a test is."""
    kind: ClassVar[str] = "support"


@dataclass(frozen=True)
class Fake:
    """A test fake: its path, whether it is there now, where the fakes live, the one folder it may import test code
    from, and that it is no test."""
    kind: ClassVar[str] = "fake"
    path: str
    exists: bool
    fakes_path: str
    code_from: str
    note: str
    counterparts: tuple[CounterpartView, ...] = ()


WhereAnswer = InPart | InStructure | Ungoverned | InTests | Fake
"""What a place is and what code there may do, the answer of `xarch where`: one variant per kind of place, each
named by its kind (Support is an InTests)."""


@dataclass(frozen=True)
class NotADirectory:
    root: Path


@dataclass(frozen=True)
class ChecksCannotRun:
    """The checks the profile writes itself cannot run: every problem, each at its address in the profile."""
    problems: tuple[str, ...]


@dataclass(frozen=True)
class CheckRefused:
    """The check cannot run on the profile in force; reason is safe to show the user as-is."""
    reason: str


@dataclass(frozen=True)
class CheckApp:
    """Check the app below root, its imports and its structure, and the tests below tests (None: no tests), against
    the architecture at profile (a bundled name or a path); strict also fails on the enforcement's findings. cwd is the
    working folder, in full, that a relative root or tests folder is read from. against is the profile the command
    line compares the one in force with for this run, which the check itself never reads: with strict it is refused.
    paths, when given, are the files and folders whose violations alone are shown, each read from cwd: every check
    still runs on the whole app and its tests, and the violations of other files are only counted."""
    root: Path
    profile: str
    cwd: Path
    tests: Path | None = None
    strict: bool = False
    against: str | None = None
    paths: tuple[Path, ...] | None = None


@dataclass(frozen=True)
class Partial:
    """A check whose violations were shown for some paths alone: the paths, as given; the checks it skipped, which are
    none, since every check runs on the whole app and its tests; and how many violations of other files it does not
    show."""
    paths: tuple[str, ...]
    elsewhere: int
    skipped: tuple[str, ...] = ()


@dataclass(frozen=True)
class AppChecked:
    """The violations of the source and of the structure, in order of file, then line (a whole file first), then rule;
    the state of the check's enforcement; the profile's own advice by rule id; and whether the check passes: no
    violation and, under strict, no finding of the enforcement. partial, for a check of some paths, says which and
    how many violations of other files are not among violations; ok then reads the violations shown alone."""
    violations: tuple[Violation, ...]
    enforcement: EnforcementView
    hints: dict[str, str]
    ok: bool
    partial: Partial | None = None


CheckAppResult = AppChecked | NotADirectory | ChecksCannotRun | CheckRefused


@dataclass(frozen=True)
class WriteBaseline:
    """Record the violations a whole check of the app below root finds now in its baseline, under the profile, the
    tests below tests (None: no tests), a relative root or tests folder read from cwd: with reset, every one of them,
    in place of what the record held; else, with a record, only lowering it (a key no longer found dropped, a count
    lowered), and with none, every one; with rule, only the violations and the record of that rule, the record of
    every other rule kept as it is."""
    root: Path
    profile: str
    cwd: Path
    tests: Path | None = None
    reset: bool = False
    rule: str = ""


@dataclass(frozen=True)
class BaselineWritten:
    """The baseline written: the file, from the folder holding the app; how many violations it records now, and how
    many it recorded before (None: there was no record); whether it was written afresh (reset); and the one rule it
    wrote ("": every rule)."""
    file: str
    recorded: int
    before: int | None
    reset: bool
    rule: str = ""


WriteBaselineResult = BaselineWritten | NotADirectory | ChecksCannotRun | CheckRefused


@dataclass(frozen=True)
class Locate:
    """Say what the path is and what code there may do. path is given from cwd, from the folder holding app, or from
    app; it may not exist yet. tests is the tests root (None: none), profile the architecture in force."""
    path: Path
    cwd: Path
    app: Path
    profile: str
    tests: Path | None = None


@dataclass(frozen=True)
class Located:
    where: WhereAnswer


@dataclass(frozen=True)
class Outside:
    """The path is not in the project; reason is safe to show the user as-is."""
    reason: str


LocateResult = Located | Outside | ChecksCannotRun | CheckRefused


@dataclass(frozen=True)
class ReadSources:
    """Read the source files at paths, each given as `where` takes a path (from cwd, from the folder holding app, or
    from app); a folder stands for every source file below it but those below a folder the profile excludes. tests is
    the tests root (None: none), profile the architecture in force."""
    paths: tuple[Path, ...]
    cwd: Path
    app: Path
    profile: str
    tests: Path | None = None


@dataclass(frozen=True)
class SourceRead:
    """One file found: how it is shown (below the folder holding the app), where it lies (IN_PART, NOT_THERE,
    NOT_SOURCE, IN_TESTS, IN_PROJECT, EXCLUDED, IN_NO_PART or LINKED_OUT) and the part it lies in ("" for none). A
    file in a part is read: its text, its imports, how it fails to parse (None: it parses), its pieces, as its
    language's reader cuts them (see Piece), and, when a link makes it another file of the app, that file, shown as
    it is ("" when it is itself), and where each of its comments lies, as its language's reader finds them; any other
    holds no text."""
    shown: str
    lies: str
    part: str = ""
    text: str = ""
    imports: tuple[Import, ...] = ()
    error: Unparsable | None = None
    pieces: tuple[Piece, ...] = ()
    target: str = ""
    comments: tuple[CommentSpan, ...] = ()


@dataclass(frozen=True)
class SourcesRead:
    """The files found at the paths, in the order the paths were given, each once."""
    files: tuple[SourceRead, ...]


SourcesResult = SourcesRead | Outside | ChecksCannotRun | CheckRefused


@dataclass(frozen=True)
class KeepFacts:
    """Find what an eval of the profile's own (by its id, asked) reads in files, each a path below the app with its
    text, read as the app's files of a small project, the app being the package named app; profile is the
    architecture in force."""
    profile: str
    app: str
    asked: str
    files: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class FactKept:
    """One thing an eval reads in a file: the first and last lines it spans, as the reader cuts it (its decorators
    included; 0 and 0 for a file whole), and its name (Class.method for a method, "" for a file whole)."""
    first: int
    last: int
    name: str


@dataclass(frozen=True)
class FileKept:
    """What an eval reads in one file given: the file, by its path below the app as given; its imports; each thing
    the eval reads in it, in the order of their lines; and where each of its comments lies, as its language's reader
    finds them."""
    path: str
    imports: tuple[Import, ...]
    facts: tuple[FactKept, ...]
    comments: tuple[CommentSpan, ...] = ()


@dataclass(frozen=True)
class FactsKept:
    """What the eval reads in each file given, in the order given."""
    files: tuple[FileKept, ...]


KeptResult = FactsKept | ChecksCannotRun | CheckRefused


@dataclass(frozen=True)
class AskHolds:
    """Find, for each file given (a path below the app with its text), the parts whose `holds` it would break were it
    to lie there, by the rule `check` runs in each: read as the app's files of a small project, the app being the
    package named app, or, with root (the app folder, given in full), with every other file of the app that `check`
    reads read from there too, so that a class reads as an exception through a class of another file as `check` reads
    it; profile is the architecture in force."""
    profile: str
    app: str
    files: tuple[tuple[str, str], ...]
    root: Path | None = None


@dataclass(frozen=True)
class HoldsOf:
    """One file given: its path below the app, as given, and the parts whose `holds` it would break were it to lie
    there, in the profile's order (its own part among them when it breaks that one, as `check` lists)."""
    path: str
    breaks: tuple[str, ...] = ()


@dataclass(frozen=True)
class HoldsAsked:
    """Each file given, in the order given."""
    files: tuple[HoldsOf, ...]


HoldsResult = HoldsAsked | ChecksCannotRun | CheckRefused




@dataclass(frozen=True)
class ExplainWords:
    """Explain how a check is written (`checks`), a category of its words (`filters`), or one word (`filters.public`);
    an example is a rule of the first of the profiles the project holding the app folder knows (app, given in full;
    None: no example from a profile) that is written with the word."""
    address: str
    app: Path | None = None


@dataclass(frozen=True)
class WordLine:
    """A word in a line: its name and what it means."""
    name: str
    meaning: str


@dataclass(frozen=True)
class CategoryShown:
    """A category of words: its address, what it holds, and its words."""
    name: str
    meaning: str
    words: tuple[WordLine, ...]


@dataclass(frozen=True)
class ChecksShown:
    """How a check is written and read: the sentence it reads as, its slots, the categories of its words, and one
    whole check of a profile, as an example, with the key and the profile it comes from."""
    reading: str
    slots: tuple[Slot, ...]
    categories: tuple[CategoryShown, ...]
    example_key: str
    example_profile: str
    example: str


@dataclass(frozen=True)
class WordsShown:
    """A category of words, each in a line."""
    category: CategoryShown


@dataclass(frozen=True)
class FieldShown:
    """A field a kind of fact carries: its name, what it is, and the filter that must hold for a fact to carry it
    ("" when it always does)."""
    name: str
    meaning: str
    when: str


@dataclass(frozen=True)
class WordShown:
    """One word: its address, category, name and meaning; what it is about (a filter: the file, the fact or what the
    fact reaches), as a word, and as it is said in about_said; the kinds of fact it applies to; the side of the files
    it applies to ("" both); what its value is ("" none); for a kind, its fields, the facts of the source it needs and
    its verb; and an example, a whole check written with the word, with the key and the profile it comes from (""
    when none of them has one)."""
    address: str
    category: str
    name: str
    meaning: str
    about: str = ""
    applies_to: tuple[str, ...] = ()
    side: str = ""
    value: str = ""
    fields: tuple[FieldShown, ...] = ()
    needs: tuple[str, ...] = ()
    verb: str = ""
    example_key: str = ""
    example_profile: str = ""
    example: str = ""
    about_said: str = ""


@dataclass(frozen=True)
class UnknownWords:
    """An address of no word: what was typed and the nearest addresses."""
    typed: str
    nearest: tuple[str, ...]


@dataclass(frozen=True)
class NoWords:
    """An address that names none of the words a check is written in, its first step being neither `checks` nor a
    category of words: what was typed, and the words that read like it (none when none does)."""
    typed: str
    close: tuple[str, ...]


WordsResult = ChecksShown | WordsShown | WordShown | UnknownWords | NoWords | CheckRefused


@dataclass(frozen=True)
class ExplainRule:
    """The rules a key of the profile at location expands to (parts.holds: of every part), as a profile would write
    them as checks of its own."""
    address: str
    profile: str


@dataclass(frozen=True)
class RuleShown:
    """The rules a key expands to in a profile, written as checks, and how many; and the facts of the source they read
    (FACTS of capabilities), in order."""
    address: str
    profile: str
    text: str
    count: int
    needs: tuple[str, ...] = ()


@dataclass(frozen=True)
class KeyUnset:
    """A key the engine expands to rules when a profile sets it, which that profile sets nowhere, and what the format
    says of the key."""
    address: str
    profile: str
    facts: KeyFacts = KeyFacts()


@dataclass(frozen=True)
class NoRuleShown:
    """A key that expands to no rule in that profile, and why (the profile does not set it, it is checked by a check
    of its own, or the profile cannot be read)."""
    address: str
    profile: str
    reason: str


RuleResult = RuleShown | KeyUnset | NoRuleShown


@dataclass(frozen=True)
class CheckProfile:
    """Check a profile without an app: the one target names (a bundled name or a path), else the one configured for
    the project holding the app folder, whose name its own checks' examples are read below; against, when given, the
    profile it is compared with for this run, a bundled name or a path."""
    app: Path
    target: str | None = None
    against: str | None = None


@dataclass(frozen=True)
class ChecksHeld:
    """What holding the checks a profile writes itself to their examples found: every problem, in the profile's
    order, each at its address in the profile (why a check cannot be made, or how one made does not find what its
    examples say; none: each finds something in its flagged code and nothing in its clean code), and how many checks
    the profile writes itself, made or not; and every problem of an eval the profile writes itself, each at its
    address (why it cannot be read, or an example in which it reads nothing), and how many it writes."""
    problems: tuple[str, ...]
    checks: int
    evals: tuple[str, ...] = ()
    asked: int = 0


@dataclass(frozen=True)
class ProfileHeld:
    """A profile that loads, checked: what checking it found before its own checks are held, and what holding them to
    their examples found; ok when neither found a problem."""
    reviewed: Reviewed
    own: ChecksHeld

    @property
    def ok(self) -> bool:
        return not self.reviewed.examples and not self.own.problems and not self.own.evals


@dataclass(frozen=True)
class ProfileUnloaded:
    """A profile that does not load: where it is, and every problem the loader found, each in words."""
    location: str
    problems: tuple[str, ...]


@dataclass(frozen=True)
class NoProfileChosen:
    """No profile is given and none is configured for the project: the profiles it knows, to choose one from."""
    known: tuple[str, ...]


ProfileCheckResult = ProfileHeld | ProfileUnloaded | NoProfileChosen | CheckRefused

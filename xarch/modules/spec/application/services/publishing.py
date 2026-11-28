from __future__ import annotations

from collections.abc import Mapping

from xarch.kernel.placement import EACH
from xarch.modules.spec.application.logic.checked_tier import checked_tier
from xarch.modules.spec.application.logic.docs_files import DOCS_ROOT
from xarch.modules.spec.application.logic.layout_walk import docs_name, folders, walk
from xarch.modules.spec.application.ports.profile_format import ProfileFormat
from xarch.modules.spec.application.services.architecture import ArchitectureService
from xarch.modules.spec.contract import (
    ChecksWritten,
    Docs,
    ExampleFile,
    ExamplesRead,
    GuardsView,
    PartView,
    ProfileView,
    ProjectFiles,
    Repeating,
    Skeleton,
)
from xarch.modules.spec.domain.values import (
    ClosedTree,
    DeadCode,
    Guard,
    NoCallbacks,
    NoComments,
    NoDuplicates,
    NoTwins,
    PackageOnly,
    PassThrough,
    PrivateImports,
)
from xarch.profile_values.checks import WrittenCheck
from xarch.profile_values.testing import ScenarioCoverage, StandIns


class PublishingService:
    """Assembles what spec hands out of a profile: its skeleton, the profile as the checks read it, its project docs
    and the files `init` writes, each raising InvalidArchitecture for a profile that does not load; and checks written
    as a profile writes its `checks`."""

    def __init__(self, architectures: ArchitectureService, form: ProfileFormat):
        self._architectures, self._form = architectures, form

    def skeleton(self, profile: str) -> Skeleton:
        architecture = self._architectures.load(profile)
        language = architecture.language
        optional = [part.path for part in architecture.parts.values() if part.optional]
        repeating = tuple(Repeating(repeat.word, repeat.root,
                                    tuple(walk(architecture.instance_tree(repeat), (),
                                               {path[len(repeat.root) + 1:] for path in optional
                                                if path[:len(repeat.root) + 1] == (*repeat.root, EACH)})))
                          for repeat in architecture.repeats)
        checked = language.checked
        framework = architecture.framework
        kept = (*(tier.folder for tier in architecture.tiers if tier.folder),
                *((architecture.fakes.folder,) if architecture.fakes is not None else ()))
        return Skeleton(top_level=tuple(walk(architecture.top_level_tree(), (), set(optional))), repeating=repeating,
                        title=checked.title, package_file=checked.package_file, private=checked.private,
                        reserved=language.reserved_names, names=language.names,
                        beside=framework is not None and framework.beside,
                        test_files=framework.files if framework is not None else (), kept=kept,
                        accepted=architecture.structure_accepted, counterparts=architecture.counterparts)

    def profile(self, location: str) -> ProfileView:
        architecture = self._architectures.load(location)
        patterns = architecture.patterns()
        parts = tuple(PartView(name, patterns[name], architecture.rules.get(name, ()), part.role, part.litmus,
                               docs_name(architecture, part), part.untested, architecture.uses_never.get(name, ()),
                               part.imports_must, part.holds, part.imports_types_only, part.shared,
                               part.imports_accepted, part.litmus_list, part.optional)
                      for name, part in architecture.parts.items())
        return ProfileView(
            parts=parts, folders=folders(architecture.layout),
            tiers=tuple(checked_tier(architecture, tier) for tier in architecture.tiers),
            imports_libraries=None if architecture.imports_libraries is None else dict(architecture.imports_libraries),
            repeats=architecture.repeats, guards=_guards_view(architecture.guards),
            fakes=architecture.fakes, framework=architecture.framework, excluded=architecture.excluded,
            hints=dict(architecture.hints), language=architecture.language.checked,
            reserved=dict(architecture.reserved), approximate=architecture.approximate,
            checks=dict(architecture.checks), never=architecture.never, mask=architecture.mask,
            lines=dict(architecture.lines), evals=dict(architecture.evals), alike=architecture.alike,
            yes_line=architecture.yes_line, cycles_accepted=architecture.cycles_accepted,
            cycles_left_out=architecture.cycles_left_out, counterparts=architecture.counterparts)

    def examples(self, profile: str) -> ExamplesRead:
        """The files placement is held to, each with its part, imports and comments."""
        clean, flagged = self._architectures.placed(profile)
        language = self._architectures.load(profile).language.name
        return ExamplesRead(*(tuple(ExampleFile(path, part, text, self._architectures.imports(text, language),
                                                self._architectures.comments(text, language))
                                    for path, part, text in files) for files in (clean, flagged)))

    def docs(self, profile: str) -> Docs:
        """Raises InvalidTemplate too, for a template that cannot be filled."""
        return Docs(root=DOCS_ROOT, files=tuple(self._architectures.docs(profile)))

    def files(self, profile: str, app: str, presets: bool = True) -> ProjectFiles:
        return ProjectFiles(tuple(self._architectures.files(profile, app, presets)))

    def checks(self, checks: Mapping[str, WrittenCheck]) -> ChecksWritten:
        return ChecksWritten(self._form.checks(checks))


def _guards_view(guards: tuple[Guard, ...]) -> GuardsView:
    return GuardsView(
        package_only=tuple(p for g in guards if isinstance(g, PackageOnly) for p in g.parts),
        scenarios=next((g for g in guards if isinstance(g, ScenarioCoverage)), None),
        no_comments=any(isinstance(g, NoComments) for g in guards),
        stand_ins=next((g for g in guards if isinstance(g, StandIns)), None),
        closed_tree=any(isinstance(g, ClosedTree) for g in guards),
        no_duplicates=next((g.min_statements for g in guards if isinstance(g, NoDuplicates)), None),
        no_twins=next((g.min_fields for g in guards if isinstance(g, NoTwins)), None),
        no_twins_renamed=next((g.min_renamed for g in guards if isinstance(g, NoTwins)), None),
        no_twins_subset=next((g.min_subset for g in guards if isinstance(g, NoTwins)), None),
        no_twins_translated=next((g.translated for g in guards if isinstance(g, NoTwins)), ()),
        dead_code=any(isinstance(g, DeadCode) for g in guards),
        untested=any(isinstance(g, DeadCode) and g.untested for g in guards),
        tests_only=any(isinstance(g, DeadCode) and g.tests_only for g in guards),
        tests_only_known=next((g.known for g in guards if isinstance(g, DeadCode)), ()),
        tests_only_entry_points=next((g.entry_points for g in guards if isinstance(g, DeadCode)), ()),
        pass_through=next((g.parts for g in guards if isinstance(g, PassThrough)), ()),
        no_callbacks=next((g.parts for g in guards if isinstance(g, NoCallbacks)), ()),
        private_imports=any(isinstance(g, PrivateImports) for g in guards))

"""The reader of TypeScript (a LanguageReader, which SourceTrees hands a profile's reads of TypeScript): parses a file
with tree-sitter's TypeScript grammars, never running it. tree-sitter comes with the extra xarch[typescript], and is
imported only when a file is first read or a text first parsed: SourceTrees lists the files with no parser, and a
reader whose extra is not installed refuses the read, saying how to install it.

A file is read as UTF-8; one that is not UTF-8, or cannot be read, holds why as its unreadable error, worded as every
reader words it. A leading byte-order mark is dropped before the text is parsed, and counts for nothing. A file whose
name ends in .tsx is parsed with the grammar of TSX, which reads JSX elements (and refuses `<T>x`, a cast written so);
every other ending (.ts, .mts, .cts), and a text in no file, with the grammar of TypeScript.

The text's lines are the editor's: a line ends at a line feed, a carriage return and line feed, or a carriage return
alone, and the last line counts though no break ends it (file.lines). A column is counted in characters from 0, never
in tree-sitter's bytes.

A file that does not parse holds as its error the first node tree-sitter marks as an error or as missing, in the order
of the text, at its line from 1: `unexpected "<text>"`, the first line of the error node's first token (a whole
string or template when that token opens one), or `missing "<kind>"`, the kind of token the grammar expected there,
each quoted as a JSON string, so that a quote it holds is escaped. tree-sitter's grammar accepts some text the compiler refuses,
since it is not the compiler's parser (syntax is partial). A file that does not parse holds nothing else.

A comment is each comment node of the tree: its text as written, where it lies (from its first character to past its
last, its last line given when it ends on another), and its marker: `/**` for a doc comment, one opening `/**` with
more than the closing after it (so that `/**/` and `/***/` are block comments), `/*` for any other block, and `//`
for a line comment. Text inside a string or a template literal is never a comment, nor is the shebang line (`#!`).

An import is each statement or call that imports, at its first line, its last given when it spans more, in the order
of the text: `import x from "m"` takes `default`, bound to x (an alias of `default`); `import { a, b as c } from "m"`
takes a and b, b bound to c; `import * as ns from "m"`, `import "m"`, `import x = require("m")` and `export * as ns
from "m"` take the module whole; `export { a } from "m"` takes a, and an alias there is the name it passes a on as;
`export * from "m"` takes every name m makes public, written `*`, but its default export, which it withholds, as tsc
passes on every name but `default`; `import("m")`, and a call `require("m")` where no scope binds require as a value
(as scopes are read below), take the module whole. A call of either whose argument is not a string (or a template with
no substitution) imports what it computes: its module is empty, its text the call as written, and it is unresolved.
Statements written `import type` or `export type` are type-only; in `import { type A, B } from "m"` the names marked
`type` are a second, type-only import at the same line, after the one of the rest, and when every name is marked there
is only that one.
No name an import takes is otherwise withheld: what a file passes on is public.

A specifier written `./`, `../`, `.` or `..` is followed on the file system from the importing file's folder, its
`.` and `..` steps taken as written (never resolving a link), to the first file that is there of: the path as written
when it ends in .ts, .tsx, .mts or .cts; else, for a path ending in the compiled file's ending NodeNext writes, the
files tsc looks for in its place (.js as .ts, .tsx, then .d.ts; .jsx as .tsx; .mjs as .mts, then .d.mts; .cjs as
.cts, then .d.cts); else, the path written with no such ending, it with .ts, .tsx and .d.ts added, then its
index.ts and its index.tsx. A path that names a folder (`.`, `..`, or one ending in `/`) is only its index.ts or
index.tsx. Each place is looked up, never opened. The file found is named as the language names it: no ending (only
the last one: `types.d.ts` is `types.d`), and an index.ts or index.tsx stands for its folder. When the folder the
specifier climbs to is in the importing file's own root, the import is relative: up is how many folders it climbs,
and its module the found file's steps below that folder. When it climbs out of the root, to a file below the root's
folder (the project folder), it is an import from the top: its module the file's steps from the project folder (so a
test's `../../src/core/x.ts` is `src.core.x`, as a Python test names it). One that climbs above the project folder,
finds no file, or is in a text read with no file is unresolved and relative, up how many folders it climbs and its
module the steps it then writes below the folder it climbs to, each `..` taken as written (`./a/../b` is b, and
`../x/../../b` climbs 2 to b), named as the language names a file: a compiled file's ending (.js, .jsx, .mjs, .cjs)
read as the ending of the file it stands for, so that `./gone.js` is gone as `./config.js` is config, a declaration
file's (.d.ts, .d.mts, .d.cts) as the ending of the module it declares (`./gone.d.ts` is gone, not gone.d), no ending
of the language, an index file standing for its folder, any other ending kept (`./styles.css` is styles.css), and a
path naming a folder kept as written.

Any other specifier is bare, and is followed through the project's settings (below), else is an outside package, its
first step the package (a scope and a name joined, `@scope/pkg`) and then each segment after a `/`; a builtin written
without `node:` is written with it when the standard modules the reader is handed hold that form, but for node:sea,
node:sqlite and node:test, which Node has only by that name (a bare `sqlite` or `test` is a package of the registry),
and the import is of the standard library when they hold its first step. A specifier starting `/` is unresolved, its
module the specifier whole, as is one starting `#` that the settings do not follow, and every bare one of a text read
with no file, which has no settings.

The settings that govern a file are read through the file system, below the project folder only, each file once a
read, parsed as JSONC: the nearest tsconfig.json at or above the file's folder, up to the project folder (its
include, files and exclude unread: the nearest config governs every file below it), and the nearest package.json the
same way. A tsconfig's extends, a string or a list, is merged in order, each config over the ones before it and the
extending one last, each of baseUrl and paths whole (paths is never merged entry by entry); a target written as a
path (`./`, `../`, `/`) is read as written, else with .json added; any other is a package, looked for in the
node_modules of the config's folder and of each folder above it, up to the project folder, as written, with .json
added, or, for a package's bare name, its tsconfig.json (a package's exports are not read). A baseUrl, and paths when
no baseUrl is set, are read from the folder of the config that writes them. A bare specifier is then tried, in tsc's
order: against paths, a key written as the specifier over any pattern of one `*`, else the pattern with the longest
prefix before it, each target with `*` replaced by what it matched followed as a relative specifier is (the first
that finds a file wins); against baseUrl alone; a `#` specifier against package.json's imports; one naming the
package's own name against its exports (a target or conditions with no subpath standing for `.`); keys of either
exact or with one `*`, longest prefix first, a target a `./` path followed as a relative specifier is, a name a
package, an array tried in order, and conditions tried in the order the object writes its keys, each of types,
import, node and default taken and any other passed over, the next one tried when a target finds no file, as tsc
walks them (the conditions its NodeNext resolution takes for an ESM import; node is taken under moduleResolution
bundler too, where tsc would pass it over, so such a project's import with a node condition before the one tsc takes
is followed to the node target). A file found is an import of that file, not relative, named by its
steps from the project folder, bound as a relative import that climbs out of its root is. A paths key whose targets
find no file goes on to baseUrl and the steps after it, as tsc does. A specifier an imports key matches but whose
targets find no file (built output, `./dist/x.js`, which the reader cannot map back to its source), one of
the package's own name that its exports do not resolve, and every bare one not of the standard library of a file
whose settings cannot be followed (an extends target not found, a cycle, a settings file that does not parse as JSONC
or holds what tsc does not read, a baseUrl or extends outside the project folder) is unresolved, its module the
specifier whole, never read as a package; the last says why (Import.why): "the settings that govern its file cannot be
followed: ", then the settings file at fault by its path from the project folder and what is wrong with it (that it
does not parse as JSONC, with the parser's message, holds no JSON object, writes a key tsc does not read, extends a
target not found below the project folder or one that extends it in turn, or writes a path outside the project
folder). rootDirs, moduleSuffixes and project references are not read: they change only a relative import whose
file is missing, which is unresolved already. An outside package's exports and typesVersions decide only which of its
files an import reaches, and the checks need only its name. So every import
the reader cannot follow to where tsc would is unresolved, and resolution is exact.

The names an import takes that the file never mentions are kept as unmentioned, by the import's line and the name
taken: a name whose bound name no identifier or type outside an import statement and an export list mentions, and
every name an `export ... from` takes, which binds none in the file. A whole-module import, and `export *`, take none.

A name is read as TypeScript scopes it, through the innermost scope that binds it: a block (a statement block, a
`for` head, a catch clause, a switch body, an enum body), which binds its `let` and `const` declarations and the
functions and classes it declares; a function, arrow, method, or a signature or function type, which binds its
parameters and every `var` of its body; a class, interface or type alias, which binds its type parameters (and a
class or function expression its own name); a namespace (written `namespace`, or with the older keyword), by its
block; then the file. A class body binds no name its methods read, since a member is read only on its object. The
type parameters `infer U` and a mapped type's `[K in ...]` bind no name. `const x = require("m")` binds x to nothing,
since the import it makes binds no name, so a member called on x is no call and reaches no import. A declaration
binds through its whole scope, before it as after it, and a `declare` binds nothing. Each scope binds a name once in
each of two spaces: an interface, a type alias and a type parameter bind a type, a variable, parameter or function a
value, and an import, a class, an enum and a namespace both; a name written where a type is read (`let v: X`) is
looked up among types, any other among values. A name reaches what an import binds it to only when that scope binds
it by the import and nothing else (a second, different binding, or an assignment to it, makes it reach nothing): a
name of the app by the root's name, the steps of the file below the root and the name (from the project folder for an
import written relative that climbs out of the root), bound none of its steps, since a relative import names none of
them from the top; an outside name by its package, the steps below it and the name, each of them bound; a whole
module by its steps alone; an import that is unresolved, nothing. The one declaration followed is a plain rebinding,
`const x = y` or `let x = y` with a bare name on each side: x reaches what y reaches, read from the scope of x
outwards (a ring of them reaching nothing); destructuring is never followed. A name no scope binds that the reader is
handed as one the language binds without an import (the data file's builtins) reaches the global namespace,
("globalThis", name), bound none of its steps, and `globalThis.x` is ("globalThis", "x").

A use is every name read, in code or in a type, called or not, with the chain of members read on it, `a.b.c` once as
the whole chain (`a["b"]`, with a string written whole, reads as `a.b`, and `a!.b` as `a.b`), and the name of a JSX
element (`<Foo />`, `<ui.Button />`; a lowercase one is the platform's own element and no name); a name a declaration
binds, a property's key and a name an assignment rebinds are not read, nor is a name of an export list. A member read
by a computed name on what an import binds (`ns[key]`) is also the use ("globalThis", "Reflect", "get"), bound none,
whose subject is what that object reaches, since that is what the read means. A call's callee records as its subject
what its first argument reaches through an import, when it reaches one.

A call is each call or `new` whose callee reaches what an import binds, a tagged template being no call: its
arguments in order, each what it reaches through an import or None (a literal, `undefined` included, or any other
expression), but those spread (`...xs`), which make it unpacked; its literal arguments as written, each by its place
from 0 up to the first one spread: a string with its quotes, a template with no substitution, a number, a signed
number, true, false, null and undefined; its type arguments (`f<T, U>()`) in order, each what a type name reaches
through an import or None; no keyword argument, since TypeScript passes none by name; and the function of the top
level it sits in, however deep: the outermost function declaration, method of a class, or top-level `const f` whose
value is an arrow or a function expression ("" at the top level). A call whose callee is a member and reaches no
import is a method call by the member's name, with its literals and function as a call holds them, held when the
chain of members it is read on starts from `this` inside a method of a class, or an arrow in one (a function nested
in it, or a method of an object literal, binds `this` anew). A method call on a parameter itself, `p.read()`, is also
a parameter call, and a call of a parameter by its bare name a callback, each only when the nearest scope that binds
the name binds it as a parameter and nothing else, and nothing assigns to it: a callback names the function whose
parameter it is (its own name, else the name of the variable it is the value of, else <anonymous>), is never a
receiver, since TypeScript has none, and is annotated as a callable when its annotation is a function type written in
place or Function, alone, in parentheses or in a union; an alias or an interface that is callable is not read so
(callback is partial).

A file names (named) every name its text mentions: each identifier, type name and property name, an import's and an
export list's included, but the name a declaration declares (a function, class, method, interface, type alias, enum,
namespace or method signature) and the names its parameters bind; a variable's and a property's name are mentioned.

The top level declares, in the order of the text (a top-level `declare` declares nothing, as it binds nothing): a
class for each `class` and `abstract class` (`export default class {}` named `default`), `interface`, and type alias
whose value is an object type, or one wrapped in the type a mark of an immutable record names (`Readonly<{...}>`), at
the line of its keyword. Its bases are a class's `extends` value, then its `implements` types, and an interface's
`extends` types, each without its type arguments, as its import reaches it, else as written when the file binds it
nowhere; a base the file binds other than by an import (a class of its own) is None, named by its name, and one that
is no name is None, named "". A base mark naming a name of globalThis never matches, since a base is never read as
one. Its methods are the methods, accessors and method signatures of its body (`constructor` too), overloads as one at
the first one's line with the last one's return annotation, and for an interface or object type its properties whose
type is a function type, each with its return annotation as written. Its attributes are its properties, the parameters
of its constructor that are properties of the class (written with `private`, `protected`, `public`, `readonly` or
`override`), then the names its methods assign on `this`, in arrows nested in them too; its fields are those of its
properties and parameter properties that carry an annotation, in order, no static one (an attribute only, as a
property with no annotation is), each with its annotation as written. It is an exception when a base is the bare name
of a builtin error (Error, TypeError, RangeError, SyntaxError, ReferenceError, EvalError, URIError, AggregateError)
that the file does not bind, or of a class before it that is one; an interface or object type is never an exception.
It names (named) what the file's named holds of its text, but its own name. It is immutable by the marks handed: a
fields mark when it has a property or parameter property not static and every one of them is written with the mark's
keyword (`readonly`), a type mark when the type its object type is wrapped in reaches the mark's, a base mark when one
of its bases is the mark's, and a decorator mark with no keyword when one of its decorators reaches the mark's
(TypeScript passes no keyword). It is an interface by a keyword mark when its declaration carries the keyword and it
declares a method or a call signature, and by a base mark when one of its bases is the mark's. An interface of fields
only is no interface: TypeScript writes ports and plain data shapes with the same keyword, and counting a shape as a
port would have the checks of ports (dead-code, fakes, stand-ins) report shapes as ports with no fake. An interface is
read by what it declares itself: one that gets its methods only through `extends` declares none. An interface or
object type is a record when it declares no method and no call or construct signature, a class when it has no method
but its constructor. A type alias whose value joins bare type names (`A | B`) is a union; one joining anything else
(literals, `A | ns.B`, `A | B<T>`) is none, as a Python union of anything but bare names is, and no type alias is a
constant. A constant is each name a top-level `const`, `let` or `var` binds (each name of a destructuring), at the
statement's line, each enum, and an `export default` of an expression, named `default`, each with what the file's
named holds of its statement. A function of the top level is each function declaration, overloads as one at the first
one's line, an `export default` function (`default` when it has no name), and a `const f` whose value is an arrow or a
function expression; the methods of a class are functions it owns. The names the top level binds to a function and
nothing else (module_functions) are those a function declaration or such a `const` binds that the file binds no other
way and assigns nowhere. A declaration of the top level is public when an export writes it, or `export { x }`, `export
default x` or `export = x` names it; a member of a class is public unless it is written `private` or `protected`, or
named with `#`; no name is private by a prefix. The pieces of a file are its functions and classes of the top level,
each from its first line (its export and its decorators included) to its last, and the methods of its classes, each
from its first decorator to the end of its last overload, in the order of their first line.

The surface of a file (surface) holds each declaration of the top level that binds a name (each name of a
destructuring, `default` for one written with none and for an exported default expression), in the order of the text,
with whether an export makes it public, by any form, whether it is a shape (an interface, or a type alias of an object
type), since a type matches by its shape and the file's users use it without naming it, and the names its surface
refers to, each of which leads to the declarations of the file that bind it; an augmentation (`declare global {}`,
`declare module "m" {}`) is a public one that binds no name. An ambient declaration (`declare function f(): void`) is
read as what it declares, and a statement that declares nothing (an import, an export of names, an expression) is
none. The surface of a declaration is what it shows its file's users, as tsc's declaration of it would: every type name
it writes and every value name outside a body, since the type tsc infers for a value derives from the names it is
built of, but what it binds itself (its name, a parameter's, a type parameter's, a mapped type's key) and the names its
type parameters bind; of a member of a namespace (`ns.T`), the namespace. So it reads a function's, a method's, an
arrow's and a function expression's type parameters (their constraints and defaults), parameter types, parameter
defaults and return type, each overload's; a class's type parameters, its `extends` and `implements` with their type
arguments, and every member that is not private (written `private`, or named with `#`): a static one, a protected one,
which a subclass in another file uses, an abstract one, an index signature, a field's type and what it holds (an arrow's
signature, a `new Map<K, V>()`'s type arguments); an interface's type parameters, `extends` and whole body; a type
alias's type parameters and whole value (conditional and mapped types, `keyof`, indexed access, tuples, function and
constructor types, `typeof x`, which names x); a variable's annotation and its value: an object or array literal, its
methods' signatures, an `as` or a `satisfies`, a call's or a `new`'s type arguments and the callee it names, a class
expression as a class; an exported default expression as a variable's value; a namespace's exported members, every
member of an ambient one, and an augmentation's every member. An enum shows no type of the file. A body is never read:
a function's, a method's, an arrow's expression, a class's static block, and so a return type or a value's type that
tsc infers from one is not followed, nor is a decorator; an `import("m").T` names another file, which its own surface
answers for. The reader says only what each declaration refers to; what the surface reaches, and which shape that makes
used, the checks work out over it.

A function is read from the declaration that holds its body, the last of its overloads (an interface's method
signature, or an abstract method, has none, and its body is empty, as a Protocol's `...` methods are). Its parameters
are in order, each named as written (a destructuring by its text, a rest parameter without its `...`), with its
annotation as written ("" for none) and a default when it is written `= x` or optional `?`; a `this:` pseudo-parameter
is dropped, and a method that is not static (an interface's too) has `this` first, with no annotation, since the first
of a method is its receiver. Its signature's positional parameters are all of them but the rest one, which is its
star; it has no keyword-only one and no double, as TypeScript passes no argument by name. Its return annotation is as
written, and the names it returns are the identifiers and type names that annotation holds, but the parameter a type
predicate or an `asserts` names (`x is B`, `asserts x`). Its statements are those of its body, nested ones included (a
block in braces being none, nor what a `for` head declares), an arrow's expression body counting as one; the inert
ones are the empty statements and the directive prologue of the body and of each function nested in it
(`"use strict";`). Its blocks are the statements that open one, by the keyword the data file's branching names them
with (`for` for a for, for-in and for-of statement; `else` and `catch` belonging to their `if` and `try`), and its
expressions each conditional expression, recorded as `?`; `&&`, `||` and `??` are no choice. It asserts when a call in
its body, at any depth, is of what node:assert or node:assert/strict exports, imported however; a call of an assertion
library is not read as one (asserts is partial), nor is one of an assert `const assert = require("node:assert")`
binds, since such a `require` binds nothing. Its mentions are every identifier and type name of its body and each
member read there; an object's keys are none. Its named are what the file's named holds of its decorators, of each of
its declarations, overloads included, and of the annotation of the `const` it is the value of
(`const C: FC<Props> = ...`). It is decorated when a decorator is written before it. Its sole call is the one call its
whole body returns or makes, its directives aside, perhaps awaited, or the one an arrow's expression body is: its
callee the chain of names it is (`this` among them), each argument the bare name it passes, `...` before a spread one,
"" for any other, and the members a `return` reads on its result. A method forwards to that call's callee, dotted,
when it has no decorator, is not static, and the call is on a chain of at least two members of `this` that passes each
of its parameters straight on, a rest one as `...args`; a getter, which has no parameter, forwards to a call that
passes none (`get v() { return this.a.b(); }`). Its shape is the reader's own fingerprint, prefixed `typescript:` so
that no other reader's fingerprint equals it: a digest of the tree of its parameters' patterns and of its body, with
comments, semicolons, commas and every type left out (type annotations, type parameters and type arguments, the type
an `as` casts to or a `satisfies` checks against, the declaration of an interface or a type alias) and a parameter's
default too (a default of a destructuring in the body shows), a string by what it holds (not its quotes), the keys a
destructured parameter takes as written, and every local name (a parameter, a name a declaration, a nested function, a
catch clause, a for-in head or an assignment binds in the body) replaced by its number in order of appearance, after
whether it is async and a generator and how many positional parameters and whether a rest one it has; so that
formatting, comments, types and local names do not show, and what it calls, the members it reads, its literals and its
operators do. A body of inert statements alone has no shape.

A function holds the table of the first for-of among its body's own statements, one not nested in another block or
function (a `for await` is none, and a `for` or a for-in before it is passed over), read in the first loop form of the
list the reader reads and tagged with that form's index. That loop holds a table when its head declares plain names
(`const x`, or `const [a, b]` with none nested, defaulted or rest; `let` and `var` too), which are the column names in
order, and it runs over an array literal written in it, or over a bare name the file binds at its top level and the
function does not bind (as a parameter, or by a declaration of its body outside the functions nested in it). The
table's line, and the line of the statement that runs its rows, are the loop's. Its rows are that array's values, or
those of the array a top-level `const` binds the name to when nothing else binds it, each without the parentheses,
`as` or `satisfies` written around it (`[...] as const`); any other value, or a spread among them, leaves the rows
unread. A loop form is read when its columns are `bound`, its row a literal and its id a position: an array with no
spread value is written, its cells the names heading its values (a call's or a `new`'s callee, a bare name, a member's
last name, None for any other) and its id the string at that position (a number is none), by the text it stands for,
its escapes decoded; any other value is not written, and has no id and no cells. A loop that declares other names or runs over
anything else holds no table, and no later loop is tried. Any other form reads no table (no decorator holds one, and
TypeScript passes no argument by keyword), and the next form of the list is still tried.

A file read for tests holds, in the order of their line: a test for each of its functions, a method too, whose name
matches the pattern of a function form of the framework's `testing.declared`, as the Python reader reads one (untitled,
its name and its body the function's); and a test for each call, at any depth (inside another call such as
`describe`'s, in a loop), whose callee an import binds to one of the names a call form lists, of the first such form.
Its title is the argument at the form's title (a negative position counted from the end): a string, or a template
with no substitution, by the text it stands for (its escapes decoded), titled; any other argument, or none, is no title, and the test
still counts, untitled and named "". Its body is the argument at the form's body, read as any function is when it is
an arrow or a function expression (named by its own name, else <anonymous>); with no function there (`test.todo("x")`)
its body is a function with nothing in it, at the call's line. A call of a parameter's method (`t.test(...)`, a
context's sub-test) reaches no import and declares no test. A file read with no form holds no test.

Every walk of the tree is iterative, by tree-sitter's cursor or by a stack that hands each node its parent (tree-sitter
finds a node's parent only by walking down from the root), so that a deeply nested expression never exhausts Python's
stack, nor takes time that grows with the square of its depth.

With a cache folder and the folder of the reader's own code, each file read is kept there, keyed as FsSourceTree keys
it, with the names the language binds without an import too, and with the versions of tree-sitter and its grammars in
the code's digest, along with each place its imports looked up below the project folder and whether a file was
there, and each settings file looked for or read for it with the digest of its text (none when it was not there): a
file read again whose text is the same, read the same way, by the same code, whose imports find the same and whose
settings files hold the same, is not parsed again.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from importlib import metadata
from pathlib import Path
from typing import Any

from xarch.kernel.logic.placement import module_steps, name_matches
from xarch.kernel.placement import Marks
from xarch.kernel.source import Import, Unparsable
from xarch.modules.rules.adapters.read_cache import Looked, ReadCache
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.modules.rules.domain.parsed import (
    Call,
    Callback,
    Class,
    Comment,
    Constant,
    Function,
    Method,
    MethodCall,
    Parameter,
    ParameterCall,
    Row,
    Signature,
    SoleCall,
    SourceFile,
    Surface,
    Table,
    Test,
    Union,
    Use,
)
from xarch.modules.rules.domain.published import CLASS, FUNCTION, METHOD, Piece
from xarch.platform.filesystem import FileSystem
from xarch.platform.jsonc import JsoncReader
from xarch.profile_values.language import InterfaceMark, RecordMark
from xarch.profile_values.testing import Place, TableForm, TestForm

MISSING = ("needs its reader, which is not installed: install xarch with the extra, "
           "`uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'` or "
           "`pip install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'`")
"""Why a TypeScript profile is refused when the extra that brings tree-sitter is not installed."""
TSX = ".tsx"
"""The ending of a file parsed with the grammar of TSX."""
_QUOTED = ("string", "template_string")
"""The nodes whose opening token is read with the whole node, so that an error at one quotes what it holds."""
_BREAK = re.compile(r"\r\n|\r|\n")
"""What ends a line, as an editor reads it."""
ENDINGS = (".ts", ".tsx", ".mts", ".cts")
"""The endings of a file the reader reads."""
INDEX = ("index.ts", "index.tsx")
"""The files that stand for the folder holding them, in the order a folder's import looks for them."""
_MARKS = Marks(ENDINGS, INDEX)
"""How the language names a file it finds: no ending, and an index file is its folder."""
_COMPILED = {".js": (".ts", ".tsx", ".d.ts"), ".jsx": (".tsx",), ".mjs": (".mts", ".d.mts"),
             ".cjs": (".cts", ".d.cts")}
"""The ending a compiled file carries, which NodeNext writes in an import, with the endings of the files it may be
compiled from or declared by, in the order tsc looks for them."""
_DECLARATIONS = {".d.ts": ".ts", ".d.mts": ".mts", ".d.cts": ".cts"}
"""The ending a declaration file carries, with the ending of the source file it declares."""
_PREFIXED = frozenset({"node:sea", "node:sqlite", "node:test"})
"""The builtins Node has only by their node: name: written without it, each is a package of the registry."""
_ADDED = (".ts", ".tsx", ".d.ts")
"""The endings added, in order, to a path an import writes with none."""
_CONDITIONS = frozenset({"types", "import", "node", "default"})
"""The conditions of a target of package.json's imports or exports that are taken, each in the order the object
writes it: those tsc's NodeNext resolution takes for an ESM import."""
_TSCONFIG, _PACKAGE = "tsconfig.json", "package.json"
"""The settings files that govern a file: the nearest of each at or above its folder, up to the project folder."""
_UNPASSED = frozenset({"default"})
"""The names `export * from` withholds: it passes on every name the file it names exports but its default export, as
tsc does."""
_UNFOLLOWED = "the settings that govern its file cannot be followed: "
"""How the reader begins to say why a bare import of a file whose settings cannot be followed is unresolved."""
_MENTIONS = frozenset({"identifier", "type_identifier", "shorthand_property_identifier"})
"""The nodes that mention a name."""
_NAMED = _MENTIONS | {"property_identifier", "shorthand_property_identifier_pattern"}
"""The nodes whose text is a name the file mentions (named)."""
_NAMING = frozenset({"function_declaration", "generator_function_declaration", "function_signature",
                     "function_expression", "generator_function", "class_declaration", "abstract_class_declaration",
                     "class", "method_definition", "method_signature", "abstract_method_signature",
                     "interface_declaration", "type_alias_declaration", "enum_declaration"})
"""The declarations whose name field names what they declare, which the file does not count as mentioned."""
_GLOBAL = "globalThis"
"""The namespace a name the language binds without an import is read in, and the name that reads it."""
_REFLECTED = (_GLOBAL, "Reflect", "get")
"""What a member read by a computed name of what an import binds is a use of, as the data file's dynamic_attributes
names it."""
_ANONYMOUS = "<anonymous>"
"""The name of a function written with none, as Node names it in a stack trace."""
_VALUE, _TYPE = 0, 1
"""The two spaces a scope binds a name in, values and types."""
_BOTH = (_VALUE, _TYPE)
"""Both spaces, for what binds a name as a value and as a type (an import, a class, an enum, a namespace)."""
_FUNCTIONS = frozenset({"function_declaration", "generator_function_declaration", "function_expression",
                        "generator_function", "arrow_function", "method_definition", "function_signature",
                        "method_signature", "abstract_method_signature", "call_signature", "construct_signature",
                        "function_type", "constructor_type"})
"""The nodes that bind their parameters, and the `var` declarations of their body, in a scope of their own."""
_DECLARED = frozenset({"function_declaration", "generator_function_declaration"})
"""The functions declared as statements, which bind their name in the block they are in."""
_EXPRESSIONS = frozenset({"arrow_function", "function_expression", "generator_function"})
"""The functions written as expressions, named after the variable they are the value of."""
_THIS = frozenset({"function_declaration", "generator_function_declaration", "function_expression",
                   "generator_function"})
"""The functions that bind `this` anew, so that a method's `this` does not reach into them."""
_BLOCKS = frozenset({"statement_block", "for_statement", "for_in_statement", "catch_clause", "switch_body",
                     "enum_body"})
"""The nodes that bind their `let` and `const` declarations, and the functions and classes they declare, in a scope
of their own."""
_GENERIC = frozenset({"class_declaration", "abstract_class_declaration", "class", "interface_declaration",
                      "type_alias_declaration"})
"""The declarations that bind their type parameters, and a class expression its own name, in a scope of their own."""
_CLASSES = frozenset({"class_declaration", "abstract_class_declaration", "enum_declaration"})
"""The declarations that bind their name as a value and as a type in the block they are in, beside a namespace (see
_namespace)."""
_TYPES = frozenset({"interface_declaration", "type_alias_declaration"})
"""The declarations that bind their name as a type alone in the block they are in."""
_LITERALS = frozenset({"string", "number", "true", "false", "null", "undefined"})
"""The nodes of a literal written whole."""
_CHAINS = frozenset({"member_expression", "subscript_expression", "non_null_expression"})
"""The nodes a chain of members on a name is made of."""
_DECIMAL = re.compile(r"0|[1-9][0-9]*")
"""A whole number written in decimal digits alone, which names the member its digits spell."""
_ESCAPE = re.compile(r"\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|\r\n|[\s\S])")
"""An escape of a string: a backslash and what follows it."""
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0", "\n": "", "\r\n": "",
            "\r": "", "\u2028": "", "\u2029": ""}
"""What an escape that is no code point stands for; any other stands for the character escaped."""


class TreeSitterSourceTree:
    """The TypeScript files below a root read parsed by tree-sitter, with the parsers grammars builds (None: its own,
    from the extra); with a cache folder and the folder of the reader's own code, what is read is kept there as
    FsSourceTree keeps it."""

    LANGUAGE = "typescript"

    def __init__(self, fs: FileSystem, reads: ReadCache, jsonc: JsoncReader,
                 grammars: Callable[[], tuple[Any, Any]] | None = None):
        self._fs, self._reads, self._jsonc, self._grammars = fs, reads, jsonc, grammars or self.grammars
        self._parsers: tuple[Any, Any] | None = None
        self._version: str | None = None

    def read(self, root: Path, paths: list[tuple[str, ...]], tables: tuple[TableForm, ...] = (),
             immutable: tuple[RecordMark, ...] = (), interface: tuple[InterfaceMark, ...] = (), *,
             standard: frozenset[str], private: str, special: str, declared: tuple[TestForm, ...] = (),
             globals: tuple[tuple[str, ...], ...] = (), language: str = "",
             predefined: frozenset[str] = frozenset()) -> list[SourceFile]:
        """Each file below root, read as UTF-8 and parsed; one that is not UTF-8, or cannot be read, holds why as its
        error, as one that does not parse does. Refused when the extra is not installed."""
        parsers = self._loaded()
        handed = (tables, immutable, interface, tuple(sorted(standard)), private, special, declared, globals,
                  tuple(sorted(predefined)))

        settings = _Settings(self._fs, root.parent, self._jsonc)

        def parse(name: str, path: tuple[str, ...], text: str) -> tuple[SourceFile, Looked]:
            folder = (root.name, *path[:-1])
            governing = settings.governing(folder)
            places = _Places(folder, root.parent, self._fs, {}, governing)
            read = _parsed(name, path, text, parsers[1] if path[-1].endswith(TSX) else parsers[0], standard, places,
                           predefined, immutable, interface, tables, declared)
            return read, (*(places.seen or {}).items(), *governing.read)

        return self._reads.read(self.LANGUAGE, root, paths, handed, self.version(), parse,
                                _Places((), root.parent, self._fs).exists, settings.digest)

    def version(self) -> str:
        """A digest of the reader's own code, every source file below its folder by path and content, and of the
        versions of tree-sitter and its grammars."""
        if self._version is None:
            self._version = self._reads.code_digest("*.py", (
                f"tree-sitter {metadata.version('tree-sitter')}",
                f"tree-sitter-typescript {metadata.version('tree-sitter-typescript')}"))
        return self._version

    def parsed(self, text: str, standard: frozenset[str], *, private: str, special: str,
               immutable: tuple[RecordMark, ...] = (), interface: tuple[InterfaceMark, ...] = (), language: str = "",
               predefined: frozenset[str] = frozenset()) -> SourceFile:
        return _parsed("", (), text, self._loaded()[0], standard, predefined=predefined, immutable=immutable,
                       interface=interface)

    @staticmethod
    def grammars() -> tuple[Any, Any]:
        """A parser of TypeScript and one of TSX, imported only now: ImportError when the extra is not installed."""
        from tree_sitter import Language, Parser
        from tree_sitter_typescript import language_tsx, language_typescript
        return Parser(Language(language_typescript())), Parser(Language(language_tsx()))

    def _loaded(self) -> tuple[Any, Any]:
        """The parsers of TypeScript and of TSX, built at the first read or parse; refused when the extra that brings
        tree-sitter is not installed."""
        if self._parsers is None:
            try:
                self._parsers = self._grammars()
            except ImportError as e:
                raise ReaderUnavailable(self.LANGUAGE, MISSING) from e
        return self._parsers


class _Text:
    """The text as parsed, and where a byte of it lies as an editor counts: its line from 1 and its column in
    characters from 0."""

    def __init__(self, text: str):
        self.text = text
        self.data = text.encode("utf-8")
        self._starts = None if len(self.data) == len(text) else list(_char_starts(text))
        self._lines = [0, *(match.end() for match in _BREAK.finditer(text))]

    def char(self, byte: int) -> int:
        """The character the byte at that offset belongs to, or ends before."""
        return byte if self._starts is None else bisect.bisect_left(self._starts, byte)

    def place(self, byte: int) -> tuple[int, int]:
        """The line, from 1, and the column, in characters from 0, of the byte at that offset."""
        char = self.char(byte)
        line = bisect.bisect_right(self._lines, char)
        return line, char - self._lines[line - 1]

    def lines(self) -> int:
        """How many lines it holds, the last one counted though no break ends it."""
        return len(self._lines) - (1 if self._lines[-1] == len(self.text) else 0)


def _char_starts(text: str) -> Iterable[int]:
    """The offset in bytes at which each character of the text starts in UTF-8."""
    offset = 0
    for character in text:
        yield offset
        offset += len(character.encode("utf-8"))


@dataclass(frozen=True)
class _Places:
    """Where a file read below a root lies, so that its relative imports can be followed: the steps of its folder from
    the project folder (the root's folder), the root's name first, the project folder, and the file system the places
    below it are looked up on; what each look-up answers is noted in seen, when there is one."""
    folder: tuple[str, ...]
    project: Path
    fs: FileSystem
    seen: dict[tuple[str, ...], bool] | None = field(default=None, compare=False)
    settings: _Governing | None = field(default=None, compare=False)

    def exists(self, steps: tuple[str, ...]) -> bool:
        """Whether steps below the project folder name a file; a place the file system cannot look up is not there."""
        try:
            there = bool(steps) and self.fs.is_file(self.project.joinpath(*steps))
        except OSError:
            there = False
        if self.seen is not None:
            self.seen[steps] = there
        return there

    def file(self, folder: tuple[str, ...], written: str) -> tuple[str, ...] | None:
        """The file a path written relative to a folder (steps from the project folder) names, looked for as a
        relative specifier's is; None when there is none, or it climbs above the project folder."""
        at = _joined(folder, written)
        if at is None:
            return None
        return next((steps for steps in _candidates(at, written.split("/")[-1] in ("", ".", "..")) if self.exists(steps)),
                    None)


@dataclass(frozen=True)
class _Options:
    """What a tsconfig and the configs it extends set that decides what a bare import names: baseUrl, as steps from
    the project folder, and paths, each key with its targets, read from paths_from, the folder of the config that
    writes them, when no baseUrl is set; None for each that none of them sets."""
    base: tuple[str, ...] | None = None
    paths: tuple[tuple[str, tuple[str, ...]], ...] | None = None
    paths_from: tuple[str, ...] = ()

    def over(self, later: _Options) -> _Options:
        """These options with what a later config sets put over them, each key whole."""
        return _Options(later.base if later.base is not None else self.base,
                        later.paths if later.paths is not None else self.paths,
                        later.paths_from if later.paths is not None else self.paths_from)


@dataclass(frozen=True)
class _Governing:
    """The settings that govern a file's imports: the options of the nearest tsconfig; the nearest package.json, as
    read, and its folder; why they cannot be followed, naming the file at fault (broken, empty when they can be); and
    every settings file looked for or read to know them, by its steps from the project folder, with the digest of its
    text, None when it is not there."""
    options: _Options = _Options()
    package: dict = field(default_factory=dict)
    package_folder: tuple[str, ...] = ()
    broken: str = ""
    read: tuple[tuple[tuple[str, ...], str | None], ...] = ()


class _Unfollowable(Exception):
    """The settings cannot be followed: a file of the extends chain is not there, does not parse as JSONC or holds
    what tsc does not read, or the chain extends a file it extends from; its message says which file, and why."""


class _Settings:
    """The settings files of a project, each read once, below the project folder only (a package an extends names is
    found below it, in node_modules), JSONC parsed by jsonc."""

    def __init__(self, fs: FileSystem, project: Path, jsonc: JsoncReader):
        self._fs, self._project, self._jsonc = fs, project, jsonc
        self._contents: dict[tuple[str, ...], bytes | None] = {}
        self._governing: dict[tuple[str, ...], _Governing] = {}

    def digest(self, steps: tuple[str, ...]) -> str | None:
        """The digest of the text of the file at steps below the project folder, None when it is not there."""
        content = self._content(steps)
        return None if content is None else hashlib.sha256(content).hexdigest()

    def governing(self, folder: tuple[str, ...]) -> _Governing:
        """The settings that govern a file in folder, its steps from the project folder."""
        if folder not in self._governing:
            noted: dict[tuple[str, ...], str | None] = {}
            try:
                options = self._options(folder, noted)
                package, at = self._package(folder, noted)
                found = _Governing(options, package, at)
            except _Unfollowable as e:
                found = _Governing(broken=str(e))
            self._governing[folder] = replace(found, read=tuple(noted.items()))
        return self._governing[folder]

    def _content(self, steps: tuple[str, ...]) -> bytes | None:
        """What the file at steps holds, None when no file is there; one that cannot be read holds nothing, which
        does not parse."""
        if steps not in self._contents:
            path = self._project.joinpath(*steps)
            try:
                self._contents[steps] = self._fs.read_bytes(path) if steps and self._fs.is_file(path) else None
            except OSError:
                self._contents[steps] = b""
        return self._contents[steps]

    def _document(self, steps: tuple[str, ...], noted: dict[tuple[str, ...], str | None]) -> dict | None:
        """The object a settings file holds, noting its digest; None when it is not there."""
        noted[steps] = self.digest(steps)
        content = self._content(steps)
        if content is None:
            return None
        try:
            document = self._jsonc.read(content.decode("utf-8"))
        except ValueError as e:
            raise _Unfollowable(f"{_shown(steps)} does not parse as JSONC: {e}") from e
        if not isinstance(document, dict):
            raise _Unfollowable(f"{_shown(steps)} holds no JSON object")
        return document

    def _options(self, folder: tuple[str, ...], noted: dict[tuple[str, ...], str | None]) -> _Options:
        """The options of the nearest tsconfig at or above folder, up to the project folder; none with no tsconfig."""
        for depth in range(len(folder), -1, -1):
            steps = (*folder[:depth], _TSCONFIG)
            document = self._document(steps, noted)
            if document is not None:
                return self._config(steps, document, (steps,), noted)
        return _Options()

    def _config(self, steps: tuple[str, ...], document: dict, chain: tuple[tuple[str, ...], ...],
                noted: dict[tuple[str, ...], str | None]) -> _Options:
        """The options of the config at steps: those of each config it extends, in order, each later one over the
        ones before, then its own over them."""
        extends = document.get("extends")
        targets = [extends] if isinstance(extends, str) else [] if extends is None else extends
        if not isinstance(targets, list) or not all(isinstance(target, str) for target in targets):
            raise _Unfollowable(f"{_shown(steps)} writes an extends that is no string or list of strings")
        options = _Options()
        for target in targets:
            found = self._extended(steps, target, noted)
            if found in chain:
                raise _Unfollowable(f"{_shown(steps)} extends {json.dumps(target)}, which extends it in turn")
            options = options.over(self._config(found, self._document(found, noted) or {}, (*chain, found), noted))
        return options.over(self._own(steps, document.get("compilerOptions", {})))

    def _own(self, config: tuple[str, ...], options: Any) -> _Options:
        """The baseUrl and paths the config at steps config writes, each read from its folder."""
        if not isinstance(options, dict):
            raise _Unfollowable(f"{_shown(config)} writes compilerOptions that are no object")
        base, paths = options.get("baseUrl"), options.get("paths")
        if base is not None and not isinstance(base, str):
            raise _Unfollowable(f"{_shown(config)} writes a baseUrl that is no string")
        if paths is not None and not (isinstance(paths, dict) and all(
                isinstance(targets, list) and all(isinstance(target, str) for target in targets)
                for targets in paths.values())):
            raise _Unfollowable(f"{_shown(config)} writes paths that are not lists of strings by key")
        return _Options(None if base is None else self._from(config, base),
                        None if paths is None else tuple((key, tuple(targets)) for key, targets in paths.items()),
                        config[:-1])

    def _from(self, config: tuple[str, ...], written: str) -> tuple[str, ...]:
        """The steps from the project folder of a path the config at steps config writes, relative to its folder or
        absolute; one outside the project folder cannot be followed."""
        path, folder = Path(written), config[:-1]
        if path.is_absolute():
            if not path.is_relative_to(self._project):
                raise _Unfollowable(f"{_shown(config)} writes {json.dumps(written)}, which lies outside the project "
                                    "folder")
            folder, written = (), path.relative_to(self._project).as_posix()
        at = _joined(folder, written)
        if at is None:
            raise _Unfollowable(f"{_shown(config)} writes {json.dumps(written)}, which lies outside the project folder")
        return at

    def _extended(self, config: tuple[str, ...], target: str, noted: dict[tuple[str, ...], str | None]
                  ) -> tuple[str, ...]:
        """The config an extends written in the config at steps config names: a path, as written or with .json added;
        a package, in the node_modules of its folder or of a folder above it up to the project folder, as written,
        with .json added, or, for a package's bare name, its tsconfig.json."""
        folder = config[:-1]
        missing = f"{_shown(config)} extends {json.dumps(target)}, which is not found below the project folder"
        if target in (".", "..") or target.startswith(("./", "../", "/")):
            at = self._from(config, target)
            if not at:
                raise _Unfollowable(missing)
            candidates = [at, (*at[:-1], f"{at[-1]}.json")]
        else:
            segments = tuple(segment for segment in target.split("/") if segment)
            bare = len(segments) == (2 if target.startswith("@") else 1)
            candidates = []
            for depth in range(len(folder), -1, -1):
                at = (*folder[:depth], "node_modules", *segments)
                candidates += [at, (*at[:-1], f"{at[-1]}.json")] + ([(*at, _TSCONFIG)] if bare else [])
        for steps in candidates:
            noted[steps] = self.digest(steps)
            if self._content(steps) is not None:
                return steps
        raise _Unfollowable(missing)

    def _package(self, folder: tuple[str, ...], noted: dict[tuple[str, ...], str | None]
                 ) -> tuple[dict, tuple[str, ...]]:
        """The nearest package.json at or above folder, up to the project folder, and its folder; none, read at the
        project folder, when there is none."""
        for depth in range(len(folder), -1, -1):
            document = self._document((*folder[:depth], _PACKAGE), noted)
            if document is not None:
                return document, folder[:depth]
        return {}, ()


def _shown(steps: tuple[str, ...]) -> str:
    """A settings file as the reader names it in why an import is unresolved: its path from the project folder."""
    return "/".join(steps)


def _parsed(name: str, path: tuple[str, ...], text: str, parser: Any, standard: frozenset[str],
            places: _Places | None = None, predefined: frozenset[str] = frozenset(),
            immutable: tuple[RecordMark, ...] = (), interface: tuple[InterfaceMark, ...] = (),
            forms: tuple[TableForm, ...] = (), declared: tuple[TestForm, ...] = ()) -> SourceFile:
    source = _Text(text.removeprefix("\ufeff"))
    tree = parser.parse(source.data)
    error = _error(tree.root_node, source) if tree.root_node.has_error else None
    if error is not None:
        return SourceFile(name, path, (), error=error)
    nodes = list(_nodes(tree.root_node))
    reading = _Reading(source, standard, places)
    reading.walk(tree.root_node)
    read = reading.read(predefined)
    declaring = _Declaring(source, reading.module, predefined, immutable, interface, read.reached, forms)
    found = declaring.read(tree.root_node)
    mentioned = _mentioned(nodes, source)
    return SourceFile(name, path, read.imports, _comments(tree.root_node, source), found.functions,
                      found.unions, calls=read.calls, classes=found.classes, uses=read.uses,
                      parameter_calls=read.parameter_calls, module_functions=found.module_functions,
                      named=_named(nodes, source), callbacks=read.callbacks, method_calls=read.method_calls,
                      constants=found.constants,
                      unmentioned=frozenset(key for key, bound in reading.taken if bound not in mentioned),
                      pieces=found.pieces, tests=declaring.tests(nodes, found.functions, declared), lines=source.lines(),
                      exported=_renamed(tree.root_node, source), surface=found.surface)


def _nodes(root: Any) -> Iterable[Any]:
    """Every node below root, root first, in the order of the text, by a cursor and never by recursion."""
    cursor = root.walk()
    while True:
        yield cursor.node
        if cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return


def _error(root: Any, source: _Text) -> Unparsable | None:
    """The first node marked as an error or as missing, in the order of the text, as the file's error; what it found
    is the error's first token (a whole string or template when the token opens one), its first line, quoted as a
    JSON string so that a quote in it is escaped."""
    for node in _nodes(root):
        if node.is_missing:
            return Unparsable(source.place(node.start_byte)[0], f"missing {json.dumps(node.type, ensure_ascii=False)}")
        if node.is_error:
            leaf = node
            while leaf.child_count:
                leaf = leaf.children[0]
            if leaf.parent is not None and leaf.parent.type in _QUOTED:
                leaf = leaf.parent
            written = source.data[leaf.start_byte:leaf.end_byte].decode("utf-8", errors="replace")
            found = next((line.strip() for line in written.splitlines() if line.strip()), leaf.type)
            return Unparsable(source.place(node.start_byte)[0], f"unexpected {json.dumps(found, ensure_ascii=False)}")
    return None


def _comments(root: Any, source: _Text) -> tuple[Comment, ...]:
    """Each comment node, its text as written, where it lies, its marker and whether it is a doc comment."""
    found: list[Comment] = []
    for node in _nodes(root):
        if node.type != "comment":
            continue
        text = source.text[source.char(node.start_byte):source.char(node.end_byte)]
        (line, column), (last, end) = source.place(node.start_byte), source.place(node.end_byte)
        doc = text.startswith("/**") and text[3:] not in ("/", "*/")
        marker = "/**" if doc else "/*" if text.startswith("/*") else "//"
        found.append(Comment(line, text, column, end, last if last != line else 0, marker, doc))
    return tuple(found)


def _written(node: Any, source: _Text) -> str:
    """The text of a node as written."""
    return source.text[source.char(node.start_byte):source.char(node.end_byte)]


def _span(node: Any, source: _Text) -> tuple[int, int]:
    """The line a node starts on, and the line it ends on when that is another (else 0)."""
    line, last = source.place(node.start_byte)[0], source.place(node.end_byte)[0]
    return line, last if last != line else 0


def _marked(node: Any) -> bool:
    """Whether a statement or a specifier is marked `type`, by the keyword and not by a name that is spelled so."""
    return _keyword(node, "type")


def _keyword(node: Any, word: str) -> bool:
    """Whether a node is written with the keyword among its own tokens, and not by a name that is spelled so."""
    return any(not child.is_named and child.type == word for child in node.children)


def _calls_import(node: Any, source: _Text) -> bool:
    """Whether a call is of `import(...)` or of a bare `require(...)`."""
    callee = node.child_by_field_name("function")
    return callee is not None and (callee.type == "import" or (callee.type == "identifier"
                                                                and _written(callee, source) == "require"))


def _statement(node: Any, source: _Text, standard: frozenset[str], places: _Places | None,
               taken: list[tuple[tuple[int, str], str]], binds: list[tuple[str, _Path | None]]) -> list[Import]:
    """The imports one import or `export ... from` statement makes, noting each name it takes in taken, and in binds
    each name it binds with what it reaches (None for an import that cannot be followed)."""
    clause = next((child for child in node.named_children if child.type == "import_require_clause"), None)
    specifier = (clause or node).child_by_field_name("source")
    if specifier is None:
        return []
    line, last = _span(node, source)
    written = _written(specifier, source)[1:-1]
    target = _target(written, standard, places)
    typed = _marked(node)
    base = _reached_by(target, places)
    if clause is not None:
        binds += [(_written(child, source), base) for child in clause.named_children if child.type == "identifier"]

    def made(names: tuple[str, ...] | None, aliases: tuple[tuple[str, str], ...] = (), type_only: bool = typed,
             every: bool = False) -> Import:
        return Import(line, target.module, names, target.relative, target.up, target.standard, written, every, last,
                      target.unresolved, _UNPASSED if every else frozenset(), type_only=type_only, aliases=aliases,
                      why=target.why)

    whole: list[Import] = []
    named: list[tuple[str, str, bool]] = []
    exporting = node.type == "export_statement"
    for child in node.named_children:
        if child.type == "import_clause":
            for part in child.named_children:
                if part.type == "identifier":
                    named.append(("default", _written(part, source), False))
                elif part.type == "namespace_import":
                    whole.append(made(None))
                    binds += [(_written(child, source), base) for child in part.named_children
                              if child.type == "identifier"]
                elif part.type == "named_imports":
                    named += _specifiers(part, "import_specifier", source)
        elif child.type == "export_clause":
            named += _specifiers(child, "export_specifier", source)
        elif child.type == "namespace_export":
            whole.append(made(None))
    if exporting and not any(child.type in ("export_clause", "namespace_export") for child in node.named_children):
        return [made(("*",), every=True)]
    if not named and not whole:
        return [made(None)]
    found: list[Import] = []
    for type_only in (False, True):
        names = [(name, alias) for name, alias, marked in named if (marked or typed) == type_only]
        if names:
            found.append(made(tuple(name for name, _ in names),
                              tuple((name, alias) for name, alias in names if alias != name), type_only))
            taken += [((line, name), "" if exporting else alias) for name, alias in names]
    if not exporting:
        binds += [(alias, None if base is None else _Path((*base.steps, name), base.bound + 1 if base.bound else 0))
                  for name, alias, _ in named]
    return found + whole


def _reached_by(target: _Target, places: _Places | None) -> _Path | None:
    """What a module an import names reaches: a file of the app by its root's name and its steps below the root (or,
    for one written relative that climbs out of the root, or found through the project's settings, its steps from the
    project folder), bound none of them since the import names none from the top; an outside module by its steps,
    each of them bound; None when it is unresolved."""
    if target.unresolved:
        return None
    if not target.app:
        return _Path(target.module, len(target.module))
    folder = places.folder if places is not None else ()
    return _Path((*folder[:len(folder) - target.up], *target.module) if target.relative else target.module, 0)


def _specifiers(node: Any, kind: str, source: _Text) -> list[tuple[str, str, bool]]:
    """Each name a list of specifiers takes, with the name it binds or passes it on as, and whether it is marked
    `type`; a name written as a string is its text."""
    found: list[tuple[str, str, bool]] = []
    for specifier in node.named_children:
        if specifier.type != kind:
            continue
        name, alias = specifier.child_by_field_name("name"), specifier.child_by_field_name("alias")
        taken = _written(name, source)
        taken = taken[1:-1] if name.type == "string" else taken
        found.append((taken, _written(alias, source) if alias is not None else taken, _marked(specifier)))
    return found


def _call(node: Any, source: _Text, standard: frozenset[str], places: _Places | None) -> Import:
    """The import a call of `import(...)` or `require(...)` makes: of the module its string names, or, when it
    computes the name, of nothing known, unresolved, written as the call is."""
    line, last = _span(node, source)
    arguments = node.child_by_field_name("arguments")
    first = next((child for child in arguments.named_children if child.type != "comment"), None) if arguments else None
    literal = first is not None and (first.type == "string" or (
        first.type == "template_string" and not any(c.type == "template_substitution" for c in first.named_children)))
    if not literal:
        return Import(line, (), None, written=_written(node, source), last=last, unresolved=True)
    written = _written(first, source)[1:-1]
    target = _target(written, standard, places)
    return Import(line, target.module, None, target.relative, target.up, target.standard, written, last=last,
                  unresolved=target.unresolved, why=target.why)


@dataclass(frozen=True)
class _Target:
    """What a specifier names: its module, whether it is relative and how many folders it climbs, whether it is of the
    standard library, whether it is unresolved, whether it names a file of the app, and why it is unresolved when
    more than a place that holds no file (see Import.why)."""
    module: tuple[str, ...]
    relative: bool = False
    up: int = 0
    standard: bool = False
    unresolved: bool = False
    app: bool = False
    why: str = ""


def _target(written: str, standard: frozenset[str], places: _Places | None) -> _Target:
    """What a specifier names: a relative one followed on the file system, a bare one through the settings that
    govern the file (see the module's docstring)."""
    if written in (".", "..") or written.startswith(("./", "../")):
        return _followed(written, places)
    if not written or written.startswith("/"):
        return _Target((written,) if written else (), unresolved=True)
    settings = places.settings if places is not None else None
    if settings is None:
        return _package(written, standard) if not written.startswith("#") else _Target((written,), unresolved=True)
    return _bare(written, standard, places, settings)


def _package(written: str, standard: frozenset[str]) -> _Target:
    """An outside package a bare specifier names: its first step the package, a scope and a name joined, written with
    node: when the standard library holds it so, then each segment after a `/`."""
    segments = [segment for segment in written.split("/") if segment]
    if written.startswith("@") and len(segments) > 1:
        segments[:2] = [f"{segments[0]}/{segments[1]}"]
    if f"node:{segments[0]}" in standard - _PREFIXED:
        segments[0] = f"node:{segments[0]}"
    return _Target(tuple(segments), standard=segments[0] in standard)


def _bare(written: str, standard: frozenset[str], places: _Places, settings: _Governing) -> _Target:
    """What a bare specifier names through the settings that govern its file, tried in tsc's order: paths, baseUrl,
    package.json's imports for a `#` specifier, the package's own name through its exports; else an outside package.
    A paths key that matches but finds no file goes on to the next, as tsc does. One imports or exports match but
    finds no file for, or any not of the standard library when the settings cannot be followed, is unresolved."""
    unresolved = _Target((written,), unresolved=True)
    if settings.broken:
        broken = replace(unresolved, why=f"{_UNFOLLOWED}{settings.broken}")
        package = _package(written, standard) if not written.startswith("#") else broken
        return package if package.standard else broken
    options = settings.options
    matched = _matched(written, tuple(key for key, _ in options.paths or ()))
    if matched is not None:
        key, star = matched
        folder = options.base if options.base is not None else options.paths_from
        found = next((found for target in dict(options.paths or ())[key]
                      if (found := places.file(folder, target.replace("*", star))) is not None), None)
        if found is not None:
            return _app(found)
    if options.base is not None and (found := places.file(options.base, written)) is not None:
        return _app(found)
    package = settings.package
    if written.startswith("#"):
        return _mapped(package.get("imports"), written, standard, places, settings.package_folder) or unresolved
    name = package.get("name")
    if isinstance(name, str) and name and (written == name or written.startswith(f"{name}/")):
        return _mapped(_subpaths(package.get("exports")), f".{written[len(name):]}", standard, places,
                       settings.package_folder) or unresolved
    return _package(written, standard)


def _app(found: tuple[str, ...]) -> _Target:
    """An import of the file found below the project folder, named by its steps from there, as an import written
    relative that climbs out of its root is."""
    return _Target(module_steps(found, _MARKS), app=True)


def _matched(specifier: str, keys: tuple[str, ...]) -> tuple[str, str] | None:
    """The key a specifier matches, with what its `*` stands for: a key written as the specifier over any pattern,
    else of the patterns with one `*` that match, the one with the longest prefix before it."""
    if specifier in keys and "*" not in specifier:
        return specifier, ""
    best: tuple[str, str] | None = None
    for key in keys:
        if key.count("*") != 1:
            continue
        prefix, suffix = key.split("*")
        if (specifier.startswith(prefix) and specifier.endswith(suffix)
                and len(specifier) >= len(prefix) + len(suffix)
                and (best is None or len(prefix) > len(best[0].split("*")[0]))):
            best = key, specifier[len(prefix):len(specifier) - len(suffix)]
    return best


def _subpaths(exports: Any) -> Any:
    """A package.json's exports as a map of subpaths: a target, or conditions with no subpath, standing for `.`."""
    if isinstance(exports, dict) and any(key.startswith(".") for key in exports):
        return exports
    return None if exports is None else {".": exports}


def _mapped(keys: Any, specifier: str, standard: frozenset[str], places: _Places,
            folder: tuple[str, ...]) -> _Target | None:
    """What a specifier names through the map of package.json imports or exports (keys read from the package's
    folder), None when no key matches or its target finds no file."""
    if not isinstance(keys, dict):
        return None
    matched = _matched(specifier, tuple(key for key in keys if isinstance(key, str)))
    return None if matched is None else _conditional(keys[matched[0]], matched[1], standard, places, folder)


def _conditional(target: Any, star: str, standard: frozenset[str], places: _Places,
                 folder: tuple[str, ...]) -> _Target | None:
    """What a target of package.json's imports or exports names, its `*` replaced: a `./` path the file it finds, a
    name a package; an array each in order, and conditions each of its own keys in the order written that is one of
    _CONDITIONS, the first that finds one; None when none does."""
    if isinstance(target, str):
        written = target.replace("*", star)
        if written.startswith("./"):
            found = places.file(folder, written)
            return None if found is None else _app(found)
        return None if not written or written.startswith((".", "/", "#")) else _package(written, standard)
    if isinstance(target, list):
        return next((found for item in target
                     if (found := _conditional(item, star, standard, places, folder)) is not None), None)
    if isinstance(target, dict):
        return next((found for condition, value in target.items() if condition in _CONDITIONS
                     and (found := _conditional(value, star, standard, places, folder)) is not None), None)
    return None


def _joined(folder: tuple[str, ...], written: str) -> tuple[str, ...] | None:
    """The steps from the project folder of a path written relative to a folder, its `.` and `..` taken as written;
    None when it climbs above the project folder, or is written from the root of the file system."""
    if written.startswith("/"):
        return None
    at = list(folder)
    for segment in written.split("/"):
        if segment == "..":
            if not at:
                return None
            at.pop()
        elif segment not in ("", "."):
            at.append(segment)
    return tuple(at)


def _followed(written: str, places: _Places | None) -> _Target:
    """What a relative specifier names (see the module's docstring)."""
    segments = written.split("/")
    folder = places.folder if places is not None else ()
    steps: list[str] = []
    up = 0
    for segment in segments:
        if segment == "..":
            if steps:
                steps.pop()
            else:
                up += 1
        elif segment not in ("", "."):
            steps.append(segment)
    above = up > len(folder)
    at = [*folder[:len(folder) - up], *steps]
    found = None if places is None or above else next(
        (steps for steps in _candidates(tuple(at), segments[-1] in ("", ".", "..")) if places.exists(steps)), None)
    if found is None:
        return _Target(_as_named(tuple(steps), segments[-1] in ("", ".", "..")), True, up, unresolved=True)
    target, common = module_steps(found, _MARKS), len(folder) - up
    return _Target(target[common:], True, up, app=True) if common >= 1 else _Target(target, app=True)


def _as_named(steps: tuple[str, ...], folder: bool) -> tuple[str, ...]:
    """The steps a relative specifier that finds no file writes below the folder it climbs to, named as the language
    names a file: a compiled file's ending (`.js`, `.jsx`, `.mjs`, `.cjs`) read as the ending of the file it stands
    for, and a declaration file's (`.d.ts`, `.d.mts`, `.d.cts`) as the ending of the module it declares, then no ending
    of the language, and an index file standing for its folder; any other ending kept, and a folder (written ending in
    `/`, `.` or `..`) kept as written."""
    if folder or not steps:
        return steps
    last = steps[-1]
    compiled = next((ending for ending in _COMPILED if last.endswith(ending)), None)
    declared = next((ending for ending in _DECLARATIONS if last.endswith(ending)), None)
    if compiled is not None:
        steps = (*steps[:-1], last.removesuffix(compiled) + _COMPILED[compiled][0])
    elif declared is not None:
        steps = (*steps[:-1], last.removesuffix(declared) + _DECLARATIONS[declared])
    return module_steps(steps, _MARKS)


def _candidates(at: tuple[str, ...], folder: bool) -> list[tuple[str, ...]]:
    """The files a relative specifier may name, in the order they are looked for (see the module's docstring)."""
    index = [(*at, name) for name in INDEX]
    if folder or not at:
        return index
    last = at[-1]
    if last.endswith(ENDINGS):
        return [at]
    compiled = next((ending for ending in _COMPILED if last.endswith(ending)), None)
    if compiled is not None:
        return [(*at[:-1], last.removesuffix(compiled) + ending) for ending in _COMPILED[compiled]]
    return [(*at[:-1], last + ending) for ending in _ADDED] + index


def _child_is(parent: Any, name: str, node: Any) -> bool:
    """Whether node is the child of parent in the field of that name."""
    child = parent.child_by_field_name(name)
    return child is not None and child.id == node.id


def _mentioned(nodes: list[Any], source: _Text) -> frozenset[str]:
    """Every name an identifier or a type mentions outside an import statement and an export list."""
    found: set[str] = set()
    skip = -1
    for node in nodes:
        if node.type in ("import_statement", "export_clause"):
            skip = max(skip, node.end_byte)
        elif node.type in _MENTIONS and node.start_byte >= skip:
            found.add(_written(node, source))
    return frozenset(found)


@dataclass(frozen=True)
class _Path:
    """What an import binds a name to: the steps it reaches, and how many of them the import names from the top."""
    steps: tuple[str, ...]
    bound: int


@dataclass(frozen=True)
class _Alias:
    """What a plain rebinding `const x = y` binds x to: whatever the bare name y reaches, read from the scope of x on."""
    name: str


class _Scope:
    """The names one scope binds, in each of its spaces, to what they reach (None: what no import binds, or a name
    bound twice to different things); how many times each is bound, which are its function's parameters and which of
    those are annotated as callables, and the name of the function whose scope it is."""

    def __init__(self, owner: str = ""):
        self.spaces: tuple[dict[str, _Path | _Alias | None], dict[str, _Path | _Alias | None]] = ({}, {})
        self.counts: dict[str, int] = {}
        self.parameters: set[str] = set()
        self.callables: set[str] = set()
        self.owner = owner

    def bind(self, name: str, value: _Path | _Alias | None, spaces: tuple[int, ...], parameter: bool = False) -> None:
        """Binds the name in each of the spaces; a second binding to something else makes it reach nothing."""
        for space in spaces:
            names = self.spaces[space]
            names[name] = value if names.get(name, value) == value else None
        self.counts[name] = self.counts.get(name, 0) + 1
        if parameter:
            self.parameters.add(name)

    def rebind(self, name: str) -> None:
        """Notes that an assignment rebinds the value the name holds, which then reaches nothing."""
        self.spaces[_VALUE][name] = None
        self.counts[name] = self.counts.get(name, 0) + 1

    def parameter(self, name: str) -> bool:
        """Whether the name is a parameter its function's signature alone binds."""
        return name in self.parameters and self.counts[name] == 1


@dataclass(frozen=True)
class _At:
    """Where the walk is: the scopes around it, innermost first; the scope a `let` or `const` binds in and the one a
    `var` or a parameter binds in; the function or method of the top level it is in ("" at the top level); whether
    `this` there is the object a method of a class is called on; and whether it is in a `declare`, which binds
    nothing."""
    chain: tuple[_Scope, ...]
    block: _Scope
    function: _Scope
    top: str = ""
    held: bool = False
    ambient: bool = False


@dataclass(frozen=True)
class _Read:
    """What the walk of a file read: its imports, and its uses, calls, method calls, parameter calls and callbacks;
    and what the callee of each call an import binds reaches, by the call's node."""
    imports: tuple[Import, ...]
    uses: tuple[Use, ...]
    calls: tuple[Call, ...]
    method_calls: tuple[MethodCall, ...]
    parameter_calls: tuple[ParameterCall, ...]
    callbacks: tuple[Callback, ...]
    reached: dict[int, tuple[str, ...]] = field(default_factory=dict)


class _Reading:
    """One walk of a parsed file's tree, by a stack and never by recursion: the scopes it opens and the names each
    binds, every import, and every name read, call and assignment, each with the scopes around it, read once the
    whole file has bound its names (a declaration binds through its whole scope, before it as after it)."""

    def __init__(self, source: _Text, standard: frozenset[str], places: _Places | None):
        self.source, self.standard, self.places = source, standard, places
        self.module = _Scope()
        self.binders: set[int] = set()
        self.taken: list[tuple[tuple[int, str], str]] = []
        self.imports: list[Import | tuple[Any, tuple[_Scope, ...] | None]] = []
        self.events: list[tuple[Any, ...]] = []
        self.rebound: list[tuple[str, tuple[_Scope, ...]]] = []
        self.subjects: dict[int, tuple[Any, tuple[_Scope, ...]]] = {}

    def walk(self, root: Any) -> None:
        """Walks the tree from root, every node in the order of the text."""
        stack: list[tuple[Any, Any | None, _At]] = [(root, None, _At((self.module,), self.module, self.module))]
        while stack:
            node, parent, at = stack.pop()
            inner = self._visit(node, parent, at)
            if inner is not None:
                stack.extend((child, node, inner) for child in reversed(node.named_children))

    def _text(self, node: Any) -> str:
        return _written(node, self.source)

    def _visit(self, node: Any, parent: Any | None, at: _At) -> _At | None:
        """Reads one node, whose parent the walk hands it (tree-sitter finds a node's parent only by walking down from
        the root), and gives where the walk is in its children (None: they are not walked)."""
        kind = node.type
        if node.id in self.binders or kind in ("export_clause", "jsx_closing_element"):
            return None
        if kind == "import_statement" or (kind == "export_statement" and node.child_by_field_name("source") is not None):
            binds: list[tuple[str, _Path | None]] = []
            self.imports += _statement(node, self.source, self.standard, self.places, self.taken, binds)
            for name, path in binds:
                at.block.bind(name, path, _BOTH)
            return None
        if kind == "ambient_declaration":
            return replace(at, ambient=True)
        inner = self._opened(node, parent, at)
        self._declared(node, parent, at, inner)
        return self._read(node, parent, at, inner)

    def _opened(self, node: Any, parent: Any | None, at: _At) -> _At:
        """Where the walk is in a node's children: in a scope of its own when the node opens one."""
        kind = node.type
        if kind in _FUNCTIONS:
            scope = _Scope(self._owner(node, parent))
            method = kind == "method_definition" and parent is not None and parent.type == "class_body"
            name = node.child_by_field_name("name")
            top = at.top or (self._text(name) if name is not None and (kind in _DECLARED or method) else "")
            held = method or (at.held and kind not in _THIS and kind != "method_definition")
            return _At((scope, *at.chain), scope, scope, top, held, at.ambient)
        if kind in _BLOCKS or kind in _GENERIC:
            scope = _Scope()
            return replace(at, chain=(scope, *at.chain), block=scope if kind in _BLOCKS else at.block)
        if kind == "variable_declarator" and not at.top and len(at.chain) == 1:
            name, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if (name.type == "identifier" and value is not None and value.type in _EXPRESSIONS
                    and parent.children[0].type == "const"):
                return replace(at, top=self._text(name))
        return at

    def _owner(self, node: Any, parent: Any | None) -> str:
        """The name of a function: its own, else that of the variable it is the value of, else none."""
        name = node.child_by_field_name("name")
        if name is not None:
            return self._text(name)
        if node.type in _EXPRESSIONS and parent is not None and parent.type == "variable_declarator":
            declared = parent.child_by_field_name("name")
            if _child_is(parent, "value", node) and declared.type == "identifier":
                return self._text(declared)
        return _ANONYMOUS

    def _declared(self, node: Any, parent: Any | None, at: _At, inner: _At) -> None:
        """Binds the names a node declares in the scope it declares them in, and notes the names it assigns."""
        kind, field = node.type, node.child_by_field_name
        if kind == "variable_declarator":
            name, value = field("name"), field("value")
            lexical = parent is not None and parent.type == "lexical_declaration"
            alias = (_Alias(self._text(value)) if lexical and name.type == "identifier" and value is not None
                     and value.type == "identifier" else None)
            self._bind(name, at.block if lexical else at.function, at, alias)
        elif kind in ("required_parameter", "optional_parameter"):
            pattern = field("pattern")
            if pattern is not None:
                self._bind(pattern, at.function, at, parameter=True)
                if pattern.type == "identifier" and _callable(field("type"), self.source):
                    at.function.callables.add(self._text(pattern))
        elif kind == "arrow_function" and field("parameter") is not None:
            self._bind(field("parameter"), inner.function, at, parameter=True)
        elif kind == "catch_clause" and field("parameter") is not None:
            self._bind(field("parameter"), inner.block, at, parameter=False)
        elif kind == "for_in_statement":
            declaring = next((child.type for child in node.children if child.type in ("var", "let", "const")), None)
            if declaring is None:
                self._assigned(field("left"), at)
            else:
                self._bind(field("left"), at.function if declaring == "var" else inner.block, at)
        elif kind in _DECLARED or kind == "function_signature":
            self._bind(field("name"), at.block, at)
        elif kind in ("function_expression", "generator_function", "class") and field("name") is not None:
            self._bind(field("name"), inner.chain[0], at, spaces=_BOTH if kind == "class" else (_VALUE,), own=True)
        elif kind in _CLASSES or _namespace(node):
            self._bind(_leftmost(field("name")), at.block, at, spaces=_BOTH)
        elif kind in _TYPES:
            self._bind(field("name"), at.block, at, spaces=(_TYPE,))
        elif kind == "type_parameter":
            self._bind(field("name"), at.chain[0], at, spaces=(_TYPE,), own=True)
        elif kind == "enum_body":
            for member in node.named_children:
                self._bind(member if member.type == "property_identifier" else member.child_by_field_name("name"),
                           inner.block, at)
        elif kind == "import_alias":
            self._bind(node.named_children[0], at.block, at, spaces=_BOTH)
        elif kind in ("index_signature", "mapped_type_clause") and field("name") is not None:
            self.binders.add(field("name").id)
        elif kind in ("assignment_expression", "augmented_assignment_expression"):
            self._assigned(field("left"), at)
        elif kind == "update_expression":
            self._assigned(field("argument"), at)

    def _bind(self, pattern: Any, scope: _Scope, at: _At, value: _Path | _Alias | None = None,
              spaces: tuple[int, ...] = (_VALUE,), parameter: bool = False, own: bool = False) -> None:
        """Binds each name a pattern declares in the scope; in a `declare`, only a parameter or a node's own name is
        bound."""
        for name in _names(pattern):
            self.binders.add(name.id)
            if not at.ambient or parameter or own:
                scope.bind(self._text(name), value, spaces, parameter)

    def _assigned(self, pattern: Any, at: _At) -> None:
        """Notes each bare name an assignment rebinds, with the scopes around it."""
        for name in _names(pattern):
            self.binders.add(name.id)
            self.rebound.append((self._text(name), at.chain))

    def _read(self, node: Any, parent: Any | None, at: _At, inner: _At) -> _At | None:
        """Notes a name read, a chain of members on one, or a call, and gives where the walk is in the node's
        children (None: they are read already)."""
        kind = node.type
        if kind in ("identifier", "shorthand_property_identifier", "type_identifier"):
            self.events.append(("use", node, self._text(node), (), _TYPE if kind == "type_identifier" else _VALUE,
                                at.chain))
            return None
        if kind == "nested_type_identifier":
            base, attrs = _chain(node, self.source)
            if base.type == "identifier":
                self.events.append(("use", node, self._text(base), attrs, _TYPE, at.chain))
            return None
        if kind == "nested_identifier" and parent is not None and parent.type == "import_alias":
            base, attrs = _chain(node, self.source)
            self.events.append(("use", node, self._text(base), attrs, _VALUE, at.chain))
            return None
        if kind in ("jsx_opening_element", "jsx_self_closing_element"):
            name = node.child_by_field_name("name")
            if name is not None and name.type == "identifier" and not self._text(name)[:1].isupper():
                self.binders.add(name.id)
            return inner
        if kind in _CHAINS:
            if kind == "subscript_expression" and not _literal_index(node, self.source):
                base, attrs = _chain(node.child_by_field_name("object"), self.source)
                if base.type == "identifier":
                    self.events.append(("dynamic", node, self._text(base), attrs, at.chain))
            if parent is not None and _continues(parent, node, self.source):
                return inner
            base, attrs = _chain(node, self.source)
            if base.type == "identifier" and attrs:
                self.events.append(("use", node, self._text(base), attrs, _VALUE, at.chain))
                return None
            return inner
        if kind in ("call_expression", "new_expression"):
            self._called(node, at)
        return inner

    def _called(self, node: Any, at: _At) -> None:
        """Notes a call or a `new`, and the import a call of `import(...)` or of a bare `require(...)` may make; a
        tagged template is no call."""
        callee = node.child_by_field_name("function" if node.type == "call_expression" else "constructor")
        arguments = node.child_by_field_name("arguments")
        if node.type == "call_expression" and _calls_import(node, self.source):
            self.imports.append((node, at.chain if callee.type == "identifier" else None))
        if callee is None or callee.type == "import" or (arguments is not None and arguments.type == "template_string"):
            return
        values = tuple(child for child in arguments.named_children if child.type != "comment") if arguments else ()
        typed = node.child_by_field_name("type_arguments")
        types = tuple(child for child in typed.named_children if child.type != "comment") if typed else ()
        if values and values[0].type != "spread_element":
            self.subjects[callee.id] = (values[0], at.chain)
        self.events.append(("call", node, callee, values, types, at))

    def read(self, predefined: frozenset[str]) -> _Read:
        """What the walk read, each name looked up in the scopes around it once every scope has bound its names; a
        name no scope binds that is in predefined is read in the global namespace."""
        for name, chain in self.rebound:
            scope = next((scope for scope in chain if name in scope.spaces[_VALUE]), None)
            if scope is not None:
                scope.rebind(name)
        imports = tuple(item if isinstance(item, Import) else _call(item[0], self.source, self.standard, self.places)
                        for item in self.imports
                        if isinstance(item, Import) or item[1] is None or _find(item[1], "require", _VALUE) is None)
        uses: list[Use] = []
        calls: list[Call] = []
        methods: list[MethodCall] = []
        parameters: list[ParameterCall] = []
        callbacks: list[Callback] = []
        callees: dict[int, tuple[str, ...]] = {}
        for event in self.events:
            line = self.source.place(event[1].start_byte)[0]
            if event[0] == "use":
                _, node, name, attrs, space, chain = event
                reached, bound = _reach(chain, name, attrs, space, predefined)
                if reached is not None:
                    subject = self.subjects.get(node.id)
                    uses.append(Use(line, reached, bound, self._ref(*subject) if subject is not None else None))
            elif event[0] == "dynamic":
                subject = _reach(event[4], event[2], event[3], _VALUE, frozenset())[0]
                if subject is not None:
                    uses.append(Use(line, _REFLECTED, 0, subject))
            else:
                func = self._call_read(line, *event[2:], calls, methods, parameters, callbacks)
                if func is not None:
                    callees[event[1].id] = func
        return _Read(imports, tuple(uses), tuple(calls), tuple(methods), tuple(parameters), tuple(callbacks), callees)

    def _call_read(self, line: int, callee: Any, values: tuple[Any, ...], types: tuple[Any, ...], at: _At,
                   calls: list[Call], methods: list[MethodCall], parameters: list[ParameterCall],
                   callbacks: list[Callback]) -> tuple[str, ...] | None:
        """Reads one call: a Call when an import binds its callee, else a method call of a member, a parameter call
        of a parameter's member, or a callback of a parameter called by its bare name; gives what an import binds its
        callee to (None: no import)."""
        chain = at.chain
        func = self._ref(callee, chain)
        unpacked = any(value.type == "spread_element" for value in values)
        refs = tuple(self._ref(value, chain) for value in values if value.type != "spread_element")
        literals = _literals(values, self.source)
        typed = tuple(self._ref(value, chain, _TYPE) for value in types)
        if func is not None:
            calls.append(Call(line, func, refs, (), unpacked, (), literals, at.top, typed))
        elif callee.type == "member_expression":
            base = _chain(callee, self.source)[0]
            member, of = self._text(callee.child_by_field_name("property")), callee.child_by_field_name("object")
            methods.append(MethodCall(line, member, base.type == "this" and at.held, (), literals, at.top))
            if of.type == "identifier" and _parameter(chain, self._text(of)) is not None:
                parameters.append(ParameterCall(line, self._text(of), member, refs, (), unpacked, typed))
        elif callee.type == "identifier":
            scope = _parameter(chain, self._text(callee))
            if scope is not None:
                name = self._text(callee)
                callbacks.append(Callback(line, scope.owner, name, False, name in scope.callables))
        return func

    def _ref(self, node: Any, chain: tuple[_Scope, ...], space: int = _VALUE) -> tuple[str, ...] | None:
        """The path a name, or a chain of members on one, reaches through an import, else None."""
        base, attrs = _chain(node, self.source)
        if base.type not in ("identifier", "type_identifier"):
            return None
        return _reach(chain, self._text(base), attrs, space, frozenset())[0]


def _names(pattern: Any | None) -> Iterable[Any]:
    """Each bare name a pattern binds: itself when it is a name, and the names in a destructuring (a default's value
    and a property's key aside)."""
    stack = [pattern] if pattern is not None else []
    while stack:
        node = stack.pop()
        if node.type in ("identifier", "type_identifier", "property_identifier", "shorthand_property_identifier_pattern"):
            yield node
        elif node.type in ("object_pattern", "array_pattern", "rest_pattern"):
            stack.extend(reversed(node.named_children))
        elif node.type == "pair_pattern" or node.type in ("assignment_pattern", "object_assignment_pattern"):
            child = node.child_by_field_name("value" if node.type == "pair_pattern" else "left")
            if child is not None:
                stack.append(child)


def _namespace(node: Any) -> bool:
    """Whether a node declares a namespace, written `namespace` or, as before it, with the older keyword: a
    declaration with a name and a block for its body, and no parameters."""
    body = node.child_by_field_name("body")
    return (body is not None and body.type == "statement_block" and node.child_by_field_name("name") is not None
            and node.child_by_field_name("parameters") is None)


def _named(nodes: list[Any], source: _Text) -> frozenset[str]:
    """Every name the text mentions (see _NAMED), but the name a declaration declares (a function, class, method,
    interface, type alias, enum, namespace or member signature) and the names its parameters bind."""
    declared: set[int] = set()
    for node in nodes:
        name = node.child_by_field_name("name") if node.type in _NAMING or _namespace(node) else None
        if name is not None:
            declared.update(child.id for child in _nodes(name))
        elif node.type in ("required_parameter", "optional_parameter"):
            declared.update(name.id for name in _names(node.child_by_field_name("pattern")))
        elif node.type == "arrow_function" and node.child_by_field_name("parameter") is not None:
            declared.add(node.child_by_field_name("parameter").id)
    return frozenset(_written(node, source) for node in nodes if node.type in _NAMED and node.id not in declared)


def _leftmost(name: Any | None) -> Any | None:
    """The first name of a dotted name (`A` of `namespace A.B`), None for a module named by a string."""
    while name is not None and name.type == "nested_identifier":
        name = name.child_by_field_name("object")
    return name if name is not None and name.type in ("identifier", "type_identifier") else None


def _chain(node: Any, source: _Text) -> tuple[Any, tuple[str, ...]]:
    """The node a chain of members starts from, and the members read on it in order: `a.b`, `a["b"]`, `a!.b`, and the
    steps of a dotted type (`ns.T`)."""
    attrs: list[str] = []
    while True:
        if node.type in ("member_expression", "nested_identifier"):
            attrs.append(_written(node.child_by_field_name("property"), source))
            node = node.child_by_field_name("object")
        elif node.type == "nested_type_identifier":
            attrs.append(_written(node.child_by_field_name("name"), source))
            node = node.named_children[0]
        elif node.type == "subscript_expression" and _literal_index(node, source):
            index = node.child_by_field_name("index")
            attrs.append(_written(index, source) if index.type == "number" else _written(index, source)[1:-1])
            node = node.child_by_field_name("object")
        elif node.type == "non_null_expression":
            node = node.named_children[0]
        else:
            return node, tuple(reversed(attrs))


def _literal_index(node: Any, source: _Text) -> bool:
    """Whether a subscript reads its member by a string written whole, or by a whole number written in decimal digits
    alone, whose text is the member's name (`a[0]` reads `a["0"]`); a number in any other form is read as computed."""
    index = node.child_by_field_name("index")
    return index is not None and (_whole_string(index) or (index.type == "number" and _DECIMAL.fullmatch(
        _written(index, source)) is not None))


def _whole_string(node: Any) -> bool:
    """Whether a node is a string, or a template with no substitution."""
    return node.type == "string" or (node.type == "template_string" and not any(
        child.type == "template_substitution" for child in node.named_children))


def _continues(parent: Any, node: Any, source: _Text) -> bool:
    """Whether the parent goes on with the chain of members node is."""
    return parent.type == "non_null_expression" or (
        (parent.type == "member_expression" or (parent.type == "subscript_expression" and _literal_index(parent, source)))
        and _child_is(parent, "object", node))


def _find(chain: tuple[_Scope, ...], name: str, space: int, start: int = 0) -> int | None:
    """The index of the innermost scope from start that binds the name in the space."""
    return next((index for index in range(start, len(chain)) if name in chain[index].spaces[space]), None)


def _reach(chain: tuple[_Scope, ...], name: str, attrs: tuple[str, ...], space: int,
           predefined: frozenset[str]) -> tuple[tuple[str, ...] | None, int]:
    """The path a name with the members read on it reaches, and how many of its steps the import binding it names from
    the top: through the innermost scope that binds it in the space, a plain rebinding followed from that scope on (a
    ring of them reaching nothing); a name no scope binds that is in predefined reaches the global namespace, bound
    none of its steps, globalThis itself being that namespace."""
    start, seen = 0, set()
    while True:
        index = _find(chain, name, space, start)
        if index is None:
            if name not in predefined:
                return None, 0
            return ((_GLOBAL, *attrs) if name == _GLOBAL else (_GLOBAL, name, *attrs)), 0
        value = chain[index].spaces[space][name]
        if not isinstance(value, _Alias):
            break
        if (index, name) in seen:
            return None, 0
        seen.add((index, name))
        name, start, space = value.name, index, _VALUE
    if value is None:
        return None, 0
    return (*value.steps, *attrs), value.bound


def _parameter(chain: tuple[_Scope, ...], name: str) -> _Scope | None:
    """The scope of the function whose parameter the name is, when the innermost scope binding it binds it so and
    nothing else does."""
    index = _find(chain, name, _VALUE)
    return chain[index] if index is not None and chain[index].parameter(name) else None


def _literals(values: tuple[Any, ...], source: _Text) -> tuple[tuple[int, str], ...]:
    """Each argument that is a literal, by its place from 0 and as written, up to the first one spread."""
    found: list[tuple[int, str]] = []
    for place, value in enumerate(values):
        if value.type == "spread_element":
            break
        signed = value.type == "unary_expression" and _written(value, source)[:1] in "-+" and (
            value.child_by_field_name("argument").type == "number")
        if value.type in _LITERALS or _whole_string(value) or signed:
            found.append((place, _written(value, source)))
    return tuple(found)


def _callable(annotation: Any | None, source: _Text) -> bool:
    """Whether a parameter's annotation says it is a callable: a function type written in place, or Function, alone,
    in parentheses or in a union."""
    stack = [annotation] if annotation is not None else []
    while stack:
        node = stack.pop()
        if node.type == "function_type" or (node.type == "type_identifier" and _written(node, source) == "Function"):
            return True
        if node.type in ("type_annotation", "union_type", "parenthesized_type"):
            stack.extend(node.named_children)
    return False


_ERRORS = frozenset({"Error", "TypeError", "RangeError", "SyntaxError", "ReferenceError", "EvalError", "URIError",
                     "AggregateError"})
"""The builtin errors, by the bare name that reads them: a class deriving from one is an exception."""
_HIDDEN = frozenset({"private", "protected"})
"""The keywords that keep a member of a class from other files."""
_SIGNATURES = frozenset({"function_signature", "method_signature", "abstract_method_signature"})
"""The declarations of a function with no body, each an overload of the one of its name that follows it."""
_METHODS = frozenset({"method_definition", "method_signature", "abstract_method_signature"})
"""The members of a body that declare a method."""
_TOP_FUNCTIONS = _DECLARED | {"function_signature", "function_expression", "generator_function"}
"""The functions a statement of the top level declares (a function expression only as `export default`)."""
_CLASSES_WRITTEN = frozenset({"class_declaration", "abstract_class_declaration", "class", "interface_declaration"})
"""The declarations of the top level that are read as classes, beside a type alias of an object type."""
_CLASS_DECLARATIONS = frozenset({"class_declaration", "abstract_class_declaration", "class"})
"""The declarations of a class, which alone may be an exception."""
_PROPERTIES = frozenset({"public_field_definition", "property_signature"})
"""The members of a body that declare a property."""
_CALLED = frozenset({"call_signature", "construct_signature"})
"""The members of an interface or an object type that make what it describes callable."""
_PARAMETERS = frozenset({"required_parameter", "optional_parameter"})
"""The parameters of a signature, each perhaps a property of the class its constructor builds."""


@dataclass(frozen=True)
class _Declared:
    """What the top level of a file declares: its classes, unions, constants, the names it binds to a function and
    nothing else, its functions, and its pieces."""
    classes: tuple[Class, ...]
    unions: tuple[Union, ...]
    constants: tuple[Constant, ...]
    module_functions: tuple[str, ...]
    functions: tuple[Function, ...]
    pieces: tuple[Piece, ...]
    surface: tuple[Surface, ...]


class _Declaring:
    """The declarations of a file's top level, each name a base or a mark is written with looked up in the scope of
    the file once the walk has bound every name it binds."""

    def __init__(self, source: _Text, module: _Scope, predefined: frozenset[str], immutable: tuple[RecordMark, ...],
                 interface: tuple[InterfaceMark, ...], reached: dict[int, tuple[str, ...]] | None = None,
                 forms: tuple[TableForm, ...] = ()):
        self.source, self.module, self.predefined = source, module, predefined
        self.reached = reached or {}
        self.forms = forms
        self.lists: dict[str, Any] = {}
        self.immutable, self.interface = immutable, interface
        self.errors = frozenset(name for name in _ERRORS if name not in module.spaces[_VALUE]
                                and name not in module.spaces[_TYPE])
        self.exceptions: set[str] = set()
        self.classes: list[Class] = []
        self.unions: list[Union] = []
        self.constants: list[Constant] = []
        self.functions: list[Function] = []
        self.pieces: list[Piece] = []
        self.candidates: list[tuple[str, int]] = []

    def _text(self, node: Any) -> str:
        return _written(node, self.source)

    def _line(self, node: Any) -> int:
        return self.source.place(node.start_byte)[0]

    def _last(self, node: Any) -> int:
        return self.source.place(node.end_byte)[0]

    def read(self, root: Any) -> _Declared:
        """Every declaration of the top level, in the order of the text."""
        exported = _exported(root, self.source)
        self.lists = _lists(root, self.module, self.source)
        for group in _overloads(list(_top(root)), self.source):
            outer, node = group[0]
            name = _declared_name(node, self.source)
            public = outer.type == "export_statement" or name in exported
            kind = node.type
            if kind in _TOP_FUNCTIONS:
                self.functions.append(self._function(self._line(node), name, [item[1] for item in group], public=public))
                self.pieces.append(Piece(FUNCTION, name, self._line(outer), self._last(group[-1][0])))
                if node.child_by_field_name("name") is not None:
                    self.candidates.append((name, len(group)))
            elif kind in _CLASSES_WRITTEN:
                self._class(outer, node, name, public, node.child_by_field_name("body"))
            elif kind == "type_alias_declaration":
                self._alias(outer, node, name, public)
            elif kind == "enum_declaration":
                self.constants.append(Constant(self._line(node), name, _named(list(_nodes(node)), self.source), public))
            elif kind in ("lexical_declaration", "variable_declaration"):
                self._variables(outer, node, exported)
            elif outer.type == "export_statement" and _child_is(outer, "value", node):
                self.constants.append(Constant(self._line(outer), "default", _named(list(_nodes(node)), self.source),
                                               True))
        functions = tuple(dict.fromkeys(name for name, binds in self.candidates if self.module.counts.get(name) == binds))
        return _Declared(tuple(self.classes), tuple(self.unions), tuple(self.constants), functions,
                         tuple(self.functions), tuple(sorted(self.pieces, key=lambda p: (p.first, p.kind != CLASS))),
                         _surface_of(root, self.source, exported))

    def _variables(self, outer: Any, node: Any, exported: frozenset[str]) -> None:
        """The constants a `const`, `let` or `var` statement binds, each name of a destructuring, and the functions a
        `const f = <arrow or function expression>` binds."""
        named = _named(list(_nodes(node)), self.source)
        written = outer.type == "export_statement"
        lexical = node.children[0].type == "const"
        for declarator in node.named_children:
            if declarator.type != "variable_declarator":
                continue
            pattern, value = declarator.child_by_field_name("name"), declarator.child_by_field_name("value")
            if lexical and pattern.type == "identifier" and value is not None and value.type in _EXPRESSIONS:
                name = self._text(pattern)
                typed = declarator.child_by_field_name("type")
                self.functions.append(self._function(self._line(declarator), name, [value, *([typed] if typed else [])],
                                                     public=written or name in exported))
                self.pieces.append(Piece(FUNCTION, name, self._line(outer), self._last(outer)))
                self.candidates.append((name, 1))
                continue
            self.constants += [Constant(self._line(node), self._text(bound), named,
                                        written or self._text(bound) in exported) for bound in _names(pattern)]

    def _alias(self, outer: Any, node: Any, name: str, public: bool) -> None:
        """A type alias: a union of bare type names, or a class when its value is an object type, or one wrapped in
        the type a mark of an immutable record names."""
        value = node.child_by_field_name("value")
        if value.type == "union_type":
            members = _union(value, self.source)
            if members is not None:
                self.unions.append(Union(self._line(node), name, members))
        elif value.type == "object_type":
            self._class(outer, node, name, public, value)
        elif value.type == "generic_type":
            arguments = value.child_by_field_name("type_arguments")
            inner = [child for child in arguments.named_children if child.type != "comment"] if arguments else []
            wrapped = self._reached(value.child_by_field_name("name"), _TYPE)
            if len(inner) == 1 and inner[0].type == "object_type" and any(
                    mark.type and mark.type == wrapped for mark in self.immutable):
                self._class(outer, node, name, public, inner[0], wrapped)

    def _reached(self, node: Any | None, space: int) -> tuple[str, ...] | None:
        """What a name, or a chain of members on one, reaches from the top level, the language's own names included."""
        if node is None:
            return None
        if node.type == "call_expression":
            node = node.child_by_field_name("function")
        base, attrs = _chain(node, self.source)
        if base.type not in ("identifier", "type_identifier"):
            return None
        return _reach((self.module,), self._text(base), attrs, space, self.predefined)[0]

    def _base(self, node: Any, space: int) -> tuple[tuple[str, ...] | None, str, bool]:
        """A base as its import reaches it, else as written when the file binds it nowhere (None: no name, or one the
        file binds other than by an import, such as a class of its own); its last step ("" for none); and whether it is
        a builtin error, or a class of the file before it that is an exception, by its bare name."""
        if node.type == "generic_type":
            node = node.child_by_field_name("name")
        base, attrs = _chain(node, self.source)
        if base.type not in ("identifier", "type_identifier"):
            return None, "", False
        name = self._text(base)
        reached = _reach((self.module,), name, attrs, space, frozenset())[0]
        if reached is None and _find((self.module,), name, space) is None:
            reached = (name, *attrs)
        error = not attrs and (name in self.errors or name in self.exceptions)
        return reached, attrs[-1] if attrs else name, error

    def _class(self, outer: Any, node: Any, name: str, public: bool, body: Any | None,
               wrapped: tuple[str, ...] | None = None) -> None:
        """A class, an interface or an object type, with its methods and its pieces."""
        members = [child for child in body.named_children if child.type != "comment"] if body is not None else []
        read = [self._base(base, space) for base, space in _bases(node)]
        bases = tuple(ref for ref, _, _ in read)
        exception = node.type in _CLASS_DECLARATIONS and any(error for _, _, error in read)
        if exception:
            self.exceptions.add(name)
        methods = self._methods(members, name)
        fields, types, attributes, held = self._properties(members)
        line = self._line(next(child for child in node.children if child.type != "decorator"))
        shape = node.type == "interface_declaration" or body is not None and body.type == "object_type"
        called = any(member.type in _CALLED for member in members)
        record = (not methods and not called) if shape else all(method.name == "constructor" for method in methods)
        decorators = [child for child in (*outer.children, *node.children) if child.type == "decorator"]
        port = bool(methods) or any(member.type == "call_signature" for member in members)
        interface = any((mark.keyword and _keyword(node, mark.keyword) and port) or (mark.base and mark.base in bases)
                        for mark in self.interface)
        immutable = any(
            (mark.fields and bool(held) and all(_keyword(declared, mark.fields) for declared in held))
            or (mark.type and mark.type == wrapped) or (mark.base and mark.base in bases)
            or (mark.decorator and not mark.keywords and any(
                self._reached(decorator.named_children[0], _VALUE) == mark.decorator for decorator in decorators))
            for mark in self.immutable)
        self.classes.append(Class(line, name, bases, methods, attributes, _named(list(_nodes(outer)), self.source) - {name},
                                  exception, fields, types, immutable, interface, public, record,
                                  tuple(written for _, written, _ in read)))
        self.pieces.append(Piece(CLASS, name, self._line(outer), self._last(outer)))

    def _methods(self, members: list[Any], owner: str) -> tuple[Method, ...]:
        """The methods of a body, overloads as one at the first one's line with the last one's return annotation, and
        the properties of an interface or object type whose type is a function type; each method a function of the
        class, and a piece from its first decorator."""
        found: list[Method] = []
        decorators: dict[int, list[Any]] = {}
        pending: list[Any] = []
        for member in members:
            if member.type == "decorator":
                pending.append(member)
                continue
            decorators[member.id], pending = pending, []
        for group in _overloads([(member, member) for member in members if member.type != "decorator"], self.source):
            first, last = group[0][1], group[-1][1]
            if first.type in _METHODS:
                name = self._text(first.child_by_field_name("name"))
                found.append(Method(self._line(first), name, _annotation(last.child_by_field_name("return_type"),
                                                                         self.source)))
                hidden = first.child_by_field_name("name").type == "private_property_identifier" or any(
                    child.type == "accessibility_modifier" and self._text(child) in _HIDDEN for child in first.children)
                self.functions.append(self._function(self._line(first), name, [item[1] for item in group], owner,
                                                     not hidden, decorators[first.id]))
                start = (decorators[first.id] or [first])[0]
                self.pieces.append(Piece(METHOD, name, self._line(start), self._last(last), owner))
            elif first.type == "property_signature":
                typed = first.child_by_field_name("type")
                kind = next((child for child in typed.named_children if child.type != "comment"), None) if typed else None
                if kind is not None and kind.type == "function_type":
                    found.append(Method(self._line(first), self._text(first.child_by_field_name("name")),
                                        _annotation(kind.child_by_field_name("return_type"), self.source)))
        return tuple(found)

    def _function(self, line: int, name: str, written: list[Any], owner: str = "", public: bool = True,
                  decorators: list[Any] | None = None) -> Function:
        """A function from the declarations that write it, overloads first and the one with its body next, then the
        annotation of the const it is the value of, when it has one; a method when it has an owner, with the
        decorators written before it."""
        decorators = decorators or []
        source = self.source
        last = next(node for node in reversed(written) if node.type in _FUNCTIONS)
        receiver = bool(owner) and not _keyword(last, "static")
        parameters, star = _parameters(last, source, receiver)
        signature = Signature(tuple(parameter.name for parameter in (parameters[:-1] if star else parameters)), star=star)
        body = last.child_by_field_name("body")
        read = _Body(source, self.reached).read(body)
        returns = last.child_by_field_name("return_type")
        sole_call = _sole_call(body, source)
        named = _named([node for declared in (*decorators, *written) for node in _nodes(declared)], source)
        loop = self._loop(last, body)
        return Function(line, name, (loop,) if loop is not None else (), read.mentions, read.blocks, read.asserts, owner,
                        read.statements,
                        _shape(last, body, signature, read, source), bool(decorators), signature, sole_call,
                        _returned(returns, source),
                        read.inert, _forwards(bool(decorators), signature, sole_call) if owner else "", named,
                        read.expressions, public, tuple(parameters), _annotation(returns, source) or "")

    def tests(self, nodes: list[Any], functions: tuple[Function, ...], declared: tuple[TestForm, ...]) -> tuple[Test, ...]:
        """The tests the file declares by the forms, in the order of their line: each function whose name matches a
        function form's pattern, its body the function itself, and each call, at any depth, of what a call form
        lists, its title and its body the arguments at the form's places."""
        found = [Test(function.line, function.name, form, False, function) for function in functions
                 if (form := next((index for index, held in enumerate(declared)
                                   if held.function and name_matches(held.function, function.name)), None)) is not None]
        for node in nodes:
            reached = self.reached.get(node.id) if node.type == "call_expression" else None
            form = next((index for index, held in enumerate(declared) if reached in held.call), None)
            if form is not None:
                found.append(self._test(node, form, declared[form]))
        return tuple(sorted(found, key=lambda test: test.line))

    def _test(self, node: Any, index: int, form: TestForm) -> Test:
        """The test a call declares: titled by a string at the form's title, its body the function at its body, read
        as any function is; an empty function at the call's line when no function is there."""
        arguments = node.child_by_field_name("arguments")
        values = [child for child in arguments.named_children if child.type != "comment"] if arguments else []
        title, body = _placed(values, form.title), _placed(values, form.body)
        titled = title is not None and _whole_string(title)
        line = self._line(node)
        if body is None or body.type not in _EXPRESSIONS:
            function = Function(line, _ANONYMOUS)
        else:
            named = body.child_by_field_name("name")
            function = self._function(self._line(body), self._text(named) if named is not None else _ANONYMOUS, [body])
        return Test(line, _string(self._text(title)) if titled else "", index, titled, function)

    def _loop(self, node: Any, body: Any | None) -> Table | None:
        """The table the first for-of of a function's own body runs, read in the first loop form the reader reads and
        tagged with that form's index, its line and the line that runs its rows that of the loop (see the module's
        docstring); None when no such form is handed, the body has no for-of of its own, or that loop holds none."""
        index = next((i for i, form in enumerate(self.forms) if _reads_loop(form)), None)
        statements = body.named_children if body is not None and body.type == "statement_block" else []
        loop = next((child for child in statements if child.type == "for_in_statement" and _keyword(child, "of")), None)
        if index is None or loop is None or _keyword(loop, "await"):
            return None
        columns = _loop_columns(loop, self.source)
        if columns is None:
            return None
        values = _uncast(loop.child_by_field_name("right"))
        if values.type == "identifier":
            name = self._text(values)
            if name in _bound(node, self.source) or name not in self.module.spaces[_VALUE]:
                return None
            values = self.lists.get(name)
        elif values.type != "array":
            return None
        rows = None
        if values is not None and not any(child.type == "spread_element" for child in values.named_children):
            rows = tuple(self._row(child, self.forms[index]) for child in values.named_children if child.type != "comment")
        line = self._line(loop)
        return Table(line, columns, rows, form=index, runs=line)

    def _row(self, node: Any, form: TableForm) -> Row:
        """A literal row: an array with no spread value is written, its cells the names heading its values and its id
        the string at the form's position, by the text it stands for; any other value is not written, and has no id
        and no cells."""
        if node.type != "array" or any(child.type == "spread_element" for child in node.named_children):
            return Row(self._line(node), False, None, ())
        cells = [child for child in node.named_children if child.type != "comment"]
        at = cells[form.id.position] if form.id.position is not None and form.id.position < len(cells) else None
        given = _string(self._text(at)) if at is not None and _whole_string(at) else None
        return Row(self._line(node), True, given, tuple(_head(cell, self.source) for cell in cells))

    def _properties(self, members: list[Any]) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], list[Any]]:
        """The fields of a body and their annotations, in order (no static one, and none with no annotation); its
        attributes, its properties and those its methods assign on `this`; and every property not static, which an
        immutable record marks."""
        fields: list[str] = []
        types: list[str] = []
        attributes: list[str] = []
        held: list[Any] = []
        assigned: list[str] = []
        for member in members:
            declared: list[tuple[Any, Any]] = []
            if member.type in _PROPERTIES:
                declared = [(member, member.child_by_field_name("name"))]
            elif member.type == "method_definition":
                if self._text(member.child_by_field_name("name")) == "constructor":
                    parameters = member.child_by_field_name("parameters")
                    declared = [(parameter, parameter.child_by_field_name("pattern"))
                                for parameter in (parameters.named_children if parameters else [])
                                if parameter.type in _PARAMETERS and _property(parameter)]
                assigned += _this_assigned(member, self.source)
            for node, name in declared:
                attributes.append(self._text(name))
                if _keyword(node, "static"):
                    continue
                held.append(node)
                annotation = node.child_by_field_name("type")
                if annotation is not None:
                    fields.append(self._text(name))
                    types.append(_annotation(annotation, self.source) or "")
        return tuple(fields), tuple(types), tuple(dict.fromkeys(attributes + assigned)), held


def _string(written: str) -> str:
    """The text a string or a template with no substitution stands for, as written with its quotes: each escape
    decoded (`\\n`, `\\t`, `\\'`, `\\"`, `\\\\`, `\\uXXXX`, `\\u{X}`, `\\xXX`, ...), and a line continuation dropped."""
    return _ESCAPE.sub(_unescaped, written[1:-1])


def _unescaped(match: re.Match[str]) -> str:
    """The character one escape stands for."""
    escaped = match.group(1)
    if escaped[0] in "ux" and len(escaped) > 1:
        return chr(int(escaped.lstrip("ux").strip("{}"), 16))
    return _ESCAPES.get(escaped, escaped)


def _placed(values: list[Any], place: Place | None) -> Any | None:
    """The argument at a place's position, a negative one counted from the end; None when the call has none there, or
    the place gives none (TypeScript passes no argument by keyword)."""
    if place is None or place.position is None or not -len(values) <= place.position < len(values):
        return None
    return values[place.position]


def _reads_loop(form: TableForm) -> bool:
    """Whether the reader reads tables in the form: a loop of the test's body, its column names the names the loop
    binds, a row a literal with its id at a position."""
    return form.loop and form.columns_from == "bound" and not form.row and form.id.position is not None


def _loop_columns(loop: Any, source: _Text) -> tuple[str, ...] | None:
    """The names a for-of head declares, in order: one name, or an array pattern of names with none nested, defaulted
    or rest; None for a head that declares nothing or any other pattern."""
    target = loop.child_by_field_name("left")
    if not any(child.type in ("var", "let", "const") for child in loop.children):
        return None
    if target.type == "identifier":
        return (_written(target, source),)
    names = [child for child in target.named_children if child.type != "comment"] if target.type == "array_pattern" else []
    if names and all(child.type == "identifier" for child in names):
        return tuple(_written(child, source) for child in names)
    return None


def _uncast(node: Any) -> Any:
    """A value without the parentheses around it and the `as` or `satisfies` it is written with (`[...] as const`)."""
    while node.type in _CAST or node.type == "parenthesized_expression":
        node = next(child for child in node.named_children if child.type != "comment")
    return node


def _lists(root: Any, module: _Scope, source: _Text) -> dict[str, Any]:
    """The names a top-level `const` binds, and nothing else binds, to an array literal, with that array."""
    found: dict[str, Any] = {}
    for _, node in _top(root):
        if node.type != "lexical_declaration" or node.children[0].type != "const":
            continue
        for declarator in node.named_children:
            pattern = declarator.child_by_field_name("name") if declarator.type == "variable_declarator" else None
            value = declarator.child_by_field_name("value") if pattern is not None else None
            if pattern is not None and pattern.type == "identifier" and value is not None:
                name, value = _written(pattern, source), _uncast(value)
                if value.type == "array" and module.counts.get(name) == 1:
                    found[name] = value
    return found


def _bound(node: Any, source: _Text) -> set[str]:
    """The names a function binds itself: its parameters, and what its body declares outside the functions nested in
    it (a function declared there by its name)."""
    names = {_written(name, source) for pattern in _patterns(node) for name in _names(pattern)}
    stack = [node.child_by_field_name("body")]
    while stack:
        inner = stack.pop()
        if inner is None:
            continue
        kind, field = inner.type, inner.child_by_field_name
        pattern = None
        if kind == "variable_declarator" or kind in _DECLARED or kind in _CLASS_DECLARATIONS:
            pattern = field("name")
        elif kind == "catch_clause":
            pattern = field("parameter")
        elif kind == "for_in_statement" and any(child.type in ("var", "let", "const") for child in inner.children):
            pattern = field("left")
        names.update(_written(name, source) for name in _names(pattern))
        if kind not in _FUNCTIONS:
            stack.extend(inner.named_children)
    return names


def _head(node: Any, source: _Text) -> str | None:
    """The name that heads a value: a call's or a `new`'s callee, a bare name, a member's last name."""
    if node.type in ("call_expression", "new_expression"):
        node = node.child_by_field_name("function" if node.type == "call_expression" else "constructor")
    if node.type == "identifier":
        return _written(node, source)
    return _written(node.child_by_field_name("property"), source) if node.type == "member_expression" else None


def _top(root: Any) -> Iterable[tuple[Any, Any]]:
    """Each statement of the top level with what it declares: the declaration or value an export writes, else the
    statement itself; an export of names, or from another module, declares none."""
    for statement in root.named_children:
        node = statement
        if statement.type == "export_statement":
            node = statement.child_by_field_name("declaration") or statement.child_by_field_name("value")
        if node is not None:
            yield statement, node


def _exported(root: Any, source: _Text) -> frozenset[str]:
    """The names an export of the top level makes public by name: `export { x }`, `export default x` and
    `export = x`."""
    names: set[str] = set()
    for statement in root.named_children:
        if statement.type != "export_statement" or statement.child_by_field_name("source") is not None:
            continue
        for child in statement.named_children:
            if child.type == "identifier":
                names.add(_written(child, source))
            elif child.type == "export_clause":
                names.update(_written(specifier.child_by_field_name("name"), source)
                             for specifier in child.named_children if specifier.type == "export_specifier")
    return frozenset(names)


_DECLARES = _TOP_FUNCTIONS | _CLASSES_WRITTEN | {"type_alias_declaration", "enum_declaration"}
"""The declarations of the top level the surface holds, beside a namespace, a variable statement and an exported
default."""
_BODIES = frozenset({"statement_block", "class_static_block", "decorator", "comment"})
"""The nodes the surface never reads: a body, a class's static block, a decorator and a comment."""
_BINDERS = frozenset({"name", "pattern", "parameter"})
"""The fields whose child a declaration, a parameter, a type parameter or a mapped type binds, which is no reference
(but in the nodes of _NAMING)."""
_NAMED_BY = frozenset({"generic_type", "jsx_opening_element", "jsx_self_closing_element"})
"""The nodes whose name is a reference: a generic type's (`Map<K, V>`) and an element's."""
_REFERENCES = frozenset({"type_identifier", "identifier", "shorthand_property_identifier"})
"""The names the surface refers to: a type's, and a value's outside a body, which its inferred type derives from."""


def _surface_of(root: Any, source: _Text, exported: frozenset[str]) -> tuple[Surface, ...]:
    """Each declaration of the top level as the types the file makes public reach it: each name it binds (each name of
    a destructuring, `default` for one written with none, and for an exported default expression), whether an export
    makes it public, by any form, whether it is a shape (an interface, or a type alias of an object type), and the
    names its surface refers to (see _surface); an augmentation (`declare global`, `declare module "m"`) public, binding
    no name. A statement that declares nothing (an import, an export of names, an expression) is none."""
    found: list[Surface] = []
    for group in _overloads(list(_top(root)), source):
        outer, first = group[0]
        written = outer.type == "export_statement"
        ambient = first.type == "ambient_declaration"
        nodes = [_declaring(item[1]) for item in group]
        node = nodes[0]
        if node.type == "statement_block" or _namespace(node) and node.child_by_field_name("name").type == "string":
            members = node.named_children if node.type == "statement_block" else [node]
            found.append(Surface("", True, False, _surface(members, source, every=True)))
        elif node.type in ("lexical_declaration", "variable_declaration"):
            for declarator in (child for child in node.named_children if child.type == "variable_declarator"):
                refers = _surface([declarator], source)
                found += [Surface(name, written or name in exported, False, refers)
                          for name in (_written(bound, source) for bound in _names(declarator.child_by_field_name("name")))]
        elif written and _child_is(outer, "value", first) and node.type not in _DECLARES and not _namespace(node):
            found.append(Surface("default", True, False, _surface([node], source)))
        elif node.type in _DECLARES or _namespace(node):
            name, value = _declared_name(node, source), node.child_by_field_name("value")
            shape = node.type == "interface_declaration" or (
                node.type == "type_alias_declaration" and value is not None and value.type in ("object_type", "generic_type"))
            found.append(Surface(name, written or name in exported, shape,
                                 frozenset() if node.type == "enum_declaration" else _surface(nodes, source, ambient)))
    return tuple(found)


def _declaring(statement: Any) -> Any:
    """What a statement declares: an ambient one's declaration (`declare function f(): void` its signature, `declare
    global {}` its block), a namespace an expression statement writes, else the statement itself."""
    if statement.type == "ambient_declaration":
        return next(child for child in statement.named_children if child.type != "comment")
    if statement.type == "expression_statement" and statement.named_children \
            and _namespace(statement.named_children[0]):
        return statement.named_children[0]
    return statement


def _surface(nodes: list[Any], source: _Text, every: bool = False) -> frozenset[str]:
    """The names the surface of a declaration refers to, each overload of it given: every type name it writes and every
    value name, outside a body (a function's, a method's, an arrow's expression, a class's static block), but what it,
    a parameter of it, a type parameter or a mapped type binds, and those a type parameter of it binds; of a member of
    a namespace (`ns.T`), the namespace. Of a class, of each member that is not private (written `private`, or named
    with `#`); of a namespace, each member it exports, every member in an ambient one (every)."""
    bound = {_written(parameter.child_by_field_name("name"), source) for node in nodes for parameter in _nodes(node)
             if parameter.type == "type_parameter"}
    found: set[str] = set()
    stack = [(node, every) for node in nodes]
    while stack:
        node, every = stack.pop()
        kind = node.type
        if kind in _BODIES:
            continue
        if kind in _REFERENCES:
            found.add(_written(node, source))
        elif kind == "nested_type_identifier":
            stack.append((node.named_children[0], every))
        elif _namespace(node):
            body = node.child_by_field_name("body")
            stack += [(_exported_member(statement, every), every) for statement in
                      (body.named_children if body is not None else []) if _exported_member(statement, every) is not None]
        elif kind == "class_body":
            stack += [(member, every) for member in node.named_children if not _private(member, source)]
        else:
            stack += [(child, every) for at, child in enumerate(node.children) if child.is_named
                      and not (node.field_name_for_child(at) in _BINDERS and kind not in _NAMED_BY)
                      and not (kind == "arrow_function" and node.field_name_for_child(at) == "body")]
    return frozenset(found) - bound


def _exported_member(statement: Any, every: bool) -> Any | None:
    """What a statement of a namespace's body puts on its surface: what an export of it declares, or, in an ambient
    namespace (every), what it declares; None for anything else."""
    if statement.type == "export_statement":
        return statement.child_by_field_name("declaration") or statement.child_by_field_name("value")
    return _declaring(statement) if every and statement.type != "comment" else None


def _private(member: Any, source: _Text) -> bool:
    """Whether a member of a class's body is private: written `private`, or named with `#`."""
    name = member.child_by_field_name("name")
    return name is not None and name.type == "private_property_identifier" or any(
        child.type == "accessibility_modifier" and _written(child, source) == "private" for child in member.children)


def _renamed(root: Any, source: _Text) -> tuple[tuple[str, str], ...]:
    """Each declaration of the top level an export makes public under another name than its own, as (that name, its
    own): `export default` of a declaration (`default` for itself when it has no name) or of a name, and
    `export { x as y }`; an export that names a source re-exports another file's and is left out."""
    found: list[tuple[str, str]] = []
    for statement in root.named_children:
        if statement.type != "export_statement" or statement.child_by_field_name("source") is not None:
            continue
        declaration, value = statement.child_by_field_name("declaration"), statement.child_by_field_name("value")
        if _keyword(statement, "default") and declaration is not None:
            found.append(("default", _declared_name(declaration, source)))
        elif _keyword(statement, "default") and value is not None:
            found.append(("default", _written(value, source) if value.type == "identifier" else "default"))
        for clause in (child for child in statement.named_children if child.type == "export_clause"):
            for specifier in (child for child in clause.named_children if child.type == "export_specifier"):
                name, alias = specifier.child_by_field_name("name"), specifier.child_by_field_name("alias")
                if alias is not None and _written(alias, source) != _written(name, source):
                    found.append((_written(alias, source), _written(name, source)))
    return tuple(found)


def _declared_name(node: Any, source: _Text) -> str:
    """The name a declaration declares, `default` for one written with none (`export default class {}`)."""
    name = node.child_by_field_name("name")
    return _written(name, source) if name is not None else "default"


def _overloads(items: list[tuple[Any, Any]], source: _Text) -> list[list[tuple[Any, Any]]]:
    """The items in order, each run of signatures of one name, and the one of that name that ends it, as one."""
    groups: list[list[tuple[Any, Any]]] = []
    for item in items:
        last = groups[-1][-1][1] if groups else None
        if (last is not None and last.type in _SIGNATURES and item[1].type in _SIGNATURES | _DECLARED | _METHODS
                and _declared_name(last, source) == _declared_name(item[1], source)):
            groups[-1].append(item)
        else:
            groups.append([item])
    return groups


def _bases(node: Any) -> list[tuple[Any, int]]:
    """Each base a declaration names, with the space it is read in: a class's `extends` value, then its `implements`
    types, and an interface's `extends` types."""
    found: list[tuple[Any, int]] = []
    for child in node.named_children:
        for clause in child.named_children if child.type == "class_heritage" else [child]:
            if clause.type == "extends_clause":
                found += [(value, _VALUE) for value in clause.children_by_field_name("value")]
            elif clause.type in ("implements_clause", "extends_type_clause"):
                found += [(base, _TYPE) for base in clause.named_children if base.type != "comment"]
    return found


def _union(node: Any, source: _Text) -> tuple[str, ...] | None:
    """The bare type names a union joins, in order; None when one of its members is anything else."""
    members: list[str] = []
    stack = [node]
    while stack:
        member = stack.pop()
        if member.type == "union_type":
            stack.extend(reversed([child for child in member.named_children if child.type != "comment"]))
        elif member.type == "type_identifier":
            members.append(_written(member, source))
        else:
            return None
    return tuple(members)


def _annotation(node: Any | None, source: _Text) -> str | None:
    """A type as written, without the colon that annotates with it; None for none."""
    if node is None:
        return None
    written = _written(node, source)
    return written[1:].strip() if node.type.endswith("_annotation") and written.startswith(":") else written


def _property(parameter: Any) -> bool:
    """Whether a constructor's parameter is a property of the class: written with an accessibility keyword,
    `readonly` or `override`."""
    return any(child.type == "accessibility_modifier" or (not child.is_named and child.type in ("readonly", "override"))
               for child in parameter.children)


def _this_assigned(method: Any, source: _Text) -> list[str]:
    """The names a method assigns on `this` (`this.x = ...`, `this.x += ...`), in order, in arrows nested in it too,
    but not in a function, a method or a class nested in it, which bind `this` anew."""
    found: list[str] = []
    body = method.child_by_field_name("body")
    stack = [body] if body is not None else []
    while stack:
        node = stack.pop()
        if node.type in ("assignment_expression", "augmented_assignment_expression"):
            left = node.child_by_field_name("left")
            if left.type == "member_expression" and left.child_by_field_name("object").type == "this":
                found.append(_written(left.child_by_field_name("property"), source))
        if node.type not in _THIS and node.type not in ("method_definition", "class", "class_declaration"):
            stack.extend(reversed(node.named_children))
    return found


_STATEMENTS = frozenset({"expression_statement", "return_statement", "if_statement", "for_statement", "for_in_statement",
                         "while_statement", "do_statement", "switch_statement", "try_statement", "break_statement",
                         "continue_statement", "throw_statement", "empty_statement", "lexical_declaration",
                         "variable_declaration", "function_declaration", "generator_function_declaration",
                         "function_signature", "class_declaration", "abstract_class_declaration", "labeled_statement",
                         "debugger_statement", "with_statement", "interface_declaration", "type_alias_declaration",
                         "enum_declaration", "ambient_declaration"})
"""The statements a body is counted in; a block in braces is none, as its statements are counted."""
_OPENS = {"if_statement": "if", "switch_statement": "switch", "try_statement": "try", "for_statement": "for",
          "for_in_statement": "for", "while_statement": "while", "do_statement": "do"}
"""Each statement that opens a block, by the keyword the data file's branching names it with (for-in and for-of are
for)."""
_CHOICES = {"ternary_expression": "?"}
"""Each expression that chooses between values, by what the data file's branching_expressions records it as."""
_ASSERT = "node:assert"
"""The first step of what node:assert and node:assert/strict export, whose calls are a function's asserts."""
_UNANNOTATED = frozenset({"comment", "type_annotation", "opting_type_annotation", "omitting_type_annotation",
                          "adding_type_annotation", "asserts_annotation", "type_predicate_annotation",
                          "type_parameters", "type_arguments", "interface_declaration", "type_alias_declaration"})
"""The nodes a shape leaves out: comments, type annotations, type parameters and type arguments, and the declarations
of a type alone."""
_CAST = frozenset({"as_expression", "satisfies_expression"})
"""The expressions a shape reads by their value alone, the type they cast to or check against left out."""
_DEFAULTED = frozenset({"assignment_pattern", "object_assignment_pattern"})
"""The patterns that give a default, which a shape reads by what they bind alone in a parameter's pattern (in the
body, a default is code the function runs, and shows)."""
_PUNCTUATION = frozenset({";", ","})
"""The tokens a shape leaves out, which an automatic semicolon or a trailing comma makes optional."""
_SHAPE = "typescript:"
"""What every shape of this reader starts with, so that none equals the fingerprint of another language's reader."""


@dataclass(frozen=True)
class _Bodied:
    """What a function's body holds: how many statements, nested ones included, how many of them are inert, each
    that opens a block and each choice, by line and keyword, every name it uses, and whether it asserts."""
    statements: int
    inert: int
    blocks: tuple[tuple[int, str], ...]
    expressions: tuple[tuple[int, str], ...]
    mentions: frozenset[str]
    asserts: bool


class _Body:
    """The reading of one function's body, every node of it in the order of the text, nested functions included."""

    def __init__(self, source: _Text, reached: dict[int, tuple[str, ...]]):
        self.source, self.reached = source, reached

    def read(self, body: Any | None) -> _Bodied:
        """The body read: a block by its statements, an arrow's expression body as one statement."""
        if body is None:
            return _Bodied(0, 0, (), (), frozenset(), False)
        statements = 0 if body.type == "statement_block" else 1
        inert, head = set(_directives(body)), set()
        blocks: list[tuple[int, str]] = []
        choices: list[tuple[int, str]] = []
        mentions: set[str] = set()
        asserts = False
        for node in _nodes(body):
            kind, line = node.type, self.source.place(node.start_byte)[0]
            if kind in _STATEMENTS and node.id not in head:
                statements += 1
                if kind == "empty_statement":
                    inert.add(node.id)
            if kind in _FUNCTIONS:
                inert.update(_directives(node.child_by_field_name("body")))
            elif kind == "for_statement":
                head.update(child.id for name in ("initializer", "condition")
                            for child in node.children_by_field_name(name))
            elif kind in ("identifier", "type_identifier", "shorthand_property_identifier"):
                mentions.add(_written(node, self.source))
            elif kind == "member_expression":
                mentions.add(_written(node.child_by_field_name("property"), self.source))
            elif kind == "call_expression":
                asserts = asserts or self.reached.get(node.id, ())[:1] == (_ASSERT,)
            if kind in _OPENS:
                blocks.append((line, _OPENS[kind]))
            elif kind in _CHOICES:
                choices.append((line, _CHOICES[kind]))
        return _Bodied(statements, len(inert), tuple(sorted(blocks)), tuple(sorted(choices)), frozenset(mentions),
                       asserts)


def _directives(body: Any | None) -> list[int]:
    """The statements of a function's directive prologue (`"use strict";`): the expression statements of a string
    its body opens with."""
    found: list[int] = []
    for statement in body.named_children if body is not None and body.type == "statement_block" else ():
        if statement.type == "comment":
            continue
        values = [child for child in statement.named_children if child.type != "comment"]
        if statement.type != "expression_statement" or len(values) != 1 or values[0].type != "string":
            break
        found.append(statement.id)
    return found


def _parameters(node: Any, source: _Text, receiver: bool) -> tuple[list[Parameter], str]:
    """Each parameter of a function in order, `this` first for a method's receiver and a `this:` pseudo-parameter
    dropped, the name as written (a destructuring by its text, a rest parameter without its `...`), its annotation as
    written and whether it is optional or has a default; and the name of its rest parameter ("" for none)."""
    found = [Parameter("this")] if receiver else []
    star = ""
    for parameter, pattern in _declared_parameters(node):
        if parameter is None:
            found.append(Parameter(_written(pattern, source)))
            continue
        annotation = _annotation(parameter.child_by_field_name("type"), source) or ""
        if pattern.type == "rest_pattern":
            star = _written(pattern, source).removeprefix("...").strip()
            found.append(Parameter(star, annotation))
            continue
        defaulted = parameter.type == "optional_parameter" or parameter.child_by_field_name("value") is not None
        found.append(Parameter(_written(pattern, source), annotation, defaulted))
    return found, star


def _sole_call(body: Any | None, source: _Text) -> SoleCall | None:
    """The one call a body returns or makes, its directives aside, perhaps awaited, or the one an arrow's expression
    body is (see SoleCall); TypeScript passes no argument by keyword."""
    if body is None:
        return None
    returned, value = True, body
    if body.type == "statement_block":
        directives = set(_directives(body))
        statements = [child for child in body.named_children if child.type != "comment" and child.id not in directives]
        if len(statements) != 1 or statements[0].type not in ("return_statement", "expression_statement"):
            return None
        returned = statements[0].type == "return_statement"
        value = next((child for child in statements[0].named_children if child.type != "comment"), None)
    then: list[str] = []
    while returned and value is not None and value.type == "member_expression":
        then.insert(0, _written(value.child_by_field_name("property"), source))
        value = value.child_by_field_name("object")
    while value is not None and value.type in ("parenthesized_expression", "await_expression"):
        value = next((child for child in value.named_children if child.type != "comment"), None)
    if value is None or value.type != "call_expression":
        return None
    names: list[str] = []
    chain = value.child_by_field_name("function")
    while chain.type in ("member_expression", "non_null_expression"):
        if chain.type == "member_expression":
            names.insert(0, _written(chain.child_by_field_name("property"), source))
            chain = chain.child_by_field_name("object")
        else:
            chain = chain.named_children[0]
    callee = (_written(chain, source), *names) if chain.type in ("identifier", "this") else ()
    arguments = value.child_by_field_name("arguments")
    args = tuple(_passed(argument, source) for argument in (arguments.named_children if arguments is not None else ())
                 if argument.type != "comment")
    return SoleCall(callee, args, (), tuple(then))


def _passed(argument: Any, source: _Text) -> str:
    """An argument as the bare name it passes, `...` before a spread one, "" for any other expression."""
    if argument.type == "identifier":
        return _written(argument, source)
    spread = argument.named_children[0] if argument.type == "spread_element" and argument.named_children else None
    return f"...{_written(spread, source)}" if spread is not None and spread.type == "identifier" else ""


def _forwards(decorated: bool, signature: Signature, call: SoleCall | None) -> str:
    """The dotted callee a method with no decorator passes each of its parameters straight on to (a rest one as
    `...args`), on a chain of at least two members of `this`; "" for a method that does more, or a static one."""
    if decorated or call is None or signature.positional[:1] != ("this",):
        return ""
    if call.callee[:1] != ("this",) or len(call.callee) < 3:
        return ""
    others = signature.positional[1:]
    spread = f"...{signature.star}" if signature.star else ""
    if not all((spread and arg == spread) or (arg and not arg.startswith("...") and arg in others) for arg in call.args):
        return ""
    return ".".join(call.callee) if sorted(call.args) == sorted([*others, *([spread] if spread else [])]) else ""


def _shape(node: Any, body: Any | None, signature: Signature, read: _Bodied, source: _Text) -> str:
    """The function's fingerprint (see the module's docstring), "" when its body has no real statement."""
    if body is None or read.statements == read.inert:
        return ""
    numbered: dict[str, str] = {}
    binders = [name for parameter in _patterns(node) for name in _names(parameter)]
    for inner in _nodes(body):
        binders += [name for pattern in _binding(inner) for name in _names(pattern)]
    for name in binders:
        numbered.setdefault(_written(name, source), f"_{len(numbered)}")
    tokens: list[str] = [str(_keyword(node, "async")), str(_keyword(node, "*")), str(len(signature.positional)),
                         str(bool(signature.star))]
    stack = [(body, False), *((pattern, True) for pattern in reversed(_patterns(node)))]
    while stack:
        inner, parameter = stack.pop()
        if inner.type == "string" or not inner.child_count:
            text = _written(inner, source)
            if inner.type == "string":
                tokens.append(f"string:{text[1:-1]}")
            elif inner.is_named:
                tokens.append(f"{inner.type}:{numbered.get(text, text) if inner.type == 'identifier' else text}")
            else:
                tokens.append(inner.type)
            continue
        if inner.type in _CAST or (parameter and inner.type in _DEFAULTED):
            kept = [inner.named_children[0] if inner.type in _CAST else inner.child_by_field_name("left")]
        else:
            kept = [child for child in inner.children if child.type not in _UNANNOTATED
                    and (child.is_named or child.type not in _PUNCTUATION)]
        tokens.append(f"{inner.type}/{len(kept)}")
        stack.extend((child, parameter) for child in reversed(kept))
    return _SHAPE + hashlib.sha1(json.dumps(tokens).encode()).hexdigest()


def _declared_parameters(node: Any) -> list[tuple[Any | None, Any]]:
    """Each parameter a function declares, in order, with the pattern it binds: an arrow's lone parameter written
    with no parentheses as (None, the name), and no `this:` pseudo-parameter."""
    single = node.child_by_field_name("parameter")
    if single is not None:
        return [(None, single)]
    written = node.child_by_field_name("parameters")
    found: list[tuple[Any | None, Any]] = []
    for parameter in written.named_children if written is not None else ():
        pattern = parameter.child_by_field_name("pattern") if parameter.type in _PARAMETERS else None
        if pattern is not None and pattern.type != "this":
            found.append((parameter, pattern))
    return found


def _patterns(node: Any) -> list[Any]:
    """The patterns a function's own parameters bind, in order."""
    return [pattern for _, pattern in _declared_parameters(node)]


def _returned(returns: Any | None, source: _Text) -> frozenset[str]:
    """The identifiers and type names a return annotation holds, but the parameter a type predicate or an `asserts`
    names (`x is B`, `asserts x`)."""
    nodes = list(_nodes(returns)) if returns is not None else []
    named: set[int] = set()
    for node in nodes:
        if node.type == "type_predicate" and node.child_by_field_name("name") is not None:
            named.add(node.child_by_field_name("name").id)
        elif node.type == "asserts":
            named.update(child.id for child in node.named_children if child.type == "identifier")
    return frozenset(_written(node, source) for node in nodes
                     if node.type in ("identifier", "type_identifier") and node.id not in named)


def _binding(node: Any) -> list[Any]:
    """The patterns a node of a body binds names by: a declaration's name, a nested function's parameters, a catch
    clause's parameter, a for-in or for-of head, and what an assignment rebinds."""
    kind, field = node.type, node.child_by_field_name
    if kind == "variable_declarator" or kind in _DECLARED or kind in _CLASS_DECLARATIONS or kind in _EXPRESSIONS:
        found = [field("name")] if field("name") is not None else []
        return found + (_patterns(node) if kind in _FUNCTIONS else [])
    if kind in _FUNCTIONS:
        return _patterns(node)
    if kind == "catch_clause":
        return [field("parameter")] if field("parameter") is not None else []
    if kind == "for_in_statement":
        return [field("left")]
    if kind in ("assignment_expression", "augmented_assignment_expression"):
        return [field("left")]
    return []

# Changelog

All notable changes of cluAiToolset. Format: Keep a Changelog; versions: SemVer.

## [Unreleased]

### Added

- Rename of a user feature (operator decision, 2026-12-21): `ompedit.rename_feature` and the manifest rename kind
  `"feature"` (with `"controller"`). It renames the `DefinedFeature` and every `<controller>-><old>` in scripts, event
  commands and TABLE values, and the myGrenton interface entries that name the feature (`"index"` with the
  controller's technical name as `"objectName"`). Refused when `<controller>-><old>` starts a longer name, when the
  name is used in code other than through that reference (`getVar("<old>")`, any string or long string) and when an
  interface names it in another way or cannot be read. A same-named feature of another controller is left alone in
  code, but a myGrenton entry of it still refuses the rename (the interface patch is not positional). OM has no such
  rename (from OM code); not yet opened in the OM GUI or sent (unconfirmed). `omp.py build` and
  `omp.py diff --manifest` follow the renamed feature and the changed interface files.

### Documentation

- `02-project-package.md` and the skill: an object can carry its controller's definition. On Gates it is a
  peripheral object of the Gate (HTTP request, Modbus object, Satel module; confirmed in snapshot); the toolset does
  not find such an object (`omp.py build`, `rename_object`, `set_property`, `set_event_commands`, each with its
  error text; checked on a real project). Separate review: findings on error texts, the Satel case in the skill and
  missing trust labels fixed before the commit. New design decision (operator, 2026-12-21): the operator replaces it
  in OM by a placeholder named after what it holds and a new object under the used name; a Satel module cannot be
  replaced and stays OM-only.

### Fixed

- `tests/test_docs.py`: the forbidden-content test no longer reads the git-ignored `work/` and `.local/` folders
  (the `**/*.lua.vd` pattern picked up unpacked packages there and failed on their binary files).

## [0.5.0] - 2026-12-05

Design change (operator decision, 2026-12-05): the toolset and everything it downloads live inside the folder the
user chose (the house folder). Seen on the first Windows run, where Claude had cloned into the house folder anyway,
installed Lua to the user profile, changed PATH, and `setup.py` took a Java 8 runtime from PATH instead of the Java
bundled with Object Manager. The 0.4.x rule "clone the toolset outside the house folder" is reversed.

### Changed

- New layout: the clone is `<house>/cluAiToolset/` and everything downloaded for the tools goes to
  `<house>/cluAiToolset/.local/` (git-ignored). Nothing changes PATH or a shell profile. What stays outside the house
  folder needs the user's consent, asked separately: the global skill copy in `~/.claude/skills` and system-wide
  installs (a JDK, Homebrew formulas, apt, winget; Lua 5.4 from Homebrew on macOS is the one Lua install outside the
  folder). The user installs Homebrew itself.
- Work files (unpacked package with `properties.xml`, script sources, manifest, tests, generated Lua, review
  material, draft output, `--keep-work` directories) live in `<toolset>/work/<project>-<x.y.z>/` (git-ignored), not
  in the system temporary directory, and Claude deletes that subfolder after the hand-over because it holds the
  project key. Tools that unpack a package only to read it keep using a short-lived system temporary directory that
  they delete themselves.
- `luatools.py` searches `CLUAI_LUAC` / `CLUAI_LUA`, then `<toolset>/.local/lua/` (also `bin/` and `usr/bin/`), then
  PATH and the known directories as before. The Linux download from the distribution packages now unpacks into
  `.local/lua/` instead of `~/.cache/cluAiToolset/lua53`; a Lua fetched there before 0.5.0 is not found any more, run
  `luatools.py --fetch` again.
- `setup.py` finds Object Manager itself when `--om-home` and `OM_HOME` are not given (Windows: Program Files,
  Program Files (x86), Desktop, Downloads; macOS: `/Applications`, `~/Applications`, Desktop, Downloads; Linux: home,
  `~/Desktop`, `~/Pulpit`; up to three levels below each; the newest version wins and every other hit is printed, so
  Claude asks which one sends the configuration). Its Java check then uses that Object Manager's Java. The path is
  written to `om-home.txt` next to the installed skill and into the "Installed copy:" line; `om-home.txt` and
  `python-path.txt` of an earlier run are removed when their value is no longer known. `om_generate.version_key` is
  public now.
- The skill looks for the toolset first as `./cluAiToolset` of the folder Claude was started in, then the
  "Installed copy:" path or `toolset-path.txt`, then `CLUAI_HOME`, so one global skill copy serves several house
  folders; when the house clone holds a different `SKILL.md`, Claude follows that one. An older global copy is
  reported outdated by `setup.py --check`; run `setup.py` again (with the user's consent) to refresh it.
- `luatools.py --fetch` also runs when only `lua` is missing, and on failure prints `fetch failed: ...` and exits 1.
  Install hints now name `--fetch`; the Windows hint uses `py -3 -I`.
- `templates/house-CLAUDE.md`, `SKILL.md` and `docs/07-workflow.md` drop the separate question for the clone and the
  PATH rules; they keep the question before the global skill copy, any system-wide install and any connection to a
  controller, and say that `cluAiToolset/` also changes by the Lua download and its git-ignored work files.

### Added

- `luatools.py --fetch` and `setup.py --fetch-lua` download the LuaBinaries 5.3.6 Windows zip
  (`lua-5.3.6_Win64_bin.zip` from SourceForge, plain `urllib`) into `.local/lua/` and extract three files
  (`lua53.exe`, `luac53.exe`, `lua53.dll`). Checked once with a real download on Linux (347700 bytes, the four
  expected files); the tests use a fake download and no network. `setup.py --fetch-lua` downloads and then only
  checks: it never installs the skill copy, also together with `--check`. macOS has no download and names the
  Homebrew command.
- `setup.py --where [<house folder>]` prints the toolset found in the order above.
- A manual install mode for advanced users (toolset cloned anywhere, system-wide Lua and JDK, `CLUAI_HOME`,
  `CLUAI_LUA`, `CLUAI_LUAC`, `OM_HOME`) works with the same tools and is described in `README.md` and
  `docs/07-workflow.md`.

### Documentation

- `README.md` (Polish): a testing-stage note in the "Uwaga" box, the new layout, the sections "Przykładowe rozmowy"
  (four short dialogues and further requests), "Bezpieczeństwo" and "Instalacja ręczna (dla zaawansowanych)", the
  tested systems stated as they are (Linux; macOS installed and built with OM 1.14.1; Windows installed only), one term
  "folder" throughout.
- `docs/architecture.md` lists the new functions; `docs/08-testing.md` and `docs/07-workflow.md` name the work folder.

## [0.4.19] - 2026-12-05

### Added

- `omp.py modules <dir|file.omp> [<controller>]`: per controller and module (sorted by serial) one line with serial,
  class, firmware, active flag and IO counts by type, then one line per IO object, then `modules: <n>`. Two entries
  with the same module serial are printed separately; virtual objects are not listed.
- `omp.py refs <dir|file.omp> <object>`: every use of an object (script lines, its own event commands, event commands
  of other objects, property values such as a thermostat source), matched as a whole OML name, then `refs: <n>`; exit
  1 when the object does not exist. A session no longer greps scripts, summary and `system.xml` by hand.

### Documentation

- `SKILL.md` quick reference and recipes and `docs/02-project-package.md` describe both commands.

## [0.4.18] - 2026-12-05

### Fixed

- `ompedit.py` used a regular expression with a backslash inside an f-string expression, which only Python 3.12+
  accepts, so the tools needed 3.12 instead of the stated 3.10 (seen on macOS); a test now scans every tool for
  this syntax.

## [0.4.17] - 2026-12-05

### Added

- `omp.py scripts <dir|file.omp>`: one line per script with its controller, parameters (name and type from the
  model) and purpose (first comment line of the script file that is not its name, `Word:` prefix removed, at most
  100 characters), sorted, then `scripts: <n>`. A session no longer parses `summary` or reads every script header.
- `tools/pyver.py`: every command line tool (`omp.py`, `om_generate.py`, `oml_lint.py`, `check_generated.py`,
  `compare_user_lua.py`, `clu_log.py`, `luatools.py`, `thermostat.py`) first checks the Python version and, below
  3.10, prints one line (`<tool>: needs Python 3.10 or newer, this is <x.y>; ...`) and exits 2.
- `setup.py` writes the full path of a Python 3.10+ interpreter (the running one, else the one it finds) into the
  "Installed copy:" line of the installed skill and into `python-path.txt`.

### Changed

- Skill: tools run with the interpreter named in the installed copy, never `python3` from PATH; quick reference and
  recipes list `omp.py scripts`.

### Fixed

- On macOS a session ran `omp.py` with the system Python 3.9 (`python3.15` was not on PATH) and got a SyntaxError
  from `ompedit.py` instead of a clear message; the interpreter path is now stated in the skill and old Pythons are
  refused early.

## [0.4.16] - 2026-12-05

### Added

- `omp.py features <dir|file.omp>`: lists the user features of every controller (type, default, persist), so no
  inline parsing of `summary` is needed.

### Changed

- Skill "Talking to the user": answers are short (op. 2026-12-05). The first sentence is the answer; questions about
  the project get the result only; no progress narration; the chat summary after a change has the package name, the
  changes, the user's steps and how to check, and refers to the CHANGELOG entry for the rest.

## [0.4.15] - 2026-12-05

### Fixed

- Tests: the Lua search tests no longer see the Homebrew directories of the machine they run on; on a Mac with
  lua@5.4 installed `test_nothing_found` failed after 0.4.12 (found on the first macOS update).

## [0.4.14] - 2026-12-05

### Fixed

- `om_generate.py` on macOS: the generator failed with `NoClassDefFoundError: com/grenton/om/utils/T (wrong name:
  com/grenton/om/utils/t)`. The OM jar holds 133 pairs of class files that differ only in case, and extracting the
  jar on the case-insensitive default file system merged them. The jar itself is now on the class path and only its
  nested `lib/*.jar` files are extracted. Checked on Linux with OM 1.14.0 and a real project (`ok=60 fail=0`, build
  `build: OK`); not run on macOS.

### Added

- `omp.py build --keep-work <dir>` with `--om-home` also writes the generated Lua of every controller to
  `<dir>/generated/<controller>/`, so a reviewer needs no second generator run.

### Changed

- Review policy (op. 2026-12-05, replaces "every package" of op. 2026-12-04): a change that alters behaviour is
  reviewed by a separate subagent; a simple change (new user features, renames, new timers, only the version and
  date lines and a removed header history block in scripts) by the main session, which records "review: main
  session (simple change)" in the CHANGELOG entry. Unsure: subagent. Changed in `07-workflow.md` 7a, the skill
  step 6a and checklist item 37.

## [0.4.13] - 2026-12-05

### Added

- Skill: a "Quick reference" section with what the toolset does itself and what the operator does in OM, one line per
  command, the full manifest with every key, recipes for frequent tasks and a table of task to doc section, so a
  session no longer reads whole docs or tool sources to learn what the toolset can do.
- `omp.py controllers` appends `persist=yes|no` to each `controller:` line: whether OM offers "persist" for a user
  feature on that controller. The other fields and their order are unchanged.

### Changed

- Skill, "Before the first change in a session": use the quick reference and read only the doc sections it names;
  `07-workflow.md` in full only when unsure about the process; `10-checklist.md` before hand-over stays.

### Documentation

- `docs/02-project-package.md`, "Controller identity": describes `persist=yes|no`.

## [0.4.12] - 2026-12-05

### Fixed

- Lua on macOS: setup finds the keg-only Homebrew `lua@5.4` and skips Homebrew's `lua`, which is now Lua 5.5; the
  install hint is `brew install lua@5.4`.

## [0.4.11] - 2026-12-05

### Changed

- README: full Polish language review (grammar, word forms, sentence order); the project is saved in the folder
  with File > Save project as, instead of the wrong "włóż plik" wording. No fact changed.

## [0.4.10] - 2026-12-05

### Added

- `setup.find_python`: when the running Python is older than 3.10 (macOS ships 3.9), a newer one on PATH, in
  Homebrew or python.org directories is found and named; the tools are then run with it (first macOS run).

### Changed

- macOS: Lua 5.4 from Homebrew (`brew install lua`) when there is no 5.3, because Homebrew no longer has lua@5.3
  (op. 2026-12-05); `luatools.version`, `LUA_VERSION=` line, setup notes 5.4; `oml_lint` blocks the 5.4-only local
  attributes `<const>` and `<close>`; required fact. Linux and Windows still require 5.3.
- README: Homebrew is required on macOS and installed by the user (administrator password) (op. 2026-12-05).
- The toolset is cloned outside the house folder, never into it (skill, README); found on the first macOS run.
- Polish wording: the installation is "system SmartHome Grenton", never "dom Grenton" (op. 2026-12-05); README
  (start prompt, folder name), skill rule; "Grenton SmartHome" in the skill description and the house template.

## [0.4.9] - 2026-12-05

### Added

- `luatools.find_brew`, `luatools.brew_hint`: Homebrew is found also outside PATH (`/opt/homebrew/bin`,
  `/usr/local/bin`); install hints name its full path; `setup.py` prints a `brew:` line on macOS.
- `om_generate.path_java`: a JDK installed keg-only by Homebrew (`opt/openjdk/bin`) is used when java on PATH is the
  macOS stub or lacks the compiler; `setup.py` checks the same java.

### Changed

- Nothing outside the folder Claude was started in changes without the user's explicit permission, asked separately
  for each item: toolset clone, skill copy, Lua cache, program installations, PATH changes (op. 2026-12-05). Skill,
  `docs/07-workflow.md`, `templates/house-CLAUDE.md`, README; setup runs `--check` first; required fact.

## [0.4.8] - 2026-12-05

### Added

- `omp.py controllers <dir|file.omp>` prints name, decimal serial number and IP address of every controller, as CLU
  discovery in Object Manager shows them; `omp.py build` prints the same `controller:` lines before `build:`.
- Handover (`docs/07-workflow.md`, skill) carries the controller table and the stop rule: cancel when OM shows other
  serial numbers, offers to assign found controllers to inactive ones or asks for a key (wrong project open;
  confirmed on device); required fact.
- `LICENSE` (MIT, op. 2026-12-05); README: risk and no-warranty notice, Object Manager, Java and Python required,
  the wrong-project check, licence section.

## [0.4.7] - 2026-12-04

### Added

- `docs/02-project-package.md` documents the `"params"` key of a new script entry in the manifest (already supported by
  `add_script`, undocumented until now) and that an empty default gives no `if p == nil` block; required fact.

### Changed

- `docs/04-writing-scripts.md`: local `plog`/`pdebug` helpers stay; a shared log script per controller was built
  and measured (about 1 % less code on a main CLU, none on a Gate) and rejected (op. 2026-12-04); required fact.

## [0.4.6] - 2026-12-04

### Changed

- Script headers are short; no change history or decision list in scripts, only in the house folder CHANGELOG,
  because comments reach the controller's `user.lua` (confirmed in snapshot) and take space on its volume
  (op. 2026-12-04).
  Skill, `docs/04-writing-scripts.md`, `docs/07-workflow.md`, required facts.

## [0.4.5] - 2026-12-04

### Changed

- Claude always answers the user in Polish (skill, `docs/07-workflow.md`, `templates/house-CLAUDE.md`, required fact in
  `tests/test_docs.py`; op. 2026-12-04). CHANGELOG entries of a house folder are written in Polish.

## [0.4.4] - 2026-12-04

### Added

- Script rename: `ompedit.rename_script(project, controller, old, new, convert_visual)` and the manifest rename kind
  `script` (with `controller`). It renames the tree node and the `Script` definition and changes
  `<controller>-><old>(` to `<controller>-><new>(` in every script and event command, not in TABLE values (OM's
  rule, from OM code). It also renames the files `.lua` and `.lua.vd` (design decision; OM writes the new files at
  save and leaves the old ones). A change of case only is allowed, as in OM. Refused when `<controller>-><old>`
  appears without `(` after it or when a script of the same controller uses `<old>` as plain Lua code (direct call,
  event handler), which OM does not check (design decision). `omp.py build` and `omp.py diff --manifest` follow the
  renamed files (package entry moves, summary), so a renamed script is not reported as removed, also when an object
  of another controller has the same name (the summary counts tree objects per name, `name_counts`).
- `docs/02-project-package.md` lists every rename OM has (from OM code): controller, script, virtual object, module
  IO, tree folder and module move. Tree folder renames and module moves stay in OM (op. 2026-12-04); OM has no user
  feature rename.

### Fixed

- Object rename: a reference through a tree folder (`<folder>-><object>->`), which OM also changes for a module IO,
  was left unchanged; such a rename is now refused.
- Package entry moves match a folder prefix (ending in `/`) or a whole entry name, never a longer name that starts
  with a moved file's name.

## [0.4.3] - 2026-12-04

### Added

- `omp.py thermostats <package>` (`tools/thermostat.py`): every thermostat's hysteresis, holiday value, point value,
  source, output and its weekly schedule decoded to °C. The schedule format (`Data`) is documented in
  `docs/05-objects-and-devices.md`; in automatic mode the schedule, not `PointValue`, sets the target.
- Schedule weekdays (stored Sunday first) and the suffix after the slots (written from `Max` alone), from OM code;
  `omp.py thermostats` prints the days by name and names slots where the suffix, read as a divisor (unconfirmed),
  and OM's editor formula disagree.
- `templates/house-CLAUDE.md`: rules for a house folder, copied to its `CLAUDE.md` at set-up. It names the toolset
  by its repository address, never by a path on one computer (op. 2026-12-04).

### Changed

- House folder layout (op. 2026-12-04): one folder per project, `working/<project>/` (for example `working/projekt/`
  and `working/test/`), each with its own `CHANGELOG.md` and versioned packages, so a test and a production project
  never share files. Replaces the flat `working/` of 0.4.2.
- Example versions and package names in the docs follow the PATCH-only rule and `<project>-<x.y.z>.omp`; a draft
  build's output belongs in the session scratch directory.
- The forbidden-content test also reads fixture JSON, `.lua.vd` files, `.gitignore` and `.gitattributes`.

### Fixed

- Controller rename: a reference that is the end of another name after `_` (`MAIN->` inside `CLU_MAIN->`) was
  rewritten too; such a rename is now refused.
- `interfaces.controller` prefers the technical name when given, so a stale `system-gm.json` entry that carries the
  new name after a chain of renames is no longer picked.
- `.gitignore` excludes NAS metadata folders (`@eaDir/`).

## [0.4.2] - 2026-12-04

### Changed

- Independent review by a separate subagent before every hand-over of a package and before every commit of a
  toolset change (op. 2026-12-04).
- Package versions: MAJOR and MINOR change only on the operator's order; otherwise only PATCH is raised, also for
  new functions (op. 2026-12-04).
- House folder layout (op. 2026-12-04): the folder Claude is started in, no fixed path; the toolset writes only into
  a flat `working/` with one `CHANGELOG.md` and the versioned packages. Work files live in a temporary directory.

### Added

- Renames of controllers and objects (`tools/ompedit.py`, manifest key `renames`): name of the definition and the
  tree node, a controller's script folder, and every reference in scripts, event commands and TABLE initial values,
  following OM's own rename rule. A reference left anywhere else stops the rename. A visual script that refers to the
  renamed name is refused unless the manifest sets `convert_visual`.
- New timers (`tools/ompedit.py`, manifest key `timers`): copied from a timer of a controller with the same hardware
  type and interface version, with new ids, a new `TIMnnnn` technical name, `Time` and `Mode`.
- `omp.py diff --manifest`: applies the manifest's renames to the old side, so renamed items are not reported as
  removed. `omplib.pack` keeps moved entries (a renamed script folder) in the order of the base package.

### Fixed

- Review findings in the new rename and timer code: chained controller renames in one manifest (A to B, B to C)
  broke packing; a renamed value with a character reference (`&#13;`, `&apos;`) would be double-escaped (now
  refused); the diff check accepted a send flag change on a controller the manifest does not touch; a timer time
  or mode that is not an integer was truncated (now refused); a timer template that refers to an id defined after
  the insertion point is refused.
- Final review findings: a renamed controller is found in `system-gm.json` by its technical name (RAW-ALLOWED
  checks no longer fail); owners of TABLE values changed by a rename get the send flag; the TABLE match stays inside
  one feature; scripts defined outside the script folder are refused; `diff --manifest` follows chained object
  renames; pack reads base entries with their original zip info.
- The generator check failed for every script and event list with Object Manager 1.14.0: OM ships a signed
  `org.eclipse.equinox.preferences`, and the helper class in the same package made the JVM refuse it ("signer
  information does not match"). The runner now puts an unsigned copy of that jar on the class path. Checked on a
  real project: 60 scripts and 2 event lists generated, 0 failures.

### Checked

- One build on a copy of a real test project with the real OM 1.14.0 generator: 2 controller renames, 21 object
  renames, 4 timers, 25 scripts, 60 event entries; `build: OK`. Not opened in the OM GUI or sent to a controller.

## [0.4.1] - 2026-12-01

### Fixed

- The script check took any header comment that mentions RAW-ALLOWED, such as a change history line, for a malformed
  permission line and reported an error. Only a line that starts with the marker counts now.

### Plan

- Apply the same rule changes to the shared coding rules and the reference installation's project file.

## [0.4.0] - 2026-11-30

### Summary

Second source check: claims checked against the Object Manager 1.13.1 code, the real generator, the firmware dump,
project snapshots and a diagnostic pack; where a source settled a fact, the fact replaced the earlier rule. Checked
by unit tests and by one build on a copy of a real project with the real Object Manager 1.13.1 generator. The index
check of RAW-ALLOWED scripts and the event handler comparison were run on real project data; nothing was tested on
a controller. Not run on macOS or Windows.

### Added

- Raw generated forms in a script (`obj:get/set/execute/add_event` with indexes, `setVar`, `getVar`) are errors.
  Only a script whose header carries `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>`, written on the operator's order, may
  use them; they are then warnings.
- Every build checks the indexes of RAW-ALLOWED scripts against the module interfaces of the project: an index the
  object does not have stops the build, a call on an object known only at run time is listed with the meaning of
  the index on each class the script names. `omp.py raw` runs the same check alone.
- The comparison with a diagnostic pack also compares the event handlers with the controller's `om.lua`.
- The generated-code check reports disabled (`--INACTIVE`) event commands.
- User features of type BOOLEAN and OTHER can be added, with the initial value rules of Object Manager.

### Changed

- Every `->` in a comment is an error, also in a commented-out statement: Object Manager translates paths in
  comments and refuses the configuration when a name does not exist.
- `OBJECT:new` in a script is a warning instead of an error: there was no source for the ban.
- A script that is missing from its controller's script list is a warning: Object Manager adds it when it opens the
  project.
- New names follow the Object Manager rules per kind of name: feature names at most 100 characters and not equal to
  a built-in feature or script parameter of the same controller; script names not equal to a feature or method of
  their controller; parameter names unique and not equal to a feature of the controller.
- "persist" is refused on every controller where Object Manager does not offer it (anything but a CLU Z-Wave with
  interface 0x1FF or newer) and for type OTHER.
- A draft build ends with `build: DRAFT <file>` instead of `build: OK <file>`.
- The installer checks the Java the generator will really use for the given Object Manager.

### Fixed

- `omp.py diff` and `omp.py summary` leave no temporary copy of a package behind when an input cannot be read.
- The linter and the deployed-code comparison report an unknown option without a traceback; the generated-code check
  reports a wrong `luac` path the same way.
- The deployed-code comparison no longer reports every event handler as missing on the controller.

### Documentation

- Persistence: Object Manager writes storage code only for a CLU Z-Wave with interface 0x1FF or newer, so a Gate or
  Wi-Fi device keeps no user feature across a restart. This replaces the 0.3.0 statement that persistence works on
  Gates; the required fact "Gate persistence" was replaced by "no persistence on Gate" for that reason.
- Object Manager refuses a send only for an untranslatable OML line; it has no Lua parser, so plain Lua errors reach
  the controller. The required fact "OM never checks Lua syntax" was reworded to "OM has no Lua parser".
- Object Manager rebuilds the script lists when it opens a project; the required fact "scripts list" (a script
  missing from the list is not sent) was replaced for that reason.
- The reserved name list applies to every name Object Manager gives, never to script text; per-kind name rules in a
  table; the Send dialog names the wrong line.
- Gate start-up event, Wi-Fi devices as Gate-class controllers, Gate library facts, storage methods, inactive
  modules, application files, the "Send all" behaviour of the send flag.
- Object facts: digital input events of 2.0 modules, DIMM `HoldValue`, interface dependence of indexes, LED_CCT
  modules, thermostat source polling and the features `OnInit` writes, presence `DetectionDelay`, timer limits, user
  feature types and conversions.
- Object Manager wording: File > Open project, Save project as, "Send all" ("Wyślij wszystko"); no "import".
- Workflow: print the package version also from a script that runs after the start; diagnostic pack comparison
  against the backup package inside it; service console list extended; reset reason and `[CLU]` line labels.

- Scripts never use the indexed syntax (`execute`, `set`, `get` with an index); they call the official methods
  such as `SwitchOn` and `SwitchOff`. Index tables and the feature 15 probe are notes for reading generated code and
  RAW-ALLOWED scripts only. Feature changes raise events only where the object class does; the controller uptime is
  an example without an event.
### Plan

- Apply the same rule changes to the shared coding rules and the reference installation's project file.

## [0.3.0] - 2026-11-30

### Summary

Every behavioural claim was checked against Object Manager 1.13.1 (real generator runs, device interface files),
real project snapshots, controller logs and operator reports. Checked by unit tests only; not run on macOS or
Windows and not built against a real project in this version.

### Changed

- Two OML commands on one line are a warning: the generator translates both.
- Names from the Object Manager reserved list (`value`, `log`, `this`) are warnings in scripts: the generator
  accepts them. Overwriting a global of the generated code or of Lua stays an error.
- `load`, `loadfile` and `dofile` are warnings: they load code that no check sees.
- The same user feature name may be added on two controllers, as Object Manager allows.
- The project check warns about an event with more than 4 commands; the toolset still writes at most 4.
- The Gate library list of the linter holds only functions seen working on a Gate.
- Trust label "design decision" means an operator decision or established practice and needs no date.

### Fixed

- A package built without the generator check gets the suffix `-draft` and never the delivery name.
- The generated-code check refuses to run without `luac` instead of passing silently, and finds `luac` itself.
- The log reader reports bad arguments without a traceback.

- The linter reports a comment after an assignment to an OML path; the generated code would not compile.
- The linter no longer says the generator "may" read OML in a comment: Object Manager refuses the configuration.

### Documentation

- Wrong claims corrected: relay method indexes, the order of start-up steps, persistence on Gates (it works), a
  bare object reference in a local (refused), backslashes in remote calls, the HTTP status code for a wrong key
  (403), log level features per controller type, the end of `main.lua`.
- Removed the claim that thermostat holiday mode survives a restart and that presence objects start at 0 after a
  restart (operator: never seen; start state depends on the configuration). The required facts "presence restart
  starts at 0" and "Gate no persistence" were replaced for that reason.
- Claims known only from the firmware dump are marked unconfirmed.
- Logs: Claude asks for a pasted log or proposes a connection to port 23 and connects only after consent; no
  recommended log level; the diagnostic script is an example; Claude asks before each commit in the house folder.
- Wi-Fi devices may run scripts; the service console list of forbidden commands is longer and `netstat` is gone.
- LED_CCT objects described; example technical names and log lines replaced with invented ones.
- README says Windows and macOS are not tested yet; the module index lists every tool and its tests.

### Plan

- Check the open review questions with the operator and build a real package with this version.

## [0.2.0] - 2026-11-30

### Summary

Fixes from the independent review of 0.1.0. Checked by unit tests (182) and by a build on a copy of a real project
with the real Object Manager 1.13.1 generator (`ok=58 fail=0`, `build: OK`). Not run on macOS or Windows.

### Added

- The build refuses a version that is not higher than the base package and every package next to the output.
- The build warns when the package does not make the controllers log its version.
- Projects with visual (diagram) scripts build: those scripts are reported as `VISUAL`, not as a failure.
- The linter reports an OML assignment followed by more code on its line, compound operators on OML paths,
  commented-out OML statements and two OML commands on one line; long-bracket strings and comments are handled.
- `setup.py` installs the skill with the toolset path written in and checks Python, Java and Lua (`--check` only
  reports).
- `compare_user_lua.py` compares the functions of a controller's `user.lua` with the generator output.
- Every edit of `system.xml` reports the ranges it changes; a change of any other line stops the build.
- Event commands can be set on controller events (for example `OnBusVoltageChange`), not only on objects.

### Changed

- One list of reserved names for the whole toolset, compared without regard to case; a new feature or script may not
  reuse the technical name of an object or a controller, or differ from an existing name only in case.
- Lint errors in scripts the change does not touch are warnings and no longer block a build.
- A call to a script of another controller is an error; a call to a built-in controller method is a warning.
- The generator runner prefers the Java bundled with Object Manager, passes the class path in an argument file,
  stops after 600 s, picks the newest Object Manager when several are installed and prints the reason when Object
  Manager cannot load the project.

### Fixed

- The Lua finder also looks in the Homebrew keg-only paths and names a Windows source; `LD_LIBRARY_PATH` no longer
  gets an empty entry.
- The generated-code check no longer flags a comment that the source also has as a comment.
- The log reader removes telnet control sequences, keeps what it received on Ctrl+C and handles long sessions.
- Tool output is UTF-8 on Windows consoles.
- A failed build no longer leaves a package with the final name; packing writes a temporary file and renames it.
- Packing refuses to drop entries of the base package.
- Editing `system.xml` keeps CRLF line ends and a byte order mark.
- The send flag is set also on a controller without a script folder.
- The documentation no longer says that Object Manager silently comments out untranslatable lines; it refuses the
  send. Trust labels unified to the five defined in the platform document and checked by a test. Docs aligned with the tools (features and event commands are set by the toolset, no git for the user).

## [0.1.0] - 2026-11-30

### Summary

First version. Tools checked on the PC (unit tests) and against a real production project with the real Object
Manager 1.13.1 generator; packages built with it were imported in Object Manager by the operator. Not yet reviewed
on macOS and Windows hardware.

### Added

- Claude skill `grenton-clu`: rules that are never broken, conversation rules for non-technical users (questions one
  at a time with buttons and plain explanations), setup of a house folder, the work process.
- Documentation `docs/01` to `11`: controller run time, project package, OML and the generator (translation rules,
  remote calls send text not values, assignment takes the rest of the line, rounding, reserved words, events),
  writing scripts (events before polling, remote parameters through user features of the caller), objects and
  devices, main CLU versus Gate, workflow, testing, diagnostics (log stream on port 23), checklist, safety.
- `tools/omp.py`: unpack, check, summary, diff and manifest-driven build of a new package with a new version;
  the build applies scripts, user features, property values and event commands, sets the send flag of every
  changed controller, proves that nothing was lost or added beyond the manifest, runs the real generator and luac.
- `tools/om_generate.py`: the Object Manager generator without its window (scripts and event handlers), Linux,
  macOS, Windows.
- `tools/check_generated.py`, `tools/oml_lint.py`, `tools/clu_log.py`, `tools/luatools.py`,
  `tools/harness/stubs.lua`.
- Tests: package library, linter, build, documentation (required facts, forbidden content, code examples).

### Plan

Review by a second agent, then tests on macOS and Windows.

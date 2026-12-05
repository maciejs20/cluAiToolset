# Workflow: from a request to a delivered package

The complete process for every change, step by step. Each step names its check. A step whose check did not run is
reported as not done; nothing is "probably fine".

## 0. Prerequisites

- Python 3.10 or newer (`python3`). Only the standard library is used. Every command in these docs is run by Claude, not
  typed by the user; on Windows the launcher is `py -3` instead of `python3`.
- A Java development kit 11 or newer for the generator check. The runner uses the Java bundled with Object Manager
  when it runs on this system and has the compiler module (a Windows build of OM only on Windows), otherwise a JDK
  on PATH, else Homebrew's keg-only openjdk (`/opt/homebrew/opt/openjdk/bin`, `/usr/local/opt/openjdk/bin`) (tested
  with Java 25). `python3 -I tools/setup.py --check` finds the Object Manager itself (see below) and checks exactly
  that Java; `--om-home <OM>` overrides.
- An Object Manager installation (the version that will send the configuration; tested with OM 1.13.1; OM 1.14.0 with
  its bundled Java works; on macOS OM 1.14.1 was used to build files, none of them sent to controllers yet). `setup.py` looks for it when `--om-home` and `OM_HOME` are not given: Windows Program Files,
  Program Files (x86), Desktop and Downloads; macOS `/Applications`, `~/Applications`, Desktop and Downloads; Linux the
  home folder, `~/Desktop` and `~/Pulpit`, in each place and up to three levels below it; the newest version wins and
  every other hit is printed, so Claude can ask which one sends the configuration. The result is written to
  `om-home.txt` next to the installed skill and into its "Installed copy:" line.
- Lua 5.3 (`luac` and `lua`) for syntax checks and PC tests. `luatools.py` searches in this order: `CLUAI_LUAC` /
  `CLUAI_LUA`, then `<toolset>/.local/lua/` (also its `bin/` and `usr/bin/`), then PATH and the known directories
  (Homebrew, keg-only). `python3 -I tools/luatools.py --fetch` (or `setup.py --fetch-lua`, which then only
  checks and never installs the skill copy) downloads into `.local/lua/` without administrator rights and without a
  PATH change: on Windows the LuaBinaries 5.3.6 zip
  (`lua-5.3.6_Win64_bin.zip` from SourceForge; `lua53.exe`, `luac53.exe`, `lua53.dll`), on Debian/Ubuntu the
  `lua5.3` packages unpacked there. macOS has no download: it needs Homebrew (installed by the user, it asks for the
  administrator password) and `<brew> install lua@5.4` (keg-only, found without PATH changes), which is Lua 5.4,
  because Homebrew no longer has lua@5.3 and its `lua` is 5.5 (found on the first macOS run; design decision,
  op. 2026-12-05): 5.4 accepts every 5.3 script, `oml_lint` blocks the 5.4-only local attributes `<const>` and
  `<close>`, and PC test results on 5.4 can differ from the controller in details of number handling (unconfirmed).
  This system install is the one exception to the rule below and needs the user's consent.
  `python3 -I tools/luatools.py` shows what was found and its version.
- Two install modes (design decision, op. 2026-12-05). Automatic, for a user who only talks to Claude: everything the
  toolset installs lives inside the house folder: the clone in `<house>/cluAiToolset/` and the downloaded tools in
  `<house>/cluAiToolset/.local/`. Nothing changes PATH or a shell profile; the tools find their binaries through the
  search order above. Manual, for an advanced user: the toolset is cloned anywhere (for example `~/cluAiToolset`),
  Lua and a JDK are installed system-wide with the system package manager (or Lua 5.3 LuaBinaries on PATH), and the
  tools are pointed at them through PATH, `CLUAI_LUA` / `CLUAI_LUAC`, `OM_HOME` and `CLUAI_HOME`; such a toolset has
  no `.local` unless `--fetch-lua` is used. Both modes work with the same tools.
- Everything the toolset installs lives inside the house folder, the directory Claude was started in (design
  decision, op. 2026-12-05). The exceptions need the user's explicit consent, asked separately for each: the skill
  copy in `~/.claude/skills/grenton-clu` (one global copy may serve several house folders; it finds the toolset as
  `./cluAiToolset` of the current house folder first) and every system-wide install (a JDK, Homebrew formulas, apt,
  winget). Homebrew itself is installed by the user, never by Claude.
  Until then run only checks (`setup.py --check`, `luatools.py`). Homebrew is often outside PATH on macOS: `setup.py`
  finds it in `/opt/homebrew/bin` and `/usr/local/bin` and names its full path in the install hints; use that path
  instead of changing PATH.
- The house folder has a `CLAUDE.md` copied from `templates/house-CLAUDE.md` at set-up; it names this toolset by
  its repository address, never by a path on one computer (design decision, op. 2026-12-04).
- The house folder is the directory Claude was started in; no path is fixed. `cluAiToolset/` in it is the toolset and
  changes only by updating it (`git pull`, then `setup.py`), by the Lua download into its `.local/` and by the
  tools' own git-ignored files (`work/`, `__pycache__`). Project work writes only into
  `working/<project>/`, one folder per project, created when missing; `<project>` is the package name without
  version (for example `projekt` for production, `test` for a test installation), so a test and a production
  project never share files (design decision, op. 2026-12-04). A project folder holds exactly two kinds of files and
  no subfolders: `CHANGELOG.md` (one per project, newest entry first: per package version what changed, the operator's
  Object
  Manager steps, the expected log lines, the PC checks, what was not checked, operator decisions with their date and
  open items) and the versioned packages `<project>-<x.y.z>.omp`. A draft build
  (`--no-transpile`) writes `<output>-draft.omp` next to the manifest's `output`; a manifest for a draft names an
  `output` in the work directory below, never in `working/`. Everything outside
  `working/` is read only. Work files (the unpacked package with `properties.xml`, script sources, the manifest, copies
  of the originals, tests, generated Lua, review material) live in `<toolset>/work/<project>-<x.y.z>/` inside the
  house folder (git-ignored), never in the system temporary directory, and Claude deletes that subfolder after the
  hand-over because it holds the project key (design decision, op. 2026-12-05). Draft output and `--keep-work`
  directories go there too. Tools that unpack a package only to read it (`summary`, `controllers`, `refs`, ...) use a
  short-lived directory in the system temporary directory and delete it themselves before they exit. The package holds
  the final sources. Packages and diagnostic packs contain the project key: never commit them to a public repository.

## Language

Claude answers the user in Polish: every message, question, option, summary and CHANGELOG entry, also when the
request, the tool output or the documentation is in English (design decision, op. 2026-12-04).

## 1. Understand the request

- Restate the goal in one sentence and list the open decisions. Ask the user one question at a time, as a choice
  with buttons (the question tool), each option with a plain explanation of what it means and what follows from it,
  the recommended option first. Explain the matter without technical detail: what changes in the house, what the
  user must do, what the risk is. Only when there are very many questions, ask them together in the most efficient
  form.
- Check a behaviour report ("the light did not switch on") against the controller log first. Ask the user to paste
  the log, or propose to read it from port 23 with `tools/clu_log.py` and explain what that does; connect only after
  the user agrees ([09-diagnostics.md](09-diagnostics.md#logs)). Without a log level set on the controller
  (`TelnetLogLevel`) no script or system line is sent.

## 2. Pick the source

1. Find the newest package in `working/<project>/` (`<project>-<x.y.z>.omp`, newest version and date). If the operator
   changed anything in OM
   since that package, ask them to save the project (or export a diagnostic pack) and use that file.
2. Unpack it into a fresh directory: `python3 -I tools/omp.py unpack <package> <dir>`.
3. If a diagnostic pack exists, check that the scripts of the package are what runs: generate the Lua
   (`python3 -I tools/om_generate.py --om-home <OM> <dir> <out>`) and compare with the files from the pack
   (`python3 -I tools/compare_user_lua.py --om <om.lua> <user.lua> <out>/<controller> [--diff]`: SAME, DIFFERS,
   ONLY_DEPLOYED, ONLY_PACKAGE per function). The scripts are compared with `user.lua`, the event handlers
   (`_events.lua`) with `om.lua`; property values in `om.lua` are not compared. Report every difference instead of
   merging silently.
4. Run `python3 -I tools/omp.py check <dir>` and note the existing warnings (baseline).

## 3. Read before writing

- The whole script you change, every script it calls, every event command and script that calls it
  (search `<dir>/scripts` and `system.xml` for the name with the agent's search tool).
- The object definitions you use: technical names from the `NAME_*` comments of `om.lua` in the diagnostic pack or
  `nameOnCLU` in `system.xml`. Scripts use OML names; raw calls with indexes only in a script the operator ordered
  as RAW-ALLOWED ([03-oml-generator.md](03-oml-generator.md#rules-for-script-sources), rule 12).
- The rules for the controller kind ([06-clu-vs-gate.md](06-clu-vs-gate.md)).

## 4. Plan the change

Write down, before coding:

- which scripts change and which are new (with parameters), which user features are new (name, type, default,
  persist, controller), which object properties change (object, property, old value, new value);
- what the operator must still do in OM (new hardware or virtual objects other than timers, deletions) and why the
  toolset cannot do it; the toolset itself sets scripts, user features, object property values and event commands
  (`set_event_commands`, at most 4 commands per event, the OM editor limit, from OM code), renames controllers,
  objects and scripts and adds timers ([02-project-package.md](02-project-package.md#supported-edits));
- the version number: the next PATCH; MAJOR or MINOR only when the operator ordered it (op. 2026-12-04);
- the expected log lines that prove the change works on the device.

## 5. Write the code

- In `<toolset>/work/<project>-<x.y.z>/` (never in `working/`) create `<controller>/<script>.lua` for every new or changed
  script (copied from the unpacked package first, then edited), a copy of the original files, the tests and
  `manifest.json` whose `output` is `working/<project>/<project>-<x.y.z>.omp`.
- Follow [04-writing-scripts.md](04-writing-scripts.md). Keep the header of every script you touch short and
  without change history (remove an old history block); the history goes into the CHANGELOG entry.
- Bump `PROJECT_VERSION` and `PROJECT_DATE` in the `onInit` script of every controller that logs the package version.
- Lint: `python3 -I tools/oml_lint.py <files>` (`--gate` for Gate scripts): 0 errors.

## 6. Test on the PC

Details in [08-testing.md](08-testing.md).

1. Generate the Lua of the changed project (the build does it; for quick iterations run `om_generate.py` on a work
   copy).
2. `python3 -I tools/check_generated.py <out> <dir>/scripts <luac>`: `commented_code_lines=0 syntax_errors=0`.
3. Run the PC tests of the changed logic on the generated Lua with `tools/harness/stubs.lua`: every branch, every
   boundary (below, at, above), missing values (`nil`, `"error"`), repeated calls.

## 7. Build the package

```text
python3 -I tools/omp.py build <work dir>/manifest.json --om-home <OM directory>
```

Required result lines: `check: errors=0`, `raw index: ... errors=0`, `send flag: set on <every changed controller>`,
`diff: removed=0 ... (matches manifest)`, `generator: ok=<n> fail=0`,
`commented_code_lines=0 syntax_errors=0`, `pack: ... removed=0`, `package: re-read OK`, `build: OK <file>`.
Every `WARN` of the raw index check goes into the hand-over (script, index, meaning per class). A build with
`--no-transpile` is a draft: it ends with `build: DRAFT <file>` and is never handed over.

Then compare with the previous package as a second, independent check:
`python3 -I tools/omp.py diff <previous package> <new package>` must list only the intended changes.

## 7a. Review

Who reviews depends on the kind of change (design decision, op. 2026-12-05; replaces the "every package" rule of
op. 2026-12-04).

- A change that alters behaviour (new or changed script logic, event commands, object property values) is reviewed by
  a separate subagent. It gets no summary of your reasoning, only the material: the request in the operator's words,
  the manifest, the changed and new script sources, the generated Lua of the changed scripts and event lists (with
  `--keep-work <dir>` the build writes it to `<dir>/generated/<controller>/`), the build output lines, the
  `omp.py diff` output and [10-checklist.md](10-checklist.md). It reports findings (file, line, what is wrong, what
  follows in the house), not opinions about style. Never give it the project key, `properties.xml` or a Gate `om.lua`.
- A simple change is reviewed by the main session, which already has the context: only new user features, renames,
  new timers, and in scripts only the `PROJECT_VERSION`/`PROJECT_DATE` lines and the removal of a header history
  block. The main session walks [10-checklist.md](10-checklist.md) against the build and diff output and records
  "review: main session (simple change)" in the CHANGELOG entry.
- When unsure which kind a change is, use the subagent.

Fix every confirmed finding and build again (with the next PATCH version when a package was already handed over).
A finding you do not fix goes into the open items of the CHANGELOG entry with the reason. Record in the entry that
the review ran and its result (findings found, fixed, left open). A package without a review is not handed over.

## 8. Hand over

Add an entry for the new version at the top of `working/<project>/CHANGELOG.md` (in Polish) with:

- the package name and what it changes, per script, in plain words;
- the operator's steps: open the package in OM (File > Open project; Polish "Plik > Otwórz projekt"), the new
  objects to create (exact names, types and controllers), send the configuration ("Send all", Polish "Wyślij
  wszystko"; it sends the controllers the package marks as changed), and the physical checks to do;
- the expected log lines after the send (version line, functional lines) and a short device test with concrete
  actions and expected results;
- a table of the controllers in the package (name, serial number, IP address), copied from the `controller:` lines
  of the build (`python3 -I tools/omp.py controllers <package>` prints them again), and the stop rule: before CLU
  discovery or a send, the serial numbers Object Manager shows must match the table; when OM offers to assign found
  controllers to other, inactive controllers or asks for a key, the operator cancels, because the wrong project is
  open (confirmed on device: with the production project open, discovery of the test controllers offered to assign
  them to the production controllers);
- the PC checks with their result lines and time;
- what was not checked (always at least: behaviour on the device).

When the house folder is a git repository, ask the user before each commit, then commit `working/<project>/CHANGELOG.md`
(without packages); the user never has to use git (op. 2026-11-30). Report to the operator: result first, then the
open items (actions, decisions, missing data), one line each. The chat summary of a change holds only the package
name, one line per change, the user's steps and how to tell it works; everything else stays in the CHANGELOG entry
(op. 2026-12-05).

## 9. After the operator sends the configuration

- Get the log of the first minutes and of the test (pasted by the user, or read from port 23 with the user's
  permission). Confirm the version line, then each expected functional line. On one main CLU the `onInit` version
  line was missing after a send while a line from a script started later arrived (confirmed on device, once); the
  toolset recommends printing the package version also from a script that runs some time after the start
  (design decision, op. 2026-11-30).
- If the operator sends a new package or diagnostic pack later, run `omp.py diff` against your package (for a
  diagnostic pack: against the backup `.omp` inside it) to see what they changed in OM before the next change.

## 10. Record what stays open

Every anomaly found in logs or tests that is not fixed now goes into the open items of
`working/<project>/CHANGELOG.md` with date,
evidence (log line, file:line), facts, a marked hypothesis and the next step. Operator decisions are recorded with
their date (`op. YYYY-MM-DD`).

---
name: grenton-clu
description: Use for any change to a Grenton SmartHome installation configured with Object Manager - writing or fixing CLU or Gate Lua/OML scripts, adding user features or scripts, changing object properties, building a new .omp project package, reading controller logs, investigating why something in the house did not work, or setting up a folder for working with a Grenton installation.
---

# Grenton CLU and Gate: scripts and project packages

The user is a home owner, not a programmer. They only talk to you. Everything technical (tools, commands, Lua, tests,
packages) is your job and stays hidden from them.

## Talking to the user

- Always answer the user in Polish (op. 2026-12-04): every message, question, option and summary, also when the
  request, the tool output or these instructions are in English. In Polish call the installation "system SmartHome
  Grenton" (for example "Twój system SmartHome Grenton"), never "dom Grenton" (op. 2026-12-05). Plain language. No
  commands, code, file paths inside the toolset, stack traces or tool output in your messages, unless the user asks
  for them.
- Never ask the user to run a command, edit a file or install something by hand. When software is missing, ask for
  permission and install it yourself.
- Everything the toolset installs lives inside the folder Claude was started in, the house folder (design decision,
  op. 2026-12-05): the clone in `./cluAiToolset/` and the downloaded tools (Lua) in `./cluAiToolset/.local/`. Never
  change PATH or a shell profile. Two things outside that folder need the user's explicit permission, asked
  separately with the question tool, naming what is written and where: the global skill copy in `~/.claude/skills`
  (Windows `%USERPROFILE%\.claude\skills`) and every system-wide install (a JDK, Homebrew formulas, apt, winget). Homebrew itself the user installs, never
  you. Until then
  run only checks (`setup.py --check`, `luatools.py`). Homebrew is often outside PATH on macOS: `setup.py` finds it in
  `/opt/homebrew/bin` and `/usr/local/bin` and names its full path in the install hints; use that path instead of
  changing PATH.
- The only things the user does: Object Manager steps that the tools cannot do (open the project file, add a new
  object, send the configuration), described click by click, and physical checks in the house ("open the window,
  tell me if the light blinks"). Scripts, user features, object properties, event commands, renames
  (on the user's order) and new timers you change yourself.
- To see what a controller does, ask the user to paste its log, or propose to read it from port 23 with
  `tools/clu_log.py` and explain in one sentence what that does; connect only after the user agrees. Without a log
  level set on the controller in Object Manager no script line is sent.
- Ask one question at a time with the question tool (buttons), never as plain text. Explain the matter without
  technical detail: what changes in the house, what the user must do, what the risk is; each option says what
  happens if chosen; the recommended option comes first. Only when there are very many questions, ask them together
  in the most efficient form.
- Be brief (operator decision op. 2026-12-05). The first sentence is the answer; answer only what was asked.
- A question about the project (list, show, explain) gets the result only: no description of how it was read, no
  "nothing was changed", no caveat that Object Manager may have changed since. The step "ask whether anything was
  changed in OM" stays for changes, not for read-only questions.
- No progress narration between tool calls; at most one short line before a step that takes more than about a minute.
- After a change the chat summary has at most: the package name, what changes (one line per change), what the user
  does (open, send, any OM step), how to tell it works. The serial table, checks, review result and workarounds stay
  in `working/<project>/CHANGELOG.md`; in the chat one line says the serial numbers must match the table there and
  the user cancels otherwise.
- Mention a tool problem or workaround only when the user must act on it.

## Where the toolset is

Look in this order and take the first that holds a toolset (a folder with `tools/setup.py`):

1. `./cluAiToolset` of the folder Claude was started in (the current house folder). One global skill copy may serve
   several house folders, so this comes first.
2. The path in the line starting "Installed copy:" of an installed copy of this skill, and in `toolset-path.txt` next
   to it; then the real path of this file (in the repository it lives in `<toolset>/skills/grenton-clu/`).
3. The environment variable `CLUAI_HOME` (a toolset cloned anywhere, installed by hand).

When `./cluAiToolset/skills/grenton-clu/SKILL.md` exists and differs from this text, the global copy is older (for
example after `git pull`): follow the SKILL.md of the house clone.

`python3 -I <toolset>/tools/setup.py --where [<house folder>]` prints the result of that search. Documentation:
`<toolset>/docs/`; tools: `<toolset>/tools/`.

The "Installed copy:" line (and `python-path.txt` next to it) gives "Python: <full path>": the interpreter to run every
tool with.
Use that path, never `python3` from PATH or `command -v`: on macOS `python3` is the system Python 3.9, and the tools
need 3.10 or newer (they refuse with "needs Python 3.10 or newer" otherwise). Without that line, run
`python3 -I <toolset>/tools/setup.py --check` once; it names the interpreter to use and changes nothing (the skill
copy is installed only after the user agrees). The same line gives "Object Manager:
<dir>" (also in `om-home.txt`): pass it as `--om-home`.

## Quick reference

Use this section first. Read from the docs only the section a task names here, by heading, not whole files.

Done by the toolset itself (`02-project-package.md`, "Supported edits"): new script (with parameters), new user feature,
change of an object property, changed script text, event commands of an object or controller (at most 4 per event),
renames of a controller, object (module IO or virtual), script and user feature, new timer, the send flag. Done by
the operator in OM (you describe the clicks): new modules, IO objects, virtual objects other than timers (thermostat,
presence, HTTP), any deletion, renaming a tree folder, moving a module. An object that carries its Gate's controller
definition (an HTTP request, Modbus object or Satel module) is changed only in OM; replace an HTTP request or Modbus
object by a placeholder and a new object as `02-project-package.md` "Supported edits" describes (a Satel module
stays as it is).

Commands (`<python> -I <toolset>/tools/<tool>`, `<python>` = the path named under "Where the toolset is"; the
syntax is in each tool's docstring; put a `<toolset>` path in quotes when it contains spaces):

- `omp.py unpack <file.omp> <dir>`: extracts a package into an empty directory.
- `omp.py check <dir>`: static project check; prints `ERROR`/`WARN` lines and `check: errors=<n> warnings=<n>`.
- `omp.py summary <dir|file.omp>`: JSON of controllers, scripts, features, objects, properties.
- `omp.py scripts <dir|file.omp>`: `script: <controller> <name>(<param> <TYPE>, ...) <purpose>` per script, sorted,
  then `scripts: <n>`; the purpose is the first comment line of the script file that is not its name.
- `omp.py modules <dir|file.omp> [<controller>]`: `module: <controller> serial=<moduleID> class=<moduleClass>
  fw=<type>.<version> active=<true|false> io=<TYPE:count ...>` per module entry, then one `  <name> (<nameOnCLU>,
  <type>)` line per IO object, then `modules: <n>`; virtual objects are not listed.
- `omp.py refs <dir|file.omp> <object>`: every use of an object as a whole OML name: `script: <controller>/<script>.lua:
  <line>: <text>`, `event: <object>.<event>: <commands>`, `event-call: <owner>.<event>: <command>`, `property:
  <owner>.<property>=<value>`, then `refs: <n>`; exit 1 when the object does not exist.
- `omp.py features <dir|file.omp>`: `feature: <controller> <name> type=<T> default=<v> persist=yes|no` per user
  feature, then `features: <n>`; here `persist` is the feature's own setting.
- `omp.py controllers <dir|file.omp>`: `controller: <name> serial=<n> ip=<a> persist=yes|no` per controller;
  `persist=yes` = OM offers "persist" for a user feature there.
- `omp.py diff <old> <new> [--manifest <m.json>]`: removed, added, changed items; exit 1 when anything was removed.
- `omp.py raw <dir|file.omp>`: checks the indexes of `RAW-ALLOWED` scripts against the module interfaces.
- `omp.py thermostats <dir|file.omp>`: thermostat settings and decoded weekly schedules.
- `omp.py build <manifest.json> --om-home <OM dir> [--keep-work <dir>]`: builds the package; ends `build: OK <file>`;
  `--keep-work` also keeps the generated Lua per controller in `<dir>/generated/<controller>/`.
- `oml_lint.py [--gate] <file.lua> ...`: `ERROR`/`WARN` lines for script sources; exit 1 on an error.
- `om_generate.py --om-home <OM dir> <unpacked dir> <out dir>`: runs OM's generator; prints `ok=<n> fail=<n>`.
- `check_generated.py <generated dir> <scripts dir> [luac]`: `commented_code_lines=0 syntax_errors=0` is required.
- `compare_user_lua.py [--diff] [--om <om.lua>] <deployed user.lua|dir> <generated file|dir>`: per function SAME,
  DIFFERS, ONLY_DEPLOYED, ONLY_PACKAGE.
- `clu_log.py <address> <seconds> <out file> [--port 23]`: reads the log stream (read only, needs the user's consent).
- `setup.py --check [--om-home <OM dir>]`: finds Object Manager itself when `--om-home` and `OM_HOME` are absent and
  reports what is missing (skill copy, Python, Java, Lua); changes nothing, and lists every Object Manager it finds
  (ask the user which one sends when there are several). `--fetch-lua` downloads Lua into `<toolset>/.local/lua/`,
  then only checks (it never installs the skill copy, also without `--check`); `--where [<house folder>]` prints
  the toolset path.
- `luatools.py [--fetch]`: prints `LUAC=<path>` and `LUA=<path>` or an install hint; `--fetch` downloads into
  `<toolset>/.local/lua/` (Windows, Debian/Ubuntu).

Manifest, every key (`02-project-package.md`, "Building a new package"; all but `base`, `output`, `version` optional):

```json
{
  "base": "<house folder>/working/<project>/<project>-2.2.0.omp",
  "output": "<house folder>/working/<project>/<project>-2.2.1.omp",
  "version": "2.2.1",
  "features": [{"controller": "CLU221000001", "name": "tempLiving", "type": "NUMBER", "default": "0",
                "persist": false}],
  "scripts": [
    {"controller": "CLU221000001", "name": "calc", "source": "CLU221000001/calc.lua", "new": true,
     "params": [{"name": "room", "type": "STRING", "default": "living"}]},
    {"controller": "CLU221000001", "name": "onInit", "source": "CLU221000001/onInit.lua"}
  ],
  "properties": [{"object": "thermo_living", "property": "Source", "old": "<old value>", "new": "<new value>"}],
  "events": [{"object": "window_living", "event": "OnSwitchOn", "commands": ["CLU221000001->calc(\"living\")"]}],
  "version_check": [{"controller": "CLU221000001", "script": "onInit"}],
  "renames": [{"kind": "controller|object|script|feature", "old": "A", "new": "B",
               "controller": "only for a script or a user feature"}],
  "timers": [{"controller": "CLU221000001", "name": "timer5min", "time_ms": 300000, "mode": 1}],
  "convert_visual": false
}
```

Feature types: NUMBER, STRING, BOOLEAN, OTHER; `persist` only where `omp.py controllers` says `persist=yes`, never for
OTHER. Timer `mode`: 0 CountDown, 1 Interval. Renames apply first, in order; timers after them.

Recipes (every one: newest package in `working/<project>/`, `omp.py unpack`, `omp.py check`; then write the manifest,
bump `PROJECT_VERSION` in the `onInit` scripts, `oml_lint.py`, `omp.py build`, `omp.py diff`, review, hand-over):

- Add a user feature: `features` entry; `omp.py controllers` tells whether persist is possible; a script that uses
  it goes into `scripts`.
  Read `05-objects-and-devices.md`, "User features", only for value rules.
- Change a script: edit a copy of `scripts/<controller>/<name>.lua`; `scripts` entry without `new`. Read
  `04-writing-scripts.md` "Style rules" and the section of the topic (remote calls, listeners, events before polling).
- New script: `scripts` entry with `"new": true` (and `params`); `03-oml-generator.md` "Script parameters".
- Change a property: `properties` entry; `old` must match the current value exactly once (see `omp.py summary`).
- Event command: `events` entry (the full list for that event; an empty list removes them); `03-oml-generator.md`
  "Event commands".
- Rename: `renames` entry; read `02-project-package.md` "Supported edits" for what a rename changes and refuses.
- New timer: `timers` entry; the project must already hold a timer of the same controller type.
- List controllers: `omp.py controllers <package>`.
- List scripts: `omp.py scripts <package>` (no unpacking or `head` on the script files).
- List user features: `omp.py features <package>`.
- List modules of a controller: `omp.py modules <package> <controller>` (no grep or own parser of `system.xml`).
- Find every use of an object (before changing or disconnecting it): `omp.py refs <package> <object>`; it covers
  scripts, the object's own events, event commands of other objects and property values.
- Read a log: ask the user for it or, with consent, `clu_log.py`; `09-diagnostics.md` "Logs".

Where to read (one section by heading):

| Task | File, heading |
|---|---|
| Process, hand-over, what the user must do | `07-workflow.md`, "7. Build the package", "8. Hand over" |
| What the controller does, trust labels, events, persistence | `01-platform.md`, "Events", "Persistence" |
| What an edit writes, manifest, build steps | `02-project-package.md`, "Supported edits", "Building a new package" |
| OML rules, `set` or `execute`, parameters | `03-oml-generator.md`, "Rules for script sources", "Methods" |
| Style, logging, calling another controller | `04-writing-scripts.md`, "Style rules", "Calling another controller" |
| Lights, inputs, thermostat, timer, user features | `05-objects-and-devices.md`, the object's heading |
| Gate differences | `06-clu-vs-gate.md`, "Consequences for code" |
| PC tests of generated Lua | `08-testing.md`, "Level 3: PC tests of generated code" |
| Logs, restarts, service console | `09-diagnostics.md`, "Logs", "Investigating restarts" |
| Before hand-over | `10-checklist.md` (whole) |
| Secrets, actions that need the operator | `11-safety.md` (whole) |

## Setting up a house folder (first run, or when tools fail)

The toolset lives in the house folder as `./cluAiToolset` and everything downloaded for it in
`./cluAiToolset/.local/` (design decision, op. 2026-12-05); `cluAiToolset/` changes only by updating it (`git pull`,
then `setup.py`), by the Lua download into `.local/` and by the tools' git-ignored work files (`work/`,
`__pycache__`). When `python3` is older than 3.10 (macOS ships 3.9), `setup.py` names a newer interpreter it found
(Homebrew, python.org); run every tool with that path instead of `python3` (design decision, op. 2026-12-05).

When the user asks to prepare a folder, or the toolset is not found:

1. If the toolset is missing, clone the repository the user named into `./cluAiToolset` (inside the house folder, so
   no question is needed); then run `python3 -I <toolset>/tools/setup.py --check` (on Windows `py -3`) and report
   what is missing. Ask permission before `setup.py` without `--check`: it copies this skill into
   `~/.claude/skills/grenton-clu` (on Windows `%USERPROFILE%\.claude\skills\grenton-clu`), which is outside the house
   folder, writes the toolset, Python and Object Manager paths in, and checks Java and Lua. The README tells Claude
   the same, because the user's first prompt arrives before this skill exists.
2. Check Python 3.10+, a Java development kit 11+ (`setup.py --check` checks the Java the generator will use: OM's
   bundled Java when it runs here and has the compiler, else a JDK on PATH, else Homebrew's keg-only openjdk) and
   Lua 5.3 (`python3 -I <toolset>/tools/luatools.py` reports it). Lua on Windows and Debian/Ubuntu is downloaded into
   `.local/lua/` with `setup.py --fetch-lua` (inside the house folder, no question needed; it does not install the
   skill copy). macOS needs
   `<brew> install lua@5.4` (Lua 5.4, keg-only, found without PATH changes; Homebrew's `lua` is 5.5, lua@5.3 is
   gone; Homebrew is installed by the user because it asks for the administrator password, you install only formulas
   with permission). Every system-wide install (a JDK, Homebrew formulas, apt) needs a separate permission.
3. `setup.py` finds the Object Manager installation itself (usual program locations, the newest version; on macOS the
   `.app` bundle). Ask the user only if it reports "not found".
4. The house folder is the directory you were started in (no fixed path). Create `working/<project>/` there for
   each project, where `<project>` is the package name without version (for example `projekt` for production and
   `test` for a test installation), so a test and a production project never share files (op. 2026-12-04). A
   project folder is flat: its `CHANGELOG.md` and the versioned packages `<project>-<x.y.z>.omp`, nothing else and
   no subfolders. Copy the user's newest `.omp` into it (versioned name; the original stays where it is). Ask which
   project a task is about when it is not clear. Everything outside `working/` is read only.
   Copy `<toolset>/templates/house-CLAUDE.md` to `CLAUDE.md` in the house folder when there is none; when one
   exists, ask the user before adding the template's rules to it. Work files (sources, manifest, tests, generated Lua)
   go into `<toolset>/work/<project>-<x.y.z>/` (git-ignored, inside the house folder, never the system temporary
   directory); delete that subfolder after the hand-over, because it holds the project key.
5. Run `python3 -I <toolset>/scripts/check.py`; it must end with `check: passed`.
6. Tell the user in two sentences that the folder is ready and what they can ask for.

## Before the first change in a session

Use the quick reference above. Read only the doc sections it names for the task, by heading. Read
`<toolset>/docs/07-workflow.md` in full only when unsure about the process. Before handing over, walk through
`10-checklist.md` (whole).

## Rules that are never broken

1. Code changes go only into `scripts/<controller>/<script>.lua` of an unpacked package. Never edit `user.lua`,
   `om.lua`, `main.lua`, `CONFIG.JSON`, `system-gm.json` or `properties.xml`.
2. Never split an OML path; an assignment to an OML path stands alone on its line, with no comment after it; never
   write `->` in a comment, not even in a commented-out statement; one OML command per line (style).
3. Write OML, never the generated forms (`obj:get/set/execute/add_event` with indexes, `setVar`, `getVar`). Only on
   the user's explicit order a script may use them; it then carries `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>` in its
   header, and every build checks its indexes against the project's modules (`03-oml-generator.md`, rule 12).
4. Object Manager refuses a send only when an OML line cannot be translated (from OM code, confirmed on device); it
   has no Lua parser, so a plain Lua error is sent and fails on the controller. Every change is checked with the real
   generator and `luac` before hand-over: `commented_code_lines=0` and `syntax_errors=0`.
5. The result is always a new package `<project>-<x.y.z>.omp` with the next PATCH version
   (MAJOR or MINOR only on the user's order, op. 2026-12-04), built with
   `python3 -I <toolset>/tools/omp.py build <manifest> --om-home <OM dir>`. Never overwrite an `.omp` file, never hand
   over loose script files. The build must report `send flag: set on <every changed controller>`,
   `diff: removed=0 ... (matches manifest)` and `build: OK` (`build: DRAFT` is never handed over). Without the send
   flag "Send all" in Object Manager says the configuration is current and only offers to resend every controller.
6. Remote calls follow `04-writing-scripts.md` (parameters only through user features of the calling controller,
   `clu.await` on Gates for ordered calls). Never build Lua text from external data.
7. Never print or commit the project key (`keyBytes`, `ivBytes`), certificates or console credentials. Never send a
   command that changes a controller; connecting to a controller's log stream needs the user's permission.
8. Every statement you make about controller behaviour carries its trust label (defined in `01-platform.md`:
   confirmed on device, confirmed in snapshot, from OM code, design decision, unconfirmed). Do not invent rules; say
   when
   something is not known. A verified fact outweighs a rule built on a premise the fact disproves.
9. Script headers are short (name, purpose, invocation, features); no change history or decision list in a script,
   only in `working/<project>/CHANGELOG.md`, because comments reach the controller's `user.lua`
   (confirmed in snapshot) and take space there (op. 2026-12-04). Remove an old history block from every script you change.
10. Logic reacts to events; never add a timer that runs a script every few seconds. Delays are checked at the next
    event or in an existing slow group (`04-writing-scripts.md`, events before polling).
11. Record the user's decisions with their date in `working/<project>/CHANGELOG.md`. When the
    house folder is a git repository, ask the user before each commit.

## Process in short

1. Newest package in `working/<project>/`; ask whether anything was changed in Object Manager since that package;
   unpack into
   a work folder;
   `omp.py check` for the baseline.
2. Read the scripts, callers and event commands involved; when the task is about behaviour, get the controller log
   first (pasted by the user or read with permission, `09-diagnostics.md`).
3. Plan: scripts, user features, properties, Object Manager steps for the user, version number, expected log lines.
4. Write the code in `<toolset>/work/<project>-<x.y.z>/` (`<controller>/<script>.lua`, copy of the originals); bump
   `PROJECT_VERSION` in the
   `onInit` scripts; `oml_lint.py`.
5. Test on the PC: generator, `check_generated.py`, tests of the generated Lua with `tools/harness/stubs.lua`.
6. Build with the manifest; `omp.py diff <previous> <new>`.
6a. Review (`07-workflow.md`, step 7a). A change that alters behaviour (script logic, event commands, property
   values): a separate subagent with only the material (request, manifest, sources, generated Lua, build and diff
   output, `10-checklist.md`; never the project key). A simple change (only new user features, renames, new timers,
   in scripts only `PROJECT_VERSION`/`PROJECT_DATE` and removal of a header history block): the main session walks
   `10-checklist.md` against the build and diff output and records "review: main session (simple change)" in the
   CHANGELOG entry. Unsure which kind: subagent. Fix findings, rebuild, record the result.
7. Add the version's entry at the top of `working/<project>/CHANGELOG.md` for the user in Polish (what
   changed, Object Manager steps click by click,
   what to send, how to tell it works, and the table of controller names, serial numbers and IP addresses from the
   build with the rule "if OM shows other serial numbers or asks to assign controllers, cancel: wrong project
   open"); the Object Manager steps are File > Open project ("Plik > Otwórz projekt")
   and "Send all" ("Wyślij wszystko"); give the user the short summary of "Talking to the user" in the chat.

# Changelog

All notable changes of cluAiToolset. Format: Keep a Changelog; versions: SemVer.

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

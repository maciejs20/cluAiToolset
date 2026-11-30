# Changelog

All notable changes of cluAiToolset. Format: Keep a Changelog; versions: SemVer.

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

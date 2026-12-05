# Testing

There is no controller emulator. Testing has four levels; a change is ready for hand-over only when the first three
pass and the fourth is written down for the operator.

| Level | What | Tool | Required result |
|---|---|---|---|
| 1. Static | Source rules, project model consistency | `tools/oml_lint.py`, `tools/omp.py check` | 0 errors |
| 2. Generator | The real OM generator translates every script; no line commented out; generated Lua compiles | `tools/om_generate.py`, `tools/check_generated.py` (or `omp.py build --om-home`) | `fail=0`, `commented_code_lines=0`, `syntax_errors=0` |
| 3. Logic on PC | The generated Lua of the changed scripts runs against fake objects | `tools/harness/stubs.lua`, Lua 5.3 | every test passes |
| 4. Device | The operator sends the package and checks the expected log lines and behaviour | README of the change | operator confirmation |

## Level 2: why the generator check is mandatory

Object Manager refuses to send a configuration with an OML line it cannot translate: it marks the controller as
invalid when it checks the project (on save, after a script was edited) and refuses the send. That is the only check
it has: OM has no Lua parser, so a plain Lua error (a missing `end`) is sent and fails on the controller (see
[03-oml-generator.md](03-oml-generator.md)). The generator run and `luac -p` find both before the package reaches the
operator. `check_generated.py` compares each generated file with its source and lists every source code line that
appears commented out (`COMMENTED <controller> <script> [...]`), every `--INACTIVE` line of the scripts and of the
event handlers (`INACTIVE <controller> _events.lua [...]`) and every file `luac -p` rejects.
OM 1.13.1 has a code path that comments out an untranslatable line, but its script generation never uses it (from OM
code); the check guards against it and catches `--INACTIVE` lines and OML translated inside comments.

Visual (diagram) scripts have no Lua text: the generator run reports them as `VISUAL` and they are not a failure.

## Level 3: PC tests of generated code

Test the generated Lua, not the source: it is what the controller runs, and the source is not valid Lua.

1. Generate the project (`om_generate.py`) into an output directory.
2. Write a test file per changed script (Lua 5.3) that loads `tools/harness/stubs.lua`, creates the technical objects
   the script uses (`H.object("DOU1234", {[0] = 0})`), the proxies of other controllers (`H.remote("CLU521000001",
   answerFunction)`), sets user features (`H.vars.name = value`), `dofile`s the generated file and calls the
   function.
3. Assert exact results: the recorded calls (`DOU1234:execute(1,600000)`, `CLU521000001<<setVar(...)`), the full log
   lines, the user features after the call.
4. Cover: every branch; limits below, at and above each threshold; `nil`, `"error"`, out-of-range and NaN inputs;
   the second call in a row (idempotence) and the state after a reset; missing objects (`get` returning `nil`).
5. Run with `lua tests/...` (Lua 5.3; on macOS Lua 5.4, see `07-workflow.md`, results can differ in number
   handling, unconfirmed; `python3 -I tools/luatools.py` prints the binary). The example is
   `tests/lua/test_harness_example.lua` with the fixture `tests/fixtures/generated/switchLamp.lua`.

Names of technical objects in generated code are the project's (for example `THE0001`, `PRE0001`); read them from
the generated file. Tests live in the work directory of the change, `<toolset>/work/<project>-<x.y.z>/` (never in `working/`); the CHANGELOG
entry records
what they checked and their result lines.

## Package integrity ("nothing lost")

`omp.py build` proves that the new package differs from the base exactly by the manifest: nothing removed, only the
listed scripts, features and property values added or changed, no other file changed, and the written package reads
back to the same model. `omp.py diff <previous> <new>` repeats the comparison independently. Run it also between the
package you built and the package the operator saves after opening it.

## Level 4: device tests

The README of a change lists numbered steps with concrete names and expected values, for example:

1. After the send, within 2 minutes: on the main CLU `onDelayedStart: ..., project 1.4.0 built 2026-01-15` (a script
   started after the start prints the version too, because the `onInit` line was missing once on a main CLU,
   confirmed on device; design decision, op. 2026-11-30), on the Gate `onInit: start Gate_HTTP, project 1.4.0 built
   2026-01-15`.
2. Open the living-room window: `thermo_living` shows the holiday value after the window event; close it: the
   schedule value returns.

Rules for device tests:

- Never test on devices that control critical loads (heating pumps, gates, power) without the operator.
- Probes (temporary scripts that only read) use `get` under `pcall`, write BEFORE/AFTER log lines and restore any
  temporary global. Do not create objects, register handlers on critical classes or call methods with side effects
  in a probe.
- Shortened timings for a test go into a separate test variant, never into the production constants.

## Repository tests

`python3 -I scripts/check.py` runs every unit test of this toolset (package library, linter, build, documentation
rules) and the Lua harness example. A test that cannot run (no Lua found) is reported as NOT RUN and makes the check
fail.

# Architecture of the toolset

| module | directory | public surface | tests |
|---|---|---|---|
| Package library | `tools/` | `omplib.py`: `unpack`, `pack`, `read_model`, `controllers`, `controller`, `script_names`, `next_ids`, `add_script`, `add_feature`, `set_property`, `check_project`, `summarize`, `diff_summaries` | `tests/test_omplib.py` |
| Package command line | `tools/` | `omp.py`: `unpack`, `check`, `summary`, `diff`, `build` | `tests/test_build.py` |
| Source linter | `tools/` | `oml_lint.py`: `lint_text`, command line | `tests/test_oml_lint.py` |
| Generator runner | `tools/`, `tools/om_headless/` | `om_generate.py`: `generate`, command line; `om_headless/OmGenUser.java`, `Compile.java`, `stubsrc/` | real OM run (manual, see CLAUDE.md) |
| Generated code check | `tools/` | `check_generated.py`: `commented_lines`, `main` | real OM run; used by `omp.py build` |
| Lua finder | `tools/` | `luatools.py`: `find`, `run_env`, `fetch_debian` | `tests/test_docs.py` (uses `find`) |
| PC test harness | `tools/harness/` | `stubs.lua` | `tests/lua/test_harness_example.lua` |
| Documentation | `docs/`, `skills/grenton-clu/` | Markdown | `tests/test_docs.py` |
| Check runner | `scripts/` | `check.py` | runs all of the above |

Dependencies: `omp.py` uses `omplib`, `om_generate`, `check_generated`, `luatools`; `omplib.check_project` uses
`oml_lint`. No module imports `omp.py`. The generator runner needs Java and an Object Manager installation; nothing
else needs anything outside the Python standard library and Lua 5.3.

`om_headless/OmGenUser.java` loads the project through Object Manager's own model classes and calls its script
generator for every script, after injecting the script text from `scripts/<controller>/<name>.lua` (OM normally
reads the text from its workspace). `stubsrc/` replaces one Eclipse class that is not available outside the OM
application.

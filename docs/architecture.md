# Architecture of the toolset

| module | directory | public surface | tests |
|---|---|---|---|
| Package library | `tools/` | `omplib.py`: `unpack`, `pack`, `read_model`, `write_model`, `element_span`, `controllers`, `controller`, `script_names`, `next_ids`, `add_script`, `add_feature`, `set_property`, `set_event_commands`, `mark_dirty`, `is_dirty`, `object_controller`, `check_project`, `check_edit_spans`, `summarize`, `diff_summaries` | `tests/test_omplib.py` |
| Package command line | `tools/` | `omp.py`: `unpack`, `check`, `summary`, `diff`, `build` | `tests/test_build.py` |
| Source linter | `tools/` | `oml_lint.py`: `lint_text`, command line | `tests/test_oml_lint.py` |
| Generator runner | `tools/`, `tools/om_headless/` | `om_generate.py`: `generate`, `find_om`, `find_java`, command line; `om_headless/OmGenUser.java`, `Compile.java`, `stubsrc/` | `tests/test_om_generate.py`; real OM run (manual, see CLAUDE.md) |
| Generated code check | `tools/` | `check_generated.py`: `commented_lines`, `main` | `tests/test_check_generated.py`; used by `omp.py build` |
| Deployed code comparison | `tools/` | `compare_user_lua.py`: `split_functions`, `compare`, `function_diff`, command line | `tests/test_compare_user_lua.py` |
| Log reader | `tools/` | `clu_log.py`: `read_log`, `strip_iac`, command line | `tests/test_clu_log.py` |
| Installer | `tools/` | `setup.py`: `install_skill`, `check_java`, `check_lua`, `check_python`, command line | `tests/test_setup.py` |
| Lua finder | `tools/` | `luatools.py`: `find`, `run_env`, `fetch_debian` | `tests/test_luatools.py` |
| PC test harness | `tools/harness/` | `stubs.lua` | `tests/lua/test_harness_example.lua` |
| Documentation | `docs/`, `skills/grenton-clu/` | Markdown | `tests/test_docs.py` |
| Check runner | `scripts/` | `check.py` | runs all of the above |

Dependencies: `omp.py` uses `omplib`, `om_generate`, `check_generated`, `luatools`; `omplib.check_project` uses
`oml_lint`, and `oml_lint` reads the reserved-name list of `omplib`; `setup.py` uses `luatools` and `om_generate`.
`clu_log.py` and `compare_user_lua.py` use only the standard library. No module imports `omp.py`. The generator
runner needs Java and an Object Manager installation; nothing else needs anything outside the Python standard
library and Lua 5.3.

`om_headless/OmGenUser.java` loads the project through Object Manager's own model classes and calls its script
generator for every script, after injecting the script text from `scripts/<controller>/<name>.lua` (OM normally
reads the text from its workspace). `stubsrc/` replaces one Eclipse class that is not available outside the OM
application.

# Checklist before a package is handed over

Answer every item with yes, or write down why it does not apply. A "no" stops the hand-over.

## Source and scope

1. Is the base the newest package, and did the operator confirm there are no unsaved OM changes since?
2. If a diagnostic pack exists: does the generated Lua of the base match the controller's `user.lua`?
3. Are only scripts in `scripts/<controller>/` edited (never `user.lua`, `om.lua`, `main.lua`, `CONFIG.JSON`,
   `system-gm.json`, `properties.xml`)?
4. Was every changed script read completely, with its callers and the event commands that call it?
5. Do all controller and object names exist in this project, and do raw indexes come from its `system-gm.json`?
6. Is the change limited to the request (no unrelated clean-ups, no new scripts or features that were not needed)?

## Generator rules

7. Is every OML command on one line, and no OML path split across lines?
8. Does no comment (also inside `--[[ ]]`) contain `->`?
9. Do new names match `^[A-Za-z_][A-Za-z0-9_]*`, avoid reserved words and collide with nothing?
10. Are sources ASCII with LF line ends?

## Logic

11. Is every external value (sensor, remote read, HTTP field) checked for `nil`, `tonumber`, range and NaN before use?
12. Do constant names carry their unit (`_MS`, `_S`, `_PCT`, `_PWM`, `_C`)?
13. Are milliseconds passed to `SwitchOn`/`SwitchOff` and seconds to presence `SetTimeout`/`SetDetectionDelay`?
14. In raw calls, is `set` (feature index) distinguished from `execute` (method index)?
15. Does no handler use `event_args[1]` for a value?
16. Is every dynamic handler registered once per runtime, named, short, under `pcall`, with an opt-in list for relays
    and critical classes?
17. Are handlers idempotent (double event, timer catch-up)?
18. Is state that must survive a restart in a persistent user feature, and is runtime state only in `_G`?
19. After a restart, is every state that an event switched on reconciled (presence starts at 0)?

## Controllers and communication

20. Does Gate code use only base functions confirmed on Gate?
21. Do parameters to another controller pass through declared communication features, never through built Lua text?
22. Are order-dependent remote calls on a Gate wrapped in `clu.await`?
23. Are remote results checked for `nil` and `"error"`?
24. Are only changes sent between controllers, with a resend after the receiver restarts?
25. Does every HTTP listener path set `StatusCode` and `ResponseBody` and call `SendResponse()`, without `Clear()`
    afterwards?

## Package and tests

26. `oml_lint`: 0 errors on every changed script?
27. `omp.py build ... --om-home`: `check errors=0`, diff matches the manifest, `generator fail=0`,
    `commented_code_lines=0 syntax_errors=0`, `build: OK`?
28. PC tests of the generated Lua of every changed logic path: all passed?
29. `omp.py diff <previous> <new>`: only the intended changes?
30. Does the package file name carry the new version, and do the `onInit` scripts log that version and date?
31. Did the build report `send flag: set on <every changed controller>`?

## Hand-over

32. Does the README list the operator's OM steps, the send targets, the expected log lines and a device test?
33. Does the report state what was tested on the PC, what only on the device, and what was not checked?
34. Is every unfixed anomaly recorded in the backlog with evidence?
35. Does no file, log or report contain the project key, passwords, certificates or private network data?

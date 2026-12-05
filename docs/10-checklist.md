# Checklist before a package is handed over

Answer every item with yes, or write down why it does not apply. A "no" stops the hand-over.

## Source and scope

1. Is the base the newest package, and did the operator confirm that nothing was changed in OM since that package
   (or are those changes carried into the base)?
2. If a diagnostic pack exists: do the generated scripts of the base match the controller's `user.lua` and the
   generated event handlers its `om.lua` (`compare_user_lua.py --om`)?
3. Are only scripts in `scripts/<controller>/` edited (never `user.lua`, `om.lua`, `main.lua`, `CONFIG.JSON`,
   `system-gm.json`, `properties.xml`)?
4. Was every changed script read completely, with its callers and the event commands that call it?
5. Do all controller and object names exist in this project, and does no script use a raw generated form
   (`obj:get/set/execute/add_event`, `setVar`, `getVar`) unless the operator ordered it and its header carries
   `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>`?
6. Is the change limited to the request (no unrelated clean-ups, no new scripts or features that were not needed)?

## Generator rules

7. Is no OML path split across lines, is every assignment to an OML path alone on its line without a comment after
   it, and (style) one OML command per line?
8. Does no comment (also inside `--[[ ]]` and in a commented-out statement) contain `->`?
9. Do new names match `^[A-Za-z_][A-Za-z0-9_]*`, avoid reserved words and collide with nothing (rules per kind of
   name in [03-oml-generator.md](03-oml-generator.md#rules-for-script-sources))?
10. Are sources ASCII with LF line ends?

## Logic

11. Is every external value (sensor, remote read, HTTP field) checked for `nil`, `tonumber`, range and NaN before use?
12. Do constant names carry their unit (`_MS`, `_S`, `_PCT`, `_PWM`, `_C`)?
13. Are milliseconds passed to `SwitchOn`/`SwitchOff` and seconds to presence `SetTimeout`/`SetDetectionDelay`?
14. In a RAW-ALLOWED script, is `set` (feature index) distinguished from `execute` (method index), and is every
    `WARN` of the build's raw index check (index on an object known only at run time) listed in the hand-over?
15. Does no handler use `event_args[1]` for a value?
16. Is every dynamic handler registered once per runtime, named, short, under `pcall`, with an opt-in list for relays
    and critical classes?
17. Are handlers idempotent (double event, timer catch-up)?
18. Is state that must survive a restart in a persistent user feature, and is runtime state only in `_G`?
19. After a restart, is every state that an event switched on compared with the current state and fixed (start
    values depend on the configuration)?
20. Does no new timer run a script more often than every few minutes (events before polling, op. 2026-11-30)?

## Controllers and communication

21. Does Gate code use only base functions confirmed on Gate?
22. Are run-time values for another controller first copied into a user feature of the calling controller, never
    passed as locals, parameters or built Lua text?
23. Are order-dependent remote calls on a Gate wrapped in `clu.await`?
24. Are remote results checked for `nil` and `"error"`?
25. Are only changes sent between controllers, with a resend after the receiver restarts?
26. Does every HTTP listener path set `StatusCode` and `ResponseBody` and call `SendResponse()`, without `Clear()`
    afterwards?

## Package and tests

27. `oml_lint`: 0 errors on every changed script?
28. `omp.py build ... --om-home`: `check errors=0`, `raw index: ... errors=0`, diff matches the manifest,
    `generator fail=0`, `commented_code_lines=0 syntax_errors=0`, `build: OK` (never `build: DRAFT`)?
29. PC tests of the generated Lua of every changed logic path: all passed?
30. `omp.py diff <previous> <new>`: only the intended changes?
31. Does the package file name carry the new version, and do the `onInit` scripts log that version and date?
32. Did the build report `send flag: set on <every changed controller>`?

## Hand-over

33. Does the `working/<project>/CHANGELOG.md` entry list the operator's OM steps, the send targets, the expected log
    lines and a device test?
34. Does the report state what was tested on the PC, what only on the device, and what was not checked?
35. Is every unfixed anomaly recorded in the open items of `working/<project>/CHANGELOG.md` with evidence?
36. Does no file, log or report contain the project key, passwords, certificates or private network data?
37. Was the change reviewed as step 7a requires (a subagent when it alters behaviour, the main session with the
    entry "review: main session (simple change)" when it is simple), and are the findings fixed or recorded as open
    items?
38. Is the header of every changed script short, with no change history or decision list left in it?

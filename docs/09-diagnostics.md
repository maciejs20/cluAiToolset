# Diagnostics on a running installation

How to find out what a controller really does: logs, diagnostic packs, a diagnostic script, the service console.

## Logs

A controller sends its log as a plain text stream on TCP port 23 (confirmed on device; no login).

1. Logging level: the controller feature `TelnetLogLevel` (main CLU feature 31, Gate feature 23): 0 off, 1 errors,
   2 errors and warnings, 3 also info, 4 also debug. Lines `[CLU] ...` (for example "Telnet session started") are
   always sent. The level is a property of the controller in Object Manager and is written at every start; a script
   can change it until the next restart. For script logs use 3; 4 adds a lot of system lines.
2. Reading: `python3 -I tools/clu_log.py <controller address> <seconds> <file>` collects the lines for that time.
   Ask the user for permission before connecting and for the controller's address (Object Manager shows it). The
   stream has no history (only new lines) and serves one reader: a log server connected at the same time may be
   disconnected or may block the reading.
3. Line format: `YYYY-MM-DD HH:MM:SS [LEVEL] text`, lines longer than about 1000 characters are cut. Under load the
   controller drops lines for a moment rather than block (unconfirmed).
4. In emergency mode (broken `main.lua`) port 23 repeats `[CLU] Emergency mode caused by: ...` every 2 s
   (unconfirmed).

Reading logs:

- Start with a pattern summary: strip numbers and count identical messages. It shows floods (a handler running too
  often), missing lines (a script that stopped) and rare errors.
- Restarts of a main CLU are visible as the start-up lines (the version line, the first line of the delayed-start
  script, `Get time from NTP Server`, `Cloud connected`). A configuration send causes a restart too; ask whether one
  was sent at that time.
- Lines written during the first seconds after a start are often missing; do not conclude from their absence.

## Diagnostic script

Every installation should have (design decision, 2026-11-30) a script that logs one line of state every 5 to 15 minutes (called from a timer
group). Fields that proved useful:

| Field | Source | Shows |
|---|---|---|
| `up` | `CLU->Uptime` | seconds since start; a small value means a restart |
| `lua` | `collectgarbage("count")` under `pcall` | Lua memory in KB; steady growth means a leak in scripts |
| `g` | number of keys in `_G` | growth means scripts create globals |
| registration counts | size of the tables of dynamic handlers | must stay constant after start |
| handler calls | a counter incremented in a dynamic handler, reset at each line | event load caused by dynamic handlers |
| `bus` | `CLU->BusVoltage` | TF-Bus supply voltage; dips point to power problems |
| `cloud` | `CLU->CloudConnection` | cloud link state |

Values that cannot be read print as `?`; boolean features (`CloudConnection`) must be printed as 1/0, because
`tonumber(true)` is `nil`. The script never fails because of one field. `IsLocalPower` is always true on a main CLU
(unconfirmed) and tells nothing.

## Diagnostic pack

Export from OM. Use it as described in [02-project-package.md](02-project-package.md#diagnostic-pack): firmware
versions, device status, proof of the running code. `debug.bin` empty or missing means no crash record on that
controller.

## Service console (Telnet, port 24)

The controller has a service console on TCP port 24. It gives full control of the controller, including destructive
commands (formatting the volume, changing keys, firmware update, reset). The credentials are fixed in the firmware and
are not part of this toolset. Rules:

- Use only read commands, only on the operator's order, only from a trusted network: `getsn`, `ver`, `netstat`, `dir`,
  `read <file> <bytes>`, `lsmod` (TF-Bus modules), `tfbus_ver`, `zwls` (Z-Wave nodes).
- Never: `format`, `del`, `rmdir`, `ren`, `mount`, `reset`, `boot`, `set_key`, `setsn`, `killme`, `update`,
  `reset_tfbus`, `zwrm`, `zw_*`, `tftpd`, `msg_debug`, `diagnostic_pack`, starting FTP or TFTP. Starting FTP hung a
  production controller.
- `mem` writes a test file; avoid it.
- `force_ask` makes all TF-Bus modules report their state, which can fire registered handlers.
- "Invalid command" right after a correct login is normal (the input buffer is replayed once).

Useful files on the volume `a:` (read only): `WATCHDOG.LOG` (watchdog expiries with time and task name; a restart
without a new entry here was not a watchdog reset), `BAD_M.LUA` (a `main.lua` the firmware rejected), `MAIN.LUA`,
`USER.LUA`, `OM.LUA`, `CONFIG.JSON`. Never read or copy the cloud private key or certificates.

## Investigating restarts

1. List the restart times from the logs and the intervals between them; ask which ones were configuration sends.
2. Read `WATCHDOG.LOG` (`dir`, then `read WATCHDOG.LOG <size>`).
3. Check `debug.bin` in a diagnostic pack.
4. Install the diagnostic script and collect at least one restart with it: memory and global counts before the
   restart, bus voltage, power inputs.
5. Audit scripts for growth: `luac -l` of the generated code lists every global write (`SETTABUP _ENV "name"`); every
   `rawset(_G, ...)` key must come from a fixed set; tables kept in `_G` must have a bounded size; dynamic handlers
   registered once.
6. Reduce load sources: remote calls sent for every message although nothing changed, handlers on frequently
   changing objects, log floods.

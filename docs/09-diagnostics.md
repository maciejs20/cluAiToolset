# Diagnostics on a running installation

How to find out what a controller really does: logs, diagnostic packs, a diagnostic script, the service console.

## Logs

A controller sends its log as a plain text stream on TCP port 23 (confirmed on device; no login).

1. Logging level: the controller feature `TelnetLogLevel` (feature 31 on a main CLU of type CLU_ZWAVE_2, feature 23
   on a Gate; older CLU types and Wi-Fi devices have no such feature; from OM code): 0 off, 1 errors, 2 errors and
   warnings, 3 also info, 4 also debug. Level 4 also sends system lines such as NTP frames and Lua memory usage
   (confirmed on device). The level is a property of the controller in Object Manager and is written at every start
   (confirmed in snapshot); a script can change it until the next restart. With the level off no script or system
   line is sent; only the `[CLU] ...` session lines (for example "Telnet session started") may still come
   (unconfirmed, firmware dump; seen on device only at level 4). The toolset recommends no level; the user chooses.
2. Reading: ask the user to paste the log, or propose to read it with
   `python3 -I tools/clu_log.py <controller address> <seconds> <file>`, which connects to port 23 and only collects
   the lines for that time. Explain this, connect only after the user agrees, never automatically, and ask for the
   controller's address (Object Manager shows it). The stream has no history (only new lines). It may serve only one
   reader, so a log server connected at the same time may lose lines or its connection (unconfirmed, firmware dump).
3. Line format: `YYYY-MM-DD HH:MM:SS [LEVEL] text`; lines longer than about 1000 characters, time stamp included, are
   cut (unconfirmed). Under load the controller drops lines for a moment rather than block (unconfirmed).
4. In emergency mode (broken `main.lua`) port 23 repeats `[CLU] Emergency mode caused by: ...` every 2 s
   (unconfirmed).

Reading logs:

- Start with a pattern summary: strip numbers and count identical messages. It shows floods (a handler running too
  often), missing lines (a script that stopped) and rare errors.
- A restart is proven by `Uptime` (the `up` field of the diagnostic script below) or by the delayed-start script's
  line; a Gate also logs `CLU: Project loaded.` (confirmed on device). `Get time from NTP Server` and
  `Cloud connected` appear after a restart too, but may also appear without one (unconfirmed). A configuration send
  causes a restart too; ask whether one was sent at that time.
- Lines written during the first seconds after a start are often missing; do not conclude from their absence.

## Diagnostic script

An example, not a requirement (op. 2026-11-30): a script that logs one line of state every 5 to 15 minutes (called
from a timer group). Fields that proved useful:

| Field | Source | Shows |
|---|---|---|
| `up` | `CLU->Uptime` | seconds since start; a small value means a restart |
| `lua` | `collectgarbage("count")` under `pcall` | Lua memory in KB; steady growth means a leak in scripts |
| `g` | number of keys in `_G` | growth means scripts create globals |
| registration counts | size of the tables of dynamic handlers | must stay constant after start |
| handler calls | a counter incremented in a dynamic handler, reset at each line | event load caused by dynamic handlers |
| `bus` | `CLU->BusVoltage` (CLU_ZWAVE_2 only, from OM code) | TF-Bus supply voltage; dips point to power problems |
| `cloud` | `CLU->CloudConnection` | cloud link state |

Values that cannot be read print as `?`; boolean features (`CloudConnection`) must be printed as 1/0, because
`tonumber(true)` is `nil`. The script never fails because of one field. `IsLocalPower` exists on CLU_ZWAVE and
CLU_ZWAVE_2 (from OM code); it was always 1 on a main CLU of type CLU_ZWAVE_2 (confirmed on device) and tells nothing
there.

## Diagnostic pack

Exported from OM by the operator. The export runs a command on each controller and downloads its files over TFTP
(from OM code), so only the operator runs it. Use it as described in
[02-project-package.md](02-project-package.md#diagnostic-pack): firmware versions, device status, proof of the running
code. `debug.bin` is often empty or cannot be downloaded; whether that means no crash record is unconfirmed.

## Service console (Telnet, port 24)

A main CLU has a service console on TCP port 24 (confirmed on device; on a Gate unconfirmed). It gives full control of
the controller, including destructive commands (formatting the volume, changing keys, TF-Bus module firmware update,
boot into the bootloader, reset). The
credentials are fixed in the firmware for each Grenton CLU: username: admin, pass: abrakadabra. It is a well-known information, we dont need to hide that. it is not unique to specific installation. Rules:

- Use only read commands, only on the operator's order, only from a trusted network: `getsn`, `ver`, `dir`,
  `read <file> <bytes>`, `lsmod` (TF-Bus modules), `tfbus_ver`, `zwls` (Z-Wave nodes).
- Never: `format`, `del`, `rmdir`, `ren`, `mkdir`, `copy`, `mount`, `reset`, `reset_nvm`, `boot`, `set_key`, `setsn`,
  `gen_certs`, `killme`, `update`, `reset_tfbus`, `zwrm`, `zws`, `zw_*`, `ipconfig` with `staticip`, `dhcp`,
  `unbind`, `init`, `dns`, `autoip` or `task`, `sendto`, `testcr`, `stat_debug`, `tftpd`, `msg_debug`,
  `diagnostic_pack`, `force_ask` (it makes all TF-Bus modules report their state, which can fire registered
  handlers), starting FTP or TFTP. Starting FTP hung a production controller. A command not named as a read command
  above is not used.
- `mem` writes a test file; avoid it.
- "Invalid command" right after a correct login is normal (the input buffer is replayed once).

Useful files on the volume `a:` (read only): `WATCHDOG.LOG` (watchdog expiries with time and task name; a restart
without a new entry here was probably not a watchdog reset, but other paths such as a network reset frame restart the
controller without an entry; unconfirmed, firmware dump), `BAD_M.LUA` (a `main.lua` the firmware rejected), `MAIN.LUA`,
`USER.LUA`, `OM.LUA`, `CONFIG.JSON`. Never read or copy the cloud private key or certificates.

## Investigating restarts

1. List the restart times from the logs and the intervals between them; ask which ones were configuration sends.
2. Read `WATCHDOG.LOG` (`dir`, then `read WATCHDOG.LOG <size>`).
3. On a Gate read the feature `ResetReason` (feature 26 on every Gate type, from OM code; the meaning of its values
   is not known). The main CLU's reset reason never appeared in the port 23 log (confirmed on device); the firmware
   prints it right after starting the telnet servers (unconfirmed, firmware dump).
4. Check `debug.bin` in a diagnostic pack.
5. Install the diagnostic script and collect at least one restart with it: memory and global counts before the
   restart, bus voltage, power inputs.
6. Audit scripts for growth: `luac -l` of the generated code lists every global write (`SETTABUP _ENV "name"`); every
   `rawset(_G, ...)` key must come from a fixed set; tables kept in `_G` must have a bounded size; dynamic handlers
   registered once.
7. Reduce load sources: remote calls sent for every message although nothing changed, handlers on frequently
   changing objects, log floods.

# cluAiToolset – rules for agents working on this repository

This repository holds the documentation (`docs/`), the Claude skill (`skills/grenton-clu/`) and the tools (`tools/`)
for changing Grenton CLU/Gate configurations. Rules for using the toolset on an installation are in the skill and in
`docs/`; this file covers changes to the toolset itself.

## Content rules

- Every statement in `docs/` and the skill is a fact with a trust label (confirmed on device, confirmed in
  snapshot, from OM code, design decision, unconfirmed; defined only in `docs/01-platform.md`). No invented rules, no
  unlabelled opinions. A "design decision" is an operator decision or established practice; it needs no date
  (op. 2026-11-30). A verified fact outweighs a rule built on a premise the fact disproves (op. 2026-11-30).
- Every behavioural claim carries a trust label; do not claim access to vendor sources. Never copy vendor code;
  write own examples. Facts of a real installation (serials, addresses, names) never enter the repository; the
  forbidden-content test reads extra patterns from a private file outside it (`CLUAI_PRIVATE_PATTERNS`, default
  `~/.config/cluai/private-patterns.txt`).
- No real installation data: no IP addresses (use 192.0.2.x), serial numbers, passwords, keys, friendly names that
  identify a home. Use the example names `CLU221000001`, `Gate_HTTP`, `CLU521000001`.
- Names chosen by an operator (for example user features used to pass parameters) are examples, never prescribed.
- English in `docs/`, the skill, code and commits; `README.md` in Polish (user-facing).
- Plain, concrete writing: lead with the point, one term per thing, no filler, no emoji, no em dash.

## Code rules

- Python 3.10+, standard library only, must run on Linux, macOS and Windows (no shell scripts, `os.path`/`pathlib`,
  `os.pathsep`, no POSIX-only calls). Tools are called as `python3 -I tools/<tool>.py`.
- Every file starts with a header comment; every function has a contract comment.
- Functions short (about 60 lines at most), lines at most 120 columns, no warnings (run tests with
  `-W error::ResourceWarning` when touching file handling).
- `system.xml` is edited only as text with the functions of `tools/omplib.py`, never re-serialised.

## Tests

- `python3 -I scripts/check.py` must end with `check: passed` before every commit.
- Before a change of the toolset is committed, a separate subagent reviews the diff with the tests (no summary of
  the reasoning); confirmed findings are fixed first, others go into the CHANGELOG entry (op. 2026-12-04).
- Every change of a tool ships with its tests in the same commit; a bug fix starts with a failing test.
- `tests/test_docs.py` holds the list of required facts. Rewording a fact updates its pattern in the same commit;
  removing a fact needs a CHANGELOG line with the reason.
- Changes to the generator interaction (`tools/om_generate.py`, `tools/omp.py build`) are also checked against a real
  project and a real Object Manager installation; report the result lines.

## Git

- `main` branch; one coherent change plus its tests per commit; imperative English subject at most 72 characters.
- No AI attribution in commits (no `Co-Authored-By` or similar trailers).
- Never commit `.omp` files, diagnostic packs, `properties.xml` or real `system-gm.json` (see `.gitignore`).
- Every user-visible change gets a `CHANGELOG.md` entry (Keep a Changelog, SemVer).

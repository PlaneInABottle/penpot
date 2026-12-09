# build

One script per screen (`screen-NN.js`), run through `build/build.py`; a raw `penpot_exec.py --file .../screen-NN.js` run is not a rebuild: it bypasses page/session affinity, the fit poll, photo restoration, flows and the live counts, so a green snippet proves nothing about the final board.

This template ships a **skeleton** runner: `--dry-run` checks the SCREENS entry, the screen file and `node --check` on screen/lib/flows, then prints `RESULT ok|fail mode=dry ...` with a matching exit code. The live path is unwired by design — wire the contract below from a real project's runner before claiming a screen, and never read a dry exit 0 as a finished-screen claim.

The runner is required to:

- hold the plugin writer session for the whole screen and verify `currentPage` by name after every page move (page affinity, not a fire-and-forget write);
- poll the fit until text ink is measured and stable, with a bounded deadline;
- restore every photo recorded for the board from the project media table, pinned source first — never a fresh search;
- apply `flows.js` once after the build, not per pass;
- verify live `photos N/N` and `links N/N` and fail on any shortfall;
- print `RESULT ok|fail mode=dry|live texts=N gaps=N photos=N/N links=N/N nulls=N` and make its exit code match it. Never read a build's status through a pipe.

Read an existing project's runner in this workspace before wiring the live path; the contract above is what a template screen must satisfy.

Write this project's `lib.js` from the four structural axes in `brief.md` §2; copying the previous project's `lib.js` is the failure the template exists to prevent: reuse of the primitive library reuses the grammar, and a new accent on old atoms produces the old page. Geometry is not token-bound: spacing comes from the grid constants in `lib.js` (mirrored in its header comment), while colour and type bind by token.

Rules the helpers must hold: a row's height comes from its measured content (`storage.FIT` from the design-system skill's `assets/fit-slot.js`, injected by the build — `ensure_helpers` does not load it), never from a fixed pitch; one `head()`, one `monoAdvance()` per project; every content x/w derives from the grid constants, never from a literal that "reaches the edge"; ids and names are check-then-create so a rebuild replaces rather than duplicates.
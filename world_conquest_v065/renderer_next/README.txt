WORLD CONQUEST v202 - Retained GPU map renderer

Normal and GL launchers use the embedded GL renderer. Tk retains management and
simulation; there is no Canvas fallback. Maintained maps: World1400, North America,
and Japan1400. The World campaign remains in testing. See the consolidated README.

Setup_New_Renderer.bat installs isolated renderer dependencies. Shapely now also
serves runtime country-label geometry (pinned2.2.0). No GIS research directory is
needed to run the game or country labels. Run_New_Map_Renderer.bat is a standalone
preview; --map world_1400/north_america/japan_1400. --all-revealed is preview-only.
CPU presentation remains an independent diagnostic reference, not a game fallback.

Country names (test) checkbox enables short, shallow-curved territory names in
Political / Connections / Ownership (polygons). Enabled by default after user
visual acceptance in v201. Small/Standard/Large adjusts layout size. Explicit short_name
fields in country catalogs are moddable; missing names fall back to the tag ID.
Names use observed ownership/last-seen fog knowledge, not hidden current ownership.
Drawn anchors stay fixed through fog/discovery/capital changes. Only observed
owner transfers/colonization reflow territory; explicit style/name edits reuse
anchors where safe. New renderer sessions build fresh paths. No capital text.
One bounded background path job; stale results discard. Shared96px glyph atlas,
retained batched quads; pure pan/zoom only changes uniforms. Font clamps64px;
small screen names fade/omit. All glyph quads fit owned components, including holes.
Capital/army/tactical overlays render above country names. Real disconnected
holdings may have a second name; narrow countries can have no safe label.

Existing high-resolution backgrounds, cached geography and sea zones are reused.
Zoom1.5..10, R resets to capital3x. Shift-right-click diplomacy; right-click move;
S stops through half-leg; Esc clears. Original army plaques/flags remain separate.

Performance/limits: ../VALIDATION_V201.txt and ../CHANGES_V201.txt.
Warnings apply to additional label RAM and measured draw increases. Tests measure
native automated windows/GPU output; manual gameplay acceptance is not implied.

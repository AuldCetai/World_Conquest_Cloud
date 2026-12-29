# Southern chart and outer shores

Open the **East Asia & Pacific 1400** campaign and choose **Other nations**. The atlas menu can jump to the Malay Peninsula, Australia and Tasmania, the Pacific and the northern margins. The search box accepts places, countries, tags and cultures. The historical notes and the limits of the reconstruction are in [SOURCES.md](SOURCES.md).

## Scope

The same campaign now has 12,313 locations. Its 12,003 passable land provinces form a single two-way travel network. Two original mountain districts remain impassable. Travel can follow multiple roads between adjacent provinces and cross open water on public landings. The scenario still enforces access rules during play.

The new module has 4,100 provinces, 112 additional playable groups, 19 market centres, 4,793 land routes including 50 links to earlier regions, 334 sea crossings and 381 highway bridges. Of 1,206 coastal building sites, 255 have a working port on day one. A landing does not require the player to build a trading port. The southern roster includes 2,170 inhabited districts outside the starting realms and seven remote districts without permanent residents. Several small outlying islands can share a provincial government.

## New campaign layout

The local council seats and selected village networks hold one to three connected provinces. Outlying districts keep their residents, languages, religions and resources. A neutral district can receive settlers through **Send settlers**. Its original population determines the threshold. National cores and improvements only belong to the remaining holdings. Existing campaigns keep their own borders.

The road survey now favors connected routes with fewer parallel branches. The frontier uses an overlay from the southern geometry to select its active routes, road surfaces and approaches. This leaves earlier standalone maps intact. The survey retains bridge decks, coastal landings and the passes north of Korea. Army movement and overland market routes use the same travel links. Geographic neighbours still determine settlement adjacency.

## Rebuilding

The standard Windows launcher imports new textures when required. All simulation, mesh, flag and preview data ship with the project. Python is only needed to regenerate or audit the authored content.

Use a development copy with Python, NumPy, Shapely 2.1 or later and Pillow. Run these commands from the game directory. Rebuilds overwrite the generated campaign, geometry, markets and previews. Keep the province ID ordering stable for existing saves.

~~~powershell
python tools/prepare_frontier_joins.py
python tools/southern_campaign.py
python tools/prepare_campaign_previews.py --scenario japan_1400
python tools/test_southern_chart.py
python tools/test_community_seats.py
python tools/test_sparse_tracks.py
python tools/test_island_links.py
python tools/scenery_cache_manifest.py
~~~

The campaign builder can reuse the shipped chart. Its optional `--base` input accepts a previous, 8,213-location source tree with the corrected island links already applied. The builder reads the pre-existing coastal survey, river mask and geometry. If the island order or sites change, check the hand-assigned island seats in `offshore_seats` before rebuilding. Regenerate insignia with `engine\Godot.exe --headless --path . --script res://tools/prepare_southern_emblems.gd` when changing the roster.

Use `tools\build_native.cmd` to rebuild the C++ library with MSVC. Run `Play_World_Conquest.cmd --test japan_1400` for the integrated smoke test. The optional native regression executable built from `tools/regression_southern.cpp` accepts a previous 8,213-location campaign JSON followed by the current campaign JSON. It creates its own test saves in memory. An optional third argument runs that many timing samples instead of migration checks.


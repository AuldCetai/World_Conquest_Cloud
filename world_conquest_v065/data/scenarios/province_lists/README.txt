PROVINCE NAME LISTS - current v234 data, both trade versions
Generated 2026-12-08. Land only; Sea Zone and Ocean rows excluded.
world_1400.csv: 3082 provinces
japan_1400.csv: 496 provinces
north_america.csv: 496 provinces

Editable display-name source: ../province_names.json, keyed by stable province ID.
Runtime game/editor read that catalog. CSVs are review exports, not game inputs;
edit the JSON catalog rather than the CSV to change a name in game.
../../../maps/<map>/wc_world_map.txt stores IDs, geography and gameplay data.
Its geographic_region values (for example Sahara) describe shared regions; they
are not duplicated province display names and must not be made unique.

Verified: all land IDs have names; all land names ASCII; no case/spacing duplicate
names or repeated-name localization within a map. Both versions use identical
name catalogs. No map data, sea names, IDs, ownership or connections changed.
Evidence: ../../../validation_current/province_lists_v234.json

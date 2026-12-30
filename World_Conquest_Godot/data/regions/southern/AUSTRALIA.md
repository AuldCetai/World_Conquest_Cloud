# Australian relief

The East Asia & Pacific campaign draws mainland Australia, Tasmania and nearby islands on the original land triangles. Look in Political mode or turn on Borders only. The Terrain map mode still displays the gameplay terrain classes. This visual layer does not alter movement, construction, settlement sites, resources, roads, combat or save data.

## Surface

The 2048 × 1664 field contains elevation, multi-scale northwestern light, local roughness and dry lake cover. A half-resolution field contains aridity, dune strength, dune orientation and riverbank vegetation. Both use the campaign projection and share the original coast. The small-scale grain, dune slopes and vegetation remain fixed in map space while the camera moves. The two textures take about 21.7 MiB including mip levels. The original island material remains available to maps without the southern expansion or the additional data file.

The landscape is an interpretation for the 1400 game, with modern topography as reference. Dune directions and ecological transitions are approximate. Rivers influence vegetation on the mainland. The dry lake colours show basin outlines, independent of seasonal water level. Uluṟu and Kata Tjuṯa are deliberately enlarged and slightly offset for legibility at province scale.

## Rebuild and validation

The game uses the included `australia.bin` offline. To rebuild with Python, install NumPy, Pillow, Shapely 2.1 and pyshp. Put the Natural Earth 1:10m `ne_10m_rivers_lake_centerlines.zip` and `ne_10m_lakes.zip` archives in the references folder. The first command downloads 255 public elevation data tiles to a developer cache outside the game.

~~~powershell
python tools/fetch_australia_elevation.py ../au-dem
python tools/bake_australia.py ../au-dem ../references
python tools/test_australia.py
python tools/scenery_cache_manifest.py
~~~

For visual checks use the Great Sandy and Simpson deserts, the MacDonnell Ranges, Kati Thanda, the Snowy Mountains and western Tasmania. Inspect Cape York, Torres Strait and Timor for spill onto neighbouring islands.

## Credits and references

Elevation adapted from [Mapzen elevation tiles](https://registry.opendata.aws/terrain-tiles/) at zoom 7, with the [provider credits](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). The source headers of the tiles used here list SRTM, GMTED and ETOPO1. Global GMTED2010 and SRTM terrain data courtesy of the U.S. Geological Survey. Global ETOPO1 terrain data from the U.S. National Oceanic and Atmospheric Administration. Australia terrain data © Commonwealth of Australia (Geoscience Australia) 2017.

[Major rivers](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/) and [lakes including the Australia supplement](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-lakes/) from Natural Earth, public domain. The Australian supplement is simplified and included in `australia_biomes.py`.

Regional palette and shapes informed by [Geoscience Australia](https://www.ga.gov.au/scientific-topics/national-location-information/geography/history-of-australian-landforms), [IBRA](https://www.dcceew.gov.au/environment/land/nrs/science/ibra), [Australian dune morphology](https://serc.carleton.edu/vignettes/collection/35438.html) and [Parks Australia](https://api.parksaustralia.gov.au/sites/default/files/2023-09/uktnp-a4factsheet-geology_23-sept.pdf).


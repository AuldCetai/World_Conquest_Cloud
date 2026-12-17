# Ryukyu coastlines

The land outlines in `coast_input.json` and `coasts.json` derive from the
[2025 National Land Numerical Information Administrative Area Data](https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-N03-2025.html)
by the Ministry of Land, Infrastructure, Transport and Tourism, Japan, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The input uses the
[GeoJSON conversion by Kyodo News](https://github.com/kyodo-official/japan-choropleth#地図出典).
Keep these credits with redistributed map data.

The game groups municipalities into 22 districts, dissolves internal edges,
omits small reefs and outlying islands, and simplifies the resulting contours
jointly. The Urasoe and Ozato coastlines include hand-shaped coves to soften
modern airport and harbor reclamation. The result uses the Japan projection, including
points west of its original origin. Borders, settlements and terrain are
gameplay approximations. The [Okinawa cultural history overview](https://www.okinawa.bunkaju.jp/en/gallery/history02/)
informs the placement of the three courts.

Rebuild with Python 3.12 and Shapely 2.1.2 using
`python tools/ryukyu_geography.py`. The included extract works offline.
To regenerate that extract, place the [Kagoshima](https://raw.githubusercontent.com/kyodo-official/japan-choropleth/main/data/geojson/by-prefecture/46/municipalities.geojson)
and [Okinawa](https://raw.githubusercontent.com/kyodo-official/japan-choropleth/main/data/geojson/by-prefecture/47/municipalities.geojson)
inputs in a folder as `source-46.geojson` and `source-47.geojson`. Pass
`--source <folder>` to the same script. It checks both original SHA-256 digests.

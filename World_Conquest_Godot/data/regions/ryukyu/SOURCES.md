# Okinawa's three courts in 1400

The Japanese campaign uses three playable polities on Okinawa before unification. The provinces abstract local power and maritime connections. Ownership of distant islands is a scenario choice. All six flag designs are original campaign emblems. They make no claim to reproduce medieval standards.

## Rulers and seats

The opening follows [Geoff Wade's translation of the Ming reign annals](https://ari.nus.edu.sg/wp-content/uploads/2018/10/wps07_093.pdf#page=8), especially the ruler table and dated entries. A recorded embassy provides evidence of a ruler's name. It cannot determine the exact dates of succession. The English interface uses simplified romanization.

- **Hokuzan (JHOK)** uses Hananchi (Pan-an-zhi, 攀安知). The entries for 24 December 1396 and 29 April 1405 identify him as the northern ruler. This is the basis for using him at Nakijin despite differing later chronologies. [Okinawa's historical overview](https://www.okinawa.bunkaju.jp/en/gallery/history02/) describes his seat at Nakijin and its later fall.
- **Chuzan (JCHZ)** uses Bunei (Wu Ning, 武寧), whom Wade places in 1396–1406. [Urasoe City](https://www.city.urasoe.lg.jp/doc/609e7e8d3d59ae2434bfeff4/) places the court at Urasoe during this period.
- **Nanzan (JNAZ)** uses Shosatto (Cheng-cha-du, 承察度), recorded in 1380–1404. The court's internal succession is uncertain. [Itoman City](https://www.city.itoman.lg.jp/soshiki/31/1294.html) places the royal seat at Ozato, and its [local history feature](https://www.city.itoman.lg.jp/uploaded/attachment/18731.pdf) identifies the port of Itoman and distinguishes this site from the other Ozato castle.

## Outer island communities

These are playable groups of communities. Their single administrations, representative capitals and simulated households are abstractions for local governance and shipping. No named monarch is asserted for them in 1400. Their capital coordinates come from the corresponding in-game island centers, using the [coastline data and projection](coast_sources.md).

- **Amami (JAMA)** uses Amami-Oshima as a meeting place for the northern islands. [Amami City's history overview](https://www.city.amami.lg.jp/kikaku/shise/koho/hakko/documents/siseiyourann2021.pdf#page=22) dates the extension of Ryukyuan rule to the mid-fifteenth century.
- **Miyako (JMYK)** represents households on Miyako. The [Miyakojima City Museum study](https://www.city.miyakojima.lg.jp/soshiki/kyouiku/syougaigakusyu/hakubutsukan/files/kiyou14-02.pdf) discusses the 1390 embassy to Chuzan and the scope of local autonomy.
- **Yaeyama (JYAE)** groups island communities around Ishigaki. [Ishigaki City's historical account](https://www.city.ishigaki.okinawa.jp/material/files/group/26/2018042301_01.pdf#page=39) dates early tribute to 1390, the royal campaign to 1500 and Ishigaki's later administrative role to 1524. The location chosen for 1400 is a gameplay convention.

## Coordinates

Castle coordinates in `realms.json` are latitude and longitude for [Nakijin](https://geoshape.ex.nii.ac.jp/nrct-poi/resource/48/480000130400.html), [Urasoe](https://geoshape.ex.nii.ac.jp/nrct-poi/resource/48/480000073100.html) and [Nanzan](https://geoshape.ex.nii.ac.jp/nrct-poi/resource/48/480000048100.html). In-game settlement markers may be shifted within a province for coastline clearance.

Credit for the three coordinate pairs goes to 『日本歴史地名大系』施設・地点項目データセット（CODH作成）, [doi:10.20676/00000456](https://doi.org/10.20676/00000456), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Terrain

The four original overhead miniatures use the curving walls of [Nakijin](https://visitokinawajapan.com/discover/world-heritage-top/nakijin-castle-ruins/), the [royal complex at Urasoe](https://www.city.urasoe.lg.jp/doc/609e8f1e3d59ae2434c01961/), the [southern court at Ozato](https://www.city.itoman.lg.jp/soshiki/31/1294.html) and the [hilltop enclosures at Katsuren](https://visitokinawajapan.com/discover/world-heritage-top/katsuren-castle-ruins/) as references. Their silhouettes, gate streamers, colors and scales are artistic choices. The renderer places each castle near its settlement with space for a short path to the town or road. These visual offsets leave the scenario coordinates intact.

The grove and reef palettes draw on the Japanese Ministry of the Environment's descriptions of [island forests](https://kyushu.env.go.jp/okinawa/amami-okinawa/en/heritage-area/index.html) and [the Sekisei Lagoon and Iriomote coast](https://www.env.go.jp/en/nature/biodic/kaiyo-hozen/kaiiki/engan/15101.html). The animated swimmers were inspired by [sea turtles around Kerama](https://visitokinawajapan.com/discover/dive-sites-okinawa/kerama-islands-diving/). The individual plants, reef patches and swim circuits are illustrative.

The local elevation extract in `heights.npz` uses [Mapzen Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/). Global SRTM and GMTED2010 data courtesy of the U.S. Geological Survey. Global ETOPO1 data from NOAA. Terrain tiles processed by Mapzen. See [the terrain credits](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

The Terrarium z8 tile identifiers are 215-110, 216-109, 216-110, 217-109, 218-108, 219-106, 219-107, 219-108, 220-105, 220-106 and 220-107. Arrays use the corresponding x-y key. Samples from `tools/prepare_japan_elevation.py` are rounded to whole metres, clamped to 0–2000 and stored as little-endian unsigned 16-bit integers. The relief baker reprojects the samples and applies the detailed land mask. Shallow-water colors and breaking surf use distance from the coast. They are illustrative.

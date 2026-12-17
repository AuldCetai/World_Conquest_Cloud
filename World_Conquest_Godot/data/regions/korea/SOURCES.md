# Joseon campaign geography

The dragon banner is an original game design inspired by Korean [royal dragon standards](https://artsandculture.google.com/asset/legendary-dragon-flag/pAG5Om1riEle4g). The monuments and settlement plans use a stylized overhead view. The Dongnae crossing represents maritime travel in the campaign. Its opening in 1400 is a gameplay convention. The [National Institute of Korean History](https://contents.history.go.kr/front/tg/view.do?ganada=&levelId=tg_003_0770&pageUnit=10&treeId=0200) describes the subsequent port arrangements.

## Where the court starts

The starting court is at **Kaesong** (Gaegyeong, JPN-000697). Hanyang (JPN-000698) is a separate settlement. Seoul Metropolitan Government's [history of the city](https://english.seoul.go.kr/seoul-views/meaning-of-seoul/1-history/) describes the return to Gaegyeong. The Korean Constitutional Court's [historical summary](https://library.ccourt.go.kr/pyxis-api/attachments/BULLETIN/f368de30-dd4a-4f6a-bb9f-0db857bde7bb#page=142) places the court there between 1399 and 1405. UNESCO documents the [former royal precinct at Kaesong](https://whc.unesco.org/en/list/1278/maps/).

## Historical scope

The 295 playable districts group town, fortress and island names under the familiar eight Joseon provinces. The designers selected approximate geographic anchors and used familiar English spellings, including some later names. The [Academy of Korean Studies overview](https://www.aks.ac.kr/ikorea/upload/intl/korean/UserFiles/UKS7_Geography_of_Korea_eng.pdf#page=100) describes the provincial system that developed in the fifteenth century. District borders here model movement between towns through terrain. They are illustrative.

The scenario assigns the peninsula and its selected islands to one playable kingdom. The northern edge follows the modern Yalu, Paektu and Tumen frontier to define where the map ends. This simplifies the contested northern frontier around 1400. The establishment of several northern garrisons and counties came later, as explained in [From Frontier to Borderland, chapter 1](https://tile.loc.gov/storage-services/master/gdc/gdcebookspublic/20/19/66/80/28/2019668028/2019668028.pdf#page=46). Jeju, Geoje, Namhae, Jindo, Ganghwa and Ulleungdo have separate playable districts. The [Jeju Tourism Organization](https://www.visitjeju.net/en/themtour/view?contentsid=CNTS_200000000013769&menuId=DOM_700000000010782) describes the three Joseon districts that inspired the division of Jeju into Jeju, Daejeong and Jeongui. Smaller islets follow a nearby main settlement.

## Geographic inputs

- [Natural Earth 1:10m Admin 0 Countries](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/) provides the [public-domain](https://www.naturalearthdata.com/about/terms-of-use/) coastline. The input is [ne_10m_admin_0_countries.geojson](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson), SHA-256 `239eec57ac17f100a11e2536cffc56752c318b50ae765b0918ff7aab4ce8f255`. The two modern peninsula polygons are dissolved. Only the shared northern edge with the adjacent mainland is retained as a separate frontier line. The extraction omits rocks smaller than three square map units.
- `coast_input.json` contains 61 projected coastline rings and the northern frontier from west to east. Longitude and latitude convert to map units with x = (longitude − 128.5) × 3000 / 17.8 and y = (45.8 − latitude) × 2400 / 16.1.
- `provinces.csv` fixes the town order, area labels, scenario terrain categories and approximate WGS84 anchors. Keep the existing order to preserve province IDs. `geography_seats.json` contains the final dry settlement positions in campaign coordinates. Some sites shift inland to leave room for their settlement, roads and wharves.
- `heights.npz` and `rivers.json` supply the local terrain and rivers. The survey computes travel costs from elevation, slope, ridge height, river crossings and a deterministic variation in surface roughness. The shared borders are traced once and smoothed between stable junctions. The same vertices are used on both sides. `coasts.json` contains 349 open rings and 743 land connections for the regional campaign compiler.

## Reproduce the survey

After preparing the relief and river inputs, run `python tools/korea_geography.py --check` from the game directory with the Japan region build dependencies. This checks coverage, connected dry approaches between seats, river clearance and reproducibility. Run without `--check` to rebuild from the saved offline extract. Use `--source path/to/ne_10m_admin_0_countries.geojson` only when regenerating that extract.

## River works

The campaign builder reserves existing irrigation plans while placing forts and mines. It runs `tools/korea_irrigation.py` to verify the reservoirs, fields and canals against the final layout. It draws on the same survey, terrace and clearance geometry as Japan. The Yalu and Tumen mark the edge of play. The interior sites use the Han, Nakdong, Geum, Seomjin, Yeongsan, Taedong, Chongchon and Ryesong.

The shipped `irrigation.json` contains 42 potential reservoirs with 498 connected paddy plots. Individual sites support 6–16 plots. A site reserves space for the dam, upstream pool, feeder and all future plots. These are proposed construction opportunities. Actual medieval dam locations and dates may differ.

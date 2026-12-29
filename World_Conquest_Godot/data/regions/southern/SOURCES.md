# Southern chart and northern margins, c. 1400

The scenario adds 112 playable groups and 424 supplementary place anchors. The date describes the opening setting. The reconstructed borders, administrative seats and areas of influence are game design choices. Many areas had overlapping rights, mobile settlements or several independent communities. Sovereignty did not follow modern boundaries.

## Local control in the opening scenario

The central seat and up to two nearby villages represent direct political control for 90 local networks. The scenario also models larger confederations, commands, courts and ports separately. The distinction reflects the scale of the game. A neutral district can be inhabited and have its own traditions and resources. The absence of a central playable government is no assertion about historical land rights. The [Taiwanese humanities database study of independent village groups](https://tci.ncl.edu.tw/cgi-bin/gs32/gsweb.cgi?o=dnclresource&s=id%3D%22A11005902%22.&searchmode=basic&tcihsspage=tcisearch_opt1_search) provides later context for Taiwan. Its evidence does not establish exact frontiers in 1400.

For playability the compiler moves a fraction of the generated rural population toward a seat where a first nearby settlement would otherwise require more settlers than a small community can send. This only happens within the same local group and demographic profile. Regional population totals are unchanged.

## Reading the data

- `communities.csv` uses a four-letter campaign tag. Each row represents a court, port network, community or regional grouping. A seat can be a river confluence, valley, island or archaeological site. The `ruler` field uses an office or collective title where the evidence does not support a personal identification. Some rulers shared authority and calendar years vary by chronology.
- `culture` and `religion` are broad labels for the game. They describe a ruling tradition or a regional affiliation. Most settlements included other traditions. The script's `style` selects a visual palette shared by several regions. In particular, northern American and Siberian communities share the cold-climate palette.
- `places.csv` gives nearby names for generated provinces. A tag suggests a naming area. It does not assert that a particular leader controlled every listed place. Current spellings, geographic landmarks and modern scholarly labels help players locate places whose names in 1400 remain uncertain. A dot at a landmark need not indicate a surviving town or a permanently occupied site.
- All coordinates use east-positive longitude on a continuous 0–360° map. For example, 156° W becomes 204° E. Coordinates have been fitted to the playable shore. A narrow cape or atoll may use a nearby inland anchor. The western border cuts across the Tarim, Himalayan and Indian regions. Moghulistan uses Korla as an eastern map anchor. Earlier campaign factions, including the Oirats and Northern Yuan, remain separate.
- The 112 house marks are original game graphics made from simple geometric depictions of plants, animals, buildings and travel. Their colors match the campaign palette. They make no claim to historical flag use or traditional ceremonial authority. Run `godot --headless --path . --script res://tools/prepare_southern_emblems.gd` to recreate them. CSV order determines colors.

## Regional references

### Bengal, the Brahmaputra, the Himalaya and the continental margin

Banglapedia's [Pandua](https://en.banglapedia.org/index.php?title=Pandua) supplies the Bengal court setting. The [Odisha government chronology](https://magazines.odisha.gov.in/orissaannualreference/ORA-2005/pdf/cronological.pdf) informed the Eastern Ganga period. The [Dibrugarh district handbook](https://censusindia.gov.in/nada/index.php/catalog/211/download/494/DH_2011_1811_PART_B_DCHB_DIBRUGARH.pdf) covers the Chutia and Ahom background. A single court marker simplifies changing political relationships in Assam.

The [Library of Congress country studies of Nepal and Bhutan](https://tile.loc.gov/storage-services/master/frd/frdcstdy/ne/nepalbhutancount00sava/nepalbhutancount00sava.pdf) and the [Metropolitan Museum Himalayan chronology](https://www.metmuseum.org/toah/ht/08/ssh.html) informed the Malla and plateau context. The early Malla court is represented together, and the eastern Himalayan valleys remain local groupings. [Encyclopaedia Iranica on Mongol and Timurid Central Asia](https://www.iranicaonline.org/articles/central-asia-v/) gives context for the western edge of Moghulistan.

### Mainland Southeast Asia

The Met's [1000–1400 chronology](https://www.metmuseum.org/toah/ht/07/sse.html) and [1400–1600 chronology](https://www.metmuseum.org/toah/ht/08/sse.html) informed the transition between Angkor, the Tai courts and the trading ports. [Buddhist Art of Myanmar](https://yatha-bhuta.com/wp-content/uploads/2023/01/Buddhist_Art_of_Myanmar_Asia_Society_New.pdf) provides context for the period after Bagan. Local Shan principalities are grouped around Hsenwi. A separate Sukhothai marker preserves its court within growing Ayutthayan influence.

### Maritime Southeast Asia

The setting places the new Melaka port near its conventional foundation date. The exact founding chronology and early religious identifications vary between accounts. See UNESCO's [Melaka and George Town](https://whc.unesco.org/en/list/1223/), [Trowulan](https://whc.unesco.org/en/tentativelists/5466/) and [spice route](https://whc.unesco.org/en/tentativelists/6828) entries. The latter two are tentative-list submissions. The University of Hawaiʻi Press chapter on [fourteenth-century Java](https://manifold.uhpress.hawaii.edu/read/maritime-trade-and-state-development-in-early-southeast-asia/section/8e884ba6-e82b-49a4-8984-4352d1ce07eb) and the [ISEAS study of early Borneo references](https://www.iseas.edu.sg/wp-content/uploads/pdfs/nscwps4.pdf) provide trade and state formation context. Tributary lists and port contacts do not establish direct control by Majapahit or any other court. Later centralized island kingdoms are often represented as local communities.

### New Guinea and the Pacific

UNESCO's [Kuk agricultural site](https://whc.unesco.org/en/list/887/) informs the highland gardens. [Research on exchange in the Gulf of Papua](https://research.monash.edu/files/639007548/430290287-oa.pdf) and the Met's [Solomon Islands essay](https://www.metmuseum.org/essays/the-solomon-islands) provide context for local economies. Continuity of a trade practice across centuries does not establish a single regional state.

The Met's [Oceania chronology](https://www.metmuseum.org/toah/ht/07/oc.html), the ICOMOS [Cultural Landscapes of the Pacific Islands](https://whc.unesco.org/document/10061) study and the UNESCO descriptions of [Nan Madol](https://whc.unesco.org/en/list/1503) and [Tonga's ancient capitals](https://whc.unesco.org/en/tentativelists/5167) inform the ceremonial centers and maritime networks. [National Park Service material on Hawaiian governance](https://www.nps.gov/locations/hawaii/social-structure.htm) provides background for four distinct island groupings. The island labels combine many chiefly districts without imposing the later unified Hawaiian monarchy.

### Australia and Aotearoa

[AIATSIS](https://aiatsis.gov.au/explore/map-indigenous-australia) explains the limits of representing many Aboriginal and Torres Strait Islander groups on a single map. The [National Museum of Australia on the Yolŋu](https://www.nma.gov.au/exhibitions/yalangbara/yolngu), the museum's [southwest account](https://www.nma.gov.au/learn/encounters-education/community-stories/perth) and the [Budj Bim cultural landscape](https://whc.unesco.org/en/list/1577/) provide regional examples. No traditional boundary polygons or artwork were copied. The scenario's few broad anchor groups cannot represent the full diversity or rights of distinct peoples and are unsuitable for identifying historical or present-day ownership.

[Te Ara on initial settlement](https://teara.govt.nz/en/when-was-new-zealand-first-settled/print) and [archaeology at Wairau Bar](https://teara.govt.nz/en/interactive/31749/wairau-bar-archaeological-site) inform early Māori settlement labels. Geographic groupings avoid projecting later iwi boundaries onto 1400.

### Northern chart edges

The [Siberian language geography overview](https://socio-siberian-lang.iling-ran.ru/sites/default/files/2023-01/Kazakevich_Presentation_Arktika_15_01_2022.pdf), [Alaska Native culture overview](https://www.travelalaska.com/things-to-do/alaska-native-culture), [National Park Service on Interior Alaska](https://www.nps.gov/locations/alaska/native-heritage-dena.htm) and [Cook Inlet archaeology](https://www.nps.gov/articles/000/coastal-archeology.htm) provide geographic and cultural background. Language labels and place names are retrospective. The scenario represents settlement networks and seasonal lands.

### Outlying islands and navigation

The survey assigns Kinmen to the Fujian command and uses the nearby mainland ferry. [Kinmen's account of the Fengshang garrison](https://www.kinmen.travel/en/travel/attraction/1753) describes the Ming coastal defence works. The [National Park Service account of Attu](https://www.nps.gov/aleu/learn/historyculture/attuans-wwii-experience.htm) informed the use of Unangax̂ community names in the western Aleutians.

Seven remote districts have no starting owner, population, or improved port. This is a conservative gameplay convention in places with uncertain permanent settlement or political affiliation. It does not rule out earlier landings, seasonal use, or settlement. Te Ara describes [early archaeological evidence on the Auckland Islands](https://teara.govt.nz/en/subantarctic-islands/page-4) and [the settlement chronology of Rēkohu](https://teara.govt.nz/en/chatham-islands/print). The Antarctic coast remains scenery.

The game uses place names for orientation, including some modern geographic names. Directional district names, road junctions, regular shipping links, boundaries, starting populations, industry and heraldry are design choices. The long Pacific crossings make the campaign connected. They do not reconstruct documented scheduled ferries. The visual styles reuse the regional settlement library.

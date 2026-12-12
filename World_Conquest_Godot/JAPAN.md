# Japán 1400 – játékmenet és mérési jegyzetek

## Mountains and mining

Zoom into Japan in Political, Terrain or Provinces mode to see snow, shaded ridges and Fuji's crater. Close-up detail follows the F10 display preference. The map opens a single indexed relief pack on demand, keeps nearby terrain in a cache and draws it beneath roads and rivers. The terrain itself has no daily simulation cost. The two districts beside Fuji expand away from the summit.

**Buildings → Income → Show mine** centres the surveyed site. The gold outline indicates the selected camp and a translucent addition previews the next level. **Next mine** cycles through the player's deposits by capacity. Build or remove a level using the regular Mine tile. The first completed level clears the camp and its dirt lane. The final demolition restores the underlying scenery. Mine and irrigation masks share reference counts. Neither a plan nor an unfinished first order removes trees. The lane is cosmetic and does not change trade, army routing or road upkeep.

Opening sites and construction limits use the mean height, fraction above 1,000 metres, local relief and terrain category. These limits apply to ordinary new projects, AI orders and event grants. Existing campaigns keep completed levels and paid jobs. New campaigns reserve 1,000 free rural workers at each opening mine. Starting agriculture adds one worker crew and one ordinary farm.

| Landform | Base farms | Vineyards | Mines with a deposit | Local stone without a deposit | Opening mines |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lowlands | 35 | 5 | 5 | 0 | 0 |
| Foothills | 29 | 4 | 7 | 0 | 0 |
| Uplands | 23 | 3 | 10 | 8 | 1 |
| High mountains | 17 | 2 | 14 | 12 | 3 |

Farmlands add two farm slots. The first five levels of Agriculture each add one slot up to forty. Vineyard climate and resource requirements still apply. Reservoir capacity still follows the physical rice plan. A local stone quarry earns the ordinary Mine return while keeping the provincial trade good. Two small islets south of Miyake and Hachijo have no safe mining site. Access to the 266 buildable deposits does not depend on the camera or the detail setting.

### Rebuilding Japanese terrain

Runtime assets ship with the game. Use the existing import dependencies for the offline surveys. Run `python tools/prepare_japan_landforms.py` before rebuilding the native DLL if the DEM or province boundaries change. After editing trees or roads, regenerate the countryside, irrigation clearance and then `python tools/prepare_japan_mines.py`. Check the mine sites with `python tools/test_japan_mines.py` and `python tools/prepare_japan_mines.py --check`.

To rebuild mountain colours, use a Visual Studio x64 developer prompt at the game root with about 4 GB of free scratch space. Replace the sample scratch path with an empty local folder. The source is the bundled Mapzen DEM with attribution in `data/scenarios/japan_1400/source_geography`.

```bat
python tools/prepare_japan_landforms.py --check --elevations "C:\Temp\terrain\elevation.i16"
cl /nologo /std:c++20 /utf-8 /EHsc /O2 /fp:fast /openmp /MT /D_CRT_SECURE_NO_WARNINGS tools\prepare_japan_mountains.cpp /Fo"C:\Temp\terrain\relief.obj" /Fe"C:\Temp\terrain\relief.exe"
"C:\Temp\terrain\relief.exe" "C:\Temp\terrain\elevation.i16" "C:\Temp\terrain\ranges.raw"
engine\Godot.exe --path . --script res://tools/bake_japan_mountains.gd -- "C:\Temp\terrain\ranges.raw"
```

The second pass needs a graphical rendering device. Each terrain tile has an eight-texel overlap on all sides and its own mipmaps. Only the resulting `mountains.bin` belongs in the runtime package. Regression tests include `regression_japan_land_use.cpp`, `regression_japan_mountains.gd`, `regression_japan_fuji_districts.gd` and `regression_japan_mines.gd`. Run the Godot scripts with `-- --smoke`.

## Forests and site clearance

Japan uses **Detailed** trees by default. Change **Options → Display → Trees (Japan)** to **Classic** to restore the earlier artwork. Applying the setting switches existing forest and riverside batches in place. This preference is local to the device. Both styles use the same positions, scales, rotations, visibility rules and construction clearances. The detailed artwork has sixteen overhead crown profiles. Their relief and density are stored in one mipmapped texture, lit from the northwest.

Completing a dam removes scenery intersecting its crest, spillway and reservoir. Each finished rice parcel clears its own banks and canal. Only affected trees, copses, decorative fields, rocks and plants are hidden. The original transforms return on demolition. Unbuilt plans are translucent overlays and do not clear land. Changes only touch the affected instances in loaded batches, and newly visible batches honour the current stage on first upload.

Regenerate `irrigation_clearance.json` with `python tools/prepare_japan_clearances.py` after rebuilding the irrigation plans, tree positions or countryside. Use `--check` to validate the plans and compare the regenerated index. Regenerate the crown profile in Godot with `--headless --script res://tools/bake_japan_canopy.gd` followed by `--headless --import`. Keep mipmaps enabled on the profile. The Godot tests are `tools/regression_japan_clearance.gd` and `tools/regression_japan_canopy.gd` with `-- --smoke`. Add `--qa-output=<folder>` on a graphical run for the side-by-side comparison.

## Irrigation and construction

In Japan, zoom to 7.5× or closer with locations enabled to see your construction projects. Each label shows the project, days left and the expected date under uninterrupted control. Occupation pauses work and hides the projected date. Click a label for Buildings. Recruitment and construction share space around a settlement and remain separately clickable.

Under **Buildings → Income**, use **Next site** to cycle through your own surveyed provinces. **Show site** frames the reservoir, the existing paddies and the next parcel. Leave Buildings or press **Hide plan** to dismiss the overlay. Completed works stay on the physical map while in sight.

Rice grows in a continuous patch on one bank of the river. Each new parcel shares a levee with an earlier one. Variable widths, curved banks and staggered cross-banks give each site a distinct shape. Irrigation branches follow the levees from one reservoir intake. The offline generator in `tools/japan_rice_terraces.py` uses a fixed seed per province, so each level appears in the same position after loading. Run `python tools/test_japan_paddies.py` to check every expansion with both stored coordinates and Godot's single-precision coordinates. The optional `--baseline path/to/irrigation.json` compares capacities, dam positions, rivers and reservoirs to an earlier survey.

| Project | Base gold | Base days | Monthly upkeep | Rural workers |
| --- | ---: | ---: | ---: | ---: |
| River Dam | 900 | 450 | 1.25 | 0 |
| Irrigated Rice | 70 | 75 | 0.06 | 300 |

Each suitable province can build one dam. A completed reservoir unlocks 6–16 local paddies. The current survey contains 214 dam sites and 2,629 individual plots along 145 rivers. Placement uses the river direction, both banks, open land, roads and reserved town and building footprints. A site must have space for a continuous reservoir and at least six connected plots. Structures use static drawing layers. Only a change of state or preview requires new draw commands.

At full staffing, a paddy produces 4 food against a Farm’s 1 with 1,000 workers. If fewer than 300 rural workers are free, the player may confirm replacing one Farm at completion. This releases 700 positions and typically adds 3 net food. A Farm under conversion keeps producing until completion. Remove all paddies and finish any active rice project before dismantling a dam.

**Goods** shows the local rice harvest and supported population. Each unit of food supports 620 people before agricultural technology. Food relieves crowding in monthly growth and migration calculations and adds to army provisions. It does not create residents instantly. Occupation interrupts local benefits and unfilled jobs reduce output.

After changing Japanese terrain or infrastructure, run `python tools/prepare_japan_irrigation.py` after the other scenery generators. Use `--check` to validate all crossings, connected plots and clearances against the shipped `data/scenarios/japan_1400/irrigation.json`. Both new and restored games take capacities from this file. The native regression is `tools/regression_japan_irrigation.cpp`. Godot tests are `tools/regression_japan_waterworks.gd` and `tools/regression_japan_construction.gd` with `-- --smoke` and optional `--qa-output=<folder>`.

## Shogunate and clan relations

These rules apply to the Japan campaign. When you start a new campaign, each clan has one field army. The starting size depends on the number of habitable provinces it owns.

| Provinces | Soldiers | Capital Barracks |
| --- | ---: | ---: |
| 1–6 | 400 | 1 |
| 7–15 | 600 | 1 |
| 16–29 | 800 | 2 |
| 30 or more | 1,000 | 3 |
| Shogun | 2,400 | 1 |

The legal owner of Kyoto holds the office of shogun and gains 1,800 army capacity. Occupation alone cannot transfer the office. The Shogunal Guard is a regular army with normal losses and upkeep. The initial units and extra Barracks are granted once on a new start. Existing campaigns keep their own regiments and buildings.

At the monthly assessment each other clan owes 2% of its production and positive trade receipts before national adjustments. Each payment is rounded to the nearest hundredth of a gold piece. Kyoto receives the sum. Finance includes the payment in upkeep or the receipt in income. Hover over Gold for the last settlement. A title transfer changes the recipient at the next assessment.

**Diplomacy** shows how each clan views you. Choose another clan for both opinions, the reasons, and the current acceptance chances. You can also use Shift + right-click on its province. Sending an envoy improves ties by up to 25. An alliance permits movement and calls to war. A non-aggression pact lasts 365 days and military access lasts 90. Declining a proposal, invading or breaking a pact can change one side's opinion more than the other's. The penalties fade over time.

The AI reviews envoys monthly. It weighs neighbours, military strength, family ties, common enemies and access to contested areas. A player can decline an offer. AI clans wait through day 28 before initiating a war and at least 365 days between their own offensives. Existing wars prevent another voluntary offensive. Allies can still call them to war.

**Recruitment** shows the actual training sites. Click a badge to open its province. The National queue can also centre the map on a site. Timers show the next regiment at current supply, excluding the march to its receiving army. A waiting order has no active countdown.

**Merchant** opens Trade Routes. Right-click for assignments. If you have no market centre, the window shows the network and your share. Only the centre owner can change exports.

## Very Trade Island

On an owned, controlled Japanese sea coast open **Buildings → Trade → Trade Island**. Confirm the fixed 2,000 gold price. One island fits each of the 283 sites, with or without a Harbor. Construction takes 720 days before speed bonuses. The island earns 12 monthly trade gold and incurs 2 in upkeep before national modifiers. Occupation pauses construction, settlement and trade, but upkeep continues.

The first families arrive at the twelfth monthly census under the owner's control after completion. The founding group includes 60 merchants among 600 urban residents. Each invitation is optional. Its price is due immediately. The additional residents and revenue arrive with the founding group.

| Controlled month | Offer | Gold | Extra residents | Merchants included | Extra monthly trade |
| --- | --- | ---: | ---: | ---: | ---: |
| 3 | The Price of Passage | 300 | 120 | 20 | +2 |
| 6 | A Warehouse for Cheese | 500 | 180 | 30 | +3 |
| 9 | The Tulip Clause | 800 | 300 | 50 | +5 |

Fully funded, the project costs 3,600 gold including the island, brings 1,200 residents including 160 merchants and yields 20 gold per month after local upkeep. The registered merchants are civilian traders. They generate local dues independently of the national agents assigned to routes. The model grows from 5 houses to 11 with any deal and to 18 with at least 60 extra merchants.

Check **Society** for the new Dutch culture and arrivals, **Goods** for the monthly receipts, and **Trade Island** for settlement progress. Once founded, the port can train **Dutch Musketeers** in **Recruitment → Ranged**. Each 200-person regiment costs 72 gold and takes 90 days before modifiers, with 2.40 Fire and 0.85 Shock compared with 1.95 and 0.65 for Nanban Musketeers. Base monthly upkeep is 5.20 gold. The island replaces the normal local school and technology requirements for this unit. Army capacity and manpower still apply.

Right-click **Trade Island** to review demolition. Finish or cancel outstanding local Dutch recruitment first. Demolition ends the trade receipts and future recruitment, but residents and trained regiments remain. A separate Harbor retains its level and output.

## Japan Dynasties

Press **F9** to manage the clan. See the [household and character guide](JAPAN_DYNASTIES.md) and [port commands](JAPAN_MARITIME.md) for the full rules.

## Japan Chronicles

Start World Conquest and select New Campaign. Japan is selected by default. Continue resumes the open campaign or loads the most recent save. Use Menu → Main Menu to return to the title with the current campaign paused. Options includes display, frame rate, sound, controls, map visibility and difficulty. Display changes revert after 15 seconds without confirmation. Autosave starts off. Choose 1, 3, 6 or 12 months to rotate three separate automatic saves.

### Population and migration

Open a Japanese land province and select Society. From February 1400 onward, hover over Growth & migration for the monthly figures. Natural change counts births minus deaths. Net migration counts arrivals minus departures. Decisions are listed separately. A move between town and countryside changes neither the head count nor the migration balance.

- Development now raises the number of people the province can support. It no longer creates a thousand residents each time Agriculture or Commerce levels up. Farms, fisheries, trade buildings, terrain, roads and agricultural research also affect settlement conditions.
- Each month, the game estimates a yearly natural rate between −3.6% and +1.25%, then applies one twelfth of it. It carries fractions into the next month. Poor harvests, unrest, heavy taxes, war exhaustion and occupation can turn growth into decline.
- Each origin can send people to one adjacent, unoccupied province of the same country. Regular migration is capped at 0.06% of the origin per month, rising to 0.4% under occupation before whole-person rounding. Roads improve access and towns attract workers. A second limit protects the receiving town from overcrowding. Everyone moves at most one step per census and keeps their cultural and religious affiliation.
- A shrinking workforce reduces the output of labor-dependent buildings. Standing structures and existing projects remain in place. New work still requires enough available workers. Changes to social groups, trade and recruitment continue to use actual residents.
- On loading an earlier save, the first census takes place at the next month boundary. Past migrations, battles and income records are not reconstructed.

### Japan controls and close-up detail

While playing or paused, choose a speed with **1–5**, the numeric keypad or the gold segments in the top bar. Selecting a speed while paused leaves the campaign paused. A custom binding takes precedence over a number shortcut.

Every Japanese event window has a fixed time bar below the choices. Change speed there or with **1–5**. Use **Space** (or your rebound pause key) or the play/pause button to choose between **Resume at speed N** and **Stay paused**. Time stays frozen through all decisions and results. Postponing an event leaves the clock stopped.

Use **Options → Display → Close-up detail (Japan)** or **F10** to change the close-up view. This setting defaults to on and persists independently of the campaign save. Above 7× the landscape gains terraced paddies, local crops, roadside inns and small shrines, hillside outcrops, riparian vegetation and residential details. A downsampled elevation grid supplies the slopes. Roads, bridges and province geometry are unchanged. At 7.5× the army marker changes to a clan crest, headcount and helmet on a lacquered plate. Unknown armies keep their hidden strength. The tactical overlay and movement rules use the same positions. The fields and houses are decorative. They do not generate income or change development.

Above 10×, carts travel along surveyed roads. Their motion is ambient like the water and clouds. They do not represent merchants, supplies or military units. Fishing boats appear around visible harbors as they grow, where there is room for the hull, drift and wake. Some narrow inlets have no safe fishing positions. Harbor production is unaffected.

The shipped game loads the precomputed countryside in spatial batches. After changes to the Japan roads, settlement sites, trees, elevation or river geometry, regenerate `countryside.bin`, `relief.bin` and `wagon_routes.bin` with `tools/prepare_japan_countryside.py`. Use `tools/prepare_japan_fishing.py` for the offshore positions in `fishing.json`. These scripts are for development only.

### Events and illustrations

The Japanese campaign uses 232 English events, 464 choices and 12 branching stories from 1400 through 1600. Original Hungarian design fields remain in the data for reference. Each chain has a dedicated painting. Each of the 22 Shiba tales and 10 Court Politics events has its own painting. They appear at most once per clan in the normal pool, independently of island ownership. Seasons, regional features and the state of the clan determine eligibility. Nine of these 32 stories include a risky choice with two possible outcomes. The Dogecoin Conspiracy requires peace. His Excellency, the Good Boy can appear in any surviving clan. Other events use nine subject paintings. Each of the 40 main technologies has its own illustration. The 80 related innovations share their parent painting.

- Each eligible clan rolls once per month. The highest applicable chance wins, 8% in peace, 12% below 40 stability and 16% at war. At least three month numbers separate decisions. Due continuations take priority. Unseen eligible stories are preferred, then relative weights determine the result. The ordinary national event pool is replaced for Japan. Global events, secret objectives, peace and diplomatic messages remain.
- Check both options for exact prices, chances and later consequences. Income-based prices use up to 12 past monthly receipts and range from 5 to 150 gold. Disabled options explain what is missing. Esc or × leaves the decision pending. Reopen it from the bottom bar or with the pause key. Time waits for the decision.
- Campaign saves retain choices, targets, pending stories, expiry dates and the random state. A later scene can lapse if the province, partner or war no longer meets its original requirements. Historical regions use the map's corresponding settlements.
- Each numbered condition has a C++ adapter in `native/japan_event_conditions.hpp`. The catalog is `data/events/japan_events_1400_1600.json`. Keep the English labels in sync when changing any design text or numerical effect. The regional and coastal index can be regenerated with `tools/prepare_japan_event_geography.py`.

## Gyorsgombok és térkép

A japán hadjáratban a felső sáv hét gombja a billentyűkiosztásban átköthető. Ha egy gombot már használsz, a korábbi beállításod marad érvényben.

| Alapgomb | Megnyitott nézet |
| --- | --- |
| F3 | Főváros és a tartomány adatai |
| F4 | Következő saját sereg |
| F5 | Épületek a kijelölt saját tartományban, egyébként a fővárosban |
| F6 | Toborzás ugyanitt |
| F7 | Pénzügyek és kereskedelem |
| F8 | Kutatás |
| F9 | Klán és öröklés |

A görgő az egér alatti pontra nagyít. A WASD mozgatja a térképet, az R visszaállítja a teljes nézetet. A Shift + S leállítja a kijelölt sereg mozgását.

Vidd az egeret egy szárazföldi tartomány fölé. A kártyán megjelenik a név, a klán, megszállás esetén az ellenőrző fél és a terep. A fejlettség csak akkor látszik, ha jelenleg rálátsz. A **Last known** az utoljára ismert állapotot jelzi. Az arany keret a kijelölést, a világoskék az egér alatti tartományt mutatja.

A japán klánok a közeledő támadásra is reagálnak. Figyelembe veszik a már úton lévő erőiket és a háborús célt, erőd előtt bevárhatják egymást. A toborzási döntések a hónap különböző napjaira esnek. Ha a főváros kiesik, más alkalmas tartományban is indíthatnak kiképzést.

## Gyors próba

Az Ashikaga országgal kezdve Kiotóban kipróbálható az útfejlesztés, Kóbéban a kikötő. A kettő együtt többe kerülhet a kezdőtőkénél. A játékon belül angolul szerepelnek a gombok.

* Nagyíts rá egy útra és saját sereg kijelölése nélkül kattints rá jobb gombbal. A **Provincial Roads** ablak mutatja a tartomány összes útszakaszára vonatkozó árat és a havi többletköltséget. Kijelölt seregnél a jobb kattintás továbbra is mozgási parancs. A kiinduló tartományra kattintva megáll a sereg.
* A sereg adatlapján a **Supply from** mutatja a fővárost, a tényleges ellátást, az út hosszát és a fejlesztett provinciák számát. A **Replenish lead** folyamatosan feltölti a hiányos ezredeket. A **Stop refills** leállítja a kérést. Új ezredhez használd a **Recruit Regiments** listát.
* A tengerparti tartományban a **Buildings → Harbor** hajóikon építi a következő szintet. A **Goods** fülön követhető a termelés. A megszállás leállítja az építkezést.
* A csatajelző megnyitja a napi kimutatást. A piros szám az elvesztett katonákat mutatja, a lila érték a morál csökkenését százalékpontban. Az egérrel egy ezredre állva látszik az elszenvedett és a kiosztott sebzés, valamint a célpont.

## Japán fejlesztések 1400–1600

Az országválasztóban és a játékban a maximális nagyítás 16× helyett 24×. A 34 klán színei mindkét nézetben azonosak. A szomszédos területek eltérő árnyalatot kapnak.

### Kutatás

Kattints a bal felső országzászlóra, majd a **Technology** fülre. Ott válassz egy aranyszínű fejlesztést, jelölj ki támogatót, majd kattints a **Start Research** gombra. A saját országod kutatását irányíthatod. A többi klán adatlapját is megnyithatod. A **Switch Research** megtartja a korábbi haladást, az el nem költött pontok megmaradnak. A feltételeket az adott kártyán és a részleteknél is látod.

* A CSV öt ága összesen 40 kutatható technológiát tartalmaz. Ezek ára együtt 501 500 pont. Az év és valamennyi előfeltétel számít. A 80 kapcsolódó innováció esély alapján érkezik, pontot nem kell rájuk költeni. A szárazföldi szomszédoktól is átvehetsz tudást. Az esélyeket a hónap elején rögzíti a játék, a jóváírás a hónap végén történik.
* A havi alap 175 pont. A nemesség bónusza az ereje és hűsége szorzatának 120-ad része százalékban, legfeljebb 25%. A kezdeti 24-es erő és 50-es hűség +10%-ot jelent.
* A **Clan Patronage** a hadügyhöz, a **Temple Schools** a mezőgazdasághoz és az iparhoz, a **Court Sponsorship** a gazdasághoz és a közigazgatáshoz ad +10%-ot. A megfelelő támogatóval a kezdő klán 210 pontot kap havonta.
* A **Buildings → Study** csoportban a Temple School +2, a Library +3, a Printing House +5 pontot ad havonta, szintenként. Ezek a százalékos bónuszok után adódnak hozzá, országonként összesen legfeljebb 30 pontig.
* Az **Academy** alapára 1 200 arany, az építése 360 nap, a fenntartása havi 5 arany. Minden működő akadémia +10 százalékpontot ad a kutatási sebességhez. Tartományonként egy, országonként öt épülhet, az építés alatt állók is foglalják a helyet. A megszállt kutatóépületek nem adnak pontot.

A békés próbában 34 klán a legelső alkalommal választott kutatást, hozzá illő támogatót kapott, és a kezdő nemesi bónusz maradt érvényben. Az egész fa átlagosan 1599,48-ban készült el külön kutatóépület nélkül, határokon átívelő tudásátadás mellett. A végeredmény 1588,67 és 1602,42 közé esett. Tudásátadás nélkül az átlag 1602,44, egy induló akadémiával és tudásátadással 1587,10 volt. Ezek kutatási próbák, egy tényleges kampányban a háborúk, építkezések és a választott sorrend is számít. Az összes innováció megszerzésére nincs évgarancia.

### Építkezés és helyi toborzás

A **Buildings** menüben az **All** mind a 36 típust mutatja. A többi gomb a 12 gazdasági, 6 kereskedelmi, 10 katonai, 4 kutatási és 4 igazgatási épületet szűri. A bal kattintás épít, a jobb kattintás egy szintet bont. Az egérrel az ikon fölé állva látszik az ár, az idő, a várható havi helyi egyenleg, a bónusz és az akadály. Az országos előnyök külön szerepelnek.

* Minden megépült szint az alapár 5%-ával drágítja a következőt ugyanott. Egy 21-es Farm következő szintje 30 × 2,05 = 61,50 arany, az infláció és a kutatási kedvezmények előtt. A régi gazdaságból a kezdő Farm és Smithy hozama és a meglévő munkaerőszabályok megmaradtak. A katonai épületekhez nem kell külön szabad munkás.
* A Mine lelőhelyet, a Fishery tengert vagy tópartot, a Lumber Camp erdőt, a Vineyard megfelelő klímát és gyümölcsöt vagy termőföldet igényel. A Harbor továbbra is csak tenger mellett épülhet.
* Market, Warehouse, Caravan Station, Harbor, Trade Center és Post Station szintenként 1 százalékpontnyi bónuszt ad a pozitív kereskedelmi nyereségre. A közös határ országonként +50%. Az útfejlesztések külön számítanak. A kikötő áruit és helyi bevételét is megtartottuk.
* Új játékban a főváros a kezdő sereghez igazított Barracks-szinttel indul. Legalább egy további, 200 fős ezrednek marad hely. Korábbi mentés betöltésekor a meglévő épületek és seregek megmaradnak.
* A **Recruitment → Compare units** két kiválasztott ezred alapadatait veti össze. Az **Attack / gold** értéke (Fire + Shock) / arany, azonos súlyú szakaszokkal. A csata eredményét a létszám, morál, terep, ellátás és egyéb tényezők is befolyásolják.
* A tartományi kiképzéshez minden előírt épületnek ugyanott kell állnia. A milíciához nincs épületfeltétel. A seregből rendelt ezredekhez a játék külön szabad helyeket keres úgy, hogy együtt a legkevesebbet utazzák a közúton. Ha nincs elég alkalmas hely, az egész kérést elutasítja. A megszállás vagy egy szükséges épület lebontása szünetelteti a kiképzést.
* Az eredeti 20 egység ára, képzési ideje, menetideje és két harci szorzója a beküldött táblázatot követi. Az új típusok havi fenntartása és napi ellátási igénye első egyensúlyi beállítás. A Firearm bónusz a Teppō Ashigaru, Nanban Musketeers, Dutch Musketeers, Pike and Shot és Mounted Teppō típusokra vonatkozik. A könyv ikonnal jelölt Academy kutatást gyorsít, a Military Academy a Samurai képzéséhez szükséges.

| Egység | Legkorábbi év | Kutatás | Helyi épület |
| --- | ---: | --- | --- |
| Ashigaru | 1400 | – | Barracks |
| Peasant Levy | 1400 | – | – |
| Light Ashigaru | 1400 | Organized Military Musters | Training Ground |
| Yari Ashigaru | 1400 | Organized Military Musters | Yari School |
| Long Yari | 1475 | Organized Yari Formations | Yari School |
| Armored Retainers | 1450 | Refined Smelting Practices | Armory |
| Samurai | 1450 | Ashigaru Drill | Military Academy |
| Yumi Ashigaru | 1400 | – | Archery School |
| Crossbow Corps | 1430 | Specialized Craft Workshops + Regional Merchant Agreements | Archery School |
| Teppō Ashigaru | 1543 | Matchlock Adoption | Gunsmith |
| Dutch Musketeers | – | – | Artificial Island + Dutch settlement |
| Nanban Musketeers | 1560 | Matchlock Adoption + Large Artisan Production Districts | Gunsmith |
| Pike and Shot | 1575 | Coordinated Combined-Arms Formations + Open Market Charters | Gunsmith + Yari School |
| Mounted Retainers | 1400 | – | Stable |
| Light Riders | 1400 | Organized Field Provisioning | Stable |
| Mounted Archers | 1450 | Ashigaru Drill + Regional Merchant Agreements | Stable + Archery School |
| Mounted Samurai | 1475 | Organized Yari Formations + Refined Smelting Practices | Stable + Armory |
| Mounted Teppō | 1543 | Matchlock Adoption + Domain Army Organization | Stable + Gunsmith |
| Artillery | 1500 | Coordinated Ironworking Centers | Cannon Foundry |
| Light Field Artillery | 1543 | Coordinated Ironworking Centers + Matchlock Adoption | Cannon Foundry |
| Heavy Siege Artillery | 1567 | Large Artisan Production Districts + Open Market Charters | Cannon Foundry + Armory |

Az év önmagában nem old fel új típust. A ritkább külföldi mintájú egységekhez két ágból kell tudást szerezni. Az új tüzérségi rendelésekhez is kell ipari kutatás és öntöde. A korábban elkészült ezredek a mentésben megmaradnak.

## Utak, ellátás és kereskedelem

| Út | Alapár | Havi fenntartás | Menetsebesség | Ellátási kapacitás | Maximális útvonalbónusz |
| --- | ---: | ---: | ---: | ---: | ---: |
| Földút | – | 0 | alap | 100% | 0% |
| Kőút 6-os fejlettségtől | automatikus | 0 | +10% | 115% | +5% |
| Post Road | 180 | 0,60 | +35% | 145% | +25% |
| Imperial Highway | további 450 | 1,80 | +75% | 190% | +50% |

Az árakat az infláció módosítja. A fenntartást a tulajdonos fizeti. A két vásárolt szint egymásra épül, az első földútról is megvehető. A sebesség a menet két végpontjának átlagát veszi, a játék egész napokra kerekít. A már megkezdett szakasz érkezési napja változatlan.

A fővárosból induló ellátás a saját és az átjárható baráti tartományok legkisebb szállítási költségű útját választja. Egy szakasz költsége a két végpont relatív kapacitása reciprokának átlaga. Az út teljesítménye a szakaszszám osztva az összköltséggel, majd az elsőn túli szakaszonként 0,055-tel növekvő távolsági osztóval. A fővárosban a helyi útszint érvényes.

100%-on a pihenő ezredek napi 2 százalékpont morált nyernek. A kért feltöltés hiányos ezredenként napi 3 fő, a kerettől függően. Egy katona egy manpowerbe és infláció előtt 0,01 aranyba kerül. A töredék átkerül másnapra. A sereghez külön rendelt erősítés kiképzése a toborzóhely ellátása szerint halad. Ha az út megszakad, a szállítás és az erősítés kiképzése szünetel, helyben napi 0,3 százalékpont morál tér vissza. A már úton lévő egységek a tényleges utakon vonulnak tovább.

Az útvonal nyereségét a burkolt szárazföldi úthossz aránya alapján 1–5% növeli. Ezen felül a Post Road szakaszai 20%, a legjobb utak 45% súllyal számítanak. A veszteséges irányoknál a megtakarítás legfeljebb a nullszaldóig csökkenti a veszteséget. A tengeri táv kimarad a súlyozásból. A Sasebo–Yanai átkelés kereskedelmi kapcsolat. A helyi többlet a saját ellenőrzésű provincia pozitív nettó termelésének 10 vagy 20 százaléka az országos módosítók előtt. Az alacsony forgalmú utak fenntartása meghaladhatja a többletet.

## Kikötők

283 lakható tengerparti provinciában építhető 1–10. szint. A hajókat, rakpartokat és raktárakat a partszakasz alakjához igazított elrendezés adja. Az összekötő út a közelebbi útra vagy a településre vezet.

Szintenként 110 arany és 90 nap a beruházás. Normál körülmények között a havi 0,12 hal és 0,01 gyöngy 5 és 36 arany egységárral 0,96 bruttó értéket ad. A 0,20 arany kikötői üzemeltetés a legénységet is fedezi, külön városi munkaerőt nem köt le. Teljes hatósági ellenőrzésnél és normál időjárásnál a havi helyi többlet 0,76 arany. Minden szint 0,30 exportkapacitást és a regionális plafonig 0,12 százalékpont kereskedelmi bónuszt ad. A többi épülethez hasonlóan a piac az áruk összértékével számol. A két termék megfér a tartomány eredeti árucikke mellett.

## Partvidék

A **Political**, **Provinces** és **Terrain** nézet a 67 tengeri körvonal előre kiszámított változatát rajzolja. A part közelében az eredeti határ alapján lehet kattintani. Az elemző nézetekben és kijelöléskor ezért kis eltérés látszhat. Az öt történelmi tó külön medret használ.

A partvonal újragenerálásához az utak és a folyók után előbb a `tools/prepare_japan_harbors.py`, majd a `tools/prepare_japan_shoreline.py` futtatandó. A `tools/test_japan_shoreline.py` ellenőrzi a kanyarokat, az összes kikötő vízfelületét és szárazföldi udvarát, a bekötőutakat, a folyótorkolatokat és az eredeti játéktér sértetlenségét.

## Csaták

A harcteret már tartó fél 5%-kal kisebb közvetlen létszám- és morálsebzést kap, síkságon is. A játék a létszámveszteség kerekítése előtt számolja ezt a kedvezményt. Egyidejű érkezéskor a területet ellenőrző fél véd, ha részt vesz a csatában. Ha nincs azonosítható védő, egyik fél sem kap bónuszt. A csata közben beérkező erősítések nem változtatják meg a szerepeket.

Az első három nap Fire, a következő három Shock, ezután a ciklus ismétlődik. Oldalanként egy 0–9 közötti dobás és egy haditerv érvényes a három napra. A tábornok adott szakaszhoz tartozó képességeinek különbsége és a védőt segítő terep módosítja a dobást. A szakasz elején a jelen lévő parancsnokok közül választ a játék.

A 9 oszlopos első sor mögött áll a tüzérség. A gyalogság egy, a lovasság két oszlopra képes oldalazni. A fedezett első sor 12%-kal kisebb sebzést kap. A tartalék naponta 0,5 százalékpontot veszít a moráljából. A megroppant szárny egyszeri 10%-ot von le a megmaradt morálból.

A napi találatok egyszerre érkeznek. A veszteség és a morál külön számolódik. Az erő, a harci szakasz, a formáció, a haditerv, az időjárás, a fegyelem és a védelmi érték egyaránt számít. A morálellenállás 0, 75 és 100%-os fenntartásnál 70, 100 és 110%. A hagyomány legfeljebb további 12 százalékpontot ad, ehhez még a kutatott morálellenállás is hozzáadódik. Egyidejű összeomláskor az utoljára megtörő sor tarthatja meg a mezőt. Kényszerű megfutáskor a túlélők 4%-a elvész, felfelé kerekítve. A kézi visszavonulás kivonja a sereget a sorból.

Az útvonalon haladó jelölők a menetidőt követik. A csata továbbra is a provincia szintjén indul, ekkor az egységek középre kerülnek. Ha két sereg ugyanazon a napon pontosan helyet cserél, a határon nem indul külön csata. Közvetlenül szomszédos 1 119 pár közül 1 089 szárazföldi, 30 vízi átkelést is tartalmaz. Összefüggő út nélküli távoli fővárosi visszatéréskor a jelölő a régi ívet használja.

## Összehasonlító mérés

A régi és az új feloldóval ugyanazt a hét helyzetet futtattuk le, helyzetenként 1 024 véletlen kezdőértékkel. Azonos 3–3 gyalogezred nyílt terepen átlagosan 4,17 helyett 15,09 napig harcolt. A két fél összesített létszámvesztesége 60,94%-ról 36,74%-ra csökkent. A háromoldalú tesztben az oldalak 0/7/1017 helyett 344/313/367 alkalommal nyertek. A 6–3-as felállásban mindkét irányban minden alkalommal a számbeli fölény győzött. Ezek elkülönített, azonos összetételű tesztcsaták, parancsnoki döntések és kampánybeli erősítések nélkül.

Korábbi japán mentésben a már zajló csata a következő harci napon tér át az új szakaszokra. A régi napló megmarad. A World és North America térképen a korábbi szabályok érvényesek.

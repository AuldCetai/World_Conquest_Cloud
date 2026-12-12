# Japán 1400 – játékmenet és mérési jegyzetek

## Gyors próba

Az Ashikaga országgal kezdve Kiotóban kipróbálható az útfejlesztés, Kóbéban a kikötő. A kettő együtt többe kerülhet a kezdőtőkénél. A játékon belül angolul szerepelnek a gombok.

* Nagyíts rá egy útra és saját sereg kijelölése nélkül kattints rá jobb gombbal. A **Provincial Roads** ablak mutatja a tartomány összes útszakaszára vonatkozó árat és a havi többletköltséget. Kijelölt seregnél a jobb kattintás továbbra is mozgási parancs. A kiinduló tartományra kattintva megáll a sereg.
* A sereg adatlapján a **Supply from** mutatja a fővárost, a tényleges ellátást, az út hosszát és a fejlesztett provinciák számát. A **Replenish lead** folyamatosan feltölti a hiányos ezredeket. A **Stop refills** leállítja a kérést. Új ezredhez használd a **Recruit Regiments** listát.
* A tengerparti tartományban a **Buildings → Harbor** hajóikon építi a következő szintet. A **Goods** fülön követhető a termelés. A megszállás leállítja az építkezést.
* A csatajelző megnyitja a napi kimutatást. A piros szám az elvesztett katonákat mutatja, a lila érték a morál csökkenését százalékpontban. Az egérrel egy ezredre állva látszik az elszenvedett és a kiosztott sebzés, valamint a célpont.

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

Az első három nap Fire, a következő három Shock, ezután a ciklus ismétlődik. Oldalanként egy 0–9 közötti dobás és egy haditerv érvényes a három napra. A tábornok adott szakaszhoz tartozó képességeinek különbsége és a védőt segítő terep módosítja a dobást. A szakasz elején a jelen lévő parancsnokok közül választ a játék.

A 9 oszlopos első sor mögött áll a tüzérség. A gyalogság egy, a lovasság két oszlopra képes oldalazni. A fedezett első sor 12%-kal kisebb sebzést kap. A tartalék naponta 0,5 százalékpontot veszít a moráljából. A megroppant szárny egyszeri 10%-ot von le a megmaradt morálból.

A napi találatok egyszerre érkeznek. A veszteség és a morál külön számolódik. Az erő, a harci szakasz, a formáció, a haditerv, az időjárás, a fegyelem és a védelmi érték egyaránt számít. A morálellenállás 0, 75 és 100%-os fenntartásnál 70, 100 és 110%. A hagyomány legfeljebb további 12 százalékpontot ad. Egyidejű összeomláskor az utoljára megtörő sor tarthatja meg a mezőt. Kényszerű megfutáskor a túlélők 4%-a elvész, felfelé kerekítve. A kézi visszavonulás kivonja a sereget a sorból.

Az útvonalon haladó jelölők a menetidőt követik. A csata továbbra is a provincia szintjén indul, ekkor az egységek középre kerülnek. Ha két sereg ugyanazon a napon pontosan helyet cserél, a határon nem indul külön csata. Közvetlenül szomszédos 1 119 pár közül 1 089 szárazföldi, 30 vízi átkelést is tartalmaz. Összefüggő út nélküli távoli fővárosi visszatéréskor a jelölő a régi ívet használja.

## Összehasonlító mérés

A régi és az új feloldóval ugyanazt a hét helyzetet futtattuk le, helyzetenként 1 024 véletlen kezdőértékkel. Azonos 3–3 gyalogezred nyílt terepen átlagosan 4,17 helyett 15,09 napig harcolt. A két fél összesített létszámvesztesége 60,94%-ról 36,74%-ra csökkent. A háromoldalú tesztben az oldalak 0/7/1017 helyett 344/313/367 alkalommal nyertek. A 6–3-as felállásban mindkét irányban minden alkalommal a számbeli fölény győzött. Ezek elkülönített, azonos összetételű tesztcsaták, parancsnoki döntések és kampánybeli erősítések nélkül.

Korábbi japán mentésben a már zajló csata a következő harci napon tér át az új szakaszokra. A régi napló megmarad. A World és North America térképen a korábbi szabályok érvényesek.

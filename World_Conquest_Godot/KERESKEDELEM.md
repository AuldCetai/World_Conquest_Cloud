# Kereskedelem

A **Finance** ablakban válassz saját piacközpontot, majd nyisd meg az útvonalait. Vidd az egeret egy célpiacra a várható havi eredményhez. A célok összehasonlításakor a becslés azt mutatja, mi történne a jelenlegi árufedezettel, kereslettel és verseny mellett, ha a piac teljes exportját oda irányítanád. A tényleges összeget az alkalmazott exportarányok és a havi elszámoláskori piaci helyzet határozzák meg.

Az **Activate route** elindítja a kiválasztott kapcsolatot. Ha már van útvonalad, a **Switch route** ugyanannak a piacnak az exportját az új célra irányítja. A **Split exports manually** alatt több cél között is szétoszthatod. A **Stop exports** kiüríti az induló piac útvonalait, a **Use Automatic Routes** visszaadja a döntést a játéknak. A **Refresh** újraszámolja a becslést, és megtartja a még mentetlen arányokat.

## Csomópontok és profit

- Az induló piacközpont tulajdonosa osztja el az exportot. A piac áruját több ország provinciái is adhatják. A kereskedelmi eredményből az induló piachoz tartozó országok a pozitív helyi termelési hozzájárulásuk arányában részesülnek.
- A helyben megtermelt érték és az exportkapacitás szab határt az ajánlatnak. Ha a célpiac kevesebbet tud felvenni, mint amennyit a beérkező útvonalak együtt kínálnak, arányosan osztja el a keresletet. A mesterségek, a célpiac vonzereje, a szállítás költsége és kockázata befolyásolják a nyereséget. Háború és a piacközpont megszállása is leállíthat egy kapcsolatot.
- A kézi elosztásnál a célpiacok részesedése együtt legfeljebb 100% lehet. Egy út elengedéséhez állítsd az arányát nullára. Két cél között egyetlen alkalmazással is áthelyezheted ugyanazt a kereskedőt. Automatikus módban a piac maga választ a nyereséges kapcsolatokból.
- A ténylegesen működő útvonalak mindegyike egy kereskedőt köt le az induló ország készletéből. A kereskedői megbízatások is ugyanebből a készletből foglalnak. Lakott országban egy kereskedő jár alapból, és minden teljes **150 000 lakos** további helyet ad. Az *Expand Agent Corps* döntés további egy helyet ad. Így 150 000 lakosnál kettő, 300 000-nél három kereskedő jár a döntés előtt.

A kereskedőlimit minden saját, lakható szárazföldi provincia városi és vidéki lakosságát egyszer számolja. A Society ablak kultúra- és vallásarányai szintén a lakosok számát követik. A tört százalékos havi változások összeadódnak.

A kincstár századaranyban számol. A cent alatti kereskedelmi nyereség vagy veszteség átkerül a következő havi elszámolásra, és mentés után is megmarad.

## A kövezett út hozama

A számítás a két központ közötti legrövidebb, összefüggő szárazföldi úton halad. Minden átszelt provincia a benne megtett út hosszával számít. **6 összfejlettségtől** kövezett az adott szakasz. Az összfejlettség a mezőgazdaság, a kereskedelem és az infrastruktúra szintjének összege.

| Kövezett távolság aránya | Bónusz a pozitív útvonalprofitra |
| --- | --- |
| 0% | 0% |
| 25% | +2% |
| 50% | +3% |
| 75% | +4% |
| 100% | +5% |

Bármennyi kövezett szakasznál a bónusz **1% + 4% × kövezett hányad**. Például 10 arany alapnyereség és félig kövezett út mellett a csomópont 10,30 arany nyereséget ér el. Ebből 40%-os helyi hozzájárulás esetén az ország része 4,12 arany.

A japán pályán Kiotó és Toszaminato között van összefüggő úthálózat. Hakata másik szigeten fekszik. Kereskedni a szigetek között is lehet, a szárazföldi útbónusz ott 0%. A World és a North America térképen a játék jelenleg ugyanígy, útbónusz nélkül számolja a kereskedelmet.

WORLD CONQUEST v235 — GODOT ÉS C++ PORT

INDÍTÁS

Bontsd ki a World_Conquest_Windows_x64.zip csomagot, majd indítsd a
World Conquest.exe fájlt. A game mappa maradjon mellette. A játékhoz
szükséges motor és előkészített assetek a ZIP-ben vannak.

A Not-main ág klónozása után futtasd a git lfs pull parancsot a repó
gyökerében. Windows x64-en a Play_World_Conquest.cmd indítja a játékot
a csomagolt engine/Godot.exe (Godot 4.7.2) és bin/world_conquest.dll
segítségével. Másik Godot-példány a GODOT_EXE változóval adható meg.
Az első indítás előkészíti az asseteket, ami hosszabb ideig tarthat.

A kampányválasztóban válaszd a World 1400, a North America vagy a Japan 1400
pályát, majd az országot. Az eredeti határok, háttérképek, zászlók és jelölők
a csomag részei. Bal kattintás a kijelölés, jobb kattintás a mozgás,
Shift + jobb kattintás a diplomácia. A kijelölt sereg menetét a jelenlegi
tartományára jobbklikkelve vagy Shift+S-sel állíthatod le, a szakasz első felében.
Egérgörgővel lehet nagyítani. A kamerát WASD-vel, illetve jobb vagy középső
egérgombbal húzva lehet mozgatni.
Jobb felül négy idősebesség választható. A Space és a lejátszásgomb a
kiválasztott fokozaton vált a szünet és a futás között.
F1 nyitja a kampányparancsokat, F2 a térképnézeteket.

A Finance ablakban válassz saját piacközpontot, majd az Edit Trade Routes
gombot, vagy kattints duplán a piacközpont egyik útvonalára. Az Export %
mezők összege legfeljebb 100% lehet. Az Apply Manual Shares menti az
elosztást, a Use Automatic Routes visszakapcsolja az automatikus útvonalakat.

A kampányparancsok között elérhető a mentés, betöltés és a Map Editor. A szerkesztőben
új ország, tartományi adatok, demográfia, Area-tagság és Market-hozzárendelés
szerkeszthető. A később újranyitható konfiguráció a saját map.json fájlra és
az eredeti pálya geometriájára hivatkozik. A kampányhoz tartsd meg mindkettőt.

FUTTATÁS ÉS TESZT

A fejlesztéshez nyisd meg a project.godot fájlt a csomagolt Godot
szerkesztőjében. A tools/build_native.cmd újrafordítja az x64 DLL-t.
A fordításhoz Visual Studio vagy Build Tools kell a Desktop development
with C++ munkacsomaggal és Windows SDK-val. Újrafordítás előtt zárd be a
játékot és a szerkesztőt. Az integrált tesztek naplója reports/godot-smoke.log.

  Play_World_Conquest.cmd --test
  Play_World_Conquest.cmd --test world_1400
  Play_World_Conquest.cmd --test north_america

A játékosoknak szánt Windows x64 ZIP újracsomagolása a Godot-projekt
mappájából, a fent megadott C++ buildeszközökkel és egy friss DLL-lel.

  powershell -NoProfile -File tools\package_windows.ps1 -OutputPath ..\World_Conquest_Windows_x64.zip

Az előkészített pályaadatok a csomag részei. Újraimportáláshoz a teljes
v235 kiadási ZIP vagy a main ág külön, Git LFS-sel letöltött klónja
használható. A következő parancsokat a Godot-projekt mappájában futtasd,
az utolsó sorban a saját forrásod útvonalát add meg.

  py -3.12 -m venv .venv-import
  .venv-import\Scripts\python.exe -m pip install -r tools\requirements-import.txt
  .venv-import\Scripts\python.exe tools\import_scenarios.py "C:\Projects\World_Conquest_Cloud_main\world_conquest_v065" --bake-triangles

A kampányokban a C++ szimuláció számolja a népességet, a
munkaerőt, az építkezést, a dukátos kereskedelmet, az időt, a hadsereget, a
toborzást, a foglalást, a békét és a felderítést. Az eredeti esemény- és
technológiaadatokat az új felület olvassa. A port mentése .wcport formátumú.

ELLENŐRZÖTT HATÁROK

A World 1400 és North America eredeti geometriája a v235 forrásából
került a portba. Mindkét fájl SHA-256 azonosítója egyezik a v235 Git LFS
hivatkozásában tárolt értékkel. A Godot a két nagy pályán az eredeti pontokból készített
bináris geometriát használja a betöltéshez.

A v235 teljes egyezéséhez még hátravan a Python-kampánymentések betöltése,
a határrajzoló és tartományosztó/egyesítő szerkesztő, valamint több eredeti
kezelőfelületi részlet és hosszú kampányszintű viselkedés összehasonlítása.
Az ellenőrzések köre és a mért eredmények a reports/ellenorzes.txt fájlban
olvashatók. A projekt Git ága a Not-main.

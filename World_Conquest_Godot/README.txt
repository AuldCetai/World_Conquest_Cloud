GODOT PORT v241 (2026-12-09)
Current development targets this Godot/C++ project. Python v235 remains the source
reference. Launch with Play_World_Conquest.cmd. Existing .wcport saves remain
supported; Python .wcgame import and Linux native builds are not implemented.
Zoom range is 1x to 16x. Country labels use the Python principal-axis/chord and
curved-glyph fitting method, ported to Godot without a Python runtime dependency.
Province/Area map text and the province-name mode are removed; Areas colouring
remains. Country layouts change on observed ownership transfers, not camera,
control, fog or mapmode changes. The mapmode selector sits at the
left corner of the bottom status bar.
The setup Theme selector offers Navy/Gold and Parchment or Light Brown/Silver;
the campaign Menu also offers theme switching. Popups use styled visible borders.
War declaration previews include allies, sides, strength and stability cost.
Enemy-flag war banners open a vertical summary (left-click) or paused peace
builder (right-click). Your strength is known; foreign military details stay
unknown. Combat casualty counters cover recorded land-battle losses; older saves
without these counters show unknown totals rather than invented history.
Press the player flag to open Nation Management: Society, Finance, Military,
Technology (including Government), Diplomacy and Estates tabs. These pages share one
window; Finance retains its established controls and Trade Routes editor.
Shift-right-click a province or a menu flag to open its owner's Diplomacy page.
Ordinary right-click remains movement; it does not open diplomacy.
Military, Society and Estates include rosters, charts, acceptance controls and
privilege icons. The province panel contains five retained, scrollable tabs:
Details (titles, army/project information), Buildings (infrastructure, built levels,
construction and the 4x5 build grid), Society (population, unrest, cultures and
religions), and Goods (market, trade good, Agriculture/Commerce, production,
upkeep, net and development focus controls), plus Recruitment/army controls.
There is no separate Location Details header button; Logs opens from Menu.
Shared artwork and environmental
icons stay above the tabs; missing terrain-vegetation art keeps its blank space.
The campaign Menu includes Keybindings and Developer Options. Keyboard shortcuts
are editable/persistent with conflict checks and reset defaults; Shift-right-click
diplomacy and other mouse gestures remain fixed. AI difficulty is selectable in
setup. Developer options reveal the map without changing actual exploration,
force acceptance of valid player peace terms, and declare neighbour wars through
normal treaty/subject rules and costs. Campaign saves retain testing options;
new campaigns start with them off. These controls are for testing, not balance.
Recruitment offers Select all armies in this province. Ctrl-click own markers to
adjust the group; right-click gives a group movement order. Stop Movement/the
configured shortcut stops the group before its movement lock. Group move/stop is
atomic: an invalid/locked member rejects the whole order. Army Commands can merge
the selected group when normal merge rules allow; detailed stats show its lead army.
Fort/battle/siege/contact markers obey visibility. Goods/market-centre icons are
restricted to their mapmodes. The existing domestic AI restoration remains active.
See CHANGELOG.txt and reports/VALIDATION_V239.txt for scope and validation evidence.
v241 scope and evidence: reports/VALIDATION_V241.txt and BASELINE_V241.json.
Pies have borders and no text inside them; numeric breakdowns remain outside.
Province Society has culture, religion and exclusive social-status pies. Tooltip
text is white in all themes. Elite status represents Nobility, Burghers, Clergy
and Crown households; it is capped at 1.5% of owned inhabited population. Neutral
inhabited population is 100% Nomads by gameplay rule, not a historical claim.
Owned Nomad shares are approximate setup values derived from local cultures and
terrain, documented in data/content/social_status_1400.json. Edit that file and
run tools/prepare_social_profiles.py to rebuild authored scenario profiles.
Total people and urban/rural settlement/workforce inputs are preserved; social
status is a separate exclusive classification, not extra people or extra labor.
Social shares/counts refresh with growth and legal ownership changes. The
Uninhabited culture placeholder has been removed from all maintained scenarios.
Existing .wcport saves receive a logged social-model-v1 upgrade, preserving their
population and saved policy. Missing profiles default to 1.5% Elite and zero
owned Nomads; current scenario profiles are never injected into old saves.
Start a new campaign to use all newly authored regional Nomad shares.
Performance caution: exact glyph fitting adds ownership-change/startup work.
The current World layout sample is slower than v240. Paired labels-on/off pans
show essentially equal frame medians; cross-release p95 samples are noisier and
some exceed v240. See the validation report; no GT510 acceptance is claimed.
Province geometry editing/rebuild tooling was excluded from this gameplay/UI pass.
Portable C++ build option: tools/build_native_portable.ps1 -Compiler <clang++.exe>
-RunRegression. The existing tools/build_native.cmd uses MSVC when installed.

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

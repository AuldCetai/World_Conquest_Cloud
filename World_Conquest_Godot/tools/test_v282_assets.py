"""Focused read-only asset relocation and map-data invariants for v282."""
from pathlib import Path
import hashlib, json, subprocess, re
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
config = json.loads((ROOT / "data/content/battlefield_art.json").read_text(encoding="utf-8"))
assert len(config["files"]) == 90
entries = subprocess.check_output(["git", "ls-tree", "-r", "ad21909", "--", "Battle_Screen_Backgrounds_90_PNG"], cwd=REPO).decode().splitlines()
source = {line.split("\t", 1)[1].split("/", 1)[1]: line.split()[2] for line in entries}
for relative in config["files"]:
    path = ROOT / "Assets/battlefields" / relative
    data = path.read_bytes()
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == source[relative], relative
    with Image.open(path) as image:
        assert image.size == (1254, 410), relative
assert not (REPO / "Battle_Screen_Backgrounds_90_PNG").exists()
for relative in ["data/scenarios/japan_1400/map.json", "data/scenarios/japan_1400/campaign_frontier.json", "data/scenarios/japan_1400/render_triangles.json"]:
    prior = subprocess.check_output(["git", "show", "ad21909:World_Conquest_Godot/" + relative], cwd=REPO)
    current = (ROOT / relative).read_bytes()
    if prior.startswith(b"version https://git-lfs.github.com/spec/v1"):
        oid = re.search(rb"oid sha256:([a-f0-9]{64})", prior).group(1).decode()
        assert hashlib.sha256(current).hexdigest() == oid, relative
    else:
        assert json.loads(prior) == json.loads(current), relative
print("PASS 90 battlefield paintings unchanged byte-for-byte, 1254x410 each, centralized in Assets")
print("PASS maintained base map, 8043-location campaign and render triangles unchanged in all data values (Git line endings ignored)")

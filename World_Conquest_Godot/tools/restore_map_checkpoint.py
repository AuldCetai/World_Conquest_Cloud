"""Restore only geography from an explicit checkpoint; preserve current mechanics.

Default is a dry run. Archive every overwritten/retired file before --apply.
Rebuild selector previews and derived coastal-port plans after applying.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/map_restore_v272"
RETIRED = [
    "data/regions/seaways/geometry.json",
    "data/regions/seaways/water_geometry.json.z",
    "data/scenarios/japan_1400/polygons_current.json",
    "data/scenarios/japan_1400/coastal_ports.json",
    "data/content/sea_localization.json",
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def draw_china(base, name):
    """Offline geometry evidence, not a GUI/performance substitute."""
    from PIL import Image, ImageDraw
    w = read(base / "data/scenarios/japan_1400/campaign_frontier.json")
    module = next(m for m in w["region_modules"] if m["id"] == "ming")
    polys = read(base / module["geometry"].removeprefix("res://"))["polygons"]
    rings = [r for pid, parts in polys.items() if not w["provinces"][pid].get("water") for r in parts]
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    frame = (min(xs), min(ys), max(xs), max(ys))
    image = Image.new("RGB", (1200, 900), "#162f3d")
    pen = ImageDraw.Draw(image)
    scale = min(1150 / (frame[2]-frame[0]), 820 / (frame[3]-frame[1]))
    project = lambda p: (25+(p[0]-frame[0])*scale, 50+(p[1]-frame[1])*scale)
    for pid, parts in polys.items():
        p = w["provinces"][pid]
        if p.get("water"):
            continue
        color = w["countries"].get(p.get("owner"), {}).get("color", "#8a9279")
        for ring in parts:
            if len(ring) >= 3:
                pen.polygon([project(v) for v in ring], fill=color, outline="#283b40")
    pen.text((20, 15), name + " - offline province geometry (not GUI)", fill="white")
    REPORT.mkdir(parents=True, exist_ok=True)
    image.save(REPORT / (name + ".png"))


def restore(snapshot, archive, apply):
    snapshot, archive = snapshot.resolve(), archive.resolve()
    if not (snapshot / "data/scenarios/japan_1400/campaign_frontier.json").is_file():
        raise ValueError("Missing checkpoint campaign")
    if archive == snapshot or archive == ROOT or ROOT in archive.parents:
        raise ValueError("Archive must be outside the maintained application")
    paths = sorted(p.relative_to(snapshot) for folder in ["data/regions", "data/scenarios/japan_1400"]
                   for p in (snapshot / folder).rglob("*") if p.is_file())
    changed = [p for p in paths if not (ROOT/p).exists() or digest(ROOT/p) != digest(snapshot/p)]
    print("Map files to restore:", len(changed), "retired derived paths:", len(RETIRED))
    if not apply:
        return
    if archive.exists():
        raise ValueError("Use a fresh archive directory")
    archive.mkdir(parents=True)
    backup_paths = changed + [Path(p) for p in RETIRED] + [Path("data/scenarios/index.json")]
    for rel in backup_paths:
        if (ROOT/rel).is_file():
            target = archive/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT/rel, target)
    draw_china(ROOT, "before")
    for rel in changed:
        target = ROOT/rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(snapshot/rel, target)
    for rel in RETIRED:
        target = ROOT/rel
        if target.is_file():
            target.unlink()
    index = read(ROOT/"data/scenarios/index.json")
    old_entry = next(v for v in read(snapshot/"data/scenarios/index.json")["scenarios"] if v["id"] == "japan_1400")
    for i, entry in enumerate(index["scenarios"]):
        if entry["id"] == "japan_1400":
            index["scenarios"][i] = old_entry
            old_entry["name"] = "East Asia 1400 - 7,889 land provinces"
    (ROOT/"data/scenarios/index.json").write_text(json.dumps(index, separators=(",", ":"))+"\n", encoding="utf-8")
    campaign = ROOT/"data/scenarios/japan_1400/campaign_frontier.json"
    world = read(campaign)
    world["province_setup_revision"] = 272
    world["restored_from_checkpoint"] = "before_v264"
    campaign.write_text(json.dumps(world, separators=(",", ":"), ensure_ascii=False)+"\n", encoding="utf-8")
    draw_china(ROOT, "after")
    manifest = {"checkpoint": str(snapshot), "archive": str(archive),
                "restored_files": {str(p.as_posix()): digest(snapshot/p) for p in paths},
                "retired_paths": RETIRED, "metadata_only_exception": str(campaign.relative_to(ROOT).as_posix()),
                "locations": len(world["provinces"]), "new_campaign_required": True,
                "checkpoint_campaign_canonical_sha256": hashlib.sha256(json.dumps(read(snapshot/"data/scenarios/japan_1400/campaign_frontier.json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest(),
                "preserved_other_scenarios": [e for e in index["scenarios"] if e["id"] != "japan_1400"]}
    (REPORT/"restore_manifest.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
    print("Restored locations:", len(world["provinces"]), "archive:", archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    restore(args.snapshot, args.archive, args.apply)

"""Bake per-construction visibility deltas for Japan's retained scenery batches.

Run after prepare_japan_trees.py, prepare_japan_countryside.py and the irrigation
survey. --check compares the shipped index and rechecks permanent obstructions.
The game only toggles the listed instances on completion or demolition.
"""
from collections import Counter
import argparse
import json
from pathlib import Path
import struct

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon


DATA = Path(__file__).resolve().parents[1] / "data/scenarios/japan_1400"
OUT = DATA / "irrigation_clearance.json"
# Additional edge clearance between the rendered objects, in map coordinates.
GAP = .075
CORNERS = np.array([[-.5, -.5], [.5, -.5], [.5, .5], [-.5, .5]])


def stages(plan):
    """Match the visible banks and structures in map/japan_dam_site.gd."""
    dam = np.asarray(plan["dam"], dtype=float)
    flow = np.asarray(plan["flow"], dtype=float)
    center = dam.mean(axis=0)
    # The downstream shadow projects .52, the buttresses .38 upstream.
    crest = Polygon([dam[0]-.38*flow, dam[1]-.38*flow,
                     dam[1]+.52*flow, dam[0]+.52*flow])
    spillway = LineString([center, center+.83*flow]).buffer(.35)
    pool = Polygon(plan["pool"]).buffer(.20)
    yield shapely.union_all([pool, crest, spillway])
    for i, field in enumerate(plan["fields"]):
        plot = Polygon(field["plot"]).buffer(.08)
        # The first branch includes the small intake posts.
        canal = LineString(field["canal"]).buffer(.175 if i == 0 else .103)
        yield plot.union(canal)


def batches():
    """Stream the exact oriented draw quads, preserving both indexing schemes."""
    cfg = json.loads((DATA / "trees.json").read_text(encoding="utf-8-sig"))
    records = np.fromfile(DATA / "trees.bin", dtype="<f4").reshape(-1, 8)
    if len(records) != cfg["count"] or cfg["record_floats"] != 8:
        raise ValueError("Unexpected tree layout")
    for start in range(0, len(records), 8192):
        chunk = records[start:start+8192]
        side = 2 * chunk[:, 2] * cfg["crown_scale"]
        c, s = np.cos(chunk[:, 3])*side, np.sin(chunk[:, 3])*side
        axes = np.stack([c, s, -s, c], axis=1).reshape(-1, 2, 2)
        yield "trees", start, chunk[:, :2], axes, None

    with (DATA / "countryside.bin").open("rb") as stream:
        version, count = struct.unpack("<II", stream.read(8))
        if version != 2:
            raise ValueError("Unknown countryside layout")
        for _ in range(count):
            kind, x, y, amount = struct.unpack("<IIII", stream.read(16))
            rows = np.frombuffer(stream.read(64 * amount), "<f4").reshape(amount, 16)
            axes = rows[:, [0, 4, 1, 5]].reshape(-1, 2, 2)
            if kind == 0:
                # The rice_plot vertex shader widens each side of a decorative
                # crop by .325 beyond the stored transform for its mossy edge.
                axes *= 1 + .65 / rows[:, 14:16, None]
            elif kind not in (1, 2):
                raise ValueError("Unknown countryside object")
            tiles = rows[:, 12].astype(int) if kind == 2 else None
            yield f"{kind}:{x}:{y}", 0, rows[:, [3, 7]], axes, tiles
        if stream.read(1):
            raise ValueError("Trailing countryside records")


def bake(sites):
    keys, geometry = [], []
    for pid, row in sites.items():
        for level, footprint in enumerate(stages(row)):
            keys.append((pid, level))
            geometry.append(footprint)
    index = shapely.STRtree(geometry)
    output = {pid: [{} for _ in range(row["capacity"]+1)] for pid, row in sites.items()}
    counts = Counter()
    permanent = 0
    for kind, offset, centers, axes, tiles in batches():
        quads = shapely.polygons(centers[:, None, :] + CORNERS @ axes)
        ids, stages_ix = index.query(quads, predicate="dwithin", distance=GAP)
        # A tree can touch several adjacent fields. Store its first affected
        # level only. Another province can independently mask the same object.
        earliest = {}
        if tiles is not None:
            permanent += int(np.count_nonzero((tiles >= 8) & (tiles != 14)))
        for local, stage in zip(ids, stages_ix):
            pid, level = keys[stage]
            if tiles is not None and tiles[local] >= 8 and tiles[local] != 14:
                raise ValueError(f"{pid} level {level} hits a permanent roadside lot in {kind}")
            key = (pid, int(local)+offset)
            earliest[key] = min(earliest.get(key, level), level)
        for (pid, idx), level in sorted(earliest.items()):
            delta = output[pid][level]
            if kind == "trees":
                delta.setdefault("trees", []).append(idx)
            else:
                delta.setdefault("country", {}).setdefault(kind, []).append(idx)
            counts[kind.split(":")[0]] += 1
    print(f"{len(sites)} sites, {len(keys)} stages, {permanent} protected roadside objects.")
    print("Newly hidden instances by batch type", dict(counts))
    return {"version": 1, "sites": output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    survey = json.loads((DATA / "irrigation.json").read_text(encoding="utf-8-sig"))
    if args.check:
        from prepare_japan_irrigation import Survey, validate
        validate(Survey(), survey)
    result = bake(survey["sites"])
    payload = (json.dumps(result, separators=(",", ":"), allow_nan=False)+"\n").encode()
    if args.check:
        if OUT.read_bytes() != payload:
            raise SystemExit("Obsolete scenery index. Regenerate irrigation_clearance.json.")
    else:
        OUT.write_bytes(payload)


if __name__ == "__main__":
    main()

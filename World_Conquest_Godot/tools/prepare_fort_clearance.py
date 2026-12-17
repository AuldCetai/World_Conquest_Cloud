"""Survey decorative mainland objects displaced by a completed Japanese fort.

Run after japan_fort_sites.py. Islands carry their own vegetation indices in
the regional survey. All transform indices are stable through construction.
"""
import argparse
import json

import numpy as np
import shapely as geo
from prepare_japan_clearances import batches, CORNERS, DATA

OUT = DATA / "fort_clearance.json"


def bake():
    pads = json.loads((DATA / "fort_sites.json").read_text())
    permanent = json.loads((DATA / "shore_gaps.json").read_text())
    ids = list(pads)
    disks = []
    for p in pads.values():
        footprint = geo.Point(p["point"]).buffer(p["radius"]+.09, quad_segs=32)
        if p.get("path"):
            footprint = footprint.union(geo.LineString(p["path"]).buffer(.17))
        disks.append(footprint)
    index = geo.STRtree(disks)
    result = {}
    total = 0
    for key, start, centers, axes, _ in batches():
        if key == "trees":
            axes *= 1.17
        hidden = set()
        for slot, pct in permanent.get(key, []):
            i = slot-start
            if 0 <= i < len(axes):
                if not pct:
                    hidden.add(int(i))
                else:
                    axes[i] *= pct/100.
        quads = geo.polygons(centers[:,None,:] + CORNERS @ axes)
        rows, sites = index.query(quads, predicate="intersects")
        for i, site in zip(rows, sites):
            if i in hidden:
                continue
            delta = result.setdefault(ids[site], {})
            if key == "trees":
                target = delta.setdefault("trees", [])
            else:
                target = delta.setdefault("country", {}).setdefault(key, [])
            target.append(int(i+start))
            total += 1
    print(len(result), "of", len(ids), "fort sites need clearings,", total, "decorative objects")
    return json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = bake()
    if args.check:
        if OUT.read_text() != content:
            raise SystemExit("Fort clearance data needs a rebuild.")
    else:
        OUT.write_text(content, encoding="utf-8")

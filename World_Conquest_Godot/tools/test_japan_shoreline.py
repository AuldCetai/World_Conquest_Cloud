"""Read-only independent binary/source invariants: python tools/test_japan_shoreline.py."""
import hashlib
import json
from pathlib import Path
import struct
import unittest
import numpy as np
import shapely
from PIL import Image
from shapely.geometry import Point, Polygon
from japan_lake_water import lake_records, lake_sources
from prepare_japan_harbors import port_bounds

ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/"data/scenarios/japan_1400"


class Shoreline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta=json.loads((SCENARIO/"shoreline.json").read_text())
        cls.body=(SCENARIO/"shoreline_mesh.bin").read_bytes()
        cls.magic,cls.version,cls.nv,cls.ni=struct.unpack_from("<4sIII",cls.body)
        cls.vertices=np.frombuffer(cls.body,dtype="<f4",count=cls.nv*8,offset=16).reshape((-1,8))
        cls.indices=np.frombuffer(cls.body,dtype="<u4",count=cls.ni,offset=16+cls.nv*32)

    def test_exact_frozen_gameplay_geometry(self):
        expected={"polygons.json":"602a3013297b517d89a0df4ef21bd23c38c504cda4b1d3a69775fc70f6888787",
                  "render_triangles.json":"83e6527626a17b720a35f75906a82b91ed2e9a674075e19336c90a4eb0448c87"}
        for name,digest in expected.items():
            self.assertEqual(hashlib.sha256((SCENARIO/name).read_bytes()).hexdigest(),digest)
        self.assertFalse(self.meta["gameplay_geometry_modified"])

    def test_binary_integrity(self):
        self.assertEqual((self.magic,self.version),(b"WCSH",1))
        self.assertEqual(len(self.body),16+self.nv*32+self.ni*4)
        self.assertEqual(hashlib.sha256(self.body).hexdigest(),self.meta["mesh_sha256"])
        self.assertTrue(np.isfinite(self.vertices).all())
        self.assertLess(self.indices.max(),self.nv)

    def test_triangle_and_profile_validity(self):
        triangles=self.vertices[self.indices.reshape((-1,3)),:2].astype(float)
        first,second=triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]
        area=(first[:,0]*second[:,1]-first[:,1]*second[:,0])*.5
        self.assertTrue((area>1e-8).all(),f"folded or zero-area shore triangles: {int((area<=1e-8).sum())}")
        self.assertTrue(((self.vertices[:,4:8]>=0)&(self.vertices[:,4:8]<=1)).all())

    def test_both_water_types_and_bounded_decoration(self):
        self.assertEqual(sum(r["kind"]=="sea" for r in self.meta["rings"]),67)
        lakes=lake_records(SCENARIO)
        expected_rings=sum(1+len(lake["geometry"].interiors) for lake in lakes)
        self.assertEqual(sum(r["kind"]=="lake" for r in self.meta["rings"]),expected_rings)
        self.assertLessEqual(self.meta["max_decorative_rounding"],2.100001)
        self.assertLessEqual(self.meta["visual_waterline_jitter_limit"],.08)
        self.assertGreater(self.meta["opposite_bank_width_limits"],0)
        self.assertLess(len(self.body),3*1024*1024)

    def test_smooth_sea_and_usable_ports(self):
        # Reconstruct the visual waterline directly from the float32 pairs,
        # not from a copy of the bake algorithm or its summary statistics.
        def read(name):
            path = SCENARIO / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),self.meta["source_sha256"][name])
            return json.loads(path.read_text(encoding="utf-8-sig"))
        islands = []
        first = 0
        for ring in self.meta["rings"]:
            end = first + 2*ring["points"]
            pair = self.vertices[first:end].reshape(-1,2,8).astype(float)
            self.assertTrue(np.array_equal(self.vertices[first:first+2],self.vertices[end:end+2]))
            first = end + 2
            if ring["kind"] != "sea":
                self.assertLessEqual(ring["rounding"],.220001)
                continue
            a,b = pair[:,0],pair[:,1]
            line = (b[:,:2]*a[:,2:3]-a[:,:2]*b[:,2:3])/(a[:,2:3]-b[:,2:3])
            leg = line-np.roll(line,1,axis=0)
            leg /= np.linalg.norm(leg,axis=1)[:,None]
            cosine = np.sum(leg*np.roll(leg,1,axis=0),axis=1)
            self.assertGreater(float(cosine.min()),np.cos(np.deg2rad(30)))
            islands.append(Polygon(line))
        self.assertEqual(first,self.nv)
        land = shapely.MultiPolygon(islands)
        self.assertTrue(land.is_valid)
        shapely.prepare(land)
        roads = read("roads.json")["edges"]
        ports = read("harbors.json")["harbors"]
        self.assertEqual(len(ports),283)
        self.assertTrue(shapely.covers(land,[shapely.LineString(r["points"]) for r in roads]).all())
        for port in ports:
            self.assertTrue(land.covers(shapely.LineString(port["connector"])),port["province"])
            wet,yard = port_bounds(port)
            self.assertTrue(land.disjoint(wet),port["province"])
            self.assertTrue(land.covers(yard),port["province"])
        # All existing sea outlets reach the shore within their channel width.
        for river in read("rivers.json")["rivers"]:
            if river["mouth"] == "coast":
                self.assertLess(land.boundary.distance(Point(river["points"][-1])),river["width_map_units"]*.5)

    def test_historical_lakes_and_islands_match_bed_and_water_mask(self):
        lakes=lake_records(SCENARIO)
        self.assertEqual({r["id"] for r in lakes},{"biwa","toya","towada","inawashiro","chuzenji"})
        for path in lake_sources(SCENARIO):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),self.meta["source_sha256"][path.name])
        triangles=json.loads((SCENARIO/"lake_beds.json").read_text())["triangles"]
        bed=shapely.union_all([Polygon(triangles[i:i+3]) for i in range(0,len(triangles),3)])
        water=shapely.union_all([r["geometry"] for r in lakes])
        self.assertLess(bed.symmetric_difference(water).area,.01)
        image=Image.open(ROOT/"Assets/terrain/japan_1400_land_coverage.png")
        def land_value(point):
            return image.getpixel((int(point.x*image.width/3000),int(point.y*image.height/2400)))
        for lake in lakes:
            geom=lake["geometry"]
            self.assertTrue(geom.is_valid,lake["id"])
            self.assertLess(geom.exterior.distance(Point(lake["outlet"])),1e-8)
            self.assertLessEqual(land_value(geom.representative_point()),16,lake["id"])
        toya=next(r["geometry"] for r in lakes if r["id"]=="toya")
        island=max((Polygon(h) for h in toya.interiors),key=lambda p:p.area)
        self.assertGreaterEqual(land_value(island.representative_point()),240)

    def test_static_shader_and_no_runtime_generation(self):
        shader=(ROOT/"map/japan_shoreline.gdshader").read_text()
        runtime=(ROOT/"map/japan_shoreline.gd").read_text()
        self.assertNotIn("TIME",shader)
        self.assertNotIn("func _process",runtime)
        self.assertNotIn("func _physics_process",runtime)


if __name__=="__main__":unittest.main(verbosity=2)

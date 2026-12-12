"""Read-only independent binary/source invariants: python tools/test_japan_shoreline.py."""
import hashlib
import json
from pathlib import Path
import struct
import unittest
import numpy as np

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
        area=np.abs(first[:,0]*second[:,1]-first[:,1]*second[:,0])*.5
        self.assertTrue((area>1e-8).all(),f"zero-area cached triangles: {int((area<=1e-8).sum())}")
        self.assertTrue(((self.vertices[:,4:8]>=0)&(self.vertices[:,4:8]<=1)).all())

    def test_both_water_types_and_bounded_decoration(self):
        self.assertEqual(sum(r["kind"]=="sea" for r in self.meta["rings"]),67)
        self.assertEqual(sum(r["kind"]=="lake" for r in self.meta["rings"]),1)
        self.assertLessEqual(self.meta["max_decorative_rounding"],.220001)
        self.assertLessEqual(self.meta["visual_waterline_jitter_limit"],.08)
        self.assertGreater(self.meta["opposite_bank_width_limits"],0)
        self.assertLess(len(self.body),3*1024*1024)

    def test_static_shader_and_no_runtime_generation(self):
        shader=(ROOT/"map/japan_shoreline.gdshader").read_text()
        runtime=(ROOT/"map/japan_shoreline.gd").read_text()
        self.assertNotIn("TIME",shader)
        self.assertNotIn("func _process",runtime)
        self.assertNotIn("func _physics_process",runtime)


if __name__=="__main__":unittest.main(verbosity=2)

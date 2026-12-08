"""Phase accounting must not trigger extra rasterization or uploads."""
import unittest
from unittest.mock import patch
from core.fog_chunks import FogChunks
from test_province_refresh import FakeCanvas

class FogDiagnosticTests(unittest.TestCase):
    def test_bitmap_timer_covers_cached_decode_and_failure(self):
        layer=FogChunks(size=16)
        g={'A':[[(0,0),(8,0),(0,8)]]};layer.prepare_geometry(g)
        sig=(id(g),1,(0,0),(('A','fog'),))
        with patch('core.fog_chunks.perf_counter',side_effect=[1.,1.002,2.,2.003]):
            first=layer._bitmap(sig,sig[3],1,(0,0))
            second=layer._bitmap(sig,sig[3],1,(0,0))
        self.assertEqual(first.tobytes(),second.tobytes())
        self.assertAlmostEqual(layer.bitmap_ms,5.)
        self.assertEqual(layer.bitmap_calls,2);self.assertEqual(layer.bitmap_hits,1)
        with patch.object(layer,'_build_bitmap',side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError):layer._bitmap(sig,sig[3],1,(0,0))
        self.assertEqual(layer.bitmap_calls,3)

    def test_unchanged_frame_and_pan_do_not_prepare_or_upload(self):
        layer=FogChunks(size=16);canvas=FakeCanvas()
        g={'A':[[(0,0),(8,0),(0,8)]]}
        args=(canvas,g,{'A'},set(),1)
        layer.refresh(*args,(0,0),photo_factory=lambda im:im.copy())
        before=layer.diagnostics();before['uploads']=-1
        self.assertNotEqual(before,layer.diagnostics()) # independent snapshot
        before=layer.diagnostics()
        layer.refresh(*args,(0,0),photo_factory=lambda im:im.copy())
        self.assertEqual(before,layer.diagnostics())
        layer.refresh(*args,(10,5),photo_factory=lambda im:im.copy())
        after=layer.diagnostics()
        for key in after:
            if key!='canvas_ms':self.assertEqual(before[key],after[key],key)
        self.assertGreaterEqual(after['canvas_ms'],before['canvas_ms'])
        self.assertEqual(canvas.coords(next(iter(layer.entries.values()))[1]),(10,5))

    def test_optional_stage_profiling_preserves_pixels_and_accounts_cold_and_hot_paths(self):
        geometry={'ocean':[[(0,0),(1600,0),(1590,1200),(0,1200)]]}
        layer=FogChunks(size=32);layer.profile_stages=True;layer.prepare_geometry(geometry)
        sig=(id(geometry),1.5,(1,1),(('ocean','unknown'),))
        actual=layer._bitmap(sig,sig[3],1.5,(1,1))
        reference=FogChunks(size=32);reference.prepare_geometry(geometry)
        self.assertEqual(actual.tobytes(),reference._bitmap(sig,sig[3],1.5,(1,1)).tobytes())
        for key in ('mask_ms','raster_ms','alpha_ms','composite_ms','compression_ms'):
            self.assertGreater(layer.diagnostics()[key],0,key)
        self.assertGreaterEqual(layer.diagnostics()['mask_ms'],layer.diagnostics()['raster_ms'])
        self.assertTrue(all(value==0 for value in reference.stage_ms.values()))
        before=layer.stage_ms.copy();layer._bitmap(sig,sig[3],1.5,(1,1))
        self.assertGreater(layer.stage_ms['decode_ms'],before['decode_ms'])
        for key in before:
            if key!='decode_ms':self.assertEqual(layer.stage_ms[key],before[key],key)

    def test_small_supersampled_mask_stage_times_match_independent_reference(self):
        from core.geometry_display import polygon_alpha
        geometry=[[(0,0),(87.3,3.7),(2.3,75.8)]];bounds=(0,0,90,79)
        stage=dict(raster_ms=0.,resample_ms=0.)
        actual=polygon_alpha(geometry,bounds,3.75,timings=stage)
        self.assertEqual(actual.tobytes(),polygon_alpha(geometry,bounds,3.75).tobytes())
        self.assertGreater(stage['raster_ms'],0);self.assertGreater(stage['resample_ms'],0)

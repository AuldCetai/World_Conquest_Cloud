"""Independent PIL maximum and scalar references, including edge replication."""
import random,unittest
from PIL import Image,ImageFilter
from core.fog_alpha import dilate3

class FogAlphaTests(unittest.TestCase):
    def test_random_and_degenerate_sizes_equal_pil_without_mutating_input(self):
        randomizer=random.Random(139)
        for size in [(1,1),(1,19),(23,1),(2,2),(17,31),(514,514)]:
            data=bytes(randomizer.randrange(256) for _ in range(size[0]*size[1]))
            alpha=Image.frombytes('L',size,data)
            actual=dilate3(alpha)
            self.assertEqual(actual.tobytes(),alpha.filter(ImageFilter.MaxFilter(3)).tobytes(),size)
            self.assertEqual(alpha.tobytes(),data)

    def test_edges_cannot_wrap_or_leak_to_opposite_side(self):
        alpha=Image.new('L',(13,11));alpha.putpixel((0,0),255);alpha.putpixel((12,10),127)
        actual=dilate3(alpha)
        for y in range(11):
            for x in range(13):
                expected=max(alpha.getpixel((min(12,max(0,x+dx)),min(10,max(0,y+dy)))) for dx in (-1,0,1) for dy in (-1,0,1))
                self.assertEqual(actual.getpixel((x,y)),expected,(x,y))

    def test_uniform_and_thin_island_alphas_equal_pil(self):
        for value in (0,1,128,254,255):
            alpha=Image.new('L',(34,34),value)
            self.assertEqual(dilate3(alpha).tobytes(),alpha.filter(ImageFilter.MaxFilter(3)).tobytes())
        alpha=Image.new('L',(514,514));alpha.putpixel((256,256),231)
        self.assertEqual(dilate3(alpha).tobytes(),alpha.filter(ImageFilter.MaxFilter(3)).tobytes())

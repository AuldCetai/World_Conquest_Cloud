"""Independent border topology, chunk pixels and label collision contracts."""
import unittest
from PIL import Image,ImageChops
from core.geometry_display import GeometryBorderSource,land_outline_segments
from core.country_borders import shared_land_segments
from core.map_labels import label_style,layout_labels


class BorderHierarchyTests(unittest.TestCase):
    def fixture(self):
        geometry={'A':[[(5,5),(40,5),(40,40)],[(5,5),(40,40),(5,40)]],
                  'B':[[(40,5),(70,5),(70,40),(40,40),(40,20)]],
                  'Sea':[[(70,5),(95,5),(95,40),(70,40)]]}
        territories={'A':(20,20,'land'),'B':(55,20,'land'),'Sea':(80,20,'Sea Zone')}
        return geometry,territories
    def test_decomposition_diagonal_is_not_an_outline(self):
        g,t=self.fixture();edges=land_outline_segments(g,t)
        self.assertNotIn(((5.,5.),(40.,40.)),edges)
        self.assertFalse(any('Sea' in names for names in edges.values()))
    def test_split_shared_edge_is_provincial_not_coast(self):
        g,t=self.fixture();edges=land_outline_segments(g,t)
        self.assertEqual(edges[((40.,5.),(40.,20.))],('A','B'))
        self.assertEqual(edges[((40.,20.),(40.,40.))],('A','B'))
        self.assertEqual(len(shared_land_segments(g,t)),2)
    def test_unknown_neighbour_does_not_turn_land_border_into_coast(self):
        g,t=self.fixture();source=GeometryBorderSource(g,t,(100,50));filtered=source.filtered({'A'})
        self.assertIs(source.segments,filtered.segments)
        self.assertEqual(set(filtered.index.bounds),{'A'})
        self.assertEqual(filtered.segments[((40.,5.),(40.,20.))],('A','B'))
    def test_adjacent_chunks_equal_independent_monolithic_samples(self):
        g,t=self.fixture();source=GeometryBorderSource(g,t,(100,50))
        for zoom in (1.5,3.,4.5):
            w,h=round(100*zoom),round(50*zoom)
            expected=source.sample_chunk(zoom,(0,0,w,h),(100,50))
            actual=Image.new('RGBA',(w,h))
            for y in range(0,h,37):
                for x in range(0,w,41):
                    box=(x,y,min(w,x+41),min(h,y+37))
                    actual.paste(source.sample_chunk(zoom,box,(100,50)),(x,y))
            self.assertTrue(all(extrema==(0,0) for extrema in ImageChops.difference(expected,actual).getextrema()),zoom)
    def test_no_display_operation_changes_authoritative_geometry(self):
        import copy
        g,t=self.fixture();before=copy.deepcopy(g)
        GeometryBorderSource(g,t,(100,50)).sample_chunk(3,(0,0,300,150),(100,50))
        self.assertEqual(g,before)


class LabelHierarchyTests(unittest.TestCase):
    def measure(self,text,size):return len(text)*size,size+3
    def candidates(self):
        return [(1,'province:z','Settlement',100,100,9),
                (0,'capital:a','Capital',100,100,11),
                (1,'province:b','Another settlement',101,101,9),
                (0,'capital:b','Other capital',170,105,11)]
    def test_capitals_get_first_choice(self):
        labels=layout_labels(self.candidates(),self.measure)
        self.assertIn('capital:a',labels)
        self.assertEqual(labels['capital:a'][1],(109,79))
    def test_layout_does_not_depend_on_candidate_iteration_order(self):
        self.assertEqual(layout_labels(self.candidates(),self.measure),layout_labels(list(reversed(self.candidates())),self.measure))
    def test_padded_label_boxes_never_overlap(self):
        from itertools import combinations
        labels=layout_labels(self.candidates()*1,self.measure)
        for a,b in combinations([row[3] for row in labels.values()],2):
            self.assertFalse(a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1])
    def test_settlements_reveal_later_than_capitals_at_supported_zooms(self):
        for detail in ('Low','Standard','High'):
            self.assertFalse(label_style(1.5,detail)[2]);self.assertTrue(label_style(4.5,detail)[2])
            self.assertGreaterEqual(label_style(1.5,detail)[0],7)
            self.assertGreaterEqual(label_style(4.5,detail)[0],label_style(1.5,detail)[0])
    def test_crowded_labels_are_culled(self):
        labels=layout_labels([(0,str(i),'Long country name',0,0,11) for i in range(20)],self.measure)
        self.assertLess(len(labels),20)


if __name__=='__main__':unittest.main()

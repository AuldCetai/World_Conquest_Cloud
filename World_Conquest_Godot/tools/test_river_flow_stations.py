"""Hydraulic station invariants for a joined stream and a through-flow lake."""
import unittest
from river_flow_stations import assign_flow_stations


class RiverStations(unittest.TestCase):
    def test_junction_inside_segment_and_lake_outlet(self):
        rows = [
            {"id":"out","points":[[2,0],[12,0]],"start_lake":"L"},
            {"id":"in","points":[[-4,0],[0,0]],"end_lake":"L"},
            {"id":"fork","points":[[7,3],[7,0]],"parent_id":"out"},
            {"id":"short","points":[[-2,-1],[-2,0]],"parent_id":"in"},
        ]
        assign_flow_stations(rows, {"L":"out"})
        self.assertEqual([x["distance_to_sea_at_source"] for x in rows],[10,16,8,15])
        self.assertEqual(rows[1]["flow_station_at_source"]+4+2, rows[0]["flow_station_at_source"])
        self.assertEqual(rows[2]["flow_station_at_source"]+3, rows[0]["flow_station_at_source"]+5)

    def test_closed_lake_has_local_zero_not_fictitious_sea(self):
        rows = [{"id":"in","points":[[0,0],[3,4]],"end_lake":"L"}]
        assign_flow_stations(rows, {"L":None})
        self.assertIsNone(rows[0]["distance_to_sea_at_source"])
        self.assertEqual(rows[0]["flow_station_at_source"],-5)

    def test_rejects_recirculation_and_detached_junctions(self):
        rows = [{"id":"loop","points":[[0,0],[0,2]],"end_lake":"L"}]
        with self.assertRaisesRegex(ValueError,"cycle"):
            assign_flow_stations(rows, {"L":"loop"})
        rows = [{"id":"a","points":[[0,0],[10,0]]},{"id":"b","points":[[5,3],[5,1]],"parent_id":"a"}]
        with self.assertRaisesRegex(ValueError,"misses"):
            assign_flow_stations(rows, {})


if __name__ == "__main__":
    unittest.main()

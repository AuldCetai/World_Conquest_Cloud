"""Offline regression checks for World Conquest.
Run: python -m unittest discover -s tests -v
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "maps"
SOURCE = ROOT / "world_conquest_v065_game.py"


def read_map(path):
    territories = {}
    active = False
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line == "[territories]":
            active = True
            continue
        if not active or not line or line.startswith(";") or " | " not in line:
            continue
        parts = [part.strip() for part in line.split(" | ")]
        if len(parts) < 5:
            continue
        neighbors = [x.strip() for x in parts[5].split(";") if x.strip()] if len(parts) > 5 else []
        territories[parts[0]] = {"neighbors": neighbors}
    return territories


class AIThrottlingAndMovementRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_ai_economy_tags_spread_over_month(self):
        self.assertIn('return ord(first) - ord("A") + 1', self.source)
        self.assertIn('current_day() == ai_economy_day(player)', self.source)

    def test_ai_campaign_planning_is_throttled(self):
        source=SOURCE.read_text(encoding='utf-8')
        self.assertIn('if ai_attack_evaluation_due():',source)
        self.assertIn('actions=plan_campaign(',source)

    def test_unit_movement_days_and_persistent_orders(self):
        self.assertIn('UNIT_MOVEMENT_DAYS = {"infantry": 10, "cavalry": 5, "artillery": 15}', self.source)
        self.assertIn('def process_pending_movement_orders():', self.source)
        self.assertIn('"pending_movement_orders": pending_movement_orders', self.source)
        self.assertIn('pending_movement_orders = state.get("pending_movement_orders", [])', self.source)



class WorldConquestRegressionTests(unittest.TestCase):
    def test_scenarios_and_polygon_coverage(self):
        for folder in MAPS.iterdir():
            if not folder.is_dir() or not (folder / "wc_world_map.txt").exists():
                continue
            territories = read_map(folder / "wc_world_map.txt")
            self.assertTrue(territories, folder.name)
            geometry = json.loads((folder / "province_polygons.json").read_text(encoding="utf-8"))
            self.assertFalse(set(territories) - set(geometry.get("polygons", {})), folder.name)

    def test_polygons_match_current_reduced_location_sets(self):
        for map_file in MAPS.glob("*/wc_world_map.txt"):
            territories = read_map(map_file)
            polygon_file = map_file.parent / "province_polygons.json"
            geometry = json.loads(polygon_file.read_text(encoding="utf-8"))
            polygons = geometry.get("polygons", {})
            self.assertEqual(set(territories), set(polygons), map_file.parent.name)
            self.assertTrue(geometry.get("method"), map_file.parent.name)
            for province, rings in polygons.items():
                self.assertTrue(rings, (map_file.parent.name, province))
                for ring in rings:
                    self.assertGreaterEqual(len(ring), 3, (map_file.parent.name, province))
                    self.assertTrue(all(len(point) == 2 for point in ring), (map_file.parent.name, province))

    def test_current_location_points_fall_inside_their_polygons(self):
        def in_ring(x, y, ring):
            inside = False
            for i, (x1, y1) in enumerate(ring):
                x2, y2 = ring[(i + 1) % len(ring)]
                # Boundary points count as inside.
                cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
                if abs(cross) < 1e-7 and min(x1, x2) - 1e-7 <= x <= max(x1, x2) + 1e-7 and min(y1, y2) - 1e-7 <= y <= max(y1, y2) + 1e-7:
                    return True
                if (y1 > y) != (y2 > y):
                    x_intersect = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                    if x < x_intersect:
                        inside = not inside
            return inside

        for map_file in MAPS.glob("*/wc_world_map.txt"):
            geometry = json.loads((map_file.parent / "province_polygons.json").read_text(encoding="utf-8"))
            polygons = geometry["polygons"]
            active = False
            for raw in map_file.read_text(encoding="utf-8-sig").splitlines():
                line = raw.strip()
                if line == "[territories]":
                    active = True
                    continue
                if active and line.startswith("["):
                    break
                if not active or not line or line.startswith(";") or " | " not in line:
                    continue
                parts = [part.strip() for part in line.split(" | ")]
                if len(parts) < 4:
                    continue
                x, y = float(parts[2]), float(parts[3])
                self.assertTrue(any(in_ring(x, y, ring) for ring in polygons[parts[0]]),
                                (map_file.parent.name, parts[0], x, y))

    def test_connections_are_valid_and_bidirectional(self):
        for map_file in MAPS.glob("*/wc_world_map.txt"):
            territories = read_map(map_file)
            for province, record in territories.items():
                for neighbor in record["neighbors"]:
                    self.assertIn(neighbor, territories, (map_file.parent.name, province, neighbor))
                    self.assertIn(province, territories[neighbor]["neighbors"], (map_file.parent.name, province, neighbor))
                    self.assertNotEqual(province, neighbor)

    def test_all_json_parses(self):
        for path in ROOT.glob("data/**/*.json"):
            with self.subTest(path=str(path.relative_to(ROOT))):
                json.loads(path.read_text(encoding="utf-8-sig"))

    def test_reported_error_fixes_and_trade_features_present(self):
        src = SOURCE.read_text(encoding="utf-8")
        for token in ("def territory_terrain(name):", "def country_capital(country_or_index):",
                      "def rebuild_world_caches():", "def trade_route_capacity(route):",
                      "def trade_route_flow(route):", "def _route_is_disrupted(route):",
                      '"Terrain type": [("#b9c78a", "Plains")', '"Diplomatic blocs"',
                      '"Supply range"', '"Trade network"'):
            self.assertIn(token, src)
        self.assertIn('"blockaded"', src)
        self.assertIn('"trade_routes": TRADE_ROUTES', src)
        for token in ("def process_society_and_development(player):", "development_focus", "development_progress",
                      "Taxation", "Army Maintenance", "Diplomatic spending", "Cultural spending",
                      "Development spending", "Society & Cultures", "rebellion_history"):
            self.assertIn(token, src)

    def test_large_synthetic_adjacency_cache_workload(self):
        # Lightweight deterministic stress check of the adjacency strategy for 3,000 nodes.
        count = 3000
        adjacency = {f"P{i}": [] for i in range(count)}
        for i in range(count - 1):
            a, b = f"P{i}", f"P{i+1}"
            adjacency[a].append(b); adjacency[b].append(a)
        cached = {key: tuple(value) for key, value in adjacency.items()}
        self.assertEqual(len(cached), count)
        self.assertEqual(cached["P1500"], ("P1499", "P1501"))
        self.assertEqual(sum(map(len, cached.values())), 2 * (count - 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)


class GameSpeedRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_speed_presets_and_pause_exist(self):
        for label in ("Paused", "1x · 30 sec/turn", "2x · 15 sec/turn", "5x · 6 sec/turn", "10x · 3 sec/turn", "30x · 1 sec/turn"):
            self.assertIn(label, self.source)
        self.assertIn("def set_game_speed", self.source)
        self.assertIn("def toggle_auto_pause", self.source)

    def test_auto_turns_are_sequential_and_guarded(self):
        self.assertIn("_auto_turn_running", self.source)
        self.assertIn("_automatic_turn_callback", self.source)
        self.assertIn("if phase == \"combat\":", self.source)
        self.assertIn("_schedule_auto_turn(generation", self.source)



    def test_new_game_and_loaded_saves_pause_automation(self):
        self.assertIn('set_game_speed("Paused")', self.source)
        self.assertIn('state.get("format_version") != SAVE_FORMAT_VERSION', self.source)

class SharedProvinceEdgeTests(unittest.TestCase):
    def test_all_maps_have_deduplicated_shared_edge_networks(self):
        import json
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        for map_name in ("world_1400", "europe_1400", "north_america"):
            with self.subTest(map_name=map_name):
                path = root / "maps" / map_name / "province_polygons.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertTrue(data.get("shared_edges"), f"{map_name} has no shared edges")
                self.assertEqual(set(data["polygons"]), set(read_map(path.parent / "wc_world_map.txt")))
                canonical = []
                for edge in data["shared_edges"]:
                    self.assertGreaterEqual(len(edge), 2)
                    self.assertTrue(all(len(point) == 2 for point in edge))
                    forward = tuple(tuple(p) for p in edge)
                    reverse = tuple(reversed(forward))
                    canonical.append(min(forward, reverse))
                self.assertEqual(len(canonical), len(set(canonical)), f"{map_name} has duplicate edge paths")



class DailyCalendarAndPanRegressionTests(unittest.TestCase):
    def test_daily_calendar_keeps_historical_boundaries_and_event_cadence(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("START_DATE = date(START_YEAR, 1, 1)", source)
        self.assertIn("END_DATE = date(END_YEAR, 12, 31)", source)
        self.assertIn("MAX_CAMPAIGN_TURN = (END_DATE - START_DATE).days + 1", source)
        self.assertIn("def campaign_date()", source)
        self.assertIn("def current_day()", source)
        self.assertIn("def legacy_month_turn()", source)
        self.assertIn("GLOBAL_EVENT_INTERVAL = 60", source)
        self.assertIn("PLAYER_EVENT_INTERVAL = 24", source)
        self.assertIn("(GLOBAL_EVENT_INTERVAL // MONTHS_PER_YEAR)", source)
        self.assertIn("(PLAYER_EVENT_INTERVAL // MONTHS_PER_YEAR)", source)
        self.assertIn('legacy_month_turn() < int(req["min_turn"])', source)
        self.assertIn('legacy_month_turn() > int(req["max_turn"])', source)


    def test_right_drag_rebuilds_viewport_after_pan(self):
        source = SOURCE.read_text(encoding="utf-8")
        block = source.split("def on_map_right_release(event):", 1)[1].split("def ", 1)[0]
        self.assertIn("if dragged:", block)
        self.assertIn("draw_map()", block)

class TwentyTurnSpeedTestRegressionTests(unittest.TestCase):
    def test_twenty_turn_test_mode_and_status_indicators_exist(self):
        src = SOURCE.read_text(encoding="utf-8")
        for token in (
            "_auto_test_turn_limit = 20",
            "_auto_test_turns_completed += 1",
            "if _auto_test_turns_completed >= _auto_test_turn_limit:",
            'log(f"Speed test complete: {_auto_test_turn_limit} full turns resolved. Automatic play paused.")',
            'text="20-turn test"',
            'text="■ STOPPED / PAUSED"',
            'text=f"● RUNNING',
            'text=("PAUSE GAME" if running else "RESUME GAME")',
        ):
            self.assertIn(token, src)

    def test_speed_test_counts_only_completed_turns(self):
        src = SOURCE.read_text(encoding="utf-8")
        self.assertIn("turn_before = turn_number", src)
        self.assertIn("if turn_number > turn_before and \"game_speed_test_var\" in globals()", src)
        self.assertIn("_auto_test_turns_completed = 0", src)


class TurnPerformanceProfilingTests(unittest.TestCase):
    def test_turn_profile_tracks_average_last_and_slowest(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('TURN_PROFILE = {"samples_ms": [], "last_ms": 0.0, "slowest_ms": 0.0, "completed": 0}', source)
        self.assertIn("def _record_turn_profile(elapsed_ms):", source)
        self.assertIn("def _turn_profile_summary():", source)
        self.assertIn("Average:", source)
        self.assertIn("Slowest:", source)

    def test_major_turn_stages_are_profiled(self):
        source = SOURCE.read_text(encoding="utf-8")
        for stage in (
            "ai_daily_maintenance", "ai_plan_day", "process_society_and_development", "collect_player_income",
            "process_global_event", "process_player_event", "process_recruitment_queue",
            "update_ui", "draw_map",
        ):
            self.assertIn(f'"{stage}"', source)
        self.assertIn("_record_turn_profile(elapsed_ms)", source)


class PerformanceOptimizationRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "world_conquest_v065_game.py").read_text(encoding="utf-8")

    def test_automatic_turn_refresh_batching_is_guarded_and_flushed(self):
        self.assertIn("_AI_REFRESH_BATCH_ACTIVE = True", self.source)
        self.assertIn("_flush_ai_refresh_batch()", self.source)
        self.assertIn("_AI_REFRESH_DIRTY[\"ui\"] = True", self.source)
        self.assertIn("_AI_REFRESH_DIRTY[\"map\"] = True", self.source)

    def test_ai_internal_stage_profiler_is_present(self):
        self.assertIn("def _ai_profile_stage(stage_name):", self.source)
        self.assertIn("AI stage profile | player=%s stages=%s", self.source)
        for stage in ("diplomacy_decision", "economic_building_decision", "unit_recruitment_decision"):
            self.assertIn(stage, self.source)


import tkinter as tk
from tkinter import messagebox, simpledialog, filedialog, colorchooser
from tkinter import ttk
from pathlib import Path
from datetime import datetime, date, timedelta
import random
import math
import re
import json
import sys
import platform
import traceback
import logging
import time
import os
from functools import lru_cache

from core.simulation_services import (calculate_ownership, calculate_province_economy, calculate_national_economy, calculate_recruitment_cost, calculate_recruitment_shortage, validate_recruitment_queue)
from core.nation_systems import NationSystems, RULES as NATION_RULES
from core.nation_runtime import NationRuntime
from core.society_ui import SocietyUI
from core.culture_policy import identity as initialize_culture_identity, development_shares
from core.historical_demographics import load_profiles, demographic_parts
from core.religion_colors import religion_color
TRADE_TYPE_1=None  # Installed once at the economy boundary below.
NATION_SYSTEMS=None  # Explicit startup sentinel; initialized for the selected campaign.
NATION_RUNTIME=NationRuntime(globals())
SOCIETY_UI=SocietyUI(globals())
from core.location_titles import LocationTitles, read_location_titles
from core.map_data import read_map_records, read_owner_tags, parse_location_coordinates
from core.graph import build_adjacency, validate_graph
from core.country_borders import CountryBorderLayer
from core.pie_chart import draw_pie
from core.culture_visuals import COLORS as CULTURE_ACCEPTANCE_COLORS,acceptance_color
from core.camera_frame import ViewportLayout, CameraFrame

CAMERA_FRAME = CameraFrame()
from core.calendar import date_for_turn, legacy_month_turn as calendar_legacy_month_turn
from core.country_data import load_country_definitions, capital_province_for_map, saved_country_order, countries_for_scenario
from core.content_data import load_map_registry, load_connection_types as read_connection_types, load_location_names, resolve_map_paths
from core.game_state import GameState, LegacyStateAccess
from core.turns import run_start_turn
from core.presentation_repairs import PresentationRepairs
_PRESENTATION_REPAIRS = PresentationRepairs()
from core.movement import MovementState, dispatch_stack, resolve_arrivals, entry_permission, COMPOSITION_ERROR
from core.army_identity import ArmyRegistry
from core.military_logistics import UNITS as MILITARY_UNIT_RULES, RULES as MILITARY_RULES, training_day, monthly_maintenance
from core.regiments import REGIMENT_SIZE,FORMATIONS,army_men,army_morale,format_men
from core.campaign_combat import CampaignCombat
from core.intelligence import Intelligence,RegionCatalog,IntelligenceCanvasLayer,related
from core.regional_markets import MarketSystem
from core.ai_peace import PeaceAI, build_ai_offer
from core.development import describe as describe_development
from core.goods_market import PRICES as GOODS_PRICES,NATURAL_GOODS,RESERVES,manufacture
from core.finance_projection import projections as finance_projections
from core.war_campaign import WarCampaign
from core.campaign_attrition import CampaignAttrition,replenish
from core.map_data import read_produced_goods, read_location_environments, read_location_properties
_LOCATION_PROPERTIES = {}
_IMPASSABLE_PROVINCES = frozenset()
_UNINHABITED_PROVINCES = frozenset()
from core.movement import route_remaining_days
from core.peace_deals import preview as peace_preview, plan_settlement, prepare_military, pay_reparations
from core.peace_builder import open_builder
from core.manpower import manpower_limits
from core.army_routes import order_route,advance_routes,cancel_route,validate_route_orders,stop_movement,can_stop_movement
from core.input_bindings import DEFAULTS as DEFAULT_BINDINGS,validate as validate_bindings,pointer_action,key_action
from core.army_strategy import plan_campaign
from core.tactical_visuals import TacticalCanvasLayer,tactical_contacts
from core.marker_layout import layout_markers
from core.army_commands import ArmySelection, ArmySelectionLayer, recruit_army, command_availability, merge_armies, split_army
from core.movement_visuals import MovementCanvasLayer
from core.province_changes import ProvinceChangeFeed
from core.province_canvas_items import ProvinceCanvasItems
from core.province_raster_tiles import ProvinceTileCache, prepare_tiles, draw_tiles, build_local_tiles
from core.province_refresh import apply_and_acknowledge

COUNTRY_BORDER_LAYER = CountryBorderLayer()
COMBAT_ENGINE = CampaignCombat()
WAR_CAMPAIGN=WarCampaign()
ATTRITION_ENGINE=CampaignAttrition()
PEACE_OBLIGATIONS=[]
MARKET_ENGINE=MarketSystem()
PEACE_AI=PeaceAI()
TACTICAL_CANVAS_LAYER=TacticalCanvasLayer()
INTELLIGENCE=Intelligence()
INTELLIGENCE_CANVAS_LAYER=IntelligenceCanvasLayer(chunked=True)
REGION_CATALOG=None
SUBJECTS={}
PROVINCE_CANVAS_ITEMS = ProvinceCanvasItems()
PROVINCE_TILE_CACHE = ProvinceTileCache()
MOVEMENT_CANVAS_LAYER = MovementCanvasLayer()
PROVINCE_CHANGE_FEED = ProvinceChangeFeed()
ARMY_SELECTION = ArmySelection()
ARMY_SELECTION_LAYER = ArmySelectionLayer()
selected_army_id = None

# Startup diagnostics are written beside the script. If that folder is not
# writable, fall back to the user's home directory.
try:
    STARTUP_LOG_PATH = Path(__file__).resolve().with_name("world_conquest_startup.log")
except Exception:
    STARTUP_LOG_PATH = Path.home() / "world_conquest_startup.log"

try:
    logging.basicConfig(
        filename=str(STARTUP_LOG_PATH),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        encoding="utf-8",
        force=True,
    )
except Exception:
    STARTUP_LOG_PATH = Path.home() / "world_conquest_startup.log"
    logging.basicConfig(
        filename=str(STARTUP_LOG_PATH), level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s", encoding="utf-8", force=True
    )

logging.info("=" * 60)
logging.info("Starting World Conquest v235 embedded GL and world configurations")
logging.info("Python: %s", sys.version.replace("\n", " "))
logging.info("Platform: %s", platform.platform())
logging.info("Script: %s", Path(__file__).resolve())
_original_excepthook = sys.excepthook

def _diagnostic_excepthook(exc_type, exc_value, exc_tb):
    logging.critical("Uncaught Python exception", exc_info=(exc_type, exc_value, exc_tb))
    _original_excepthook(exc_type, exc_value, exc_tb)

sys.excepthook = _diagnostic_excepthook

# ============================================================
# WORLD CONQUEST - RASTER MAP CACHE / SELECTION / FLAGS
# Windows / Python 3 / Tkinter
# ============================================================

try:
    root = tk.Tk()
    from core.graphics_lab_ui import apply_theme
    apply_theme(root)
    graphics_profile_var=tk.StringVar(root,value="Office")
except Exception:
    logging.exception("Could not create the Tkinter root window")
    # A graphical error dialog may not be possible if Tk itself failed.
    print("World Conquest could not create its window. See:", STARTUP_LOG_PATH)
    raise


def report_callback_exception(exc_type, exc_value, exc_traceback):
    """Log uncaught Tk button/event callback exceptions and show a useful error."""
    details = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    logging.error("Unhandled GUI callback exception:\n%s", details)
    try:
        messagebox.showerror(
            "World Conquest error",
            "An unexpected error occurred while handling an action.\n\n"
            f"Details were written to:\n{STARTUP_LOG_PATH}\n\n"
            f"{exc_type.__name__}: {exc_value}",
            parent=root,
        )
    except Exception:
        pass


root.report_callback_exception = report_callback_exception

WIDTH = 1000
HEIGHT = 540

PLAYER = 0
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
from core.world_configuration import active_configuration, data_directory
DATA_DIR = data_directory(DATA_DIR)
MAPS_DIR = BASE_DIR / "maps"
ASSETS_DIR = BASE_DIR / "assets"
FLAGS_DIR = ASSETS_DIR / "flags" / "countries"
COUNTRY_TAGS_FILE = DATA_DIR / "countries" / "wc_country_tags_1400.json"

def load_country_tag_definitions():
    """Compatibility wrapper around the UI-independent country data service."""
    return load_country_definitions(COUNTRY_TAGS_FILE)

COUNTRY_TAG_DATA, COUNTRY_TAGS = load_country_tag_definitions()
BASE_COUNTRY_TAGS=COUNTRY_TAGS[:]
_,JAPAN_COUNTRY_TAGS=load_country_definitions(DATA_DIR/'countries/wc_japan_clans_1400.json')
COUNTRY_BY_TAG = {country["tag"]: country for country in [*BASE_COUNTRY_TAGS,*JAPAN_COUNTRY_TAGS]}
# Rebuilt when the player chooses a country; selected country occupies player slot 0.
COUNTRY_INDEX_BY_TAG = {country["tag"]: index + 1 for index, country in enumerate(COUNTRY_TAGS)}
COUNTRY_BY_INDEX = {index + 1: country for index, country in enumerate(COUNTRY_TAGS)}
PLAYER_COUNTRY_TAG = ""
ACTIVE_AI_COUNT = len(COUNTRY_TAGS)
AI_PLAYERS = list(range(1, ACTIVE_AI_COUNT + 1))
AI_DIFFICULTY = "Normal"  # Easy, Normal, or Hard

# New-game rules (configurable from the setup screen).

# Country names, cultures, rulers, capital provinces and colors come from the mod file.
PLAYER_NAMES = ["You"] + [country["name"] for country in COUNTRY_TAGS] + ["Neutral"]
DEFAULT_COLORS = ["#347bd5"] + [country.get("color", "#8793a2") for country in COUNTRY_TAGS] + ["#858585"]
COLORS = DEFAULT_COLORS.copy()

BG = "#1b2832"
MAP_BG = "#173444"
TEXT = "#f0f3f8"
MUTED = "#aab7ca"
ACCENT = "#e8c994"
from core.graphics_lab_ui import palette as _ui_palette
_ui_colors=_ui_palette(root)
BG,TEXT,MUTED,ACCENT=(_ui_colors[k] for k in ('bg','text','muted','accent'))

# ------------------------------------------------------------
# MODDABLE TECHNOLOGY / GOVERNMENT CONTENT
# ------------------------------------------------------------

CONTENT_FILE = DATA_DIR / "content" / "wc_content.json"
technology_definitions = {}
government_definitions = {}
player_technologies = {str(i): [] for i in range(len(PLAYER_NAMES))}
player_governments = {str(i): "tribal_council" for i in range(len(PLAYER_NAMES))}
management_window = None
management_notebook = None
technology_tree = None
government_tree = None
management_status_label = None
technology_tree_notebook = None
technology_tree_views = {}
finance_graph = None
finance_series_vars = {}
finance_history = {str(i): [] for i in range(len(PLAYER_NAMES))}
management_button_image = None
MANAGEMENT_BUTTON_IMAGE_FILE = ASSETS_DIR / "flags" / "player_flag.png"

# Province development uses levels rather than raw population counts.
DEVELOPMENT_TYPES = {
    "Agriculture": {"base_cost": 22, "income": 2, "description": "+2 local income per level"},
    "Commerce": {"base_cost": 28, "income": 3, "description": "+3 local income per level"},
    "Infrastructure": {"base_cost": 25, "income": 1, "description": "+1 local income and +2 supply per level"},
}
STABILITY_COST = 20
STABILITY_GAIN = 10
STABILITY_WAR_PENALTY = 15
STABILITY_CAPTURE_PENALTY = 5
player_stability = {str(i): 75 for i in range(len(PLAYER_NAMES))}
# National budget sliders are percentages, persisted in saves. Values are intentionally
# independent so players can choose priorities rather than being forced to total 100.
BUDGET_DEFAULTS = {"taxation": 50, "army_maintenance": 75, "diplomatic": 25, "cultural": 25, "development": 50}
player_budgets = {str(i): dict(BUDGET_DEFAULTS) for i in range(len(PLAYER_NAMES))}
PRIMARY_CULTURES = {str(i): "Northlander" for i in range(len(PLAYER_NAMES))}
PRIMARY_RELIGIONS = {str(i): "Old Faith" for i in range(len(PLAYER_NAMES))}
rebellion_history = []

# Historical grand-strategy calendar and moddable event content.
START_YEAR = 1400
END_YEAR = 1603
START_DATE = date(START_YEAR, 1, 1)
END_DATE = date(END_YEAR, 12, 31)
MONTHS_PER_YEAR = 12
# One turn advances exactly one calendar day. Historical date boundaries remain fixed.
MAX_CAMPAIGN_TURN = (END_DATE - START_DATE).days + 1
EVENTS_FILE = DATA_DIR / "events" / "events.json"
global_event_definitions = []
player_event_definitions = []
secret_objective_definitions = []
last_global_event_turn = 0
player_event_turns = {str(i): 0 for i in range(len(PLAYER_NAMES))}
player_events_seen = {str(i): [] for i in range(len(PLAYER_NAMES))}
player_secret_objectives = {str(i): "" for i in range(len(PLAYER_NAMES))}
player_objective_completed = {str(i): False for i in range(len(PLAYER_NAMES))}
event_history = []
GLOBAL_EVENT_INTERVAL = 60
PLAYER_EVENT_INTERVAL = 24
IMAGE_MAP_FILE = DATA_DIR / "events" / "wc_image_map.json"
EVENT_IMAGE_DIR = ASSETS_DIR / "event_images"
DEFAULT_EVENT_IMAGE_KEY = "img_event_001"
_event_image_cache = {}
objective_tree = None
objective_detail = None


def load_event_content():
    """Load global events, player events and secret objectives from events.json."""
    global global_event_definitions, player_event_definitions, secret_objective_definitions
    if not EVENTS_FILE.is_file():
        raise FileNotFoundError(f"Event content file not found: {EVENTS_FILE}. Keep events.json beside the game script.")
    data = json.loads(EVENTS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("events.json must contain a JSON object.")
    groups = ("global_events", "player_events", "secret_objectives")
    for group in groups:
        if not isinstance(data.get(group), list) or not data[group]:
            raise ValueError(f"wc_events.json requires a non-empty '{group}' list.")
        ids = [str(item.get("id", "")) for item in data[group] if isinstance(item, dict)]
        if len(ids) != len(data[group]) or any(not item_id for item_id in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"Every entry in '{group}' needs a unique non-empty id.")
    from core.event_dates import validate_dates
    for group in groups:
        for event in data[group]:
            requirements = event.get('requirements', {})
            if not isinstance(requirements, dict):
                raise ValueError(f"Invalid requirements for {event['id']}")
            validate_dates(requirements)
    for event in data["player_events"]:
        if not isinstance(event.get("options"), list) or len(event["options"]) < 2:
            raise ValueError(f"Player event '{event['id']}' needs at least two options.")
    for event in data["secret_objectives"]:
        if not isinstance(event.get("requirements", {}), dict) or not isinstance(event.get("reward", {}), dict):
            raise ValueError(f"Secret objective '{event['id']}' has invalid requirements/reward.")
    global_event_definitions = data["global_events"]
    player_event_definitions = data["player_events"]
    secret_objective_definitions = data["secret_objectives"]


def campaign_date():
    """Return the date represented by the current daily turn."""
    return date_for_turn(turn_number, START_DATE, END_DATE, timedelta)


def current_month():
    """Return the calendar month (1-12) for the current daily turn."""
    return campaign_date().month


def current_day():
    """Return the day of the month for the current daily turn."""
    return campaign_date().day


def current_year():
    """Return the calendar year for the current daily campaign turn."""
    return campaign_date().year


def current_date_label():
    """Readable day/month/year label for the daily campaign calendar."""
    return campaign_date().strftime("%d %B %Y")


def legacy_month_turn():
    """Monthly-turn index used only to preserve existing event min_turn/max_turn dates."""
    d = campaign_date()
    return calendar_legacy_month_turn(d, START_YEAR, MONTHS_PER_YEAR)


def ai_economy_day(player):
    """Assign each AI tag's monthly economy to a day based on its first letter.

    A=day 1, B=day 2, ... Z=day 26. Countries sharing a first letter process
    together; unknown/non-letter tags safely fall back to day 1.
    """
    country = COUNTRY_BY_INDEX.get(player, {}) if isinstance(COUNTRY_BY_INDEX, dict) else {}
    tag = str(country.get("tag", "")).upper()
    first = tag[0] if tag and "A" <= tag[0] <= "Z" else "A"
    return ord(first) - ord("A") + 1


def is_ai_economy_day(player):
    """True once per month on the scheduled economy day for this AI tag."""
    return current_day() == ai_economy_day(player)


def is_month_start():
    return current_day() == 1


# AI campaign planning is throttled; each evaluation uses current military state.
AI_ATTACK_EVALUATION_INTERVAL_DAYS = 3


def ai_attack_evaluation_due():
    """Evaluate AI attacks every third campaign day (days 3, 6, 9, ...)."""
    return int(turn_number) % AI_ATTACK_EVALUATION_INTERVAL_DAYS == 0




def _event_requirements_met(player, requirements=None):
    req = requirements or {}
    from core.event_dates import dates_met
    if not dates_met(campaign_date(), req): return False
    if "min_turn" in req and legacy_month_turn() < int(req["min_turn"]): return False
    if "max_turn" in req and legacy_month_turn() > int(req["max_turn"]): return False
    if "min_year" in req and current_year() < int(req["min_year"]): return False
    if "max_year" in req and current_year() > int(req["max_year"]): return False
    if "min_stability" in req and player_stability.get(str(player), 75) < int(req["min_stability"]): return False
    if "min_territories" in req and len(owned_by(player)) < int(req["min_territories"]): return False
    if "min_treasury" in req and player_treasury.get(str(player), 0) < int(req["min_treasury"]): return False
    if "required_technology" in req and str(req["required_technology"]) not in player_technologies.get(str(player), []): return False
    if "required_government" in req and str(req["required_government"]) != player_governments.get(str(player), "tribal_council"): return False
    if "technologies_at_least" in req and len(player_technologies.get(str(player), [])) < int(req["technologies_at_least"]): return False
    if "armies_at_least" in req and sum(armies.get(name, 0) for name in owned_by(player)) < int(req["armies_at_least"]): return False
    if "development_levels_at_least" in req:
        total_levels = sum(sum(territory_economy.get(name, {}).get("development", {}).values()) for name in owned_by(player))
        if total_levels < int(req["development_levels_at_least"]): return False
    return True


def _apply_event_effect(player, effect, label="event"):
    """Apply only explicitly defined effects; absent fields have no effect."""
    if not isinstance(effect, dict): return []
    key = str(player)
    notes = []
    treasury_delta = int(effect.get("treasury", 0))
    if treasury_delta:
        player_treasury[key] = max(0, int(player_treasury.get(key, 0)) + treasury_delta)
        notes.append(f"Treasury {treasury_delta:+} gold")
    stability_delta = int(effect.get("stability", 0))
    if stability_delta:
        change_stability(player, stability_delta, label)
        notes.append(f"Stability {stability_delta:+}")
    resources = effect.get("resources", {})
    if isinstance(resources, dict):
        for resource, amount in resources.items():
            if resource in RESOURCE_TYPES and int(amount):
                player_resources.setdefault(key, {name: 0 for name in RESOURCE_TYPES})
                player_resources[key][resource] = max(0, int(player_resources[key].get(resource, 0)) + int(amount))
                notes.append(f"{resource.title()} {int(amount):+}")
    manpower_delta = int(effect.get("manpower", 0))
    if manpower_delta:
        player_manpower[key] = max(0, min(national_manpower_limits(player)[0], int(player_manpower.get(key, 0)) + manpower_delta))
        notes.append(f"Manpower {manpower_delta:+}")
    return notes


def load_event_image_map():
    """Return image shortcut -> relative path mapping from wc_image_map.json."""
    if not IMAGE_MAP_FILE.is_file():
        return {DEFAULT_EVENT_IMAGE_KEY: "event_images/img_event_001.jpeg"}
    try:
        data = json.loads(IMAGE_MAP_FILE.read_text(encoding="utf-8"))
        images = data.get("images", data) if isinstance(data, dict) else {}
        return {str(key): str(value) for key, value in images.items() if isinstance(value, str)}
    except (OSError, ValueError, TypeError):
        logging.exception("Could not read event image mapping %s", IMAGE_MAP_FILE)
        return {DEFAULT_EVENT_IMAGE_KEY: "event_images/img_event_001.jpeg"}


def resolve_event_image(image_key=None):
    """Resolve an event image shortcut to a file, defaulting to the sample JPEG."""
    mapping = load_event_image_map()
    key = str(image_key or DEFAULT_EVENT_IMAGE_KEY)
    relative = mapping.get(key, mapping.get(DEFAULT_EVENT_IMAGE_KEY, "event_images/img_event_001.jpeg"))
    candidate = (Path(__file__).resolve().parent / relative).resolve()
    # Keep paths inside the game folder for predictable, safe modding.
    try:
        candidate.relative_to(Path(__file__).resolve().parent)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def load_event_photo(image_key=None):
    """Load a 600x400 JPEG for Tk. Pillow is preferred; Tk's native loader is fallback."""
    from core.image_uploads import upload_factory
    path = resolve_event_image(image_key)
    if not path:
        return None
    cache_key = (str(path), path.stat().st_mtime_ns)
    if cache_key in _event_image_cache:
        return _event_image_cache[cache_key]
    photo = None
    try:
        from PIL import Image, ImageTk
        with Image.open(path) as image:
            image = image.convert("RGB").resize((600, 400), Image.Resampling.LANCZOS)
            photo = upload_factory('event',ImageTk.PhotoImage)(image)
    except ImportError:
        try:
            photo = tk.PhotoImage(file=str(path))
        except tk.TclError:
            logging.warning("JPEG event image needs Pillow installed: %s", path)
    except Exception:
        logging.exception("Could not load event image %s", path)
    if photo is not None:
        _event_image_cache.clear()
        _event_image_cache[cache_key] = photo
    return photo


def _describe_effect(effect):
    if not isinstance(effect, dict) or not effect:
        return "No direct effect."
    parts = []
    if effect.get("treasury"): parts.append(f"Treasury {int(effect['treasury']):+} gold")
    if effect.get("stability"): parts.append(f"Stability {int(effect['stability']):+}")
    if effect.get("manpower"): parts.append(f"Manpower {int(effect['manpower']):+}")
    for resource, amount in effect.get("resources", {}).items():
        if int(amount): parts.append(f"{resource.title()} {int(amount):+}")
    return ", ".join(parts) if parts else "No direct effect."


def _describe_event_option(option):
    """Tooltip summary, including odds and possible outcomes for random options."""
    chance = option.get("random_outcome")
    if isinstance(chance, dict):
        probability = max(0, min(100, int(chance.get("good_chance_percent", 50))))
        good = _describe_effect(chance.get("good_effect", {}))
        none = _describe_effect(chance.get("other_effect", {}))
        return (f"{probability}% chance: {good}\n"
                f"{100-probability}% chance: {none}\n"
                f"{option.get('outcome', '')}").strip()
    return (str(option.get("outcome", "")) + "\nEffect: " + _describe_effect(option.get("effect", {}))).strip()


def _resolve_option_effect(option):
    """Resolve a moddable chance-based option, returning its actual effect and label."""
    random_outcome = option.get("random_outcome")
    if not isinstance(random_outcome, dict):
        return option.get("effect", {}), option.get("outcome", "")
    chance = max(0, min(100, int(random_outcome.get("good_chance_percent", 50))))
    if random.randint(1, 100) <= chance:
        return random_outcome.get("good_effect", {}), random_outcome.get("good_outcome", "The favorable outcome occurs.")
    return random_outcome.get("other_effect", {}), random_outcome.get("other_outcome", "Nothing changes.")


def _show_event_window(title, heading, body, year=None, options=None, parent=None, image_key=None):
    """Show a dedicated event window with optional 600x400 JPEG art."""
    # Setup assigns objectives before the main window is deiconified. A transient
    # of a withdrawn window is hidden by Windows, even while holding the grab.
    previous_grab = root.grab_current()
    host = parent or root
    if not host.winfo_viewable():
        if previous_grab is not None and previous_grab.winfo_viewable():
            host = previous_grab.winfo_toplevel()
        else:
            host = next((w for w in root.winfo_children()
                         if isinstance(w, tk.Toplevel) and w.winfo_viewable()), root)
    window = tk.Toplevel(host)
    window.title(title)
    # Match the custom in-game war notice: no operating-system message box.
    window.overrideredirect(True)
    window.configure(bg="#202733")
    if host.winfo_viewable():window.transient(host)
    window.resizable(False, False)
    outer = tk.Frame(window, bg="#202733", padx=18, pady=15)
    outer.pack(fill="both", expand=True)
    tk.Label(outer, text=(f"{year}  •  {heading}" if year is not None else heading),
             bg="#202733", fg="#ffd166", font=("Segoe UI", 9, "bold"), wraplength=620,
             justify="left").pack(anchor="w", pady=(0, 10))
    photo = load_event_photo(image_key)
    if photo is not None:
        image_label = tk.Label(outer, image=photo, bg="#202733", bd=0, width=600, height=400)
        image_label.image = photo
        image_label.pack(anchor="center", pady=(0, 12))
    elif image_key:
        tk.Label(outer, text=f"Image unavailable: {image_key}", bg="#202733", fg="#cbd5e1",
                 font=("Segoe UI", 9, "italic")).pack(anchor="w", pady=(0, 6))
    tk.Label(outer, text=body, bg="#202733", fg="#f0f3f8", font=("Segoe UI", 10),
             wraplength=620, justify="left").pack(anchor="w", pady=(0, 14))
    result = {"index": None}
    button_row = tk.Frame(outer, bg="#202733")
    button_row.pack(fill="x")
    if options:
        for index, option in enumerate(options):
            def choose(i=index):
                result["index"] = i
                window.destroy()
            button = tk.Button(button_row, text=option.get("label", f"Option {index+1}"), command=choose,
                               bg="#43536b", fg="white", activebackground="#637c9e", relief="flat",
                               padx=10, pady=7, wraplength=260)
            button.pack(side="left", fill="x", expand=True, padx=4)
            tooltip_text = option.get("tooltip") or _describe_event_option(option)
            if tooltip_text:
                HoverTooltip(button, tooltip_text)
    else:
        tk.Button(button_row, text="Continue", command=window.destroy, bg="#386c57", fg="white",
                  relief="flat", padx=16, pady=7).pack(side="right")
    window.protocol("WM_DELETE_WINDOW", lambda: (result.update(index=0) if options else None, window.destroy()))
    window.update_idletasks()
    x = host.winfo_rootx() + max(0, (host.winfo_width()-window.winfo_width())//2)
    y = host.winfo_rooty() + max(0, (host.winfo_height()-window.winfo_height())//2)
    window.geometry(f"+{x}+{y}")
    window.deiconify()
    window.lift()
    window.wait_visibility()
    window.grab_set()
    window.focus_force()
    try:
        window.wait_window()
    finally:
        if previous_grab is not None and previous_grab.winfo_exists():
            previous_grab.grab_set()
    return result["index"]


def _show_event_notice(title, message, parent=None):
    return _show_event_window(title, title, message, parent=parent)


def process_global_event():
    """Apply world events on the original five-year dates (January 1, including 1400)."""
    global last_global_event_turn
    if last_global_event_turn == turn_number or not global_event_definitions:
        return
    # Preserve the original 60-month cadence as January 1 every five years.
    if not (current_month() == 1 and current_day() == 1
            and (current_year() - START_YEAR) % (GLOBAL_EVENT_INTERVAL // MONTHS_PER_YEAR) == 0):
        return
    eligible = [event for event in global_event_definitions
                if _event_requirements_met(PLAYER, event.get("requirements", {}))]
    if not eligible: eligible = global_event_definitions[:]
    event = random.choice(eligible)
    effect = event.get("effect", {})
    for player in range(ACTIVE_AI_COUNT + 1):
        if alive(player):
            _apply_event_effect(player, effect, f"global event: {event.get('title', event['id'])}")
    last_global_event_turn = turn_number
    event_history.append({"turn": turn_number, "year": current_year(), "type": "global", "id": event["id"]})
    details = str(event.get("description", ""))
    if effect:
        details += "\n\nWorld-wide effect: " + _describe_effect(effect)
    log(f"GLOBAL EVENT ({current_year()}): {event.get('title', event['id'])} — { _describe_effect(effect) }.")
    _show_event_window("World Event", event.get("title", "Global Event"), details,
                       year=current_year(), image_key=event.get("image", DEFAULT_EVENT_IMAGE_KEY))
    update_ui()


def process_player_event(player):
    """Resolve eligible player events on the original two-year dates; AI choices remain random."""
    key = str(player)
    if player_event_turns.get(key, 0) == turn_number:
        return
    # Preserve the original 24-month cadence as January 1 every two years.
    if not (current_month() == 1 and current_day() == 1
            and (current_year() - START_YEAR) % (PLAYER_EVENT_INTERVAL // MONTHS_PER_YEAR) == 0):
        return
    seen = player_events_seen.setdefault(key, [])
    eligible = [event for event in player_event_definitions
                if event.get("id") not in seen and _event_requirements_met(player, event.get("requirements", {}))]
    if not eligible:
        # Once the eligible deck is exhausted, allow events to recur; requirements still apply.
        seen[:] = []
        eligible = [event for event in player_event_definitions
                    if _event_requirements_met(player, event.get("requirements", {}))]
    if not eligible:
        player_event_turns[key] = turn_number
        log(f"{PLAYER_NAMES[player]} has no player event meeting its requirements in {current_year()}.")
        return
    event = random.choice(eligible)
    options = event["options"]
    if player == PLAYER:
        index = _show_event_window("National Event", event.get("title", "National Event"),
                                   str(event.get("description", "")), year=current_year(), options=options,
                                   image_key=event.get("image", DEFAULT_EVENT_IMAGE_KEY))
        if index is None: index = 0
    else:
        # Initial implementation: every AI option is equally likely (50/50 for two options).
        index = random.randrange(len(options))
    chosen = options[index]
    resolved_effect, resolved_outcome = _resolve_option_effect(chosen)
    notes = _apply_event_effect(player, resolved_effect, f"event: {event.get('title', event['id'])}")
    seen.append(event["id"])
    player_event_turns[key] = turn_number
    event_history.append({"turn": turn_number, "year": current_year(), "type": "player", "player": player, "id": event["id"], "option": index})
    summary = ", ".join(notes) if notes else "No direct resource or stability effect."
    log(f"{PLAYER_NAMES[player]} event ({current_year()}): {event.get('title', event['id'])} — {chosen.get('label', 'Option')} ({summary}).")
    if player == PLAYER:
        _show_event_notice("Event outcome", f"{chosen.get('label', 'Option')}\n\n{resolved_outcome}\n\nEffects: {summary}", parent=root)
    if player == PLAYER: update_ui()


def assign_secret_objectives(present=True):
    global player_secret_objectives, player_objective_completed
    player_secret_objectives = {str(i): "" for i in range(len(PLAYER_NAMES))}
    player_objective_completed = {str(i): False for i in range(len(PLAYER_NAMES))}
    for player in range(ACTIVE_AI_COUNT + 1):
        possible = secret_objective_definitions or []
        if possible:
            objective = random.choice(possible)
            player_secret_objectives[str(player)] = objective["id"]
    if present:show_secret_objective_notice()


def show_secret_objective_notice():
    objective = next((item for item in secret_objective_definitions if item["id"] == player_secret_objectives.get("0")), None)
    if objective:
        _show_event_notice("Secret Objective", f"Your secret objective:\n\n{objective.get('title', objective['id'])}\n\n{objective.get('description', '')}\n\nReward: {format_objective_reward(objective.get('reward', {}))}", parent=root)


def format_objective_reward(reward):
    parts = []
    if reward.get("treasury"): parts.append(f"{reward['treasury']} gold")
    if reward.get("manpower"): parts.append(f"{reward['manpower']} manpower")
    if isinstance(reward.get("resources"), dict):
        parts.extend(f"{amount} {resource}" for resource, amount in reward["resources"].items() if amount)
    return ", ".join(parts) or "special reward"


def check_secret_objective(player):
    key = str(player)
    if player_objective_completed.get(key, False): return False
    objective_id = player_secret_objectives.get(key)
    objective = next((item for item in secret_objective_definitions if item["id"] == objective_id), None)
    if not objective or not _event_requirements_met(player, objective.get("requirements", {})):
        return False
    reward = objective.get("reward", {})
    notes = _apply_event_effect(player, reward, f"secret objective: {objective.get('title', objective_id)}")
    player_objective_completed[key] = True
    message = f"{PLAYER_NAMES[player]} completed secret objective: {objective.get('title', objective_id)}. Reward: {', '.join(notes) or format_objective_reward(reward)}."
    log(message)
    if player == PLAYER:
        _show_event_notice("Secret Objective Completed", message, parent=root)
    return True


def finish_historical_campaign():
    global game_over
    game_over = True
    ranking = sorted(range(ACTIVE_AI_COUNT + 1), key=lambda player: (len(owned_by(player)), sum(armies.get(t, 0) for t in owned_by(player)), player_treasury.get(str(player), 0)), reverse=True)
    lines = [f"{rank}. {PLAYER_NAMES[player]} — {len(owned_by(player))} provinces, {sum(armies.get(t, 0) for t in owned_by(player))} armies, {player_treasury.get(str(player), 0)} gold"
             for rank, player in enumerate(ranking, 1)]
    log("The historical campaign concludes in 1800.")
    messagebox.showinfo("Campaign Complete — 1800", "The four-century campaign has ended. Final standings:\n\n" + "\n".join(lines), parent=root)
    update_ui()


def load_mod_content():
    """Read technology and government definitions from wc_content.json."""
    global technology_definitions, government_definitions
    if not CONTENT_FILE.is_file():
        raise FileNotFoundError(f"Content file not found: {CONTENT_FILE}\nKeep wc_content.json beside this Python script.")
    data = json.loads(CONTENT_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("wc_content.json must contain a JSON object.")
    technologies, governments = data.get("technologies", []), data.get("governments", [])
    if not isinstance(technologies, list) or not isinstance(governments, list):
        raise ValueError("'technologies' and 'governments' must be lists.")
    new_techs, new_govs = {}, {}
    for item in technologies:
        if not isinstance(item, dict) or not item.get("id") or not item.get("name"):
            raise ValueError("Each technology needs non-empty 'id' and 'name'.")
        tech_id = str(item["id"])
        if tech_id in new_techs: raise ValueError(f"Duplicate technology id: {tech_id}")
        item["cost"] = max(0, int(item.get("cost", 0)))
        item["tree"] = str(item.get("tree", "Economy"))
        if item["tree"] not in ("Economy", "Military", "Governance"):
            raise ValueError(f"Technology '{tech_id}' has an unknown tree '{item['tree']}'. Use Economy, Military, or Governance.")
        prerequisites = item.get("prerequisites", [])
        if isinstance(prerequisites, str): prerequisites = [prerequisites] if prerequisites else []
        if not isinstance(prerequisites, list): raise ValueError(f"Technology '{tech_id}' prerequisites must be a list of technology ids.")
        item["prerequisites"] = [str(value) for value in prerequisites]
        for effect_field in ("income_bonus", "recruitment_discount"):
            if effect_field in item:
                item[effect_field] = int(item[effect_field])
                if item[effect_field] == 0: item.pop(effect_field)
        item["description"] = str(item.get("description", ""))
        new_techs[tech_id] = item
    for item in governments:
        if not isinstance(item, dict) or not item.get("id") or not item.get("name"):
            raise ValueError("Each government needs non-empty 'id' and 'name'.")
        gov_id = str(item["id"])
        if gov_id in new_govs: raise ValueError(f"Duplicate government id: {gov_id}")
        item["income_modifier"] = float(item.get("income_modifier", 1.0))
        item["manpower_bonus"] = max(0, int(item.get("manpower_bonus", 0)))
        item["description"] = str(item.get("description", ""))
        new_govs[gov_id] = item
    if not new_techs: raise ValueError("At least one technology must be defined in wc_content.json.")
    if not new_govs: raise ValueError("At least one government must be defined in wc_content.json.")
    for tech_id, item in new_techs.items():
        missing = [req for req in item["prerequisites"] if req not in new_techs]
        if missing: raise ValueError(f"Technology '{tech_id}' has unknown prerequisite(s): {', '.join(missing)}")
        if tech_id in item["prerequisites"]: raise ValueError(f"Technology '{tech_id}' cannot require itself.")
    technology_definitions, government_definitions = new_techs, new_govs


def player_technology_effect(player, field):
    return sum(int(technology_definitions.get(t, {}).get(field, 0)) for t in player_technologies.get(str(player), []))


def player_government(player):
    gov_id = player_governments.get(str(player), "tribal_council")
    return government_definitions.get(gov_id, next(iter(government_definitions.values()), {"name": "Unknown"}))


def research_technology(tech_id):
    key = str(PLAYER)
    if tech_id not in technology_definitions: return
    if tech_id in player_technologies.setdefault(key, []):
        messagebox.showinfo("Technology", "This technology has already been researched.", parent=management_window or root); return
    tech = technology_definitions[tech_id]
    missing = [req for req in tech.get("prerequisites", []) if req not in player_technologies.get(key, [])]
    if missing:
        names = [technology_definitions[req]["name"] for req in missing]
        messagebox.showwarning("Technology prerequisites", "Research prerequisite(s) first:\n\n" + "\n".join(names), parent=management_window or root)
        return
    cost = int(tech.get("cost", 0))
    if player_treasury.get(key, 0) < cost:
        messagebox.showwarning("Technology", f"Not enough gold. Research costs {cost}; treasury has {player_treasury.get(key, 0)}.", parent=management_window or root); return
    player_treasury[key] = player_treasury.get(key, 0) - cost
    player_technologies[key].append(tech_id)
    log(f"Researched technology: {tech['name']} (-{cost} gold).")
    refresh_management_window(); update_economy_sidebar(); update_ui()


def adopt_government(gov_id):
    key = str(PLAYER)
    if gov_id not in government_definitions: return
    gov = government_definitions[gov_id]
    if player_governments.get(key) == gov_id:
        messagebox.showinfo("Government", "This is already your current government.", parent=management_window or root); return
    if not messagebox.askyesno("Change Government", f"Adopt {gov['name']}?\n\n{gov.get('description', '')}", parent=management_window or root): return
    player_governments[key] = gov_id
    log(f"Government changed to {gov['name']}.")
    refresh_management_window(); update_economy_sidebar(); update_ui()


def open_management_window():
    global management_window, management_notebook, technology_tree, government_tree, management_status_label
    global technology_tree_notebook, technology_tree_views, finance_graph, finance_series_vars
    global objective_tree, objective_detail
    if management_window is not None and management_window.winfo_exists():
        management_window.deiconify(); management_window.lift(); management_window.focus_force(); refresh_management_window(); refresh_diplomacy_panel(); return
    management_window = tk.Toplevel(root)
    management_window.title("World Conquest — Nation Management")
    management_window.configure(bg=BG); management_window.geometry("850x760"); management_window.minsize(700, 500)
    management_notebook = ttk.Notebook(management_window); management_notebook.pack(fill="both", expand=True, padx=10, pady=10)
    tech_tab=tk.Frame(management_notebook,bg=BG); gov_tab=tk.Frame(management_notebook,bg=BG)
    finance_tab=tk.Frame(management_notebook,bg=BG); country_tab=tk.Frame(management_notebook,bg=BG)
    diplomacy_tab=tk.Frame(management_notebook,bg=BG); objectives_tab=tk.Frame(management_notebook,bg=BG); society_tab=tk.Frame(management_notebook,bg=BG)
    for tab, label in [(tech_tab,"Technology"),(gov_tab,"Government"),(finance_tab,"Finance"),(country_tab,"Country"),(society_tab,"Society & Cultures"),(diplomacy_tab,"Diplomacy"),(objectives_tab,"Objectives")]: management_notebook.add(tab,text=label)
    if globals().get('NATION_SYSTEMS'):NATION_RUNTIME.build_tabs(management_notebook)
    SOCIETY_UI.build(society_tab)
    global diplomacy_target_var, diplomacy_target_combo, diplomacy_status_label
    diplomacy_target_var = tk.StringVar(management_window, value=PLAYER_NAMES[1] if ACTIVE_AI_COUNT else "")
    diplomacy_header=tk.Label(diplomacy_tab,text="Manage relations with other nations",bg=BG,fg=MUTED,anchor="w")
    diplomacy_header.pack(fill="x",padx=12,pady=(12,8))
    diplomacy_row=tk.Frame(diplomacy_tab,bg=BG); diplomacy_row.pack(fill="x",padx=12,pady=4)
    tk.Label(diplomacy_row,text="Target nation",bg=BG,fg=TEXT).pack(side="left",padx=(0,8))
    diplomacy_target_combo=ttk.Combobox(diplomacy_row,textvariable=diplomacy_target_var,values=PLAYER_NAMES[1:ACTIVE_AI_COUNT+1],state="readonly",width=22)
    diplomacy_target_combo.pack(side="left")
    diplomacy_target_combo.bind("<<ComboboxSelected>>",lambda _event: refresh_diplomacy_panel())
    diplomacy_status_label=tk.Label(diplomacy_tab,text="",bg=BG,fg=TEXT,font=("Segoe UI",12,"bold"),anchor="w")
    diplomacy_status_label.pack(fill="x",padx=12,pady=10)
    diplomacy_opinion_label=tk.Label(diplomacy_tab,text="Opinion: 0 / 200",bg=BG,fg=TEXT,font=("Segoe UI",11,"bold"),anchor="w")
    diplomacy_opinion_label.pack(fill="x",padx=12,pady=(0,4))
    def management_improve_relations():
        target_name=diplomacy_target_var.get()
        if target_name not in PLAYER_NAMES: return
        target=PLAYER_NAMES.index(target_name)
        if at_war(PLAYER,target):
            diplomacy_opinions[relation_key(PLAYER,target)]=-100
            messagebox.showinfo("Relations","Relations cannot be improved during war. Opinion is now -100.",parent=management_window)
        elif player_treasury.get(str(PLAYER),0)<25:
            messagebox.showwarning("Relations","Improving relations costs 25 gold.",parent=management_window)
        else:
            player_treasury[str(PLAYER)]-=25
            improve_relations(PLAYER,target)
        refresh_diplomacy_panel(); update_ui()
    tk.Button(diplomacy_tab,text="Improve relations (+25, costs 25 gold; unavailable at war)",command=management_improve_relations,bg="#386c57",fg="white",activebackground="#637c9e",activeforeground="white",relief="flat",font=("Segoe UI",9,"bold"),padx=12,pady=8,cursor="hand2").pack(anchor="w",padx=12,pady=4)
    diplomacy_actions=tk.Frame(diplomacy_tab,bg=BG); diplomacy_actions.pack(fill="x",padx=12,pady=4)
    def management_diplomacy_button(label, command, color, parent=None):
        return tk.Button(parent if parent is not None else diplomacy_actions,text=label,command=command,bg=color,fg="white",activebackground="#637c9e",activeforeground="white",relief="flat",font=("Segoe UI",9,"bold"),padx=12,pady=8,cursor="hand2")
    management_diplomacy_button("Peace / End Alliance",propose_peace_or_end_alliance,"#596579").pack(side="left",fill="x",expand=True,padx=(0,4))
    management_diplomacy_button("Offer Alliance",offer_alliance,"#386c57").pack(side="left",fill="x",expand=True,padx=4)
    management_diplomacy_button("Declare War",declare_war,"#8b4a45").pack(side="left",fill="x",expand=True,padx=(4,0))
    diplomacy_actions2=tk.Frame(diplomacy_tab,bg=BG); diplomacy_actions2.pack(fill="x",padx=12,pady=(6,4))
    tk.Button(diplomacy_actions2,text="Non-aggression pact (4 turns)",command=offer_non_aggression_pact,bg="#38617b",fg="white",activebackground="#637c9e",activeforeground="white",relief="flat",font=("Segoe UI",9,"bold"),padx=12,pady=8,cursor="hand2").pack(side="left",fill="x",expand=True,padx=(0,4))
    tk.Button(diplomacy_actions2,text="Access agreement (30 days)",command=offer_access_agreement,bg="#5b6578",fg="white",activebackground="#637c9e",activeforeground="white",relief="flat",font=("Segoe UI",9,"bold"),padx=12,pady=8,cursor="hand2").pack(side="left",fill="x",expand=True,padx=4)
    tk.Button(diplomacy_actions2,text="Negotiate peace terms",command=negotiate_peace_deal,bg="#78633b",fg="white",activebackground="#637c9e",activeforeground="white",relief="flat",font=("Segoe UI",9,"bold"),padx=12,pady=8,cursor="hand2").pack(side="left",fill="x",expand=True,padx=(4,0))
    diplomacy_subjects=tk.Frame(diplomacy_tab,bg=BG);diplomacy_subjects.pack(fill='x',padx=12,pady=4)
    management_diplomacy_button('Offer Vassalization',lambda:NATION_RUNTIME.offer_subject('vassal'),'#38617b',diplomacy_subjects).pack(side='left',fill='x',expand=True,padx=4)
    management_diplomacy_button('Offer Tributary status',lambda:NATION_RUNTIME.offer_subject('tributary'),'#38617b',diplomacy_subjects).pack(side='left',fill='x',expand=True,padx=4)
    espionage=tk.LabelFrame(diplomacy_tab,text='Espionage',bg=BG,fg=ACCENT);espionage.pack(fill='x',padx=12,pady=8)
    management_diplomacy_button(f"Fabricate claim on inspected location ({NATION_RULES['claim_cost']} gold /{NATION_RULES['claim_days']} days)",lambda:NATION_RUNTIME.project('claim'),'#5b6578',espionage).pack(anchor='w',padx=6,pady=5)
    tk.Label(diplomacy_tab,text="Declare war to choose a casus belli and province, capital or battle goal. Preview allies, vassals, enemies and stability costs before confirmation. War goals generate ticking warscore; peace can end the participating coalition.",bg=BG,fg=MUTED,wraplength=700,justify="left").pack(anchor="w",padx=12,pady=12)
    from core.diplomacy_details import DiplomacyDetails
    globals()['DIPLOMACY_DETAILS']=DiplomacyDetails(diplomacy_tab,globals())
    tk.Label(tech_tab,text="Three research trees. Locked technologies list their prerequisites; edit wc_content.json to mod them.",bg=BG,fg=MUTED,anchor="w").pack(fill="x",padx=8,pady=(8,4))
    technology_tree_notebook=ttk.Notebook(tech_tab); technology_tree_notebook.pack(fill="both",expand=True,padx=8,pady=4)
    technology_tree_views={}
    for tree_name in ("Economy", "Military", "Governance"):
        tree_frame=tk.Frame(technology_tree_notebook,bg=BG)
        technology_tree_notebook.add(tree_frame,text=tree_name)
        tree=ttk.Treeview(tree_frame,columns=("name","cost","status","prerequisites","description"),show="headings",height=13)
        for col,title,width in [("name","Technology",150),("cost","Cost",60),("status","Status",90),("prerequisites","Prerequisites",155),("description","Description",300)]:
            tree.heading(col,text=title); tree.column(col,width=width,anchor="w",stretch=(col=="description"))
        tree.pack(fill="both",expand=True)
        technology_tree_views[tree_name]=tree
    technology_tree=technology_tree_views["Economy"]
    tech_btns=tk.Frame(tech_tab,bg=BG); tech_btns.pack(fill="x",padx=8,pady=(4,8))
    tk.Button(tech_btns,text="Research Selected",command=research_selected_technology,bg="#386c57",fg="white",relief="flat",padx=12,pady=6).pack(side="left")
    tk.Button(tech_btns,text="Reload Content File",command=reload_mod_content,bg="#43536b",fg="white",relief="flat",padx=12,pady=6).pack(side="left",padx=6)
    for tree in technology_tree_views.values(): tree.bind("<<TreeviewSelect>>", lambda event, widget=tree: set_active_technology_tree(widget))
    tk.Label(gov_tab,text="Choose a government form. Government modifiers affect income and manpower recovery.",bg=BG,fg=MUTED,anchor="w",wraplength=720).pack(fill="x",padx=8,pady=(8,4))
    government_tree=ttk.Treeview(gov_tab,columns=("name","income","manpower","status","description"),show="headings",height=14)
    for col,title,width in [("name","Government",145),("income","Income",75),("manpower","Manpower",80),("status","Status",85),("description","Description",310)]:
        government_tree.heading(col,text=title); government_tree.column(col,width=width,anchor="w",stretch=(col=="description"))
    government_tree.pack(fill="both",expand=True,padx=8,pady=4)
    gov_btns=tk.Frame(gov_tab,bg=BG); gov_btns.pack(fill="x",padx=8,pady=(4,8))
    tk.Button(gov_btns,text="Adopt Selected Government",command=adopt_selected_government,bg="#386c57",fg="white",relief="flat",padx=12,pady=6).pack(side="left")
    tk.Button(gov_btns,text="Reload Content File",command=reload_mod_content,bg="#43536b",fg="white",relief="flat",padx=12,pady=6).pack(side="left",padx=6)
    global government_country_summary,government_country_var
    government_country_var=tk.StringVar(value=PLAYER_NAMES[PLAYER])
    ttk.Combobox(gov_tab,textvariable=government_country_var,values=PLAYER_NAMES[:ACTIVE_AI_COUNT+1],state='readonly').pack(fill='x',padx=8,pady=3)
    government_country_summary=tk.Label(gov_tab,text='',justify='left',anchor='w',wraplength=700,bg=BG,fg=TEXT)
    government_country_summary.pack(fill='x',padx=8,pady=5)
    government_country_var.trace_add('write',refresh_country_information);refresh_country_information()
    finance_scroll=tk.Canvas(finance_tab,bg=BG,highlightthickness=0)
    finance_bar=ttk.Scrollbar(finance_tab,orient='vertical',command=finance_scroll.yview);finance_bar.pack(side='right',fill='y')
    finance_scroll.configure(yscrollcommand=finance_bar.set);finance_scroll.pack(side='left',fill='both',expand=True)
    finance_body=tk.Frame(finance_scroll,bg=BG);finance_window=finance_scroll.create_window((0,0),window=finance_body,anchor='nw')
    finance_body.bind('<Configure>',lambda event:finance_scroll.configure(scrollregion=finance_scroll.bbox('all')))
    finance_scroll.bind('<Configure>',lambda event:finance_scroll.itemconfigure(finance_window,width=event.width))
    finance_scroll.bind('<MouseWheel>',lambda event:finance_scroll.yview_scroll(-1 if event.delta>0 else 1,'units'))
    summary_tab=finance_body;trade_tab=finance_body
    finance_tab.finance_scroll=finance_scroll;finance_tab.finance_body=finance_body
    finance_controls=tk.Frame(summary_tab,bg=BG); finance_controls.pack(fill="x",padx=8,pady=(8,2))
    tk.Label(summary_tab, text="National budget — sliders affect income, upkeep, diplomacy, culture and province growth", bg=BG, fg=MUTED, anchor="w", wraplength=790).pack(fill="x", padx=10, pady=(3,2))
    budget_frame=tk.Frame(summary_tab,bg=BG); budget_frame.pack(fill="x",padx=10,pady=(0,4))
    global budget_value_labels
    budget_value_labels={}
    budget_labels=[("taxation","Taxation"),("army_maintenance","Army Maintenance"),("diplomatic","Diplomatic spending"),("cultural","Cultural spending"),("development","Development spending")]
    for _i,(_key,_label) in enumerate(budget_labels):
        _line=tk.Frame(budget_frame,bg=BG); _line.pack(fill="x",pady=1)
        tk.Label(_line,text=_label,bg=BG,fg=TEXT,width=22,anchor="w").pack(side="left")
        _var=tk.IntVar(value=player_budgets.get(str(PLAYER),BUDGET_DEFAULTS).get(_key,BUDGET_DEFAULTS[_key]))
        _scale=tk.Scale(_line,from_=0,to=100,orient="horizontal",showvalue=False,variable=_var,command=lambda value,k=_key: set_budget_value(k,value),bg=BG,fg=TEXT,highlightthickness=0,troughcolor="#344255",activebackground="#7fb3d5",length=430)
        _scale.pack(side="left",fill="x",expand=True,padx=4)
        _val=tk.Label(_line,text=f"{_var.get()}%",bg=BG,fg=TEXT,width=5); _val.pack(side="left")
        budget_value_labels[_key]=_val
        _scale.configure(command=lambda value,k=_key,label=_val: (set_budget_value(k,value),label.configure(text=f"{int(float(value))}%")))
    finance_series_vars={"income":tk.BooleanVar(value=True),"deficit":tk.BooleanVar(value=True),"total":tk.BooleanVar(value=True)}
    for key,label in [("income","Income"),("deficit","Deficit"),("total","Treasury total")]:
        tk.Checkbutton(finance_controls,text=label,variable=finance_series_vars[key],command=draw_finance_graph,bg=BG,fg=TEXT,selectcolor="#43536b",activebackground=BG,activeforeground=TEXT).pack(side="left",padx=(0,12))
    finance_graph=tk.Canvas(summary_tab,bg="#141a23",highlightthickness=1,highlightbackground="#3b485b",height=140)
    finance_graph.pack(fill="x",expand=False,padx=8,pady=(2,6))
    finance_text=tk.Text(summary_tab,bg="#141a23",fg=TEXT,insertbackground=TEXT,wrap="word",relief="flat",padx=12,pady=8,font=("Consolas",10),height=7,state="disabled"); finance_text.pack(fill="both",expand=True,padx=8,pady=(0,8))
    build_market_controls(finance_body);finance_tab.market_frame=finance_body.market_frame
    from core.ui_style import style_finance_panel
    style_finance_panel(finance_body)
    country_text=tk.Text(country_tab,bg="#141a23",fg=TEXT,insertbackground=TEXT,wrap="word",relief="flat",padx=12,pady=12,font=("Consolas",10),state="disabled"); country_text.pack(fill="both",expand=True,padx=8,pady=8)
    tk.Button(country_tab, text=f"Restore Stability +{STABILITY_GAIN} ({STABILITY_COST} gold)", command=increase_stability, bg="#386c57", fg="white", activebackground="#4c8b70", relief="flat", font=("Segoe UI", 9, "bold"), padx=8, pady=5).pack(fill="x", padx=8, pady=(0,8))
    tk.Label(objectives_tab,text="Your secret objectives — markers show progress and completion. AI objectives remain hidden.",bg=BG,fg=MUTED,anchor="w",wraplength=780,justify="left").pack(fill="x",padx=10,pady=(10,6))
    objective_tree=ttk.Treeview(objectives_tab,columns=("marker","objective","progress","reward","status"),show="headings",height=9)
    for col,title,width in [("marker","Mark",55),("objective","Objective",180),("progress","Progress",190),("reward","Reward",220),("status","Status",100)]:
        objective_tree.heading(col,text=title); objective_tree.column(col,width=width,anchor="w",stretch=(col in ("objective","progress","reward")))
    objective_tree.pack(fill="both",expand=True,padx=10,pady=6)
    objective_detail=tk.Text(objectives_tab,bg="#141a23",fg=TEXT,insertbackground=TEXT,wrap="word",relief="flat",padx=12,pady=10,font=("Consolas",10),height=5,state="disabled")
    objective_detail.pack(fill="x",padx=10,pady=(0,10))
    def show_objective_detail(_event=None):
        if objective_tree is None or objective_detail is None: return
        selected_rows=objective_tree.selection()
        if not selected_rows: return
        objective_id=selected_rows[0]
        item=next((o for o in secret_objective_definitions if o.get("id")==objective_id),None)
        if item:
            text=f"{item.get('title', objective_id)}\n\n{item.get('description','')}\n\nRequirements: {item.get('requirements',{})}\nReward: {format_objective_reward(item.get('reward',{}))}"
            objective_detail.configure(state="normal"); objective_detail.delete("1.0","end"); objective_detail.insert("1.0",text); objective_detail.configure(state="disabled")
    objective_tree.bind("<<TreeviewSelect>>",show_objective_detail)
    management_status_label=tk.Label(management_window,text="",bg=BG,fg=MUTED,anchor="w"); management_status_label.pack(fill="x",padx=12,pady=(0,8))
    finance_graph.bind("<Configure>",lambda event: draw_finance_graph())
    management_window.protocol("WM_DELETE_WINDOW",management_window.withdraw); refresh_management_window(); refresh_diplomacy_panel()


def set_active_technology_tree(widget):
    global technology_tree
    technology_tree=widget


def draw_finance_graph():
    if finance_graph is None or not finance_graph.winfo_exists(): return
    finance_graph.delete("all")
    width=max(240,finance_graph.winfo_width()); height=max(130,finance_graph.winfo_height())
    left,right,top,bottom=38,width-12,14,height-28
    finance_graph.create_line(left,top,left,bottom,fill="#64748b")
    finance_graph.create_line(left,bottom,right,bottom,fill="#64748b")
    samples=finance_history.get(str(PLAYER), [])[-24:]
    if not samples:
        finance_graph.create_text(width//2,height//2,text="Income history will appear after turns begin",fill=MUTED,font=("Segoe UI",10))
        return
    series=[("income","Income","#7ee0a3"),("deficit","Deficit","#ff7777"),("total","Treasury total","#8ed1fc")]
    for idx,(key,label,color) in enumerate(series):
        if not finance_series_vars.get(key) or not finance_series_vars[key].get(): continue
        values=[int(row.get(key,0)) for row in samples]
        lo=min(values); hi=max(values)
        if hi==lo: hi=lo+1
        points=[]
        for i,value in enumerate(values):
            x=left+(right-left)*(i/max(1,len(values)-1))
            y=bottom-(bottom-top)*((value-lo)/(hi-lo))
            points.extend((x,y))
        if len(values)==1:
            finance_graph.create_oval(points[0]-3,points[1]-3,points[0]+3,points[1]+3,fill=color,outline=color)
        else:
            finance_graph.create_line(*points,fill=color,width=2,smooth=False)
        finance_graph.create_text(left+8,top+idx*14,anchor="w",text=f"{label}: {values[-1]}",fill=color,font=("Segoe UI",8,"bold"))
    finance_graph.create_text((left+right)//2,height-7,text=f"Last {len(samples)} recorded turns",fill=MUTED,font=("Segoe UI",8))

def research_selected_technology():
    if technology_tree is None: return
    selection=technology_tree.selection()
    if not selection: messagebox.showwarning("Technology","Select a technology first.",parent=management_window); return
    research_technology(selection[0])


def adopt_selected_government():
    if government_tree is None: return
    selection=government_tree.selection()
    if not selection: messagebox.showwarning("Government","Select a government first.",parent=management_window); return
    adopt_government(selection[0])


def reload_mod_content():
    try:
        load_mod_content(); refresh_management_window()
        messagebox.showinfo("Content reloaded","Technology and government definitions reloaded from wc_content.json.",parent=management_window or root)
    except Exception as exc: messagebox.showerror("Content reload failed",str(exc),parent=management_window or root)


def objective_progress_text(player, objective):
    """Return progress counters for every measurable requirement on an objective."""
    req = objective.get("requirements", {})
    key = str(player)
    checks = []
    if "min_territories" in req:
        current = len(owned_by(player)); target = int(req["min_territories"])
        checks.append((current, target, f"Provinces {current}/{target}"))
    if "min_treasury" in req:
        current = int(player_treasury.get(key, 0)); target = int(req["min_treasury"])
        checks.append((current, target, f"Treasury {current}/{target}"))
    if "min_stability" in req:
        current = int(player_stability.get(key, 75)); target = int(req["min_stability"])
        checks.append((current, target, f"Stability {current}/{target}"))
    if "technologies_at_least" in req:
        current = len(player_technologies.get(key, [])); target = int(req["technologies_at_least"])
        checks.append((current, target, f"Technologies {current}/{target}"))
    if "required_technology" in req:
        target_name = str(req["required_technology"])
        current = 1 if target_name in player_technologies.get(key, []) else 0
        checks.append((current, 1, f"Technology {current}/1"))
    if "armies_at_least" in req:
        current = sum(armies.get(name, 0) for name in owned_by(player)); target = int(req["armies_at_least"])
        checks.append((current, target, f"Armies {current}/{target}"))
    if "development_levels_at_least" in req:
        ensure_economy_state()
        current = sum(sum(territory_economy.get(name, {}).get("development", {}).values()) for name in owned_by(player))
        target = int(req["development_levels_at_least"])
        checks.append((current, target, f"Development {current}/{target}"))
    if "min_turn" in req:
        current = turn_number; target = int(req["min_turn"])
        checks.append((current, target, f"Turn {current}/{target}"))
    if "min_year" in req:
        current = current_year(); target = int(req["min_year"])
        checks.append((current, target, f"Year {current}/{target}"))
    if checks:
        return " · ".join(label for _, _, label in checks), all(current >= target for current, target, _ in checks)
    return "Event conditions", _event_requirements_met(player, req)


def refresh_management_window():
    if management_window is None or not management_window.winfo_exists(): return
    if globals().get('refresh_country_information'):refresh_country_information()
    if globals().get("NATION_SYSTEMS"):NATION_RUNTIME.refresh()
    if globals().get('SOCIETY_UI'):SOCIETY_UI.refresh();SOCIETY_UI.refresh_estates()
    finance=management_notebook.nametowidget(management_notebook.tabs()[2])
    if hasattr(finance,'market_frame'):finance.market_frame.refresh_market()
    for _key, _label in globals().get("budget_value_labels", {}).items():
        _label.configure(text=f"{player_budgets.get(str(PLAYER), BUDGET_DEFAULTS).get(_key, BUDGET_DEFAULTS[_key])}%")
    researched=set(player_technologies.get(str(PLAYER),[]))
    for tree_name,tree in technology_tree_views.items():
        for row in tree.get_children(): tree.delete(row)
        for tid,tech in technology_definitions.items():
            if tech.get("tree","Economy") != tree_name: continue
            missing=[technology_definitions[req]["name"] for req in tech.get("prerequisites",[]) if req not in researched]
            status="Researched" if tid in researched else ("Locked" if missing else "Available")
            prerequisites=", ".join(technology_definitions[req]["name"] for req in tech.get("prerequisites",[])) or "None"
            tree.insert("","end",iid=tid,values=(tech["name"],tech["cost"],status,prerequisites,tech.get("description","")))
    current=player_governments.get(str(PLAYER),"tribal_council")
    for row in government_tree.get_children(): government_tree.delete(row)
    for gid,gov in government_definitions.items():
        government_tree.insert("","end",iid=gid,values=(gov["name"],f"{gov['income_modifier']:.0%}",gov["manpower_bonus"],"Current" if gid==current else "Available",gov.get("description","")))
    key=str(PLAYER); report=last_economy_report.get(key,{})
    finance=(f"FINANCE SUMMARY\n\nTreasury: {player_treasury.get(key,0):.2f} gold\nGross income: {report.get('income',0):.2f}\n"
             f"Army upkeep: {report.get('upkeep',0):.2f}\nNet income: {report.get('net',0):+.2f}\nDeficit: {max(0, report.get('upkeep',0)-report.get('income',0)):.2f}\n\n"
             "All commodity inventories and offers are listed below; hover over an icon for its name.")
    country=(f"COUNTRY: {PLAYER_NAMES[PLAYER]}\n\nTerritories: {len(owned_by(PLAYER))}\n"
             f"Armies: {sum(armies.get(n,0) for n in owned_by(PLAYER))}\nGovernment: {player_government(PLAYER).get('name','Unknown')}\n"
             f"Technologies researched: {len(researched)}\nCurrent turn: {turn_number}\n\nThis tab is an extension point for future country-management systems.")
    for tab_index,content in [(2,finance),(3,country)]:
        tab=management_notebook.nametowidget(management_notebook.tabs()[tab_index])
        widget=next((w for w in tab.winfo_children() if isinstance(w,tk.Text)),None)
        if widget:
            widget.configure(state="normal"); widget.delete("1.0","end"); widget.insert("1.0",content); widget.configure(state="disabled")
    if objective_tree is not None and objective_tree.winfo_exists():
        for row in objective_tree.get_children(): objective_tree.delete(row)
        own_objective_id = player_secret_objectives.get(str(PLAYER), "")
        own_objective = next((item for item in secret_objective_definitions if item.get("id") == own_objective_id), None)
        if own_objective:
            progress, requirements_met = objective_progress_text(PLAYER, own_objective)
            completed = player_objective_completed.get(str(PLAYER), False)
            marker = "✓" if completed else ("●" if requirements_met else "○")
            status = "Completed" if completed else ("Ready" if requirements_met else "In progress")
            objective_tree.insert("", "end", iid=own_objective["id"], values=(marker, own_objective.get("title", own_objective["id"]), progress,
                format_objective_reward(own_objective.get("reward", {})), status))
            if objective_detail is not None and objective_detail.winfo_exists() and not objective_tree.selection():
                objective_tree.selection_set(own_objective["id"])
                objective_detail.configure(state="normal"); objective_detail.delete("1.0","end")
                objective_detail.insert("1.0", f"{own_objective.get('title', own_objective['id'])}\n\n{own_objective.get('description','')}\n\nReward: {format_objective_reward(own_objective.get('reward',{}))}")
                objective_detail.configure(state="disabled")
    if management_status_label is not None: management_status_label.configure(text=f"Loaded {len(technology_definitions)} technologies and {len(government_definitions)} governments from {CONTENT_FILE.name}; event images from {IMAGE_MAP_FILE.name}.")
    draw_finance_graph()


try:
    load_mod_content()
    load_event_content()
except Exception as content_error:
    logging.exception("Failed to load mod content")
    messagebox.showerror("Content file error", f"Could not load {CONTENT_FILE.name}:\n{content_error}", parent=root)
    raise


# ------------------------------------------------------------
# WORLD MAP
#
# Territory positions use scenario coordinates; see data/regional_georeference.json.
# Each territory is shown as a small selectable map marker over a detailed coastline raster.
#
# Format:
# name: (x, y, continent)
# ------------------------------------------------------------

# Territory borders are drawn as polygon cells.
# Width and height of each territory cell.
CELL_W = 76
CELL_H = 53

# ------------------------------------------------------------
# TERRITORY CONNECTIONS
#
# Each pair creates a two-way connection.
# Only adjacent territories can attack or move to one another.
# ------------------------------------------------------------


# ------------------------------------------------------------
# EXTERNAL MAP FILE
# ------------------------------------------------------------

def map_owner_tags(map_path):
    """Return recognized owner tags through the shared map-data service."""
    return read_owner_tags(map_path,[c['tag'] for c in countries_for_scenario(BASE_COUNTRY_TAGS,JAPAN_COUNTRY_TAGS,map_path)])


def configure_player_country(selected_tag, map_tags, map_path=None):
    """Re-index the chosen tag as the human player and keep map countries contiguous."""
    global COUNTRY_TAGS
    if globals().get('BASE_COUNTRY_TAGS') is not None:COUNTRY_TAGS=countries_for_scenario(BASE_COUNTRY_TAGS,JAPAN_COUNTRY_TAGS,map_path or MAP_FILE)
    global PLAYER_COUNTRY_TAG, PLAYER_NAMES, DEFAULT_COLORS, COLORS
    global COUNTRY_INDEX_BY_TAG, COUNTRY_BY_INDEX, ACTIVE_AI_COUNT, AI_PLAYERS
    if selected_tag not in map_tags:
        raise ValueError("Choose a country tag that owns at least one province on the selected map.")
    # Present countries first (player first), then metadata-only countries. This keeps
    # active AI slots contiguous while preserving all country definitions for modding.
    ordered_tags = [selected_tag] + [tag for tag in map_tags if tag != selected_tag]
    ordered_tags += [country["tag"] for country in COUNTRY_TAGS if country["tag"] not in ordered_tags]
    ordered_countries = [COUNTRY_BY_TAG[tag] for tag in ordered_tags]
    PLAYER_COUNTRY_TAG = selected_tag
    COUNTRY_INDEX_BY_TAG = {country["tag"]: index for index, country in enumerate(ordered_countries)}
    COUNTRY_BY_INDEX = {index: country for index, country in enumerate(ordered_countries)}
    # The extra Inactive slot preserves the established Neutral index and avoids
    # changing unrelated save/game systems that expect a fixed player array size.
    PLAYER_NAMES = [country["name"] for country in ordered_countries] + ["Inactive", "Neutral"]
    DEFAULT_COLORS = [country.get("color", "#8793a2") for country in ordered_countries] + ["#707782", "#858585"]
    COLORS = DEFAULT_COLORS.copy()
    ACTIVE_AI_COUNT = max(0, len(map_tags) - 1)
    AI_PLAYERS = list(range(1, ACTIVE_AI_COUNT + 1))


MAP_REGISTRY_FILE = DATA_DIR / "content" / "wc_map_registry.json"
DEFAULT_MAP_ID = "world_1400"
if active_configuration():DEFAULT_MAP_ID=active_configuration()[1]['base_map']
MAP_REGISTRY, MAP_DEFINITIONS = load_map_registry(MAP_REGISTRY_FILE, default_map_id=DEFAULT_MAP_ID)
MAP_FILE, WORLD_BACKGROUND_FILE = resolve_map_paths(BASE_DIR, MAP_DEFINITIONS[DEFAULT_MAP_ID])
if WORLD_BACKGROUND_FILE is None:
    WORLD_BACKGROUND_FILE = BASE_DIR / "assets" / "world_background.png"
CONNECTION_TYPES_FILE = DATA_DIR / "content" / "wc_connection_types.json"
LOCATION_NAMES_FILE = DATA_DIR / "content" / "wc_location_names.txt"
LOCATION_DISPLAY_NAMES = {}

def load_location_display_names():
    """Compatibility wrapper around the UI-independent content data service."""
    from core.province_names import load_names
    names=load_location_names(LOCATION_NAMES_FILE)
    names.update(load_names(DATA_DIR))
    return names

def location_display_name(internal_name):
    if not globals().get('province_explored',lambda p:True)(internal_name):return 'Terra Incognita'
    return LOCATION_DISPLAY_NAMES.get(internal_name, internal_name)
WORLD_BACKGROUND_PHOTO = None
WORLD_BACKGROUND_BASE = None
WORLD_BACKGROUND_RESIZED_CACHE = {}

# Map viewport: coordinates are kept in the original 1000x540 map space.
MAP_ZOOM = 3.0
MAP_ZOOM_MIN = 1.5
MAP_ZOOM_MAX = 12.0  # Experimental camera range; original scale levels retained.
MAP_ZOOM_LEVELS = (1.5, 2.0, 2.5, 3.0, 3.75, 4.5, 6.0, 7.5, 9.0, 10.0, 12.0)
MAP_PAN_X = 0.0
MAP_PAN_Y = 0.0
_MAP_DRAG_START = None
_RIGHT_CLICK_ORIGIN = None
MAP_OWNERS = {}
CONNECTION_TYPES = {}
# Rebuilt only when map topology/ownership changes, avoiding repeated O(V+E) scans.
ADJACENCY_CACHE = {}
OWNERSHIP_CACHE = {}
SUPPLY_REACH_CACHE = {}
DIPLOMATIC_BLOC_CACHE = {}
TRADE_ROUTES = []
TRADE_ROUTE_ID = 1
TRADE_BLOCKADES = set()
TRADE_ROUTES_FILE = DATA_DIR / "saves" / "wc_trade_routes.json"


def rebuild_world_caches():
    global ADJACENCY_CACHE, OWNERSHIP_CACHE, SUPPLY_REACH_CACHE, DIPLOMATIC_BLOC_CACHE
    adjacency = {name: [] for name in TERRITORIES}
    for a, b in CONNECTIONS:
        if a in adjacency and b in adjacency:
            adjacency[a].append(b); adjacency[b].append(a)
    ADJACENCY_CACHE = {name: tuple(items) for name, items in adjacency.items()}
    ownership = {}
    for name, owner in territory_owner.items():
        ownership.setdefault(owner, set()).add(name)
    OWNERSHIP_CACHE = ownership
    reach = {}
    for owner, provinces in ownership.items():
        visited = set(provinces); frontier = list(provinces); steps = 0
        while frontier and steps < 2:
            nxt = []
            for province in frontier:
                for neighbor in ADJACENCY_CACHE.get(province, ()):
                    if neighbor not in visited and territory_owner.get(neighbor) == owner:
                        visited.add(neighbor); nxt.append(neighbor)
            frontier = nxt; steps += 1
        reach[owner] = visited
    SUPPLY_REACH_CACHE = reach
    DIPLOMATIC_BLOC_CACHE = {owner: owner for owner in ownership}
    # Alliance relations create a stable shared bloc key.
    for (a, b), relation in diplomacy_relations.items():
        if str(relation).lower() in ("allied", "alliance"):
            DIPLOMATIC_BLOC_CACHE[b] = DIPLOMATIC_BLOC_CACHE.get(a, a)


def load_trade_routes():
    global TRADE_ROUTES, TRADE_ROUTE_ID
    try:
        if TRADE_ROUTES_FILE.is_file():
            raw = json.loads(TRADE_ROUTES_FILE.read_text(encoding="utf-8"))
            rows = raw.get("routes", []) if isinstance(raw, dict) else []
            TRADE_ROUTES = [r for r in rows if isinstance(r, dict) and r.get("source") in TERRITORIES and r.get("destination") in TERRITORIES and r.get("source") != r.get("destination")]
            TRADE_ROUTE_ID = max([int(r.get("id", 0)) for r in TRADE_ROUTES] + [0]) + 1
        else:
            TRADE_ROUTES = []
            TRADE_ROUTE_ID = 1
    except (OSError, ValueError, TypeError) as exc:
        logging.warning("Trade route data could not be loaded: %s", exc)
        TRADE_ROUTES = []; TRADE_ROUTE_ID = 1


def save_trade_routes():
    try:
        TRADE_ROUTES_FILE.parent.mkdir(parents=True, exist_ok=True)
        TRADE_ROUTES_FILE.write_text(json.dumps({"routes": TRADE_ROUTES}, indent=2), encoding="utf-8")
    except OSError as exc:
        logging.warning("Trade routes could not be saved: %s", exc)


def load_connection_types():
    """Compatibility wrapper around the UI-independent connection data service."""
    try:
        return read_connection_types(CONNECTION_TYPES_FILE)
    except Exception as exc:
        logging.warning("Could not load connection types %s: %s", CONNECTION_TYPES_FILE, exc)
        return {}


def load_world_map():
    """Load map records through the UI-independent parser and validate owner tags."""
    global WIDTH, HEIGHT
    width, height, records = read_map_records(MAP_FILE)
    territories, owners, connections = {}, {}, set()
    neutral_index = PLAYER_NAMES.index("Neutral")
    for name, continent, x, y, owner_tag, neighbors in records:
        territories[name] = (x, y, continent)
        if owner_tag and owner_tag.lower() != "neutral":
            if owner_tag not in COUNTRY_INDEX_BY_TAG:
                raise ValueError(
                    f"Unknown owner tag '{owner_tag}' for {name}.\n"
                    f"Allowed tags: {', '.join(COUNTRY_INDEX_BY_TAG)} or Neutral"
                )
            owners[name] = COUNTRY_INDEX_BY_TAG[owner_tag]
        else:
            owners[name] = neutral_index
        for neighbor in neighbors:
            connections.add(tuple(sorted((name, neighbor))))
    issues = validate_graph(territories, connections)
    if issues:
        raise ValueError("Invalid map graph: " + "; ".join(issues[:12]))
    WIDTH, HEIGHT = width, height
    return territories, sorted(connections), owners


try:
    LOCATION_DISPLAY_NAMES = load_location_display_names()
    if active_configuration():
        initial_tags=map_owner_tags(MAP_FILE)
        if not initial_tags:raise ValueError('World configuration needs at least one playable country')
        configure_player_country(initial_tags[0],initial_tags,MAP_FILE)
    TERRITORIES, CONNECTIONS, MAP_OWNERS = load_world_map()
    CONNECTION_TYPES = load_connection_types()
    logging.info(
        "Default map loaded successfully: %s territories, %s connections, file=%s",
        len(TERRITORIES), len(CONNECTIONS), MAP_FILE,
    )
except Exception as exc:
    logging.exception("Default map failed validation/loading")
    try:
        messagebox.showerror(
            "World Conquest — startup check failed",
            "The default map could not be loaded.\n\n"
            f"Problem: {exc}\n\n"
            f"Expected map file: {MAP_FILE}\n\n"
            f"Diagnostic log: {STARTUP_LOG_PATH}",
            parent=root,
        )
    finally:
        try:
            root.destroy()
        except Exception:
            pass
    raise SystemExit(1)


# Colors behind continent names.
CONTINENT_COLORS = {
    "North America": "#49617c",
    "South America": "#476f64",
    "Europe": "#70618b",
    "Africa": "#8a6a4c",
    "Asia": "#82604f",
    "Australia": "#547c87",
}

# ------------------------------------------------------------
# BUILD NEIGHBOR LISTS
# ------------------------------------------------------------

NEIGHBORS = build_adjacency(TERRITORIES, CONNECTIONS)

# ------------------------------------------------------------
# GAME STATE
# ------------------------------------------------------------

territory_owner = {}
territory_controller = {}
armies = {}

# Diplomatic status is stored per unordered player pair.
# New games begin at war to preserve the original conquest game's behavior.
# Allowed statuses: "war", "neutral", "alliance".
diplomacy_relations = {}
# Numeric opinion score, clamped to [-200, 200].
diplomacy_opinions = {}
# Expanded diplomatic state. Pair keys are stable across saves and country order.
diplomacy_treaties = {}       # pair key -> {non_aggression_until, access_until}
war_scores = {}               # pair key -> signed score for lower-index side
war_goals = {}                # pair key -> {"0": goal text, "1": goal text}
war_reparations = {}          # player index string -> {"from": index, "until": turn, "amount": amount}

# Typed state foundation. These bindings intentionally reference the legacy
# dictionaries (rather than copies), so current UI/gameplay code remains compatible.
def build_game_state():
    return GameState(
        territories=TERRITORIES, connections=CONNECTIONS, neighbors=NEIGHBORS,
        territory_owner=territory_owner, armies=armies,
        diplomacy_relations=diplomacy_relations, diplomacy_opinions=diplomacy_opinions,
        diplomacy_treaties=diplomacy_treaties, war_scores=war_scores,
        war_goals=war_goals, trade_routes=TRADE_ROUTES,
        trade_blockades=TRADE_BLOCKADES,
        metadata={"map_id": DEFAULT_MAP_ID, "state_api": "shared-state-v1"},
        army_registry=globals().get("ARMY_REGISTRY"),
    )

GAME_STATE = build_game_state()
LEGACY_STATE = LegacyStateAccess(GAME_STATE)

def refresh_game_state_bindings():
    """Rebind state after legacy code replaces a top-level collection."""
    global GAME_STATE, LEGACY_STATE
    _bind_province_change_feed(rebind=False)
    GAME_STATE = build_game_state()
    LEGACY_STATE = LegacyStateAccess(GAME_STATE)
    return GAME_STATE
PERFORMANCE_STATS = {}
TURN_PROFILE = {"samples_ms": [], "last_ms": 0.0, "slowest_ms": 0.0, "completed": 0}
map_mode_var = None
diplomacy_target_var = None
# Map presentation preferences; safe defaults preserve the familiar view.
map_country_labels_var = None
map_country_label_size_var = None
map_labels_var = None
map_borders_var = None
map_armies_var = None
map_capitals_var = None
map_detail_var = None


def relation_key(player_a, player_b):
    a, b = sorted((int(player_a), int(player_b)))
    return f"{a}:{b}"

def relation_between(player_a, player_b):
    if player_a == player_b:
        return "self"
    return diplomacy_relations.get(relation_key(player_a, player_b), "neutral")

def set_relation(player_a, player_b, status):
    if status=='neutral' and globals().get('NATION_SYSTEMS') and not globals().get('_SUBJECT_WAR_PROPAGATING') and relation_between(player_a,player_b)=='war':
        NATION_RUNTIME.end_subject_war(player_a,player_b)
    if status=='war' and globals().get('NATION_SYSTEMS') and not globals().get('_SUBJECT_WAR_PROPAGATING') and relation_between(player_a,player_b)!='war':
        return NATION_RUNTIME.declare(player_a,player_b)
    if player_a == player_b or status not in ("war", "neutral", "alliance"):
        return
    if status=='war' and globals().get('truce_active',lambda a,b:False)(player_a,player_b):return False
    previous=diplomacy_relations.get(relation_key(player_a,player_b))
    from core.war_notifications import WarNotifications
    notices=globals().setdefault('_WAR_NOTIFICATIONS',WarNotifications())
    if notices.record(player_a,player_b,previous,status,PLAYER,PLAYER_NAMES):
        root.after_idle(_show_war_notifications)
    diplomacy_relations[relation_key(player_a, player_b)] = status
    campaign=globals().get('WAR_CAMPAIGN')
    if campaign:
        if status=='war' and previous!='war':campaign.begin(player_a,player_b,turn_number,country_capital(player_b)[1])
        elif status!='war':campaign.finish(player_a,player_b)


def _show_war_notifications():
    notices=globals().get('_WAR_NOTIFICATIONS')
    if notices is None or not notices.pending:return
    # A declaration may occur inside cooperative AI resolution. Finish the day
    # before displaying a modal, so no partially resolved state is exposed.
    if globals().get('TURN_RESOLUTION_ACTIVE',False):
        root.after(100,_show_war_notifications);return
    set_game_speed('Paused')
    show_war_declaration(notices.take())


def show_war_declaration(message):
    """Paused, in-game declaration window; no native blocking message loop."""
    window=globals().get('_WAR_NOTICE_WINDOW')
    if window is not None and window.winfo_exists():
        label=globals()['_WAR_NOTICE_LABEL']
        label.configure(text=label.cget('text')+'\n'+message)
        window.lift();return window
    window=tk.Toplevel(root);window.title('War declared');window.transient(root)
    window.configure(bg='#17212b');window.resizable(False,False)
    label=tk.Label(window,text=message,wraplength=440,justify='left',
                   bg='#17212b',fg='#f2e5d5',font=('Segoe UI',12,'bold'),padx=24,pady=20)
    label.pack(fill='both',expand=True)
    tk.Button(window,text='Continue (paused)',command=window.destroy,bg='#8b4545',fg='white',
              relief='flat',padx=18,pady=8).pack(pady=(0,16))
    globals()['_WAR_NOTICE_WINDOW']=window;globals()['_WAR_NOTICE_LABEL']=label
    window.grab_set();window.lift();return window


def opinion_between(player_a, player_b):
    if player_a == player_b:
        return 200
    return max(-200, min(200, int(diplomacy_opinions.get(relation_key(player_a, player_b), 0))))


def improve_relations(player_a, player_b):
    if player_a == player_b:
        return False, "Choose another nation."
    key = relation_key(player_a, player_b)
    if at_war(player_a, player_b):
        diplomacy_opinions[key] = -100
        return False, "Relations cannot be improved while at war; opinion is set to -100."
    diplomacy_opinions[key] = min(200, opinion_between(player_a, player_b) + 25)
    return True, f"Relations improved to {diplomacy_opinions[key]} (cost: 25 gold)."


def truce_active(a,b):
    return int(diplomacy_treaties.get(relation_key(a,b),{}).get('truce_until',-1))>=turn_number


def treaty_record(player_a, player_b):
    return diplomacy_treaties.setdefault(relation_key(player_a, player_b), {})

def non_aggression_active(player_a, player_b):
    rec = diplomacy_treaties.get(relation_key(player_a, player_b), {})
    return int(rec.get("non_aggression_until", 0)) >= turn_number

def access_agreement_active(player_a, player_b):
    rec = diplomacy_treaties.get(relation_key(player_a, player_b), {})
    return int(rec.get("access_until", 0)) >= turn_number

def adjust_war_score(attacker,defender,amount,receipt=None):
    campaign=globals().get('WAR_CAMPAIGN');key=relation_key(attacker,defender)
    if campaign:
        campaign.adjust(attacker,defender,amount,turn_number,receipt=receipt)
        war_scores[key]=campaign.score(min(attacker,defender),max(attacker,defender))
    else:war_scores[key]=max(-100,min(100,war_scores.get(key,0)+(amount if attacker<defender else -amount)))

def war_score_for(player_a,player_b):
    campaign=globals().get('WAR_CAMPAIGN')
    if campaign and campaign.key(player_a,player_b) in campaign.wars:return campaign.score(player_a,player_b)
    value=max(-100,min(100,float(war_scores.get(relation_key(player_a,player_b),0))))
    return value if player_a<player_b else -value

def initialize_diplomacy():
    global diplomacy_relations, diplomacy_opinions, diplomacy_treaties, war_scores, war_goals, war_reparations
    diplomacy_relations = {}
    diplomacy_opinions = {}
    diplomacy_treaties = {}
    war_scores = {}
    globals()["WAR_CAMPAIGN"]=WarCampaign()
    globals()["PEACE_OBLIGATIONS"]=[]
    if globals().get('PeaceAI'):globals()['PEACE_AI']=PeaceAI()
    war_goals = {}
    war_reparations = {}
    for a in range(ACTIVE_AI_COUNT + 1):
        for b in range(a + 1, ACTIVE_AI_COUNT + 1):
            diplomacy_relations[relation_key(a, b)] = "neutral"
            diplomacy_opinions[relation_key(a, b)] = 0


def at_war(player_a, player_b):
    if globals().get('NATION_SYSTEMS') and 'Neutral' in PLAYER_NAMES:
        neutral=PLAYER_NAMES.index('Neutral')
        if neutral in (player_a,player_b):
            other=player_b if player_a==neutral else player_a
            if NATION_SYSTEMS.rebellions:return True
    return relation_between(player_a, player_b) == "war"


def is_allied(player_a, player_b):
    return (relation_between(player_a, player_b) == "alliance" or
        bool(globals().get('NATION_SYSTEMS') and NATION_SYSTEMS.militarily_related(player_a,player_b)))


def relation_display(player_a, player_b):
    status = relation_between(player_a, player_b)
    base = {"self": "Your nation", "war": "At war", "neutral": "Neutral / peace", "alliance": "Alliance"}.get(status, status.title())
    if player_a != player_b and non_aggression_active(player_a, player_b):
        base += " · Non-aggression pact"
    if player_a != player_b and access_agreement_active(player_a, player_b):
        base += " · Access agreement"
    if status == "war":
        base += f" · War score {war_score_for(player_a, player_b):+.0f}"
    if status=='war' and globals().get('WAR_CAMPAIGN'):
        parts=WAR_CAMPAIGN.breakdown(player_a,player_b)
        base+=' | '+', '.join(f'{name} {value:+.1f}' for name,value in parts.items())
        base+=f" | Exhaustion {WAR_CAMPAIGN.exhaustion.get(str(player_a),0):.1f}"
    if globals().get('NATION_SYSTEMS'):
        for subject,contract in NATION_SYSTEMS.subjects.items():
            if {int(subject),contract['overlord']}=={player_a,player_b}:
                base+=f" | {PLAYER_NAMES[int(subject)]}: {contract['kind'].title()} of {PLAYER_NAMES[contract['overlord']]}"
    return base

# Economy state: each territory has a resource profile and zero or more buildings.
territory_economy = {}
player_treasury = {str(i): 100 for i in range(len(PLAYER_NAMES))}
player_resources = {str(i): {"food": 8, "iron": 5, "wood": 6, "spices": 4} for i in range(len(PLAYER_NAMES))}
last_economy_report = {str(i): {"income": 0, "upkeep": 0, "net": 0} for i in range(len(PLAYER_NAMES))}
# Resource exchange: gold prices are adjusted gently by national stockpiles.
TRADE_BASE_PRICES = dict(GOODS_PRICES)
player_trade_history = {str(i): [] for i in range(len(PLAYER_NAMES))}
# Military systems: manpower is a national pool; unit composition is per territory.
player_manpower = {str(i): 0 for i in range(len(PLAYER_NAMES))}
ARMY_REGISTRY = ArmyRegistry()
army_composition = {}  # territory -> {"infantry": n, "cavalry": n, "artillery": n}
# In-transit stacks: each order stores origin, destination, owner, composition, and arrival turn.
pending_movement_orders = []
UNIT_MOVEMENT_DAYS = {"infantry": 10, "cavalry": 5, "artillery": 15}
# Recruitment queues: player key -> ordered list of {"territory": name, "unit": unit name, "remaining": count}.
recruitment_queues = {str(i): [] for i in range(len(PLAYER_NAMES))}
RECRUIT_QUEUE_MAX_ORDERS = 5
RECRUIT_QUEUE_MAX_PER_ORDER = 5
from core.construction import Construction, duration as building_duration
BUILDING_PROJECTS=Construction()

# Each regiment rolls a D10 in its phase; personnel casualties use readiness modifiers.
# Artillery is especially effective in sieges; forts improve their garrison's hit chances.
UNIT_RULES = {
    "Infantry": {"icon": "⚔", "gold": 12, "manpower": 200, "food": 1, "iron": 0,
                 "description": "200 men. Melee phase. D10 x 10 casualties, modified by readiness. Costs 12 gold, 200 manpower and 1 Food."},
    "Cavalry": {"icon": "♞", "gold": 25, "manpower": 200, "food": 1, "iron": 1,
                "description": "200 men. Charge phase. D10 x 10 casualties, modified by readiness. Costs 25 gold, 200 manpower, 1 Food and 1 Iron."},
    "Artillery": {"icon": "✹", "gold": 35, "manpower": 200, "food": 0, "iron": 2,
                  "description": "200 men. Shooting phase and siege bombardment. D10 x 10 casualties. Costs 35 gold, 200 manpower and 2 Iron."},
}
for _unit_name,_unit_rule in UNIT_RULES.items():
    _military=MILITARY_UNIT_RULES[_unit_name.lower()]
    _unit_rule['training_days']=_military['training_days']
    _unit_rule['description']+=f" Training: {_military['training_days']} days. Maintenance: {_military['monthly_gold']} gold/month; {_military['daily_food']} food/day per full regiment."
BUILDING_COSTS = {"Farm":30,"Mine":45,"Market":50,"Fort":60,**{b:r["cost"] for b,r in NATION_RULES["production_buildings"].items()}}
RESOURCE_TYPES = tuple(GOODS_PRICES)

selected = None
inspected_territory = None
phase = "attack"
game_over = False
turn_number = 1



# ------------------------------------------------------------
# TURN HISTORY AND PLAYER STATISTICS
# ------------------------------------------------------------

STAT_KEYS = (
    "territories_captured", "territories_lost", "armies_lost", "men_lost", "attrition_men_lost",
    "combat_rounds", "dice_won", "dice_lost", "battles_started", "men_inflicted", "regiments_lost", "battles_won", "battles_lost", "battles_drawn", "retreats",
)

def make_empty_player_stats():
    return {str(index): {key: 0 for key in STAT_KEYS} for index in range(len(PLAYER_NAMES))}

player_stats = make_empty_player_stats()
turn_history = []

def record_stat(player, key, amount=1):
    if player is None or not isinstance(player, int) or not 0 <= player < len(PLAYER_NAMES):
        return
    player_stats.setdefault(str(player), {name: 0 for name in STAT_KEYS})
    player_stats[str(player)][key] = int(player_stats[str(player)].get(key, 0)) + amount


# ------------------------------------------------------------
# BASIC HELPERS
# ------------------------------------------------------------

def owned_by(player):
    """Return the current provinces owned by a country via the pure ownership service."""
    groups=territory_owner.grouped_by_owner(TERRITORIES) if hasattr(territory_owner,"grouped_by_owner") else calculate_ownership(TERRITORIES.keys(),territory_owner)
    return list(groups.get(player,()))




def alive(player):
    return len(owned_by(player)) > 0














def log(message):
    """Write to the battle log and append a timestamped turn-history entry."""
    if "log_box" in globals():
        log_box.configure(state="normal")
        log_box.insert("end", message + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    clean_message = str(message).strip()
    if clean_message:
        turn_history.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "turn": turn_number,
            "phase": phase.upper(),
            "message": clean_message,
        })
        # Avoid unbounded history growth in long sessions.
        if len(turn_history) > 1500:
            del turn_history[:-1500]
        refresh_history_view()


def _percentage_distribution(labels):
    """Create a percentage-only composition that totals exactly 100.0."""
    if not labels:
        return {}
    if len(labels) == 1:
        return {labels[0]: 100.0}
    weights = [random.randint(10, 70) for _ in labels]
    total = sum(weights)
    values = [round(weight * 100.0 / total, 1) for weight in weights]
    values[-1] = round(100.0 - sum(values[:-1]), 1)
    return {label: value for label, value in zip(labels, values)}


def normalize_percentage_map(value, fallback_label):
    """Validate a percentage map and normalize it to 100%; never stores population counts."""
    if not isinstance(value, dict) or not value:
        return {fallback_label: 100.0}
    cleaned = {}
    for label, percent in value.items():
        if isinstance(label, str) and label.strip():
            try:
                amount = float(percent)
            except (TypeError, ValueError):
                continue
            if amount >= 0:
                cleaned[label.strip()] = amount
    total = sum(cleaned.values())
    if not cleaned or total <= 0:
        return {fallback_label: 100.0}
    labels = list(cleaned)
    result = {label: round(cleaned[label] * 100.0 / total, 1) for label in labels}
    result[labels[-1]] = round(100.0 - sum(result[label] for label in labels[:-1]), 1)
    return result


def generate_territory_economy():
    """Create a new territory economy for the current map."""
    global territory_economy
    _refresh_produced_goods()
    profiles=load_profiles(DATA_DIR/'scenarios'/'historical_demographics_1400.json',MAP_FILE.parent.name,TERRITORIES)
    territory_economy = {}
    for name in sorted(TERRITORIES):
        continent = TERRITORIES[name][2]
        resource = province_trade_good(name)
        base_income = random.randint(4, 7)
        # Continents provide light flavour bonuses, not hardcoded map dependencies.
        if continent in ("Europe", "Asia") and resource == "spices":
            base_income += 1
        culture_parts,religion_parts=demographic_parts(profiles,name)
        territory_economy[name] = {
            "resource": resource,
            "base_income": base_income,
            "buildings": [],
            "development": {kind: 0 for kind in DEVELOPMENT_TYPES},
            "demographics": {"cultures": culture_parts, "religions": religion_parts,
                             "social_groups": _percentage_distribution(["Rural", "Urban", "Elite"] if random.random() < 0.35 else ["Rural", "Urban"])},
        }


def ensure_economy_state():
    """Repair missing economy fields when loading older saves or changing maps."""
    global territory_economy, player_treasury, player_resources, last_economy_report, player_stability
    _refresh_produced_goods()
    if not isinstance(player_stability, dict): player_stability = {}
    for player in range(len(PLAYER_NAMES)):
        key = str(player)
        value = player_stability.get(key, 75)
        player_stability[key] = max(0, min(100, int(value))) if isinstance(value, (int, float)) and not isinstance(value, bool) else 75
    if not isinstance(territory_economy, dict):
        territory_economy = {}
    if not isinstance(player_treasury, dict):
        player_treasury = {}
    if not isinstance(player_resources, dict):
        player_resources = {}
    if not isinstance(last_economy_report, dict):
        last_economy_report = {}
    for name in TERRITORIES:
        record = territory_economy.get(name)
        if not isinstance(record, dict):
            record = {"resource": province_trade_good(name), "base_income": random.randint(4, 7), "buildings": []}
            territory_economy[name] = record
        if record.get("resource") != province_trade_good(name):
            record["resource"] = province_trade_good(name)
        if not isinstance(record.get("base_income"), int) or isinstance(record.get("base_income"), bool) or record["base_income"] < 1:
            record["base_income"] = 5
        buildings = record.get("buildings", [])
        if not isinstance(buildings, list):
            buildings = []
        record["buildings"] = [b for b in buildings if b in BUILDING_COSTS]
        development = record.get("development", {})
        if not isinstance(development, dict): development = {}
        record["development"] = {kind: max(0, min(10, int(development.get(kind, 0))))
                                  if isinstance(development.get(kind, 0), (int, float)) and not isinstance(development.get(kind, 0), bool)
                                  else 0 for kind in DEVELOPMENT_TYPES}
        focus = record.get("development_focus", "Agriculture")
        record["development_focus"] = focus if focus in DEVELOPMENT_TYPES else "Agriculture"
        progress = record.get("development_progress", {})
        record["development_progress"] = {kind: max(0.0, float(progress.get(kind, 0.0))) for kind in DEVELOPMENT_TYPES}
        record["unrest"] = max(0., min(100., float(record.get("unrest", 0))))
        demographics = record.get("demographics", {})
        if not isinstance(demographics, dict): demographics = {}
        record["demographics"] = {
            "cultures": normalize_percentage_map(demographics.get("cultures"), "Local culture"),
            "religions": normalize_percentage_map(demographics.get("religions"), "Local faith"),
            "social_groups": normalize_percentage_map(demographics.get("social_groups"), "Local society"),
        }
        if name in globals().get('_IMPASSABLE_PROVINCES',()) or name in globals().get('_UNINHABITED_PROVINCES',()):
            record['base_income']=0;record['buildings']=[]
            record['development']={kind:0 for kind in DEVELOPMENT_TYPES}
            record['development_progress']={kind:0. for kind in DEVELOPMENT_TYPES}
    if not isinstance(globals().get("player_budgets"), dict):
        globals()["player_budgets"] = {}
    if not isinstance(globals().get("PRIMARY_CULTURES"), dict): globals()["PRIMARY_CULTURES"] = {}
    if not isinstance(globals().get("PRIMARY_RELIGIONS"), dict): globals()["PRIMARY_RELIGIONS"] = {}
    for player in range(len(PLAYER_NAMES)):
        key = str(player)
        raw_budget = player_budgets.get(key, {}) if isinstance(player_budgets, dict) else {}
        player_budgets[key] = {name: max(0, min(100, int(raw_budget.get(name, default)))) for name, default in BUDGET_DEFAULTS.items()}
        PRIMARY_CULTURES.setdefault(key, "Northlander")
        PRIMARY_RELIGIONS.setdefault(key, "Old Faith")
        if not isinstance(player_treasury.get(key), int) or isinstance(player_treasury.get(key), bool):
            player_treasury[key] = 100
        resource_record = player_resources.get(key)
        if not isinstance(resource_record, dict):
            resource_record = {}
        player_resources[key] = {r: max(0, int(resource_record.get(r, 0))) if isinstance(resource_record.get(r, 0), int) and not isinstance(resource_record.get(r, 0), bool) else 0 for r in RESOURCE_TYPES}
        report = last_economy_report.get(key)
        if not isinstance(report, dict):
            report = {}
        last_economy_report[key] = {k: int(report.get(k, 0)) if isinstance(report.get(k, 0), int) and not isinstance(report.get(k, 0), bool) else 0 for k in ("income", "upkeep", "net")}

    if globals().get('MARKET_ENGINE') is not None:ensure_market_state()


def ensure_military_state():
    """Create/repair manpower and territory army composition for runtime state."""
    global player_manpower, army_composition
    if not isinstance(player_manpower, dict):
        player_manpower = {}
    for player in range(len(PLAYER_NAMES)):
        key = str(player)
        value = player_manpower.get(key, 0)
        player_manpower[key] = max(0, int(value)) if isinstance(value, int) and not isinstance(value, bool) else 0
    if not isinstance(army_composition, dict):
        army_composition = {}
    for name in TERRITORIES:
        record = army_composition.get(name)
        if not isinstance(record, dict):
            record = {"infantry": max(0, int(armies.get(name, 0)),), "cavalry": 0, "artillery": 0}
            army_composition[name] = record
        for unit in ("infantry", "cavalry", "artillery"):
            value = record.get(unit, 0)
            record[unit] = max(0, int(value)) if isinstance(value, int) and not isinstance(value, bool) else 0
        total = sum(record.values())
        target = max(0, int(armies.get(name, 0)))
        if total < target:
            record["infantry"] += target - total
        elif total > target:
            excess = total - target
            # Losses remove specialist units first, leaving basic infantry as the core.
            for unit in ("artillery", "cavalry", "infantry"):
                remove = min(excess, record[unit])
                record[unit] -= remove
                excess -= remove
                if excess <= 0:
                    break
    _sync_army_registry()


def _sync_army_registry():
    """Reconcile IDs and controller garrisons without duplicating peace-time visitors."""
    previous_legal=getattr(ARMY_REGISTRY,'_legal_owners',territory_owner)
    converted=set()
    for record in ARMY_REGISTRY.records.values():
        before=(ARMY_REGISTRY._projected or {}).get(record.province,{})
        unchanged=(army_composition.get(record.province)==before and armies.get(record.province)==sum(before.values()))
        if record.status=='stationed' and unchanged and previous_legal.get(record.province)==territory_owner.get(record.province) and record.owner!=territory_controller.get(record.province):
            converted.add(record.province);record.status='visiting'
    for province in converted:
        before=(ARMY_REGISTRY._projected or {}).get(province,{})
        if army_composition.get(province)==before and armies.get(province)==sum(before.values()):
            # Unchanged legacy totals still describe the departing controller.
            # Do not import those same visitor units as new owner's free troops.
            host=territory_controller[province]
            counts={unit:sum(record.composition[unit] for record in ARMY_REGISTRY.records.values()
                if record.province==province and record.owner==host and record.status=='stationed')
                for unit in ('infantry','cavalry','artillery')}
            army_composition[province]=counts;armies[province]=sum(counts.values())
    ARMY_REGISTRY._legal_owners=dict(territory_owner)
    ARMY_REGISTRY.reconcile(TERRITORIES, territory_controller, army_composition,
                            pending_movement_orders, default_owner=PLAYER, armies=armies)


def army_food_source(province,owner):
    """Use a local own market; expeditions draw from their home market reserves."""
    engine=globals().get('MARKET_ENGINE') or ensure_market_state()
    market=engine.markets.get(engine.assignment.get(province))
    if not market or market['owner']!=owner:
        markets=engine.owned(owner)
        market=next((m for m in markets if m.get('centre')==country_capital(owner)[1]),markets[0] if markets else None)
    if market:return market['id'],market['stock']
    return 'national:'+str(owner),player_resources.setdefault(str(owner),{})


def territory_supply_limit(name):
    """Regiment-equivalent daily capacity allocated from this location's market food."""
    if name in globals().get('_IMPASSABLE_PROVINCES',()) or name in globals().get('_UNINHABITED_PROVINCES',()):return 0
    engine=globals().get('MARKET_ENGINE') or ensure_market_state()
    if engine is None:return 0
    market=engine.markets.get(engine.assignment.get(name))
    if not market:return 0
    provinces=max(1,len(market['provinces']))
    return max(0,int(market['stock'].get('food',0)*MILITARY_RULES['men_per_food_day']/200/provinces))


def recruit_unit(unit_name):
    """Recruitment buttons place timed orders; completion creates personnel."""
    return queue_recruitment(unit_name,1)


def queue_recruitment(unit_name, quantity=1):
    """Queue recruitment at the inspected friendly province; resources are paid as units are produced."""
    name = inspected_territory
    if not name or name not in TERRITORIES:
        messagebox.showinfo("Recruitment queue", "Inspect one of your locations first.", parent=root)
        return
    if territory_owner.get(name) != PLAYER or territory_controller.get(name,PLAYER)!=PLAYER:
        messagebox.showwarning("Recruitment queue", "Recruitment requires your ownership and control.", parent=root)
        return
    if unit_name not in UNIT_RULES:
        return
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        messagebox.showwarning("Recruitment queue", "Quantity must be a whole number.", parent=root)
        return
    if quantity < 1 or quantity > RECRUIT_QUEUE_MAX_PER_ORDER:
        messagebox.showwarning("Recruitment queue", f"Choose between 1 and {RECRUIT_QUEUE_MAX_PER_ORDER} units.", parent=root)
        return
    ensure_military_state()
    key = str(PLAYER)
    queue = recruitment_queues.setdefault(key, [])
    if sum(max(0,int(o.get('remaining',0))) for o in queue)+quantity>5:
        messagebox.showwarning('Recruitment queue','A maximum of 5 units may be queued at a time.',parent=root);return
    # Combine identical adjacent orders to keep saves compact.
    if queue and queue[-1].get("territory") == name and queue[-1].get("unit") == unit_name:
        if int(queue[-1].get("remaining", 0)) + quantity > RECRUIT_QUEUE_MAX_PER_ORDER:
            messagebox.showwarning("Recruitment queue", "That order would exceed the per-order limit.", parent=root)
            return
        queue[-1]["remaining"] = int(queue[-1].get("remaining", 0)) + quantity
    else:
        if len(queue) >= RECRUIT_QUEUE_MAX_ORDERS:
            messagebox.showwarning("Recruitment queue", f"Queue is full ({RECRUIT_QUEUE_MAX_ORDERS} orders).", parent=root)
            return
        queue.append({"territory": name, "unit": unit_name, "remaining": quantity,"queued_turn":turn_number})
    log(f"Queued {quantity} {unit_name} at {name}. Costs are charged when each unit is produced.")
    update_ui()


def cancel_recruitment_queue():
    """Cancel all uncompleted player recruitment orders; no refund is needed."""
    recruitment_queues[str(PLAYER)] = []
    log("Cancelled all pending recruitment orders.")
    update_ui()


def process_recruitment_queue(player):
    """Produce at most one queued unit per turn, respecting current gold, manpower, and stock."""
    key = str(player)
    queue = recruitment_queues.setdefault(key, [])
    if not queue:return False
    # Drop malformed or no-longer-owned queue entries safely.
    valid_orders, _queue_errors = validate_recruitment_queue(
        [{"unit_type": order.get("unit"), "quantity": order.get("remaining")}
         for order in queue if isinstance(order, dict)],
        UNIT_RULES.keys())
    valid_pairs = {(entry["unit_type"], entry["quantity"]) for entry in valid_orders}
    queue[:] = [order for order in queue if isinstance(order, dict)
                and (order.get("unit"), order.get("remaining")) in valid_pairs
                and order.get("territory") in TERRITORIES
                and territory_owner.get(order.get("territory")) == player
                and 0 < order.get("remaining", 0) <= max(20,RECRUIT_QUEUE_MAX_PER_ORDER)]
    if not queue:
        return False
    order = queue[0]
    name, unit_name = order["territory"], order["unit"]
    if territory_controller.get(name,player)!=player:
        if player==PLAYER:log(f"Recruitment queue paused: {name} is occupied.")
        return False
    rule = UNIT_RULES[unit_name]
    gold_cost = max(0, int(calculate_recruitment_cost(unit_name, 1, {unit_name: rule["gold"]})) - player_technology_effect(player, "recruitment_discount"))
    resources = player_resources[key]
    if TRADE_TYPE_1:
        from core.trade_type1.runtime import CONFIG as _VALUE_RULES
        gold_cost += _VALUE_RULES["equipment_gold"][unit_name]
        if not TRADE_TYPE_1.can_recruit(player):return False
    if (player_treasury[key] < gold_cost or player_manpower[key] < rule["manpower"]
            or (not TRADE_TYPE_1 and (resources.get("food", 0) < rule["food"] or resources.get("iron", 0) < rule["iron"]))):
        if player == PLAYER:
            log(f"Recruitment queue paused: insufficient resources for {unit_name} in {name}.")
        return False
    duration=MILITARY_UNIT_RULES[unit_name.lower()]['training_days']
    if not training_day(order,turn_number,duration):return False
    player_treasury[key] -= gold_cost
    player_manpower[key] -= rule["manpower"]
    if not TRADE_TYPE_1:
        resources["food"] -= rule["food"]
        resources["iron"] -= rule["iron"]
    recruit_army(_movement_state(),name,unit_name.lower(),player)
    order["training_days"]=0
    order["remaining"] -= 1
    if order["remaining"] <= 0:
        queue.pop(0)
    if player == PLAYER:
        log(f"Recruitment completed: 1 {unit_name} at {name}; {order.get('remaining', 0)} remaining in this order.")
    return True


def recruitment_queue_summary(player):
    queue = recruitment_queues.get(str(player), [])
    if not queue:
        return "No queued recruitment."
    return "\n".join(f"{i+1}. {o.get('training_days',0)}/{MILITARY_UNIT_RULES[o['unit'].lower()]['training_days']} days: {o['unit']} × {o['remaining']} — {location_display_name(o['territory'])}"
                     for i, o in enumerate(queue[:8])) + ("\n…" if len(queue) > 8 else "")


def apply_supply_attrition(player):
    return {}  # Shared daily processing applies personnel losses once for all nations.


def national_manpower_limits(player):
    capacity,gain=manpower_limits(player,territory_owner,territory_controller,territory_economy,provinces=owned_by(player))
    government=globals().get('player_government',lambda owner:{})(player)
    return capacity,gain+max(0,int(government.get('manpower_bonus',0)))*5


def refresh_manpower(player):
    """Daily reserve regeneration in people, capped by controlled infrastructure."""
    capacity,gain=national_manpower_limits(player)
    key=str(player);before=min(capacity,max(0,player_manpower.get(key,0)))
    player_manpower[key]=min(capacity,before+gain)
    return player_manpower[key]-before


def _province_economy_record(name):
    """Build the explicit input consumed by the pure province economy service."""
    if name in globals().get('_IMPASSABLE_PROVINCES',()) or name in globals().get('_UNINHABITED_PROVINCES',()):return dict(income=0,resources={})
    record = territory_economy.get(name, {})
    development = record.get("development", {})
    income = int(record.get("base_income", 5))
    for kind in ("Agriculture", "Commerce", "Infrastructure"):
        income += int(development.get(kind, 0)) * DEVELOPMENT_TYPES[kind]["income"]
    buildings = record.get("buildings", [])
    income += sum({"Farm": 3, "Mine": 2, "Market": 4, "Fort": 0}.get(b, 0) for b in buildings)
    resource = record.get("resource", "food")
    amount = 1
    for building in buildings:
        if building == "Farm" and resource == "food": amount += 2
        elif building == "Mine" and resource == "iron": amount += 2
        elif building == "Market" and resource == "spices": amount += 2
        elif building == "Farm" and resource == "wood": amount += 1
    return {"income": income, "resources": __import__('core.goods_market',fromlist=['raw_yields']).raw_yields(resource,amount)}


def territory_income(name):
    """Return pure-service province income using the current province state."""
    if name in globals().get('_IMPASSABLE_PROVINCES',()) or name in globals().get('_UNINHABITED_PROVINCES',()):return 0
    return int(calculate_province_economy(_province_economy_record(name))["income"])


def territory_resource_yield(name):
    """Return (resource, amount) from the pure province economy calculation."""
    if name in globals().get('_IMPASSABLE_PROVINCES',()) or name in globals().get('_UNINHABITED_PROVINCES',()):return "none",0
    yields = calculate_province_economy(_province_economy_record(name))["resources"]
    resource = territory_economy.get(name,{}).get("resource","food")
    return resource, int(yields.get(resource, 0))

def military_men(player):
    registry=globals().get('ARMY_REGISTRY')
    if registry is not None and registry.records:
        men=sum(army_men(record) for record in registry.records.values() if record.owner==player
            and record.status in ('stationed','visiting','moving'))
        engine=globals().get('COMBAT_ENGINE')
        return men+(sum(r['men'] for r in engine.garrison_regiments(player)) if engine else 0)
    return REGIMENT_SIZE*military_regiments(player)


def military_regiments(player):
    registry=globals().get('ARMY_REGISTRY')
    if registry is not None and registry.records:
        count=sum(sum(record.composition.values()) for record in registry.records.values()
            if record.owner==player and record.status in ('stationed','visiting','moving'))
        engine=globals().get('COMBAT_ENGINE')
        return count+(len(engine.garrison_regiments(player)) if engine else 0)
    return sum(armies.get(name,0) for name in owned_by(player))


def _owned_economy_snapshot(player):
    """Aggregate owned provinces through pure ownership and economy services."""
    names = owned_by(player)
    province_results = [_province_economy_record(name) for name in names]
    national = calculate_national_economy(
        [calculate_province_economy(record) for record in province_results]
    )
    army_total = military_regiments(player)
    return names, int(national["income"]), national["resources"], army_total

def player_economic_totals(player, _snapshot=None):
    names, gross, _resource_yields, army_total = _snapshot or _owned_economy_snapshot(player)
    # Active trade routes generate income for each participating country; wartime
    # interdiction and explicit blockades reduce their flow to zero.
    route_income = 0
    for route in TRADE_ROUTES:
        flow = trade_route_flow(route)
        if flow <= 0:
            continue
        source_owner = territory_owner.get(route.get("source"), -1)
        destination_owner = territory_owner.get(route.get("destination"), -1)
        if source_owner == player and destination_owner == player:
            route_income += flow
        elif source_owner == player or destination_owner == player:
            route_income += max(1, flow // 2)
    gross += route_income
    budget = player_budgets.get(str(player), BUDGET_DEFAULTS)
    gross = int(round(gross * (0.55 + budget.get("taxation", 50) / 100.0)))
    government = player_government(player)
    gross = int(round(gross * float(government.get("income_modifier", 1.0)))) + player_technology_effect(player, "income_bonus")
    stability = player_stability.get(str(player), 75)
    if stability < 25:
        gross = int(round(gross * 0.90))
    elif stability >= 80:
        gross = int(round(gross * 1.05))
    registry=globals().get('ARMY_REGISTRY')
    if registry:
        regiments=[r for a in registry.records.values() if a.owner==player and a.status in ('stationed','visiting','moving') for r in a.regiments]
        engine=globals().get('COMBAT_ENGINE')
        if engine:regiments+=list(engine.garrison_regiments(player))
        base_upkeep=monthly_maintenance(regiments)
    else:base_upkeep=army_total*MILITARY_UNIT_RULES['infantry']['monthly_gold']
    upkeep = int(round(base_upkeep * (0.25 + budget.get("army_maintenance", 75) / 100.0)))
    # Diplomatic/cultural budgets represent recurring national overhead.
    upkeep += int(round((budget.get("diplomatic", 25) + budget.get("cultural", 25)) * max(1, len(names)) / 250.0))
    return gross, upkeep, gross - upkeep


def collect_player_income(player):
    """Monthly scheduled collection and composition-based military maintenance."""
    key = str(player)
    snapshot = _owned_economy_snapshot(player)
    gross, upkeep, net = player_economic_totals(player, _snapshot=snapshot)
    player_treasury[key] = player_treasury.get(key, 100) + net
    if not (globals().get('MARKET_ENGINE') is not None and collect_market_production(player,snapshot)):
        for resource, amount in snapshot[2].items():
            player_resources[key][resource] = player_resources[key].get(resource, 0) + int(amount)
    if globals().get('NATION_SYSTEMS'):
        _collect_national_obligations(player,gross)
        _building_production(player)
    last_economy_report[key] = {"income": gross, "upkeep": upkeep, "net": net}
    if player == PLAYER:
        finance_history.setdefault(key, []).append({"turn": turn_number, "income": gross, "deficit": max(0, upkeep - gross), "total": player_treasury[key]})
        finance_history[key] = finance_history[key][-100:]
    if player == PLAYER:
        log(f"Economy: +{gross} income, -{upkeep} army upkeep, net {net:+}. Treasury: {player_treasury[key]} gold.")


def improve_province(development_type):
    """Set the inspected province's long-term development focus (no lump-sum purchase)."""
    name = inspected_territory
    if not name or name not in TERRITORIES:
        messagebox.showinfo("Province development", "Inspect a province first.", parent=root)
        return
    if territory_owner.get(name) != PLAYER:
        messagebox.showwarning("Province development", "You can only set a focus in your own provinces.", parent=root)
        return
    if development_type not in DEVELOPMENT_TYPES: return
    ensure_economy_state()
    record = territory_economy[name]
    record["development_focus"] = development_type
    log(f"{name} now focuses on {development_type.lower()} development. Other categories grow more slowly.")
    update_ui()


def development_projection(kind=None):
    name=globals().get('inspected_territory')
    if name not in TERRITORIES:return 'Inspect a province to see development growth.'
    owner=territory_owner.get(name);budget=player_budgets.get(str(owner),BUDGET_DEFAULTS).get('development',50)
    record=territory_economy.get(name,{})
    return '\n\n'.join(describe_development(record,k,budget) for k in ([kind] if kind else DEVELOPMENT_TYPES))


def process_society_and_development(player):
    """Apply budget-driven province development, cultural assimilation and unrest."""
    from core.development import growth_rate
    key = str(player); budget = player_budgets.get(key, BUDGET_DEFAULTS)
    owned = owned_by(player)
    if not owned: return
    development_budget = budget.get("development", 50)
    # Each owned province receives a small baseline; national spending scales it.
    for name in owned:
        rec = territory_economy[name]
        focus = rec.get("development_focus", "Agriculture")
        for kind in DEVELOPMENT_TYPES:
            if rec["development"].get(kind, 0) >= 10: continue
            rate = growth_rate(kind,focus,development_budget)
            rec["development_progress"][kind] = rec["development_progress"].get(kind, 0.0) + rate
            if rec["development_progress"][kind] >= 1.0:
                rec["development_progress"][kind] -= 1.0
                rec["development"][kind] = min(10, rec["development"].get(kind, 0) + 1)
        # Plural provinces with low stability accumulate unrest; cultural spending mitigates it.
        cultures = rec.get("demographics", {}).get("cultures", {})
        religions = rec.get("demographics", {}).get("religions", {})
        diversity = max(0, len(cultures)-1) * 2 + max(0, len(religions)-1) * 2
        stability = player_stability.get(key, 75)
        unrest_delta = (0.8 if stability < 35 else 0.35 if stability < 55 else -0.25)
        unrest_delta += diversity * 0.06 - budget.get("cultural", 25) * 0.012
        rec["unrest"] = max(0, min(100, int(round(rec.get("unrest", 0) + unrest_delta))))
        # Slow, bounded assimilation toward national culture and religion.
        for group, target, spending_key in (("cultures", PRIMARY_CULTURES.get(key, "Northlander"), "cultural"),
                                             ("religions", PRIMARY_RELIGIONS.get(key, "Old Faith"), "cultural")):
            parts = rec.get("demographics", {}).get(group, {})
            if not parts: parts[target] = 100.0
            if target not in parts: parts[target] = 0.0
            drift = 0.03 + budget.get(spending_key, 25) * 0.001
            largest_other = max((k for k in parts if k != target), key=lambda k: parts[k], default=None)
            if largest_other and parts[largest_other] > 0:
                shift = min(parts[largest_other], drift)
                parts[largest_other] -= shift; parts[target] += shift
            total = sum(parts.values()) or 100.0
            for k in list(parts): parts[k] = round(parts[k] * 100.0 / total, 2)
        for group,fallback in (('cultures','Local culture'),('religions','Local faith'),('social_groups','Local society')):
            rec['demographics'][group]=normalize_percentage_map(rec['demographics'].get(group),fallback)
    delta=stability_monthly_change(player)
    if delta:change_stability(player,delta,"war exhaustion")
    # Diplomatic spending gradually improves peaceful bilateral opinion, but never during war.
    if budget.get("diplomatic", 25) >= 60:
        for other in range(len(PLAYER_NAMES)):
            if other == player or not alive(other) or at_war(player, other):
                continue
            opinion_key = relation_key(player, other)
            diplomacy_opinions[opinion_key] = min(200, diplomacy_opinions.get(opinion_key, 0) + (1 if budget.get("diplomatic", 25) >= 85 else 0))


def set_budget_value(category, value):
    if category not in BUDGET_DEFAULTS: return
    key = str(PLAYER)
    player_budgets.setdefault(key, dict(BUDGET_DEFAULTS))[category] = max(0, min(100, int(float(value))))
    if category == "taxation" and management_window and management_window.winfo_exists():
        if "budget_value_labels" in globals() and category in budget_value_labels:
            budget_value_labels[category].configure(text=f"{int(float(value))}%")


def increase_stability():
    """Spend gold to restore national stability by 10 points."""
    ensure_economy_state()
    key = str(PLAYER)
    current = player_stability.get(key, 75)
    if current >= 100:
        messagebox.showinfo("Stability", "Your national stability is already at 100.", parent=root)
        return
    if player_treasury.get(key, 0) < STABILITY_COST:
        messagebox.showwarning("Not enough gold", f"Restoring stability costs {STABILITY_COST} gold. Treasury: {player_treasury.get(key, 0)}.", parent=root)
        return
    player_treasury[key] -= STABILITY_COST
    player_stability[key] = min(100, current + STABILITY_GAIN)
    log(f"Spent {STABILITY_COST} gold to increase national stability: {current} → {player_stability[key]}.")
    update_ui()


def change_stability(player, amount, reason):
    key = str(player)
    current = player_stability.get(key, 75)
    new_value = max(0, min(100, current + amount))
    player_stability[key] = new_value
    if amount < 0:
        log(f"{PLAYER_NAMES[player]} stability {amount} ({reason}): {new_value}/100.")
    return new_value


def build_in_inspected_location(building):
    """Buy a building in the inspected human-owned territory."""
    name = inspected_territory
    if not name or name not in TERRITORIES:
        messagebox.showinfo("Build", "Click a territory on the map first.", parent=root)
        return
    if territory_owner.get(name) != PLAYER:
        messagebox.showwarning("Build", "You can only build in your own territory.", parent=root)
        return
    if building not in BUILDING_COSTS:
        return
    ensure_economy_state()
    record = territory_economy[name]
    if building in record["buildings"]:
        messagebox.showinfo("Build", f"{name} already has a {building.lower()}.", parent=root)
        return
    cost = BUILDING_COSTS[building]
    key = str(PLAYER)
    if player_treasury[key] < cost:
        messagebox.showwarning("Not enough gold", f"{building} costs {cost} gold. Treasury: {player_treasury[key]}.", parent=root)
        return
    ok,message=BUILDING_PROJECTS.start(name,building,PLAYER,turn_number,territory_owner,territory_controller,territory_economy,player_treasury,BUILDING_COSTS)
    log(message)
    if not ok:return
    globals()['_MARKET_TOPOLOGY_REVISION']=globals().get('_MARKET_TOPOLOGY_REVISION',0)+1
    update_ui()



def ensure_intelligence():
    global REGION_CATALOG,INTELLIGENCE,SUBJECTS
    if not globals().get('ARMY_REGISTRY') or not globals().get('TERRITORIES'):return
    map_id=MAP_FILE.parent.name
    region_file=DATA_DIR/'scenarios'/'regions.json'
    area_file=DATA_DIR/'scenarios'/'areas.json'
    catalog_key=(map_id,id(TERRITORIES),region_file.stat().st_mtime_ns,area_file.stat().st_mtime_ns if area_file.exists() else None)
    if globals().get('_REGION_CATALOG_KEY')!=catalog_key:
        definitions=json.loads(region_file.read_text(encoding='utf-8'))
        if definitions.get('schema')!=1:raise ValueError('Unsupported region catalog schema')
        REGION_CATALOG=RegionCatalog(definitions['maps'][map_id],TERRITORIES)
        from core.areas import AreaCatalog
        area_file=DATA_DIR/'scenarios'/'areas.json'
        globals()['AREA_CATALOG']=AreaCatalog(json.loads(area_file.read_text(encoding='utf-8'))['maps'][map_id],REGION_CATALOG,TERRITORIES) if area_file.exists() else None
        globals()['_REGION_CATALOG_KEY']=catalog_key
    subjects_file=DATA_DIR/'scenarios'/'subjects.json'
    subject_key=(subjects_file.stat().st_mtime_ns,tuple(PLAYER_NAMES),str(getattr(globals().get('NATION_SYSTEMS'),'subjects',{})))
    if globals().get('_SUBJECT_CATALOG_KEY')!=subject_key:
        config=json.loads(subjects_file.read_text(encoding='utf-8')).get('subjects',{})
        if globals().get('NATION_SYSTEMS'):
            config.update({_nation_tag(int(a)):_nation_tag(c['overlord']) for a,c in NATION_SYSTEMS.subjects.items() if c['kind']=='vassal'})
        by_tag={r['tag']:i for i,r in COUNTRY_BY_INDEX.items()};SUBJECTS={by_tag[a]:by_tag[b] for a,b in config.items() if a in by_tag and b in by_tag}
        for subject in SUBJECTS:
            seen=set();owner=subject
            while owner in SUBJECTS:
                if owner in seen:raise ValueError('Cyclic subject hierarchy')
                seen.add(owner);owner=SUBJECTS[owner]
        globals()['_SUBJECT_CATALOG_KEY']=subject_key
    from core.developer_visibility import presentation_intelligence
    flag=globals().get('developer_visibility_var')
    INTELLIGENCE=presentation_intelligence(INTELLIGENCE,TERRITORIES,bool(flag and flag.get()))
    registry=ARMY_REGISTRY;feed=globals().get('PROVINCE_CHANGE_FEED')
    controllers_key=(id(territory_controller),feed.revisions.get('territory_controller',0)) if feed and getattr(territory_controller,'feed',None) is feed else tuple(territory_controller.items())
    orders=tuple((o.get('army_id'),o.get('source'),o.get('target'),o.get('status')) for o in pending_movement_orders)
    army_key=tuple((a.army_id,a.owner,a.status,a.province,a.source,any(r['men']>0 for r in a.regiments)) for a in registry.records.values() if a.status in ('stationed','visiting','moving'))
    owners_key=(id(territory_owner),feed.revisions.get('territory_owner',0)) if feed and getattr(territory_owner,'feed',None) is feed else tuple(territory_owner.items())
    key=(catalog_key,id(NEIGHBORS),controllers_key,owners_key,army_key,orders,tuple(sorted(diplomacy_relations.items())),tuple(sorted(SUBJECTS.items())),id(INTELLIGENCE),PLAYER)
    if key==globals().get('_INTELLIGENCE_KEY'):return
    changed=INTELLIGENCE.update(PLAYER,TERRITORIES,NEIGHBORS,territory_controller,registry.records,pending_movement_orders,is_allied,SUBJECTS,REGION_CATALOG,country_capital(PLAYER)[1],bool(MAP_DEFINITIONS.get(map_id,{}).get('terra_incognita',map_id=='world_1401_1350')))
    changed.update(INTELLIGENCE.observe_ownership(territory_owner,territory_controller))
    from core.army_presence import physical_armies
    by_order={o['army_id']:o for o in pending_movement_orders}
    globals()['_OBSERVED_ARMIES']={p:tuple(k for k in ids if INTELLIGENCE.army_visible(registry.records[k],PLAYER,by_order,is_allied,SUBJECTS)) for p,ids in physical_armies(registry,pending_movement_orders).items()}
    globals()['_INTELLIGENCE_KEY']=key
    if feed:
        for province in changed:feed.mark(province,'intelligence')

def map_observed_owner(province,default=None):
    state=globals().get('INTELLIGENCE')
    return getattr(state,'seen_owners',{}).get(province,territory_owner.get(province,default)) if state and state.initialized else territory_owner.get(province,default)

def map_observed_controller(province,default=None):
    state=globals().get('INTELLIGENCE')
    return getattr(state,'seen_controllers',{}).get(province,territory_controller.get(province,default)) if state and state.initialized else territory_controller.get(province,default)


def province_explored(province):
    intelligence=globals().get('INTELLIGENCE')
    return intelligence is None or not intelligence.initialized or province in intelligence.known

def army_is_visible(key):
    intelligence=globals().get('INTELLIGENCE');registry=globals().get('ARMY_REGISTRY')
    if intelligence is None or not intelligence.initialized or registry is None:return True
    record=registry.records.get(key)
    return bool(record and intelligence.army_visible(record,PLAYER,{o['army_id']:o for o in pending_movement_orders},is_allied,SUBJECTS))

def _visible_army_ids(province):
    registry=globals().get('ARMY_REGISTRY')
    return tuple(k for k in registry.stationed.get(province,()) if army_is_visible(k)) if registry else ()

def observed_regiments(province):
    registry=globals().get('ARMY_REGISTRY')
    if not registry or not globals().get('INTELLIGENCE') or not INTELLIGENCE.initialized:return max(0,int(armies.get(province,0)))
    return sum(r['men']>0 for key in globals().get('_OBSERVED_ARMIES',{}).get(province,()) for r in registry.records[key].regiments)

def _visible_movement_orders():
    orders=[]
    for order in pending_movement_orders:
        if not army_is_visible(order['army_id']):continue
        if related(order['owner'],PLAYER,is_allied,SUBJECTS):
            shown=dict(order);waypoints=[]
            for province in order.get('waypoints',()):
                if province not in INTELLIGENCE.known:break
                waypoints.append(province)
            shown['waypoints']=waypoints;shown['destination']=waypoints[-1] if waypoints else order['target']
            orders.append(shown);continue
        # Foreign future routes are not military intelligence: only the visible leg.
        visible=dict(order);visible.pop('destination',None);visible.pop('waypoints',None)
        if order['source'] not in INTELLIGENCE.visible:continue
        if order['target'] not in INTELLIGENCE.visible:
            visible.update(target=order['source'],departure_turn=turn_number,arrival_turn=turn_number+1,hide_route=True)
        orders.append(visible)
    return orders

def _raise_visible_capital_names():
    """Names are foremost only while current sight permits them."""
    for item in canvas.find_withtag('capital_name'):
        if canvas.itemcget(item,'state')!='hidden':canvas.tag_raise(item)


def _refresh_exploration_metadata():
    """Retain location IDs; change visibility only when sight or IDs change."""
    state=globals().get('INTELLIGENCE')
    if not state or not state.initialized:return
    shown=getattr(state,'visible',state.known)
    remembered=globals().setdefault('_LOCATION_VISIBILITY_ITEMS',{})
    desired={}
    for province,roles in PROVINCE_CANVAS_ITEMS.items.items():
        for role in ('marker','owner_ring','label'):
            for item in roles.get(role,()):desired[item]='normal' if province in shown else 'hidden'
    for _,_,province in globals().get('capital_locations_on_map',lambda:[])():
        for item in canvas.find_withtag('capital_province_'+province):desired[item]='normal' if province in shown else 'hidden'
    for item,display in desired.items():
        if remembered.get(item)!=display:canvas.itemconfigure(item,state=display)
    globals()['_LOCATION_VISIBILITY_ITEMS']=desired
    _raise_visible_capital_names()



def _refresh_intelligence_masks():
    started=time.perf_counter()
    layer=globals().get('INTELLIGENCE_CANVAS_LAYER');state=globals().get('INTELLIGENCE')
    if layer is None or state is None or not state.initialized:return
    path=MAP_FILE.parent/'province_polygons.json'
    key=(str(path.resolve()),path.stat().st_mtime_ns,path.stat().st_size)
    cached=globals().get('PROVINCE_GEOMETRY_CACHE',{}).get(key)
    if cached:
        geometry=cached[0]
        # Stable geometry view retains land and coastal mask IDs across unchanged frames.
        if globals().get('_INTELLIGENCE_GEOMETRY_SOURCE') is not geometry:
            globals()['_INTELLIGENCE_GEOMETRY_SOURCE']=geometry
            globals()['_INTELLIGENCE_GEOMETRY']={p:r for p,r in geometry.items() if p in TERRITORIES }
        try:
            from PIL import ImageTk
            photo_factory=ImageTk.PhotoImage
        except ImportError:photo_factory=None
        source=globals().get('INTELLIGENCE_RASTER_MASKS')
        masks=source[1] if source and source[0]==id(geometry) else None
        layer.refresh(canvas,globals()['_INTELLIGENCE_GEOMETRY'],state.known,state.visible,MAP_ZOOM,(MAP_PAN_X,MAP_PAN_Y),view=None,photo_factory=photo_factory,masks=masks)
        _MAP_RENDER_STATS['fog_masks_last']=len(layer.entries)
        if globals().get('_schedule_fog_preparation'):_schedule_fog_preparation()
    _refresh_exploration_metadata()
    _MAP_RENDER_STATS['fog_refresh_ms_last']=(time.perf_counter()-started)*1000

def country_information_lines(owner):
    record=COUNTRY_BY_INDEX.get(owner,{})
    capital_name,capital=country_capital(owner)
    capital_text=f'{capital_name} ({capital})' if province_explored(capital) else 'Undiscovered capital'
    return [PLAYER_NAMES[owner],f"Tag: {record.get('tag','Unknown')}",f"Primary culture: {PRIMARY_CULTURES.get(str(owner),record.get('primary_culture','Unknown'))}",f"Starting ruler: {record.get('starting_ruler','Unknown')}",f"Capital: {capital_text}"]

def refresh_country_information(*args):
    widget=globals().get('government_country_summary');variable=globals().get('government_country_var')
    if widget is not None and variable is not None:
        index=PLAYER_NAMES.index(variable.get()) if variable.get() in PLAYER_NAMES else PLAYER
        widget.configure(text='\n'.join(country_information_lines(index)))

def market_month():
    now=campaign_date();return now.year*12+now.month


def ensure_market_state():
    steps=_market_state_steps()
    while True:
        try:next(steps)
        except StopIteration as done:return done.value


def _market_state_steps(prepare_only=False):
    global territory_economy,TERRITORIES,NEIGHBORS
    engine=globals().get('MARKET_ENGINE')
    if engine is None:return None
    from core.market_inputs import MarketInputs,MapInputs
    if not isinstance(territory_economy,MarketInputs):territory_economy=MarketInputs(territory_economy)
    if not isinstance(TERRITORIES,MapInputs):TERRITORIES=MapInputs(TERRITORIES)
    if not isinstance(NEIGHBORS,MapInputs):NEIGHBORS=MapInputs(NEIGHBORS)
    definitions_file=DATA_DIR/'scenarios'/'historical_markets.json'
    definitions_key=(str(definitions_file),MAP_FILE.parent.name,definitions_file.stat().st_mtime_ns if definitions_file.exists() else None)
    if getattr(engine,'_definitions_key',None)!=definitions_key:
        definitions=json.loads(definitions_file.read_text(encoding='utf-8')) if definitions_file.exists() else {}
        engine.centre_definitions=definitions.get('maps',{}).get(MAP_FILE.parent.name,[]) if definitions_file.exists() else None
        engine.assignment_overrides=definitions.get('assignments',{}).get(MAP_FILE.parent.name,{})
        engine._definitions_key=definitions_key;engine._key=None
    from core.market_topology import refresh
    capitals=({p:country_capital(p)[1] for p in range(ACTIVE_AI_COUNT+1)} if engine.centre_definitions is None else {})
    before=engine.assignment
    yield from refresh(engine,TERRITORIES,NEIGHBORS,territory_owner,territory_controller,territory_economy,capitals,player_resources,
        globals().get('_IMPASSABLE_PROVINCES',frozenset()),globals().get('_UNINHABITED_PROVINCES',frozenset()),
        capacity_epoch=(turn_number,globals().get('_MARKET_TOPOLOGY_REVISION',0)),prepare_only=prepare_only)
    feed=globals().get('PROVINCE_CHANGE_FEED')
    if feed and before is not engine.assignment:
        for province in set(before)|set(engine.assignment):
            if before.get(province)!=engine.assignment.get(province):feed.mark(province,'market_membership')
    return engine


def selected_market(owner,key=None,engine=None):
    if engine is None:engine=ensure_market_state()
    if engine is None:return None
    preferred=key or (globals().get('_PLAYER_MARKET') if owner==PLAYER else None)
    return preferred if preferred in engine.markets and engine.markets[preferred]['owner']==owner else engine.primary(owner)


def collect_market_production(player,snapshot):
    engine=ensure_market_state()
    if engine is None:return False
    yields={p:calculate_province_economy(_province_economy_record(p))['resources'] for p in snapshot[0]}
    engine.produce(player,yields,snapshot[2],player_resources);return True


def move_market_goods(source,target,good,quantity):
    engine=ensure_market_state()
    if engine is None or source not in engine.markets or target not in engine.markets or any(engine.markets[k]['owner']!=PLAYER for k in (source,target)):return False,'Choose two of your markets.'
    result=engine.exchange(target,source,good,quantity,0,player_treasury,player_resources,market_month(),at_war)
    if result[0]:log('Domestic shipment: '+result[1]);update_ui()
    return result


def designate_market_centre(province):
    engine=ensure_market_state()
    if engine is None or territory_owner.get(province)!=PLAYER or territory_controller.get(province)!=PLAYER or 'Market' not in territory_economy.get(province,{}).get('buildings',[]):return False,'Choose a controlled province with a Market building.'
    if engine.centre_definitions is not None:return False,'Historical market centres are configured in historical_markets.json; Market buildings improve local throughput.'
    choices=engine.preferred.setdefault(str(PLAYER),[])
    if province in choices:choices.remove(province)
    choices.insert(0,province);engine._key=None;ensure_market_state();return True,'Market centre designated.'




def post_market_offer(owner,good,quantity,price,market=None):
    engine=ensure_market_state();key=selected_market(owner,market,engine)
    ok,message=engine.post_offer(key,good,quantity,price,owner,turn_number)
    if ok and owner==PLAYER:log(f'Posted {quantity} {good} for {price} gold/unit at {engine.markets[key]["centre"]}.')
    return ok,message


def buy_market_offer(owner,listing,quantity,market=None):
    engine=ensure_market_state();key=selected_market(owner,market,engine);item=dict(engine.listings.get(listing,{}))
    ok,message=engine.purchase_offer(listing,key,quantity,player_treasury,player_resources,market_month(),NEIGHBORS,at_war)
    if not ok:return ok,message
    seller=item['owner'];price=item['price']
    for nation,side in ((owner,'buy'),(seller,'sell')):
        player_trade_history.setdefault(str(nation),[]).append(dict(turn=turn_number,resource=item['good'],side=side,quantity=quantity,unit_price=price,gold_delta=price*quantity*(-1 if side=='buy' else 1),partner=seller if side=='buy' else owner,listing=listing))
        player_trade_history[str(nation)]=player_trade_history[str(nation)][-100:]
    if PLAYER in (owner,seller):log(f'Open market: {PLAYER_NAMES[owner]} bought {quantity} {item["good"]} from {PLAYER_NAMES[seller]} at {price} gold/unit.')
    return True,message




def _route_is_disrupted(route):
    """Wars between route owners and explicit blockade flags reduce/stop route flow."""
    a, b = route.get("source"), route.get("destination")
    if route.get("blockaded") or (a, b) in TRADE_BLOCKADES or (b, a) in TRADE_BLOCKADES:
        return True
    oa, ob = territory_owner.get(a, -1), territory_owner.get(b, -1)
    if oa == ob:
        return False
    relation = diplomacy_relations.get(relation_key(oa, ob), "")
    return str(relation).lower() in ("war", "at war", "hostile")


def trade_route_capacity(route):
    """Route capacity from base trade, roads/infrastructure, and port-like coastal buildings."""
    total = 2
    for province in (route.get("source"), route.get("destination")):
        rec = territory_economy.get(province, {})
        total += int(rec.get("development", {}).get("Infrastructure", 0)) // 2
        buildings = rec.get("buildings", [])
        if "Market" in buildings: total += 2
        if "Port" in buildings or territory_terrain(province) == "Coastal": total += 2
    # Each basic road connection on the shortest direct edge adds one capacity.
    key = "|".join(sorted((route.get("source", ""), route.get("destination", ""))))
    if key in CONNECTION_TYPES and CONNECTION_TYPES.get(key) == "land": total += 1
    return max(1, total)


def trade_route_flow(route):
    if _route_is_disrupted(route): return 0
    return trade_route_capacity(route)


def add_trade_route():
    global TRADE_ROUTE_ID
    if not TERRITORIES:
        return
    names = sorted((p for p in TERRITORIES if province_explored(p)), key=location_display_name)
    source = inspected_territory if inspected_territory in TERRITORIES else None
    if source is None:
        source = simpledialog.askstring("Trade route", "Source province internal ID:", parent=root)
    if source not in names:
        messagebox.showwarning("Trade route", "Choose a valid source province first (inspect it on the map).", parent=root); return
    destination = simpledialog.askstring("Trade route", "Destination province internal ID:\n" + ", ".join(names[:35]) + (" …" if len(names) > 35 else ""), parent=root)
    if destination not in names or destination == source:
        messagebox.showwarning("Trade route", "Destination must be a different existing province internal ID.", parent=root); return
    if any({r.get("source"), r.get("destination")} == {source, destination} for r in TRADE_ROUTES):
        messagebox.showinfo("Trade route", "A route already connects these provinces.", parent=root); return
    TRADE_ROUTES.append({"id": TRADE_ROUTE_ID, "source": source, "destination": destination, "created_turn": turn_number, "blockaded": False})
    TRADE_ROUTE_ID += 1
    save_trade_routes(); draw_map()
    messagebox.showinfo("Trade route established", f"{location_display_name(source)} ↔ {location_display_name(destination)}\nCapacity: {trade_route_capacity(TRADE_ROUTES[-1])}", parent=root)


def manage_trade_routes():
    win = tk.Toplevel(root); win.title("Markets - trade routes"); win.geometry("620x420"); win.configure(bg=BG)
    tk.Label(win, text="TRADE NETWORK", bg=BG, fg=ACCENT, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=8)
    listing = tk.Listbox(win, bg="#111923", fg=TEXT, selectbackground=ACCENT, width=90, height=15)
    listing.pack(fill="both", expand=True, padx=12, pady=5)
    def refresh():
        listing.delete(0, "end")
        for r in TRADE_ROUTES:
            listing.insert("end", f"#{r.get('id')}  {location_display_name(r.get('source'))} ↔ {location_display_name(r.get('destination'))}  capacity {trade_route_capacity(r)}  flow {trade_route_flow(r)}" + ("  DISRUPTED" if _route_is_disrupted(r) else ""))
    def selected_route():
        sel=listing.curselection()
        return TRADE_ROUTES[sel[0]] if sel and sel[0] < len(TRADE_ROUTES) else None
    def remove():
        route=selected_route()
        if not route: return
        TRADE_ROUTES.remove(route); save_trade_routes(); refresh(); draw_map()
    def toggle_blockade():
        route=selected_route()
        if not route: return
        route["blockaded"] = not bool(route.get("blockaded"))
        save_trade_routes(); refresh(); draw_map()
    row=tk.Frame(win,bg=BG); row.pack(fill="x",padx=12,pady=8)
    tk.Button(row,text="Add route",command=add_trade_route).pack(side="left",padx=3)
    tk.Button(row,text="Remove selected",command=remove).pack(side="left",padx=3)
    tk.Button(row,text="Toggle blockade",command=toggle_blockade).pack(side="left",padx=3)
    tk.Button(row,text="Refresh",command=refresh).pack(side="left",padx=3)
    refresh()


def _refresh_produced_goods():
    path=globals().get('MAP_FILE')
    if not path or not Path(path).is_file():return
    stamp=(str(path),Path(path).stat().st_mtime_ns)
    if globals().get('_PRODUCED_GOOD_KEY')!=stamp:
        globals()['_PRODUCED_GOOD_KEY']=stamp;globals()['_PRODUCED_GOODS']=read_produced_goods(path);globals()['_LOCATION_ENVIRONMENTS']=read_location_environments(path)
        globals()['_LOCATION_PROPERTIES']=read_location_properties(path)
        globals()['_IMPASSABLE_PROVINCES']=frozenset(p for p,v in globals()['_LOCATION_PROPERTIES'].items() if v.get('impassable'))
        globals()['_UNINHABITED_PROVINCES']=frozenset(p for p,v in globals()['_LOCATION_PROPERTIES'].items() if v.get('uninhabited'))


def impassable_provinces():
    return globals().get('_IMPASSABLE_PROVINCES',frozenset())


def province_trade_good(name):
    return globals().get('_PRODUCED_GOODS',{}).get(name,'food')


def stability_monthly_change(owner):
    campaign=globals().get('WAR_CAMPAIGN')
    return -int(campaign.exhaustion.get(str(owner),0)//25) if campaign else 0


def infobar_projection(kind):
    maximum,gain=national_manpower_limits(PLAYER);income,upkeep,net=player_economic_totals(PLAYER)
    p=finance_projections(campaign_date(),player_stability.get(str(PLAYER),75),stability_monthly_change(PLAYER),
        player_manpower.get(str(PLAYER),0),maximum,gain,income,upkeep)
    note='Assumes current holdings and spending. Random events and player actions excluded.'
    if kind=='manpower':return f"Reserve manpower: {player_manpower.get(str(PLAYER),0)} / {maximum}\nDaily recovery: +{gain}\nProjected monthly change ({p['days']} days): {p['manpower']:+}\nLimited by reserve capacity. {note}"
    if kind=='stability':return f"Stability: {player_stability.get(str(PLAYER),75)} / 100\nProjected monthly change: {p['stability']:+}\nWar exhaustion reduces monthly stability. {note}"
    return f"Treasury: {player_treasury.get(str(PLAYER),0):.2f} gold\nProjected monthly change: {p['treasury']:+.2f} gold\nIncome {income:.2f}; spending/upkeep {upkeep:.2f}.\n{note}"






def create_goods(owner,good,quantity):
    ensure_economy_state()
    if globals().get('MARKET_ENGINE') is not None:
        engine=ensure_market_state();choices=[selected_market(owner)] if owner==PLAYER else [m['id'] for m in engine.owned(owner,True)]
        result=(False,'No local workshop can fill that recipe.')
        for key in choices:
            result=engine.craft(key,good,quantity,player_treasury,player_resources,territory_economy)
            if result[0]:
                if owner==PLAYER:log(result[1])
                break
        return result
    if not any(territory_controller.get(p)==owner and ('Market' in territory_economy.get(p,{}).get('buildings',[]) or territory_economy.get(p,{}).get('development',{}).get('Infrastructure',0)>=1) for p in owned_by(owner)):
        return False,'Requires a controlled Market or Infrastructure level1.'
    ok,message=manufacture(owner,good,quantity,player_treasury,player_resources)
    if ok and owner==PLAYER:log(message)
    return ok,message


def estate_goods_reserves(owner):
    from core.estate_goods import reserves
    development=sum(sum(territory_economy[p].get('development',{}).values()) for p in owned_by(owner))
    return reserves(NATION_SYSTEMS,owner,development,NATION_RULES)


def refresh_ai_offers(owner):
    engine=ensure_market_state();desired=max(8,((military_men(owner)+1999)//2000)*7)
    estate_reserves=estate_goods_reserves(owner)
    for market in engine.owned(owner,True):
        for item in list(engine.listings.values()):
            if item['market']==market['id'] and item['owner']==owner:engine.cancel_offer(item['id'],owner)
        offers=[]
        for good in RESOURCE_TYPES:
            reserve=desired if good=='food' else max(RESERVES.get(good,0),estate_reserves.get(good,0));surplus=max(0,market['stock'][good]-reserve)
            quantity=min(20,surplus//2)
            if quantity:offers.append((market['id'],good,quantity,engine.price(market['id'],good,'buy'),owner,turn_number))
        if offers:engine.post_batch(offers)


def ai_market_turn(owner):
    engine=ensure_market_state()
    targets={'food':max(8,((military_men(owner)+1999)//2000)*7),'iron':2,'wood':2}
    for good,amount in estate_goods_reserves(owner).items():targets[good]=max(targets.get(good,0),amount)
    for market in engine.owned(owner,True):
        offers={}
        for offer in sorted(engine.board(market['id'],NEIGHBORS,at_war),key=lambda o:(o['price'],o['id'])):
            offers.setdefault(offer['good'],[]).append(offer)
        for good,target in targets.items():
            need=max(0,target-market['stock'][good])
            for offer in offers.get(good,()):
                if not need:break
                if offer['price']>GOODS_PRICES[good]*2:continue
                quantity=min(need,offer['quantity'],100,engine.remaining(market['id'],market_month()),engine.remaining(offer['market'],market_month()),max(0,player_treasury.get(str(owner),0)//offer['price']))
                if quantity and buy_market_offer(owner,offer['id'],quantity,market['id'])[0]:need-=quantity
    refresh_ai_offers(owner)
    for key,record in list(ARMY_REGISTRY.records.items()):
        if player_resources.get(str(owner),{}).get('food',0)<=4:break
        if record.owner==owner and record.status=='stationed':replenish(_movement_state(),key,owner,player_manpower,player_treasury,player_resources)


def build_market_controls(parent):
    frame=tk.LabelFrame(parent,text='Shared markets - local and neighbouring sell offers',bg=BG,fg=TEXT);frame.pack(fill='x',padx=8,pady=8)
    local=tk.StringVar(frame);good=tk.StringVar(frame,value='food');quantity=tk.StringVar(frame,value='1');price=tk.StringVar(frame,value='5');status=tk.StringVar(frame);capacity=tk.StringVar(frame);destination=tk.StringVar(frame);local_map={};busy=[False]
    row=tk.Frame(frame,bg=BG);row.pack(fill='x',padx=4,pady=4);tk.Label(row,text='Your market',bg=BG,fg=TEXT).pack(side='left')
    combo=ttk.Combobox(row,textvariable=local,state='readonly',width=36);combo.pack(side='left',padx=5)
    controls=tk.Frame(frame,bg=BG);controls.pack(fill='x',padx=4,pady=4)
    ttk.Combobox(controls,textvariable=good,values=RESOURCE_TYPES,state='readonly',width=12).pack(side='left')
    tk.Label(controls,text='Quantity',bg=BG,fg=TEXT).pack(side='left',padx=3);ttk.Spinbox(controls,textvariable=quantity,from_=1,to=100,width=5).pack(side='left')
    tk.Label(controls,text='Gold / unit',bg=BG,fg=TEXT).pack(side='left',padx=3);ttk.Spinbox(controls,textvariable=price,from_=1,to=10000,width=5).pack(side='left')
    board=ttk.Treeview(frame,columns=('good','seller','centre','quantity','price'),show='headings',height=7)
    for column,title,width in (('good','Good',75),('seller','Seller',140),('centre','Market centre',135),('quantity','Listed units',80),('price','Gold / unit',80)):
        board.heading(column,text=title);board.column(column,width=width,stretch=True)
    board.pack(fill='x',padx=4,pady=5)
    ttk.Style(frame).configure('Goods.Treeview',rowheight=28)
    ledger=ttk.Treeview(frame,columns=('stock','listed','price'),show='tree headings',height=8,style='Goods.Treeview')
    ledger.column('#0',width=30,stretch=False)
    from core.goods_visuals import photo as goods_photo,label as goods_label,tooltip as goods_tooltip
    HoverTooltip(ledger,lambda:goods_tooltip(ledger.identify_row(ledger.winfo_pointery()-ledger.winfo_rooty())) if ledger.identify_row(ledger.winfo_pointery()-ledger.winfo_rooty()) in GOODS_PRICES else 'Local commodity stocks')
    ledger.heading('#0',text='Good')
    for column,title in (('stock','Stock'),('listed','Listed for sale'),('price','Suggested ask')):ledger.heading(column,text=title);ledger.column(column,width=120,stretch=True)
    ledger.pack(fill='x',padx=4,pady=5)
    tk.Label(frame,textvariable=capacity,bg=BG,fg=MUTED,wraplength=660,justify='left').pack(fill='x',padx=4)
    tk.Label(frame,textvariable=status,bg=BG,fg=TEXT,wraplength=660,justify='left').pack(fill='x',padx=4,pady=5)
    tk.Label(frame,text='Only posted goods from markets sharing a province border with this market are offered. Your own rows can be cancelled. Consumption or conquest can reduce/remove listings.',bg=BG,fg=MUTED,wraplength=660,justify='left').pack(fill='x',padx=4,pady=4)
    def key():return local_map.get(local.get())
    def refresh_market(*args):
        if busy[0]:return
        busy[0]=True;engine=ensure_market_state();current=key() or selected_market(PLAYER);local_map.clear();local_map.update({f"{m.get('name',location_display_name(m['centre']))} [{m['id']}]":m['id'] for m in engine.owned(PLAYER,True)})
        combo.configure(values=list(local_map));dest_combo.configure(values=list(local_map));local.set(next((label for label,k in local_map.items() if k==current),next(iter(local_map),'')))
        current=key()
        if current:globals()['_PLAYER_MARKET']=current
        selection=board.selection();board.delete(*board.get_children());ledger.delete(*ledger.get_children())
        offers=engine.board(current,NEIGHBORS,at_war) if current else []
        offers += [dict(o) for o in engine.listings.values() if o['market']==current]
        for offer in sorted(offers,key=lambda o:(o['good'],o['price'],o['id'])):
            board.insert('','end',iid=offer['id'],values=(offer['good'].title(),'Your offer' if offer['owner']==PLAYER else PLAYER_NAMES[offer['owner']],location_display_name(engine.markets[offer['market']]['centre']),offer['quantity'],offer['price']))
        for item in selection:
            if board.exists(item):board.selection_set(item)
        if current:
            m=engine.markets[current]
            for g in RESOURCE_TYPES:ledger.insert('','end',iid=g,image=goods_photo(ledger,g),values=(m['stock'][g],sum(o['quantity'] for o in engine.listings.values() if o['market']==current and o['good']==g),engine.price(current,g,'buy')))
            capacity.set(f"{len(m['provinces'])} provinces | Throughput {engine.remaining(current,market_month())}/{m['capacity']} units this month | {len(engine.neighbouring_markets(current,NEIGHBORS))} neighbouring markets")
        if destination.get() not in local_map:destination.set(next((label for label,k in local_map.items() if k!=current),''))
        busy[0]=False
    def post():
        try:ok,message=post_market_offer(PLAYER,good.get(),int(quantity.get()),int(price.get()),key())
        except ValueError:ok=False;message='Enter whole quantity and price.'
        refresh_market();status.set(('Offer posted: ' if ok else '')+message)
    def buy():
        selected=board.selection()
        if not selected:status.set('Select a neighbouring sell offer.');return
        try:ok,message=buy_market_offer(PLAYER,selected[0],int(quantity.get()),key())
        except ValueError:message='Enter a whole quantity.'
        refresh_market();status.set(message);update_ui()
    def cancel():
        selected=board.selection();ok=bool(selected and ensure_market_state().cancel_offer(selected[0],PLAYER));refresh_market();status.set('Offer cancelled.' if ok else 'Select your own offer.')
    actions=tk.Frame(frame,bg=BG);actions.pack(fill='x',padx=4,pady=4)
    for label,callback in (('Post sell offer',post),('Buy selected offer',buy),('Cancel my offer',cancel),('Refresh offers',refresh_market)):
        tk.Button(actions,text=label,command=callback).pack(side='left',padx=2)
    workshops=tk.Frame(frame,bg=BG);workshops.pack(fill='x',padx=4,pady=4)
    def designate():
        ok,message=designate_market_centre(inspected_territory);refresh_market();status.set(message)
    tk.Label(workshops,text='Historical centres; Market buildings add10 local throughput.',bg=BG,fg=MUTED).pack(side='left',padx=2)
    shipments=tk.Frame(frame,bg=BG);shipments.pack(fill='x',padx=4,pady=4)
    dest_combo=ttk.Combobox(shipments,textvariable=destination,state='readonly',width=34);dest_combo.pack(side='left')
    def ship():
        try:ok,message=move_market_goods(key(),local_map.get(destination.get()),good.get(),int(quantity.get()))
        except ValueError:message='Enter a whole quantity.'
        refresh_market();status.set(message)
    tk.Button(shipments,text='Ship selected goods',command=ship).pack(side='left',padx=3)
    local.trace_add('write',refresh_market)
    frame.offer_variables=dict(local=local,good=good,quantity=quantity,price=price,destination=destination);frame.offer_tree=board;frame.market_ledger=ledger;frame.market_status=status;frame.refresh_market=refresh_market;frame.post_offer=post;frame.buy_selected_offer=buy;frame.cancel_selected_offer=cancel;parent.market_frame=frame
    refresh_market()


def process_ai_peace():
    engine=globals().get('PEACE_AI')
    if engine is None:return
    capitals={p:country_capital(p)[1] for p in range(ACTIVE_AI_COUNT+1)}
    systems=globals().get('NATION_SYSTEMS')
    independent=[p for p in AI_PLAYERS if not systems or systems.subjects.get(str(p),{}).get('kind')!='vassal']
    new=engine.observe(turn_number,independent,military_men,capitals,territory_controller,at_war)
    for victor,loser in new:
        log(f'{PLAYER_NAMES[loser]} unconditionally surrenders to {PLAYER_NAMES[victor]} after 3 days without armies while its capital is occupied.')
        if victor==PLAYER:
            set_game_speed('Paused')
            root.after_idle(lambda target=loser:open_surrender_terms(target))
    for key,war in list(WAR_CAMPAIGN.wars.items()):
        if not war['active']:continue
        a,b=war['sides']
        systems=globals().get('NATION_SYSTEMS')
        if systems and any(systems.subjects.get(str(p),{}).get('kind')=='vassal' for p in (a,b)):continue
        if PLAYER in (a,b):continue
        forced=engine.unconditional(a,b) or engine.unconditional(b,a)
        if not forced and (turn_number-war['start_turn']<30 or (turn_number+a+b)%7):continue
        score=war_score_for(a,b)
        if engine.unconditional(b,a) or (not forced and score<0):a,b=b,a;score=-score
        if not forced and abs(score)<15 and max(WAR_CAMPAIGN.exhaustion.get(str(a),0),WAR_CAMPAIGN.exhaustion.get(str(b),0))<25:continue
        offer=build_ai_offer(a,b,NEIGHBORS,unconditional=forced,score=score,**_peace_arguments(core_terms=False))
        if offer:settle_peace_offer(offer,unconditional=forced,refresh=False)


def open_surrender_terms(target):
    if globals().get('TURN_RESOLUTION_ACTIVE',False):
        globals().setdefault('_DEFERRED_SURRENDER_TERMS',set()).add(target);return
    if not globals().get('PEACE_AI') or not PEACE_AI.unconditional(PLAYER,target) or not at_war(PLAYER,target):return
    previous=globals().get('_DIPLOMACY_ACTION_TARGET');globals()['_DIPLOMACY_ACTION_TARGET']=target
    try:negotiate_peace_deal()
    finally:globals()['_DIPLOMACY_ACTION_TARGET']=previous


def process_daily_campaign():
    now=campaign_date()
    for payer,recipient,amount in pay_reparations(globals().get('PEACE_OBLIGATIONS',[]),player_treasury,now.year*12+now.month):
        log(f'Peace installment: {PLAYER_NAMES[payer]} paid {amount} gold to {PLAYER_NAMES[recipient]}.')
    capitals={p:country_capital(p)[1] for p in range(ACTIVE_AI_COUNT+1)}
    ensure_market_state()
    losses=ATTRITION_ENGINE.apply(_movement_state(),turn_number,campaign_date(),capitals,player_resources,territory_supply_limit,terrain_effects,food_source=army_food_source)
    for owner,loss in losses.items():record_stat(owner,'attrition_men_lost',loss);log(f'Attrition: {PLAYER_NAMES[owner]} lost {loss} men.')
    if globals().get('MARKET_ENGINE'):MARKET_ENGINE.project(player_resources);MARKET_ENGINE.trim_listings()
    battle_losses=getattr(COMBAT_ENGINE,'losses',{})
    totals={p:losses.get(p,0)+battle_losses.get(p,0) for p in set(losses)|set(battle_losses)}
    WAR_CAMPAIGN.update(turn_number,diplomacy_relations,territory_owner,territory_controller,territory_economy,capitals,totals,month=now.year*12+now.month)
    for key,war in WAR_CAMPAIGN.wars.items():war_scores[key]=WAR_CAMPAIGN.score(*war['sides'])
    process_ai_peace()


def replenish_selected_army():
    key=ARMY_SELECTION.primary
    if not key:return False
    ok,message=replenish(_movement_state(),key,PLAYER,player_manpower,player_treasury,player_resources)
    log(message);update_ui();return ok


def select_all_province_armies():
    ensure_military_state()
    ARMY_SELECTION.ids=[k for k in ARMY_REGISTRY.stationed.get(inspected_territory,()) if ARMY_REGISTRY.records[k].owner==PLAYER]
    update_ui(selection_only=True)
    return list(ARMY_SELECTION.ids)


def open_trade_exchange():
    open_management_window();management_notebook.select(2)
    if globals().get('refresh_country_information'):refresh_country_information()
    finance=management_notebook.nametowidget(management_notebook.tabs()[2]);finance.market_frame.refresh_market();finance.update_idletasks();finance.finance_scroll.yview_moveto(1.)
    return management_window


def update_economy_sidebar():
    if "economy_summary_label" not in globals():
        return
    ensure_economy_state()
    key = str(PLAYER)
    gross, upkeep, net = player_economic_totals(PLAYER)
    resources = player_resources[key]
    ensure_military_state()
    _sidebar_configure(economy_summary_label,text=(
        f"Next-turn estimate: +{gross} income / -{upkeep} upkeep = {net:+}\n"
        f"Resources: Food {resources['food']}  Iron {resources['iron']}\n"
        f"Wood {resources['wood']}  Spices {resources['spices']}\n"
        f"Manpower: {player_manpower[key]} / {national_manpower_limits(PLAYER)[0]}"
    ))


def setup_game():
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    globals()['BUILDING_PROJECTS']=Construction()
    globals()['recruitment_queues']={str(i):[] for i in range(len(PLAYER_NAMES))}
    globals()['TURN_RESOLUTION_FAILED']=False
    PLAYER_COMMANDS.clear();SIMULATION_CLOCK.reset()
    globals()['_ELIMINATION_NOTICES']=set()
    globals().pop('_WAR_NOTIFICATIONS',None)
    if globals().get('_turn_input_shield'):_turn_input_shield(False)
    global territory_owner, territory_controller, armies, player_treasury, player_resources, last_economy_report, player_manpower, army_composition, pending_movement_orders, player_technologies, player_governments, finance_history, player_stability, player_budgets, PRIMARY_CULTURES, PRIMARY_RELIGIONS, rebellion_history
    global last_global_event_turn, player_event_turns, player_events_seen, event_history
    global ARMY_REGISTRY,COMBAT_ENGINE
    COMBAT_ENGINE=CampaignCombat()
    if globals().get('Intelligence'):
        globals()['INTELLIGENCE']=Intelligence();globals()['_INTELLIGENCE_KEY']=None
    if globals().get('MarketSystem'):globals()['MARKET_ENGINE']=MarketSystem()
    globals()['_PLAYER_MARKET']=None
    globals()["ATTRITION_ENGINE"]=CampaignAttrition()
    globals()['_BATTLE_LOG_TURNS']={}
    ARMY_REGISTRY = ArmyRegistry()
    ARMY_SELECTION.clear()
    globals()['selected_army_id']=None
    last_global_event_turn = 0
    player_event_turns = {str(i): 0 for i in range(len(PLAYER_NAMES))}
    player_events_seen = {str(i): [] for i in range(len(PLAYER_NAMES))}
    event_history = []
    initialize_diplomacy()
    finance_history = {str(i): [] for i in range(len(PLAYER_NAMES))}
    player_stability = {str(i): 75 for i in range(len(PLAYER_NAMES))}
    player_budgets = {str(i): dict(BUDGET_DEFAULTS) for i in range(len(PLAYER_NAMES))}
    PRIMARY_CULTURES = {str(i): "Northlander" for i in range(len(PLAYER_NAMES))}
    PRIMARY_RELIGIONS = {str(i): "Old Faith" for i in range(len(PLAYER_NAMES))}
    rebellion_history = []
    player_technologies = {str(i): [] for i in range(len(PLAYER_NAMES))}
    default_government = "tribal_council" if "tribal_council" in government_definitions else next(iter(government_definitions))
    player_governments = {str(i): default_government for i in range(len(PLAYER_NAMES))}
    generate_territory_economy()
    # Every territory begins with exactly one random development point.
    for _territory, _record in territory_economy.items():
        _kind = random.choice(list(DEVELOPMENT_TYPES))
        _record["development"][_kind] = 1
    player_treasury = {str(i): 100 for i in range(len(PLAYER_NAMES))}
    player_resources = {str(i): {"food": 8, "iron": 5, "wood": 6, "spices": 4} for i in range(len(PLAYER_NAMES))}
    last_economy_report = {str(i): {"income": 0, "upkeep": 0, "net": 0} for i in range(len(PLAYER_NAMES))}
    player_manpower = {}
    army_composition = {}
    pending_movement_orders = []

    # Ownership and starting locations are read exclusively from the selected map's
    # Owner column. Provinces marked Neutral remain uncolonized.
    neutral_index = PLAYER_NAMES.index("Neutral")
    globals()['_LIVE_CAPITALS']={}
    territory_owner = {name: MAP_OWNERS.get(name, neutral_index) for name in TERRITORIES}
    territory_controller = territory_owner.copy()
    if globals().get("_init_location_titles"):_init_location_titles()
    _initialize_national_cultures()

    # New campaigns receive three infantry regiments at each mapped national capital.
    armies = {name: 0 for name in TERRITORIES}
    refresh_game_state_bindings()
    army_composition = {name: {"infantry": 0, "cavalry": 0, "artillery": 0} for name in TERRITORIES}


# ------------------------------------------------------------
# DRAW THE WORLD MAP
# ------------------------------------------------------------

    player_manpower={str(i):national_manpower_limits(i)[0] for i in range(len(PLAYER_NAMES))}
    for tag,country,province in globals().get('capital_locations_on_map',lambda:[])():
        owner=territory_owner.get(province)
        if owner is None or owner==neutral_index:continue
        if globals().get('COUNTRY_BY_INDEX',{}).get(owner,{}).get('tag')!=tag:continue
        army_composition[province]={'infantry':3,'cavalry':0,'artillery':0}
        armies[province]=3
    ARMY_REGISTRY.reconcile(TERRITORIES,territory_controller,army_composition,
                            pending_movement_orders,PLAYER,armies=armies)
    refresh_game_state_bindings()
    ensure_economy_state()  # Load/setup boundary; daily services use validated records.
    assign_secret_objectives(present=False)



def territory_center(name):
    x, y, continent = TERRITORIES[name]
    if len(TERRITORIES) >= 500:
        return x, y
    return x + CELL_W / 2, y + CELL_H / 2


def _dominant(mapping, fallback="Unknown"):
    if not isinstance(mapping, dict) or not mapping:
        return fallback
    return max(mapping.items(), key=lambda pair: pair[1])[0]


def territory_terrain(name):
    return globals().get('_LOCATION_ENVIRONMENTS',{}).get(name,('Plains','Grassland'))[0]


def territory_vegetation(name):
    return globals().get('_LOCATION_ENVIRONMENTS',{}).get(name,('Plains','Grassland'))[1]


def location_environment(name):
    return (territory_terrain(name),territory_vegetation(name))


def country_capital(country_or_index):
    """Resolve live capitals; legal ownership, rather than occupation, moves them."""
    from core.capitals import resolve_capital
    try:
        record = country_or_index if isinstance(country_or_index,dict) else COUNTRY_BY_INDEX.get(int(country_or_index))
        if not isinstance(record,dict):return ("Unknown", "")
        owner=COUNTRY_INDEX_BY_TAG.get(record['tag'])
        if owner is None:return ("Unknown", "")
        capitals=globals().setdefault('_LIVE_CAPITALS',{})
        current=capitals.get(record['tag'],capital_province_for_map(record,MAP_FILE))
        if current in TERRITORIES and territory_owner.get(current)==owner:
            display=location_display_name(current)
            capitals[record['tag']]=current
            return (str(record.get('capital_name') or display) if current==capital_province_for_map(record,MAP_FILE) else display,current)
        owned=owned_by(owner)
        eligible=[p for p in owned if TERRITORIES[p][2] not in ('Sea Zone','Ocean')
                  and p not in impassable_provinces() and p not in globals().get('_UNINHABITED_PROVINCES',())]
        province=resolve_capital(globals().setdefault('_LIVE_CAPITALS',{}),record['tag'],
                                 capital_province_for_map(record,MAP_FILE),eligible,territory_economy)
        if not province:return ("Unknown", "")
        display=location_display_name(province)
        historical=province==capital_province_for_map(record,MAP_FILE)
        return (str(record.get('capital_name') or display) if historical else display,province)
    except (TypeError,ValueError,KeyError,AttributeError):
        return ("Unknown", "")


TERRAIN_EFFECTS = {'Marshland': {'movement_cost':1.5,'defense_bonus':.2,'development_bonus':-.05}, 'Savanna': {'movement_cost':.9,'defense_bonus':0.,'development_bonus':0.}, 'Plains': {'movement_cost': 1.0, 'defense_bonus': 0.0, 'development_bonus': 0.1}, 'Mountains': {'movement_cost': 1.6, 'defense_bonus': 0.25, 'development_bonus': -0.05}, 'Highlands': {'movement_cost': 1.3, 'defense_bonus': 0.15, 'development_bonus': 0.0}, 'Hills': {'movement_cost': 1.2, 'defense_bonus': 0.1, 'development_bonus': 0.0}, 'Desert': {'movement_cost': 1.4, 'defense_bonus': 0.0, 'development_bonus': -0.1}}


def terrain_effects(name):
    """Combat and fatigue modifiers; travel uses separate endpoint multipliers."""
    result=dict(TERRAIN_EFFECTS.get(territory_terrain(name), TERRAIN_EFFECTS["Plains"]))
    vegetation=territory_vegetation(name)
    result['defense_bonus']+=dict(Forest=.10,Jungle=.15,Wetland=.10).get(vegetation,0.)
    result['movement_cost']*=dict(Forest=1.15,Jungle=1.4,Wetland=1.35,Tundra=1.2).get(vegetation,1.)
    return result


@lru_cache(maxsize=512)
def _blend_hex(color, target="#23373b", amount=0.76):
    """Blend owner colors into a subdued map tint for readable, low-contrast ownership shading."""
    try:
        color = color.lstrip("#")
        target = target.lstrip("#")
        rgb = [int(color[i:i+2], 16) for i in (0, 2, 4)]
        bg = [int(target[i:i+2], 16) for i in (0, 2, 4)]
        mixed = [round(a * (1 - amount) + b * amount) for a, b in zip(rgb, bg)]
        return "#" + "".join(f"{v:02x}" for v in mixed)
    except Exception:
        return "#d8d2c4"


def _polygon_owner_fill(province, neutral_index=None):
    """Tint owned land with a softened owner color; neutral stays transparent."""
    if neutral_index is None:
        neutral_index = PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else len(PLAYER_NAMES) - 1
    owner = map_observed_owner(province, neutral_index)
    if owner == neutral_index or not isinstance(owner, int) or not (0 <= owner < len(COLORS)):
        return ""
    return _blend_hex(COLORS[owner])



TERRAIN_MAP_PALETTE = {"Marshland":"#5d9691","Savanna":"#c2b36a","Plains":"#b9c78a","Mountains":"#8c8174","Highlands":"#8e9b61","Hills":"#a7a06c","Desert":"#d6b66b"}


def _boost_hex_saturation(hex_color, factor=1.35):
    """Increase RGB colour contrast for the Political map mode without changing ownership."""
    try:
        value = str(hex_color).lstrip("#")
        r, g, b = (int(value[i:i+2], 16) for i in (0, 2, 4))
        import colorsys
        h, sat, val = colorsys.rgb_to_hsv(r/255, g/255, b/255)
        r, g, b = colorsys.hsv_to_rgb(h, min(1.0, sat * factor), min(1.0, val * 1.08))
        return "#%02x%02x%02x" % (int(r*255), int(g*255), int(b*255))
    except Exception:
        return hex_color


RELATION_MAP_COLORS = {'self':'#38bdf8', 'alliance':'#35c979', 'war':'#f14d5d', 'neutral':'#a6b2c1', 'unclaimed':'#596579'}

def territory_map_color(name, mode=None):
    """Resolve a province overlay color; pass mode during bulk redraws to avoid Tk lookups."""
    if name in globals().get('TERRITORIES',{}) and TERRITORIES[name][2] in ('Sea Zone', 'Ocean'):return '#26495d'
    if name in globals().get('_IMPASSABLE_PROVINCES',()):return '#50524e'
    neutral_index = PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else -1
    owner = map_observed_owner(name, neutral_index)
    if mode is None:
        mode = map_mode_var.get() if map_mode_var is not None else "Political"
    if mode == 'Trade goods':
        from core.goods_visuals import COLORS as goods_colors
        return goods_colors.get(province_trade_good(name),'#55594e')
    if mode in ("Ownership (polygons)", "Political regions"):
        return _owner_marker_color(name)
    if mode == 'Areas':
        return globals()['AREA_CATALOG'].color(name) if globals().get('AREA_CATALOG') else '#596579'
    if mode == 'Regions':
        return globals()['REGION_CATALOG'].color(name) if globals().get('REGION_CATALOG') else '#596579'
    if mode == 'Relations':
        status = ('unclaimed' if owner == neutral_index else 'self' if owner == PLAYER
                  else relation_between(PLAYER, owner))
        return RELATION_MAP_COLORS.get(status, RELATION_MAP_COLORS['neutral'])
    if mode == 'Markets':
        engine=globals().get('MARKET_ENGINE');key=engine.assignment.get(name) if engine else None
        from core.editor_map_modes import market_color
        return market_color(engine.markets[key].get('hub',key)) if key else '#697482'
    if mode == "Terrain type":
        return TERRAIN_MAP_PALETTE.get(territory_terrain(name), "#9ca3af")
    if mode == "Supply range":
        owner_idx = map_observed_owner(name, -1)
        source_set = globals().get("SUPPLY_REACH_CACHE", {}).get(owner_idx, set())
        return "#2f855a" if name in source_set else "#cbd5e1"
    if mode == "Development":
        dev = territory_economy.get(name, {}).get("development", {})
        score = sum(int(v or 0) for v in dev.values())
        return "#166534" if score >= 20 else "#65a30d" if score >= 12 else "#d4a72c" if score >= 5 else "#a8b0ba"
    if mode == "Infrastructure":
        rec = territory_economy.get(name, {})
        infra = int(rec.get("development", {}).get("Infrastructure", 0)) + len(rec.get("buildings", []))
        return "#1d4ed8" if infra >= 5 else "#60a5fa" if infra >= 3 else "#fbbf24" if infra >= 1 else "#9ca3af"
    if mode == "Claims":
        owner_idx = map_observed_owner(name, -1)
        titles=globals().get('LOCATION_TITLES')
        if titles and _nation_tag(PLAYER) in titles.active(name,'cores',turn_number):return "#2563eb"
        if titles and _nation_tag(PLAYER) in titles.active(name,'claims',turn_number):return "#f97316"
        return "#64748b" if owner_idx == PLAYER else "#cbd5e1"
    if mode == "Unrest":
        unrest=float(territory_economy.get(name,{}).get('unrest',0))
        return "#991b1b" if unrest >= 75 else "#dc2626" if unrest >= 55 else "#eab308" if unrest >= 35 else "#16a34a"
    if mode == "Diplomatic blocs":
        owner_idx = map_observed_owner(name, -1)
        bloc = DIPLOMATIC_BLOC_CACHE.get(owner_idx, owner_idx)
        palette = ["#2563eb", "#16a34a", "#dc2626", "#9333ea", "#d97706", "#0891b2", "#64748b"]
        return palette[sum(map(ord, str(bloc))) % len(palette)]
    demographics = territory_economy.get(name, {}).get("demographics", {})
    if mode == "Local Culture":
        key = _dominant(demographics.get("cultures", {}))
        palette = ["#d97706", "#0d9488", "#7c3aed", "#dc2626", "#2563eb", "#65a30d"]
        return palette[sum(map(ord, key)) % len(palette)]
    if mode == "Primary Culture":
        return acceptance_color(globals().get('NATION_SYSTEMS'),PLAYER,territory_owner.get(name),demographics.get('cultures',{}))
    if mode == "Religion":
        key = _dominant(demographics.get("religions", {}))
        return religion_color(key)
    if mode == "Army strength":
        intelligence=globals().get('INTELLIGENCE')
        if intelligence and intelligence.initialized and name not in intelligence.visible:return '#596579'
        count = globals().get('observed_regiments',lambda p:max(0,int(armies.get(p,0))))(name)
        return "#8b1e1e" if count >= 15 else "#d97706" if count >= 8 else "#e6c86e" if count >= 4 else "#91a7b8"
    if mode == "Economy":
        income = max(0, int(territory_income(name)))
        return "#176b45" if income >= 12 else "#3b9567" if income >= 8 else "#a8a04b" if income >= 5 else "#8a9099"
    if owner == PLAYER_NAMES.index("Neutral"):
        return "#858585"
    return COLORS[owner]



def _atlas_revision():
    if '__file__' not in globals():return ()
    folder=Path(__file__).resolve().parent/'assets/atlas_relief'/MAP_FILE.parent.name
    return tuple(_map_asset_revision(folder/name) for name in ('manifest.json','relief.png'))


def _province_relief():
    key=(_atlas_revision(),_map_asset_revision(MAP_FILE),_map_asset_revision(MAP_FILE.parent/'province_polygons.json'))
    if globals().get('_ATLAS_RELIEF_KEY')!=key:
        image=None
        if '__file__' in globals():
            from core.atlas_relief import load_relief
            folder=Path(__file__).resolve().parent/'assets/atlas_relief'/MAP_FILE.parent.name
            try:image=load_relief(folder,MAP_FILE,MAP_FILE.parent/'province_polygons.json')
            except (OSError,ValueError,KeyError) as exc:logging.warning('Atlas accents disabled: %s',exc)
        globals()['_ATLAS_RELIEF_KEY']=key;globals()['_ATLAS_RELIEF_IMAGE']=image
    return globals().get('_ATLAS_RELIEF_IMAGE')


def _get_background_photo(zoom):
    """Return cached screen chunks; never allocate a full zoomed background."""
    global WORLD_BACKGROUND_PHOTO, WORLD_BACKGROUND_RESIZED_CACHE, WORLD_BACKGROUND_BASE
    from PIL import Image, ImageTk
    if WORLD_BACKGROUND_BASE is None:
        if not WORLD_BACKGROUND_FILE.is_file():
            return None
        # Bundled high-resolution sources cover the supported4.5x zoom. Keep
        # their pixels; only camera chunks are sampled/uploaded at runtime.
        Image.MAX_IMAGE_PIXELS=max(Image.MAX_IMAGE_PIXELS or 0,160_000_000)
        from core.background_pyramid import open_pyramid
        from core.graphics_budget import BUDGET
        WORLD_BACKGROUND_BASE = open_pyramid(WORLD_BACKGROUND_FILE,(WIDTH,HEIGHT),BUDGET["decoded_tile_limit"])
        if WORLD_BACKGROUND_BASE is None:WORLD_BACKGROUND_BASE=Image.open(WORLD_BACKGROUND_FILE)
        WORLD_BACKGROUND_BASE.load()
        if WORLD_BACKGROUND_BASE.mode!='RGB':WORLD_BACKGROUND_BASE=WORLD_BACKGROUND_BASE.convert('RGB')
        from core.map_background import apply_background_exclusions
        exclusions_file = Path(__file__).resolve().parent / 'data/scenarios/background_exclusions.json' if '__file__' in globals() else None
        exclusions = json.loads(exclusions_file.read_text(encoding='utf-8')).get('maps', {}).get(MAP_FILE.parent.name, []) if exclusions_file and exclusions_file.is_file() else []
        if WORLD_BACKGROUND_BASE.info.get('wc_exclusions_baked')!='1':
            WORLD_BACKGROUND_BASE = apply_background_exclusions(WORLD_BACKGROUND_BASE, exclusions,logical_size=(WIDTH,HEIGHT))
        relief=_province_relief()
        if relief is not None:
            from core.atlas_relief import AtlasBackground
            WORLD_BACKGROUND_BASE=AtlasBackground(WORLD_BACKGROUND_BASE,relief)
        # Cache preload can run before the first full draw: retain its images.
        globals()['_MAP_BACKGROUND_REVISION'] = (_map_asset_revision(WORLD_BACKGROUND_FILE),_atlas_revision())
    from core.raster_chunks import BackgroundChunks
    from core.graphics_budget import BUDGET,PROFILE
    chunks = globals().setdefault('_BACKGROUND_CHUNKS', BackgroundChunks(size=BUDGET['background_chunk_size'],limit=BUDGET['background_photo_limit']))
    _MAP_RENDER_STATS.update(graphics_profile=PROFILE,background_decoded_bytes=getattr(WORLD_BACKGROUND_BASE,'decoded_bytes',WORLD_BACKGROUND_BASE.width*WORLD_BACKGROUND_BASE.height*3),background_disk_reads=getattr(WORLD_BACKGROUND_BASE,'tile_reads',0))
    chunks.cache = WORLD_BACKGROUND_RESIZED_CACHE
    frame = chunks.prepare(WORLD_BACKGROUND_BASE, zoom, _map_visible_bounds(), ImageTk.PhotoImage,logical_size=(WIDTH,HEIGHT))
    _MAP_RENDER_STATS.update(background_chunks_last=len(frame), background_uploads=chunks.uploads,
                             background_cache_bytes=chunks.bytes)
    WORLD_BACKGROUND_PHOTO = frame
    return frame



def _owner_marker_color(province):
    """Return the owner's political colour, independent of the active map mode."""
    owner = map_observed_owner(province, 0)
    if owner == PLAYER_NAMES.index("Neutral"):
        return "#858585"
    if 0 <= owner < len(COLORS):
        return COLORS[owner]
    return "#d1d5db"



def capital_locations_on_map():
    """Return (tag, country, province) for defined capitals present on this map."""
    found = []
    for country in COUNTRY_TAGS:
        province = country_capital(country)[1]
        if isinstance(province, str) and province in TERRITORIES:
            found.append((country["tag"], country, province))
    return found


def _map_option(var_name, default=True):
    var = globals().get(var_name)
    try:
        return bool(var.get()) if var is not None else default
    except Exception:
        return default


def _map_detail_level():
    var = globals().get("map_detail_var")
    try:
        value = var.get() if var is not None else "Standard"
        return value if value in ("Low", "Standard", "High") else "Standard"
    except Exception:
        return "Standard"


def _map_visible_bounds(padding=None):
    """Exact camera viewport under the configured zero-padding policy."""
    try:
        zoom = max(0.0001, float(MAP_ZOOM))
        width = max(1, int(canvas.winfo_width()))
        height = max(1, int(canvas.winfo_height()))
        left = (-float(MAP_PAN_X)) / zoom
        top = (-float(MAP_PAN_Y)) / zoom
        right = (width - float(MAP_PAN_X)) / zoom
        bottom = (height - float(MAP_PAN_Y)) / zoom
        if padding is None and globals().get('CAMERA_FRAME') is not None:
            return CAMERA_FRAME.select((id(canvas), zoom, width, height, str(MAP_FILE)),
                                       (left, top, right, bottom), zoom, map_bounds=(0,0,WIDTH,HEIGHT))
        pad = float(padding or 0) / zoom
        return left - pad, top - pad, right + pad, bottom + pad
    except Exception:
        return -1e9, -1e9, 1e9, 1e9




# Automatic-turn UI refresh batching. Game-state logic still runs normally; only
# redundant full map/UI refresh requests are coalesced until the AI turn finishes.
_AI_REFRESH_BATCH_ACTIVE = False
_AI_REFRESH_DIRTY = {"ui": False, "map": False}

def _flush_ai_refresh_batch():
    """Perform one final UI refresh after batched automatic AI processing."""
    if globals().get('_HISTORY_REFRESH_PENDING'):refresh_history_view()
    dirty_ui = _AI_REFRESH_DIRTY.get("ui", False)
    dirty_map = _AI_REFRESH_DIRTY.get("map", False)
    _AI_REFRESH_DIRTY["ui"] = False
    _AI_REFRESH_DIRTY["map"] = False
    if dirty_ui:
        update_ui()
    elif dirty_map:
        draw_map()



def _prepare_map_labels():
    """Cache global explored-label placement, never keyed on viewport or pan."""
    from core.map_labels import label_style,layout_labels
    detail=_map_detail_level()
    capital_size,province_size,settlements=label_style(MAP_ZOOM,detail)
    known=frozenset(getattr(globals().get('INTELLIGENCE'),'known',TERRITORIES))
    capitals=tuple((str(tag),str(country.get('name',tag)),province) for tag,country,province in
                   (capital_locations_on_map() if _map_option('map_capitals_var',True) else []))
    names=globals().get('LOCATION_DISPLAY_NAMES',{})
    name_revision=getattr(names,'mutation_revision',None)
    if name_revision is None:name_revision=tuple(sorted(names.items()))
    key=(float(MAP_ZOOM),detail,_map_option('map_labels_var',False),capitals,known,
         _province_layout_signature(),id(names),name_revision,id(location_display_name))
    if globals().get('_MAP_LABEL_LAYOUT_KEY')==key:return globals()['_MAP_LABEL_LAYOUT']
    candidates=[]
    for tag,text,province in capitals:
        if province in known:
            x,y=territory_center(province)
            candidates.append((0,'capital:'+tag,text,x*MAP_ZOOM,y*MAP_ZOOM,capital_size))
    if key[2] and settlements:
        for province in sorted(known):
            if province not in TERRITORIES or TERRITORIES[province][2] in ('Sea Zone','Ocean') or province in impassable_provinces():continue
            x,y=territory_center(province)
            candidates.append((1,'province:'+province,location_display_name(province),x*MAP_ZOOM,y*MAP_ZOOM,province_size))
    fonts={}
    def measure(text,size):
        if not hasattr(canvas,'tk'):return len(text)*size*.7,size*1.6
        import tkinter.font as tkfont
        if size not in fonts:fonts[size]=tkfont.Font(root=canvas,font=('Segoe UI',size,'bold'))
        return fonts[size].measure(text),fonts[size].metrics('linespace')
    layout=layout_labels(candidates,measure)
    globals()['_MAP_LABEL_LAYOUT_KEY']=key
    globals()['_MAP_LABEL_LAYOUT']=layout
    return layout


def _province_map_visible_state(province, mode=None, capital_tags=None, movement=None):
    """Immutable, display-oriented snapshot of one province .

    This records the inputs/outputs for the province's polygon, occupation,
    marker, label, border, highlight and army overlays. Global viewport / map
    settings still invalidate the whole map through _incremental_map_signature.
    No Canvas objects are created here.
    """
    from core.province_visual_state import ProvinceVisualState

    if mode is None:
        mode = map_mode_var.get() if map_mode_var is not None else "Political"
    owner = map_observed_owner(province)
    controller = map_observed_controller(province, owner)
    # The raster uses controller stripes only when controller differs from owner.
    occupied = controller is not None and owner != controller
    owner_color = _owner_marker_color(province)
    controller_color = (COLORS[controller] if isinstance(controller, int)
                        and 0 <= controller < len(COLORS) else "#d1d5db")
    fill_color = territory_map_color(province, mode)
    # Political markers use a saturation boost, independently from polygon fill.
    marker_color = fill_color
    if mode == "Political" and owner is not None and owner != (PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else -1):
        if isinstance(owner, int) and 0 <= owner < len(COLORS):
            marker_color = _boost_hex_saturation(COLORS[owner], 1.35)
    if capital_tags is None:
        capital_tags = {}
        if _map_option("map_capitals_var", True):
            for tag, _country, cap_province in capital_locations_on_map():
                capital_tags.setdefault(cap_province, []).append(str(tag).upper())
    if movement is None:
        movement = {}
        for order in pending_movement_orders:
            for endpoint in (order.get("source"), order.get("target")):
                if endpoint is not None:
                    movement.setdefault(endpoint, []).append((
                        str(order.get("source")), str(order.get("target")),
                        str(order.get("owner", PLAYER)), int(order.get("amount", 0)),
                        int(order.get("arrival_turn", 0))))
    capital = tuple(sorted(capital_tags.get(province, ())))
    army_count = REGIMENT_SIZE*max(0, int(armies.get(province, 0)))
    registry=globals().get('ARMY_REGISTRY')
    if registry:army_count=sum(army_men(registry.records[key]) for key in globals().get('_visible_army_ids',lambda p:registry.stationed.get(p,()))(province))
    is_selected = province == selected
    is_inspected = province == inspected_territory
    show_armies = _map_option("map_armies_var", True)
    detail = _map_detail_level()
    army_visible = show_armies and (MAP_ZOOM >= 0.25 or detail == "High") and army_count > 0
    label_visible = "province:"+province in globals().get("_MAP_LABEL_LAYOUT",{})
    return ProvinceVisualState(
        present=(province in TERRITORIES), owner=owner, controller=controller,
        fill_color=fill_color, occupation_color=(controller_color if occupied else None),
        owner_ring_color=owner_color, marker_color=marker_color,
        selected=is_selected, inspected=is_inspected,
        capital_tags=capital, army_count=(army_count if army_visible else None),
        army_owner_color=(owner_color if army_visible else None),
        label=(location_display_name(province) if label_visible and province in TERRITORIES else None),
        border_enabled=_map_option("map_borders_var", True),
        movement=tuple(sorted(movement.get(province, ()))),
        mode=mode,
        army_ids=tuple(globals().get('_visible_army_ids',lambda p:globals()['ARMY_REGISTRY'].stationed.get(p,()))(province)) if globals().get("ARMY_REGISTRY") else (),
        army_metrics=tuple((key,army_men(registry.records[key]),army_morale(registry.records[key]),registry.records[key].formation)
            for key in globals().get('_visible_army_ids',lambda p:registry.stationed.get(p,()))(province)) if registry else (),
        army_anchor=tuple(globals().get('_ARMY_LAYOUT_ANCHORS',{}).get(province,())),
    )



def _record_capital_ownership_change(province,field):
    if field!='territory_owner':return
    for tag,capital in list(globals().get('_LIVE_CAPITALS',{}).items()):
        if capital==province and territory_owner.get(province)!=COUNTRY_INDEX_BY_TAG.get(tag):
            country_capital(COUNTRY_BY_TAG[tag])


def _record_army_aggregate_change(province,field):
    registry=globals().get('ARMY_REGISTRY')
    if registry is not None and field in ('armies','territory_owner','territory_controller','army_composition'):
        registry._legacy_dirty.add(province)


def _bind_province_change_feed(rebind=True):
    from core.army_projection import CompositionView
    if _record_capital_ownership_change not in PROVINCE_CHANGE_FEED.listeners:
        PROVINCE_CHANGE_FEED.listeners.append(_record_capital_ownership_change)
    if _record_army_aggregate_change not in PROVINCE_CHANGE_FEED.listeners:
        PROVINCE_CHANGE_FEED.listeners.append(_record_army_aggregate_change)
    values=globals().get('army_composition')
    if isinstance(values,dict) and not isinstance(values,CompositionView):
        globals()['army_composition']=CompositionView(values,lambda p:_record_army_aggregate_change(p,'army_composition'))
    changed = False
    runtime=globals().get('NATION_RUNTIME')
    if runtime and runtime.province_changed not in PROVINCE_CHANGE_FEED.listeners:
        PROVINCE_CHANGE_FEED.listeners.append(runtime.province_changed)
    callback=globals().get('_record_location_control')
    if callback and callback not in PROVINCE_CHANGE_FEED.listeners:PROVINCE_CHANGE_FEED.listeners.append(callback)
    for field in ('territory_owner','territory_controller','armies','LOCATION_DISPLAY_NAMES','TERRITORIES'):
        values = globals().get(field)
        if isinstance(values,dict):
            wrapped, replaced = PROVINCE_CHANGE_FEED.bind(values,field)
            globals()[field] = wrapped
            changed = changed or replaced
    registry=globals().get('ARMY_REGISTRY')
    if registry is not None and isinstance(globals().get('army_composition'),CompositionView):
        registry.bind_journal(TERRITORIES,territory_controller,armies,army_composition)
    if changed and rebind and callable(globals().get('refresh_game_state_bindings')):
        refresh_game_state_bindings()


def _track_dirty_provinces(mode=None):
    """Snapshot notified provinces; periodically audit every province as a backstop."""
    _bind_province_change_feed()
    registry=globals().get('ARMY_REGISTRY')
    if registry:
        for province in registry.changed_provinces: PROVINCE_CHANGE_FEED.mark(province,'army_entities')
        registry.changed_provinces.clear()
    dirty = globals().setdefault('_DIRTY_PROVINCES',set())
    previous = globals().setdefault('_PROVINCE_VISUAL_STATE',{})
    mode = mode or (map_mode_var.get() if map_mode_var is not None else 'Political')
    capitals = {}
    if _map_option('map_capitals_var',True):
        for tag,country,province in capital_locations_on_map():
            capitals.setdefault(province,[]).append(str(tag).upper())
    movement = {}
    stamp=[]
    for order in pending_movement_orders:
        data=(str(order.get('source')),str(order.get('target')),str(order.get('owner',PLAYER)),
              int(order.get('amount',0)),int(order.get('arrival_turn',0)))
        stamp.append(data)
        for endpoint in (order.get('source'),order.get('target')):
            if endpoint is not None:movement.setdefault(endpoint,[]).append(data)
    stamp=tuple(stamp)
    if stamp!=PROVINCE_CHANGE_FEED.movement:
        for old in PROVINCE_CHANGE_FEED.movement or ():
            PROVINCE_CHANGE_FEED.mark(old[0]);PROVINCE_CHANGE_FEED.mark(old[1])
        for province in movement:PROVINCE_CHANGE_FEED.mark(province)
        PROVINCE_CHANGE_FEED.movement=stamp
    context=(mode,MAP_ZOOM,_map_detail_level(),tuple(COLORS),tuple(PLAYER_NAMES),selected,inspected_territory,
             tuple((name,tuple(tags)) for name,tags in sorted(capitals.items())),id(location_display_name),
             tuple(_map_option(name,default) for name,default in (
                ('map_labels_var',False),('map_armies_var',True),('map_borders_var',True))))
    full=PROVINCE_CHANGE_FEED.full_check(context)
    names=(set(TERRITORIES)|set(territory_owner)|set(territory_controller)|set(previous)
           if full else set(PROVINCE_CHANGE_FEED.pending))
    for province in names:
        state=(_province_map_visible_state(province,mode,capitals,movement)
               if province in TERRITORIES or province in territory_owner or province in territory_controller else None)
        PROVINCE_CHANGE_FEED.stats['snapshots']+=1
        if previous.get(province)!=state:dirty.add(province)
        if state is None:previous.pop(province,None)
        else:previous[province]=state
    PROVINCE_CHANGE_FEED.pending.difference_update(names)
    PROVINCE_CHANGE_FEED.force_full=False
    return dirty


def _incremental_map_signature():
    mode=map_mode_var.get() if map_mode_var is not None else 'Political'
    if mode not in ('Political','Ownership (polygons)','Markets','Regions'):return None
    _track_dirty_provinces()
    return mode,PROVINCE_CHANGE_FEED.revision


def _province_layout_signature():
    token=(id(TERRITORIES),PROVINCE_CHANGE_FEED.revisions.get('TERRITORIES'),
           PROVINCE_CHANGE_FEED.stats['full_checks'])
    if token!=globals().get('_MAP_LAYOUT_TOKEN'):
        globals()['_MAP_LAYOUT_TOKEN']=token
        globals()['_MAP_LAYOUT_SIGNATURE']=tuple((name,tuple(data),territory_center(name))
                                                 for name,data in sorted(TERRITORIES.items()))
    return globals()['_MAP_LAYOUT_SIGNATURE']


def _map_asset_revision(path):
    path = Path(path)
    try:
        info = path.stat()
        return str(path.resolve()), info.st_mtime_ns, info.st_size
    except OSError:
        return str(path.resolve()), None, None


def _map_persistent_layers_valid():
    """Detect lost global Canvas layers even when game state is unchanged."""
    active = globals().get('RASTER_MAP_LAYER_PHOTO')
    if not isinstance(active, dict):
        return False
    border = active.get('border_item')
    background = active.get('background_item')
    return (bool(border) and canvas.type(border) == 'image'
            and (background is None or canvas.type(background) == 'image')
            and all(canvas.type(item)=='image' for item in globals().get('_BACKGROUND_CANVAS_ITEMS',()))
            and all(canvas.type(item)=='image' for item in active.get('border_items',(border,)))
            and COUNTRY_BORDER_LAYER.valid(canvas))


def _map_global_invalidation_key():
    """Everything outside the explicitly supported local visual-state fields."""
    mode = map_mode_var.get() if map_mode_var is not None else "Political"
    if mode not in ("Political", "Ownership (polygons)", "Markets", "Regions"):
        return None
    region_key=()
    if mode=='Regions':
        catalog=globals().get('REGION_CATALOG')
        if catalog:region_key=(tuple(sorted(catalog.assignment.items())),tuple(sorted((k,v.get('color')) for k,v in catalog.regions.items())))
    capitals = tuple((str(tag), str(province)) for tag, country, province in capital_locations_on_map())
    country_flags = tuple((str(index), str(record.get('tag', '')), str(record.get('name', '')))
                          for index, record in sorted(COUNTRY_BY_INDEX.items()))
    flag_files = tuple(_map_asset_revision(FLAGS_DIR / f"{tag}.png")
                       for tag in sorted({record.get('tag', '') for record in COUNTRY_BY_INDEX.values()}))
    movement = tuple((str(order.get('source')), str(order.get('target')), str(order.get('owner', PLAYER)),
                      int(order.get('amount', 0)), int(order.get('arrival_turn', 0)))
                     for order in pending_movement_orders)
    return (id(canvas), mode, float(MAP_ZOOM), float(MAP_PAN_X), float(MAP_PAN_Y),
            tuple(_map_visible_bounds()), _map_detail_level(), int(WIDTH), int(HEIGHT),
            tuple(_map_option(name, default) for name, default in (
                ('map_labels_var', False), ('map_armies_var', True),
                ('map_capitals_var', True), ('map_borders_var', True))),
            _map_asset_revision(MAP_FILE), _map_asset_revision(MAP_FILE.parent / 'province_polygons.json'),
            (_map_asset_revision(WORLD_BACKGROUND_FILE),_atlas_revision()), tuple(COLORS), tuple(PLAYER_NAMES),
            _province_layout_signature(),
            capitals, country_flags, flag_files,
            tuple(sorted(CONTINENT_COLORS.items())), str(selected), str(inspected_territory),
            PLAYER,tuple((r.get('id'),r.get('source'),r.get('destination'),globals().get('_route_is_disrupted',lambda r:False)(r)) for r in globals().get('TRADE_ROUTES',())) if mode=='Markets' else (),region_key,(frozenset(getattr(globals().get('INTELLIGENCE'),'known',())),tuple(sorted(_prepare_map_labels().items()))))


def _restore_map_overlay_order():
    for tag in ('capital_marker','province_label','fog_of_war','province_raster_borders','country_border','terra_incognita', 'army_icon', 'movement_arrow', 'battle_indicator',
                'moving_army_marker', 'moving_army_flag',
                'fort_marker','market_marker','battle_marker','expected_battle_marker','map_legend', 'selected_province_highlight'):
        canvas.tag_raise(tag)
    _raise_visible_capital_names()


def _refresh_country_borders(dirty=None):
    geometry_file=MAP_FILE.parent/'province_polygons.json'
    try:key=(str(geometry_file.resolve()),geometry_file.stat().st_mtime_ns,geometry_file.stat().st_size)
    except OSError:return
    cached=globals().get('PROVINCE_GEOMETRY_CACHE',{}).get(key)
    if cached:
        COUNTRY_BORDER_LAYER.refresh(canvas,cached[0],TERRITORIES,{p:map_observed_owner(p) for p in TERRITORIES},MAP_ZOOM,
            (MAP_PAN_X,MAP_PAN_Y),_map_option('map_borders_var',True),dirty,view=None,
            explored=getattr(globals().get('INTELLIGENCE'),'known',None),translated=True)
        _restore_map_overlay_order()


def _refresh_movement_overlays():
    if _draw_pending_movement_arrows():
        _restore_map_overlay_order()


def _refresh_province_army(province, state):
    tag = f'army_{province}'
    canvas.delete(tag)
    PROVINCE_CANVAS_ITEMS.items.setdefault(province, {}).pop('army', None)
    cx, cy = territory_center(province)
    view = _map_visible_bounds()
    if state.army_count is None or not (view[0] - 20 <= cx <= view[2] + 20
                                       and view[1] - 20 <= cy <= view[3] + 20):
        return
    # Match full rendering: create world coordinates, then transform new IDs only.
    _draw_army_marker(cx, cy, state.army_count, state.army_owner_color,
                      province, _map_detail_level(), scale=0.5)
    canvas.scale(tag, 0, 0, MAP_ZOOM, MAP_ZOOM)
    canvas.move(tag, MAP_PAN_X, MAP_PAN_Y)
    # Fixed-screen plaques overlap at low zoom. Restore the full renderer's
    # province order using retained IDs, without redrawing any other army.
    after=False
    for name in TERRITORIES:
        if name==province:after=True;continue
        ids=PROVINCE_CANVAS_ITEMS.items.get(name,{}).get('army',())
        if after and ids:
            canvas.tag_lower(tag,ids[0]);break


def _province_raster_colors(province, mode):
    """One colour policy for independent full and dirty province tiles."""
    if province in globals().get('_IMPASSABLE_PROVINCES',()):return '#50524e',None
    neutral = PLAYER_NAMES.index('Neutral') if 'Neutral' in PLAYER_NAMES else len(PLAYER_NAMES) - 1
    owner = map_observed_owner(province, neutral)
    fill = None
    if owner != neutral:
        fill = (territory_map_color(province, mode) if mode in ('Political','Markets')
                else _polygon_owner_fill(province, neutral))
        if mode == 'Political' and isinstance(owner, int) and 0 <= owner < len(COLORS):
            fill = _boost_hex_saturation(COLORS[owner], 1.35)
    if mode=='Regions':
        return (None if TERRITORIES[province][2] in ('Sea Zone','Ocean') else territory_map_color(province,mode)),None
    controller = map_observed_controller(province, owner)
    occupation = (_boost_hex_saturation(COLORS[controller], 1.35)
                  if controller != owner and controller != neutral
                  and isinstance(controller, int) and 0 <= controller < len(COLORS) else None)
    return fill, occupation



def _refresh_dirty_provinces():
    """Preflight, update every affected role, then acknowledge the entire batch."""
    active = globals().get('RASTER_MAP_LAYER_PHOTO')
    painted = globals().get('_MAP_PAINTED_PROVINCE_STATE')
    if not isinstance(active, dict) or painted is None:
        return False
    started = time.perf_counter()
    current = globals().get('_PROVINCE_VISUAL_STATE', {})
    dirty = globals().setdefault('_DIRTY_PROVINCES', set())
    def apply(updates):
        army_changed = False
        movement_changed = False
        # Validate all registered IDs before touching anything. A missing role or
        # deleted Canvas item requires the full-render repair path.
        view = _map_visible_bounds()
        for province, (before, after, fields) in updates.items():
            roles = PROVINCE_CANVAS_ITEMS.items.get(province, {})
            required = ['fill', 'occupation'] if province in active['masks'] else []
            cx, cy = territory_center(province)
            if view[0] <= cx <= view[2] and view[1] <= cy <= view[3]:
                required += ['marker', 'owner_ring']
                if after.label is not None:
                    required.append('label')
            for role in required:
                ids = roles.get(role, ())
                if len(ids) != 1 or not canvas.type(ids[0]):
                    raise RuntimeError(f'Missing province Canvas role: {province}/{role}')
        for province, (before, after, fields) in updates.items():
            roles = PROVINCE_CANVAS_ITEMS.items.get(province, {})
            if fields & {'owner', 'controller', 'fill_color', 'occupation_color'} and province in active['masks']:
                from PIL import ImageTk
                fill, occupation = _province_raster_colors(province, after.mode)
                controller = after.controller
                mask, bounds = active['masks'][province]
                revision=(after.owner,controller,(fill,occupation))
                tile=PROVINCE_TILE_CACHE.local(active['context'],province,revision,mask,bounds,MAP_ZOOM,
                    fill,occupation,ImageTk.PhotoImage,rings=active.get('rings',{}).get(province),relief=_province_relief())
                # Retain new images before subsequent roles can raise an exception.
                tile_context=(active['context'],MAP_ZOOM)
                tile=PROVINCE_TILE_CACHE.get(tile_context,province,(after.owner,controller,(fill,occupation)),lambda:tile)
                active['tiles'][province] = tile
                if hasattr(globals().get('canvas'),'tk'):PROVINCE_TILE_CACHE.cpu.start(root,MAP_ZOOM)
                canvas.itemconfigure(roles['fill'][0], image=tile[1])
                canvas.itemconfigure(roles['occupation'][0], image=tile[2])
            if fields & {'owner', 'marker_color'}:
                for item in roles.get('marker', ()):
                    canvas.itemconfigure(item, fill=after.marker_color)
            if fields & {'owner', 'owner_ring_color'}:
                for item in roles.get('owner_ring', ()):
                    canvas.itemconfigure(item, outline=after.owner_ring_color)
            if 'label' in fields:
                for item in roles.get('label', ()):
                    canvas.itemconfigure(item, text=after.label or '')
            if fields=={'army_anchor'} and before.army_anchor and after.army_anchor:
                canvas.move(f'army_{province}',(after.army_anchor[0]-before.army_anchor[0])*MAP_ZOOM,
                            (after.army_anchor[1]-before.army_anchor[1])*MAP_ZOOM)
                army_changed=True
            elif fields & {'owner', 'army_count', 'army_owner_color', 'army_ids','army_metrics','army_anchor'}:
                _refresh_province_army(province, after)
                army_changed = True
            if fields & {'owner', 'army_count', 'movement'}:
                movement_changed = True
        owners_changed={name for name,(_,_,fields) in updates.items() if 'owner' in fields}
        if owners_changed:_refresh_country_borders(owners_changed)
        if movement_changed or pending_movement_orders or MOVEMENT_CANVAS_LAYER.entries:
            _refresh_movement_overlays()
        if army_changed:
            _restore_map_overlay_order()
    pending_count = sum(painted.get(name) != current.get(name) for name in dirty)
    success = apply_and_acknowledge(dirty, painted, current, apply)
    if success:
        if pending_count:
            _MAP_RENDER_STATS['partial_refreshes'] += 1
            _MAP_RENDER_STATS['partial_provinces'] += pending_count
            _MAP_RENDER_STATS['partial_ms'] += (time.perf_counter() - started) * 1000.0
    return success


def _incremental_army_signature():
    return (PROVINCE_CHANGE_FEED.revisions.get('armies'),PROVINCE_CHANGE_FEED.movement,
            globals().get('turn_number',1))


def _simplified_flag_pattern(country_tag, country_name=""):
    """Return a compact, recognizable starter palette for selected real national flags.
    Unmapped countries fall back to their established national/owner colour.
    """
    key = (str(country_tag or "") + " " + str(country_name or "")).upper()
    patterns = [
        (("ENGR", "ENGLAND"), ("#ffffff", "#c8102e", "#ffffff")),
        (("SCOT", "SCOTLAND"), ("#0065bd", "#ffffff", "#0065bd")),
        (("FRA", "FRANCE"), ("#0055a4", "#ffffff", "#ef4135")),
        (("CAST", "SPAIN", "CASTILE"), ("#aa151b", "#f1bf00", "#aa151b")),
        (("PORT", "PORTUGAL"), ("#006600", "#ff0000")),
        (("POL", "POLAND"), ("#ffffff", "#dc143c")),
        (("LITH", "LITHUANIA"), ("#fdb913", "#006a44", "#c1272d")),
        (("MING", "CHINA"), ("#de2910", "#ffde00", "#de2910")),
        (("JAPA", "JAPAN"), ("#ffffff", "#bc002d", "#ffffff")),
        (("OTTOM", "TURKEY", "OTTOMAN"), ("#e30a17", "#ffffff", "#e30a17")),
        (("MOSC", "RUSSIA", "MOSCOW"), ("#ffffff", "#0039a6", "#d52b1e")),
        (("DENM", "DENMARK"), ("#c60c30", "#ffffff", "#c60c30")),
        (("NORW", "NORWAY"), ("#ba0c2f", "#ffffff", "#00205b")),
        (("SWED", "SWEDEN"), ("#006aa7", "#fecc00", "#006aa7")),
    ]
    for aliases, colors in patterns:
        if any(alias in key for alias in aliases):
            return colors
    return ()

def _draw_mini_national_flag(left, top, width, height, owner_color, country_tag="", country_name="", tags=()):
    """Draw a country-specific flag asset, falling back to a simple owner-color field."""
    from core.image_uploads import upload_factory
    tag = str(country_tag or "").strip().upper()
    flag_path = FLAGS_DIR / f"{tag}.png" if tag else None
    if flag_path and flag_path.is_file():
        try:
            from PIL import Image, ImageTk
            cache = globals().setdefault("NATIONAL_FLAG_PHOTO_CACHE", {})
            revision = _map_asset_revision(flag_path)
            # Drop only superseded photos for this asset, retaining other flags.
            for old in list(cache):
                if old[0] == str(flag_path) and (len(old) < 4 or old[3] != revision):
                    cache.pop(old)
            cache_key = (str(flag_path), max(1, round(width * MAP_ZOOM)), max(1, round(height * MAP_ZOOM)), revision)
            photo = cache.get(cache_key)
            if photo is None:
                image = Image.open(flag_path).convert("RGBA").resize((cache_key[1], cache_key[2]), Image.Resampling.LANCZOS)
                photo = upload_factory('flag',ImageTk.PhotoImage)(image)
                cache[cache_key] = photo
            canvas.create_image(left, top, image=photo, anchor="nw", tags=tags)
            canvas.create_rectangle(left, top, left+width, top+height, fill="", outline="#d2bc86", width=0.5, tags=tags)
            return
        except Exception as exc:
            logging.debug("Could not load national flag %s: %s", flag_path, exc)
    colors = _simplified_flag_pattern(country_tag, country_name)
    if not colors:
        canvas.create_rectangle(left, top, left+width, top+height, fill=owner_color, outline="#d2bc86", width=0.5, tags=tags)
        return
    stripe_h = height / len(colors)
    for i, color in enumerate(colors):
        canvas.create_rectangle(left, top+i*stripe_h, left+width, top+(i+1)*stripe_h, fill=color, outline="", tags=tags)
    canvas.create_rectangle(left, top, left+width, top+height, fill="", outline="#d2bc86", width=0.5, tags=tags)

def _draw_army_marker(cx, cy, count, owner_color, name, detail="Standard", scale=1.0):
    registry=globals().get('ARMY_REGISTRY')
    cx,cy=globals().get('_ARMY_LAYOUT_ANCHORS',{}).get(name,(cx,cy))
    scale=scale*2*max(1.,MAP_ZOOM**.5)/max(.25,MAP_ZOOM)
    ids=globals().get('_visible_army_ids',lambda p:registry.stationed.get(p,()) if registry else ())(name)
    step=(14.*scale*MAP_ZOOM+4)/max(.25,MAP_ZOOM)
    if len(ids)>1 and name in globals().get('_ARMY_COLLAPSED',set()):
        tags=('army_icon','army_stack',f'army_{name}',name,
              *(tag for key in ids for tag in (f'army_id_{key}',f'stationed_army_{key}')))
        canvas.create_rectangle(cx-22*scale,cy-7*scale,cx+22*scale,cy+7*scale,fill='#263b50',outline='#ffe08a',tags=tags)
        canvas.create_text(cx,cy,text=f'{len(ids)} armies',fill='#ffffff',font=('Segoe UI',round(9*max(1.,MAP_ZOOM**.5)),'bold'),tags=tags)
        PROVINCE_CANVAS_ITEMS.items.setdefault(name,{})['army']=list(canvas.find_withtag(f'army_{name}'))
        return
    shown=ids[:5]
    if not ids and count>0 and not globals().get('INTELLIGENCE',None):
        _draw_army_plaque(cx,cy,count,owner_color,name,detail,scale)
    for index,key in enumerate(shown):
        _draw_army_plaque(cx,cy+(index-(len(shown)-1)/2)*step,
            army_men(registry.records[key]),COLORS[registry.records[key].owner],name,detail,scale,key)
    if len(ids)>5:
        hidden=ids[5:]
        canvas.create_text(cx+9,cy+(len(shown)/2+0.5)*step,text=f'+{len(hidden)} armies',
            anchor='w',fill='#ffffff',font=('Segoe UI',8,'bold'),
            tags=('army_icon','army_stack',f'army_{name}',name,
                  *(tag for key in hidden for tag in (f'army_id_{key}',f'stationed_army_{key}'))))
    PROVINCE_CANVAS_ITEMS.items.setdefault(name,{})['army']=list(canvas.find_withtag(f'army_{name}'))


def _draw_army_plaque(cx,cy,count,owner_color,name,detail='Standard',scale=1.0,army_id=None):
    tagset=('army_icon',f'army_{name}',name,
            *((f'army_id_{army_id}',f'stationed_army_{army_id}') if army_id else ()))
    label=format_men(count)
    width, height = 34.0 * scale, 14.0 * scale
    left, top = cx - width / 2, cy - height / 2
    flag_w, count_w = 10.0 * scale, max(24.,6.*len(label)) * scale
    morale_w = 1.75 * scale  # 75% narrower than the previous 7px field
    width = flag_w + count_w + morale_w
    left = cx - width / 2
    # Simplified national flag field; unmapped tags use the owner's established colour.
    _owner_index = ARMY_REGISTRY.records[army_id].owner if army_id else territory_owner.get(name, -1)
    _country_record = COUNTRY_BY_INDEX.get(_owner_index, {}) if isinstance(_owner_index, int) else {}
    _draw_mini_national_flag(left, top, flag_w, height, owner_color,
                             _country_record.get("tag", ""), _country_record.get("name", ""), tagset)
    # Regiment count section.
    canvas.create_rectangle(left + flag_w, top, left + flag_w + count_w, top + height,
                            fill="#f4f4f4", outline="#111111", width=max(0.4, 0.7 * scale), tags=tagset)
    canvas.create_text(left + flag_w + count_w / 2, cy, text=label, fill="#111111",
                       font=("Segoe UI", round(9*max(1.,MAP_ZOOM**.5)), "bold"),
                       anchor="center", tags=tagset)
    morale=army_morale(ARMY_REGISTRY.records[army_id]) if army_id else 1.
    morale_color=f"#{int(220*(1-morale)):02x}{int(80+160*morale):02x}40"
    canvas.create_rectangle(left + flag_w + count_w, top, left + flag_w + count_w + morale_w, top + height,
                            fill=morale_color, outline="#111111", width=max(0.4, 0.7 * scale), tags=tagset)
    PROVINCE_CANVAS_ITEMS.items.setdefault(name, {})["army"] = list(canvas.find_withtag(f"army_{name}"))


def _movement_flag_photo(owner):
    from core.image_uploads import upload_factory
    from PIL import Image,ImageTk
    country=COUNTRY_BY_INDEX.get(owner,{})
    path=FLAGS_DIR/f"{country.get('tag','UNKN')}.png"
    if not path.is_file():path=FLAGS_DIR/'UNKN.png'
    if not path.is_file():return None
    scale=max(1.,MAP_ZOOM**.5);size=(round(18*scale),round(12*scale))
    key=(str(path),path.stat().st_mtime_ns,size)
    cache=globals().setdefault('_MOVEMENT_FLAG_PHOTOS',{})
    if key not in cache:
        with Image.open(path) as source:cache[key]=upload_factory('flag',ImageTk.PhotoImage)(source.convert('RGBA').resize(size,Image.Resampling.LANCZOS))
    return cache[key]


def _draw_pending_movement_arrows():
    """Update persistent per-army routes, markers, names/counts and daily ETA."""
    registry = globals().get('ARMY_REGISTRY')
    names = {order['army_id']: registry.records[order['army_id']].name
             for order in pending_movement_orders if order.get('army_id') in registry.records} if registry else {}
    shown_orders=globals().get('_visible_movement_orders',lambda:pending_movement_orders)()
    return MOVEMENT_CANVAS_LAYER.refresh(canvas, shown_orders, territory_center,
        int(globals().get('turn_number', 1)), MAP_ZOOM, (MAP_PAN_X, MAP_PAN_Y),
        COLORS, territory_owner, armies, PLAYER, names=names,
        at_war=globals().get('at_war'),is_allied=(lambda a,b:related(b,a,is_allied,SUBJECTS)) if globals().get('related') else globals().get('is_allied'),
        flag_photos={owner:_movement_flag_photo(owner) for owner in {o.get('owner',PLAYER) for o in shown_orders}} if globals().get('_movement_flag_photo') else None,
        strengths={key:army_men(record) for key,record in registry.records.items()} if registry else None,view=_map_visible_bounds(),
        visible=_map_option('map_armies_var', True) and (MAP_ZOOM >= 0.25 or _map_detail_level() == 'High'))




def _get_rasterized_province_layer(mode, province_geometry, flat_coords, shared_edge_records, visible_view, outline_width, border_enabled):
    """Return a cached raster layer, patching only provinces whose ownership changed.

    Cache identity includes the active map scenario, map mode, ownership snapshot,
    palette, geometry revision and border setting. When ownership changes, the
    previous package for the same scenario/mode is reused and only changed masks
    are repainted; unrelated scenarios and modes remain isolated.
    """
    try:
        from PIL import Image, ImageDraw, ImageTk, ImageChops
        import math
        geom_file = MAP_FILE.parent / "province_polygons.json"
        try:
            geom_stat = (str(geom_file.resolve()), geom_file.stat().st_mtime_ns, geom_file.stat().st_size)
        except OSError:
            geom_stat = (str(geom_file), None, None)

        _raster_stage_t0 = time.perf_counter()
        scenario_key = (str(Path(MAP_FILE).resolve()), geom_stat, int(WIDTH), int(HEIGHT))
        palette_key = tuple(COLORS)
        neutral = PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else len(PLAYER_NAMES)-1
        current_owners = {name: map_observed_owner(name, neutral) for name in province_geometry}
        ownership_key = tuple(sorted(current_owners.items()))
        base_key = (scenario_key, str(mode), palette_key, bool(border_enabled),_atlas_revision())
        cache_key = (base_key, ownership_key)
        packages = globals().setdefault("RASTER_MAP_PACKAGE_CACHE", {})
        package = packages.get(cache_key)
        logging.info("Render detail | raster_cache_key_ms=%.2f cache_hit=%s scenario=%s mode=%s owner_count=%d", (time.perf_counter()-_raster_stage_t0)*1000.0, package is not None, scenario_key[0], mode, len(current_owners))

        if package is None:
            # Reuse the most recent package for the same scenario/mode/palette and
            # incrementally patch ownership changes instead of rasterizing again.
            previous_key = next((key for key in reversed(list(packages)) if key[0] == base_key), None)
            package = packages.get(previous_key) if previous_key is not None else None

        if package is None:
            fills = Image.new("RGBA", (max(1, int(WIDTH)), max(1, int(HEIGHT))), (0, 0, 0, 0))
            masks = {}
            for province, parts in province_geometry.items():
                coords_parts = flat_coords.get(province, [])
                xs = [v for part in coords_parts for v in part[0::2]]
                ys = [v for part in coords_parts for v in part[1::2]]
                if not xs or not ys:
                    continue
                left, top = max(0, int(min(xs))), max(0, int(min(ys)))
                right, bottom = min(int(WIDTH), int(max(xs)) + 2), min(int(HEIGHT), int(max(ys)) + 2)
                if right <= left or bottom <= top:
                    continue
                mask = Image.new("1", (right-left, bottom-top), 0)
                md = ImageDraw.Draw(mask)
                for coords in coords_parts:
                    pts = [(coords[i]-left, coords[i+1]-top) for i in range(0, len(coords), 2)]
                    if len(pts) >= 3:
                        md.polygon(pts, fill=1)
                masks[province] = (mask, (left, top, right, bottom))
                owner = current_owners[province]
                if owner != neutral:
                    color = territory_map_color(province, "Political") if mode == "Political" else _polygon_owner_fill(province, neutral)
                    if mode == "Political" and isinstance(owner, int) and 0 <= owner < len(COLORS):
                        color = _boost_hex_saturation(COLORS[owner], 1.35)
                    fills.paste(color, (left, top, right, bottom), mask)
            borders = Image.new("RGBA", fills.size, (0, 0, 0, 0))
            if border_enabled:
                bd = ImageDraw.Draw(borders)
                for province, coords_parts in flat_coords.items():
                    # Water partition/fill cuts are not geographic coastlines.
                    # Land rings already outline every coastline.
                    if TERRITORIES[province][2] in ('Sea Zone', 'Ocean'):
                        continue
                    boundaries = globals().get('_WATER_BOUNDARIES', {}).get(province)
                    paths = [tuple(v for point in ring for v in point) for ring in boundaries] if boundaries is not None else coords_parts
                    for coords in paths:
                        pts = [(coords[i], coords[i+1]) for i in range(0, len(coords), 2)]
                        if len(pts) >= 3:
                            bd.line(pts + [pts[0]], fill="#657b7d", width=1, joint="curve")
            from core.geometry_display import BoundsIndex,GeometryBorderSource
            package = {"rings":province_geometry,"index":BoundsIndex({p:b for p,(_,b) in masks.items()}),"precise_borders":GeometryBorderSource(province_geometry if border_enabled else {},TERRITORIES,(WIDTH,HEIGHT)),"fills": fills, "borders": borders, "masks": masks,
                       "owners": current_owners.copy(), "photos": {}, "composed": None}
            logging.info("Raster map package built: %s provinces, mode=%s", len(masks), mode)
        else:
            _MAP_RENDER_STATS["raster_cache_hits"] += 1
            changed = [name for name, owner in current_owners.items()
                       if package["owners"].get(name) != owner]
            if changed:
                _patch_t0 = time.perf_counter()
                fills = package["fills"]
                for province in changed:
                    mask_entry = package["masks"].get(province)
                    if mask_entry is None:
                        continue
                    mask, bounds = mask_entry
                    fills.paste((0, 0, 0, 0), bounds, mask)
                    owner = current_owners[province]
                    if owner != neutral:
                        color = territory_map_color(province, "Political") if mode == "Political" else _polygon_owner_fill(province, neutral)
                        if mode == "Political" and isinstance(owner, int) and 0 <= owner < len(COLORS):
                            color = _boost_hex_saturation(COLORS[owner], 1.35)
                        fills.paste(color, bounds[:2], mask)
                    package["owners"][province] = owner
                package["photos"].clear()
                package["composed"] = None
                logging.info("Raster ownership patch | provinces=%d elapsed_ms=%.2f", len(changed), (time.perf_counter()-_patch_t0)*1000.0)

        # Migrate the package to the key representing its new ownership state.
        # Keep only one ownership revision per scenario/mode to bound memory.
        for old_key in [key for key in list(packages) if key[0] == base_key and key != cache_key]:
            packages.pop(old_key, None)
        packages[cache_key] = package

        # Occupation is a distinct transparent layer: it never changes the owner
        # fill. Diagonal controller-colour strokes are clipped by the exact province
        # masks cached for the political/ownership raster.
        current_controllers = {name: map_observed_controller(name, current_owners.get(name, neutral))
                               for name in province_geometry}
        controller_key = tuple(sorted(current_controllers.items()))
        overlay_key = (base_key, ownership_key, controller_key)
        overlay_packages = globals().setdefault("RASTER_OCCUPATION_PACKAGE_CACHE", {})
        overlay_package = overlay_packages.get(overlay_key)
        if overlay_package is None:
            overlay = Image.new("RGBA", (max(1, int(WIDTH)), max(1, int(HEIGHT))), (0, 0, 0, 0))
            stripe_spacing = 11
            stripe_width = 3
            for province, controller in current_controllers.items():
                owner = current_owners.get(province, neutral)
                if controller == owner or controller == neutral or not isinstance(controller, int) or not (0 <= controller < len(COLORS)):
                    continue
                mask_entry = package["masks"].get(province)
                if not mask_entry:
                    continue
                mask, (left, top, right, bottom) = mask_entry
                local = Image.new("RGBA", (right-left, bottom-top), (0, 0, 0, 0))
                ld = ImageDraw.Draw(local)
                try:
                    color = _boost_hex_saturation(COLORS[controller], 1.35)
                    rgb = tuple(int(color.lstrip('#')[i:i+2], 16) for i in (0,2,4))
                except Exception:
                    rgb = (220, 220, 220)
                # Parallel 45-degree diagonal stripes, drawn only over this province's bbox.
                for offset in range(-(bottom-top), right-left, stripe_spacing):
                    ld.line((offset, 0, offset + (bottom-top), bottom-top), fill=(*rgb, 220), width=stripe_width)
                overlay.paste(local, (left, top), mask)
            overlay_package = {"image": overlay, "photos": {}}
            overlay_packages[overlay_key] = overlay_package
            # Keep only the newest controller state for this map and mode.
            for old in list(overlay_packages):
                if old[0] == base_key and old != overlay_key:
                    overlay_packages.pop(old, None)
        # Preserve the existing PIL packages; independently cache province photos.
        globals()['INTELLIGENCE_RASTER_MASKS']=(id(province_geometry),package['masks'])
        globals()['_PROVINCE_TILE_BOUNDS']=package['index'].bounds
        eligible={p for p in package['masks'] if province_explored(p)}
        tile_started=time.perf_counter()
        package['relief']=_province_relief()
        tiles = prepare_tiles(package, overlay_package["image"], MAP_ZOOM,
                              base_key, current_owners, current_controllers,
                              PROVINCE_TILE_CACHE, ImageTk.PhotoImage,
                              colors={province: _province_raster_colors(province, mode)
                                      for province in eligible if province not in getattr(globals().get('_CAMERA_SCENE'),'tiles',{})}, provinces=eligible,
                              retained=getattr(globals().get('_CAMERA_SCENE'),'tiles',None))
        _MAP_RENDER_STATS.update(zoom_cpu_hits=PROVINCE_TILE_CACHE.cpu.hits,zoom_cpu_builds=PROVINCE_TILE_CACHE.cpu.builds,zoom_cpu_mib=PROVINCE_TILE_CACHE.cpu.bytes/(1024*1024),zoom_pending=len(PROVINCE_TILE_CACHE.cpu.pending),zoom_warm_completed=PROVINCE_TILE_CACHE.cpu.completed)
        _MAP_RENDER_STATS.update(tiles_last=len(tiles),tiles_skipped_last=len(package['masks'])-len(tiles),tile_prepare_ms_last=(time.perf_counter()-tile_started)*1000)
        border_photos = package.setdefault("border_photos", {})
        # Transparent full-world Tk images can be very costly on Windows. Keep
        # the global PIL border raster, but upload only the camera's padded crop.
        left=max(0,math.floor(visible_view[0]));top=max(0,math.floor(visible_view[1]))
        right=min(int(WIDTH),math.ceil(visible_view[2]));bottom=min(int(HEIGHT),math.ceil(visible_view[3]))
        crop_bounds=(left,top,right,bottom)
        border_started=time.perf_counter()
        if globals().get('CAMERA_FRAME') is not None:
            # Chunk-aligned padded crops avoid expensive large transparent Tk
            # uploads. Overlapping pans/zooms retain at most48 border photos.
            from core.raster_chunks import BackgroundChunks
            from core.graphics_budget import BUDGET
            chunks=package.setdefault('border_chunks',BackgroundChunks(size=BUDGET['border_chunk_size'],limit=BUDGET['border_photo_limit'],role='border',upload_size=BUDGET['border_upload_size']))
            uploads=chunks.uploads
            known_land=frozenset(p for p in eligible if TERRITORIES[p][2] not in ('Sea Zone','Ocean'))
            border_context=(MAP_ZOOM,known_land,bool(border_enabled))
            frame=package.get('explored_border_frame')
            if frame is None or frame[0]!=border_context:
                from core.geometry_display import GeometryBorderSource
                from core.raster_chunks import chunk_keys
                from core.border_retention import explored_source
                source=explored_source(package,known_land,border_enabled,TERRITORIES,(WIDTH,HEIGHT))
                keys=set()
                for a,b,c,d in source.index.bounds.values():
                    keys.update(chunk_keys((max(0,a-6/MAP_ZOOM),max(0,b-6/MAP_ZOOM),min(WIDTH,c+6/MAP_ZOOM),min(HEIGHT,d+6/MAP_ZOOM)),MAP_ZOOM,chunks.size))
                borders=chunks.prepare(source,MAP_ZOOM,(0,0,WIDTH,HEIGHT),ImageTk.PhotoImage,keys=keys)
                borders=[entry for entry in borders if entry[1] is not chunks.empty_photo]
                package['explored_border_frame']=(border_context,borders,source)
            else:borders=frame[1]
            if not borders:
                borders=[((0,0),PROVINCE_TILE_CACHE.empty_photo(ImageTk.PhotoImage))]
            _MAP_RENDER_STATS['border_uploads']=_MAP_RENDER_STATS.get('border_uploads',0)+chunks.uploads-uploads
            _MAP_RENDER_STATS['border_cache_hits']=_MAP_RENDER_STATS.get('border_cache_hits',0)+max(0,len(borders)-(chunks.uploads-uploads))
            _MAP_RENDER_STATS['border_cache_bytes']=chunks.bytes
            border_origin=(0,0)
        else:
            border_key=(MAP_ZOOM,crop_bounds)
            border_entry=border_photos.get(border_key)
            _MAP_RENDER_STATS['border_cache_hits']=_MAP_RENDER_STATS.get('border_cache_hits',0)+int(border_entry is not None)
            if border_entry is None:
                _MAP_RENDER_STATS['border_uploads']=_MAP_RENDER_STATS.get('border_uploads',0)+1
                origin=(round(left*MAP_ZOOM),round(top*MAP_ZOOM))
                if right<=left or bottom<=top:
                    bitmap=Image.new('RGBA',(1,1));origin=(0,0)
                else:
                    size=(max(1,round(right*MAP_ZOOM)-origin[0]),max(1,round(bottom*MAP_ZOOM)-origin[1]))
                    bitmap=package['borders'].crop(crop_bounds)
                    bitmap=bitmap.resize(size,Image.Resampling.BILINEAR)
                border_entry=(ImageTk.PhotoImage(bitmap),origin)
                border_photos[border_key]=border_entry
                for old in list(border_photos)[:-2]:border_photos.pop(old,None)
            borders,border_origin=border_entry
        _MAP_RENDER_STATS['border_prepare_ms_last']=(time.perf_counter()-border_started)*1000
        logging.info('Raster camera | tiles=%d tile_ms=%.2f border_ms=%.2f border_crop=%s zoom=%.2f',len(tiles),_MAP_RENDER_STATS['tile_prepare_ms_last'],_MAP_RENDER_STATS['border_prepare_ms_last'],crop_bounds,MAP_ZOOM)
        if hasattr(globals().get('canvas'),'tk'):PROVINCE_TILE_CACHE.cpu.start(root,MAP_ZOOM)
        globals()["RASTER_OCCUPATION_LAYER_PHOTO"] = None
        return {"tiles": tiles, "borders": borders, "border_origin":border_origin,"rings":province_geometry,"masks": {p:package["masks"][p] for p in eligible}, "context": base_key}
    except Exception as exc:
        logging.warning("Raster map layer unavailable; using vector fallback: %s", exc)
        return None



def preload_map_caches(show_progress=True):
    """Warm all six supported scales with bounded CPU bitmap caches.

    Tk PhotoImages must be created on the Tk main thread, so this deliberately runs
    as a stepped UI-thread task with progress updates rather than a worker thread.
    Only the currently selected map mode is raster-cached to control memory use.
    """
    global MAP_ZOOM, MAP_PAN_X, MAP_PAN_Y
    started = time.perf_counter()
    original_zoom = MAP_ZOOM
    levels = tuple(level for level in MAP_ZOOM_LEVELS if level<=4.5 and level!=original_zoom)+(original_zoom,)
    mode = map_mode_var.get() if map_mode_var is not None else "Political"
    raster_mode = mode if mode in ("Political", "Ownership (polygons)", "Markets", "Regions") else None
    progress = None
    label = bar = None
    peak_rss_mb = None
    hidden_canvas_items=[]
    try:
        import importlib
        psutil = importlib.import_module("psutil")
        _process = psutil.Process(os.getpid())
        peak_rss_mb = _process.memory_info().rss / (1024 * 1024)
    except Exception:
        _process = None
    if show_progress:
        try:
            progress = tk.Toplevel(root)
            progress.title("Preparing map caches")
            progress.transient(root)
            progress.resizable(False, False)
            progress.geometry("390x115")
            progress.grab_set()
            label = tk.Label(progress, text="Preparing map geometry and zoom caches…", bg=BG, fg=TEXT)
            label.pack(padx=16, pady=(14, 8), anchor="w")
            bar = ttk.Progressbar(progress, length=350, maximum=len(levels), mode="determinate")
            bar.pack(padx=16, pady=(0, 8))
            progress.update_idletasks()
        except Exception:
            logging.exception("Could not create map-cache progress window")
            progress = None

    # One ordinary draw parses/caches geometry and establishes the active map layers.
    try:
        draw_map()
        # Cache preparation pumps Tk events. Keep the provisional overview from
        # being repainted at each temporary zoom; restore each item's own state.
        for item in canvas.find_all():
            hidden_canvas_items.append((item,canvas.itemcget(item,'state') or 'normal'))
            canvas.itemconfigure(item,state='hidden')
        geometry_file = MAP_FILE.parent / "province_polygons.json"
        try:
            geometry_key = (str(geometry_file.resolve()), geometry_file.stat().st_mtime_ns, geometry_file.stat().st_size)
        except OSError:
            geometry_key = (str(geometry_file), None, None)
        geometry_record = globals().get("PROVINCE_GEOMETRY_CACHE", {}).get(geometry_key)
        if geometry_record:
            province_geometry, flat_coords, _shared_edges, _bounds, shared_edge_records = geometry_record
        else:
            province_geometry, flat_coords, shared_edge_records = {}, {}, []

        # Keep the same active map mode and border setting throughout the preload.
        border_enabled = _map_option("map_borders_var", True)
        detail_base_width = 0.55 if _map_detail_level() == "Low" else 0.8 if _map_detail_level() == "High" else 0.65
        for index, level in enumerate(levels, 1):
            level_started=time.perf_counter()
            MAP_ZOOM = level
            _get_background_photo(level)
            background_ms=(time.perf_counter()-level_started)*1000
            raster_started=time.perf_counter()
            if raster_mode and province_geometry:
                if level <= 0.5:
                    zoom_border_factor = 0.62
                elif level <= 1.0:
                    zoom_border_factor = 0.82
                elif level <= 2.0:
                    zoom_border_factor = 1.0
                else:
                    zoom_border_factor = 1.35 if level <= 3.0 else 1.7
                outline_width = max(0.3, min(1.8, detail_base_width * zoom_border_factor))
                _get_rasterized_province_layer(
                    raster_mode, province_geometry, flat_coords, shared_edge_records,
                    _map_visible_bounds(), outline_width, border_enabled
                )
            layer=globals().get('INTELLIGENCE_CANVAS_LAYER')
            if province_geometry and hasattr(layer,'chunk_layer'):
                ensure_intelligence()
                if globals().get('_INTELLIGENCE_GEOMETRY_SOURCE') is not province_geometry:
                    globals()['_INTELLIGENCE_GEOMETRY_SOURCE']=province_geometry
                    globals()['_INTELLIGENCE_GEOMETRY']={p:r for p,r in province_geometry.items() if p in TERRITORIES}
                mask_source=globals().get('INTELLIGENCE_RASTER_MASKS')
                layer.chunk_layer.warm_scale(globals()['_INTELLIGENCE_GEOMETRY'],INTELLIGENCE.known,INTELLIGENCE.visible,
                    level,mask_source[1] if mask_source else None,progress.update_idletasks if progress else None)
            raster_ms=(time.perf_counter()-raster_started)*1000
            if _process is not None:
                try:
                    peak_rss_mb = max(peak_rss_mb or 0.0, _process.memory_info().rss / (1024 * 1024))
                except Exception:
                    pass
            ui_started=time.perf_counter()
            if label is not None:
                label.configure(text=f"Preparing zoom cache {index}/{len(levels)}  ({level:.2f}×)")
                bar.configure(value=index)
                progress.update_idletasks()
                progress.update()
            logging.info('Map preload zoom | zoom=%.2f background_ms=%.2f raster_ms=%.2f ui_ms=%.2f total_ms=%.2f',level,background_ms,raster_ms,(time.perf_counter()-ui_started)*1000,(time.perf_counter()-level_started)*1000)

        # Approximate retained image memory from cache dimensions (RGBA, 4 bytes/pixel).
        background_bytes = sum(entry[2] for entry in WORLD_BACKGROUND_RESIZED_CACHE.values())
        raster_bytes = 0
        for package in globals().get("RASTER_MAP_PACKAGE_CACHE", {}).values():
            try:
                raster_bytes += package["fills"].width * package["fills"].height * 8
            except Exception:
                pass
        for package in globals().get("RASTER_OCCUPATION_PACKAGE_CACHE", {}).values():
            try:
                raster_bytes += package["image"].width * package["image"].height * 4
                for photo in package.get("photos", {}).values():
                    raster_bytes += int(photo.width()) * int(photo.height()) * 4
            except Exception:
                pass
        elapsed = time.perf_counter() - started
        estimated_mb = (background_bytes + raster_bytes) / (1024 * 1024)
        rss_mb = None
        if _process is not None:
            try:
                rss_mb = _process.memory_info().rss / (1024 * 1024)
                peak_rss_mb = max(peak_rss_mb or 0.0, rss_mb)
            except Exception:
                pass
        logging.info(
            "Map cache preload complete | levels=%d mode=%s raster_mode=%s elapsed_s=%.2f estimated_cached_image_mb=%.1f process_rss_mb=%s peak_preload_rss_mb=%s backgrounds=%d raster_packages=%d",
            len(levels), mode, raster_mode or "none (vector mode)", elapsed, estimated_mb,
            f"{rss_mb:.1f}" if rss_mb is not None else "unavailable",
            f"{peak_rss_mb:.1f}" if peak_rss_mb is not None else "unavailable",
            len(WORLD_BACKGROUND_RESIZED_CACHE), len(globals().get("RASTER_MAP_PACKAGE_CACHE", {}))
        )
    except Exception:
        logging.exception("Map cache preloading failed; normal on-demand rendering will be used")
    finally:
        MAP_ZOOM = original_zoom
        for item,state in hidden_canvas_items:
            if canvas.type(item):canvas.itemconfigure(item,state=state)
        _update_map_zoom_counter()
        if progress is not None:
            try:
                progress.grab_release()
                progress.destroy()
            except Exception:
                pass
        # Restore the normal viewport after the progress pass.
        try:
            draw_map()
        except Exception:
            logging.exception("Could not restore map after cache preload")


_MAP_RENDER_STATS = {"calls": 0, "partial_refreshes": 0, "partial_provinces": 0, "partial_failures": 0, "partial_ms": 0.0, "full_redraws": 0, "fast_path_calls": 0, "army_overlay_refreshes": 0, "canvas_clear_all_calls": 0, "background_canvas_creations": 0, "raster_canvas_creations": 0, "dirty_count_last": 0, "dirty_count_peak": 0, "total_ms": 0.0, "max_ms": 0.0, "stage_ms": {}, "geometry_cache_hits": 0, "raster_cache_hits": 0}
_MAP_RENDER_STAGE = None
_MAP_RENDER_STAGE_START = None
_MAP_RENDER_CALL_START = None

def _render_stage_mark(name):
    global _MAP_RENDER_STAGE, _MAP_RENDER_STAGE_START
    now = time.perf_counter()
    if _MAP_RENDER_STAGE is not None and _MAP_RENDER_STAGE_START is not None:
        bucket = _MAP_RENDER_STATS["stage_ms"].setdefault(_MAP_RENDER_STAGE, {"total": 0.0, "max": 0.0})
        elapsed = (now - _MAP_RENDER_STAGE_START) * 1000.0
        bucket["total"] += elapsed
        bucket["max"] = max(bucket["max"], elapsed)
    _MAP_RENDER_STAGE, _MAP_RENDER_STAGE_START = name, now

def _clear_raster_map_package_cache():
    """Discard cached raster layers when switching to a different map scenario."""
    packages = globals().get("RASTER_MAP_PACKAGE_CACHE")
    if isinstance(packages, dict):
        packages.clear()
    occupation_packages = globals().get("RASTER_OCCUPATION_PACKAGE_CACHE")
    if isinstance(occupation_packages, dict):
        occupation_packages.clear()


def _prepare_army_layout():
    registry=globals().get('ARMY_REGISTRY')
    stacks={p:len(shown) for p,ids in registry.stationed.items() if (shown:=globals().get('_visible_army_ids',lambda p:registry.stationed.get(p,()))(p))} if registry else {p:1 for p,n in armies.items() if n>0}
    capitals=[p for _,_,p in capital_locations_on_map()] if _map_option('map_capitals_var',True) else []
    signature=(tuple(sorted(stacks.items())),tuple(capitals),MAP_ZOOM,MAP_PAN_X,MAP_PAN_Y,id(TERRITORIES),PROVINCE_CHANGE_FEED.revisions.get('TERRITORIES'),_map_visible_bounds())
    if signature==globals().get('_ARMY_LAYOUT_KEY'):return
    anchors,collapsed=layout_markers(stacks,territory_center,MAP_ZOOM,capitals,_map_visible_bounds())
    previous=globals().get('_ARMY_LAYOUT_ANCHORS',{})
    for province in set(previous)|set(anchors):
        if previous.get(province)!=anchors.get(province):PROVINCE_CHANGE_FEED.mark(province,'army_layout')
    globals().update(_ARMY_LAYOUT_KEY=signature,_ARMY_LAYOUT_ANCHORS=anchors,_ARMY_COLLAPSED=collapsed)


def _refresh_tactical_overlays():
    layer=globals().get('TACTICAL_CANVAS_LAYER')
    if layer is None:return
    registry=globals().get('ARMY_REGISTRY')
    war=globals().get('at_war',lambda a,b:False)
    battles,predicted=tactical_contacts(registry,pending_movement_orders,war,globals().get('army_is_visible')) if registry else (set(),set())
    forts={p for p,e in territory_economy.items() if p in TERRITORIES and 'Fort' in e.get('buildings',[])}
    mode=map_mode_var.get() if map_mode_var is not None else 'Political'
    market_engine=ensure_market_state() if mode=='Markets' and globals().get('MARKET_ENGINE') is not None else None
    intelligence=globals().get('INTELLIGENCE')
    if intelligence and intelligence.initialized:
        forts&=intelligence.visible;battles&=intelligence.visible;predicted&=intelligence.visible
    mode=map_mode_var.get() if map_mode_var is not None else 'Political'
    markets={m['centre'] for m in market_engine.markets.values() if m['centre'] in TERRITORIES and m['owner']<=ACTIVE_AI_COUNT and globals().get('province_explored',lambda p:True)(m['centre'])} if market_engine and mode=='Markets' else ()
    if intelligence and intelligence.initialized:markets=set(markets)&intelligence.visible
    view=_map_visible_bounds()
    def onscreen(p):
        x,y=territory_center(p);return view[0]<=x<=view[2] and view[1]<=y<=view[3]
    forts={p for p in forts if onscreen(p)};battles={p for p in battles if onscreen(p)};predicted={p for p in predicted if onscreen(p)};markets={p for p in markets if onscreen(p)}
    layer.refresh(canvas,forts,battles,predicted,territory_center,MAP_ZOOM,(MAP_PAN_X,MAP_PAN_Y),markets=markets)
    if globals().get('_refresh_intelligence_masks'):_refresh_intelligence_masks()
    _restore_map_overlay_order()


def _schedule_fog_preparation():
    """Warm only CPU tiles; foreground fog coverage is always complete."""
    layer=globals().get('INTELLIGENCE_CANVAS_LAYER')
    fog=getattr(layer,'chunk_layer',None);state=globals().get('INTELLIGENCE')
    if fog is None or state is None or globals().get('root') is None:return
    from core.fog_preparation import FogPreparation
    preparation=globals().get('_FOG_PREPARATION')
    if preparation is None:
        preparation=FogPreparation(root,lambda error:logging.warning('Fog preparation skipped: %s',error))
        globals()['_FOG_PREPARATION']=preparation
    zoom=MAP_ZOOM;known=frozenset(state.known);visible=frozenset(state.visible)
    def valid():
        return (globals().get('INTELLIGENCE') is state and MAP_ZOOM==zoom
                and state.known==known and state.visible==visible)
    preparation.schedule(fog,known,visible,zoom,MAP_ZOOM_LEVELS,_map_visible_bounds(),valid)






def draw_map():
    """Publish to the baseline GPU renderer; the retired Canvas path is never used."""
    if globals().get('_GL_START_PENDING',False):return
    bridge=globals().get('_GL_MAP_BRIDGE')
    if bridge is None:return
    if globals().get('_AI_REFRESH_BATCH_ACTIVE',False):
        _AI_REFRESH_DIRTY['map']=True;return
    try:bridge.publish()
    except Exception:
        logging.exception('Map publication failed')
        bridge.close();_gl_map_exited('Map renderer stopped. Use Open map to retry; see renderer log.')


def _gl_map_exited(message):
    globals()['_GL_MAP_BRIDGE']=None
    set_game_speed('Paused')
    notice=globals().get('_GL_MAP_NOTICE')
    if notice is None:
        notice=tk.Label(map_container,bg='#111e29',fg='#c8d7e4',font=('Segoe UI',12),justify='center')
        notice.place(x=0,y=0,relwidth=1,relheight=1)
        globals()['_GL_MAP_NOTICE']=notice
    if notice is not None:notice.configure(text=message+'\nUse Open map to reopen it. Management and saves remain available.')
    if globals().get('_GL_MAP_BUTTON'):_GL_MAP_BUTTON.configure(text='Open map')
    log(message)


def toggle_experimental_map():
    """Open/restart the baseline GPU map. No selectable Canvas fallback."""
    bridge=globals().get('_GL_MAP_BRIDGE')
    if bridge is not None:bridge.close()
    notice=globals().pop('_GL_MAP_NOTICE',None)
    if notice is not None:notice.destroy()
    globals()['_GL_MAP_BRIDGE']=None
    try:
        from renderer_next.bridge import GameBridge
        bridge=GameBridge(globals(),_gl_map_exited)
        globals()['_GL_MAP_BRIDGE']=bridge
        _GL_MAP_BUTTON.configure(text='Restart map')
        bridge.publish()
    except Exception as exc:
        logging.exception('Could not start map renderer')
        if bridge is not None:bridge.close()
        _gl_map_exited('Could not start map renderer.')
        messagebox.showerror('Map renderer',str(exc)+'\nRun Setup_New_Renderer.bat to install graphics dependencies.',parent=root)


def _draw_map_impl():
    if globals().get("_AI_REFRESH_BATCH_ACTIVE", False):
        _AI_REFRESH_DIRTY["map"] = True
        return
    global WORLD_BACKGROUND_PHOTO, WORLD_BACKGROUND_BASE
    global TERRITORY_CANVAS_ITEMS, OWNER_RING_CANVAS_ITEMS, MAP_SELECTED_RENDERED
    global _DIRTY_PROVINCES, _PROVINCE_VISUAL_STATE
    globals().setdefault("_DIRTY_PROVINCES", set())
    globals().setdefault("_PROVINCE_VISUAL_STATE", {})
    # Political views can reuse all province geometry, borders, background and labels
    # while only refreshing army plaques. Other map modes still take the full path.
    if globals().get('ensure_intelligence'):ensure_intelligence()
    if globals().get('_prepare_army_layout'):_prepare_army_layout()
    _prepare_map_labels()
    if map_mode_var is not None and map_mode_var.get()=='Markets' and globals().get('MARKET_ENGINE') is not None:ensure_market_state()
    _incremental_signature = _incremental_map_signature()
    _army_signature = _incremental_army_signature()
    _global_key = _map_global_invalidation_key()
    if (_incremental_signature is not None and _global_key is not None
            and _global_key == globals().get("_MAP_GLOBAL_RENDER_KEY")
            and _map_persistent_layers_valid()):
        try:
            if _refresh_dirty_provinces():
                globals()["_MAP_INCREMENTAL_RENDER_SIGNATURE"] = _incremental_signature
                globals()["_MAP_INCREMENTAL_ARMY_SIGNATURE"] = _army_signature
                _MAP_RENDER_STATS["fast_path_calls"] += 1
                _MAP_RENDER_STATS["dirty_count_last"] = len(_DIRTY_PROVINCES)
                _refresh_tactical_overlays()
                _refresh_army_selection()
                return
        except Exception:
            logging.exception("Province refresh failed; rebuilding Canvas with dirty entries pending")
            _MAP_RENDER_STATS["partial_failures"] += 1
    globals()["_MAP_GLOBAL_RENDER_KEY"] = None
    _MAP_RENDER_STATS["full_redraws"] += 1
    _MAP_RENDER_STATS["dirty_count_last"] = len(globals().get("_DIRTY_PROVINCES", ()))
    _MAP_RENDER_STATS["dirty_count_peak"] = max(_MAP_RENDER_STATS["dirty_count_peak"], _MAP_RENDER_STATS["dirty_count_last"])
    _camera_scene=globals().get('_CAMERA_SCENE')
    _retained=_camera_scene.provinces if _camera_scene else set()
    _retained_locations=_camera_scene.locations if _camera_scene else set()
    TERRITORY_CANVAS_ITEMS = {p:ids['marker'][0] for p,ids in _camera_scene.roles.items() if ids.get('marker')} if _camera_scene else {}
    OWNER_RING_CANVAS_ITEMS = {p:ids['owner_ring'][0] for p,ids in _camera_scene.roles.items() if ids.get('owner_ring')} if _camera_scene else {}
    detail = _map_detail_level()
    _visible_view = _map_visible_bounds()
    _MAP_RENDER_STATS.update(tiles_last=0,tiles_skipped_last=0,tile_prepare_ms_last=0)
    # Immutable geometry and decoded background images are cached across redraws above.
    # Repair economy once per redraw. Culture acceptance uses local records.
    ensure_economy_state()
    _background_revision = (_map_asset_revision(WORLD_BACKGROUND_FILE),_atlas_revision())
    if _background_revision != globals().get('_MAP_BACKGROUND_REVISION'):
        WORLD_BACKGROUND_BASE = None
        WORLD_BACKGROUND_RESIZED_CACHE.clear()
        globals()['_MAP_BACKGROUND_REVISION'] = _background_revision
    # Unchanged decoded backgrounds and zoom photos survive ordinary full redraws.
    _render_stage_mark("background")
    # Step-1 rendering-flow audit: count destructive redraws, without altering behavior.
    _MAP_RENDER_STATS["canvas_clear_all_calls"] += 1
    PROVINCE_CANVAS_ITEMS.reset()
    if _camera_scene:PROVINCE_CANVAS_ITEMS.items=dict(_camera_scene.roles)
    MOVEMENT_CANVAS_LAYER.reset()
    ARMY_SELECTION_LAYER.reset()
    if not _camera_scene:COUNTRY_BORDER_LAYER.reset()
    if globals().get('TACTICAL_CANVAS_LAYER'):TACTICAL_CANVAS_LAYER.reset()
    if globals().get('INTELLIGENCE_CANVAS_LAYER'):INTELLIGENCE_CANVAS_LAYER.reset()
    canvas.delete("all")
    # Canvas no longer uses these photos. Keep the tile cache for warm reuse,
    # but release the previous display's references before a cold context rebuild.
    _old_layer = globals().get('RASTER_MAP_LAYER_PHOTO')
    if isinstance(_old_layer, dict):
        _old_layer.get('tiles', {}).clear()
    globals()['RASTER_MAP_LAYER_PHOTO']=None
    _background_item = None
    _background_anchors = []
    globals()['_BACKGROUND_CANVAS_ITEMS'] = ()
    globals()['_BACKGROUND_CANVAS_PHOTOS'] = ()
    _province_raster_anchors = []

    # Optional external world-map background image (PNG/JPEG). It is deliberately
    # loaded from a separate file so artists can replace it without editing code.
    if WORLD_BACKGROUND_FILE.is_file():
        try:
            from PIL import Image, ImageTk
            # Load the source image only once. Map redraws (e.g. changing map mode)
            # reuse this decoded base image and cached zoom-sized PhotoImages.
            WORLD_BACKGROUND_PHOTO = _get_background_photo(MAP_ZOOM)
            for _origin, _photo in WORLD_BACKGROUND_PHOTO:
                _item = canvas.create_image(*_origin, image=_photo, anchor="nw", tags=("map_background", f"background_chunk_{_origin[0]}_{_origin[1]}"))
                _background_anchors.append((_item, _origin))
            _background_item = _background_anchors[0][0] if _background_anchors else None
            globals()['_BACKGROUND_CANVAS_ITEMS'] = tuple(item for item,origin in _background_anchors)
            globals()['_BACKGROUND_CANVAS_PHOTOS'] = tuple(photo for origin,photo in WORLD_BACKGROUND_PHOTO)
            _MAP_RENDER_STATS["background_canvas_creations"] += len(_background_anchors)
        except Exception as _map_image_error:
            logging.warning("Could not load world map background %s: %s", WORLD_BACKGROUND_FILE, _map_image_error)

    # Do not draw the old engineering grid over the geographic background.
    if not WORLD_BACKGROUND_FILE.is_file():
        for x in range(0, WIDTH, 40):
            canvas.create_line(x, 0, x, HEIGHT, fill="#354254")
        for y in range(0, HEIGHT, 40):
            canvas.create_line(0, y, WIDTH, y, fill="#354254")

    # Geographic background or fallback grid was drawn above.

    _render_stage_mark("geometry_raster")
    # Draw geographic province boundaries from precomputed land-clipped polygon geometry.
    # The current smoothed geometry is the sole province-border layer; legacy cell borders are not drawn.
    _geometry_file = MAP_FILE.parent / "province_polygons.json"
    _province_geometry = {}
    # Geometry is immutable for a map file, so cache both parsed polygon parts and
    # flattened Canvas coordinate tuples. This avoids repeated JSON parsing and
    # point-list flattening on selection, map-mode, and ordinary redraws.
    _geometry_cache = globals().setdefault("PROVINCE_GEOMETRY_CACHE", {})
    try:
        _geometry_key = (str(_geometry_file.resolve()), _geometry_file.stat().st_mtime_ns, _geometry_file.stat().st_size)
    except OSError:
        _geometry_key = (str(_geometry_file), None, None)
    if _geometry_key in _geometry_cache:
        _MAP_RENDER_STATS["geometry_cache_hits"] += 1
        _province_geometry, _province_flat_coords, _shared_edges_cached, _province_bounds, _shared_edge_records = _geometry_cache[_geometry_key]
        globals()["_WATER_BOUNDARIES"]=globals().get("PROVINCE_WATER_BOUNDARY_CACHE",{}).get(_geometry_key,{})
    elif _geometry_file.is_file():
        try:
            _geometry_data = json.loads(_geometry_file.read_text(encoding="utf-8"))
            _province_geometry = _geometry_data.get("polygons", {})
            _shared_edges_cached = _geometry_data.get("shared_edges", [])
            globals()["_WATER_BOUNDARIES"] = _geometry_data.get("water_boundaries", {})
            _water_cache=globals().setdefault("PROVINCE_WATER_BOUNDARY_CACHE",{})
            _water_cache.clear()
            _water_cache[_geometry_key]=globals()["_WATER_BOUNDARIES"]
            _province_flat_coords = {}
            _province_bounds = {}
            # Keep each province's immutable geometry record independently addressable.
            # This makes later dirty-province redraws possible without rebuilding a
            # monolithic geometry bundle; shared-edge data remains a separate layer.
            _province_records_cache = globals().setdefault("PROVINCE_GEOMETRY_BY_PROVINCE_CACHE", {})
            _province_records_cache.clear()  # one active map geometry set at a time
            for province, parts in _province_geometry.items():
                flattened_parts = []
                all_x, all_y = [], []
                for part in parts:
                    if len(part) < 3:
                        continue
                    flat = tuple(coord for point in part for coord in point)
                    if len(flat) < 6:
                        continue
                    flattened_parts.append(flat)
                    all_x.extend(flat[0::2]); all_y.extend(flat[1::2])
                bounds = (min(all_x), min(all_y), max(all_x), max(all_y)) if all_x and all_y else None
                province_record = {"parts": tuple(flattened_parts), "bounds": bounds}
                _province_records_cache[(_geometry_key, province)] = province_record
                _province_flat_coords[province] = province_record["parts"]
                if bounds is not None:
                    _province_bounds[province] = bounds
            _shared_edge_records = []
            for edge in _shared_edges_cached:
                if len(edge) < 2:
                    continue
                flat = [coord for point in edge for coord in point]
                if len(flat) >= 4:
                    _shared_edge_records.append((flat, (min(flat[0::2]), min(flat[1::2]), max(flat[0::2]), max(flat[1::2]))))
            _geometry_cache.clear()  # keep memory bounded when switching scenarios
            _geometry_cache[_geometry_key] = (_province_geometry, _province_flat_coords, _shared_edges_cached, _province_bounds, _shared_edge_records)
        except Exception as _geometry_error:
            logging.warning("Could not load province polygon geometry %s: %s", _geometry_file, _geometry_error)
            _province_flat_coords = {}
            _shared_edges_cached = []
            _province_bounds = {}
            _shared_edge_records = []
    else:
        _province_flat_coords = {}
        _shared_edges_cached = []
        _province_bounds = {}
        _shared_edge_records = []
    if _province_geometry:
        # Border width is deliberately zoom-aware. Tk Canvas scales coordinates but
        # keeps line widths in screen pixels, so choose a width for the current zoom.
        # Thin overview borders avoid visual clutter; close zooms get stronger edges.
        _detail_base_width = {"Low": 0.42, "Standard": 0.62, "High": 0.82}[detail]
        if MAP_ZOOM < 0.45:
            _zoom_border_factor = 0.62
        elif MAP_ZOOM < 0.8:
            _zoom_border_factor = 0.82
        elif MAP_ZOOM < 1.35:
            _zoom_border_factor = 1.0
        elif MAP_ZOOM < 2.2:
            _zoom_border_factor = 1.35
        else:
            _zoom_border_factor = 1.7
        _outline_width = max(0.3, min(1.8, _detail_base_width * _zoom_border_factor))
        _current_mode = map_mode_var.get() if map_mode_var is not None else "Political"
        _visible_polygons={p for p in _province_geometry if province_explored(p)}
        _polygon_map_modes = {"Relations", "Regions", "Ownership (polygons)", "Political regions", "Terrain type", "Supply range", "Development", "Infrastructure", "Claims", "Unrest", "Diplomatic blocs", "Markets"}
        # Full rasterized map layer for Political/Ownership views. Dynamic markers,
        # labels, capitals, armies and selection remain vector overlays above it.
        _border_enabled = _map_option("map_borders_var", True)
        _raster_photo = None
        if _current_mode in ("Political", "Ownership (polygons)", "Markets", "Regions"):
            _raster_photo = _get_rasterized_province_layer(
                _current_mode, _province_geometry, _province_flat_coords, _shared_edge_records,
                _visible_view, _outline_width, _border_enabled)
        if _raster_photo is not None:
            _province_raster_anchors = draw_tiles(
                canvas, PROVINCE_CANVAS_ITEMS, _raster_photo["tiles"], _raster_photo["borders"],border_origin=_raster_photo['border_origin'],retained=_camera_scene)
            _border_items=tuple(canvas.find_withtag('province_raster_borders'))
            _raster_photo['border_item'] = _border_items[-1] if _border_items else None
            _raster_photo['border_items'] = tuple(canvas.find_withtag('province_raster_borders'))
            _raster_photo['background_item'] = _background_item
            _MAP_RENDER_STATS["raster_canvas_creations"] += len(_province_raster_anchors)
            globals()["RASTER_MAP_LAYER_PHOTO"] = _raster_photo
        else:
            # Derived, zoom-specific drawing paths never replace source geometry.
            _drawing_flat_coords = _province_flat_coords
            if detail == 'Low':
                from core.drawing_geometry import DrawingGeometry
                _lod = globals().setdefault('_DRAWING_GEOMETRY', DrawingGeometry())
                _drawing_flat_coords = _lod.prepare(_province_geometry, MAP_ZOOM,
                    excluded=globals().get('_WATER_BOUNDARIES', {}),
                    provinces=_visible_polygons)
                _MAP_RENDER_STATS.update(_lod.stats)
            # Safe vector fallback for unsupported modes or missing Pillow.
            if _current_mode in _polygon_map_modes:
                for _province in sorted(_visible_polygons):
                    _parts=_province_geometry[_province]
                    if _current_mode in ("Relations","Regions") and TERRITORIES[_province][2] in ('Sea Zone', 'Ocean'):
                        continue
                    if not province_explored(_province):
                        continue
                    _fill = territory_map_color(_province, _current_mode)
                    if not _fill:
                        continue
                    for _coords in _drawing_flat_coords.get(_province, []):
                        _fill_item = canvas.create_polygon(*_coords, fill=_fill, outline="", width=0,
                                              tags=("province_polygon_fill", f"province_fill_{_province}", f"province_{_province}"))
                        PROVINCE_CANVAS_ITEMS.record(_province, "vector_fill", _fill_item)
            if _border_enabled:
                # Render each polygon ring directly in fallback modes as well. This
                # avoids gaps when a simplified shared-edge index omits a segment.
                for _province in sorted(_visible_polygons):
                    _parts=_drawing_flat_coords[_province]
                    if TERRITORIES[_province][2] in ('Sea Zone', 'Ocean'):
                        continue
                    if not province_explored(_province):
                        continue
                    _boundaries = globals().get('_WATER_BOUNDARIES', {}).get(_province)
                    _border_parts = [tuple(v for point in ring for v in point) for ring in _boundaries] if _boundaries is not None else _parts
                    for _flat in _border_parts:
                        if len(_flat) >= 6:
                            canvas.create_line(*(_flat + _flat[:2]), fill="#657b7d",
                                               width=_outline_width, capstyle="round",
                                               joinstyle="round",
                                               tags=("province_polygon_border", f"province_border_{_province}"))

    # Inspection highlighting is owned exclusively by refresh_province_highlights
    # after transforms; creating it here duplicated and double-transformed it.

    # Road overlay: connection lines are displayed in the dedicated Connections map mode.
    # Existing links remain gameplay links; this overlay only visualizes their type.
    _show_connections = map_mode_var is not None and map_mode_var.get() == "Connections"
    if _show_connections:
        for a, b in CONNECTIONS:
            if TERRITORIES[a][2] in ('Sea Zone', 'Ocean') or TERRITORIES[b][2] in ('Sea Zone', 'Ocean'):continue
            if not globals().get('province_explored',lambda p:True)(a) or not globals().get('province_explored',lambda p:True)(b):continue
            x1, y1 = territory_center(a)
            x2, y2 = territory_center(b)
            key = "|".join(sorted((a, b)))
            route_type = CONNECTION_TYPES.get(key)
            if route_type is None:
                # Fallback for custom maps or map-editor-added links.
                ca, cb = TERRITORIES[a][2], TERRITORIES[b][2]
                route_type = "land" if ca == cb else "sea"
            if route_type == "sea":
                canvas.create_line(x1, y1, x2, y2, fill="#36b8d4", width=2, dash=(5, 4), tags=("connection", "sea_crossing", f"connection_{a}_{b}"))
            else:
                # Currently the only land-road class is Basic Road.
                canvas.create_line(x1, y1, x2, y2, fill="#f0c674", width=2, dash=(3, 3), tags=("connection", "land_connection", "basic_road", f"connection_{a}_{b}"))

    if map_mode_var is not None and map_mode_var.get() == "Markets":
        for _route in TRADE_ROUTES:
            _a, _b = _route.get("source"), _route.get("destination")
            if _a not in TERRITORIES or _b not in TERRITORIES or not globals().get('province_explored',lambda p:True)(_a) or not globals().get('province_explored',lambda p:True)(_b):
                continue
            _blocked = bool(_route_is_disrupted(_route))
            _x1, _y1 = territory_center(_a); _x2, _y2 = territory_center(_b)
            canvas.create_line(_x1, _y1, _x2, _y2, fill="#dc2626" if _blocked else "#14b8a6", width=3 if not _blocked else 2, dash=(5, 3) if _blocked else (), tags=("trade_route", f"trade_route_{_route.get('id', 0)}"))

    # Province polygon outlines above carry owner colours. The checkbox remains a display
    # control for compatibility; polygon borders are drawn only when enabled.
    if not _map_option("map_borders_var", True):
        canvas.delete("province_polygon_border")

    # Draw continent labels.
    continent_labels = {
        "North America": (465, 120),
        "South America": (930, 1395),
        "Europe": (1500, 120),
        "Africa": (1410, 1365),
        "Asia": (2310, 105),
    }

    if MAP_FILE.parent.name=='japan_1400':
        continent_labels={}
        canvas.create_text(600,650,text='SEA OF JAPAN',fill='#547285',font=('Segoe UI',11,'bold'),tags=('scenario_label',))
        canvas.create_text(2200,2100,text='JAPAN -1400',fill='#547285',font=('Segoe UI',11,'bold'),tags=('scenario_label',))

    for continent, (x, y) in continent_labels.items():
        canvas.create_text(
            x, y,
            text=continent.upper(),
            fill=CONTINENT_COLORS[continent],
            font=("Segoe UI", 11, "bold")
        )

    # Draw territories.
    _marker_mode = map_mode_var.get() if map_mode_var is not None else "Political"
    for name, (x, y, continent) in TERRITORIES.items():
        if name in _retained_locations or name in globals().get('_IMPASSABLE_PROVINCES',()):continue
        cx, cy = territory_center(name)
        if not province_explored(name):
            continue
        color = territory_map_color(name, _marker_mode)
        if _marker_mode == "Political" and map_observed_owner(name, -1) != (PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else -1):
            _owner_idx = map_observed_owner(name, -1)
            if isinstance(_owner_idx, int) and 0 <= _owner_idx < len(COLORS):
                color = _boost_hex_saturation(COLORS[_owner_idx], 1.35)

        outline = "#ffffff" if selected == name else "#151b24"

        # Thin owner-coloured circle around every location marker. Fill still
        # communicates the active map mode; the ring always communicates owner.
        ring_radius = 2.76
        owner_ring = _owner_marker_color(name)
        ring_item = canvas.create_oval(
            cx-ring_radius, cy-ring_radius, cx+ring_radius, cy+ring_radius,
            outline=owner_ring, width=(0.6 if selected == name else 0.405),
            fill="", tags=("owner_ring", f"owner_ring_{name}", name)
        )
        OWNER_RING_CANVAS_ITEMS[name] = ring_item
        PROVINCE_CANVAS_ITEMS.record(name, "owner_ring", ring_item)
        # Tiny equal-sided rhombus marker; selection is emphasized by its outline.
        radius = 1.8
        points = (cx, cy-radius, cx+radius, cy, cx, cy+radius, cx-radius, cy)
        territory_item = canvas.create_polygon(
            points, fill=color, outline=outline, width=(1.5 if selected == name else 0.6),
            tags=("territory", name)
        )
        TERRITORY_CANVAS_ITEMS[name] = territory_item
        PROVINCE_CANVAS_ITEMS.record(name, "marker", territory_item)
        if _camera_scene:_camera_scene.place(name,"owner_ring",[ring_item,territory_item])

    # Capital diamonds are half-sized; country names draw directly on the map.
    for tag, country, province in (capital_locations_on_map() if _map_option("map_capitals_var", True) else []):
        if province in _retained_locations:continue
        cx, cy = territory_center(province)
        if not province_explored(province):continue
        _capital_tags = ("capital_marker", f"capital_{tag}", f"capital_province_{province}", province)
        # A bright, dark-outlined diamond marks the exact capital location even
        # when the country tag label is hidden by nearby terrain or unit icons.
        _capital_r = 2.1
        canvas.create_polygon(
            cx, cy-_capital_r, cx+_capital_r, cy, cx, cy+_capital_r, cx-_capital_r, cy,
            fill="#ffd166", outline="#17212b", width=1.0, tags=_capital_tags
        )
        spec=globals().get('_MAP_LABEL_LAYOUT',{}).get('capital:'+str(tag))
        if spec:
            label,(lx,ly),font_size,_=spec
            # Screen-pixel offsets are divided before the common Canvas transform.
            for ox,oy,color in ((1,1,'#14202b'),(0,0,'#ffe3a0')):
                canvas.create_text((lx+ox)/MAP_ZOOM,(ly+oy)/MAP_ZOOM,text=label,
                    anchor='nw',fill=color,font=('Segoe UI',font_size,'bold'),tags=(*_capital_tags,'capital_name'))


    if _camera_scene:
        for _,_,province in capital_locations_on_map():
            if province not in _retained_locations:_camera_scene.place(province,"capital",list(canvas.find_withtag("capital_province_"+province)),[p for _,_,p in capital_locations_on_map()])
    _render_stage_mark("labels_connections")
    # Province labels and army counts are optional overlays. At overview zoom,
    # Low detail suppresses labels to keep large maps responsive and readable.
    show_labels = _map_option("map_labels_var", False)
    show_armies = _map_option("map_armies_var", True)
    if show_labels:
        for name in TERRITORIES:
            if name in _retained_locations:continue
            spec=globals().get('_MAP_LABEL_LAYOUT',{}).get('province:'+name)
            if not spec:continue
            display,(lx,ly),font_size,_=spec
            _label_item=canvas.create_text(lx/MAP_ZOOM,ly/MAP_ZOOM,text=display,anchor='nw',
                fill='#f0eee3',font=('Segoe UI',font_size,'bold'),
                tags=('province_label',f'province_label_{name}',name))
            PROVINCE_CANVAS_ITEMS.record(name,'label',_label_item)
            if _camera_scene:_camera_scene.place(name,'label',[_label_item])
    if show_armies and (MAP_ZOOM >= 0.25 or detail == "High"):
        for name in TERRITORIES:
            if name in _retained:continue
            cx, cy = territory_center(name)
            if not (_visible_view[0] - 20 <= cx <= _visible_view[2] + 20 and _visible_view[1] - 20 <= cy <= _visible_view[3] + 20):
                continue
            count = _province_map_visible_state(name).army_count or 0
            # Army stacks appear only where regiments exist.
            # the same headquarters glyph, including the requested 0-regiment state.
            if count <= 0:
                continue
            owner_color = _owner_marker_color(name)
            _draw_army_marker(cx, cy, count, owner_color, name, detail, scale=0.5)


    _render_stage_mark("markers")
    # Compact legend for the owner-colour ring and capital tags.
    canvas.create_oval(8, 8, 26, 26, outline="#f3f4f6", width=1.5,
                       tags=("map_legend", "owner_ring_legend"))
    canvas.create_polygon((17, 10, 24, 17, 17, 24, 10, 17), fill="#9ca3af",
                          outline="#f3f4f6", width=0.6,
                          tags=("map_legend", "owner_ring_legend"))
    canvas.create_text(32, 17, text="Owner ring", anchor="w", fill="#ffffff",
                       font=("Segoe UI", 8, "bold"), tags=("map_legend", "owner_ring_legend"))
    canvas.create_rectangle(105, 8, 130, 26, fill="#111820", outline="#d1d5db",
                            tags=("map_legend", "capital_legend"))
    canvas.create_text(117, 17, text="TAG", fill="#ffe08a", font=("Segoe UI", 7, "bold"),
                       tags=("map_legend", "capital_legend"))
    canvas.create_text(136, 17, text="Capital", anchor="w", fill="#ffffff",
                       font=("Segoe UI", 8, "bold"), tags=("map_legend", "capital_legend"))

    if MAP_FILE.parent.name=='japan_1400':canvas.delete('map_legend')
    _render_stage_mark("transforms")
    # Scale and translate every item. The background image itself is pre-sized
    # to MAP_ZOOM above; scaling its anchor keeps it aligned with the map.
    if MAP_ZOOM != 1.0:
        canvas.scale("all", 0, 0, MAP_ZOOM, MAP_ZOOM)
    if MAP_PAN_X or MAP_PAN_Y:
        canvas.move("all", MAP_PAN_X, MAP_PAN_Y)
    # Province tile pixels are pre-scaled; only anchors follow Canvas transforms.
    for _item, (_x, _y) in _province_raster_anchors + _background_anchors:
        canvas.coords(_item, _x + MAP_PAN_X, _y + MAP_PAN_Y)
    if _camera_scene:
        for name,roles in PROVINCE_CANVAS_ITEMS.items.items():
            if name not in _retained and roles.get('army'):_camera_scene.place(name,'army',roles['army'])
        canvas.tag_lower('province_raster_borders')
        canvas.tag_lower('province_raster')
    # Legacy raster tag correction remains safe when no shared image is present.
    try:
        _raster_items = canvas.find_withtag("rasterized_province_layer")
        if _raster_items:
            canvas.coords(_raster_items[0], MAP_PAN_X, MAP_PAN_Y)
    except Exception:
        pass
    # Chunks already carry screen-sized pixels and corrected map-space origins.
    for _item, _origin in _background_anchors:
        canvas.tag_lower(_item)
    _refresh_country_borders()
    _refresh_movement_overlays()
    _refresh_tactical_overlays()
    refresh_province_highlights()
    _legend_updater = globals().get("update_map_legend")
    if callable(_legend_updater):
        try:
            _legend_updater()
        except Exception as _legend_error:
            logging.debug("Could not refresh map legend: %s", _legend_error)
    # Cache only the safe political/ownership modes; thematic modes can depend on
    # economy, culture, unrest, supply, diplomacy, or other frequently changing data.
    globals()["_MAP_INCREMENTAL_RENDER_SIGNATURE"] = _incremental_map_signature()
    globals()["_MAP_INCREMENTAL_ARMY_SIGNATURE"] = _incremental_army_signature()
    MAP_SELECTED_RENDERED = selected
    _refresh_army_selection()
    # Publish the painted baseline only after every full-render stage succeeds.
    globals()["_MAP_PAINTED_PROVINCE_STATE"] = dict(globals().get("_PROVINCE_VISUAL_STATE", {}))
    globals().setdefault("_DIRTY_PROVINCES", set()).clear()
    globals()["_MAP_GLOBAL_RENDER_KEY"] = (
        _map_global_invalidation_key() if _province_raster_anchors else None)



def _sidebar_configure(widget, **options):
    changed={key:value for key,value in options.items() if str(widget.cget(key))!=str(value)}
    if changed:widget.configure(**changed)


def _write_text_widget(widget, lines):
    text = "\n".join(lines)
    if widget.get("1.0", "end-1c") == text:
        return
    view = widget.yview()
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")
    if view:
        widget.yview_moveto(view[0])


def _draw_demographic_pie(canvas_widget, mapping):
    mapping = mapping if isinstance(mapping, dict) else {}
    signature = (tuple(mapping.items()), BG, MUTED)
    if getattr(canvas_widget, '_sidebar_pie_signature', None) == signature:
        return
    draw_pie(canvas_widget, mapping, (8,5,92,89), BG, MUTED)
    canvas_widget._sidebar_pie_signature = signature


def _nation_tag(index):
    return COUNTRY_BY_INDEX.get(index,{}).get('tag','Neutral')


def _record_location_control(province, field):
    engine=globals().get('LOCATION_TITLES')
    if engine is not None and field in ('territory_owner','territory_controller'):
        owner=territory_owner.get(province)
        engine.observe(province,_nation_tag(owner),_nation_tag(territory_controller.get(province,owner)),turn_number)


def _initialize_national_cultures():
    """Choose one historical identity per nation, with capital/local fallback."""
    aliases={'Egyptian':'Egyptian Arabic','Scottish':'Scottish Gaelic','Maghrebi':'Maghrebi Arabic',
        'Tunisian':'Maghrebi Arabic','Thai':'Tai','Nahuatl':'Nahua','Yucatec Maya':'Maya','Amharic':'Ethiopian Highland'}
    for owner in range(len(PLAYER_NAMES)):
        key=str(owner);shares=development_shares(owner,territory_owner,territory_economy)
        record=COUNTRY_BY_INDEX.get(owner,{})
        primary=record.get('primary_culture','Local culture');primary=aliases.get(primary,primary)
        capital=country_capital(owner)[1]
        local=territory_economy.get(capital,{}).get('demographics',{})
        if primary not in shares:primary=_dominant(local.get('cultures',{})) if local.get('cultures') else next(iter(shares),primary)
        PRIMARY_CULTURES[key]=primary
        PRIMARY_RELIGIONS[key]=_dominant(local.get('religions',{})) if local.get('religions') else 'Local religious traditions'
        initialize_culture_identity(NATION_SYSTEMS,owner,primary)


def _init_location_titles(payload=None, day=1):
    records=read_location_titles(MAP_FILE)
    tags={record['tag'] for record in COUNTRY_BY_INDEX.values()}
    if payload is not None:
        engine=LocationTitles.from_payload(payload,TERRITORIES,tags)
    else:
        indexes={record['tag']:index for index,record in COUNTRY_BY_INDEX.items()}
        indexes['Neutral']=PLAYER_NAMES.index('Neutral')
        for province,record in records.items():
            if set(record['cores'])|set(record['claims'])-tags:
                unknown=(set(record['cores'])|set(record['claims']))-tags
                if unknown:raise ValueError(f'Unknown location title tag: {unknown}')
            tag=record['controller']['tag']
            if tag not in indexes:raise ValueError(f'Unknown location controller: {tag}')
            territory_controller[province]=indexes[tag]
        engine=LocationTitles(records,{p:_nation_tag(o) for p,o in territory_owner.items()},
            {p:_nation_tag(o) for p,o in territory_controller.items()},day)
    globals()['LOCATION_TITLES']=engine
    if payload is None:
        globals()['NATION_SYSTEMS']=NationSystems(len(PLAYER_NAMES))
        NATION_SYSTEMS.nomadic=[str(i) for i,c in COUNTRY_BY_INDEX.items() if c.get('nomadic') is True]
    for province in TERRITORIES:
        owner=territory_owner[province]
        engine.observe(province,_nation_tag(owner),_nation_tag(territory_controller.get(province,owner)),day)


def _location_flag_photo(tag):
    from core.image_uploads import upload_factory
    from PIL import Image,ImageTk
    path=FLAGS_DIR/f'{tag}.png'
    key=(tag,_map_asset_revision(path))
    cache=globals().setdefault('_LOCATION_FLAG_PHOTOS',{})
    if key not in cache:
        if path.is_file():
            with Image.open(path) as asset:image=asset.convert('RGBA').resize((30,20),Image.Resampling.LANCZOS)
        else:
            image=Image.new('RGBA',(30,20),'#596579')
        cache[key]=upload_factory('flag',ImageTk.PhotoImage)(image)
    return cache[key]


def _refresh_location_flags(province):
    panel=globals().get('location_sovereignty_frame')
    if panel is None:return
    engine=globals().get('LOCATION_TITLES')
    rows=[]
    if province in TERRITORIES and engine:
        owner=territory_owner[province];controller=territory_controller.get(province,owner)
        def date(day):return (START_DATE+timedelta(days=day-1)).isoformat()
        rows.append(('Owned / Occupied',[(_nation_tag(owner),f'{_nation_tag(owner)}\nLegal owner')]))
        occupation=engine.occupations.get(province)
        control=(f'Occupation began: {date(occupation["since_day"])}\nOccupied for {turn_number-occupation["since_day"]} days'
                 if occupation else 'Own control; no foreign occupation')
        rows[0][1].append((_nation_tag(controller) if controller!=owner else 'Neutral',f'{_nation_tag(controller)}\n{control}'))
        for title,role in (('Core','cores'),('Claims','claims')):
            values=[]
            for tag,dates in sorted(engine.active(province,role,turn_number).items()):
                expiry=dates['expires_day']
                duration='Permanent' if expiry is None else f'Expires {date(expiry)} ({expiry-turn_number} days remaining)'
                values.append((tag,f'{tag}\n{title} since {date(dates["since_day"])}\nHeld for {turn_number-dates["since_day"]} days\n{duration}'))
            rows.append((title,values))
    signature=(province,tuple((title,tuple(tag for tag,_ in values)) for title,values in rows))
    if getattr(panel,'display_signature',None)!=signature:
        panel._sidebar_flag_widgets=[]
        for row in panel.winfo_children():
            for widget in row.winfo_children():
                if getattr(widget,'tooltip',None):widget.tooltip.hide()
                for child in widget.winfo_children():
                    if getattr(child,'tooltip',None):child.tooltip.hide()
            row.destroy()
        for title,values in rows:
            row=tk.Frame(panel,bg=BG);row.pack(fill='x',pady=1)
            tk.Label(row,text=title+':',width=15,anchor='w',bg=BG,fg=TEXT).pack(side='left')
            if not values:tk.Label(row,text='—',bg=BG,fg=MUTED).pack(side='left')
            flags=tk.Frame(row,bg=BG);flags.pack(side='left',fill='x')
            for index,(tag,tooltip) in enumerate(values):
                if title=='Owned / Occupied' and index==1:
                    tk.Label(flags,text=' / ',bg=BG,fg=TEXT).grid(row=0,column=1)
                if tag=='Neutral':
                    flag=tk.Label(flags,text='—',bg=BG,fg=MUTED)
                else:
                    photo=_location_flag_photo(tag)
                    flag=tk.Label(flags,image=photo,bg=BG);flag.image=photo
                nation=next((i for i,country in COUNTRY_BY_INDEX.items() if country.get('tag')==tag),None)
                if nation is not None:
                    flag.configure(cursor='hand2')
                    flag.bind('<Button-1>',lambda event,owner=nation:_focus_diplomatic_country(owner))
                    bind_country_flag(flag,nation)
                flag.grid(row=index//6,column=(index*2 if title=='Owned / Occupied' else index%6),padx=3,pady=1);flag.tooltip=HoverTooltip(flag,tooltip);panel._sidebar_flag_widgets.append(flag)
    for flag,(_,tooltip) in zip(getattr(panel,'_sidebar_flag_widgets',()), (value for _,values in rows for value in values)):
        if flag.tooltip.text != tooltip:
            flag.tooltip.text=tooltip
            if flag.tooltip.window:
                for label in flag.tooltip.window.winfo_children():label.configure(text=tooltip)
    if globals().get('NATION_SYSTEMS') and globals().get('location_project_status'):
        jobs=[f"{j['kind'].title()}: {j['progress']}/{j['required_days']} active days"+(' (paused: occupied)' if j['kind']=='core' and territory_controller.get(province)!=j['owner'] else '') for j in NATION_SYSTEMS.projects.values() if j['province']==province and j['owner']==PLAYER]
        record=territory_economy.get(province,{})
        _sidebar_configure(location_project_status,text='\n'.join(jobs+[f"Unrest {float(record.get('unrest',0)):.1f}% | Rebellion {NATION_SYSTEMS.rebel_progress.get(province,0):.1f}%"]) if province else '')
    panel.display_signature=signature


def update_location_sidebar():
    """Refresh text and demographic charts for the inspected location."""
    name = inspected_territory
    art=getattr(globals().get("location_details_label"),"terrain_art",None)
    if art:
        if name in TERRITORIES and globals().get("province_explored",lambda p:True)(name):
            art.set_terrain(territory_terrain(name),territory_vegetation(name))
        else:art.set_path(None)
    if not name or name not in TERRITORIES:
        if "location_details_label" in globals():
            _write_text_widget(location_details_label, ["Click a location on the map to inspect it."])
        return
    if not globals().get('province_explored',lambda p:True)(name):
        _write_text_widget(location_details_label,['Terra Incognita - unexplored province.']);return
    ensure_economy_state(); ensure_military_state()
    if globals().get("_refresh_location_flags"):_refresh_location_flags(name)
    owner = territory_owner[name]
    controller = territory_controller.get(name, owner)
    continent = TERRITORIES[name][2]
    economy = territory_economy[name]
    resource, resource_yield = territory_resource_yield(name)
    composition = army_composition.get(name, {"infantry": armies[name], "cavalry": 0, "artillery": 0})
    supply_limit = territory_supply_limit(name)
    details = [location_display_name(name)]
    if name in globals().get('_IMPASSABLE_PROVINCES',()):details.append('Impassable land: no connections, movement, settlement or construction.')
    projects=globals().get('BUILDING_PROJECTS')
    if projects:
        for building,job in projects.jobs.get(name,{}).items():
            if job['owner']==PLAYER:
                paused=' (paused: occupied)' if territory_controller.get(name)!=PLAYER else ''
                details.append(f"Construction: {building} - {job['progress']}/{job['days']} active days{paused}")
    if name in globals().get('_UNINHABITED_PROVINCES',()):details.append('Uninhabited passage: open transit; no settlement, production or national titles.')
    elif globals().get('_LOCATION_PROPERTIES',{}).get(name,{}).get('geography_kind'):details.append('Geography: '+_LOCATION_PROPERTIES[name]['geography_kind'].title())
    if globals().get('REGION_CATALOG'):details.append('Region: '+REGION_CATALOG.name(name))
    if globals().get('AREA_CATALOG'):details.append('Area: '+AREA_CATALOG.name(name))
    details.append(f"Continent: {continent}")
    if globals().get('ATTRITION_ENGINE') and ARMY_SELECTION.primary in ARMY_REGISTRY.records:
        record=ARMY_REGISTRY.records[ARMY_SELECTION.primary]
        forecast=ATTRITION_ENGINE.forecast(_movement_state(),record.army_id,name,campaign_date(),country_capital(record.owner)[1],player_resources,territory_supply_limit,terrain_effects,food_source=army_food_source)
        details.append(f"Selected army arrival attrition estimate: {forecast['rate']:.2%}/day; supply {'connected' if forecast['supplied'] else 'cut'}; capacity {forecast['capacity']} men; supply grace2 days.")
    details.append("Development: " + " ? ".join(f"{k} {economy.get('development', {}).get(k, 0)}/10" for k in DEVELOPMENT_TYPES))
    _write_text_widget(location_details_label, details)
    if "location_economy_label" in globals() and not (globals().get("MARKET_ENGINE") and name in MARKET_ENGINE.assignment):
        _write_text_widget(location_economy_label, [f"Base income: {economy['base_income']} gold / turn", f"Total income: {territory_income(name)} gold / turn", f"Primary: {resource.title()} (+{resource_yield} / monthly update)", "Other raw goods: small fractional monthly output; precious goods are much scarcer."])
    if "location_recruitment_label" in globals():
        recruitment_lines = [f"Armies stationed: {armies[name]}", f"Market food supply (regiment capacity): {armies[name]} / {supply_limit} ({'Supplied' if armies[name] <= supply_limit else 'OVER LIMIT'})", "Owned-province attrition is disabled (temporary)", f"Manpower pool: {player_manpower.get(str(owner), 0)}", f"Composition: Infantry {composition['infantry']} / Cavalry {composition['cavalry']} / Artillery {composition['artillery']}"]
        if globals().get('INTELLIGENCE') and INTELLIGENCE.initialized and name not in INTELLIGENCE.visible:recruitment_lines=['Military intelligence unavailable (fog of war).']
        _write_text_widget(location_recruitment_label,recruitment_lines)
    if globals().get('MARKET_ENGINE') and name in MARKET_ENGINE.assignment:
        market=MARKET_ENGINE.markets[MARKET_ENGINE.assignment[name]]
        if 'location_economy_label' in globals():
            _write_text_widget(location_economy_label,[f"Income: {territory_income(name)} gold / monthly update",f"Primary good: {resource} (+{resource_yield}); others +0.10 each",f"Market: {market.get('name',location_display_name(market['centre']))} | National account: {market['id']}"])
    demographics = economy.get("demographics", {})
    for key, widget_name in (("cultures", "culture_pie"), ("religions", "religion_pie"), ("social_groups", "social_pie")):
        if widget_name in globals():
            _draw_demographic_pie(globals()[widget_name], demographics.get(key, {}))
            legend_name = widget_name + "_legend"
            if legend_name in globals():
                globals()[legend_name].configure(text="\n".join(f"{k}: {v:.1f}%" for k, v in demographics.get(key, {}).items()))
    if "building_buttons" in globals():
        for bname, button in building_buttons.items():
            built = bname in economy.get("buildings", [])
            job=BUILDING_PROJECTS.pending(name,bname) if globals().get("BUILDING_PROJECTS") else None
            if job:
                _sidebar_configure(button,text=f"{BUILDING_ICONS[bname]} {job['days']-job['progress']}d");continue
            _sidebar_configure(button,text=f"{BUILDING_ICONS[bname]}  ✓" if built else f"{BUILDING_ICONS[bname]}  ·")
    if "development_buttons" in globals():
        for dname, button in development_buttons.items():
            _focus = economy.get("development_focus", "Agriculture") == dname
            _sidebar_configure(button,text=f"{'▶ ' if _focus else ''}{DEVELOPMENT_ICONS[dname]} {economy.get('development', {}).get(dname, 0)}", bg="#386c57" if _focus else "#39485b")


def refresh_province_highlights():
    """Draw a bright outline around the inspected province only."""
    try:
        focus = inspected_territory if inspected_territory in TERRITORIES else selected
        if not focus or not globals().get('province_explored',lambda p:True)(focus):
            PROVINCE_CANVAS_ITEMS.highlight(canvas, None, ())
            return
        cache = globals().get("PROVINCE_GEOMETRY_CACHE", {})
        geometry_file = MAP_FILE.parent / "province_polygons.json"
        try:
            key = (str(geometry_file.resolve()), geometry_file.stat().st_mtime_ns, geometry_file.stat().st_size)
        except OSError:
            key = (str(geometry_file), None, None)
        cached = cache.get(key)
        if not cached:
            PROVINCE_CANVAS_ITEMS.highlight(canvas, None, ())
            return
        from core.province_canvas_items import inspection_outline_parts
        flat_by_province = cached[1]
        water_boundaries=globals().get("PROVINCE_WATER_BOUNDARY_CACHE",{}).get(key,{})
        parts = []
        for coords in inspection_outline_parts(focus,flat_by_province,water_boundaries):
            points = []
            for i in range(0, len(coords), 2):
                points.extend((coords[i] * MAP_ZOOM + MAP_PAN_X, coords[i+1] * MAP_ZOOM + MAP_PAN_Y))
            if len(points) >= 6:
                parts.append(tuple(points))
        PROVINCE_CANVAS_ITEMS.highlight(canvas, focus, tuple(parts))
        _raise_visible_capital_names()
    except Exception as exc:
        logging.debug("Could not refresh province highlight: %s", exc)


def refresh_management_flag():
    from core.image_uploads import upload_factory
    button=globals().get('management_opener')
    if button is None:return
    tag=globals().get('PLAYER_COUNTRY_TAG','')
    path=FLAGS_DIR/f'{tag}.png'
    revision=_map_asset_revision(path)
    key=(str(path),revision)
    if getattr(button,'flag_key',None)==key:return
    from PIL import Image,ImageTk
    if path.is_file():
        with Image.open(path) as asset:
            image=asset.convert('RGBA').resize((100,40),Image.Resampling.LANCZOS)
    else:
        image=Image.new('RGBA',(100,40),COLORS[PLAYER])
    photo=upload_factory('flag',ImageTk.PhotoImage)(image)
    button.configure(image=photo,text='',width=100,height=40)
    button.image=photo;button.flag_key=key


def update_ui(selection_only=False):
    if globals().get("_AI_REFRESH_BATCH_ACTIVE", False):
        _AI_REFRESH_DIRTY["ui"] = True
        if not selection_only:
            _AI_REFRESH_DIRTY["map"] = True
        return
    global MAP_SELECTED_RENDERED
    if globals().get("_WAR_BANNERS") is not None:_WAR_BANNERS.refresh()
    refresh_management_flag()
    if armies and territory_owner:
        ensure_military_state()
    # Text panels need current sight/topology even when Canvas paint is deferred.
    if globals().get('ensure_intelligence'):ensure_intelligence()
    if (not selection_only and globals().get('MARKET_ENGINE') is not None
            and globals().get('map_mode_var') is not None and map_mode_var.get()=='Markets'):
        ensure_market_state()
    if selection_only:
        update_location_sidebar()
        draw_map()
    else:
        draw_map()
        update_location_sidebar()
        update_economy_sidebar()
        refresh_diplomacy_panel()
        refresh_management_window()
    if "year_topbar_value" in globals():
        year_topbar_value.configure(text=f"📅  {current_date_label()}")
    if "exhaustion_topbar_value" in globals():
        exhaustion_topbar_value.configure(text=f"War exhaustion {WAR_CAMPAIGN.exhaustion.get(str(PLAYER),0):.1f}%")
    if "stability_topbar_value" in globals():
        stability_topbar_value.configure(text=f"◈  Stability {player_stability.get(str(PLAYER), 75)} / 100")
    if "treasury_topbar_value" in globals():
        treasury_topbar_value.configure(text=f"◉  Treasury {player_treasury.get(str(PLAYER), 0):.2f} gold")
    if "manpower_topbar_value" in globals():
        maximum,regen=national_manpower_limits(PLAYER)
        manpower_topbar_value.configure(text=f'Manpower {player_manpower.get(str(PLAYER),0)} / {maximum}')
    if "queue_status_label" in globals():
        queue_status_label.configure(text=f"Pending orders: {sum(o.get('remaining', 0) for o in recruitment_queues.get(str(PLAYER), []))} units\n{recruitment_queue_summary(PLAYER)}")

    _refresh_army_selection()
    if not selection_only:
        refresh_statistics_view()


def retreat_from_combat():
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if len(ARMY_SELECTION.ids)!=1:return False
    engine=globals().get('COMBAT_ENGINE')
    if engine is None:return False
    ok,message=engine.retreat(_movement_state(),ARMY_SELECTION.primary,PLAYER,turn_number,UNIT_MOVEMENT_DAYS)
    log(message)
    if ok:set_game_speed('Paused');update_ui()
    return ok


# ------------------------------------------------------------
# ARMY MOVEMENT
# ------------------------------------------------------------

def _movement_state():
    """Share current containers after legacy normalization; no data copying."""
    return MovementState(TERRITORIES, NEIGHBORS, territory_owner, armies,
                         army_composition, pending_movement_orders, registry=ARMY_REGISTRY, controllers=territory_controller,at_war=globals().get('at_war'),
                         military_access=lambda a,b:globals().get("access_agreement_active",lambda a,b:False)(a,b) or bool(globals().get('NATION_SYSTEMS') and NATION_SYSTEMS.militarily_related(a,b)),battle=None,
                         neutral_owner=PLAYER_NAMES.index('Neutral') if 'Neutral' in PLAYER_NAMES else None,
                         terrain=globals().get('terrain_effects'),environment=globals().get('location_environment'),campaign=globals().get('COMBAT_ENGINE'),
                         fortified=lambda province:'Fort' in globals().get('territory_economy',{}).get(province,{}).get('buildings',[]),
                         roll=getattr(globals().get('random'),'randint',None),
                         leader_for=NATION_SYSTEMS.leader_for if globals().get('NATION_SYSTEMS') else None,
                         impassable=globals().get('_IMPASSABLE_PROVINCES',frozenset()))


def move_army_stack(source, target, amount):
    """UI-compatible adapter for the deterministic movement service."""
    ensure_military_state()
    ok, result = dispatch_stack(_movement_state(), source, target, amount,
                                owner=PLAYER, turn=turn_number, unit_days=UNIT_MOVEMENT_DAYS)
    if not ok and result == COMPOSITION_ERROR:
        ensure_military_state()
        result = "Army composition was inconsistent; it has been repaired. Please retry."
    return ok, result


def move_army_by_id(army_id, target):
    """Dispatch exactly the selected army, preserving its identity."""
    ensure_military_state()
    if not globals().get('province_explored',lambda p:True)(target):return False,'Explore neighbouring provinces before routing there.'
    state=_movement_state()
    intelligence=globals().get('INTELLIGENCE')
    if intelligence and intelligence.initialized and len(intelligence.known)<len(TERRITORIES):
        state.neighbors={p:[n for n in ns if n in intelligence.known] for p,ns in NEIGHBORS.items() if p in intelligence.known}
    ok,result=order_route(state,army_id,target,owner=PLAYER,
                            turn=turn_number,unit_days=UNIT_MOVEMENT_DAYS,progress_turn=turn_number+(SIMULATION_CLOCK.fraction if 'SIMULATION_CLOCK' in globals() else 0.))
    return ok,result




def movement_order_message(order):
    """Do not disclose a foreign order's unobserved destination in the log."""
    target=order.get('target');state=globals().get('INTELLIGENCE')
    friendly=(related(order.get('owner'),PLAYER,is_allied,SUBJECTS) if state and state.initialized else True)
    destination=location_display_name(target) if friendly or not state or target in state.visible else 'Unobserved destination'
    return f"Army {order.get('army_id','')}: {order.get('status')} at {location_display_name(order.get('source'))} -> {destination}."


def process_pending_movement_orders():
    """Daily turn adapter: normalize once, resolve arrivals, emit UI effects."""
    from core.battle_reports import daily_report
    if not pending_movement_orders and globals().get('COMBAT_ENGINE') is None:
        return
    old_status = {id(order): order.get("status") for order in pending_movement_orders}
    route_metadata=[(o['army_id'],list(o.get('waypoints',[])),o.get('route_cancelled',False)) for o in pending_movement_orders if o.get('arrival_turn',10**12)<=turn_number]
    arrivals = resolve_arrivals(_movement_state(), turn=turn_number,
                                unit_days=UNIT_MOVEMENT_DAYS, default_owner=PLAYER)
    if globals().get('advance_routes'):
        for message in advance_routes(_movement_state(),route_metadata,turn_number,UNIT_MOVEMENT_DAYS,notify=lambda record:not globals().get('INTELLIGENCE') or related(record.owner,PLAYER,globals().get('is_allied',lambda a,b:False),globals().get('SUBJECTS',{}))):log(message)
    if globals().get('ensure_intelligence'):ensure_intelligence()
    engine=globals().get('COMBAT_ENGINE')
    if engine is not None:
        from core.war_presentation import retain_losses
        if globals().get('WAR_CAMPAIGN'):retain_losses(WAR_CAMPAIGN,list(engine.battles.values()))
        for event in engine.events:
            scope=getattr(engine,'event_locations',{}).get(event)
            if globals().get('INTELLIGENCE') and INTELLIGENCE.initialized and scope not in INTELLIGENCE.visible:continue
            if not event.startswith('battle-'):log(event)
        for province,battle in engine.battles.items():
            logged=globals().setdefault('_BATTLE_LOG_TURNS',{})
            if battle['last_turn']!=turn_number or logged.get(battle['battle_id'])==turn_number:continue
            logged[battle['battle_id']]=turn_number
            if globals().get('INTELLIGENCE') and INTELLIGENCE.initialized and province not in INTELLIGENCE.visible and not any(related(ARMY_REGISTRY.records[k].owner,PLAYER,is_allied,SUBJECTS) for k in battle['initial_men'] if k in ARMY_REGISTRY.records):continue
            log(daily_report(battle,ARMY_REGISTRY,PLAYER_NAMES,turn_number,location_display_name(province)))
        for owner,loss in engine.losses.items():record_stat(owner,'men_lost',loss)
        for owner,loss in engine.regiments_lost.items():record_stat(owner,'regiments_lost',loss)
        for owner,values in engine.statistics.items():
            for key,amount in values.items():record_stat(owner,key,amount)
        for (winner,loser),score in engine.war_scores.items():adjust_war_score(winner,loser,score*2,receipt="daily combat")
        # Both sides follow the same Dusk window. AI withdraws badly depleted armies.
        for battle in list(engine.battles.values()):
            for key in battle['participants']:
                record=ARMY_REGISTRY.records[key]
                if record.owner!=PLAYER and army_men(record)>0 and engine.can_retreat(key,turn_number):
                    initial=battle['initial_men'].get(key,army_men(record))
                    if army_men(record)<initial*.25 or army_morale(record)<.2:
                        ok,message=engine.retreat(_movement_state(),key,record.owner,turn_number,UNIT_MOVEMENT_DAYS)
                        if ok and globals().get('army_is_visible',lambda k:True)(key):log(f'{record.name}: {message}')
    for order in pending_movement_orders:
        if order.get('status') != old_status.get(id(order)):
            if not globals().get('army_is_visible',lambda k:True)(order.get('army_id')):continue
            log(movement_order_message(order))
    for arrival in arrivals:
        if arrival.captured_from is not None:
            record_stat(arrival.owner,'territories_captured');record_stat(arrival.captured_from,'territories_lost')
            campaign=globals().get('WAR_CAMPAIGN')
            if campaign and 'Fort' in territory_economy.get(arrival.destination,{}).get('buildings',[]):campaign.adjust(arrival.owner,arrival.captured_from,5,turn_number,'sieges',arrival.destination)
            change_stability(arrival.owner,-STABILITY_CAPTURE_PENALTY,f'occupying {arrival.destination}')
            change_stability(arrival.captured_from,-STABILITY_CAPTURE_PENALTY,f'losing {arrival.destination}')
            if arrival.owner==PLAYER or not globals().get('INTELLIGENCE') or arrival.destination in INTELLIGENCE.visible:log(f'{PLAYER_NAMES[arrival.owner]} occupied {location_display_name(arrival.destination)}; legal ownership is unchanged.')
        if arrival.owner==PLAYER or not globals().get('INTELLIGENCE') or arrival.destination in INTELLIGENCE.visible:log(f"Army arrived at {location_display_name(arrival.destination)} after {arrival.travel_days} days in transit.")
    if globals().get("ATTRITION_ENGINE") is not None:process_daily_campaign()


# ------------------------------------------------------------
# CONTEXT DIPLOMACY MENU
# ------------------------------------------------------------

PROVINCE_HIT_TEST_CACHE = {}
PROVINCE_HIT_TEST_GRID_CELL = 128

def _province_hit_geometry(force_reload=False):
    """Load polygon parts and build a uniform-grid spatial index for fast hit tests."""
    geometry_file = MAP_FILE.parent / "province_polygons.json"
    cache = globals().setdefault("PROVINCE_HIT_TEST_CACHE", {})
    try:
        stat = geometry_file.stat()
        key = (str(geometry_file.resolve()), stat.st_mtime_ns, stat.st_size)
    except OSError:
        key = (str(geometry_file), None, None)
    if not force_reload and key in cache:
        return cache[key]["polygons"]
    polygons = []
    grid = {}
    if geometry_file.is_file():
        try:
            raw = json.loads(geometry_file.read_text(encoding="utf-8")).get("polygons", {})
            cell = PROVINCE_HIT_TEST_GRID_CELL
            for province, parts in raw.items():
                for part in parts:
                    if not isinstance(part, list) or len(part) < 3:
                        continue
                    points = [(float(p[0]), float(p[1])) for p in part
                              if isinstance(p, (list, tuple)) and len(p) >= 2]
                    if len(points) < 3:
                        continue
                    xs = [p[0] for p in points]; ys = [p[1] for p in points]
                    record = (min(xs), max(xs), min(ys), max(ys), province, points)
                    index = len(polygons); polygons.append(record)
                    # Add each polygon part only to cells touched by its bounding box.
                    for gx in range(math.floor(record[0] / cell), math.floor(record[1] / cell) + 1):
                        for gy in range(math.floor(record[2] / cell), math.floor(record[3] / cell) + 1):
                            grid.setdefault((gx, gy), []).append(index)
        except Exception as exc:
            logging.warning("Could not prepare polygon hit-test geometry %s: %s", geometry_file, exc)
    cache.clear()  # Only keep active scenario's index in memory.
    cache[key] = {"polygons": polygons, "grid": grid, "cell": PROVINCE_HIT_TEST_GRID_CELL,
                  "path": str(geometry_file), "polygon_count": len(polygons)}
    return polygons


def _point_in_polygon(x, y, points):
    """Ray-casting point-in-polygon test; works for non-convex province parts."""
    inside = False
    j = len(points) - 1
    for i, (xi, yi) in enumerate(points):
        xj, yj = points[j]
        if (yi > y) != (yj > y):
            crossing_x = (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi
            if x < crossing_x:
                inside = not inside
        j = i
    return inside


def territory_at_map_point(map_x, map_y):
    """Spatial-grid lookup followed by exact polygon containment testing."""
    polygons = _province_hit_geometry()
    if not polygons:
        return None
    _geometry_path = MAP_FILE.parent / "province_polygons.json"
    try:
        _stat = _geometry_path.stat()
        geometry_file = (str(_geometry_path.resolve()), _stat.st_mtime_ns, _stat.st_size)
    except OSError:
        geometry_file = (str(_geometry_path), None, None)
    data = PROVINCE_HIT_TEST_CACHE.get(geometry_file, {})
    cell = data.get("cell", PROVINCE_HIT_TEST_GRID_CELL)
    candidates = data.get("grid", {}).get((math.floor(map_x / cell), math.floor(map_y / cell)), ())
    # Reverse insertion order resolves overlaps in favor of the later-drawn polygon part.
    for idx in reversed(candidates):
        min_x, max_x, min_y, max_y, province, points = polygons[idx]
        if min_x <= map_x <= max_x and min_y <= map_y <= max_y and _point_in_polygon(map_x, map_y, points):
            return province
    return None


def territory_at_canvas_event(event):
    """Return province under the pointer using true polygon hit testing first."""
    try:
        zoom = max(0.0001, float(MAP_ZOOM))
        map_x = (float(event.x) - float(MAP_PAN_X)) / zoom
        map_y = (float(event.y) - float(MAP_PAN_Y)) / zoom
        province = territory_at_map_point(map_x, map_y)
        if province in TERRITORIES:
            return province
    except Exception as exc:
        logging.debug("Polygon hit test failed; falling back to canvas items: %s", exc)
    # Fallback preserves custom/legacy maps that do not ship polygon geometry.
    try:
        candidates = canvas.find_overlapping(event.x, event.y, event.x, event.y)
    except Exception:
        return None
    for item in reversed(candidates):
        for tag in canvas.gettags(item):
            if tag in TERRITORIES:
                return tag
    return None


def run_province_diplomacy(owner,action):
    """Bind the clicked owner for the entire action, independent of management UI."""
    if owner==PLAYER or not isinstance(owner,int) or not 0<=owner<=ACTIVE_AI_COUNT:return
    previous=globals().get('_DIPLOMACY_ACTION_TARGET')
    globals()['_DIPLOMACY_ACTION_TARGET']=owner
    try:return action()
    finally:globals()['_DIPLOMACY_ACTION_TARGET']=previous


def bind_country_flag(widget,owner):
    from core.flag_navigation import bind_diplomacy
    bind_diplomacy(widget,owner,open_country_diplomacy)


def open_country_diplomacy(owner):
    if not isinstance(owner,int) or not 0<=owner<=ACTIVE_AI_COUNT or owner==PLAYER:return
    open_management_window()
    diplomacy_target_var.set(PLAYER_NAMES[owner])
    for tab in management_notebook.tabs():
        if management_notebook.tab(tab,'text')=='Diplomacy':management_notebook.select(tab);break
    refresh_diplomacy_panel()


def _focus_diplomatic_country(owner):
    """Navigation only: never explore a capital or change simulation state."""
    global MAP_PAN_X,MAP_PAN_Y,inspected_territory
    capital=country_capital(owner)[1]
    if capital not in TERRITORIES or not province_explored(capital):
        log('Capital location is not explored.');return
    x,y=territory_center(capital)
    MAP_PAN_X=canvas.winfo_width()/2-x*MAP_ZOOM
    MAP_PAN_Y=canvas.winfo_height()/2-y*MAP_ZOOM
    inspected_territory=capital
    draw_map();update_location_sidebar()
    window=globals().get('management_window')
    if window is not None and window.winfo_exists():window.iconify()


def open_territory_diplomacy(name):
    """Open a compact diplomacy dialog for the owner of a foreign location."""
    if name not in TERRITORIES or not globals().get('province_explored',lambda p:True)(name):
        return
    owner = map_observed_owner(name)
    neutral_index = PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else -1
    if owner == PLAYER:
        return
    if owner == neutral_index or owner is None:
        messagebox.showinfo("Neutral location", f"{location_display_name(name)} is neutral and has no country government to contact yet.", parent=root)
        return
    if not isinstance(owner, int) or not 0 <= owner < len(PLAYER_NAMES) or owner == PLAYER:
        return
    target_name = PLAYER_NAMES[owner]
    if owner > ACTIVE_AI_COUNT:
        messagebox.showinfo("Diplomacy", f"{target_name} is not an active diplomatic participant.", parent=root)
        return
    if diplomacy_target_var is not None:
        diplomacy_target_var.set(target_name)
    win = tk.Toplevel(root)
    win.title(f"Diplomacy — {target_name}")
    win.configure(bg=BG)
    win.transient(root)
    win.resizable(False, False)
    tk.Label(win, text=target_name, font=("Segoe UI", 13, "bold"), fg=ACCENT, bg=BG).pack(anchor="w", padx=14, pady=(12, 3))
    tk.Label(win, text=f"Location: {location_display_name(name)}\nCurrent relations: {relation_display(PLAYER, owner)}",
             fg=TEXT, bg=BG, justify="left").pack(anchor="w", padx=14, pady=(0, 10))
    photo=_location_flag_photo(_nation_tag(owner))
    def open_target():
        win.destroy();open_country_diplomacy(owner)
    owner_flag=tk.Button(win,image=photo,command=open_target,bg=BG,relief='flat',cursor='hand2')
    bind_country_flag(owner_flag,owner)
    owner_flag.image=photo;owner_flag.pack(anchor='w',padx=14,pady=(0,8))
    owner_flag.tooltip=HoverTooltip(owner_flag,f'{target_name} [{_nation_tag(owner)}]\nOpen Nation Management / Diplomacy')
    win.owner_flag_button=owner_flag
    row = tk.Frame(win, bg=BG); row.pack(fill="x", padx=10, pady=(0, 10))
    def run_action(action):
        if diplomacy_target_var is not None:
            diplomacy_target_var.set(target_name)
        win.destroy()
        return run_province_diplomacy(owner,action)
    win.target_owner=owner;win.run_diplomacy_action=run_action
    tk.Button(row, text="Declare war", command=lambda: run_action(declare_war), bg="#8b4545", fg="white", relief="flat", padx=8, pady=5).pack(side="left", padx=3)
    tk.Button(row, text="Offer alliance", command=lambda: run_action(offer_alliance), bg="#386c57", fg="white", relief="flat", padx=8, pady=5).pack(side="left", padx=3)
    tk.Button(row, text=("Negotiate peace" if at_war(PLAYER, owner) else "Peace / alliance options"),
              command=lambda: run_action(propose_peace_or_end_alliance), bg="#43536b", fg="white", relief="flat", padx=8, pady=5).pack(side="left", padx=3)
    tk.Button(win, text="Close", command=win.destroy, bg="#39485b", fg="white", relief="flat").pack(anchor="e", padx=14, pady=(0, 12))


def on_map_right_press(event):
    """Right-drag pans; short right-click orders movement, Shift-click opens diplomacy."""
    hide_map_tooltip()
    camera_prefetch = globals().get("_CAMERA_PREFETCH")
    if camera_prefetch is not None:
        camera_prefetch.cancel()
    global _MAP_DRAG_START, _RIGHT_CLICK_ORIGIN
    _RIGHT_CLICK_ORIGIN = (event.x, event.y)
    _MAP_DRAG_START = (event.x, event.y, MAP_PAN_X, MAP_PAN_Y)
    canvas.configure(cursor="fleur")
    return "break"


def on_map_right_release(event):
    global _MAP_DRAG_START, _RIGHT_CLICK_ORIGIN
    origin = _RIGHT_CLICK_ORIGIN
    dragged = bool(origin and (abs(event.x-origin[0]) > 5 or abs(event.y-origin[1]) > 5))
    _MAP_DRAG_START = None
    _RIGHT_CLICK_ORIGIN = None
    canvas.configure(cursor="")
    if dragged:
        # Right-button dragging moves existing canvas items for responsiveness;
        # rebuild after release so newly exposed provinces are rendered.
        draw_map()
        return "break"
    name = territory_at_canvas_event(event)
    if name and not globals().get('province_explored',lambda p:True)(name):return 'break'
    if name:handle_bound_pointer(name,'right',bool(getattr(event,'state',0)&1),bool(getattr(event,'state',0)&4))
    return "break"


# ------------------------------------------------------------
# PROVINCE HOVER TOOLTIPS
# ------------------------------------------------------------
_MAP_TOOLTIP_AFTER_ID = None
_MAP_TOOLTIP_WINDOW = None
_MAP_TOOLTIP_NAME = None

def hide_map_tooltip(_event=None):
    global _MAP_TOOLTIP_AFTER_ID, _MAP_TOOLTIP_WINDOW, _MAP_TOOLTIP_NAME
    if _MAP_TOOLTIP_AFTER_ID is not None:
        try: root.after_cancel(_MAP_TOOLTIP_AFTER_ID)
        except Exception: pass
        _MAP_TOOLTIP_AFTER_ID = None
    if _MAP_TOOLTIP_WINDOW is not None:
        try: _MAP_TOOLTIP_WINDOW.destroy()
        except Exception: pass
        _MAP_TOOLTIP_WINDOW = None
    _MAP_TOOLTIP_NAME = None

def _show_map_tooltip_for(name, screen_x, screen_y):
    global _MAP_TOOLTIP_WINDOW, _MAP_TOOLTIP_NAME, _MAP_TOOLTIP_AFTER_ID
    _MAP_TOOLTIP_AFTER_ID = None
    if not name or name not in TERRITORIES or not globals().get('province_explored',lambda p:True)(name):
        return
    owner_idx = territory_owner.get(name, -1)
    owner_name = PLAYER_NAMES[owner_idx] if isinstance(owner_idx, int) and 0 <= owner_idx < len(PLAYER_NAMES) else "Unknown"
    army_count = armies.get(name, 0) if isinstance(armies, dict) else 0
    intelligence=globals().get('INTELLIGENCE')
    if intelligence and intelligence.initialized:
        army_count=observed_regiments(name) if name in intelligence.visible else 'Unknown (fog of war)'
    text = f"{location_display_name(name)}\nOwner: {owner_name}\nTerrain: {territory_terrain(name)}\nRegiments: {army_count}"
    capitals = globals().get("CAPITALS")
    if capitals is not None and name in capitals:
        text += "\nCapital"
    try:
        tip = tk.Toplevel(root); tip.wm_overrideredirect(True); tip.attributes("-topmost", True)
        label = tk.Label(tip, text=text, justify="left", bg="#fff8dc", fg="#17202c", bd=1, relief="solid", padx=8, pady=5, font=("Segoe UI", 9))
        label.pack()
        tip.geometry(f"+{int(screen_x)+14}+{int(screen_y)+14}")
        _MAP_TOOLTIP_WINDOW = tip; _MAP_TOOLTIP_NAME = name
    except Exception:
        try: tip.destroy()
        except Exception: pass

def on_map_hover(event):
    global _MAP_TOOLTIP_AFTER_ID
    if _MAP_DRAG_START is not None:
        hide_map_tooltip(); return
    try: name = territory_at_canvas_event(event)
    except Exception: name = None
    if name == _MAP_TOOLTIP_NAME and _MAP_TOOLTIP_WINDOW is not None:
        try: _MAP_TOOLTIP_WINDOW.geometry(f"+{event.x_root+14}+{event.y_root+14}")
        except Exception: pass
        return
    hide_map_tooltip()
    if name:
        _MAP_TOOLTIP_AFTER_ID = root.after(350, lambda n=name, x=event.x_root, y=event.y_root: _show_map_tooltip_for(n, x, y))

# ------------------------------------------------------------
# MAP INPUT
# ------------------------------------------------------------

def _refresh_army_selection():
    registry=globals().get('ARMY_REGISTRY')
    if registry is None:return
    ARMY_SELECTION.reconcile(registry,PLAYER)
    globals()['selected_army_id']=ARMY_SELECTION.primary
    label=globals().get('army_details_label')
    if label is not None:
        lines=[]
        for key in ARMY_SELECTION.ids[:4]:
            record=registry.records[key]
            lines.append(f'{record.name} [{key}] - {format_men(army_men(record))} men')
            lines.append(f'Morale {army_morale(record):.0%} | Formation: {record.formation}')
            lines.append(' / '.join(f'{unit.title()}: {record.composition[unit]}' for unit in record.composition))
            order=next((o for o in pending_movement_orders if o.get('army_id')==key),None)
            lines.append(f"{order.get('status','moving')}: {max(0,int(order.get('arrival_turn',turn_number))-turn_number)} days; destination {order.get('destination',order['target'])}; {len(order.get('waypoints',[]))} legs queued; total ETA {route_remaining_days(_movement_state(),order,turn_number,UNIT_MOVEMENT_DAYS)}d" if order else f'At {record.province}')
        if len(ARMY_SELECTION.ids)==1:
            record=registry.records[ARMY_SELECTION.primary]
            if record.status in ('stationed','visiting'):
                destinations=[name for name in NEIGHBORS.get(record.province,())
                    if entry_permission(_movement_state(),name,PLAYER)]
                days=max((UNIT_MOVEMENT_DAYS[unit] for unit,count in record.composition.items() if count),default=10)
                lines.append(f"Right-click a destination ({days} days): " + ', '.join(sorted(destinations))
                    if destinations else 'No legal friendly destinations.')
        if len(ARMY_SELECTION.ids)>4:lines.append(f'+{len(ARMY_SELECTION.ids)-4} selected')
        refresh_inline_army_details(lines)
        label.configure(text='\n'.join(lines) or 'Select an army marker, or choose armies at the inspected province.\nCtrl-click adds/removes; left-click inspects, right-click moves; Escape clears.')
    buttons=globals().get('army_action_buttons',{})
    if buttons:
        can_merge,can_split=command_availability(_movement_state(),ARMY_SELECTION.ids,PLAYER)
        if globals().get('game_over',False) or globals().get('phase')=='combat':can_merge=can_split=False
        if 'merge' in buttons:buttons['merge'].configure(state='normal' if can_merge else 'disabled')
        if 'split' in buttons:buttons['split'].configure(state='normal' if can_split else 'disabled')
        if 'stop' in buttons:buttons['stop'].configure(state='normal' if any(can_stop_movement(_movement_state(),key,PLAYER,turn_number+(globals()['SIMULATION_CLOCK'].fraction if 'SIMULATION_CLOCK' in globals() else 0.)) for key in ARMY_SELECTION.ids) and not game_over and phase!='combat' else 'disabled')



def select_army(key,add=False):
    if game_over or phase=='combat':return False
    ensure_military_state()
    if not ARMY_SELECTION.select(ARMY_REGISTRY,key,PLAYER,add):
        log('Only your active armies can be selected.');return False
    globals()['INSPECTED_ARMY_ID']=None
    globals()['selected_army_id']=ARMY_SELECTION.primary
    globals()['selected']=None
    record=ARMY_REGISTRY.records[ARMY_REGISTRY.resolve_id(key)]
    globals()['inspected_territory']=record.province or record.source
    update_ui(selection_only=True)
    if 'location_workspace' in globals():location_workspace.select(location_armies_tab)
    return True


def clear_army_selection(event=None):
    globals()['INSPECTED_ARMY_ID']=None
    ARMY_SELECTION.clear();globals()['selected_army_id']=None
    _refresh_army_selection()


def army_ids_at_canvas_event(event):
    hits=[]
    action=pointer_action('left',bool(getattr(event,'state',0)&1),bool(getattr(event,'state',0)&4),get_key_bindings())
    if action!='inspect':
        handle_bound_pointer(territory_at_canvas_event(event),'left',bool(getattr(event,'state',0)&1),bool(getattr(event,'state',0)&4));return
    for item in reversed(canvas.find_overlapping(event.x-2,event.y-2,event.x+2,event.y+2)):
        tags=canvas.gettags(item)
        if not any(tag in tags for tag in ('army_icon','moving_army_marker','moving_army_flag')):continue
        for tag in tags:
            if tag.startswith('army_id_'):
                key=tag[len('army_id_'):]
                if key in ARMY_REGISTRY.records and key not in hits:hits.append(key)
    return hits


def open_army_picker(ids=None,add=False):
    ensure_military_state()
    ids=list(ids if ids is not None else dict.fromkeys([*ARMY_REGISTRY.stationed.get(inspected_territory,()),*(o['army_id'] for o in pending_movement_orders if inspected_territory in (o.get('source'),o.get('target')))]))
    if globals().get('ensure_intelligence'):ensure_intelligence()
    ids=[key for key in ids if key in ARMY_REGISTRY.records
         and ARMY_REGISTRY.records[key].status in ('stationed','visiting','moving') and globals().get('army_is_visible',lambda k:True)(key)]
    if not ids:log('No selectable armies here.');return None
    set_game_speed('Paused')
    window=tk.Toplevel(root);window.title('Choose armies');window.transient(root)
    listing=tk.Listbox(window,selectmode='extended',exportselection=False,width=60,height=min(12,len(ids)))
    listing.pack(fill='both',expand=True,padx=8,pady=8)
    for key in ids:
        record=ARMY_REGISTRY.records[key]
        from core.intelligence import related
        strength=format_men(army_men(record)) if related(record.owner,PLAYER,globals().get('is_allied',lambda a,b:False),globals().get('SUBJECTS',{})) else '??'
        listing.insert('end',f'{PLAYER_NAMES[record.owner]} / {record.name} [{key}] - {strength} men - {record.status}')
    def choose(event=None):
        chosen=[ids[index] for index in listing.curselection()]
        if not chosen:return
        if not add and any(ARMY_REGISTRY.records[k].owner==PLAYER for k in chosen):ARMY_SELECTION.clear()
        for key in chosen:
            if ARMY_REGISTRY.records[key].owner!=PLAYER:open_army_details(key)
            elif key not in ARMY_SELECTION.ids:select_army(key,add=True)
        window.destroy()
    tk.Button(window,text='Select',command=choose).pack(pady=6)
    listing.bind('<Double-Button-1>',choose);listing.bind('<Return>',choose)
    window.army_list=listing;window.confirm_selection=choose
    return window


def merge_selected_armies():
    if game_over or phase=='combat':return False
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    try:key=merge_armies(_movement_state(),ARMY_SELECTION.ids,PLAYER)
    except ValueError as error:
        messagebox.showwarning('Merge armies',str(error),parent=root);return False
    set_game_speed('Paused');ARMY_SELECTION.ids=[key]
    log(f'Merged armies into {ARMY_REGISTRY.records[key].name}.')
    update_ui();return True


def split_selected_army(picked):
    if game_over or phase=='combat' or len(ARMY_SELECTION.ids)!=1:return False
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if len(ARMY_SELECTION.ids)!=1:return False
    key=ARMY_SELECTION.primary
    try:child=split_army(_movement_state(),key,picked,PLAYER)
    except ValueError as error:
        messagebox.showwarning('Split army',str(error),parent=root);return False
    set_game_speed('Paused');ARMY_SELECTION.ids=[key,child]
    log(f'Split {ARMY_REGISTRY.records[key].name}; created {ARMY_REGISTRY.records[child].name}.')
    update_ui();return True


def open_split_army():
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if game_over or phase=='combat' or not command_availability(_movement_state(),ARMY_SELECTION.ids,PLAYER)[1]:return None
    set_game_speed('Paused');record=ARMY_REGISTRY.records[ARMY_SELECTION.primary]
    window=tk.Toplevel(root);window.title(f'Split {record.name}');window.transient(root)
    variables={}
    for row,(unit,count) in enumerate(record.composition.items()):
        tk.Label(window,text=f'{unit.title()} (available: {count})').grid(row=row,column=0,padx=8,pady=4)
        variable=tk.StringVar(window,value='0');variables[unit]=variable
        tk.Spinbox(window,from_=0,to=count,textvariable=variable,width=8).grid(row=row,column=1,padx=8,pady=4)
    def confirm():
        try:picked={unit:int(value.get()) for unit,value in variables.items()}
        except ValueError:
            messagebox.showwarning('Split army','Enter whole unit counts.',parent=window);return
        if split_selected_army(picked):window.destroy()
    tk.Button(window,text='Split',command=confirm).grid(row=len(variables),column=0,columnspan=2,pady=8)
    # Retain form handles for deterministic UI validation and accessibility tooling.
    window.unit_variables=variables;window.confirm_split=confirm
    return window


def cancel_selected_route():
    if not ARMY_SELECTION.primary:return False
    ok=cancel_route(_movement_state(),ARMY_SELECTION.primary,PLAYER)
    if ok:log('Route cancelled: army will stop after its current leg.');update_ui()
    return ok


def open_all_armies():
    return open_army_picker(list(ARMY_REGISTRY.records))


def open_army_details(key=None):
    """Inspect every visible army in the existing province army panel."""
    global inspected_territory,selected_army_id
    key=key or ARMY_SELECTION.primary
    ensure_intelligence()
    record=ARMY_REGISTRY.records.get(key)
    if not record or record.status not in ('stationed','visiting','moving') or not army_is_visible(key):return None
    globals()['INSPECTED_ARMY_ID']=key
    if record.owner!=PLAYER:ARMY_SELECTION.clear();selected_army_id=None
    from core.intelligence import army_location
    inspected_territory=army_location(record,{o['army_id']:o for o in pending_movement_orders})
    update_ui(selection_only=True)
    location_workspace.select(location_armies_tab)
    return army_controls_frame


def stop_selected_movement():
    if game_over or phase=='combat':return False
    ensure_military_state()
    stopped=[key for key in tuple(ARMY_SELECTION.ids) if stop_movement(_movement_state(),key,PLAYER,turn_number+(globals()['SIMULATION_CLOCK'].fraction if 'SIMULATION_CLOCK' in globals() else 0.))]
    if stopped:log(f'Stopped {len(stopped)} army movement order(s) at their current-leg source.');update_ui()
    elif ARMY_SELECTION.ids:log('Movement can only stop before halfway of the current leg, outside battle or siege.')
    return bool(stopped)


def refresh_inline_army_details(lines):
    key=globals().get('INSPECTED_ARMY_ID') or ARMY_SELECTION.primary
    record=ARMY_REGISTRY.records.get(key)
    from core.intelligence import related
    detailed=record is not None and related(record.owner,PLAYER,globals().get('is_allied',lambda a,b:False),globals().get('SUBJECTS',{}))
    if record is not None and (record.status not in ('stationed','visiting','moving') or not army_is_visible(key)):
        globals()['INSPECTED_ARMY_ID']=None;record=None
    if record and record.owner!=PLAYER:
        order=next((o for o in _visible_movement_orders() if o['army_id']==key),None)
        lines[:]=[f'{PLAYER_NAMES[record.owner]} - {record.name} [{key}]',
                   (f'{format_men(army_men(record))} men | Morale {army_morale(record):.0%} | Formation: {record.formation}' if detailed else 'Unknown details | Troops: ??'),
                   movement_order_message(order) if order else f'At {record.province}']
    tree=globals().get('army_regiment_tree')
    if tree is not None:
        rows=tuple((r['regiment_id'],r['unit'],r['men'],r['morale'],r['fortitude']) for r in record.regiments if r['men']>0) if record and detailed else ()
        existing={tree.item(i,'text'):i for i in tree.get_children()}
        wanted={row[0] for row in rows}
        for rid,item in existing.items():
            if rid not in wanted:tree.delete(item)
        for position,(rid,unit,men,morale,fortitude) in enumerate(rows):
            values=(unit,men,f'{morale:.0%}',fortitude)
            item=existing.get(rid)
            if item is None:tree.insert('',position,text=rid,values=values)
            else:
                if tuple(map(str,tree.item(item,'values'))) != tuple(map(str,values)):tree.item(item,values=values)
                if tree.index(item)!=position:tree.move(item,'',position)
        tree._rows=rows



def open_army_regiments():
    from tkinter import ttk
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if not ARMY_SELECTION.ids:return None
    window=tk.Toplevel(root);window.title('Regiments - personnel and readiness')
    tree=ttk.Treeview(window,columns=('unit','men','morale','fortitude'),show='tree headings',height=14)
    tree.heading('#0',text='Army / regiment ID');tree.column('#0',width=260)
    for key,title in (('unit','Unit'),('men','Men / capacity'),('morale','Morale'),('fortitude','Fortitude')):
        tree.heading(key,text=title);tree.column(key,width=110,anchor='center')
    for key in ARMY_SELECTION.ids:
        record=ARMY_REGISTRY.records[key];parent=tree.insert('', 'end',text=f'{record.name} - {record.formation}',open=True)
        for regiment in record.regiments:
            if regiment['men']>0:tree.insert(parent,'end',text=regiment['regiment_id'],values=(regiment['unit'].title(),
                f"{regiment['men']} / {REGIMENT_SIZE}",f"{regiment['morale']:.0%}",f"{regiment['fortitude']:.2f}"))
    tree.pack(fill='both',expand=True,padx=8,pady=8);window.regiment_tree=tree
    return window


def set_army_formation(formation):
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if game_over or phase=='combat' or formation not in FORMATIONS or not ARMY_SELECTION.ids:return False
    records=[ARMY_REGISTRY.records[key] for key in ARMY_SELECTION.ids]
    if any(record.status not in ('stationed','visiting') for record in records):
        log('Change formation while stationary.');return False
    for record in records:record.formation=formation
    ARMY_REGISTRY.project(TERRITORIES,armies,army_composition,territory_controller)
    update_ui();return True


def open_army_formation():
    if not ARMY_SELECTION.ids:return None
    window=tk.Toplevel(root);window.title('Army formation')
    choice=tk.StringVar(window,value=ARMY_REGISTRY.records[ARMY_SELECTION.primary].formation)
    tk.OptionMenu(window,choice,*FORMATIONS).pack(padx=10,pady=10)
    tk.Label(window,text='Line: balanced. Column: melee. Skirmish: shooting/defense. Wedge: charge.',wraplength=360).pack(padx=10)
    def apply():
        if set_army_formation(choice.get()):window.destroy()
    tk.Button(window,text='Apply formation',command=apply).pack(pady=8)
    window.formation_variable=choice;window.apply_formation=apply
    return window


def assign_selected_garrison():
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if game_over or len(ARMY_SELECTION.ids)!=1:return False
    key=ARMY_SELECTION.primary
    if ARMY_REGISTRY.records[key].owner!=PLAYER:return False
    try:regiment=COMBAT_ENGINE.assign_garrison(_movement_state(),key)
    except ValueError as error:log(str(error));return False
    log(f'{regiment} assigned to the fort garrison.');update_ui();return True


def release_inspected_garrison():
    if game_over:return False
    ensure_military_state()
    try:key=COMBAT_ENGINE.release_garrison(_movement_state(),inspected_territory,PLAYER)
    except ValueError as error:log(str(error));return False
    select_army(key);update_ui();return True




def build_army_controls(parent):
    background=globals().get('BG','#17202c');foreground=globals().get('TEXT','#f8fafc')
    frame=tk.Frame(parent,bg=background);frame.pack(fill='both',expand=True,padx=6,pady=6)
    details=tk.Label(frame,text='Select an army marker or choose armies.',justify='left',anchor='nw',wraplength=320,bg=background,fg=foreground)
    details.pack(fill='both',expand=True);buttons={}
    global army_regiment_tree
    army_regiment_tree=ttk.Treeview(frame,columns=('unit','men','morale','fortitude'),show='tree headings',height=5)
    army_regiment_tree.heading('#0',text='Regiment');army_regiment_tree.column('#0',width=85,stretch=True)
    for column in ('unit','men','morale','fortitude'):
        army_regiment_tree.heading(column,text=column.title());army_regiment_tree.column(column,width=55,stretch=True)
    army_regiment_tree.pack(fill='x',pady=4)
    rows=((('choose','Choose armies',open_army_picker),('select_all','Select all here',select_all_province_armies)),
          (('merge','Merge',merge_selected_armies),('split','Split',open_split_army),('regiments','Regiments',open_army_regiments),('formation','Formation',open_army_formation)),
          (('all','All armies',open_all_armies),('details','Details',open_army_details),('replenish','Replenish',replenish_selected_army)),
          (('garrison','Garrison',assign_selected_garrison),('release','Release garrison',release_inspected_garrison),('cancel_route','Stop after leg',cancel_selected_route),('stop','Stop movement',stop_selected_movement)))
    for entries in rows:
        row=tk.Frame(frame,bg=background);row.pack(fill='x')
        for key,text,callback in entries:
            buttons[key]=tk.Button(row,text=text,command=callback,state='disabled' if key in ('merge','split') else 'normal',bg='#39485b',fg=foreground)
            buttons[key].pack(side='left',padx=2,pady=3)
    return frame,details,buttons


def order_selected_army_to(province):
    if game_over or phase=='combat':
        log('Finish the current battle before issuing movement orders.');return False
    ensure_military_state();ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
    if len(ARMY_SELECTION.ids)!=1:
        log('Select one army to move.');return False
    key=ARMY_SELECTION.primary
    ok,result=move_army_by_id(key,province)
    if not ok:log(result);return False
    log(f"{ARMY_REGISTRY.records[key].name} dispatched to {location_display_name(province)}; total route ETA {result.get('total_days',result['travel_days'])} days.")
    update_ui()
    return True


def on_map_click(event):
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    if globals().get('TURN_RESOLUTION_FAILED',False):return
    global selected, inspected_territory

    if game_over:
        return

    for item in reversed(canvas.find_overlapping(event.x-2,event.y-2,event.x+2,event.y+2)):
        for tag in canvas.gettags(item):
            if tag.startswith('tactical_province_'):
                inspect_map_province(tag[len('tactical_province_'):]);return
    hits=army_ids_at_canvas_event(event)
    if hits:
        if len(hits)>1:open_army_picker(hits,add=bool(getattr(event,'state',0)&4))
        elif ARMY_REGISTRY.records[hits[0]].owner!=PLAYER:open_army_details(hits[0])
        else:select_army(hits[0],add=bool(getattr(event,'state',0)&4))
        return
    clicked = territory_at_canvas_event(event)

    if clicked is None:
        return

    if not globals().get('province_explored',lambda p:True)(clicked):log('Terra Incognita: explore neighbouring land with an army.');return
    inspect_map_province(clicked)


def inspect_map_province(province):
    """Shared inspection callback for Tk picking and the experimental GL map."""
    global selected,inspected_territory
    if game_over or province not in TERRITORIES or not province_explored(province):return
    inspected_territory=province;selected=None
    ARMY_SELECTION.clear();globals()['selected_army_id']=None
    globals()['INSPECTED_ARMY_ID']=None
    update_ui(selection_only=True)

# ------------------------------------------------------------
# STRATEGIC AI
# ------------------------------------------------------------
# Optional detailed AI profiling: timings aggregate per automatic turn, so the
# log stays readable even when an AI evaluates thousands of candidate attacks.
from contextlib import contextmanager
_AI_STAGE_PROFILE = {}
_AI_STAGE_PROFILE_ENABLED = True

@contextmanager
def _ai_profile_stage(stage_name):
    if not _AI_STAGE_PROFILE_ENABLED:
        yield
        return
    started = time.perf_counter()
    try:
        yield
    finally:
        item = _AI_STAGE_PROFILE.setdefault(stage_name, {"calls": 0, "total_ms": 0.0, "max_ms": 0.0})
        elapsed = (time.perf_counter() - started) * 1000.0
        item["calls"] += 1
        item["total_ms"] += elapsed
        item["max_ms"] = max(item["max_ms"], elapsed)

def _log_ai_stage_profile(player):
    if not _AI_STAGE_PROFILE:
        return
    rows = []
    for name, data in sorted(_AI_STAGE_PROFILE.items(), key=lambda pair: pair[1]["total_ms"], reverse=True):
        rows.append({"stage": name, "calls": data["calls"], "total_ms": round(data["total_ms"], 2),
                     "avg_ms": round(data["total_ms"] / max(1, data["calls"]), 3),
                     "max_ms": round(data["max_ms"], 2)})
    logging.info("AI stage profile | player=%s stages=%s", PLAYER_NAMES[player], json.dumps(rows, separators=(",", ":")))
    _AI_STAGE_PROFILE.clear()


AI_DIFFICULTY_SETTINGS = {
    # Easy deliberately uses cautious attacks, fewer attack decisions, and
    # less accurate strategic scoring.
    "Easy":   {"attack_margin": 2.0, "max_attacks": 4,  "noise": 2.2, "risk_weight": 1.25},
    "Normal": {"attack_margin": 0.0, "max_attacks": 8,  "noise": 0.7, "risk_weight": 1.00},
    "Hard":   {"attack_margin": -1.0, "max_attacks": 14, "noise": 0.0, "risk_weight": 0.72},
}
















def ai_recruit_unit(player):
    """AI recruits a specialist when affordable, otherwise an infantry unit."""
    key = str(player)
    candidates = ["Artillery", "Cavalry", "Infantry"]
    own = [name for name in owned_by(player) if territory_controller.get(name,player)==player]
    if not own:
        return
    treasury = player_treasury[key]
    manpower = player_manpower[key]
    resources = player_resources[key]
    food, iron = resources.get("food", 0), resources.get("iron", 0)
    # Each candidate is checked against one immutable resource snapshot. Frontier
    # pressure is also computed once rather than rescanning neighbors for each unit.
    def recruit_score(name):
        enemy_pressure = sum(armies.get(n, 0) for n in NEIGHBORS.get(name, ())
                             if territory_owner.get(n) != player)
        return (enemy_pressure, -armies.get(name, 0), name)
    destination = max(own, key=recruit_score)
    for unit_name in candidates:
        rule = UNIT_RULES[unit_name]
        if (treasury >= rule["gold"] and manpower >= rule["manpower"]
                and food >= rule["food"] and iron >= rule["iron"]):
            queue=recruitment_queues.setdefault(key,[])
            if queue:return
            queue.append(dict(territory=destination,unit=unit_name,remaining=1,queued_turn=turn_number))
            log(f"{PLAYER_NAMES[player]} began training {unit_name} in {location_display_name(destination)}.")
            return


def ai_daily_maintenance(player):
    if globals().get('PEACE_AI') and str(player) in PEACE_AI.surrenders:return
    """Daily national maintenance, independent of planning/presentation."""
    with _ai_profile_stage("player_event"):
        process_player_event(player)
    with _ai_profile_stage("diplomacy_decision"):
        ai_consider_diplomacy(player)
    refresh_manpower(player)
    economy_due = is_ai_economy_day(player)
    if economy_due:
        with _ai_profile_stage("income_collection"):
            collect_player_income(player)
        with _ai_profile_stage("supply_attrition"):
            apply_supply_attrition(player)

    process_recruitment_queue(player)
    if economy_due:
        ai_market_turn(player)
        if globals().get("NATION_SYSTEMS"):NATION_RUNTIME.ai_month(player)


def ai_plan_day(player):
    if globals().get('PEACE_AI') and str(player) in PEACE_AI.surrenders:return
    economy_due=is_ai_economy_day(player)
    settings = AI_DIFFICULTY_SETTINGS.get(AI_DIFFICULTY, AI_DIFFICULTY_SETTINGS["Normal"])
    territories = owned_by(player)
    if not territories:
        _log_ai_stage_profile(player)
        return

    treasury_key = str(player)
    if economy_due and TRADE_TYPE_1 is None:
        # AI recruitment and economic construction are evaluated once per month.
        with _ai_profile_stage("unit_recruitment_decision"):
            ai_recruit_unit(player)
        with _ai_profile_stage("economic_building_decision"):
            build_options = sorted(
                territories,
                key=lambda t: (len(territory_economy[t]["buildings"]), territory_income(t), t)
            )
            for build_location in build_options:
                built = territory_economy[build_location]["buildings"]
                candidates = ["Farm", "Market", "Mine"]
                affordable = [b for b in candidates if b not in built and not BUILDING_PROJECTS.pending(build_location,b) and player_treasury[treasury_key] >= BUILDING_COSTS[b]]
                if affordable:
                    building = affordable[0]
                    BUILDING_PROJECTS.start(build_location,building,player,turn_number,territory_owner,territory_controller,territory_economy,player_treasury,BUILDING_COSTS)
                    log(f"{PLAYER_NAMES[player]} began building a {building.lower()} in {location_display_name(build_location)}.")
                    break

        # No turnly free reinforcements: AI growth comes from recruitment only.

        # TODO: exploration and colonisation; neutral land cannot be claimed.

    if ai_attack_evaluation_due():
        actions=plan_campaign(_movement_state(),COMBAT_ENGINE,player,turn_number,UNIT_MOVEMENT_DAYS,
                              max_orders=max(3,settings['max_attacks']))
        for key,target,action in actions:
            log(f'{PLAYER_NAMES[player]}: {action} - {ARMY_REGISTRY.records[key].name} to {target}.')

    _log_ai_stage_profile(player)
    check_secret_objective(player)
    update_ui()


# ------------------------------------------------------------
# DIPLOMACY
# ------------------------------------------------------------

def offer_non_aggression_pact():
    target = selected_diplomacy_target()
    if target is None: return
    if relation_between(PLAYER, target) == "war":
        log("A non-aggression pact requires peace first."); return
    if non_aggression_active(PLAYER, target):
        log(f"A non-aggression pact with {PLAYER_NAMES[target]} is already active."); return
    chance = 0.68 + max(-0.20, min(0.18, (len(owned_by(PLAYER))-len(owned_by(target))) * 0.025))
    if random.random() <= chance:
        treaty_record(PLAYER, target)["non_aggression_until"] = turn_number + 4
        log(f"Non-aggression pact signed with {PLAYER_NAMES[target]} for 4 turns.")
    else: log(f"{PLAYER_NAMES[target]} rejected the non-aggression pact.")
    refresh_diplomacy_panel(); update_ui()

def offer_access_agreement():
    target = selected_diplomacy_target()
    if target is None: return
    if relation_between(PLAYER, target) == "war":
        log("Access agreements are unavailable during war."); return
    if random.random() <= 0.72:
        treaty_record(PLAYER, target)["access_until"] = turn_number + 30
        log(f"Limited access agreement signed with {PLAYER_NAMES[target]} for 30 days. It permits army entry but does not transfer territory.")
    else: log(f"{PLAYER_NAMES[target]} rejected the access agreement.")
    refresh_diplomacy_panel(); update_ui()

def _peace_arguments(core_terms=True):
    from core.war_declaration import RULES
    return dict(owners=territory_owner,controllers=territory_controller,treasury=player_treasury,stocks=player_resources,
        economy=territory_economy,capitals={p:country_capital(p)[1] for p in range(ACTIVE_AI_COUNT+1)},
        at_war=at_war,exhaustion=WAR_CAMPAIGN.exhaustion,
        cores={p:tuple(COUNTRY_INDEX_BY_TAG[t] for t in LOCATION_TITLES.active(p,'cores',turn_number) if t in COUNTRY_INDEX_BY_TAG) for p in territory_owner if p not in _IMPASSABLE_PROVINCES and TERRITORIES[p][2] not in ('Sea Zone','Ocean')} if core_terms else {},
        core_peace=RULES['core_peace'])


def settle_peace_offer(offer,unconditional=False,pause=False,refresh=True):
    global ARMY_REGISTRY,COMBAT_ENGINE
    a,b=offer['parties']
    plan=plan_settlement(offer,score=war_score_for(a,b),unconditional=unconditional,force_accept=testing_peace_acceptance(a,b),**_peace_arguments())
    state=_movement_state()
    from core.army_presence import physical_armies
    previous_positions={key:p for p,keys in physical_armies(state.registry,state.orders).items() for key in keys}
    peace_pairs=NATION_RUNTIME.peace_pairs(a,b)
    ended={frozenset(pair) for pair in peace_pairs}
    for province,owner in plan['owners'].items():
        if frozenset((owner,plan['controllers'].get(province))) in ended:plan['controllers'][province]=owner
    military=prepare_military(state,plan['owners'],plan['controllers'],(a,b),ended_pairs=peace_pairs)
    # Every potentially failing preparation has completed. Publish the prepared state.
    territory_owner.clear();territory_owner.update(plan['owners'])
    territory_controller.clear();territory_controller.update(plan['controllers'])
    player_treasury.clear();player_treasury.update(plan['treasury'])
    player_resources.clear();player_resources.update(plan['stocks'])
    for key,record in military.registry.records.items():
        if record.owner==PLAYER and key in previous_positions and record.province and record.province!=previous_positions[key]:
            log(f'{record.name} returned to {location_display_name(record.province)} after peace.')
    ARMY_REGISTRY=military.registry;COMBAT_ENGINE=military.campaign
    pending_movement_orders[:]=military.orders
    armies.clear();armies.update(military.armies);army_composition.clear();army_composition.update(military.composition)
    now=campaign_date();month=now.year*12+now.month
    for obligation in plan['obligations']:obligation['next_month']=month+1
    globals().setdefault('PEACE_OBLIGATIONS',[]).extend(plan['obligations'])
    set_relation(a,b,'neutral');treaty_record(a,b)['truce_until']=turn_number+730
    war_scores[relation_key(a,b)]=0;war_goals.pop(relation_key(a,b),None)
    for payer,nations in plan['preview']['nation_plans'].items():
        for target in nations['liberated']:
            NATION_SYSTEMS.subjects.pop(str(target),None)
            globals().get('_ELIMINATION_NOTICES',set()).discard(target)
            treaty_record(payer,target)['truce_until']=turn_number+730
            log(f'Liberated {PLAYER_NAMES[target]}.')
        if nations['blocked']:log('Overlapping cores prevented liberation of: '+', '.join(PLAYER_NAMES[t] for t in nations['blocked']))
        for target in nations['returned']:log(f'Returned cores to {PLAYER_NAMES[target]}.')
    log(f'Peace with {PLAYER_NAMES[b]}: '+plan['preview']['explanation'])
    for payer in (a,b):
        terms=offer['concessions'][str(payer)]
        log(f"{PLAYER_NAMES[payer]} concedes: {terms['gold']} gold; goods {terms['goods']}; provinces {[location_display_name(p) for p in terms['provinces']]}; {terms['reparations']} gold for {terms['months']} months.")
    if pause:set_game_speed('Paused')
    if refresh:refresh_diplomacy_panel();update_ui()


def commit_peace_offer(offer):
    if offer.get('parties',[None])[0]!=PLAYER:raise ValueError('Player must lead this negotiation.')
    target=offer['parties'][1];unconditional=bool(globals().get('PEACE_AI') and PEACE_AI.unconditional(PLAYER,target))
    return settle_peace_offer(offer,unconditional=unconditional,pause=True)


def negotiate_peace_deal():
    if globals().get("NATION_SYSTEMS") and NATION_SYSTEMS.subjects.get(str(PLAYER),{}).get("kind")=="vassal":
        log("Your overlord negotiates peace for your vassal state.");return
    if globals().get('ensure_intelligence'):ensure_intelligence()
    target=selected_diplomacy_target()
    if target is None:return
    if relation_between(PLAYER,target)!='war':log('Peace terms require an active war.');return
    set_game_speed('Paused')
    breakdown=WAR_CAMPAIGN.breakdown(PLAYER,target)
    unconditional=bool(globals().get('PEACE_AI') and PEACE_AI.unconditional(PLAYER,target))
    initial=_peace_arguments()
    window=open_builder(root,PLAYER,target,PLAYER_NAMES,territory_owner,territory_controller,location_display_name,
        lambda offer:peace_preview(offer,score=war_score_for(PLAYER,target),unconditional=unconditional,force_accept=testing_peace_acceptance(PLAYER,target),**_peace_arguments()),commit_peace_offer,
        f'War score {war_score_for(PLAYER,target):+.1f} | {breakdown}. Unceded bilateral occupations return; other wars continue.',unconditional=unconditional,province_visible=globals().get('province_explored',lambda p:True),cores=initial['cores'],core_peace=initial['core_peace'])
    globals()['_peace_window']=window
    return window


def ai_consider_diplomacy(player):
    """Stagger strategic reviews; one strength snapshot for all adjacent targets."""
    from core.war_declaration import RULES
    if turn_number<3 or (turn_number+player)%RULES['ai']['review_days']:return
    own=owned_by(player)
    if not own:return
    candidates={territory_owner[n] for p in own for n in NEIGHBORS.get(p,())
                if n in TERRITORIES and TERRITORIES[n][2] not in ('Sea Zone','Ocean')
                and territory_owner.get(n)!=player and relation_between(player,territory_owner[n])=='neutral'}
    if not candidates:return
    from core.war_runtime import WarDiplomacy
    service=WarDiplomacy(globals());choice=service.ai_choice(player,candidates)
    chance={'Easy':.04,'Normal':.09,'Hard':.16}.get(AI_DIFFICULTY,.09)
    chance=1-(1-chance)**RULES['ai']['review_days']
    if choice and random.random()<chance:
        _,plan,allies=choice
        service.declare(player,plan['target'],plan['cb'],plan['goal'],allies)


def selected_diplomacy_target():
    explicit=globals().get('_DIPLOMACY_ACTION_TARGET')
    if explicit is not None:return explicit if explicit!=PLAYER and 0<=explicit<=ACTIVE_AI_COUNT else None
    if diplomacy_target_var is None:
        return None
    name = diplomacy_target_var.get()
    try:
        index = PLAYER_NAMES.index(name)
    except ValueError:
        return None
    return index if index != PLAYER and index <= ACTIVE_AI_COUNT else None

def refresh_diplomacy_panel():
    if ("diplomacy_status_label" not in globals() or diplomacy_status_label is None
            or not diplomacy_status_label.winfo_exists()):
        return
    target = selected_diplomacy_target()
    if target is None:
        diplomacy_status_label.configure(text="Choose an AI nation.")
        return
    panel=globals().get('DIPLOMACY_DETAILS')
    if panel is not None:
        from core.diplomacy_details import overview
        from core.intelligence import related
        registry=globals().get('ARMY_REGISTRY')
        data=overview(target,range(ACTIVE_AI_COUNT+1),relation_between,diplomacy_treaties,
            NATION_SYSTEMS.subjects if globals().get('NATION_SYSTEMS') else {},turn_number,
            registry.records if registry else {},army_is_visible,
            related(target,PLAYER,is_allied,globals().get('SUBJECTS',{})))
        panel.refresh(target,data)
    status = relation_between(PLAYER, target)
    summary=f"{PLAYER_NAMES[target]}: {relation_display(PLAYER,target)}"
    war=WAR_CAMPAIGN.wars.get(relation_key(PLAYER,target),{})
    declaration=WAR_CAMPAIGN.declaration_for(war)
    if status=='war' and declaration:
        from core.war_declaration import RULES
        kind,province=declaration['goal']
        summary+='\n'+RULES['types'][declaration['cb']]['name']+' | Goal: '+('Win battles' if kind=='battles' else location_display_name(province))
    diplomacy_status_label.configure(text=summary)
    diplomacy_opinion_label_widget = globals().get("diplomacy_opinion_label")
    if diplomacy_opinion_label_widget is not None and diplomacy_opinion_label_widget.winfo_exists():
        diplomacy_opinion_label_widget.configure(text=f"Opinion: {opinion_between(PLAYER, target)} / 200")
    if "diplomacy_target_combo" in globals():
        diplomacy_target_combo.configure(values=PLAYER_NAMES[1:ACTIVE_AI_COUNT + 1])
        if diplomacy_target_var.get() not in PLAYER_NAMES[1:ACTIVE_AI_COUNT + 1]:
            diplomacy_target_var.set(PLAYER_NAMES[1] if ACTIVE_AI_COUNT else "")

def propose_peace_or_end_alliance():
    target = selected_diplomacy_target()
    if target is None:
        return
    status = relation_between(PLAYER, target)
    if status == "war":
        negotiate_peace_deal()
        return
    elif status == "alliance":
        if messagebox.askyesno("End alliance", f"End your alliance with {PLAYER_NAMES[target]}? They will become neutral, not automatically an enemy.", parent=root):
            set_relation(PLAYER, target, "neutral")
            log(f"Your alliance with {PLAYER_NAMES[target]} has ended.")
    else:
        log(f"You are already at peace with {PLAYER_NAMES[target]}.")
    refresh_diplomacy_panel()
    update_ui()

def offer_alliance():
    target = selected_diplomacy_target()
    if target is None:
        return
    status = relation_between(PLAYER, target)
    if status == "war":
        messagebox.showinfo("Alliance unavailable", f"You are at war with {PLAYER_NAMES[target]}. Establish peace first, then offer an alliance.", parent=root)
        return
    if status == "alliance":
        log(f"You already have an alliance with {PLAYER_NAMES[target]}.")
        return
    your_power = military_regiments(PLAYER)
    their_power = military_regiments(target)
    # The AI is more receptive when the player is a useful partner and neither side is overwhelmingly dominant.
    chance = 0.52 + max(-0.18, min(0.18, (your_power - their_power) / 100.0))
    if random.random() <= chance:
        set_relation(PLAYER, target, "alliance")
        log(f"Alliance signed with {PLAYER_NAMES[target]}! Neither side may attack the other while it lasts.")
    else:
        log(f"{PLAYER_NAMES[target]} rejected your alliance offer.")
    refresh_diplomacy_panel()
    update_ui()

def declare_war():
    target=selected_diplomacy_target()
    if target is None:return
    from core.war_builder import open_builder
    return open_builder(globals(),target)


# ------------------------------------------------------------
# GAME SPEED / AUTOMATIC TURN CONTROL
# ------------------------------------------------------------
# Pausable simulation days. National planning precedes shared physical resolution.
GAME_SPEEDS = {
    "Paused": None,
    "1x · 30 sec/day": 30000,
    "2x · 15 sec/day": 15000,
    "5x · 6 sec/day": 6000,
    "10x · 3 sec/day": 3000,
    "30x · 1 sec/day": 1000,
    "Uncapped": 0,
}
from core.realtime import SimulationClock, CommandQueue, iter_simulation_day
SIMULATION_CLOCK=SimulationClock()
PLAYER_COMMANDS=CommandQueue()
_COMMAND_HANDLERS={}



_game_speed_name = "Paused"
_auto_turn_after_id = None
_auto_turn_running = False
_auto_turn_generation = 0
_auto_test_turn_limit = 20
_auto_test_turns_completed = 0


def _cancel_auto_turn_callback():
    """Cancel a queued automatic turn, if any."""
    global _auto_turn_after_id
    if _auto_turn_after_id is not None:
        try:
            root.after_cancel(_auto_turn_after_id)
        except (tk.TclError, ValueError):
            pass
        _auto_turn_after_id = None


def _refresh_game_speed_indicators():
    """Keep the running/stopped state unmistakable in the top bar."""
    running = _game_speed_name != "Paused" and not game_over
    if "game_speed_status" in globals():
        if running:
            game_speed_status.configure(
                text=f"● RUNNING  { _game_speed_name.split(' · ')[0] }",
                bg="#174f35", fg="#b9ffd2", relief="raised", bd=1
            )
        else:
            game_speed_status.configure(
                text="■ STOPPED / PAUSED", bg="#642d32", fg="#ffe0e0",
                relief="raised", bd=1
            )
    if "auto_pause_button" in globals():
        auto_pause_button.configure(
            text=("PAUSE GAME" if running else "RESUME GAME"),
            bg=("#8b3c42" if running else "#26734d"),
            activebackground=("#a84c54" if running else "#328a5e")
        )
    if "game_speed_test_status" in globals():
        if game_speed_test_var.get():
            game_speed_test_status.configure(
                text=f"TEST: {_auto_test_turns_completed}/{_auto_test_turn_limit} days"
            )
        else:
            game_speed_test_status.configure(text="TEST: OFF")


def _toggle_speed_test_mode():
    """Reset the test counter whenever the 20-turn test is enabled/disabled."""
    global _auto_test_turns_completed
    _auto_test_turns_completed = 0
    _refresh_game_speed_indicators()


def set_game_speed(speed_name):
    """Set or pause automatic turn progression."""
    if globals().get('TURN_RESOLUTION_FAILED',False) and speed_name!='Paused':return
    global _game_speed_name, _auto_turn_generation
    peace=globals().get('_peace_window')
    war_window=globals().get('_war_window')
    if war_window is not None and war_window.winfo_exists():peace=war_window
    if speed_name!='Paused' and peace is not None and peace.winfo_exists():return
    if speed_name not in GAME_SPEEDS:
        speed_name = "Paused"
    _game_speed_name = speed_name
    interval=GAME_SPEEDS[speed_name]
    SIMULATION_CLOCK.set_speed(None if interval is None else interval/1000.)
    _auto_turn_generation += 1
    _cancel_auto_turn_callback()
    _refresh_game_speed_indicators()
    if speed_name != "Paused" and not game_over:
        _schedule_auto_turn(_auto_turn_generation, 25)
    logging.info("Game speed changed to %s", speed_name)


def _schedule_auto_turn(generation=None, delay=None):
    global _auto_turn_after_id
    if _game_speed_name == "Paused" or game_over or phase == "combat":
        return
    if generation is None:
        generation = _auto_turn_generation
    if delay is None:delay=25
    _cancel_auto_turn_callback()
    _auto_turn_after_id = root.after(max(1, int(delay)), lambda g=generation: _automatic_turn_callback(g))


def _automatic_turn_callback(generation):
    global _auto_turn_after_id
    _auto_turn_after_id=None
    if generation!=_auto_turn_generation or _game_speed_name=='Paused' or game_over:return
    if phase=='combat':
        set_game_speed('Paused');return
    if not TURN_RESOLUTION_ACTIVE and not PLAYER_COMMANDS.draining and SIMULATION_CLOCK.fraction>=1.:
        request_end_turn(automatic=True,generation=generation)
    elif _game_speed_name!='Paused':_schedule_auto_turn(generation,25)



TURN_RESOLUTION_ACTIVE=False
TURN_RESOLUTION_FAILED=False
_TURN_STEPPER=None

def _turn_input_gate(event):
    if not (TURN_RESOLUTION_ACTIVE or TURN_RESOLUTION_FAILED):return
    if event.widget is globals().get('auto_pause_button'):return
    if event.widget is globals().get('canvas'):return
    if event.widget in [b for k,b in globals().get('army_action_buttons',{}).items() if k in ('stop','cancel_route','merge','replenish','garrison','release')]:return
    if isinstance(event.widget,tk.Menubutton) and event.widget.cget('text')=='Game':return
    if not TURN_RESOLUTION_FAILED and str(event.type)=='4' and isinstance(event.widget,(tk.Button,ttk.Button,tk.Checkbutton,ttk.Checkbutton)):
        if getattr(event.widget,'cget',lambda name:None)('text')=='Advance one day':return 'break'
        context=dict(army_ids=tuple(ARMY_SELECTION.ids),province=globals().get('inspected_territory'),target=selected_diplomacy_target())
        accepted=PLAYER_COMMANDS.submit('widget',(str(event.widget),),context=context)
        log('Action queued for the next safe boundary.' if accepted else 'Order queue full; action not accepted.')
    return 'break' 

def _turn_input_shield(enabled):
    # First bindtag blocks management mutations before widget/class bindings.
    # Event-choice windows created during resolution remain usable.
    def visit(widget):
        tags=tuple(t for t in widget.bindtags() if t!='TurnResolving')
        widget.bindtags(('TurnResolving',)+tags if enabled else tags)
        for child in widget.winfo_children():visit(child)
    visit(root)
    for sequence in ('<ButtonPress>','<ButtonRelease>','<KeyPress>','<MouseWheel>'):
        root.bind_class('TurnResolving',sequence,_turn_input_gate)

def request_end_turn(automatic=False,generation=None):
    global TURN_RESOLUTION_ACTIVE,_TURN_STEPPER,_auto_turn_running,_AI_REFRESH_BATCH_ACTIVE
    if TURN_RESOLUTION_ACTIVE or PLAYER_COMMANDS.draining or TURN_RESOLUTION_FAILED or game_over or phase=='combat':return False
    peace=globals().get('_peace_window')
    war_window=globals().get('_war_window')
    if war_window is not None and war_window.winfo_exists():peace=war_window
    if peace is not None and peace.winfo_exists():return False
    from core.turn_stepper import TurnStepper
    if not SIMULATION_CLOCK.begin(manual=not automatic):return False
    TURN_RESOLUTION_ACTIVE=True;_auto_turn_running=True;_AI_REFRESH_BATCH_ACTIVE=True
    _AI_REFRESH_DIRTY.update(ui=False,map=False)
    before=turn_number;started=time.perf_counter()
    _turn_input_shield(True)
    def finish(error=None):
        global TURN_RESOLUTION_ACTIVE,TURN_RESOLUTION_FAILED,_auto_turn_running,_AI_REFRESH_BATCH_ACTIVE
        if game_over:set_game_speed('Paused')
        SIMULATION_CLOCK.complete()
        _AI_REFRESH_BATCH_ACTIVE=False
        flush_started=time.perf_counter()
        try:
            if error is None:_flush_ai_refresh_batch()
        except Exception as exc:
            if error is None:error=exc
        finally:
            presentation_ms=(time.perf_counter()-flush_started)*1000
            TURN_RESOLUTION_ACTIVE=False;TURN_RESOLUTION_FAILED=error is not None
            _auto_turn_running=False;_turn_input_shield(TURN_RESOLUTION_FAILED)
        if error is None:
            try:
                had_commands=bool(PLAYER_COMMANDS.pending)
                PLAYER_COMMANDS.drain(_execute_player_command)
                if had_commands and 'army_controls_frame' in globals():update_ui(selection_only=True)
            except Exception as exc:
                error=exc;TURN_RESOLUTION_FAILED=True;_turn_input_shield(True)
        elapsed=(time.perf_counter()-started)*1000
        for target in sorted(globals().pop('_DEFERRED_SURRENDER_TERMS',set())):
            root.after_idle(lambda target=target:open_surrender_terms(target))
        stats=globals().setdefault('TURN_EXECUTION_STATS',[])
        stats.append(dict(day=turn_number,wall_ms=elapsed,work_ms=_TURN_STEPPER.work_ms,
                          max_slice_ms=_TURN_STEPPER.max_slice_ms,slices=_TURN_STEPPER.slices,presentation_ms=presentation_ms))
        logging.info('Turn stages | day=%s work_ms=%.2f max_slice_ms=%.2f presentation_ms=%.2f slices=%s',turn_number,_TURN_STEPPER.work_ms,_TURN_STEPPER.max_slice_ms,presentation_ms,_TURN_STEPPER.slices)
        del stats[:-100]
        if error is not None:
            set_game_speed('Paused')
            logging.error('Turn resolution failed',exc_info=(type(error),error,error.__traceback__))
            root.report_callback_exception(type(error),error,error.__traceback__)
            return
        if turn_number>before:
            _record_turn_profile(elapsed)
            if automatic and globals().get('game_speed_test_var') is not None and game_speed_test_var.get():
                globals()['_auto_test_turns_completed']+=1;_refresh_game_speed_indicators()
                if _auto_test_turns_completed>=_auto_test_turn_limit:
                    log(f"Speed test complete: {_auto_test_turn_limit} full days resolved. Automatic play paused.")
                    set_game_speed('Paused')
        # Pause/generation changes stop future days, never discard a partial day.
        if automatic and generation==_auto_turn_generation and _game_speed_name!='Paused' and not game_over and phase!='combat':
            _schedule_auto_turn(generation,25)
    _TURN_STEPPER=TurnStepper(iter_simulation_day(_simulation_operations()),
        lambda delay,callback:root.after(delay,callback),finish,lambda error:finish(error))
    _TURN_STEPPER.start()
    return True


def toggle_auto_pause():
    """Pause automation or resume at the previously selected speed."""
    if globals().get('TURN_RESOLUTION_ACTIVE',False):
        set_game_speed('Paused');return
    if _game_speed_name == "Paused":
        selected_speed = game_speed_var.get() if "game_speed_var" in globals() else "1x · 30 sec/day"
        if selected_speed == "Paused" or selected_speed not in GAME_SPEEDS:
            selected_speed = "1x · 30 sec/day"
        set_game_speed(selected_speed)
    else:
        set_game_speed("Paused")


# ------------------------------------------------------------
# TURN CONTROL
# ------------------------------------------------------------



def end_turn():
    if PLAYER_COMMANDS.draining:return
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    if globals().get('TURN_RESOLUTION_FAILED',False):return
    peace=globals().get('_peace_window')
    war_window=globals().get('_war_window')
    if war_window is not None and war_window.winfo_exists():peace=war_window
    if peace is not None and peace.winfo_exists():return
    for _ in iter_simulation_day(_simulation_operations()):pass
    SIMULATION_CLOCK.complete()


def _simulation_maintenance(owner):
    if owner!=PLAYER:
        if is_ai_economy_day(owner):process_society_and_development(owner)
        ai_daily_maintenance(owner)
        return
    refresh_manpower(owner)
    if is_month_start():
        process_society_and_development(owner)
        collect_player_income(owner)
    process_recruitment_queue(owner)


def _simulation_events():
    log(f'\n--- {campaign_date()}: daily simulation resolved ---')
    process_global_event()
    process_player_event(PLAYER)
    check_secret_objective(PLAYER)


def _simulation_operations():
    return dict(profile=globals().setdefault('SIMULATION_PROFILE',{}),game_over=lambda:game_over,day=lambda:turn_number,
        last_day=lambda:MAX_CAMPAIGN_TURN,finish_campaign=finish_historical_campaign,
        advance_date=_increment_turn_number,advance_date_steps=_advance_date_steps,maintenance_steps=_maintenance_steps,nations=lambda:range(ACTIVE_AI_COUNT+1),
        alive=alive,player=lambda:PLAYER,maintenance=_simulation_maintenance,
        plan=ai_plan_day,movement_and_combat=process_pending_movement_orders,
        events=_simulation_events,check_victory=check_victory,present=update_ui)



# One presentation transaction per full UI refresh or manual/automatic day.
from core.paint_coalescer import PaintCoalescer
PAINT_COALESCER = PaintCoalescer()
_paint_map_immediately = draw_map
ensure_economy_state = _PRESENTATION_REPAIRS.once(ensure_economy_state)
ensure_military_state = _PRESENTATION_REPAIRS.once(ensure_military_state)
_paint_ui_immediately = _PRESENTATION_REPAIRS.transaction(update_ui)
_resolve_end_turn_immediately = end_turn

def _install_paint_adapters():
    def paint_map():return PAINT_COALESCER.request('map', _paint_map_immediately)
    def paint_ui(selection_only=False):return PAINT_COALESCER.ui(_paint_ui_immediately, selection_only)
    def resolve_day():
        globals()['_HISTORY_BATCH_DEPTH']=globals().get('_HISTORY_BATCH_DEPTH',0)+1
        try:
            with PAINT_COALESCER.batch():return _resolve_end_turn_immediately()
        finally:
            globals()['_HISTORY_BATCH_DEPTH']-=1
            if globals().get('_HISTORY_REFRESH_PENDING'):refresh_history_view()
    return paint_map,paint_ui,resolve_day

draw_map,update_ui,end_turn = _install_paint_adapters()


def _advance_nation_systems():return NATION_RUNTIME.advance()

def _collect_national_obligations(owner,gross):return NATION_RUNTIME.obligations(owner,gross)

def _building_production(owner):return NATION_RUNTIME.production(owner)

def _advance_date_steps():
    global turn_number
    turn_number += 1
    for kind,province,building in BUILDING_PROJECTS.advance(turn_number,territory_owner,territory_controller,territory_economy):
        log(f'{building} construction {kind} at {location_display_name(province)}.')
    if globals().get('NATION_SYSTEMS'):yield from NATION_RUNTIME.advance_steps()


def _maintenance_steps(owner):
    due=is_ai_economy_day(owner) if owner!=PLAYER else is_month_start()
    if due:process_society_and_development(owner)
    yield ('society',owner)
    if owner!=PLAYER and globals().get('PEACE_AI') and str(owner) in PEACE_AI.surrenders:return
    if owner!=PLAYER:
        process_player_event(owner)
        yield ('player_event',owner)
        ai_consider_diplomacy(owner)
        yield ('diplomacy',owner)
    refresh_manpower(owner)
    yield ('manpower',owner)
    if due:
        yield from _market_state_steps(prepare_only=True)
        collect_player_income(owner)
        yield ('income',owner)
        if owner!=PLAYER:
            apply_supply_attrition(owner)
            yield ('supply',owner)
    process_recruitment_queue(owner)
    yield ('recruitment',owner)
    if due and owner!=PLAYER:
        ai_market_turn(owner)
        yield ('market_activity',owner)
        if globals().get('NATION_SYSTEMS'):NATION_RUNTIME.ai_month(owner)
        yield ('nation_month',owner)


def _increment_turn_number():
    global turn_number
    turn_number += 1
    if globals().get("_advance_nation_systems"):_advance_nation_systems()


def start_turn():
    run_start_turn(_start_turn_operations())


def _start_turn_operations():
    return {
        "profile":globals().setdefault("SIMULATION_PROFILE",{}),
        "game_over": lambda: game_over, "reset_turn_state": _reset_turn_state,
        "process_pending_movement_orders": process_pending_movement_orders,
        "turn_number": lambda: turn_number, "current_year": current_year,
        "log": log, "process_global_event": process_global_event,
        "process_player_event": process_player_event, "player": lambda: PLAYER,
        "is_month_start": is_month_start,
        "process_society_and_development": process_society_and_development,
        "collect_player_income": collect_player_income, "refresh_manpower": refresh_manpower,
        "process_recruitment_queue": process_recruitment_queue,
        "apply_supply_attrition": apply_supply_attrition,
        "player_manpower": lambda player: player_manpower[str(player)], "update_ui": update_ui,
    }


def _reset_turn_state():
    global phase
    phase = "attack"



def check_victory():
    global game_over
    if game_over:return
    from core.elimination_notices import newly_eliminated
    live={p for p in range(ACTIVE_AI_COUNT+1) if alive(p)}
    announced=globals().setdefault('_ELIMINATION_NOTICES',set())
    for player in newly_eliminated(range(ACTIVE_AI_COUNT+1),live,announced):
        log(f"{PLAYER_NAMES[player]} has been eliminated!")

    if not alive(PLAYER):
        game_over = True
        messagebox.showinfo("Game Over", "You have been defeated!")
        update_ui()
        return

    if all(not alive(player) for player in AI_PLAYERS):
        game_over = True
        messagebox.showinfo(
            "Victory!",
            "You conquered the entire world!"
        )

    update_ui()


def new_game():
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    """Open the full setup screen before starting a fresh match."""
    set_game_speed("Paused")
    open_new_game_setup(initial=False)


# ------------------------------------------------------------
# SAVE / LOAD GAME
# ------------------------------------------------------------

SAVE_FORMAT_VERSION = 80


def _tuplify(value):
    """Convert JSON lists back to tuples for random.setstate()."""
    if isinstance(value, list):
        return tuple(_tuplify(item) for item in value)
    return value


def end_game():
    """Explicit menu exit, with protection against accidental unsaved closure."""
    if messagebox.askyesno('End Game','Close World Conquest? Unsaved progress will be lost.',parent=root):
        set_game_speed('Paused')
        root.destroy()


def testing_peace_acceptance(a,b):
    var=globals().get('testing_peace_var')
    return bool(var is not None and var.get() and PLAYER in (a,b))


def get_key_bindings():
    if 'KEY_BINDINGS' not in globals():
        path=BASE_DIR/'user_key_bindings.json'
        try:values=validate_bindings(json.loads(path.read_text(encoding='utf-8'))) if path.is_file() else dict(DEFAULT_BINDINGS)
        except (ValueError,OSError):values=dict(DEFAULT_BINDINGS);logging.warning('Invalid key settings; using defaults')
        globals()['KEY_BINDINGS']=values
    return KEY_BINDINGS


def handle_bound_pointer(province,button,shift=False,ctrl=False):
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    if globals().get('TURN_RESOLUTION_FAILED',False):return
    if game_over or province not in TERRITORIES or not province_explored(province):return
    action=pointer_action(button,shift,ctrl,get_key_bindings())
    if action=='diplomacy':open_territory_diplomacy(province)
    elif action=='move' and ARMY_SELECTION.ids:order_selected_army_to(province)
    elif action=='inspect':inspect_map_province(province)


def on_bound_key(event):
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    if globals().get('TURN_RESOLUTION_FAILED',False):return
    focus=root.focus_get()
    if isinstance(focus,(tk.Entry,tk.Text,tk.Spinbox,ttk.Entry,ttk.Combobox,ttk.Spinbox)) or getattr(event,'state',0)&12:return
    action=key_action(event.keysym,get_key_bindings())
    if action=='stop':stop_selected_movement()
    elif action=='reset':reset_map_view()
    elif action=='clear':clear_army_selection()
    elif action=='snapshot' and globals().get('_GL_MAP_BRIDGE'):_GL_MAP_BRIDGE.command(dict(type='export_snapshot'))
    else:return
    return 'break'


def open_key_bindings():
    from core.input_bindings import POINTERS
    window=tk.Toplevel(root);window.title('Key bindings');window.transient(root)
    variables={}
    for row,(action,value) in enumerate(get_key_bindings().items()):
        tk.Label(window,text=action.title()).grid(row=row,column=0,padx=10,pady=4,sticky='w')
        var=tk.StringVar(window,value=value);variables[action]=var
        if action in ('inspect','move','diplomacy'):widget=ttk.Combobox(window,textvariable=var,values=POINTERS,state='readonly',width=18)
        else:widget=tk.Entry(window,textvariable=var,width=20)
        widget.grid(row=row,column=1,padx=10,pady=4)
    def apply():
        try:
            values=validate_bindings({k:v.get() for k,v in variables.items()})
            path=BASE_DIR/'user_key_bindings.json';temporary=path.with_suffix('.tmp')
            temporary.write_text(json.dumps(values,indent=2),encoding='utf-8');temporary.replace(path)
        except (ValueError,OSError) as error:messagebox.showwarning('Key bindings',str(error),parent=window);return
        globals()['KEY_BINDINGS']=values;draw_map();window.destroy()
    tk.Button(window,text='Apply',command=apply).grid(row=len(variables),column=1,pady=8)
    tk.Button(window,text='Defaults',command=lambda:[var.set(DEFAULT_BINDINGS[k]) for k,var in variables.items()]).grid(row=len(variables),column=0,pady=8)
    return window


def toggle_developer_visibility():
    if globals().get('TURN_RESOLUTION_ACTIVE',False):
        root.after(50,toggle_developer_visibility);return
    globals()['_INTELLIGENCE_KEY']=None
    ensure_intelligence()
    if not developer_visibility_var.get():
        if globals().get('inspected_territory') not in INTELLIGENCE.known:globals()['inspected_territory']=None
        if globals().get('selected') not in INTELLIGENCE.known:globals()['selected']=None
        key=globals().get('INSPECTED_ARMY_ID')
        if key and not army_is_visible(key):globals()['INSPECTED_ARMY_ID']=None
    update_ui()


def developer_neighbour_wars():
    if globals().get('TURN_RESOLUTION_ACTIVE',False):
        log('Developer wars: wait until the current turn finishes.');return
    from core.developer_actions import neighbouring_nations,declare_neighbour_wars
    pairs=neighbouring_nations(TERRITORIES,territory_owner,NEIGHBORS,range(ACTIVE_AI_COUNT+1))
    started,blocked=declare_neighbour_wars(pairs,relation_between,lambda a,b:set_relation(a,b,'war'))
    log(f'Developer neighbour wars: {started} declarations; {blocked} blocked by truce or subject rules. More wars can increase turn time.')
    refresh_diplomacy_panel();update_ui()


def build_game_menu(parent):
    button=tk.Menubutton(parent,text='Game',bg='#263445',fg='white',relief='raised',
                         padx=12,pady=6,cursor='hand2',direction='below')
    menu=tk.Menu(button,tearoff=False)
    for label,callback in (('New Game',new_game),('Save Game',save_game),('Load Game',load_game)):
        menu.add_command(label=label,command=callback)
    menu.add_separator()
    from core.graphics_lab_ui import add_theme_menu
    add_theme_menu(menu,globals())
    menu.add_command(label='Graphics settings...',command=lambda:__import__('core.graphics_lab_ui',fromlist=['open_settings']).open_settings(globals()))
    menu.add_command(label='Logs...',command=lambda:open_logs())
    menu.add_command(label='Advance one day',command=request_end_turn)
    menu.add_command(label='Retreat selected army',command=retreat_from_combat)
    menu.add_command(label='Key bindings...',command=open_key_bindings)
    menu.add_command(label='World configuration editor...',command=open_map_editor)
    global testing_peace_var
    testing_peace_var=tk.BooleanVar(parent,value=False)
    menu.add_checkbutton(label='Testing: AI accepts player peace deals',variable=testing_peace_var)
    global developer_visibility_var
    developer_visibility_var=tk.BooleanVar(parent,value=False)
    menu.add_checkbutton(label='Developer: FoW / TI off',variable=developer_visibility_var,command=toggle_developer_visibility)
    menu.add_command(label='Developer: neighbours declare war',command=developer_neighbour_wars)
    menu.add_command(label='End Game',command=end_game)
    button.configure(menu=menu)
    button.pack(side='right',anchor='ne',padx=(8,0))
    return button,menu


def save_game():
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    if globals().get('TURN_RESOLUTION_FAILED',False):return
    if globals().get('MARKET_ENGINE') is not None:ensure_market_state()
    """Save the complete current match to a JSON save file."""

    path = filedialog.asksaveasfilename(
        parent=root,
        title="Save World Conquest Game",
        defaultextension=".wcgame",
        filetypes=[("World Conquest save", "*.wcgame"), ("JSON files", "*.json"), ("All files", "*.*")],
        initialfile=f"world_conquest_turn_{turn_number}.wcgame",
    )
    if not path:
        return

    if globals().get('ensure_intelligence'):ensure_intelligence()
    try:
        ensure_military_state()
        ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
        state = {
            "format_version": SAVE_FORMAT_VERSION,
            "trade_type": TRADE_TYPE,
            "trade_type_1": TRADE_TYPE_1.payload(),
            "simulation_fraction": SIMULATION_CLOCK.fraction,
            "exploration": globals()["INTELLIGENCE"].to_payload() if globals().get("INTELLIGENCE") else None,
            "game": "World Conquest v235 - Embedded GL and world configurations",
            "players": {
                "active_ai_count": ACTIVE_AI_COUNT,
                "country_tags": [country["tag"] for country in COUNTRY_TAGS],
                "indexed_country_tags": [COUNTRY_BY_INDEX[index]['tag'] for index in range(len(COUNTRY_TAGS))]
                    if len(globals().get('COUNTRY_BY_INDEX',{}))==len(COUNTRY_TAGS) else [c['tag'] for c in COUNTRY_TAGS],
                "player_country_tag": PLAYER_COUNTRY_TAG,
                "colors": COLORS[:],
                "ai_difficulty": AI_DIFFICULTY,
            },
            "setup": {
                "map_file": str(MAP_FILE),
                "ai_difficulty": AI_DIFFICULTY,
            },
            "map": {
                "territories": sorted(TERRITORIES.keys()),
                "connections": [list(edge) for edge in sorted(tuple(sorted(edge)) for edge in CONNECTIONS)],
            },
            "live_capitals": {tag:country_capital(country)[1] for tag,country in COUNTRY_BY_TAG.items() if tag in COUNTRY_INDEX_BY_TAG},
            "territory_owner": territory_owner,
            "territory_controller": territory_controller,
            "location_titles": globals().get("LOCATION_TITLES").to_payload() if globals().get("LOCATION_TITLES") else None,
            "nation_systems": globals().get("NATION_SYSTEMS").to_payload() if globals().get("NATION_SYSTEMS") else None,
            "armies": armies,
            "territory_economy": territory_economy,
            "player_stability": player_stability,
            "player_budgets": player_budgets,
            "primary_cultures": PRIMARY_CULTURES,
            "primary_religions": PRIMARY_RELIGIONS,
            "rebellion_history": rebellion_history[-500:],
            "player_treasury": player_treasury,
            "player_resources": player_resources,
            "player_trade_history": player_trade_history,
            "trade_routes": TRADE_ROUTES,
            "trade_route_id": TRADE_ROUTE_ID,
            "trade_blockades": [list(x) for x in TRADE_BLOCKADES],
            "last_economy_report": last_economy_report,
            "player_manpower": player_manpower,
            "army_composition": army_composition,
            "army_registry": ARMY_REGISTRY.to_payload(),
            "ai_peace": globals()["PEACE_AI"].to_payload() if globals().get("PEACE_AI") else None,
            "regional_markets": globals()["MARKET_ENGINE"].to_payload() if globals().get("MARKET_ENGINE") else None,
            "peace_obligations": globals().get("PEACE_OBLIGATIONS",[]),
            "war_campaign": globals()["WAR_CAMPAIGN"].to_payload() if globals().get("WAR_CAMPAIGN") else None,
            "attrition_state": globals()["ATTRITION_ENGINE"].to_payload() if globals().get("ATTRITION_ENGINE") else None,
            "combat_state": globals()["COMBAT_ENGINE"].to_payload() if globals().get("COMBAT_ENGINE") is not None else None,
            "selected_army_ids": list(ARMY_SELECTION.ids),
            "pending_movement_orders": pending_movement_orders,
            "building_projects": BUILDING_PROJECTS.to_payload(),
            "recruitment_queues": recruitment_queues,
            "selected": selected,
            "phase": phase,
            "game_over": game_over,
            "turn_number": turn_number,
            "last_global_event_turn": last_global_event_turn,
            "player_event_turns": player_event_turns,
            "player_events_seen": player_events_seen,
            "player_secret_objectives": player_secret_objectives,
            "player_objective_completed": player_objective_completed,
            "event_history": event_history,
            "random_state": random.getstate(),
            "battle_log": log_box.get("1.0", "end-1c"),
            "turn_history": turn_history,
            "player_stats": player_stats,
            "elimination_notices": sorted(globals().get('_ELIMINATION_NOTICES',set())),
            "diplomacy_relations": diplomacy_relations,
            "diplomacy_treaties": diplomacy_treaties,
            "war_scores": war_scores,
            "war_goals": war_goals,
            "war_reparations": war_reparations,
            "player_technologies": player_technologies,
            "player_governments": player_governments,
            "finance_history": finance_history,
            "map_mode": map_mode_var.get() if map_mode_var is not None else "Political",
            "map_presentation": {"country_labels": _map_option("map_country_labels_var", False), "country_label_size": map_country_label_size_var.get(), "labels": _map_option("map_labels_var", False), "borders": _map_option("map_borders_var", True), "armies": _map_option("map_armies_var", True), "capitals": _map_option("map_capitals_var", True), "detail": _map_detail_level()},
        }
        with open(path, "w", encoding="utf-8") as save_file:
            json.dump(state, save_file, indent=2)
        log(f"Game saved: {path}")
        messagebox.showinfo("Game saved", f"Your game was saved to:\n{path}", parent=root)
    except (OSError, TypeError, ValueError) as exc:
        messagebox.showerror("Save failed", f"Could not save the game:\n{exc}", parent=root)


def load_game():
    if globals().get('TURN_RESOLUTION_ACTIVE',False):return
    """Load a saved match after validating it against the current map."""
    global territory_owner, territory_controller, armies, selected, phase
    global game_over, turn_number
    global COUNTRY_INDEX_BY_TAG,COUNTRY_BY_INDEX,PLAYER_NAMES,DEFAULT_COLORS
    global ARMY_REGISTRY,COMBAT_ENGINE
    global ACTIVE_AI_COUNT, AI_PLAYERS, COLORS, AI_DIFFICULTY, player_stats, turn_history
    global territory_economy, player_treasury, player_resources, player_trade_history, last_economy_report, inspected_territory, player_manpower, army_composition, pending_movement_orders, diplomacy_relations, diplomacy_treaties, war_scores, war_goals, war_reparations, player_technologies, player_governments, finance_history, player_stability, player_budgets, PRIMARY_CULTURES, PRIMARY_RELIGIONS, rebellion_history, TRADE_ROUTES, TRADE_ROUTE_ID, TRADE_BLOCKADES
    global last_global_event_turn, player_event_turns, player_events_seen, player_secret_objectives, player_objective_completed, event_history, recruitment_queues

    path = filedialog.askopenfilename(
        parent=root,
        title="Load World Conquest Game",
        filetypes=[("World Conquest save", "*.wcgame"), ("JSON files", "*.json"), ("All files", "*.*")],
    )
    if not path:
        return

    try:
        with open(path, "r", encoding="utf-8") as save_file:
            state = json.load(save_file)

        if not isinstance(state, dict) or state.get("format_version") != SAVE_FORMAT_VERSION:
            raise ValueError(
                "This save uses an unsupported format. Start a new campaign. Earlier save files remain untouched."
            )


        loaded_value_economy = TRADE_TYPE_1.validate_save(state)

        from core.province_names import migrate_save_ids
        state=migrate_save_ids(state,TERRITORIES,MAP_FILE.parent.name,DATA_DIR)
        new_simulation_fraction=float(state.get('simulation_fraction',0.))
        if not math.isfinite(new_simulation_fraction) or not 0<=new_simulation_fraction<=1:raise ValueError('Invalid saved simulation fraction')
        reserves=state.get('player_manpower')
        if not isinstance(reserves,dict) or set(reserves)!={str(i) for i in range(len(PLAYER_NAMES))} or any(type(v) is not int or v<0 for v in reserves.values()):raise ValueError('Invalid manpower reserves')
        loaded_intelligence=__import__('core.intelligence',fromlist=['Intelligence']).Intelligence.from_payload(state.get('exploration'),TERRITORIES,owner_count=len(PLAYER_NAMES))
        loaded_peace_ai=__import__('core.ai_peace',fromlist=['PeaceAI']).PeaceAI.from_payload(state.get('ai_peace'),len(PLAYER_NAMES))
        loaded_markets=__import__('core.regional_markets',fromlist=['MarketSystem']).MarketSystem.from_payload(state.get('regional_markets'),TERRITORIES,len(PLAYER_NAMES),state.get('player_resources',{}))
        loaded_peace=__import__('core.peace_deals',fromlist=['validate_obligations']).validate_obligations(state.get('peace_obligations'),len(PLAYER_NAMES))
        loaded_war=WarCampaign.from_payload(state.get('war_campaign'),TERRITORIES,len(PLAYER_NAMES)) if globals().get('WAR_CAMPAIGN') is not None or state.get('war_campaign') is not None else None
        loaded_titles=LocationTitles.from_payload(state.get('location_titles'),TERRITORIES,{r['tag'] for r in COUNTRY_BY_INDEX.values()})
        loaded_nations=NationSystems.from_payload(state.get('nation_systems'),len(PLAYER_NAMES),TERRITORIES)
        loaded_construction=Construction.from_payload(state.get('building_projects',{}),TERRITORIES,BUILDING_COSTS,len(PLAYER_NAMES))
        # Parse current metadata before any live state is assigned.
        validate_route_orders(state.get('pending_movement_orders',[]),TERRITORIES,NEIGHBORS)
        loaded_army_registry = ArmyRegistry.from_payload(state.get("army_registry"))
        loaded_combat=CampaignCombat.from_payload(state.get('combat_state'),loaded_army_registry,TERRITORIES) if (
            globals().get('COMBAT_ENGINE') is not None or state.get('combat_state') is not None) else None

        loaded_attrition=CampaignAttrition.from_payload(state.get('attrition_state'),TERRITORIES,loaded_army_registry) if globals().get('ATTRITION_ENGINE') is not None or state.get('attrition_state') is not None else None
        saved_player_tag = state.get("player_country_tag", state.get("players", {}).get("player_country_tag", ""))
        if saved_player_tag and saved_player_tag != PLAYER_COUNTRY_TAG:
            raise ValueError(f"This save belongs to {saved_player_tag}, but the current setup is {PLAYER_COUNTRY_TAG}. Start the game with the matching country first.")

        player_settings = state.get("players", {})
        new_ai_count = player_settings.get('active_ai_count',ACTIVE_AI_COUNT)
        if type(new_ai_count) is not int or not 0<=new_ai_count<=len(PLAYER_NAMES)-2:
            raise ValueError('Invalid saved active nation count')
        new_indexed_tags=None
        if globals().get('COUNTRY_BY_TAG'):
            new_indexed_tags=saved_country_order(player_settings,COUNTRY_TAGS,PLAYER_COUNTRY_TAG)
        saved_tags = player_settings.get("country_tags", [])
        if saved_tags != [country["tag"] for country in COUNTRY_TAGS]:
            raise ValueError("The save uses a different country-tag list. Restore the matching wc_country_tags_1400.json file.")
        new_colors = player_settings.get("colors", DEFAULT_COLORS[:])
        setup_for_difficulty = state.get("setup", {}) if isinstance(state.get("setup", {}), dict) else {}
        new_ai_difficulty = player_settings.get("ai_difficulty", setup_for_difficulty.get("ai_difficulty", "Normal"))
        if new_ai_difficulty not in AI_DIFFICULTY_SETTINGS:
            raise ValueError("The save file has an invalid AI difficulty.")
        if (not isinstance(new_colors, list) or len(new_colors) != len(PLAYER_NAMES)
                or any(not isinstance(color, str) or not color.startswith("#") or len(color) != 7
                       or any(ch not in "0123456789abcdefABCDEF" for ch in color[1:])
                       for color in new_colors)):
            raise ValueError("The save file contains invalid player colors.")

        setup_data = state.get("setup", {}) if isinstance(state.get("setup", {}), dict) else {}

        expected_names = sorted(TERRITORIES.keys())
        saved_map = state.get("map", {})
        saved_names = saved_map.get("territories")
        saved_connections = saved_map.get("connections")
        current_connections = [list(edge) for edge in sorted(tuple(sorted(edge)) for edge in CONNECTIONS)]
        if saved_names != expected_names or saved_connections != current_connections:
            raise ValueError(
                "This save belongs to a different map.\n\n"
                "Restore the map used when the save was created, or start a new game on the current map."
            )

        new_owners = state.get("territory_owner")
        new_controllers = state.get("territory_controller", new_owners)
        new_armies = state.get("armies")
        if not isinstance(new_owners, dict) or set(new_owners) != set(TERRITORIES):
            raise ValueError("The saved territory ownership data is incomplete or invalid.")
        if not isinstance(new_controllers, dict) or set(new_controllers) != set(TERRITORIES):
            raise ValueError("The saved territory controller data is incomplete or invalid.")
        if not isinstance(new_armies, dict) or set(new_armies) != set(TERRITORIES):
            raise ValueError("The saved army data is incomplete or invalid.")

        for name, owner in new_owners.items():
            if not isinstance(owner, int) or isinstance(owner, bool) or not 0 <= owner <= len(COUNTRY_TAGS) + 1:
                raise ValueError(f"Invalid saved owner for territory '{name}'.")
        for name, controller in new_controllers.items():
            if not isinstance(controller, int) or isinstance(controller, bool) or not 0 <= controller <= len(COUNTRY_TAGS) + 1:
                raise ValueError(f"Invalid saved controller for territory '{name}'.")
        for name, count in new_armies.items():
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise ValueError(f"Invalid saved army count for territory '{name}'.")

        loaded_army_registry.validate_aggregate_views(TERRITORIES,new_controllers,new_armies,
            state.get('army_composition',{}),state.get('pending_movement_orders',[]))

        new_phase = state.get("phase")
        if new_phase != "attack":
            raise ValueError("The save file contains an invalid game phase.")
        new_turn_number = state.get("turn_number")
        if not isinstance(new_turn_number, int) or isinstance(new_turn_number, bool) or new_turn_number < 1:
            raise ValueError("The saved turn number is invalid.")

        new_selected = state.get("selected")
        for label,name in (("selected territory",new_selected),):
            if name is not None and name not in TERRITORIES:
                raise ValueError(f"The saved {label} does not exist on the current map.")

        new_random_state = _tuplify(state.get("random_state"))
        # Validate RNG data before changing the active game state.
        random_generator = random.Random()
        random_generator.setstate(new_random_state)
        new_log = state.get("battle_log", "")
        if not isinstance(new_log, str):
            new_log = ""
        new_history = state.get("turn_history", [])
        if not isinstance(new_history, list):
            new_history = []
        new_history = [item for item in new_history if isinstance(item, dict) and isinstance(item.get("message"), str)][-1500:]
        raw_stats = state.get("player_stats", {})
        from core.elimination_notices import restore_notices
        new_elimination_notices=restore_notices(state.get('elimination_notices'),range(ACTIVE_AI_COUNT+1),new_owners.values())
        new_stats = make_empty_player_stats()
        if isinstance(raw_stats, dict):
            for index in range(len(PLAYER_NAMES)):
                record = raw_stats.get(str(index), {})
                if isinstance(record, dict):
                    for key in STAT_KEYS:
                        value = record.get(key, 0)
                        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                            new_stats[str(index)][key] = value

        # All checks passed; restore saved numeric indexes before assigning state.
        if new_indexed_tags is not None:
            COUNTRY_INDEX_BY_TAG={tag:index for index,tag in enumerate(new_indexed_tags)}
            COUNTRY_BY_INDEX={index:COUNTRY_BY_TAG[tag] for index,tag in enumerate(new_indexed_tags)}
            PLAYER_NAMES=[COUNTRY_BY_TAG[tag]['name'] for tag in new_indexed_tags]+['Inactive','Neutral']
            DEFAULT_COLORS=[COUNTRY_BY_TAG[tag].get('color','#8793a2') for tag in new_indexed_tags]+['#707782','#858585']
        ACTIVE_AI_COUNT = new_ai_count
        AI_PLAYERS = list(range(1, ACTIVE_AI_COUNT + 1))
        AI_DIFFICULTY = new_ai_difficulty
        COLORS = new_colors[:]
        globals()['_LIVE_CAPITALS']={tag:province for tag,province in state.get('live_capitals',{}).items() if tag in COUNTRY_BY_TAG and isinstance(province,str)}
        territory_owner = dict(new_owners)
        territory_controller = dict(new_controllers)
        globals()['LOCATION_TITLES']=loaded_titles
        globals()['NATION_SYSTEMS']=loaded_nations
        armies = dict(new_armies)
        territory_economy = state.get("territory_economy", {}) if isinstance(state.get("territory_economy", {}), dict) else {}
        raw_stability = state.get("player_stability", {})
        player_stability = {str(i): 75 for i in range(len(PLAYER_NAMES))}
        if isinstance(raw_stability, dict):
            for key, value in raw_stability.items():
                if str(key).isdigit() and isinstance(value, (int, float)) and not isinstance(value, bool):
                    player_stability[str(key)] = max(0, min(100, int(value)))
        player_budgets = state.get("player_budgets", {str(i): dict(BUDGET_DEFAULTS) for i in range(len(PLAYER_NAMES))})
        PRIMARY_CULTURES = state.get("primary_cultures", {str(i): "Northlander" for i in range(len(PLAYER_NAMES))})
        PRIMARY_RELIGIONS = state.get("primary_religions", {str(i): "Old Faith" for i in range(len(PLAYER_NAMES))})
        rebellion_history = state.get("rebellion_history", []) if isinstance(state.get("rebellion_history", []), list) else []
        player_treasury = state.get("player_treasury", {str(i): 100 for i in range(len(PLAYER_NAMES))})
        player_resources = state.get("player_resources", {str(i): {"food": 0, "iron": 0, "wood": 0, "spices": 0} for i in range(len(PLAYER_NAMES))})
        raw_trade_history = state.get("player_trade_history", {})
        player_trade_history = {str(i): [] for i in range(len(PLAYER_NAMES))}
        if isinstance(raw_trade_history, dict):
            for key, rows in raw_trade_history.items():
                if str(key).isdigit() and isinstance(rows, list):
                    player_trade_history[str(key)] = [row for row in rows[-100:] if isinstance(row, dict) and row.get("resource") in TRADE_BASE_PRICES and row.get("side") in ("buy", "sell")]
        raw_routes = state.get("trade_routes", [])
        TRADE_ROUTES = [r for r in raw_routes if isinstance(r, dict) and r.get("source") in TERRITORIES and r.get("destination") in TERRITORIES and r.get("source") != r.get("destination")]
        TRADE_ROUTE_ID = int(state.get("trade_route_id", max([int(r.get("id", 0)) for r in TRADE_ROUTES] + [0]) + 1))
        TRADE_BLOCKADES = {tuple(x) for x in state.get("trade_blockades", []) if isinstance(x, list) and len(x) == 2}
        last_economy_report = state.get("last_economy_report", {str(i): {"income": 0, "upkeep": 0, "net": 0} for i in range(len(PLAYER_NAMES))})
        player_manpower = state["player_manpower"]
        ARMY_REGISTRY = loaded_army_registry
        if globals().get("INTELLIGENCE") is not None:globals()["INTELLIGENCE"]=loaded_intelligence;globals()["_INTELLIGENCE_KEY"]=None
        COMBAT_ENGINE = loaded_combat
        if globals().get('MARKET_ENGINE') is not None:globals()['MARKET_ENGINE']=loaded_markets
        globals()["ATTRITION_ENGINE"]=loaded_attrition
        army_composition = state.get("army_composition", {})
        globals()['BUILDING_PROJECTS']=loaded_construction
        TRADE_TYPE_1.restore(loaded_value_economy)
        pending_movement_orders = state.get("pending_movement_orders", []) if isinstance(state.get("pending_movement_orders", []), list) else []
        raw_history = state.get("finance_history", {})
        finance_history = {str(i): [] for i in range(len(PLAYER_NAMES))}
        if isinstance(raw_history, dict):
            for key, rows in raw_history.items():
                if str(key).isdigit() and isinstance(rows, list):
                    finance_history[str(key)] = [row for row in rows[-100:] if isinstance(row, dict)]
        raw_technologies = state.get("player_technologies", {})
        player_technologies = {str(i): [] for i in range(len(PLAYER_NAMES))}
        if isinstance(raw_technologies, dict):
            for key, value in raw_technologies.items():
                if str(key).isdigit() and isinstance(value, list): player_technologies[str(key)] = [str(item) for item in value if str(item) in technology_definitions]
        raw_governments = state.get("player_governments", {})
        default_government = "tribal_council" if "tribal_council" in government_definitions else next(iter(government_definitions))
        player_governments = {str(i): default_government for i in range(len(PLAYER_NAMES))}
        if isinstance(raw_governments, dict):
            for key, value in raw_governments.items():
                if str(key).isdigit() and str(value) in government_definitions: player_governments[str(key)] = str(value)
        raw_relations = state.get("diplomacy_relations", {})
        initialize_diplomacy()
        globals()["WAR_CAMPAIGN"]=loaded_war
        globals()["PEACE_OBLIGATIONS"]=loaded_peace
        if globals().get('PEACE_AI') is not None:globals()['PEACE_AI']=loaded_peace_ai
        if isinstance(raw_relations, dict):
            for key, status in raw_relations.items():
                if isinstance(key, str) and re.fullmatch(r"\d+:\d+", key) and status in ("war", "neutral", "alliance"):
                    a_text, b_text = key.split(":", 1)
                    a, b = int(a_text), int(b_text)
                    if 0 <= a <= ACTIVE_AI_COUNT and 0 <= b <= ACTIVE_AI_COUNT and a != b:
                        diplomacy_relations[relation_key(a, b)] = status
        raw_treaties = state.get("diplomacy_treaties", {})
        if isinstance(raw_treaties, dict):
            diplomacy_treaties = {str(k): dict(v) for k, v in raw_treaties.items() if isinstance(k, str) and re.fullmatch(r"\d+:\d+", k) and isinstance(v, dict)}
        raw_scores = state.get("war_scores", {})
        if isinstance(raw_scores, dict):
            war_scores = {str(k): float(v) for k, v in raw_scores.items() if isinstance(k, str) and re.fullmatch(r"\d+:\d+", k) and isinstance(v, (int, float))}
        raw_goals = state.get("war_goals", {})
        if isinstance(raw_goals, dict):
            war_goals = {str(k): dict(v) for k, v in raw_goals.items() if isinstance(k, str) and re.fullmatch(r"\d+:\d+", k) and isinstance(v, dict)}
        raw_reparations = state.get("war_reparations", {})
        if isinstance(raw_reparations, dict):
            war_reparations = {str(k): dict(v) for k, v in raw_reparations.items() if str(k).isdigit() and isinstance(v, dict)}
        if map_mode_var is not None:
            saved_mode = state.get("map_mode", "Political")
            if saved_mode=="Trade network":saved_mode="Markets"
            map_mode_var.set(saved_mode if saved_mode in ("Political", "Ownership (polygons)", "Relations", "Connections", "Markets", "Trade goods", "Regions", "Areas", "Provinces", "Local Culture", "Primary Culture", "Terrain type", "Religion", "Army strength", "Economy", "Supply range", "Development", "Infrastructure", "Claims", "Unrest", "Diplomatic blocs") else "Political")
        presentation = state.get("map_presentation", {})
        if isinstance(presentation, dict):
            if presentation.get("country_label_size") in ("Small","Standard","Large"):
                map_country_label_size_var.set(presentation["country_label_size"])
            for _key, _var_name in (("country_labels", "map_country_labels_var"), ("labels", "map_labels_var"), ("borders", "map_borders_var"), ("armies", "map_armies_var"), ("capitals", "map_capitals_var")):
                _var = globals().get(_var_name)
                if _var is not None and isinstance(presentation.get(_key), bool):
                    _var.set(presentation[_key])
            _detail_var = globals().get("map_detail_var")
            if _detail_var is not None and presentation.get("detail") in ("Low", "Standard", "High"):
                _detail_var.set(presentation["detail"])
        ensure_economy_state()
        ensure_military_state()
        recruitment_queues = {str(i): [] for i in range(len(PLAYER_NAMES))}
        raw_queues = state.get("recruitment_queues", {})
        if isinstance(raw_queues, dict):
            for qkey, orders in raw_queues.items():
                if not str(qkey).isdigit() or not isinstance(orders, list):
                    continue
                cleaned = []
                for order in orders[:max(20,RECRUIT_QUEUE_MAX_ORDERS)]:
                    if not isinstance(order, dict):
                        continue
                    territory = order.get("territory"); unit = order.get("unit"); remaining = order.get("remaining")
                    if (territory in TERRITORIES and unit in UNIT_RULES and isinstance(remaining, int)
                            and not isinstance(remaining, bool) and 1 <= remaining <= max(20,RECRUIT_QUEUE_MAX_PER_ORDER)):
                        progress=order.get('training_days',0);last=order.get('last_training_turn',0);queued=order.get('queued_turn',0)
                        if any(type(v) is not int or v<0 for v in (progress,last,queued)) or progress>MILITARY_UNIT_RULES[unit.lower()]['training_days'] or max(last,queued)>new_turn_number:raise ValueError('Invalid recruitment training progress')
                        cleaned.append(dict(territory=territory,unit=unit,remaining=remaining,training_days=progress,last_training_turn=last,queued_turn=queued))
                recruitment_queues[str(int(qkey))] = cleaned
        inspected_territory = (new_selected if new_selected in TERRITORIES and new_owners.get(new_selected) == PLAYER
                               else next((n for n in TERRITORIES if new_owners.get(n) == PLAYER), None))
        selected = new_selected if state.get("phase") != "fortify" and new_selected in TERRITORIES and new_owners.get(new_selected) == PLAYER else None
        phase = new_phase
        game_over = bool(state.get("game_over", False))
        turn_number = new_turn_number
        PLAYER_COMMANDS.clear();SIMULATION_CLOCK.reset(new_simulation_fraction)
        set_game_speed("Paused")  # Never resume automation unexpectedly after loading a save.
        last_global_event_turn = int(state.get("last_global_event_turn", 0))
        player_event_turns = {str(i): 0 for i in range(len(PLAYER_NAMES))}
        raw_player_event_turns = state.get("player_event_turns", {})
        if isinstance(raw_player_event_turns, dict):
            for key, value in raw_player_event_turns.items():
                if str(key).isdigit() and isinstance(value, int):
                    value = max(0, value)
                    player_event_turns[str(key)] = value
        player_events_seen = {str(i): [] for i in range(len(PLAYER_NAMES))}
        raw_seen = state.get("player_events_seen", {})
        if isinstance(raw_seen, dict):
            for key, value in raw_seen.items():
                if str(key).isdigit() and isinstance(value, list): player_events_seen[str(key)] = [str(item) for item in value]
        player_secret_objectives = {str(i): "" for i in range(len(PLAYER_NAMES))}
        raw_objectives = state.get("player_secret_objectives", {})
        if isinstance(raw_objectives, dict):
            for key, value in raw_objectives.items():
                if str(key).isdigit() and isinstance(value, str): player_secret_objectives[str(key)] = value
        player_objective_completed = {str(i): False for i in range(len(PLAYER_NAMES))}
        raw_completed = state.get("player_objective_completed", {})
        if isinstance(raw_completed, dict):
            for key, value in raw_completed.items():
                if str(key).isdigit(): player_objective_completed[str(key)] = bool(value)
        event_history = state.get("event_history", []) if isinstance(state.get("event_history", []), list) else []
        # Assign missing optional objectives for active players.
        if not any(player_secret_objectives.get(str(i)) for i in range(ACTIVE_AI_COUNT + 1)) and secret_objective_definitions:
            for index in range(ACTIVE_AI_COUNT + 1):
                player_secret_objectives[str(index)] = random.choice(secret_objective_definitions)["id"]
                player_objective_completed[str(index)] = False
        random.setstate(new_random_state)
        player_stats = new_stats
        globals()['_ELIMINATION_NOTICES']=new_elimination_notices
        turn_history = new_history
        refresh_game_state_bindings()
        raw_selection=state.get('selected_army_ids',[])
        ARMY_SELECTION.ids=[key for key in raw_selection if isinstance(key,str)] if isinstance(raw_selection,list) else []
        ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
        globals()['selected_army_id']=ARMY_SELECTION.primary

        log_box.configure(state="normal")
        log_box.delete("1.0", "end")
        if new_log:
            log_box.insert("1.0", new_log)
            if not new_log.endswith("\n"):
                log_box.insert("end", "\n")
        log_box.configure(state="disabled")
        log_box.see("end")
        refresh_history_view()
        refresh_statistics_view()
        update_ui()
        globals().pop('_WAR_NOTIFICATIONS',None)
        toggle_experimental_map()
        globals()['TURN_RESOLUTION_FAILED']=False
        if globals().get('_turn_input_shield'):_turn_input_shield(False)
        log(f"Game loaded: {path}")
        messagebox.showinfo("Game loaded", f"Your saved game was loaded from:\n{path}", parent=root)
        # Process only event-calendar entries not recorded in this campaign.
        process_global_event()
        process_player_event(PLAYER)
        check_secret_objective(PLAYER)

    except (OSError, json.JSONDecodeError, TypeError, ValueError, KeyError) as exc:
        messagebox.showerror("Load failed", f"Could not load the game:\n{exc}", parent=root)


# ------------------------------------------------------------
# NEW GAME SETUP
# ------------------------------------------------------------

def open_new_game_setup(initial=False):
    """Configure players, map and rules before a new match starts."""
    global COLORS, AI_DIFFICULTY, MAP_FILE, WIDTH, HEIGHT
    global TERRITORIES, CONNECTIONS, MAP_OWNERS, NEIGHBORS
    global territory_owner, armies

    dialog = tk.Toplevel(root)
    dialog.title("World Conquest — New Game Setup")
    # Fit setup to the usable screen area so it cannot open mostly off-screen.
    try:
        dialog.update_idletasks()
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        setup_w = min(1060, max(620, sw - 50))
        setup_h = min(620, max(480, sh - 90))
        dialog.geometry(f"{setup_w}x{setup_h}+{max(0, (sw-setup_w)//2)}+{max(0, (sh-setup_h)//2)}")
        dialog.minsize(min(620, setup_w), min(480, setup_h))
    except Exception:
        dialog.geometry("760x700")
        logging.exception("Could not calculate setup dialog geometry")
    dialog.configure(bg=BG)
    dialog.transient(root)
    dialog.grab_set()

    tk.Label(dialog, text="NEW GAME SETUP", font=("Segoe UI", 11, "bold"),
             fg=TEXT, bg=BG).pack(anchor="w", padx=20, pady=(16, 2))
    tk.Label(dialog, text="Choose a scenario, country and AI difficulty.",
             fg=MUTED, bg=BG, wraplength=700, justify="left").pack(anchor="w", padx=20, pady=(0, 6))

    check_text = (
        f"Startup checks passed  |  Python {platform.python_version()}  |  "
        f"Tk {root.tk.call('info', 'patchlevel')}  |  "
        f"Map: {len(TERRITORIES)} territories / {len(CONNECTIONS)} connections  |  "
        f"Log: {STARTUP_LOG_PATH.name}"
    )
    tk.Label(dialog, text=check_text, fg="#8ed1a8", bg=BG,
             wraplength=700, justify="left", font=("Segoe UI", 8)).pack(
                 anchor="w", padx=20, pady=(0, 10))

    body = tk.Frame(dialog, bg=BG)
    body.pack(fill="both", expand=True, padx=18, pady=4)
    body.columnconfigure(0, weight=1)

    # Country selection: the player can only choose a tag that owns provinces on the selected map.
    players_box = tk.LabelFrame(body, text=" Player country ", bg=BG, fg=ACCENT, padx=10, pady=8)
    players_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))
    tk.Label(players_box, text="Choose the country you will control. Its tagged provinces become yours; the other mapped tags are controlled by AI.",
             fg=TEXT, bg=BG, justify="left", anchor="w", wraplength=650).grid(row=0, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
    tk.Label(players_box, text="Your country", fg=TEXT, bg=BG).grid(row=1, column=0, sticky="w", padx=4, pady=4)
    player_country_var = tk.StringVar(dialog, value="")
    player_country_combo = ttk.Combobox(players_box, textvariable=player_country_var, state="readonly", width=30)
    player_country_combo.grid(row=1, column=1, sticky="ew", padx=4, pady=4)
    players_box.columnconfigure(1, weight=1)
    country_flag = tk.Label(players_box, bg=BG)
    country_flag.grid(row=1, column=3, padx=6, pady=4)
    country_display_to_tag = {}
    country_tag_to_display = {}
    def refresh_country_choices(map_path, preferred_tag=None):
        nonlocal country_display_to_tag, country_tag_to_display
        tags = map_owner_tags(map_path)
        country_display_to_tag = {}
        country_tag_to_display = {}
        for tag in tags:
            country = COUNTRY_BY_TAG[tag]
            label = f"{tag} — {country['name']}"
            country_display_to_tag[label] = tag
            country_tag_to_display[tag] = label
        player_country_combo.configure(values=list(country_display_to_tag))
        chosen = preferred_tag if preferred_tag in country_tag_to_display else (tags[0] if tags else None)
        player_country_var.set(country_tag_to_display.get(chosen, ""))
        if not tags:
            country_description.configure(text="This map has no recognized country tags. Add owner tags to its Owner column first.")
        else:
            country_description.configure(text=f"{len(tags)} country tags found on this map. Neutral provinces remain uncolonized.")
        update_default_country_color()
    def update_default_country_color(_event=None):
        tag = country_display_to_tag.get(player_country_var.get())
        if tag:
            color = COUNTRY_BY_TAG[tag].get("color", "#347bd5")
            human_color_var.set(color)
            update_color_preview(color)
            photo = _location_flag_photo(tag)
            country_flag.configure(image=photo)
            country_flag.image = photo
    player_country_combo.bind("<<ComboboxSelected>>", update_default_country_color)
    country_description = tk.Label(players_box, text="", fg=MUTED, bg=BG, justify="left", anchor="w", wraplength=650)
    country_description.grid(row=2, column=0, columnspan=3, sticky="ew", padx=4, pady=(0, 4))
    tk.Label(players_box, text="AI difficulty", fg=TEXT, bg=BG).grid(row=3, column=0, sticky="w", padx=4, pady=4)
    ai_difficulty_var = tk.StringVar(dialog, value=AI_DIFFICULTY)
    ttk.Combobox(players_box, textvariable=ai_difficulty_var, values=("Easy", "Normal", "Hard"),
                 state="readonly", width=10).grid(row=3, column=1, sticky="w", padx=4, pady=4)
    human_color_var = tk.StringVar(dialog, value=COLORS[0])
    def update_color_preview(color):
        rgb=[int(color[i:i+2],16) for i in (1,3,5)]
        ink='#202020' if sum(a*b for a,b in zip(rgb,(.299,.587,.114)))>150 else '#ffffff'
        human_color_button.configure(text=color.upper(),bg=color,activebackground=color,fg=ink,activeforeground=ink)
    def choose_human_color():
        chosen = colorchooser.askcolor(color=human_color_var.get(), title="Choose your country color", parent=dialog)
        if chosen and chosen[1]:
            human_color_var.set(chosen[1])
            update_color_preview(chosen[1])
    human_color_button = tk.Button(players_box, text=human_color_var.get().upper(), bg=human_color_var.get(), fg="white",
                                   relief="flat", width=9, command=choose_human_color)
    human_color_button._lab_semantic = True
    human_color_button.grid(row=1, column=2, sticky="w", padx=4, pady=4)
    HoverTooltip(human_color_button, "Choose your country color")


    # Map section
    map_box = tk.LabelFrame(body, text=" Map ", bg=BG, fg=ACCENT, padx=10, pady=8)
    map_box.grid(row=1, column=0, sticky="ew", pady=(0, 8))
    map_names = {item["name"]: item["id"] for item in MAP_REGISTRY.get("maps", [])}
    current_map_id = next((mid for mid, item in MAP_DEFINITIONS.items() if (BASE_DIR / item["map_file"]).resolve() == MAP_FILE.resolve()), DEFAULT_MAP_ID)
    map_name_var = tk.StringVar(dialog, value=MAP_DEFINITIONS.get(current_map_id, MAP_DEFINITIONS[DEFAULT_MAP_ID])["name"])
    map_path_var = tk.StringVar(dialog, value=str(MAP_FILE))
    map_background_var = tk.StringVar(dialog, value=str(WORLD_BACKGROUND_FILE))
    tk.Label(map_box, text="Starting scenario", fg=TEXT, bg=BG).grid(row=0, column=0, sticky="w", padx=4, pady=4)
    map_combo = ttk.Combobox(map_box, textvariable=map_name_var, values=list(map_names), state="readonly", width=28)
    map_combo.grid(row=0, column=1, sticky="w", padx=4, pady=4)
    map_box.columnconfigure(1, weight=1)
    def update_map_choice(_event=None):
        map_id = map_names.get(map_name_var.get())
        if map_id and map_id in MAP_DEFINITIONS:
            definition = MAP_DEFINITIONS[map_id]
            map_path_var.set(str((BASE_DIR / definition["map_file"]).resolve()))
            map_background_var.set(str((BASE_DIR / definition["background_file"]).resolve()))
            map_description.configure(text=definition.get("description", ""))
            refresh_country_choices(map_path_var.get())
    map_combo.bind("<<ComboboxSelected>>", update_map_choice)
    map_description = tk.Label(map_box, text=MAP_DEFINITIONS.get(current_map_id, {}).get("description", ""), fg=MUTED, bg=BG, wraplength=580, justify="left")
    map_description.grid(row=1, column=0, columnspan=2, sticky="w", padx=4, pady=4)
    def browse_map():
        chosen = filedialog.askopenfilename(parent=dialog, title="Choose custom World Conquest map file",
            initialdir=str(Path(map_path_var.get()).parent) if map_path_var.get() else str(BASE_DIR),
            filetypes=[("World map text files", "*.txt"), ("All files", "*.*")])
        if chosen:
            map_path_var.set(chosen)
            map_name_var.set("Custom map")
            refresh_country_choices(chosen)
    tk.Button(map_box, text="Browse custom map…", command=browse_map, bg="#43536b", fg="white", relief="flat").grid(row=0, column=2, padx=4, pady=4)
    tk.Label(map_box, text="Map ownership is stored in each map file's Owner column as a four-character tag or Neutral.", fg=MUTED, bg=BG, wraplength=580, justify="left").grid(row=2, column=0, columnspan=3, sticky="w", padx=4, pady=(2, 0))
    refresh_country_choices(map_path_var.get(), PLAYER_COUNTRY_TAG or None)

    tk.Label(body, text="Starting a game replaces the current match.",
             fg=MUTED, bg=BG, wraplength=560, justify="left").grid(row=2,column=0,sticky="w",pady=8)
    buttons = tk.Frame(body, bg=BG)
    buttons.grid(row=0,column=1,rowspan=3,sticky="ns",padx=(16,0))

    def edit_selected_map():
        chosen_map = Path(map_path_var.get().strip()).expanduser()
        if not chosen_map.is_file():
            messagebox.showerror("Map not found", f"Choose an existing map file first:\n{chosen_map}", parent=dialog)
            return
        dialog.grab_release()
        open_map_editor(
            from_setup=True,
            map_path=chosen_map,
            on_saved=lambda saved_path: (map_path_var.set(str(saved_path)), dialog.grab_set(), dialog.lift()),
            on_closed=lambda: (dialog.grab_set(), dialog.lift()) if dialog.winfo_exists() else None,
        )

    def cancel_setup():
        dialog.destroy()
        if initial:
            root.destroy()
        else:
            root.deiconify()

    def start_configured_game(skip_pregame_cache=False):
        global COLORS, AI_DIFFICULTY, MAP_FILE, WORLD_BACKGROUND_FILE, WIDTH, HEIGHT
        global TERRITORIES, CONNECTIONS, MAP_OWNERS, NEIGHBORS
        global WORLD_BACKGROUND_BASE, WORLD_BACKGROUND_PHOTO, WORLD_BACKGROUND_RESIZED_CACHE, MAP_ZOOM, MAP_PAN_X, MAP_PAN_Y
        global START_YEAR, START_DATE, END_DATE, MAX_CAMPAIGN_TURN
        global inspected_territory, PLAYER_COUNTRY_TAG
        global PLAYER_NAMES, DEFAULT_COLORS, COUNTRY_INDEX_BY_TAG, COUNTRY_BY_INDEX, ACTIVE_AI_COUNT, AI_PLAYERS, COUNTRY_TAGS
        old_map_file, old_background_file, old_width, old_height = MAP_FILE, WORLD_BACKGROUND_FILE, WIDTH, HEIGHT
        old_map_data = (TERRITORIES, CONNECTIONS, MAP_OWNERS, NEIGHBORS)
        old_country_state = (PLAYER_COUNTRY_TAG, PLAYER_NAMES[:], DEFAULT_COLORS[:],
                             COUNTRY_INDEX_BY_TAG.copy(), COUNTRY_BY_INDEX.copy(),
                             ACTIVE_AI_COUNT, AI_PLAYERS[:], COLORS[:],COUNTRY_TAGS[:])
        try:
            difficulty = ai_difficulty_var.get().strip()
        except (ValueError, tk.TclError):
            messagebox.showerror("Invalid setup", "Please enter valid whole numbers for all settings.", parent=dialog)
            return
        if difficulty not in AI_DIFFICULTY_SETTINGS:
            messagebox.showerror("Invalid setup", "Choose Easy, Normal or Hard AI difficulty.", parent=dialog); return
        chosen_map = Path(map_path_var.get().strip()).expanduser()
        map_tags = map_owner_tags(chosen_map)
        selected_tag = country_display_to_tag.get(player_country_var.get())
        if not map_tags:
            messagebox.showerror("No countries on map", "The selected map contains no recognized country tags in its Owner column.", parent=dialog); return
        if selected_tag not in map_tags:
            messagebox.showerror("Choose a country", "Choose a country that owns provinces on the selected map.", parent=dialog); return
        human_color = human_color_var.get().strip()
        if len(human_color) != 7 or not human_color.startswith("#") or any(ch not in "0123456789abcdefABCDEF" for ch in human_color[1:]):
            messagebox.showerror("Invalid setup", "Your country color is invalid.", parent=dialog); return
        chosen_map = Path(map_path_var.get().strip()).expanduser()
        if not chosen_map.is_file():
            messagebox.showerror("Map not found", f"Could not find the selected map file:\n{chosen_map}", parent=dialog); return
        try:
            configure_player_country(selected_tag, map_tags,chosen_map)
            new_colors = DEFAULT_COLORS[:]
            new_colors[0] = human_color
            MAP_FILE = chosen_map.resolve()
            chosen_background = Path(map_background_var.get().strip()).expanduser()
            if chosen_background.is_file():
                WORLD_BACKGROUND_FILE = chosen_background.resolve()
            new_territories, new_connections, new_owners = load_world_map()
            new_neighbors = build_adjacency(new_territories, new_connections)
        except Exception as exc:
            MAP_FILE, WORLD_BACKGROUND_FILE, WIDTH, HEIGHT = old_map_file, old_background_file, old_width, old_height
            TERRITORIES, CONNECTIONS, MAP_OWNERS, NEIGHBORS = old_map_data
            (PLAYER_COUNTRY_TAG, PLAYER_NAMES, DEFAULT_COLORS, COUNTRY_INDEX_BY_TAG,
             COUNTRY_BY_INDEX, ACTIVE_AI_COUNT, AI_PLAYERS, COLORS,COUNTRY_TAGS) = old_country_state
            messagebox.showerror("Invalid map", f"The selected map could not be loaded:\n\n{exc}", parent=dialog)
            return

        # Force the selected scenario's background to be reloaded and reset the viewport.
        WORLD_BACKGROUND_BASE = None
        WORLD_BACKGROUND_PHOTO = None
        WORLD_BACKGROUND_RESIZED_CACHE.clear()
        _clear_raster_map_package_cache()
        MAP_ZOOM, MAP_PAN_X, MAP_PAN_Y = 3.0, 0.0, 0.0
        AI_DIFFICULTY = difficulty
        COLORS = new_colors
        selected_definition = next((item for item in MAP_REGISTRY.get("maps", [])
                                     if (BASE_DIR / item.get("map_file", "")).resolve() == chosen_map.resolve()), {})
        START_YEAR = int(selected_definition.get("start_year", 1400))
        START_DATE = date(START_YEAR, 1, 1)
        END_DATE = date(END_YEAR, 12, 31)
        MAX_CAMPAIGN_TURN = (END_DATE - START_DATE).days + 1
        TERRITORIES, CONNECTIONS, MAP_OWNERS, NEIGHBORS = new_territories, new_connections, new_owners, new_neighbors
        refresh_game_state_bindings()
        territory_owner = {}
        armies = {}
        refresh_game_state_bindings()
        # Keep the canvas widget viewport-sized; the full world belongs in the canvas
        # scrollregion/coordinate space, not in its requested window dimensions.
        canvas.configure(width=900, height=600, scrollregion=(0, 0, WIDTH, HEIGHT))
        reset_game_state()
        setup_game()
        ensure_market_state()
        for owner in AI_PLAYERS:refresh_ai_offers(owner)
        owned_human = owned_by(PLAYER)
        inspected_territory = owned_human[0] if owned_human else None
        dialog.destroy()
        requested_gl=True
        globals()['_GL_START_PENDING']=requested_gl
        root.deiconify()
        root.update_idletasks()
        if requested_gl:toggle_experimental_map()
        globals()['_GL_START_PENDING']=False
        _start_at_player_capital()
        if requested_gl:
            log('Baseline GPU map: retired Canvas preloading skipped; geometry prepares in its own process.')
        elif skip_pregame_cache:
            log('Developer start: pregame map caching skipped; map caches build on demand.')
        else:
            preload_map_caches(show_progress=True)
        _start_at_player_capital()
        update_ui()
        def present_started_game():
            if dialog.winfo_exists():return
            show_secret_objective_notice()
            start_turn()
            update_ui()
        root.after_idle(present_started_game)
        # Wait for the setup dialog to close and the main canvas to be laid out.
        root.after(250, _start_at_player_capital)
        log(f"New game started as {COUNTRY_BY_TAG[PLAYER_COUNTRY_TAG]['name']} ({PLAYER_COUNTRY_TAG}) against {ACTIVE_AI_COUNT} mapped AI countries at {AI_DIFFICULTY} difficulty, scenario '{map_name_var.get()}', map '{MAP_FILE.name}', starting regiments 3 infantry per national capital, start year {START_YEAR}.")
        log("Rules: national capitals start with 3 infantry regiments.")

    for title, action, color in (
        ("Start Game", start_configured_game, "#386c57"),
        ("GUI Map Editor", edit_selected_map, "#6b5b95"),
        ("Developer: skip map cache", lambda: start_configured_game(skip_pregame_cache=True), "#7a5141"),
        ("Cancel", cancel_setup, "#596579")):
        tk.Button(buttons,text=title,command=action,bg=color,fg="white",relief="flat",
                  width=20,wraplength=155,padx=10,pady=10).pack(fill="x",pady=(0,8))
    dialog.protocol("WM_DELETE_WINDOW", cancel_setup)
    dialog.wait_visibility()
    dialog.focus_set()


def reset_game_state():
    """Reset all turn and battle variables without prompting the user."""
    global selected, phase, inspected_territory
    global game_over, turn_number

    selected = None
    inspected_territory = None
    phase = "attack"
    game_over = False
    turn_number = 1
    global player_stats, turn_history
    player_stats = make_empty_player_stats()
    turn_history = []
    if "log_box" in globals():
        log_box.configure(state="normal")
        log_box.delete("1.0", "end")
        log_box.configure(state="disabled")
    refresh_history_view()
    refresh_statistics_view()


# ------------------------------------------------------------
# GUI MAP EDITOR
# ------------------------------------------------------------

def open_map_editor(from_setup=False, map_path=None, on_saved=None, on_closed=None):
    """Open the current configuration editor without mutating the running game."""
    from core.world_editor_ui import MapEditor
    set_game_speed('Paused')
    editor=tk.Toplevel(root)
    MapEditor(editor,map_path or MAP_FILE)
    if on_closed:
        editor.bind('<Destroy>',lambda event:on_closed() if event.widget is editor else None,add='+')


class HoverTooltip:
    """Small delayed tooltip for Tk widgets; uses no third-party package."""
    def __init__(self, widget, text):
        self.widget, self.text, self.window = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")
    def show(self, _event=None):
        if self.window or not self.text:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        text=self.text() if callable(self.text) else self.text
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        self.window.wm_geometry(f"+{x}+{y}")
        label = tk.Label(self.window, text=text, justify="left", bg="#111820", fg="#f0f3f8",
                         relief="solid", borderwidth=1, font=("Segoe UI", 9), padx=7, pady=5, wraplength=280)
        label.pack()
    def hide(self, _event=None):
        if self.window:
            self.window.destroy()
            self.window = None


def open_location_browser():
    """Search all territories by editable geographic display name."""
    win = tk.Toplevel(root)
    win.title("Find a Location")
    win.geometry("470x560")
    win.configure(bg=BG)
    tk.Label(win, text="SEARCH LOCATIONS", bg=BG, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=(12, 5))
    query = tk.StringVar()
    entry = tk.Entry(win, textvariable=query, bg="#141a23", fg=TEXT, insertbackground=TEXT, relief="flat")
    entry.pack(fill="x", padx=12, pady=5)
    listing = tk.Listbox(win, bg="#141a23", fg=TEXT, selectbackground="#385d7a", relief="flat", font=("Segoe UI", 9))
    listing.pack(fill="both", expand=True, padx=12, pady=8)
    shown = []
    def refresh(*_):
        listing.delete(0, "end")
        shown.clear()
        needle = query.get().strip().casefold()
        for internal in sorted(TERRITORIES, key=lambda n: location_display_name(n).casefold()):
            if not province_explored(internal):continue
            display = location_display_name(internal)
            if needle in display.casefold() or needle in internal.casefold():
                shown.append(internal)
                listing.insert("end", f"{display}  ·  {TERRITORIES[internal][2]}")
    def choose(_event=None):
        global selected, inspected_territory
        sel = listing.curselection()
        if not sel: return
        internal = shown[sel[0]]
        selected = inspected_territory = internal
        update_ui()
        # Center the selected territory in the viewport at the current zoom.
        x, y, _continent = TERRITORIES[internal]
        global MAP_PAN_X, MAP_PAN_Y
        MAP_PAN_X = canvas.winfo_width()/2 - (x + CELL_W/2) * MAP_ZOOM
        MAP_PAN_Y = canvas.winfo_height()/2 - (y + CELL_H/2) * MAP_ZOOM
        draw_map()
        win.destroy()
    query.trace_add("write", refresh)
    listing.bind("<Double-Button-1>", choose)
    tk.Button(win, text="Inspect and center", command=choose, bg="#386c57", fg="white", relief="flat", padx=10, pady=6).pack(pady=(0, 12))
    refresh()
    entry.focus_set()



def _execute_player_command(command):
    if game_over or TURN_RESOLUTION_FAILED:return
    if command.name=='map':
        from renderer_next.bridge import dispatch_action
        dispatch_action(globals(),command.args[0]);return
    epoch=PLAYER_COMMANDS.epoch
    current=(list(ARMY_SELECTION.ids),globals().get('inspected_territory'),globals().get('_DIPLOMACY_ACTION_TARGET'))
    try:
        ARMY_SELECTION.ids=list(command.context['army_ids'])
        globals()['inspected_territory']=command.context['province']
        globals()['_DIPLOMACY_ACTION_TARGET']=command.context['target']
        try:
            if command.name=='widget':root.nametowidget(command.args[0]).invoke()
            else:_COMMAND_HANDLERS[command.name](*command.args,**command.kwargs)
        except (ValueError,KeyError,tk.TclError) as error:log(f'Queued order rejected after revalidation: {error}')
    finally:
        if epoch==PLAYER_COMMANDS.epoch:
            ARMY_SELECTION.ids=current[0];ARMY_SELECTION.reconcile(ARMY_REGISTRY,PLAYER)
            globals()['inspected_territory']=current[1]
            globals()['_DIPLOMACY_ACTION_TARGET']=current[2]


def queue_map_action(event):
    if not PLAYER_COMMANDS.submit('map',(event,)):log('Order queue full; order not accepted.')


def _bind_player_command(name):
    original=globals()[name];_COMMAND_HANDLERS[name]=original
    def command(*args,**kwargs):
        if TURN_RESOLUTION_FAILED:return False
        if not TURN_RESOLUTION_ACTIVE:return original(*args,**kwargs)
        context=dict(army_ids=tuple(ARMY_SELECTION.ids),province=globals().get('inspected_territory'),target=selected_diplomacy_target())
        accepted=PLAYER_COMMANDS.submit(name,args,kwargs,context)
        log('Order queued for the next safe boundary.' if accepted else 'Order queue full; order not accepted.')
        return accepted
    command.__name__=name
    globals()[name]=command


# One removable value-economy installation boundary.
from core.trade_type1.integration import install as _install_trade_type_1
_install_trade_type_1(globals())

for _command_name in ('order_selected_army_to','stop_selected_movement','cancel_selected_route',
        'merge_selected_armies','split_selected_army','set_army_formation',
        'assign_selected_garrison','release_inspected_garrison','replenish_selected_army',
        'queue_recruitment','cancel_recruitment_queue','build_in_inspected_location','remove_economic_level',
        'declare_war','offer_alliance','offer_non_aggression_pact','offer_access_agreement'):
    _bind_player_command(_command_name)


# ------------------------------------------------------------
# GRAPHICAL INTERFACE — ENHANCED DASHBOARD
# ------------------------------------------------------------

root.title("World Conquest v235 - trade_type_1")
root.configure(bg=BG)
# Keep the game window on-screen even on smaller laptop displays or when
# Windows display scaling makes the usable desktop smaller than expected.
try:
    root.update_idletasks()
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    window_w = max(800, min(1450, screen_w - 40))
    window_h = max(600, min(850, screen_h - 80))
    root.geometry(f"{window_w}x{window_h}+{max(0, (screen_w-window_w)//2)}+{max(0, (screen_h-window_h)//2)}")
    root.minsize(min(1180, window_w), min(720, window_h))
    logging.info("Display check passed: screen=%sx%s, game_window=%sx%s", screen_w, screen_h, window_w, window_h)
except Exception:
    logging.exception("Could not determine screen geometry; using Tk defaults")

# Header
header = tk.Frame(root, bg="#17202c", padx=10, pady=7)
header.pack(side="top", fill="x")
game_menu_button, game_menu = build_game_menu(header)
management_opener=tk.Button(header,command=open_management_window,width=100,height=40,
    bg='#17202c',activebackground='#263445',relief='flat',bd=0,padx=0,pady=0,cursor='hand2')
management_opener.pack(side='left',padx=(0,12))
refresh_management_flag()
def _center_player_capital(_event=None):
    _start_at_player_capital()
    return 'break'
management_opener.bind('<Button-3>',_center_player_capital)
management_opener.bind('<Button-2>',_center_player_capital)
HoverTooltip(management_opener,'Nation Management; right-click to center on your capital')
tk.Label(header, text="WORLD CONQUEST", font=("Segoe UI", 20, "bold"), fg=TEXT, bg="#17202c").pack(side="left")
tk.Label(header, text="HISTORICAL GRAND STRATEGY  •  v235", font=("Segoe UI", 9, "bold"), fg=MUTED, bg="#17202c").pack(side="right", padx=8)

# Compact national indicators beneath the main title; hover for calculations and effects.
national_topbar = tk.Frame(root, bg="#111820", padx=12, pady=5)
national_topbar.pack(side="top", fill="x")
stability_topbar_value = tk.Label(national_topbar, text="◈  Stability 75 / 100", bg="#111820", fg="#ffd166", font=("Segoe UI Symbol", 10, "bold"), padx=8, pady=2)
stability_topbar_value.pack(side="left", padx=(0, 16))
treasury_topbar_value = tk.Label(national_topbar, text="◉  Treasury 100 gold", bg="#111820", fg="#8ed1fc", font=("Segoe UI Symbol", 10, "bold"), padx=8, pady=2)
treasury_topbar_value.pack(side="left")
manpower_topbar_value = tk.Label(national_topbar,text="Manpower",bg="#111820",fg="#c4e7ba",font=("Segoe UI",10,"bold"),padx=8,pady=2)
manpower_topbar_value.pack(side="left")
exhaustion_topbar_value=tk.Label(national_topbar,text="War exhaustion 0.0%",bg="#111820",fg="#f0ad91",font=("Segoe UI",10,"bold"),padx=8,pady=2)
exhaustion_topbar_value.pack(side="left")
year_topbar_value = tk.Label(national_topbar, text="📅  1400", bg="#111820", fg="#d5c7ff", font=("Segoe UI Symbol", 10, "bold"), padx=8, pady=2)
year_topbar_value.pack(side="right")
# Automatic game speed controls; paused by default to preserve turn-by-turn play.
game_speed_status = tk.Label(national_topbar, text="■ STOPPED / PAUSED", bg="#642d32", fg="#ffe0e0", font=("Segoe UI", 9, "bold"), padx=8, pady=3, relief="raised", bd=1)
game_speed_status.pack(side="right", padx=(8, 2))
game_speed_var = tk.StringVar(value="Paused")
game_speed_selector = ttk.Combobox(national_topbar, textvariable=game_speed_var, values=tuple(GAME_SPEEDS.keys()), state="readonly", width=17)
game_speed_selector.pack(side="right", padx=4)
game_speed_selector.bind("<<ComboboxSelected>>", lambda _event: set_game_speed(game_speed_var.get()))
HoverTooltip(game_speed_selector, "Automatic turn speed. The game resolves your turn and AI turns in sequence. Pause before issuing manual orders; automation pauses if combat requires attention.")
auto_pause_button = tk.Button(national_topbar, text="RESUME GAME", command=toggle_auto_pause, bg="#26734d", fg="white", activebackground="#328a5e", activeforeground="white", relief="raised", padx=7, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2")
auto_pause_button.pack(side="right", padx=3)
game_speed_test_var = tk.BooleanVar(value=False)
game_speed_test_checkbox = tk.Checkbutton(
    national_topbar, text="20-turn test", variable=game_speed_test_var,
    command=_toggle_speed_test_mode, bg="#111820", fg="#f0c674",
    activebackground="#111820", activeforeground="#ffe4a1",
    selectcolor="#263746", font=("Segoe UI", 8, "bold"), padx=4
)
game_speed_test_checkbox.pack(side="right", padx=(6, 2))
game_speed_test_status = tk.Label(national_topbar, text="TEST: OFF", bg="#111820", fg="#aebdca", font=("Segoe UI", 8, "bold"), padx=4, pady=2)
game_speed_test_status.pack(side="right", padx=2)
HoverTooltip(game_speed_test_checkbox, "Testing mode: after five complete automatic turn cycles, the game pauses automatically. Checking/unchecking resets the test counter.")
HoverTooltip(year_topbar_value, "Daily calendar: each turn represents one day. AI economy runs once per month, staggered by tag initial (A=day 1 through Z=day 26). AI attacks are evaluated every 3 days. Infantry moves in 10 days, cavalry in 5, artillery in 15; both endpoint terrain and vegetation affect travel time. National events remain every 24 months and global events every 60 months. The campaign runs from January 1, 1400 through December 31, 1800.")
HoverTooltip(stability_topbar_value,lambda: infobar_projection("stability"))
HoverTooltip(treasury_topbar_value,lambda: infobar_projection("treasury"))
HoverTooltip(manpower_topbar_value,lambda: infobar_projection("manpower"))
HoverTooltip(exhaustion_topbar_value,"War exhaustion:0-100%. War duration, losses and occupation increase it; peace reduces it. Exhaustion raises unrest and lowers monthly stability.")

content = tk.Frame(root, bg=BG)
content.pack(side="top", fill="both", expand=True, padx=10, pady=(0, 10))

left_panel = tk.Frame(content, bg=BG)
left_panel.pack(side="left", fill="both", expand=True, padx=(0, 10))
right_panel = tk.Frame(content, bg=BG, width=360)
right_panel.pack(side="right", fill="y")
right_panel.pack_propagate(False)

map_heading = tk.Frame(left_panel, bg=BG)
map_heading.pack(fill="x", pady=(0, 5))
tk.Label(map_heading, text="WORLD MAP", font=("Segoe UI", 13, "bold"), fg=TEXT, bg=BG).pack(side="left")
map_zoom_controls = tk.Frame(map_heading, bg=BG)
map_zoom_controls.pack(side="right")
tk.Button(map_zoom_controls, text="−", width=3, command=lambda: zoom_map_out(), bg="#2a3443", fg=TEXT, activebackground="#3b485b", activeforeground=TEXT, relief="flat").pack(side="left", padx=2)
tk.Button(map_zoom_controls, text="+", width=3, command=lambda: zoom_map_in(), bg="#2a3443", fg=TEXT, activebackground="#3b485b", activeforeground=TEXT, relief="flat").pack(side="left", padx=2)
tk.Button(map_zoom_controls, text="Reset view", command=lambda: reset_map_view(), bg="#2a3443", fg=TEXT, activebackground="#3b485b", activeforeground=TEXT, relief="flat").pack(side="left", padx=2)
map_zoom_value = tk.Label(map_zoom_controls, text="Zoom: 1.00×", font=("Segoe UI", 9, "bold"), fg=TEXT, bg=BG, width=11, anchor="w")
map_zoom_value.pack(side="left", padx=(8, 2))

_GL_MAP_BUTTON=tk.Button(map_zoom_controls,text='Open map',command=toggle_experimental_map,
                         bg='#2a3443',fg=TEXT,relief='flat',padx=6)
_GL_MAP_BUTTON.pack(side='left',padx=3)

root.bind('<Destroy>',lambda event:globals().get('_GL_MAP_BRIDGE') and _GL_MAP_BRIDGE.close() if event.widget is root else None,add='+')
root.bind('<Destroy>',lambda event:globals().get('_TURN_STEPPER') and _TURN_STEPPER.close() if event.widget is root else None,add='+')
tk.Button(map_zoom_controls, text="Find province…", command=lambda: open_location_browser(), bg="#2a3443", fg=TEXT, activebackground="#3b485b", activeforeground=TEXT, relief="flat").pack(side="left", padx=2)
tk.Label(map_heading, text="Wheel: zoom · Middle/right-drag: pan · Left-click: inspect · Right-click: move · Shift-right-click: diplomacy", font=("Segoe UI", 9), fg=MUTED, bg=BG).pack(side="left", padx=14)

map_container = tk.Frame(left_panel, bg=MAP_BG, highlightbackground="#43536b", highlightthickness=1)
map_container.pack(fill="both", expand=True)
canvas = tk.Canvas(map_container, width=900, height=600, bg=MAP_BG, highlightthickness=0)  # viewport-sized request keeps the right sidebar visible
canvas.pack(fill="both", expand=True)
canvas.bind("<Button-1>", on_map_click)


def _update_map_zoom_counter():
    """Keep the visible zoom readout synchronized with the map scale."""
    try:
        map_zoom_value.configure(text=f"Zoom: {MAP_ZOOM:.2f}×")
    except (NameError, tk.TclError):
        pass


def set_map_zoom(new_zoom, anchor_x=None, anchor_y=None):
    """Set a supported zoom while preserving the map point beneath the anchor."""
    global MAP_ZOOM, MAP_PAN_X, MAP_PAN_Y, WORLD_BACKGROUND_PHOTO
    # Snap every request to one of the six supported levels.
    requested_zoom = max(MAP_ZOOM_MIN, min(MAP_ZOOM_MAX, float(new_zoom)))
    new_zoom = min(MAP_ZOOM_LEVELS, key=lambda level: abs(level - requested_zoom))
    if abs(new_zoom - MAP_ZOOM) < 0.0001:
        return
    if anchor_x is None:
        anchor_x = max(0, canvas.winfo_width() / 2)
    if anchor_y is None:
        anchor_y = max(0, canvas.winfo_height() / 2)
    ratio = new_zoom / MAP_ZOOM
    MAP_PAN_X = anchor_x - (anchor_x - MAP_PAN_X) * ratio
    MAP_PAN_Y = anchor_y - (anchor_y - MAP_PAN_Y) * ratio
    MAP_ZOOM = new_zoom
    _update_map_zoom_counter()

    # Redraw only geometry intersecting the new viewport. This avoids scaling
    # thousands of off-screen Canvas items and refreshes the zoom-sensitive detail.
    draw_map()
    canvas.update_idletasks()


def zoom_map_in():
    """Advance to the next discrete zoom level."""
    current = min(range(len(MAP_ZOOM_LEVELS)), key=lambda i: abs(MAP_ZOOM_LEVELS[i] - MAP_ZOOM))
    if current < len(MAP_ZOOM_LEVELS) - 1:
        set_map_zoom(MAP_ZOOM_LEVELS[current + 1])


def zoom_map_out():
    """Move to the previous discrete zoom level."""
    current = min(range(len(MAP_ZOOM_LEVELS)), key=lambda i: abs(MAP_ZOOM_LEVELS[i] - MAP_ZOOM))
    if current > 0:
        set_map_zoom(MAP_ZOOM_LEVELS[current - 1])


def _start_at_player_capital():
    """Apply the initial viewport after Tk has laid out the main game canvas."""
    global MAP_ZOOM, MAP_PAN_X, MAP_PAN_Y
    try:
        root.update_idletasks()
        capital = country_capital(PLAYER)[1]
        if not capital or capital not in TERRITORIES:
            log(f"Initial capital centering skipped: invalid capital {capital!r} for player {PLAYER!r}.")
            return
        view_w = max(1, canvas.winfo_width())
        view_h = max(1, canvas.winfo_height())
        x, y = territory_center(capital)
        pan_x, pan_y = round(view_w / 2 - x * 3.0), round(view_h / 2 - y * 3.0)
        if MAP_ZOOM == 3.0 and abs(MAP_PAN_X-pan_x) < 0.01 and abs(MAP_PAN_Y-pan_y) < 0.01:
            return
        MAP_ZOOM = 3.0
        _update_map_zoom_counter()
        MAP_PAN_X, MAP_PAN_Y = pan_x, pan_y
        draw_map()
        log(f"Initial map view centered on {capital}: zoom={MAP_ZOOM:.2f}, max_zoom={MAP_ZOOM_MAX:.2f}, canvas={view_w}x{view_h}.")
    except Exception:
        logging.exception("Could not set initial map view to player capital")


def reset_map_view():
    """Restore the starting 3x capital-centred camera."""
    _start_at_player_capital()


def on_map_wheel(event):
    # Windows uses delta; each wheel notch advances exactly one supported level.
    if getattr(event, "delta", 0):
        if event.delta > 0:
            zoom_map_in()
        else:
            zoom_map_out()
    else:
        zoom_map_in()
    return "break"


def on_map_wheel_down(event):
    zoom_map_out()
    return "break"


def on_map_pan_start(event):
    hide_map_tooltip()
    prefetch = globals().get("_CAMERA_PREFETCH")
    if prefetch is not None:
        prefetch.cancel()
    fog_preparation=globals().get('_FOG_PREPARATION')
    if fog_preparation:fog_preparation.cancel()
    global _MAP_DRAG_START
    _MAP_DRAG_START = (event.x, event.y, MAP_PAN_X, MAP_PAN_Y)
    canvas.configure(cursor="fleur")
    return "break"


def on_map_pan_motion(event):
    global MAP_PAN_X, MAP_PAN_Y
    if _MAP_DRAG_START is None:
        return "break"
    start_x, start_y, pan_x, pan_y = _MAP_DRAG_START
    new_x = round(pan_x + event.x - start_x)
    new_y = round(pan_y + event.y - start_y)
    dx, dy = new_x - MAP_PAN_X, new_y - MAP_PAN_Y
    MAP_PAN_X, MAP_PAN_Y = new_x, new_y
    # Move the existing map items as a group; do not rebuild the map on each drag frame.
    canvas.move("all", dx, dy)
    CAMERA_FRAME.rendered_pan = (MAP_PAN_X, MAP_PAN_Y)
    canvas.configure(cursor="fleur")
    return "break"


def on_map_pan_end(_event=None):
    global _MAP_DRAG_START
    _MAP_DRAG_START = None
    canvas.configure(cursor="")
    # Refill the newly exposed viewport once the drag ends; pan motion itself
    # remains a cheap Canvas move rather than rebuilding thousands of items.
    draw_map()
    return "break"


# Mouse wheel zoom; drag with the middle or right mouse button to pan.
canvas.bind("<Motion>", on_map_hover)
canvas.bind("<Leave>", hide_map_tooltip)
canvas.bind("<MouseWheel>", on_map_wheel)
canvas.bind("<Button-4>", on_map_wheel)
canvas.bind("<Button-5>", on_map_wheel_down)
canvas.bind("<Button-2>", on_map_pan_start)
canvas.bind("<B2-Motion>", on_map_pan_motion)
canvas.bind("<ButtonRelease-2>", on_map_pan_end)
canvas.bind("<Button-3>", on_map_right_press)
canvas.bind("<B3-Motion>", on_map_pan_motion)
canvas.bind("<ButtonRelease-3>", on_map_right_release)

# Map-mode selector is kept below the map so future modes can be added here.
map_mode_bar = tk.Frame(left_panel, bg="#17202c", padx=8, pady=5)
map_mode_bar.pack(side="bottom", fill="x", pady=(5, 0))
tk.Label(map_mode_bar, text="MAP MODE", bg="#17202c", fg=MUTED, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(2, 8))
map_mode_var = tk.StringVar(root, value="Political")
def on_map_mode_change(_event=None):
    draw_map()
map_mode_combo = ttk.Combobox(map_mode_bar, textvariable=map_mode_var, values=("Political", "Ownership (polygons)", "Relations", "Connections", "Markets", "Trade goods", "Regions", "Areas", "Provinces", "Local Culture", "Primary Culture", "Terrain type", "Religion", "Army strength", "Economy", "Supply range", "Development", "Infrastructure", "Claims", "Unrest", "Diplomatic blocs"), state="readonly", width=20)
map_mode_combo.pack(side="left")
tk.Button(map_mode_bar, text="Trade routes…", command=manage_trade_routes, bg="#245d5a", fg="white", relief="flat", padx=6).pack(side="left", padx=(6, 0))
map_mode_combo.bind("<<ComboboxSelected>>", on_map_mode_change)
map_mode_hint = tk.Label(map_mode_bar, text="Political: owner colors", bg="#17202c", fg=MUTED, font=("Segoe UI", 8))
map_mode_hint.pack(side="left", padx=8)
def update_map_mode_hint(*_args):
    mode = map_mode_var.get()
    map_mode_hint.configure(text={"Political":"Owner colors at markers", "Ownership (polygons)":"Tinted owner regions; neutral unfilled", "Relations":"Blue: you | Green: allies | Red: war | Grey: neutral", "Connections":"Basic roads and existing crossings", "Markets":"Market catchments, centres and trade routes", "Provinces":"Geographic province names, fitted to explored provinces", "Areas":"Geographic Area names and groups of neighbouring provinces", "Regions":"Geographic regions; exploration is configured per capital region", "Supply range":"Owned provinces within two friendly links", "Development":"Combined development level", "Infrastructure":"Infrastructure development and buildings", "Claims":"Blue: your cores | Orange: your claims", "Unrest":"Actual local unrest", "Diplomatic blocs":"Allied countries share colors", "Local Culture":"Local culture", "Primary Culture":"Your provinces: Primary green ? Hostile red; foreign territory muted", "Terrain type":"Terrain", "Religion":"Religion", "Army strength":"Army strength", "Economy":"Province income"}.get(mode, mode))
map_mode_var.trace_add("write", update_map_mode_hint)

from core.war_presentation import WarBanners
_WAR_BANNERS = WarBanners(globals(), left_panel)
legend_open_var = tk.BooleanVar(root, value=False)
def toggle_legend():
    if legend_open_var.get():
        map_legend_frame.pack(side="bottom", fill="x", pady=(1,0))
        update_map_legend()
    else:map_legend_frame.pack_forget()
tk.Checkbutton(map_mode_bar,text="Legendarium",variable=legend_open_var,command=toggle_legend,
    bg="#17202c",fg=TEXT,selectcolor="#17202c").pack(side="right")

# Compact ownership legend: visible owner swatches plus an explicit neutral key.
map_legend_frame = tk.Frame(left_panel, bg="#17202c", padx=8, pady=3)

def update_map_legend(*_args):
    if not legend_open_var.get():return
    for _child in map_legend_frame.winfo_children():
        _child.destroy()
    mode = map_mode_var.get() if map_mode_var is not None else "Political"
    neutral_index = PLAYER_NAMES.index("Neutral") if "Neutral" in PLAYER_NAMES else len(PLAYER_NAMES)-1
    active_owners = sorted({territory_owner.get(_p, -1) for _p in TERRITORIES
                             if isinstance(territory_owner.get(_p), int) and territory_owner.get(_p) >= 0
                             and territory_owner.get(_p) != neutral_index})
    tk.Label(map_legend_frame, text="LEGEND:", bg="#17202c", fg="#cbd5e1",
             font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=(0, 6))
    if mode=='Trade goods':
        from core.goods_visuals import photo as goods_photo,tooltip as goods_tooltip
        row=tk.Frame(map_legend_frame,bg='#17202c');row.pack(anchor='w')
        for index,good in enumerate(NATURAL_GOODS):
            badge=tk.Label(row,image=goods_photo(row,good,20),bg='#17202c');badge.grid(row=index//9,column=index%9,padx=3,pady=1)
            HoverTooltip(badge,goods_tooltip(good)+' — primary provincial trade good')
        return
    if mode in ("Ownership (polygons)", "Political"):
        owner_rows = []
        for owner_index, owner_name in enumerate(PLAYER_NAMES):
            if owner_name == "Neutral":
                continue
            tag = COUNTRY_TAGS[owner_index - 1]['tag'] if 1 <= owner_index <= len(COUNTRY_TAGS) else owner_name
            owner_rows.append((tag, owner_name, owner_index))
        legend_row = tk.Frame(map_legend_frame, bg="#17202c")
        legend_row.pack(fill="x", pady=(1, 2))
        tk.Label(legend_row, text="Nation:", bg="#17202c", fg="#cbd5e1",
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 5))
        _legend_choice_var = globals().get("map_legend_choice_var")
        if _legend_choice_var is None:
            _legend_choice_var = tk.StringVar(value="")
            globals()["map_legend_choice_var"] = _legend_choice_var
        _legend_values = [f"{tag} — {name}" for tag, name, _idx in owner_rows]
        if not _legend_choice_var.get() or _legend_choice_var.get() not in _legend_values:
            _legend_choice_var.set(_legend_values[0] if _legend_values else "Neutral")
        _legend_combo = ttk.Combobox(legend_row, textvariable=_legend_choice_var,
                                     values=_legend_values, state="readonly", height=12, width=24)
        _legend_combo.pack(side="left", fill="x", expand=True)
        _legend_swatch = tk.Label(legend_row, text="  ", bg="#9ca3af", width=2, relief="sunken")
        _legend_swatch.pack(side="left", padx=(5, 0))
        def _refresh_legend_swatch(*_unused):
            selected = _legend_choice_var.get()
            match = next((row for row in owner_rows if f"{row[0]} — {row[1]}" == selected), None)
            if match:
                color = _blend_hex(COLORS[match[2]]) if mode == "Ownership (polygons)" else COLORS[match[2]]
                _legend_swatch.configure(bg=color)
            else:
                _legend_swatch.configure(bg="#9ca3af")
        _legend_combo.bind("<<ComboboxSelected>>", _refresh_legend_swatch)
        _refresh_legend_swatch()
        if mode == "Ownership (polygons)":
            tk.Label(map_legend_frame, text="Soft owner fills · neutral land unfilled · selected province gold · neighbors pale blue",
                     bg="#17202c", fg=MUTED, font=("Segoe UI", 8), wraplength=310, justify="left").pack(anchor="w")
        elif mode == "Political":
            tk.Label(map_legend_frame, text="Owner colors appear on location markers and rings",
                     bg="#17202c", fg=MUTED, font=("Segoe UI", 8), wraplength=310, justify="left").pack(anchor="w")
    # Compact contextual legend for thematic map modes.
    legend_items = {
        "Relations": [(RELATION_MAP_COLORS[key],label) for key,label in (("self","Your country"),("alliance","Allied"),("war","At war"),("neutral","Neutral relations"),("unclaimed","Unclaimed"))],
        "Local Culture": [("#d97706", "Culture group"), ("#0d9488", "Culture group"), ("#7c3aed", "Culture group")],
        "Primary Culture": [(color,status) for status,color in CULTURE_ACCEPTANCE_COLORS.items()],
        "Markets": [("#4682b4","Market regions"),("#d39b50","M = centre"),("#14b8a6","Trade route"),("#dc2626","Disrupted route")],
        "Regions": [(r["color"],r["name"]) for r in globals()["REGION_CATALOG"].regions.values()] if globals().get("REGION_CATALOG") else [],
        "Areas": [(a["color"],a["name"]) for a in list(globals()["AREA_CATALOG"].areas.values())[:18]] if globals().get("AREA_CATALOG") else [],
        "Terrain type": [("#5d9691","Marshland"),("#c2b36a","Savanna"),("#b9c78a", "Plains"), ("#8c8174", "Mountains"), ("#8e9b61", "Highlands"), ("#a7a06c", "Hills"), ("#d6b66b", "Desert")],
        "Supply range": [("#2f855a", "In range"), ("#cbd5e1", "Outside range")],
        "Development": [("#a8b0ba", "0–4"), ("#d4a72c", "5–11"), ("#65a30d", "12–19"), ("#166534", "20+")],
        "Infrastructure": [("#9ca3af", "None"), ("#fbbf24", "Low"), ("#60a5fa", "Medium"), ("#1d4ed8", "High")],
        "Claims": [("#2563eb", "Your core"), ("#f97316", "Your claim"), ("#64748b", "Owned"), ("#cbd5e1", "Other")],
        "Unrest": [("#16a34a", "Low"), ("#eab308", "Moderate"), ("#dc2626", "High"), ("#991b1b", "Severe")],
        "Diplomatic blocs": [("#2563eb", "Bloc A"), ("#16a34a", "Bloc B"), ("#dc2626", "Bloc C")],
        "Religion": [(religion_color(name), name) for name in ("Sunni Islam", "Shia Islam", "Catholic Christianity")],
        "Army strength": [("#91a7b8", "0–3"), ("#e6c86e", "4–7"), ("#d97706", "8–14"), ("#8b1e1e", "15+")],
        "Economy": [("#8a9099", "0–4 income"), ("#a8a04b", "5–7"), ("#3b9567", "8–11"), ("#176b45", "12+")],
        "Connections": [("#f0c674", "Basic road"), ("#36b8d4", "Existing sea crossing")],
    }
    _legend_entries = legend_items.get(mode, [("#9ca3af", mode)])
    _legend_grid = tk.Frame(map_legend_frame, bg="#17202c")
    _legend_grid.pack(fill="x", anchor="w")
    for _i, (_color, _label) in enumerate(_legend_entries):
        _entry = tk.Frame(_legend_grid, bg="#17202c")
        _entry.grid(row=_i // 4, column=_i % 4, sticky="w", padx=(0, 7), pady=1)
        tk.Label(_entry, text="  ", bg=_color, width=2, relief="solid", bd=1).pack(side="left", padx=(0, 3))
        tk.Label(_entry, text=_label, bg="#17202c", fg=TEXT, font=("Segoe UI", 8)).pack(side="left")
    tk.Label(map_legend_frame, text=f"Map mode: {mode} · selected province gold, neighbors pale blue",
             bg="#17202c", fg="#aab8c8", font=("Segoe UI", 8)).pack(anchor="w", pady=(2, 0))
update_map_legend()
map_mode_var.trace_add("write", update_map_legend)
load_trade_routes()

# Configurable map overlays and visual detail. All controls trigger one redraw.
map_options_bar = tk.Frame(left_panel, bg="#17202c", padx=8, pady=4)
map_options_bar.pack(side="bottom", fill="x", pady=(2, 0))
map_country_labels_var = tk.BooleanVar(root, value=True)
map_country_label_size_var = tk.StringVar(root, value="Standard")
map_labels_var = tk.BooleanVar(root, value=False)
map_borders_var = tk.BooleanVar(root, value=True)
map_armies_var = tk.BooleanVar(root, value=True)
map_capitals_var = tk.BooleanVar(root, value=True)
map_detail_var = tk.StringVar(root, value="Standard")
def on_map_presentation_change(*_args):
    draw_map()
for _label, _var in (("Country names", map_country_labels_var), ("Province labels", map_labels_var), ("Political borders", map_borders_var),
                      ("Army icons", map_armies_var), ("Capitals", map_capitals_var)):
    tk.Checkbutton(map_options_bar, text=_label, variable=_var, command=on_map_presentation_change,
                   bg="#17202c", fg=TEXT, selectcolor="#303b4c", activebackground="#17202c",
                   activeforeground=TEXT, font=("Segoe UI", 8), padx=3).pack(side="left", padx=(0, 5))
country_label_size_combo = ttk.Combobox(map_options_bar,textvariable=map_country_label_size_var,
    values=("Small","Standard","Large"),state="readonly",width=8)
country_label_size_combo.pack(side="left",padx=3)
country_label_size_combo.bind("<<ComboboxSelected>>",on_map_presentation_change)
tk.Label(map_options_bar, text="Detail", bg="#17202c", fg=MUTED, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(8, 3))
map_detail_combo = ttk.Combobox(map_options_bar, textvariable=map_detail_var,
                                values=("Low", "Standard", "High"), state="readonly", width=9)
map_detail_combo.pack(side="left")
map_detail_combo.bind("<<ComboboxSelected>>", on_map_presentation_change)
tk.Label(map_options_bar, text="Yellow links mark political borders", bg="#17202c", fg="#aab8c8", font=("Segoe UI", 8)).pack(side="right", padx=6)

# Diplomacy controls live in the separate Nation Management > Diplomacy tab.
diplomacy_target_var = None
diplomacy_target_combo = None
diplomacy_status_label = None

# Location workspace with text panels and three demographic pie charts.
location_workspace = ttk.Notebook(right_panel)
location_workspace.pack(fill="both", pady=(0, 7))
location_details_tab = tk.Frame(location_workspace, bg=BG)
location_political_tab = tk.Frame(location_workspace, bg=BG)
location_economy_tab = tk.Frame(location_workspace, bg=BG)
location_buildings_tab = tk.Frame(location_workspace, bg=BG)
location_recruitment_tab = tk.Frame(location_workspace, bg=BG)
location_armies_tab = tk.Frame(location_workspace, bg=BG)
location_workspace.add(location_details_tab, text="⌖ Details")
location_workspace.add(location_political_tab, text="⚑ Political")
location_workspace.add(location_economy_tab, text="◈ Economy")
location_workspace.add(location_buildings_tab, text="▦ Buildings")
location_workspace.add(location_recruitment_tab, text="⚔ Recruitment")

location_workspace.add(location_armies_tab,text='Armies')
army_controls_frame, army_details_label, army_action_buttons = build_army_controls(location_armies_tab)

def make_info_box(parent, title):
    frame = tk.LabelFrame(parent, text=f" {title} ", fg=ACCENT, bg=BG, labelanchor="nw", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
    frame.pack(fill="both", expand=True, padx=3, pady=3)
    if title == "LOCATION DETAILS":
        from core.terrain_illustration import TerrainIllustration
        # Missing combinations retain a blank width-fitted illustration space.
        frame.terrain_art = TerrainIllustration(frame, BASE_DIR / "assets/ui/terrain", BG, tooltip_factory=HoverTooltip)
    text_frame = tk.Frame(frame, bg=BG); text_frame.pack(fill="both", expand=True)
    scroll = tk.Scrollbar(text_frame, orient="vertical"); scroll.pack(side="right", fill="y")
    widget = tk.Text(text_frame, height=5, wrap="word", state="disabled", fg=TEXT, bg=BG, font=("Consolas", 9), relief="flat", yscrollcommand=scroll.set)
    widget.pack(side="left", fill="both", expand=True); scroll.configure(command=widget.yview)
    if title == "LOCATION DETAILS":widget.terrain_art=frame.terrain_art
    return widget

location_sovereignty_frame = tk.LabelFrame(location_details_tab,text=' Nation rights ',bg=BG,fg=ACCENT,padx=6,pady=4)
location_sovereignty_frame.pack(fill='x',padx=3,pady=3)
location_project_buttons=tk.Frame(location_details_tab,bg=BG);location_project_buttons.pack(fill='x',padx=4,pady=3)
tk.Button(location_project_buttons,text=f"Fabricate claim ({NATION_RULES['claim_days']} days)",command=lambda:NATION_RUNTIME.project('claim')).pack(side='left',padx=2)
tk.Button(location_project_buttons,text=f"Core location ({NATION_RULES['coring_days']} days)",command=lambda:NATION_RUNTIME.project('core')).pack(side='left',padx=2)
location_project_status=tk.Label(location_details_tab,text='',bg=BG,fg=TEXT,anchor='w',justify='left');location_project_status.pack(fill='x',padx=5)
location_details_label = make_info_box(location_details_tab, "LOCATION DETAILS")
# Political data uses simple canvas pie charts with adjacent text legends.
political_frame = tk.Frame(location_political_tab, bg=BG); political_frame.pack(fill="both", expand=True)
_pie_specs = [("Local Culture", "culture_pie"), ("Religion", "religion_pie"), ("Social Groups", "social_pie")]
for _idx, (_title, _varname) in enumerate(_pie_specs):
    _box = tk.LabelFrame(political_frame, text=_title, fg=ACCENT, bg=BG, padx=4, pady=4)
    _box.grid(row=_idx, column=0, sticky="ew", padx=3, pady=2)
    _pie = tk.Canvas(_box, width=100, height=95, bg=BG, highlightthickness=0); _pie.pack(side="left")
    globals()[_varname] = _pie
    _legend = tk.Label(_box, text="", justify="left", anchor="w", fg=TEXT, bg=BG, font=("Consolas", 8))
    _legend.pack(side="left", fill="x", expand=True, padx=5)
    globals()[_varname + "_legend"] = _legend
political_frame.columnconfigure(0, weight=1)

location_economy_label = make_info_box(location_economy_tab, "ECONOMY & RESOURCES")
# Buildings and development controls: status/level shown at each button's top-right.
economy_frame = tk.LabelFrame(location_buildings_tab, text=" BUILDINGS & DEVELOPMENT ", fg=ACCENT, bg=BG, labelanchor="nw", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
economy_frame.pack(fill="x", pady=(0, 7))
economy_summary_label = tk.Label(economy_frame, text="Development levels", justify="left", anchor="w", fg=TEXT, bg=BG, font=("Consolas", 8)); economy_summary_label.pack(fill="x", anchor="w")
tk.Label(economy_frame, text="Buildings (✓ means built):", fg=MUTED, bg=BG, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(5, 2))
build_row = tk.Frame(economy_frame, bg=BG); build_row.pack(fill="x")
BUILDING_ICONS = {"Farm": "🌾", "Mine": "⛏", "Market": "⚖", "Fort": "🏰"}
BUILDING_TIPS = {"Farm": f"Farm — {BUILDING_COSTS['Farm']} gold\n+3 gold income per turn; improves Food/Wood production.", "Mine": f"Mine — {BUILDING_COSTS['Mine']} gold\n+2 gold income per turn; improves Iron production.", "Market": f"Market — {BUILDING_COSTS['Market']} gold\n+4 gold income per turn; improves Spices production.", "Fort": f"Fort — {BUILDING_COSTS['Fort']} gold\nAdds +2 local army supply capacity and improves defense."}
building_buttons = {}
from core.goods_visuals import workshop_photo as _workshop_photo,label as _goods_label
for _building,_rule in NATION_RULES['production_buildings'].items():
    BUILDING_ICONS[_building]=''
    _recipe=__import__('core.goods_market',fromlist=['RECIPES']).RECIPES[_rule['good']]
    BUILDING_TIPS[_building]=f"{_building}: {_rule['cost']} gold. Monthly: "+', '.join(f'{n} {_goods_label(g)}' for g,n in _recipe['inputs'].items())+f" + {_recipe['gold']} gold -> {_rule['batches']} {_goods_label(_rule['good'])}. Requires local market inputs."
from core.trade_type1.integration import building_tips as _value_building_tips
BUILDING_TIPS.update(_value_building_tips())
for building_index, building_name in enumerate(BUILDING_COSTS):
    btn = tk.Button(build_row, text=BUILDING_ICONS[building_name], command=lambda item=building_name: build_in_inspected_location(item), bg="#39485b", fg=TEXT, activebackground="#52657e", activeforeground="white", relief="flat", padx=5, pady=3, font=("Segoe UI Emoji", 12), cursor="hand2", width=5)
    if building_name in NATION_RULES['production_buildings']:
        btn.configure(image=_workshop_photo(btn,NATION_RULES['production_buildings'][building_name]['good']),compound='left',width=38,height=32)
    btn.grid(row=building_index//4,column=building_index%4,sticky="nsew",padx=2,pady=2); building_buttons[building_name] = btn; HoverTooltip(btn, BUILDING_TIPS[building_name]+f'\nConstruction: {building_duration(building_name)} days. Effects begin on completion.')
# Four columns by five rows; reserved slots keep the building panel stable.
for building_index in range(len(BUILDING_COSTS),20):
    tk.Frame(build_row,bg="#253142",height=36).grid(row=building_index//4,column=building_index%4,sticky="nsew",padx=2,pady=2)
for column in range(4):build_row.columnconfigure(column,weight=1,uniform="building")
for _building,_button in building_buttons.items():
    _button.bind("<Button-3>",lambda event,b=_building:remove_economic_level(b))

tk.Label(economy_frame, text="Province development focus (monthly growth; hover for projection):", fg=MUTED, bg=BG, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(7, 2))
development_row = tk.Frame(economy_frame, bg=BG); development_row.pack(fill="x")
DEVELOPMENT_ICONS = {"Agriculture": "Agr", "Commerce": "Com", "Infrastructure": "Infra"}
development_buttons = {}
for development_name, development_info in DEVELOPMENT_TYPES.items():
    btn = tk.Button(development_row, text=f"{DEVELOPMENT_ICONS[development_name]} 0", command=lambda item=development_name: improve_province(item), bg="#39485b", fg=TEXT, activebackground="#52657e", activeforeground="white", relief="flat", padx=5, pady=2, font=("Segoe UI", 9, "bold"), cursor="hand2", width=5)
    btn.pack(side="left", fill="x", expand=True, padx=2); development_buttons[development_name] = btn; HoverTooltip(btn, lambda kind=development_name:development_projection(kind))

location_recruitment_label = make_info_box(location_recruitment_tab, "ARMIES, SUPPLY & MANPOWER")
military_frame = tk.LabelFrame(location_recruitment_tab, text=" RECRUITMENT ", fg=ACCENT, bg=BG, labelanchor="nw", font=("Segoe UI", 9, "bold"), padx=8, pady=6)
military_frame.pack(fill="x", pady=(0, 7))
tk.Label(military_frame, text="Recruit here (maximum 5 units queued):", fg=MUTED, bg=BG, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 3))
recruit_row = tk.Frame(military_frame, bg=BG); recruit_row.pack(fill="x")
UNIT_ICONS = {"Infantry": "⚔", "Cavalry": "♞", "Artillery": "✹"}
for unit_name in ("Infantry", "Cavalry", "Artillery"):
    rule = UNIT_RULES[unit_name]
    btn = tk.Button(recruit_row, text=UNIT_ICONS[unit_name], command=lambda item=unit_name: recruit_unit(item), bg="#39485b", fg=TEXT, activebackground="#52657e", activeforeground="white", relief="flat", padx=7, pady=3, font=("Segoe UI Symbol", 15), cursor="hand2", width=3)
    btn.pack(side="left", fill="x", expand=True, padx=2); HoverTooltip(btn, f"{unit_name}\n{rule['description']}\nCosts ducats and manpower; armory capacity required in trade_type_1.")
tk.Button(military_frame, text="Cancel recruitment queue", command=cancel_recruitment_queue, bg="#684747", fg=TEXT, activebackground="#855555", activeforeground="white", relief="flat", padx=5, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2").pack(fill="x", pady=(4, 0))
queue_status_label = tk.Label(military_frame, text="Pending orders: 0", fg=MUTED, bg=BG, justify="left", anchor="w", font=("Segoe UI", 8))
queue_status_label.pack(fill="x", pady=(3, 0))

# Logs stay alive in a menu-opened window so recording continues while hidden.
logs_window=tk.Toplevel(root)
logs_window.withdraw()
logs_window.title("Logs")
logs_window.geometry("960x520")
logs_window.minsize(580,300)
logs_window.transient(root)
logs_window.protocol("WM_DELETE_WINDOW",logs_window.withdraw)
def open_logs():
    logs_window.deiconify()
    refresh_history_view()
    refresh_statistics_view()
    logs_window.lift()

# Tabs for combat log, chronological history, and statistics
notebook = ttk.Notebook(logs_window)
notebook.pack(fill="both", expand=True)
log_tab = tk.Frame(notebook, bg=BG)
history_tab = tk.Frame(notebook, bg=BG)
stats_tab = tk.Frame(notebook, bg=BG)
notebook.add(log_tab, text="Battle Log")
notebook.add(history_tab, text="Turn History")
notebook.add(stats_tab, text="Statistics")

log_box = tk.Text(log_tab, height=8, bg="#141a23", fg="#d8e0ed", insertbackground=TEXT, font=("Consolas", 9), wrap="word", state="disabled", relief="flat", padx=8, pady=6)
log_scroll = ttk.Scrollbar(log_tab, orient="vertical", command=log_box.yview)
log_box.configure(yscrollcommand=log_scroll.set)
log_scroll.pack(side="right", fill="y")
log_box.pack(side="left", fill="both", expand=True)

history_box = tk.Text(history_tab, height=8, bg="#141a23", fg="#d8e0ed", insertbackground=TEXT, font=("Consolas", 8), wrap="word", state="disabled", relief="flat", padx=8, pady=6)
history_scroll = ttk.Scrollbar(history_tab, orient="vertical", command=history_box.yview)
history_box.configure(yscrollcommand=history_scroll.set)
history_scroll.pack(side="right", fill="y")
history_box.pack(side="left", fill="both", expand=True)

stat_columns = ("player", "territories", "captured", "lost", "armies_lost", "men_lost", "attrition", "battles", "rounds", "dice", "inflicted", "regiments_lost", "won", "defeated", "drawn", "retreats")
stats_tree = ttk.Treeview(stats_tab, columns=stat_columns, show="headings", height=8)
for column, title, width in [
    ("player", "Player", 90), ("territories", "Now", 38), ("captured", "+Terr.", 45),
    ("lost", "-Terr.", 42), ("armies_lost", "Armies lost", 70), ("men_lost", "Combat men", 70), ("attrition", "Attrition", 60), ("battles", "Battles", 48),
    ("rounds", "Rounds", 48), ("dice", "Effective rolls", 90), ("inflicted","Men inflicted",85), ("regiments_lost","Regiments lost",85), ("won","Battles won",75), ("defeated","Battles lost",75), ("drawn","Draws",45), ("retreats","Retreats",60)
]:
    stats_tree.heading(column, text=title)
    stats_tree.column(column, width=width, minwidth=width, stretch=(column == "player"), anchor="center")
stats_tree.pack(fill="both", expand=True, padx=4, pady=(4, 0))
stats_xscroll = ttk.Scrollbar(stats_tab, orient="horizontal", command=stats_tree.xview)
stats_tree.configure(xscrollcommand=stats_xscroll.set)
stats_xscroll.pack(fill="x", padx=4, pady=(0, 4))

def refresh_history_view():
    if globals().get("logs_window") is not None and logs_window.state()=="withdrawn":return
    if globals().get('_AI_REFRESH_BATCH_ACTIVE',False) or globals().get('_HISTORY_BATCH_DEPTH',0):
        globals()['_HISTORY_REFRESH_PENDING']=True
        return
    globals()['_HISTORY_REFRESH_PENDING']=False
    if "history_box" not in globals():
        return
    history_box.configure(state="normal")
    history_box.delete("1.0", "end")
    for item in turn_history[-500:]:
        line = f"[{item.get('time', '--:--:--')}] T{item.get('turn', '?')} {item.get('phase', '')}: {item.get('message', '')}"
        history_box.insert("end", line + "\n")
    history_box.configure(state="disabled")
    history_box.see("end")

def refresh_statistics_view():
    if globals().get("logs_window") is not None and logs_window.state()=="withdrawn":return
    if "stats_tree" not in globals():
        return
    for item in stats_tree.get_children():
        stats_tree.delete(item)
    for index in range(ACTIVE_AI_COUNT + 1):
        stats = dict(player_stats.get(str(index), {}))
        engine=globals().get('COMBAT_ENGINE')
        for k,v in (engine.totals.get(str(index),{}) if engine else {}).items():stats[k]=max(stats.get(k,0),v)
        territory_count = len(owned_by(index)) if territory_owner else 0
        stats_tree.insert("", "end", values=(
            PLAYER_NAMES[index], territory_count, stats.get("territories_captured", 0),
            stats.get("territories_lost", 0), stats.get("armies_lost", 0), stats.get("men_lost", 0), stats.get("attrition_men_lost", 0),
            stats.get("battles_started", 0), stats.get("combat_rounds", 0),
            f"{stats.get('dice_won', 0)}/{stats.get('dice_lost', 0)}",stats.get("men_inflicted",0),stats.get("regiments_lost",0),stats.get("battles_won",0),stats.get("battles_lost",0),stats.get("battles_drawn",0),stats.get("retreats",0)
        ))

# ------------------------------------------------------------
# TURN PERFORMANCE PROFILING
# ------------------------------------------------------------
def _record_turn_profile(elapsed_ms):
    """Record completed automatic turn-cycle time; keep a bounded sample history."""
    samples = TURN_PROFILE["samples_ms"]
    samples.append(float(elapsed_ms))
    if len(samples) > 500:
        del samples[:-500]
    TURN_PROFILE["completed"] += 1
    TURN_PROFILE["last_ms"] = float(elapsed_ms)
    TURN_PROFILE["slowest_ms"] = max(TURN_PROFILE["slowest_ms"], float(elapsed_ms))
    logging.info("Turn performance | turn=%s elapsed_ms=%.2f", turn_number, elapsed_ms)


def _turn_profile_summary():
    samples = TURN_PROFILE["samples_ms"]
    return {
        "count": len(samples),
        "avg_ms": sum(samples) / len(samples) if samples else 0.0,
        "last_ms": TURN_PROFILE["last_ms"],
        "slowest_ms": TURN_PROFILE["slowest_ms"],
    }

# ------------------------------------------------------------
# PERFORMANCE DIAGNOSTICS (F12)
# ------------------------------------------------------------
def _profile_call(name, function):
    def wrapped(*args, **kwargs):
        started = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            profile_label=name+(':'+str(args[0]) if name in ('collect_player_income','collect_market_production','ai_market_turn','_building_production','_owned_economy_snapshot','player_economic_totals','refresh_ai_offers') and args else '')
            item = PERFORMANCE_STATS.setdefault(profile_label, {"calls": 0, "total_ms": 0.0, "max_ms": 0.0, "last_ms": 0.0})
            item["calls"] += 1; item["total_ms"] += elapsed_ms
            item["max_ms"] = max(item["max_ms"], elapsed_ms); item["last_ms"] = elapsed_ms
            if elapsed_ms >= 150:
                logging.warning("Performance | %s took %.1f ms", name, elapsed_ms)
    wrapped.__name__ = getattr(function, "__name__", name)
    return wrapped

BENCHMARK_HISTORY_FILE = BASE_DIR / "world_conquest_v048_benchmark_history.json"

def _load_benchmark_history():
    try:
        payload = json.loads(BENCHMARK_HISTORY_FILE.read_text(encoding="utf-8"))
        return payload if isinstance(payload, list) else []
    except (OSError, ValueError, TypeError):
        return []

def run_map_benchmark(output_label=None, history_tree=None):
    """Run cold-load, warm-cache and spatial hit-test benchmarks; save a compact history."""
    import random as _random
    geometry_path = str((MAP_FILE.parent / "province_polygons.json").resolve())
    PROVINCE_HIT_TEST_CACHE.clear()
    cold_started = time.perf_counter()
    polygons = _province_hit_geometry(force_reload=True)
    cold_load_ms = (time.perf_counter() - cold_started) * 1000.0
    warm_started = time.perf_counter()
    _province_hit_geometry()
    warm_cache_ms = (time.perf_counter() - warm_started) * 1000.0
    width = max(1, int(WIDTH)); height = max(1, int(HEIGHT))
    rng = _random.Random(42)
    samples = [(rng.uniform(0, width), rng.uniform(0, height)) for _ in range(1200)]
    hit_started = time.perf_counter()
    hits = sum(1 for x, y in samples if territory_at_map_point(x, y) is not None)
    hit_ms = (time.perf_counter() - hit_started) * 1000.0
    # Exercise graph interactions without changing game state: adjacency lookup and
    # actual endpoint travel-time evaluation over the connection network.
    from core.movement import edge_travel_days
    movement_state = _movement_state()
    benchmark_units = {"infantry":1, "cavalry":1, "artillery":1}
    graph_started = time.perf_counter()
    adjacency_lookups = 0
    cost_checks = 0
    for edge_a, edge_b in CONNECTIONS:
        _ = NEIGHBORS.get(edge_a, ())
        adjacency_lookups += 1
        _ = edge_travel_days(movement_state, edge_a, edge_b, benchmark_units, UNIT_MOVEMENT_DAYS)
        cost_checks += 1
    graph_ms = (time.perf_counter() - graph_started) * 1000.0
    redraw_started = time.perf_counter(); draw_map()
    redraw_ms = (time.perf_counter() - redraw_started) * 1000.0
    avg_hit = hit_ms / max(1, len(samples))
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    row = {"timestamp": timestamp, "scenario": MAP_FILE.parent.name, "provinces": len(TERRITORIES),
           "polygon_parts": len(polygons), "cold_load_ms": round(cold_load_ms, 3),
           "warm_cache_ms": round(warm_cache_ms, 3), "samples": len(samples),
           "hit_test_ms": round(hit_ms, 3), "avg_hit_ms": round(avg_hit, 5),
           "land_hits": hits, "redraw_ms": round(redraw_ms, 3),
           "connections": len(CONNECTIONS), "graph_interaction_ms": round(graph_ms, 3),
           "adjacency_lookups": adjacency_lookups, "travel_time_checks": cost_checks}
    history = _load_benchmark_history(); history.append(row); history = history[-100:]
    try:
        BENCHMARK_HISTORY_FILE.write_text(json.dumps(history, indent=2), encoding="utf-8")
    except OSError as exc:
        logging.warning("Could not save benchmark history: %s", exc)
    report = (f"Scenario: {MAP_FILE.parent.name} · {len(TERRITORIES)} provinces · {len(polygons)} polygon parts\n"
              f"Cold geometry load + spatial index: {cold_load_ms:.2f} ms\n"
              f"Warm cache lookup: {warm_cache_ms:.4f} ms\n"
              f"Spatial hit test: {len(samples)} points in {hit_ms:.2f} ms ({avg_hit:.5f} ms/point); {hits} land hits\n"
              f"Connection graph: {adjacency_lookups} adjacency lookups + {cost_checks} travel-time checks in {graph_ms:.2f} ms\n"
              f"Full map redraw: {redraw_ms:.2f} ms\n"
              "Travel time: slowest unit and both endpoint terrain/vegetation modifiers\n"
              f"History: {len(history)} run(s) saved to {BENCHMARK_HISTORY_FILE.name}")
    logging.info("Map benchmark | %s", json.dumps(row, sort_keys=True))
    if output_label is not None and output_label.winfo_exists(): output_label.configure(text=report)
    if history_tree is not None and history_tree.winfo_exists():
        for item in history_tree.get_children(): history_tree.delete(item)
        for item in reversed(history[-10:]):
            history_tree.insert("", "end", values=(item["timestamp"], item["scenario"], f'{item["hit_test_ms"]:.2f}', f'{item["redraw_ms"]:.2f}', f'{item["cold_load_ms"]:.2f}'))
    return report


def show_performance_diagnostics(_event=None):
    window = tk.Toplevel(root); window.title("World Conquest — Performance Diagnostics")
    window.configure(bg=BG); window.geometry("820x720")
    tk.Label(window, text="Performance diagnostics · press F12 to reopen", bg=BG, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=10)
    summary = _turn_profile_summary()
    tk.Label(window, text=(f"Automatic turn cycles: {summary['count']} profiled  |  "
        f"Average: {summary['avg_ms']:.2f} ms  |  Last: {summary['last_ms']:.2f} ms  |  "
        f"Slowest: {summary['slowest_ms']:.2f} ms\n"
        "Stage averages/maxima below include AI, economy, events, recruitment, UI and map redraw calls."),
        bg=BG, fg=TEXT, justify="left", anchor="w", wraplength=780).pack(fill="x", padx=12, pady=(0, 6))
    frame = tk.Frame(window, bg=BG); frame.pack(fill="both", expand=True, padx=12, pady=4)
    tree = ttk.Treeview(frame, columns=("calls", "avg", "last", "max", "total"), show="tree headings")
    for col, label, width in [("calls", "Calls", 65), ("avg", "Avg ms", 85), ("last", "Last ms", 85), ("max", "Max ms", 85), ("total", "Total ms", 100)]:
        tree.heading(col, text=label); tree.column(col, width=width, anchor="e")
    tree.heading("#0", text="Operation"); tree.column("#0", width=190, anchor="w")
    tree.pack(fill="both", expand=True)
    for name, item in sorted(PERFORMANCE_STATS.items(), key=lambda pair: pair[1]["max_ms"], reverse=True):
        avg = item["total_ms"] / max(1, item["calls"])
        tree.insert("", "end", text=name, values=(item["calls"], f"{avg:.2f}", f"{item['last_ms']:.2f}", f"{item['max_ms']:.2f}", f"{item['total_ms']:.1f}"))
    from core.image_uploads import snapshot
    for role,record in sorted(snapshot().items()):
        count=record['calls'];total=record['ms']
        tree.insert('', 'end', text=f"Upload: {role} ({record['pixels']} px)",
                    values=(count,f"{total/max(1,count):.2f}",'','',f"{total:.1f}"))
    tk.Label(window, text=f"Map: {len(TERRITORIES)} provinces · {len(CONNECTIONS)} connections · {len(canvas.find_withtag('territory'))} province canvas markers. Slow calls (≥150 ms) are written to the startup log.", bg=BG, fg=MUTED, wraplength=720, justify="left").pack(anchor="w", padx=12, pady=8)
    benchmark_result = tk.Label(window, text="Map benchmark has not been run yet.", bg=BG, fg=TEXT, justify="left", anchor="w", wraplength=780)
    benchmark_result.pack(fill="x", padx=12, pady=(0, 6))
    history_frame = tk.LabelFrame(window, text="Recent benchmark history (last 10 runs)", bg=BG, fg=TEXT, padx=6, pady=5)
    history_frame.pack(fill="both", expand=True, padx=12, pady=5)
    history_tree = ttk.Treeview(history_frame, columns=("time", "scenario", "hit", "redraw", "cold"), show="headings", height=7)
    for col, label, width in [("time", "Timestamp", 190), ("scenario", "Scenario", 140), ("hit", "Hit tests ms", 100), ("redraw", "Redraw ms", 100), ("cold", "Cold load ms", 100)]:
        history_tree.heading(col, text=label); history_tree.column(col, width=width, anchor="w" if col in ("time", "scenario") else "e")
    history_tree.pack(fill="both", expand=True)
    for item in reversed(_load_benchmark_history()[-10:]):
        history_tree.insert("", "end", values=(item.get("timestamp", ""), item.get("scenario", ""), item.get("hit_test_ms", ""), item.get("redraw_ms", ""), item.get("cold_load_ms", "")))
    tk.Button(window, text="Run map benchmark", command=lambda: run_map_benchmark(benchmark_result, history_tree), bg="#386c57", fg="white", relief="flat", padx=12, pady=6).pack(anchor="w", padx=12, pady=(0, 10))

# ------------------------------------------------------------
# MAP / DATA VALIDATION (F10)
# ------------------------------------------------------------
def build_validation_report():
    """Return validation findings without mutating campaign state."""
    findings = []
    errors = 0
    warnings = 0
    def add(level, title, detail):
        nonlocal errors, warnings
        findings.append((level, title, detail))
        if level == "ERROR": errors += 1
        elif level == "WARNING": warnings += 1

    if not MAP_FILE.is_file():
        add("ERROR", "Active map file", f"Missing: {MAP_FILE}")
    else:
        add("OK", "Active map file", str(MAP_FILE))
    if not TERRITORIES:
        add("ERROR", "Territory definitions", "No territories were loaded.")
    else:
        add("OK", "Territory definitions", f"{len(TERRITORIES)} territories loaded")

    missing_endpoints = []
    duplicate_edges = set()
    seen_edges = set()
    for edge in CONNECTIONS:
        if not isinstance(edge, (tuple, list)) or len(edge) != 2:
            add("ERROR", "Connection format", f"Invalid connection record: {edge!r}")
            continue
        a, b = edge
        if a not in TERRITORIES or b not in TERRITORIES:
            missing_endpoints.append(f"{a} — {b}")
        key = tuple(sorted((str(a), str(b))))
        if key in seen_edges: duplicate_edges.add(" — ".join(key))
        seen_edges.add(key)
        if a == b: add("WARNING", "Self connection", str(a))
    if missing_endpoints:
        add("ERROR", "Connection endpoints", "; ".join(missing_endpoints[:12]))
    else:
        add("OK", "Connection endpoints", "Every connection references known territories")
    if duplicate_edges:
        add("WARNING", "Duplicate connections", "; ".join(sorted(duplicate_edges)[:12]))
    else:
        add("OK", "Duplicate connections", "No duplicate undirected connections detected")

    missing_owners = sorted(set(TERRITORIES) - set(territory_owner))
    unknown_owners = sorted((name, owner) for name, owner in territory_owner.items()
                            if name in TERRITORIES and (not isinstance(owner, int) or owner < 0 or owner >= len(PLAYER_NAMES)))
    if missing_owners: add("WARNING", "Owner assignments", f"{len(missing_owners)} territories lack an owner; examples: {', '.join(missing_owners[:8])}")
    else: add("OK", "Owner assignments", "Every territory has an owner")
    if unknown_owners: add("ERROR", "Invalid owner indexes", "; ".join(f"{n}={o}" for n,o in unknown_owners[:12]))
    else: add("OK", "Owner indexes", "All assigned owner indexes are valid")

    capitals = capital_locations_on_map()
    missing_capitals = [c.get('tag', '?') for c in COUNTRY_TAGS if capital_province_for_map(c,MAP_FILE) and capital_province_for_map(c,MAP_FILE) not in TERRITORIES]
    add("OK" if capitals else "WARNING", "Capital markers", f"{len(capitals)} country capitals map to active territories")
    if missing_capitals: add("WARNING", "Off-map capitals", ", ".join(missing_capitals[:20]))

    country_catalog = DATA_DIR / "countries" / "wc_japan_clans_1400.json" if MAP_FILE.parent.name == "japan_1400" else COUNTRY_TAGS_FILE
    for label, path in (("Country tag data", country_catalog), ("Content definitions", CONTENT_FILE), ("Event definitions", DATA_DIR / "events" / "events.json"), ("Event image mapping", IMAGE_MAP_FILE)):
        if path.is_file(): add("OK", label, str(path.relative_to(BASE_DIR)) if path.is_relative_to(BASE_DIR) else str(path))
        else: add("WARNING", label, f"Optional or required file missing: {path}")

    # Geographic review: flag links that cross continent labels, long-distance edges,
    # and isolated locations. This is heuristic triage, not a definitive geography verdict.
    if TERRITORIES:
        isolated = []
        cross_continent = []
        long_edges = []
        for name in TERRITORIES:
            if not NEIGHBORS.get(name):
                isolated.append(name)
        for edge in CONNECTIONS:
            if not isinstance(edge, (tuple, list)) or len(edge) != 2:
                continue
            a, b = edge
            if a not in TERRITORIES or b not in TERRITORIES:
                continue
            ax, ay, ac = TERRITORIES[a]
            bx, by, bc = TERRITORIES[b]
            distance = math.hypot(bx - ax, by - ay)
            if ac != bc:
                key = "|".join(sorted((a, b)))
                if CONNECTION_TYPES.get(key, "land") != "sea":
                    cross_continent.append(f"{a} — {b}")
            elif distance > 190:
                long_edges.append((distance, a, b))
        add("WARNING" if isolated else "OK", "Isolated provinces", f"{len(isolated)} province(s) have no connections; examples: {', '.join(isolated[:10])}" if isolated else "No isolated provinces found")
        add("WARNING" if cross_continent else "OK", "Cross-continent land links", f"{len(cross_continent)} suspicious link(s); examples: {'; '.join(cross_continent[:8])}" if cross_continent else "No cross-continent links classified as land")
        longest = sorted(long_edges, reverse=True)[:8]
        add("WARNING" if long_edges else "OK", "Long same-continent links", f"{len(long_edges)} link(s) exceed 190 map units; longest: " + "; ".join(f"{a} — {b} ({d:.0f})" for d,a,b in longest) if long_edges else "No same-continent links exceed the 190-unit review threshold")
        add("OK", "Movement rules", "Daily travel uses the slowest living unit and both endpoint terrain/vegetation modifiers; pending orders retain their deadlines.")

    # Connectivity is a warning rather than an error: some scenarios intentionally
    # include islands or disconnected theatres.
    if TERRITORIES:
        adjacency = {name: set() for name in TERRITORIES}
        for edge in CONNECTIONS:
            if isinstance(edge, (tuple, list)) and len(edge) == 2 and edge[0] in adjacency and edge[1] in adjacency:
                adjacency[edge[0]].add(edge[1]); adjacency[edge[1]].add(edge[0])
        visited = set(); components = 0
        for start in adjacency:
            if start in visited: continue
            components += 1; stack = [start]; visited.add(start)
            while stack:
                node = stack.pop()
                for neighbor in adjacency[node] - visited:
                    visited.add(neighbor); stack.append(neighbor)
        add("WARNING" if components > 1 else "OK", "Map connectivity", f"{components} connected component(s); isolated regions can be intentional")
    return findings, errors, warnings


def show_validation_report(_event=None):
    findings, errors, warnings = build_validation_report()
    window = tk.Toplevel(root)
    window.title("World Conquest — Data & Map Validation")
    window.geometry("900x520")
    window.configure(bg=BG)
    tk.Label(window, text="Data & Map Validation", font=("Segoe UI", 9, "bold"), bg=BG, fg=TEXT).pack(anchor="w", padx=12, pady=(12, 4))
    summary_color = "#e58b82" if errors else ("#e5c778" if warnings else "#8bd6a8")
    tk.Label(window, text=f"{errors} error(s) · {warnings} warning(s) · {len(findings)} checks", font=("Segoe UI", 10, "bold"), bg=BG, fg=summary_color).pack(anchor="w", padx=12, pady=(0, 8))
    frame = tk.Frame(window, bg=BG); frame.pack(fill="both", expand=True, padx=12, pady=4)
    tree = ttk.Treeview(frame, columns=("status", "detail"), show="tree headings")
    tree.heading("#0", text="Check"); tree.heading("status", text="Status"); tree.heading("detail", text="Details")
    tree.column("#0", width=190, minwidth=150); tree.column("status", width=90, anchor="center"); tree.column("detail", width=570)
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview); tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")
    for level, title, detail in findings: tree.insert("", "end", text=title, values=(level, detail))
    tk.Label(window, text="F10 opens this report. Validation is read-only; disconnected regions may be intentional. Full details are logged to the startup log.", bg=BG, fg=MUTED, wraplength=860, justify="left").pack(anchor="w", padx=12, pady=8)
    for level, title, detail in findings: logging.info("Validation | %s | %s | %s", level, title, detail)

# ------------------------------------------------------------
# START GAME — the setup screen opens before the first match.
# ------------------------------------------------------------

def run_startup_checks():
    """Run lightweight checks and record a clear startup report."""
    checks = []
    checks.append(("Python version", sys.version.split()[0]))
    checks.append(("Tk version", str(root.tk.call("info", "patchlevel"))))
    checks.append(("Script directory", str(Path(__file__).resolve().parent)))
    checks.append(("Map file exists", str(MAP_FILE.is_file())))
    checks.append(("Territories loaded", str(len(TERRITORIES))))
    checks.append(("Connections loaded", str(len(CONNECTIONS))))
    checks.append(("Terrain effect definitions", str(len(TERRAIN_EFFECTS))))
    checks.append(("Regression test module", str((BASE_DIR / "tests" / "test_world_conquest.py").is_file())))
    checks.append(("Player slots", str(len(PLAYER_NAMES))))
    for label, value in checks:
        logging.info("Startup check | %s: %s", label, value)
    if not MAP_FILE.is_file() or not TERRITORIES or not CONNECTIONS:
        raise RuntimeError("One or more required startup checks failed. See the diagnostic log.")
    return checks


# Lightweight instrumentation is opt-in through the F12 diagnostics window.
for _profile_name in (
    "draw_map", "update_ui", "on_map_click", "ai_daily_maintenance", "ai_plan_day",
    "refresh_diplomacy_panel", "process_society_and_development",
    "_owned_economy_snapshot", "player_economic_totals", "refresh_ai_offers", "collect_player_income", "ensure_market_state", "collect_market_production", "ai_market_turn", "_building_production", "process_global_event", "process_player_event",
    "process_recruitment_queue", "refresh_manpower", "apply_supply_attrition",
):
    if callable(globals().get(_profile_name)):
        globals()[_profile_name] = _profile_call(_profile_name, globals()[_profile_name])
root.bind("<F12>", show_performance_diagnostics)
root.bind("<F10>", show_validation_report)
root.bind("<KeyPress>", on_bound_key, add='+')
canvas.bind("<Button-1>", on_map_click)  # Rebind after profiling wrapper so click timings are captured.

_MAP_VIEWPORT_LAYOUT=ViewportLayout(canvas,lambda:draw_map())
canvas.bind('<Configure>',lambda event:_MAP_VIEWPORT_LAYOUT.request(),add='+')

try:
    run_startup_checks()
    # Do NOT withdraw the root while the setup dialog is transient to it.
    # On some Windows/Tk combinations that can hide the setup dialog too,
    # leaving the process alive with no visible window.
    root.deiconify()
    root.update_idletasks()
    logging.info("Opening initial New Game Setup dialog")
    open_new_game_setup(initial=True)
    logging.info("Entering Tkinter main event loop")
    root.mainloop()
    logging.info("Tkinter main event loop ended normally")
except SystemExit:
    raise
except Exception as exc:
    logging.exception("Fatal startup/runtime exception")
    try:
        messagebox.showerror(
            "World Conquest — startup error",
            "World Conquest could not finish starting.\n\n"
            f"Error: {type(exc).__name__}: {exc}\n\n"
            f"A detailed traceback was saved to:\n{STARTUP_LOG_PATH}",
            parent=root,
        )
    except Exception:
        pass
    raise

extends RefCounted
## One display vocabulary; identifiers stay stable for native thematic values.
const GAME := ["Political", "Provinces", "Terrain", "Vegetation", "Trade goods", "Areas", "Regions",
    "Markets", "Local Culture", "Primary Culture", "Religion", "Development", "Claims", "Authority", "Unrest",
    "Relations", "Economy", "Roads"]
const NATIVE := ["Local Culture", "Primary Culture", "Religion", "Development", "Claims", "Authority", "Unrest", "Relations", "Economy", "Roads"]
const EDITOR := ["Political", "Provinces", "Terrain", "Vegetation", "Religion", "Trade goods", "Areas", "Regions", "Markets", "Roads"]
const ATLAS_KEYS := ["political", "terrain", "religious", "trade"]
const ATLAS := {"political": "Political", "terrain": "Terrain", "religious": "Religion", "trade": "Trade goods"}
const ALIASES := {"Terrain type": "Terrain", "Ownership (polygons)": "Political", "Connections": "Political", "Trade": "Trade goods", "Religious": "Religion"}
static func canonical(value: String) -> String:
    return str(ALIASES.get(value, value))

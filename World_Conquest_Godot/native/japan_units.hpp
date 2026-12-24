#pragma once
#include <array>
#include <string_view>

// Japan 1400. Final base prices in the value economy, before national modifiers.
// Roles drive placement, flank reach, siege eligibility and the AI roster.
// Prerequisites are conjunctive. The research tree enforces the actual dates.
namespace wc::japan_units {
struct Entry {
    const char *id, *name, *code, *group;
    int gold, days, travel;
    double fire, shock, upkeep, daily;
    const char *primary, *secondary;
    bool foreign, firearm;
    const char *site, *second_site;
    constexpr bool mounted() const { return std::string_view(group)=="cavalry"; }
    constexpr bool battery() const { return std::string_view(group)=="artillery"; }
    constexpr bool dutch() const { return std::string_view(id)=="dutch_musketeers"; }
};
inline constexpr std::array<Entry,21> all{{
    {"infantry", "Ashigaru", "ASH", "infantry", 14, 10, 10, 0.78, 1.16, 1, 0.1, "", "", false, false, "Barracks", ""},
    {"militia", "Peasant Levy", "LEV", "infantry", 7, 5, 12, 0.3, 0.65, 0.5, 0.08, "", "", false, false, "", ""},
    {"light_infantry", "Light Ashigaru", "LGT", "infantry", 12, 15, 8, 0.65, 0.95, 0.9, 0.09, "JP_MIL_01", "", false, false, "Training Ground", ""},
    {"spearmen", "Yari Ashigaru", "YAR", "infantry", 18, 20, 10, 0.45, 1.45, 1.3, 0.11, "JP_MIL_01", "", false, false, "Yari School", ""},
    {"pikemen", "Long Yari", "PIK", "infantry", 22, 30, 11, 0.35, 1.65, 1.6, 0.12, "JP_MIL_04", "", false, false, "Yari School", ""},
    {"heavy_infantry", "Armored Retainers", "ARM", "infantry", 32, 50, 12, 0.55, 1.85, 2.4, 0.15, "JP_IND_04", "", false, false, "Armory", ""},
    {"elite_infantry", "Samurai", "SAM", "infantry", 45, 75, 10, 0.9, 2.1, 3.5, 0.16, "JP_MIL_03", "", false, false, "Military Academy", ""},
    {"archers", "Yumi Ashigaru", "YUM", "ranged", 16, 30, 10, 1.15, 0.45, 1.2, 0.11, "", "", false, false, "Archery School", ""},
    {"crossbowmen", "Crossbow Corps", "XBW", "ranged", 23, 25, 11, 1.35, 0.4, 1.8, 0.12, "JP_IND_03", "JP_ECO_03", true, false, "Archery School", ""},
    {"matchlock", "Teppō Ashigaru", "TEP", "ranged", 30, 45, 10, 1.52, 0.82, 2, 0.15, "JP_MIL_07", "", false, true, "Gunsmith", ""},
    {"musketeers", "Nanban Musketeers", "MUS", "ranged", 42, 60, 11, 1.95, 0.65, 3.1, 0.17, "JP_MIL_07", "JP_IND_08", true, true, "Gunsmith", ""},
    {"pike_and_shot", "Pike and Shot", "P&S", "ranged", 48, 75, 11, 1.65, 1.6, 3.6, 0.18, "JP_MIL_08", "JP_ECO_07", true, true, "Gunsmith", "Yari School"},
    {"cavalry", "Mounted Retainers", "CAV", "cavalry", 30, 60, 5, 0.42, 1.65, 3, 0.2, "", "", false, false, "Stable", ""},
    {"light_cavalry", "Light Riders", "LCR", "cavalry", 24, 40, 4, 0.5, 1.25, 2.3, 0.18, "JP_MIL_02", "", false, false, "Stable", ""},
    {"horse_archers", "Mounted Archers", "HBA", "cavalry", 35, 75, 5, 1.25, 1.1, 3.4, 0.21, "JP_MIL_03", "JP_ECO_03", true, false, "Stable", "Archery School"},
    {"heavy_cavalry", "Mounted Samurai", "HCV", "cavalry", 55, 100, 7, 0.25, 2.35, 5.2, 0.26, "JP_MIL_04", "JP_IND_04", false, false, "Stable", "Armory"},
    {"mounted_gunners", "Mounted Teppō", "MTP", "cavalry", 48, 80, 6, 1.45, 1.05, 4.6, 0.24, "JP_MIL_07", "JP_MIL_06", false, true, "Stable", "Gunsmith"},
    {"artillery", "Artillery", "ART", "artillery", 43, 120, 15, 1.55, 0.35, 6, 0.3, "JP_IND_06", "", false, false, "Cannon Foundry", ""},
    {"field_artillery", "Light Field Artillery", "FLD", "artillery", 60, 100, 12, 2, 0.25, 7.5, 0.32, "JP_IND_06", "JP_MIL_07", false, false, "Cannon Foundry", ""},
    {"siege_artillery", "Heavy Siege Artillery", "SIE", "artillery", 90, 180, 22, 3, 0.1, 11, 0.48, "JP_IND_08", "JP_ECO_07", true, false, "Cannon Foundry", "Armory"},
    {"dutch_musketeers", "Dutch Musketeers", "DUT", "ranged", 72, 90, 11, 2.40, 0.85, 5.2, 0.25, "", "", true, true, "Artificial Island", ""},
}};

inline int capacity(std::string_view type) {
    if(type=="Barracks")return 200;
    if(type=="Training Ground")return 300;
    if(type=="Stable")return 100;
    if(type=="Archery School")return 100;
    if(type=="Yari School")return 200;
    if(type=="Armory")return 300;
    if(type=="Fort")return 400;
    if(type=="Military Academy")return 400;
    if(type=="Gunsmith")return 200;
    if(type=="Cannon Foundry")return 100;
    return 0;
}
static_assert(std::string_view(all[0].id)=="infantry" && std::string_view(all[12].id)=="cavalry" && std::string_view(all[17].id)=="artillery");
inline const Entry* find(std::string_view id) {
    // The three legacy IDs are also used by every non-Japan campaign.
    if(id=="infantry")return &all[0];
    if(id=="cavalry")return &all[12];
    if(id=="artillery")return &all[17];
    for(const auto& item:all)if(item.id==id)return &item;
    return nullptr;
}
inline bool standard(std::string_view id) { return id=="infantry" || id=="cavalry" || id=="artillery"; }
inline bool mounted(std::string_view id) { const auto* u=find(id);return u && u->mounted(); }
inline bool battery(std::string_view id) { const auto* u=find(id);return u && u->battery(); }
inline bool firearm(std::string_view id) { const auto* u=find(id);return u && u->firearm; }

inline const char* requirement_name(std::string_view id) {
    if(id=="JP_MIL_01")return "Organized Military Musters";
    if(id=="JP_MIL_04")return "Organized Spear Formations";
    if(id=="JP_IND_04")return "Refined Smelting Practices";
    if(id=="JP_MIL_03")return "Infantry Drill";
    if(id=="JP_IND_03")return "Specialized Craft Workshops";
    if(id=="JP_ECO_03")return "Regional Merchant Agreements";
    if(id=="JP_MIL_07")return "Matchlock Adoption";
    if(id=="JP_IND_08")return "Large Artisan Production Districts";
    if(id=="JP_MIL_08")return "Coordinated Combined-Arms Formations";
    if(id=="JP_ECO_07")return "Open Market Charters";
    if(id=="JP_MIL_02")return "Organized Field Provisioning";
    if(id=="JP_MIL_06")return "Provincial Army Organization";
    if(id=="JP_IND_06")return "Coordinated Ironworking Centers";
    return "";
}
} // namespace wc::japan_units

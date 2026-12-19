#pragma once
#include "ming.hpp"
#include <string_view>

// Use campaign metadata, never a country tag prefix. Old maps have no
// frontier pack and retain their original court and household rules.
namespace wc::frontier {
using json = nlohmann::json;
inline bool member(const json& row) {
    auto it = row.find("region_pack");
    return it != row.end() && *it == "frontier";
}
inline bool realm(const json& world, const std::string& tag) {
    const auto countries = world.find("countries");
    return countries != world.end() && countries->contains(tag) && member(countries->at(tag));
}
inline bool external(const json& row) {
    auto it = row.find("region_pack");
    return it != row.end() && (*it == "ming" || *it == "frontier");
}
inline bool external_realm(const json& world, const std::string& tag) {
    const auto countries = world.find("countries");
    return countries != world.end() && countries->contains(tag) && external(countries->at(tag));
}

// Fictional household and service names. Starting rulers and dynasties are
// read from the chart. These pools only supply generated people.
struct Names {
    const char* houses[8];
    const char* men[8];
    const char* women[8];
};
inline const Names& names(const json& country) {
    static constexpr Names formosa{
        {"Panay","Vulas","Rukai","Kavulungan","Taljalj","Masalu","Luma","Taki"},
        {"Tali","Batu","Yumin","Lawi","Mayaw","Siku","Kawas","Vuvu"},
        {"Aki","Panay","Tali","Lisin","Iban","Bunay","Lawa","Icyang"}};
    static constexpr Names steppe{
        {"Khereid","Borjigin","Jalayir","Merkit","Onggirat","Naiman","Barlas","Manghud"},
        {"Batu","Arslan","Temur","Toghon","Altan","Yesun","Bayan","Chuluun"},
        {"Altani","Oyun","Saran","Bolor","Gerel","Odun","Saruul","Tsetseg"}};
    static constexpr Names amur{
        {"Giya","Nara","Guwalgiya","Ula","Hada","Donggo","Yehe","Suksuhu"},
        {"Bayan","Fiyanggu","Dudu","Mengu","Buka","Manggai","Dorgi","Yongson"},
        {"Sahali","Sula","Esen","Ula","Sarin","Nara","Olin","Mudan"}};
    // House labels for dispersed northern communities refer to local terrain.
    static constexpr Names northern{
        {"Willow","Frost","Otter","Larch","Birch","Sable","River","Falcon"},
        {"Tym","Kulin","Silen","Okin","Neri","Anan","Tyn","Oron"},
        {"Ela","Yana","Sima","Nara","Aina","Ala","Kali","Mira"}};
    static constexpr Names coast{
        {"Seal","Cape","Snow","Gull","Tundra","Walrus","Fox","Raven"},
        {"Teko","Ulen","Ryt","Tynan","Kelyu","Kau","Mako","Ergen"},
        {"Anka","Yana","Nunka","Tala","Kaya","Nika","Ena","Ulya"}};
    static constexpr Names viet{
        {"Le","Tran","Nguyen","Do","Pham","Ly","Ho","Dinh"},
        {"Quang","Minh","Huy","Duc","Thanh","Anh","Khanh","Long"},
        {"Mai","Lan","Linh","Hoa","Nga","Ngoc","Lien","Huong"}};
    static constexpr Names cham{
        {"Po","Sri","Vijaya","Simha","Jaya","Indra","Rudra","Bhadraka"},
        {"Varman","Deva","Raja","Sena","Rudra","Vira","Mani","Kumara"},
        {"Devi","Laksmi","Tara","Mala","Ratna","Sri","Padma","Sari"}};
    static constexpr Names khmer{
        {"Keo","Sok","Chan","Chey","Khem","Meas","Sao","Pich"},
        {"Sovan","Dara","Borey","Sokha","Vichea","Rith","Visal","Vannak"},
        {"Sophea","Bopha","Ratha","Malis","Tevy","Chenda","Kanya","Srey"}};
    static constexpr Names upland{
        {"Lo","Cam","Luong","Vi","Kpa","Siu","Ksor","Ro"},
        {"Ka","Yun","Kham","Thao","Noy","Lang","Lak","Dao"},
        {"Lai","Mo","Nang","Lom","Bua","Noi","Hla","Mai"}};
    static constexpr Names islands{
        {"Banaw","Lakan","Sikat","Pandan","Laya","Agos","Dagat","Balangay"},
        {"Balang","Dumak","Araw","Banug","Talang","Datu","Kidlat","Bani"},
        {"Tala","Luning","Bulan","Sinta","Mayumi","Hiraya","Amihan","Ligaya"}};
    const auto style = country.value("local_style", std::string{});
    const auto culture = country.value("primary_culture", std::string{});
    if (style=="formosa") return formosa;
    if (culture=="Khmer") return khmer;
    if (culture=="Jurchen") return amur;
    if (culture=="Tai" || culture=="Jarai") return upland;
    if (style=="steppe" || culture=="Baikal Mongol") return steppe;
    if (style=="amur" || style=="taiga") return northern;
    if (style=="arctic") return coast;
    if (style=="viet") return viet;
    if (style=="cham") return cham;
    return islands;
}
inline const char* family(const json& country, unsigned i) {
    return names(country).houses[i % 8];
}
inline const char* given(const json& country, unsigned i, bool female = false) {
    const auto& pool = names(country);
    return (female ? pool.women : pool.men)[i % 8];
}

// The shared roster keeps its original save IDs, costs and technology gates.
// Labels belong to the recruiting country, including a conquered district.
inline const char* unit_name(const json& country, std::string_view id, const char* base) {
    if (!member(country)) return base;
    const auto style=country.value("local_style",std::string{});
    const bool steppe=style=="steppe";
    const bool taiga=style=="taiga" || style=="arctic" || style=="amur";
    const bool coast=style=="isles" || style=="cham";
    if(style=="formosa"){
        if(id=="infantry")return "Village Guards";
        if(id=="archers")return "Hunting Archers";
        if(id=="elite_infantry")return "Veteran War Party";
    }
    if(id=="infantry")return steppe?"Camp Infantry":taiga?"Hunting Bands":coast?"Coastal Levies":"Foot Soldiers";
    if(id=="light_infantry")return taiga?"Forest Scouts":coast?"Landing Parties":"Skirmishers";
    if(id=="spearmen")return coast?"Shield and Spear":"Spearmen";
    if(id=="pikemen")return "Pike Guard";
    if(id=="elite_infantry")return steppe?"Khan's Guard":taiga?"Veteran Hunters":coast?"Harbor Guard":"Palace Guard";
    if(id=="archers")return steppe?"Composite Bowmen":taiga?"Forest Archers":"Foot Archers";
    if(id=="matchlock")return "Matchlock Company";
    if(id=="musketeers")return "Musketeers";
    if(id=="heavy_cavalry")return steppe?"Armored Lancers":"Heavy Cavalry";
    if(id=="horse_archers" && steppe)return "Steppe Horse Archers";
    if(id=="mounted_gunners")return "Mounted Gunners";
    return base;
}
} // namespace wc::frontier

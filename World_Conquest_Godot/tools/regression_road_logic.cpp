// Standalone C++20. Run in the Godot project directory, no DLL or player save.
#include "../native/simulation.hpp"
#include "../native/map_transport.hpp"
#include <cmath>
#include <fstream>
#include <iostream>

using json = nlohmann::json;
namespace roads = wc::japan_roads;
namespace army = wc::military_detail;
namespace {
int checks = 0, failures = 0;
void check(bool ok, const char* text) {
    ++checks;
    if (!ok) {
        ++failures;
        std::cerr << "FAIL " << text << '\n';
    }
}
bool close_to(double value, double expected) {return std::abs(value - expected) < 1e-8;}

json fixture() {
    json w = {{"id","japan_1400"},{"day",95}};
    w["countries"]["Clan"] = {{"capital","A"},{"treasury",3000.},
                              {"last_economy_report",{{"net",100.}}}};
    for (auto id : {"A","B","C","D"}) {
        w["provinces"][id] = {{"owner","Clan"},{"controller","Clan"},{"terrain","Hills"},
                              {"habitable",true},{"water",false},{"impassable",false},
                              {"rural",40},{"urban",0},{"development",{{"Infrastructure",6}}},
                              {"road_upgrade",2}};
    }
    auto& p = w["provinces"];
    p["A"]["travel_neighbors"] = {"B"};
    p["B"]["travel_neighbors"] = {"A","C"};
    p["C"]["travel_neighbors"] = {"B","D"};
    p["D"]["travel_neighbors"] = {"C"};
    return w;
}

json bonus(const json& w, bool reverse = false) {
    json config;
    auto& network = config["_trade_roads"];
    network["map_id"] = w.at("id");
    network["has_physical_roads"] = true;
    network["market_centres"] = {{"west","A"},{"east","C"}};
    network["routes"]["east|west"] = {{"available",true},{"total_length",40.},
        {"province_lengths",{{"A",10.},{"B",20.},{"C",10.}}}};
    if (reverse) return wc::trade_road_bonus(w,config,"east","west","C","A");
    return wc::trade_road_bonus(w,config,"west","east","A","C");
}

void road_actions() {
    auto w = fixture();
    auto& a = w["provinces"]["A"];
    auto& b = w["provinces"]["B"];
    a.erase("road_upgrade");
    b["owner"] = "Neutral";
    const auto treasury = [&](){return w.at("countries").at("Clan").at("treasury").get<double>();};
    const auto quote = [&](){return roads::quote(w,"Clan","A");};
    check(!roads::settled(b) && !roads::paved(b) && roads::level(b)==0 && close_to(roads::delivery(b),1.),
          "A populated neutral camp with an occupying controller and retained road data has no roads");
    check(!roads::connected(w,a) && !quote().at("can_upgrade").get<bool>(), "No upgrade at a wilderness boundary");
    const auto before = w;
    check(!roads::purchase(w,"Clan","A",1).at("ok").get<bool>() && w==before, "Rejected order is atomic");
    roads::plan(w,"Clan",{"A"});
    check(w==before, "AI skips an isolated province");
    b["owner"] = "Clan";
    b["rural"] = 0;
    check(!roads::settled(b) && !roads::connected(w,a) && !roads::paved(b), "Legal ownership alone is insufficient");
    b["urban"] = 1;
    check(roads::connected(w,a) && roads::level(b)==2 && quote().at("can_upgrade").get<bool>(),
          "One urban resident reconnects the road and restores an existing upgrade");
    auto ai = w;
    roads::plan(ai,"Clan",{"A"});
    check(roads::level(ai.at("provinces").at("A"))==1, "AI can upgrade after settlement");
    const auto price = quote().at("cost").get<double>();
    check(roads::purchase(w,"Clan","A",1).at("ok").get<bool>() && close_to(treasury(),3000.-price),
          "Purchase deducts the quoted cost exactly once");
    a["ferry_neighbors"] = {{"B",110.}};
    check(!roads::connected(w,a) && !quote().at("can_upgrade").get<bool>(), "Ferry alone is not a land road");
    a.erase("ferry_neighbors");
    a["neighbors"] = {"B"};
    a["travel_neighbors"] = json::array();
    check(!roads::connected(w,a), "An explicit empty travel list blocks unsurveyed borders");
    a.erase("travel_neighbors");
    check(roads::connected(w,a), "Original Japanese provinces retain implicit land neighbors");
    for (auto field : {"water","impassable","habitable"}) {
        auto other = w;
        other["provinces"]["B"][field] = std::string(field)!="habitable";
        check(!roads::connected(other,a),field);
    }
    a["controller"] = "Other";
    check(!quote().at("can_upgrade").get<bool>(), "Occupation still blocks local upgrades");
}

void routes() {
    auto w = fixture();
    auto& a = w["provinces"]["A"];
    auto& b = w["provinces"]["B"];
    const json unit = {{"owner","Clan"},{"regiments",json::array({{{"unit","infantry"},{"men",200}}})}};
    auto days = [&](){return army::travel_days(w,unit,"A","B");};
    auto supply = [&](const char* dest){return army::SupplyAtlas{}.line(w,"Clan",dest);};
    const int fast = days();
    check(close_to(roads::movement_speed(a,"B",b),1.75), "Continuous imperial road speed");
    check(close_to(supply("B").ratio,1.9) && supply("B").improved==2, "Two improved districts carry supplies");
    check(close_to(bonus(w).at("road_bonus_rate").get<double>(),.5) && bonus(w)==bonus(w,true),
          "Full imperial road yields the same bonus in both directions");
    b["owner"] = b["controller"] = "Neutral";
    check(army::route(w,"A","C","Clan")==std::vector<std::string>{"A","B","C"},
          "Neutral territory remains physically traversable");
    check(close_to(roads::movement_speed(a,"B",b),1.) && close_to(roads::movement_speed(b,"A",a),1.) && days()>fast,
          "The entire wilderness edge uses unpaved speed in both directions");
    const auto gap = bonus(w);
    check(gap==bonus(w,true) && gap.at("road_reason")=="unsettled_section" &&
          !gap.at("road_available").get<bool>() && gap.at("road_bonus_rate")==0.,
          "A single neutral section removes the route bonus without crediting its improved neighbors");
    a["ferry_neighbors"] = {{"B",150.}};
    check(close_to(roads::movement_speed(a,"B",b),1./1.34), "A surveyed ferry survives a neutral landing");
    b["owner"] = b["controller"] = "Clan";
    check(close_to(roads::movement_speed(a,"B",b),1./1.34) && supply("B").improved==0 &&
          close_to(supply("B").ratio,1./1.34), "Ferry duration and supply do not inherit road improvements");
    a.erase("ferry_neighbors");
    b["rural"] = 0;
    check(bonus(w)==gap && days()>fast, "Loss of the last resident cancels travel and commerce bonuses");
    check(close_to(supply("B").ratio,1.) && close_to(supply("C").ratio,1./1.055),
          "Owned empty land uses normal off-road supply cost on both adjoining links");
    check(supply("B").improved==0 && supply("C").improved==0,
          "Supply reports exclude both improved banks across a wholly unpaved gap");
    check(supply("D").improved==2, "Supply reports count both improved banks once the road resumes");
    b["rural"] = 40;
    check(days()==fast && bonus(w).at("road_available").get<bool>() && supply("C").improved==3,
          "Repopulation restores speed, commercial road coverage and supply");
}

void map_snapshots() {
    auto w = fixture();
    auto& p = w["provinces"];
    p["B"]["rural"] = 0;
    p["C"]["owner"] = "Neutral";
    p["D"]["rural"] = 0;
    auto& observer = w["intelligence"]["observers"]["Clan"];
    observer["visible"] = {"A","B","C"};
    observer["known"] = {"A","B","C","D"};
    auto snapshot = [&]() {
        auto result = wc::intelligence_view(w,"Clan",false);
        result["ok"] = true;
        return result;
    };
    wc::MapTransport transport;
    const auto full = json::parse(transport.encode(snapshot(),{{"prime_map",true}}));
    check(full.at("road_voids")==json{{"B",true}}, "Public snapshot reports only visible depopulated districts");
    check(full.at("road_upgrades")==json{{"A",2}}, "Neutral, empty and fogged upgrades are suppressed");
    p["B"]["rural"] = 1;
    const auto delta = json::parse(transport.encode(snapshot(),{{"map_base",full.at("map_frame")},
        {"compact_snapshot",true},{"map_delta",true}}));
    check(delta.at("map_delta").at("road_voids").at("B").is_null() &&
          delta.at("map_delta").at("road_upgrades").at("B")==2, "Repopulation clears the void and restores its upgrade on the same frame");
    transport.reset();
    p["A"]["rural"] = 0;
    const auto load = json::parse(transport.encode(snapshot(),{{"prime_map",true}}));
    check(load.at("road_voids")==json{{"A",true}} && !load.contains("map_delta"),
          "A fresh load replaces the road ledger without carrying the previous frame");
}

void chart_sample() {
    std::ifstream f("data/scenarios/japan_1400/campaign_frontier.json");
    if (!f) throw std::runtime_error("Run from project directory");
    const auto chart = json::parse(f);
    const auto& provinces = chart.at("provinces");
    const auto& settled = provinces.at("JPN-013191");
    const auto& neutral = provinces.at("JPN-013214");
    check(roads::settled(settled) && !roads::settled(neutral) &&
          close_to(roads::movement_speed(settled,"JPN-013214",neutral),1.),
          "The Kapuas Lakes boundary matches the neutral gate in the map probe");
    const auto& from = provinces.at("JPN-007334");
    const auto& to = provinces.at("JPN-012987");
    check(roads::ferry_cost(from,"JPN-012987",to)>1. && roads::movement_speed(from,"JPN-012987",to)<1.,
          "Southern ferry from the visual probe also retains its native crossing");
}
}

int main() try {
    road_actions();
    routes();
    chart_sample();
    map_snapshots();
    std::cout << "ROAD_LOGIC checks=" << checks << " failures=" << failures << '\n';
    return failures ? 1 : 0;
} catch(const std::exception& e) {
    std::cerr << "Aborted after " << checks << " checks: " << e.what() << '\n';
    return 1;
}

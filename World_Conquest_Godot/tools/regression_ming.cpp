// Standalone C++20. Run from the game root. The optional argument overrides
// the campaign JSON path. Everything, including save/restore, stays in memory.
#include "native_test_support.hpp"
#include "../native/map_transport.hpp"
#include <cmath>
#include <set>

namespace md = wc::military_detail;
using std::string;

static void check_map_transport(const json& opening) {
    wc::MapTransport transport;
    json reply = {{"ok",true},{"day",1},{"visibility",opening.at("visibility")},
                  {"settlement_buildings",opening.at("settlement_buildings")}};
    check(json::parse(transport.encode(reply,json::object()))==reply,"Legacy reply changed");
    json request = {{"compact_snapshot",true},{"map_base",0}};
    auto first = json::parse(transport.encode(reply,request));
    check(first.at("visibility")==reply.at("visibility") && !first.contains("reuse_map"),"Initial map missing");
    request["map_base"]=first.at("map_frame");
    reply["day"]=2;
    auto second = json::parse(transport.encode(reply,request));
    check(second.at("day")==2 && second.at("reuse_map").size()==2 &&
          !second.contains("visibility") && !second.contains("settlement_buildings"),"Did not reuse map");
    auto stale = json::parse(transport.encode(reply,request));
    check(stale.contains("visibility") && !stale.contains("reuse_map"),"Stale frame reused");
    request["map_base"]=stale.at("map_frame");
    auto& sight=reply.at("visibility").begin().value();
    sight=sight==0?2:0;
    reply["settlement_buildings"]=json::object();
    auto hidden = json::parse(transport.encode(reply,request));
    check(hidden.at("visibility")==reply.at("visibility") && hidden.at("settlement_buildings").empty(),
          "Changed sight or removed buildings lost");
    request["map_base"]=hidden.at("map_frame");
    transport.reset();
    check(!json::parse(transport.encode(reply,request)).contains("reuse_map"),"Map reused after load");
}

static void check_chart(const json& map) {
    const auto& provinces = map.at("provinces");
    int sites = 0, gates = 0, bridges = 0, ferries = 0;
    for (const auto& [id,p] : provinces.items()) {
        if (p.contains("ming_wall")) {
            const auto& wall = p.at("ming_wall");
            const int strength = wall.at("strength");
            const bool gate = wall.at("gate");
            check(strength >= 1 && strength <= 3 && md::ming_wall_rating(map,p) == strength + int(gate),
                  "Inactive or invalid frontier fort");
            ++sites;
            if (gate) ++gates;
        }
        for (const auto& [dest,kind] : md::object(p,"ming_crossings").items()) {
            const auto& roads = md::travel_neighbors(p);
            check(std::find(roads.begin(),roads.end(),dest) != roads.end(), "Crossing is not on a road");
            check(kind == "bridge" || kind == "ferry", "Unknown crossing type");
            check(provinces.at(dest).at("ming_crossings").at(id) == kind, "Asymmetric crossing");
            if (kind == "bridge") ++bridges; else ++ferries;
        }
    }
    check(gates && sites > gates && bridges && ferries, "Missing frontier or river data");
    std::cout << sites << " posts, " << gates << " gates, " << bridges/2 << " bridges, " << ferries/2 << " ferries\n";
}

static void campaign(const string& path) {
    auto input = rules();
    input["map"] = read(path);
    check_chart(input.at("map"));
    input["trade_roads"] = read("data/content/trade_road_routes.json");
    input["japan_technologies_json"] = read("data/content/japan_technologies.json").dump();
    input["japan_events_json"] = read("data/events/japan_events_1400_1600.json").dump();
    input["event_rules"] = read("data/events/events.json");
    input["command"] = "start";
    input["country"] = "JMNG";
    wc::Simulation sim;
    const auto opening = sim.request(input);
    check(opening.at("ok"), "Ming start failed");
    check_map_transport(opening);
    const auto& m = opening.at("mandate");
    check(m.at("holder") == "JMNG" && m.at("dynasty") == "Zhu" && m.at("emperor") == "Zhu Yunwen",
          "Incorrect opening imperial household");
    check(input.at("map").at("provinces").at(m.at("capital").get<string>()).at("name") == "Nanjing",
          "Ming capital is not Nanjing");
    check(!sim.request({{"command","imperial_order"},{"action","influence"}}).at("ok").get<bool>(),
          "Ming can petition the Japanese court");
    auto save = json::parse(sim.save_text());
    auto& w = save.at("state");
    const auto& ledger = w.at("economy").at("frozen");
    std::set<string> subjects;
    for (const auto& [tag,c] : w.at("countries").items()) if (wc::ming::member(c)) {
        check(!ledger.at(tag).contains("shogun_tag"), "Shogunate taxed Ming");
        if (tag == "JMNG") continue;
        subjects.insert(tag);
        check(c.at("overlord") == "JMNG" && c.at("subject_kind") == "vassal", "Missing vassal contract");
        check(md::root(w,tag,true) == "JMNG", "Vassal outside imperial military hierarchy");
    }
    check(subjects.size() == 16 && subjects == m.at("vassals").get<std::set<string>>(), "Missing Ming commands");
    check(md::participants(w,"JMNG").size() == 17, "Inconsistent wartime roster");
    check(ledger.at("JASH").contains("shogun_tag"), "Japanese tariff missing");
    input["command"] = "load";
    input["save_json"] = save.dump();
    check(sim.request(input).at("mandate") == m, "Mandate changed during save/restore");

    // Exercise real succession and a changed diplomatic contract in a disposable save.
    wc::people::kill(w,m.at("person").get<string>());
    wc::people::house::ascend(w,"JMNG",false);
    wc::people::sync_households(w);
    const auto next = wc::ming::mandate(w);
    check(next.at("person") != m.at("person") && next.at("emperor") != "Vacant", "Succession failed");
    const auto released = *subjects.begin();
    w.at("nation").at("subjects").erase(released);
    auto& v = w.at("countries").at(released);
    v.erase("overlord");
    v.erase("subject_kind");
    subjects.erase(released);
    input["save_json"] = save.dump();
    const auto restored = sim.request(input);
    check(restored.at("mandate").at("person") == next.at("person"), "Emperor reset on load");
    check(restored.at("mandate").at("vassals").get<std::set<string>>() == subjects, "Released vassal reattached");
}

// A -> B crosses the river. C supplies the defending post at B.
static json field(const string& crossing, int strength, bool gate = false) {
    json w = {{"id","japan_1400"},{"player_tag","ATKR"},{"day",1},{"battle_rules",read("data/content/battle_rules.json")},
              {"log",json::array()},{"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false}}}};
    for (const string id : {"A","B","C"}) {
        const string tag = id == "A" ? "ATKR" : "DFND";
        w["countries"][tag] = {{"capital",tag == "ATKR" ? "A" : "B"},{"technologies",json::array()}};
        w["provinces"][id] = {{"id",id},{"region_pack","ming"},{"habitable",true},{"owner",tag},{"controller",tag},
            {"terrain","Plains"},{"resource","clay"},{"urban",1000},{"rural",9000},{"buildings",json::object()},
            {"neighbors",id == "B" ? json::array({"A","C"}) : json::array({"B"})}};
    }
    auto& p = w["provinces"]["B"];
    p["buildings"]["Fort"] = 1;
    if (strength) p["ming_wall"] = {{"strength",strength},{"gate",gate}};
    if (!crossing.empty()) p["ming_crossings"]["A"] = w["provinces"]["A"]["ming_crossings"]["B"] = crossing;
    wc::military_initialize(w);
    auto& army = w["military"];
    army["rng_state"] = 2158;
    const auto key = md::pair("ATKR","DFND");
    army["relations"][key] = {{"status","war"}};
    army["wars"][key] = {{"a","ATKR"},{"b","DFND"},{"active",true},{"attacker","ATKR"},{"defender","DFND"},
                          {"declaration_id",key},{"battle_score",0.},{"casualties",{{"ATKR",0},{"DFND",0}}}};
    return w;
}

static double combat(const string& kind, int delay, int penalty, bool gate = false) {
    auto w = field(kind,gate ? 3 : 0,gate);
    const auto attacker = md::create(w,"ATKR","A","infantry",8);
    const auto defender = md::create(w,"DFND","B","infantry",8);
    auto& a = w["military"]["armies"][attacker];
    const int base = md::travel_days(w,a,"C","B");
    check(md::travel_days(w,a,"B","A") == base + delay, "Incorrect reverse crossing time");
    md::dispatch(w,a,"A","B");
    const auto& leg = a.at("movement");
    check(leg.at("travel_days") == base + delay && md::number(leg,"crossing_delay") == delay,
          "River delay on wrong leg");
    const int arrival = leg.at("arrival_day");
    for (int day = 0; day < 4; ++day) {
        w["day"] = arrival + day;
        wc::military_tick(w,arrival + day);
        const auto& battle = w.at("military").at("battles").at("B");
        check(std::abs(md::real(battle,"ming_wall_reduction") - (gate ? .12 : 0.)) < 1e-8, "Gate defense missing");
        for (const auto& side : battle.at("sides")) {
            const bool crossing = side.at("tags").front() == "ATKR" && day < 3;
            check(md::number(side,"crossing_penalty") == (crossing ? penalty : 0), "Wrong crossing penalty or duration");
        }
    }
    const auto& d = w.at("military").at("armies").at(defender);
    return md::men(d) + md::morale(d);
}

static void siege() {
    auto base = field("",3,true);
    const auto army = md::create(base,"ATKR","B","infantry",8);
    auto progress = [&](json w, double expected) {
        md::occupations(w,"B",{army});
        const auto& s = w.at("military").at("sieges").at("B");
        check(std::abs(md::real(s,"progress") - expected) < 1e-8, "Incorrect frontier siege rate");
    };
    progress(base,6.);
    auto w = base; w["provinces"]["B"]["neighbors"] = json::array({"A"}); progress(w,13.*.8);
    w = base; w["provinces"]["B"]["agent_fort_weakened_until"] = 30; progress(w,12.5);
    w = base; w["provinces"]["B"]["owner"] = "ATKR"; progress(w,10.);
    w = base; w["military"]["garrisons"]["B"]["regiments"] = json::array(); progress(w,10.);
    w = base; w["provinces"]["B"]["buildings"].erase("Fort"); progress(w,100./3.);
}

int main(int argc, char** argv) try {
    const double open = combat("",0,0), bridge = combat("bridge",1,1), ferry = combat("ferry",3,2);
    check(open < bridge && bridge < ferry, "River penalties did not reduce incoming damage");
    check(open < combat("",0,0,true), "Gate defense did not reduce incoming damage");
    siege();
    campaign(argc > 1 ? argv[1] : "data/scenarios/japan_1400/campaign_ming.json");
    std::cout << "PASS " << checks << " Ming checks\n";
} catch (const std::exception& e) {
    std::cerr << "FAIL after " << checks << " checks: " << e.what() << '\n';
    return 1;
}

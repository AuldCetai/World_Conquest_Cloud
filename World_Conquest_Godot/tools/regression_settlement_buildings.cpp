#include "native_test_support.hpp"

json load_buildings(wc::Simulation& sim, const json& config, const json& world) {
    auto request = config;
    request["command"] = "load";
    request["save"] = {{"format", "world-conquest-godot-1"}, {"state", world}};
    return sim.request(request);
}
json save_buildings(wc::Simulation& sim) { return sim.request({{"command", "save"}}).at("state"); }

int main() try {
    auto config = rules();
    const auto& catalog = config.at("economy_rules").at("buildings");
    check(catalog.size() == 14 && catalog.contains("Wineyard") && catalog.contains("Courthouse"), "all fourteen actual catalog keys are supported");
    auto levels = json::object();
    for (const auto& entry : catalog.items()) levels[entry.key()] = entry.key() == "Fort" || entry.key() == "Courthouse" ? 1 : 2;
    json world = {{"id", "world_1400"}, {"player_tag", "A"}, {"countries", {{"A", json::object()}, {"B", json::object()}}},
        {"provinces", json::object()}, {"military", {{"armies", json::object()}}}};
    for (const auto* id : {"home", "visible_enemy", "remembered_enemy", "unknown_enemy", "hidden_home", "water", "uninhabitable", "empty"})
        world["provinces"][id] = {{"owner", std::string(id) == "home" || std::string(id) == "hidden_home" ? "A" : "B"},
            {"habitable", std::string(id) != "uninhabitable"}, {"water", std::string(id) == "water"}, {"buildings", levels}};
    world["provinces"]["empty"]["buildings"] = {{"Farm", 0}, {"Mine", -1}, {"Market", 1.5}};
    world["building_projects"]["empty"]["Fort"] = {{"progress", 99}, {"days", 100}};
    world["intelligence"]["observers"]["A"] = {{"initialized", true},
        {"known", json::array({"home", "visible_enemy", "remembered_enemy", "hidden_home", "water", "uninhabitable", "empty"})},
        {"visible", json::array({"home", "visible_enemy", "water", "uninhabitable", "empty"})}};
    auto view = wc::intelligence_view(world, "A");
    check(view["settlement_buildings"].size() == 2 && view["settlement_buildings"]["home"] == levels && view["settlement_buildings"]["visible_enemy"] == levels, "own and currently visible foreign completed levels are exported exactly");
    check(!view["settlement_buildings"].contains("remembered_enemy") && !view["settlement_buildings"].contains("unknown_enemy") && !view["settlement_buildings"].contains("hidden_home"), "fog1, unexplored and unsighted occupied own provinces do not expose live building data");
    check(!view["settlement_buildings"].contains("water") && !view["settlement_buildings"].contains("uninhabitable") && !view["settlement_buildings"].contains("empty"), "water, uninhabitable, zero, invalid and unfinished levels are excluded");
    check(wc::intelligence_view(world, "A", false)["settlement_buildings"] == view["settlement_buildings"], "compact intelligence output retains complete sparse building replacement");
    const auto immutable = world;
    wc::intelligence_view(world, "A");
    check(world == immutable, "export is read-only and creates no persistent cache");
    world["provinces"]["remembered_enemy"]["buildings"]["Farm"] = 99999;
    check(wc::intelligence_view(world, "A")["settlement_buildings"] == view["settlement_buildings"], "hidden enemy economic changes cannot influence exported buildings");
    auto& sight = world["intelligence"]["observers"]["A"]["visible"];
    sight = json::array({"visible_enemy"});
    view = wc::intelligence_view(world, "A");
    check(view["settlement_buildings"].size() == 1 && !view["settlement_buildings"].contains("home"), "losing sight removes previously exported objects on the next snapshot");
    world["provinces"]["visible_enemy"]["buildings"] = json::object();
    check(wc::intelligence_view(world, "A")["settlement_buildings"].empty(), "removing the final completed level produces an empty replacement");
    world["developer"]["reveal_map"] = true;
    view = wc::intelligence_view(world, "A");
    check(view["settlement_buildings"].contains("unknown_enemy") && !view["settlement_buildings"].contains("water"), "explicit developer reveal obeys habitable-land filtering");
    world["intelligence"]["observers"]["B"] = {{"initialized", true}, {"known", json::array({"home"})}, {"visible", json::array({"home"})}};
    check(wc::intelligence_view(world, "B")["settlement_buildings"].size() == 1, "developer reveal cannot leak into a different observer");

    // Actual public actions: every catalog type starts unfinished, finishes in
    // the daily simulation, survives save/load and disappears after removal.
    for (auto& duration : config["construction_rules"]["buildings"]) duration = 2;
    config["command"] = "start";
    wc::Simulation sim;
    check(sim.request(config).at("ok"), "real Japan campaign starts");
    auto initial = save_buildings(sim);
    const auto home = wc::military_detail::capital(initial, "JASH");
    auto& province = initial["provinces"][home];
    province["buildings"] = json::object();
    province["urban"] = 100000; province["rural"] = 100000;
    province["development"]["Infrastructure"] = 6;
    wc::refresh_social_status(province);
    if (!initial.contains("building_projects")) initial["building_projects"] = json::object();
    initial["building_projects"].erase(home);
    initial["countries"]["JASH"]["treasury"] = 100000.;
    initial["military"]["ai_war_enabled"] = false;
    check(load_buildings(sim, config, initial).at("ok"), "staffed construction fixture restores normally");
    for (const auto& entry : catalog.items())
        check(sim.request({{"command", "build"}, {"province", home}, {"building", entry.key()}}).at("ok"), "real build command queues a catalog type");
    auto full = sim.request({{"command", "snapshot"}});
    check(!full["settlement_buildings"].contains(home), "queued buildings have no completed map objects");
    auto compact = sim.request({{"command", "advance"}, {"days", 1}, {"compact_snapshot", true}});
    check(compact.at("ok") && !compact["settlement_buildings"].contains(home), "first daily compact snapshot excludes still unfinished buildings");
    auto partial = save_buildings(sim);
    check(load_buildings(sim, config, partial).at("ok") && !sim.request({{"command", "snapshot"}})["settlement_buildings"].contains(home), "save/load preserves partial construction without revealing future levels");
    compact = sim.request({{"command", "advance"}, {"days", 1}, {"compact_snapshot", true}});
    auto finished = save_buildings(sim);
    check(compact.at("ok") && compact["settlement_buildings"][home].size() == 14 && finished["building_projects"].find(home) == finished["building_projects"].end(), "all fourteen types appear on actual construction completion");
    for (const auto& entry : catalog.items()) check(compact["settlement_buildings"][home][entry.key()] == 1, "exported type carries actual completed level");
    full = sim.request({{"command", "snapshot"}});
    check(full["settlement_buildings"] == compact["settlement_buildings"], "full and daily compact snapshots agree after construction completion");
    check(load_buildings(sim, config, finished).at("ok") && sim.request({{"command", "snapshot"}})["settlement_buildings"] == full["settlement_buildings"], "completed objects survive a normal campaign save/load");
    for (const auto& entry : catalog.items()) {
        check(sim.request({{"command", "remove_building"}, {"province", home}, {"building", entry.key()}}).at("ok"), "normal deconstruction removes completed catalog type");
        check(!sim.request({{"command", "snapshot"}})["settlement_buildings"].value(home, json::object()).contains(entry.key()), "removed type disappears immediately without advancing");
    }
    check(!sim.request({{"command", "snapshot"}})["settlement_buildings"].contains(home), "last deconstruction removes the province's sparse entry");
    const auto removed = save_buildings(sim);
    check(load_buildings(sim, config, removed).at("ok") && !sim.request({{"command", "snapshot"}})["settlement_buildings"].contains(home), "deconstructed state remains removed after save/load");

    for (const auto* scenario : {"world_1400", "north_america"}) {
        auto campaign = config;
        campaign["map"] = read(std::string("data/scenarios/") + scenario + "/map.json");
        for (const auto& p : campaign["map"]["provinces"]) {
            const auto tag = p.value("owner", std::string{});
            if (p.value("habitable", false) && tag != "Neutral" && campaign["map"]["countries"].contains(tag) && campaign["map"]["countries"][tag].value("playable", true)) { campaign["country"] = tag; break; }
        }
        full = sim.request(campaign);
        check(full.at("ok") && full.contains("settlement_buildings") && !full["settlement_buildings"].empty(), "other real campaign supports the same sparse building contract");
        compact = sim.request({{"command", "advance"}, {"days", 1}, {"compact_snapshot", true}});
        check(compact.at("ok") && compact.contains("settlement_buildings"), "other campaign's daily compact snapshot includes buildings");
        const auto actual = save_buildings(sim);
        for (const auto& row : compact["settlement_buildings"].items()) {
            check(compact["visibility"][row.key()] == 2 && actual["provinces"][row.key()]["habitable"] && !actual["provinces"][row.key()]["water"], "other campaign never exports outside current habitable-land sight");
            for (const auto& level : row.value().items()) check(level.value() == actual["provinces"][row.key()]["buildings"][level.key()] && level.value().get<int>() > 0, "other campaign retains actual type and level");
        }
    }
    std::cout << "PASS " << checks << " focused settlement-building export checks\n";
    return 0;
} catch (const std::exception& error) { std::cerr << "FAIL after " << checks << ": " << error.what() << '\n'; return 1; }

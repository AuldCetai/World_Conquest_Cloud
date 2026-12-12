#include "native_test_support.hpp"
#include <cmath>

bool near(double a, double b) { return std::abs(a - b) < 1.e-7; }
json saved(wc::Simulation& sim) { return sim.request({{"command", "save"}}).at("state"); }
json load(wc::Simulation& sim, const json& config, const json& world) {
    auto request = config;
    request["command"] = "load";
    request["save"] = {{"format", "world-conquest-godot-1"}, {"state", world}};
    return sim.request(request);
}
void advance_to(wc::Simulation& sim, int day) {
    for (int attempts = 0; attempts < 100; ++attempts) {
        const auto view = sim.request({{"command", "snapshot"}});
        if (view.at("day").get<int>() >= day) return;
        if (!view.at("events").empty()) {
            check(sim.request({{"command", "event"}, {"option", 0}}).at("ok"), "campaign event can be acknowledged");
        } else {
            check(sim.request({{"command", "advance"}, {"days", std::min(120, day - view.at("day").get<int>())}, {"compact_snapshot", true}}).at("ok"), "normal campaign advances");
        }
    }
    throw std::runtime_error("campaign did not reach target date");
}

int main() try {
    // The accounting helper has no gameplay effects. Exercise calendar boundaries
    // independently, including leap years and a partial legacy observation.
    json tiny = {{"start_year", 1400}, {"day", 1}, {"date", {{"year", 1400}, {"month", 1}, {"day", 1}}},
        {"countries", {{"A", {{"treasury", 100.}, {"manpower", 200}, {"stability", 50.}, {"prestige", 10.}, {"infamy", 2.}, {"corruption", 3.}}},
                       {"B", {{"treasury", 600.}, {"manpower", 50}, {"stability", 75.}, {"prestige", -2.}, {"infamy", 4.}, {"corruption", 1.}}}}}};
    const auto countries = tiny["countries"];
    wc::hud_monthly::initialize(tiny, "campaign");
    check(tiny["countries"] == countries && wc::hud_monthly::valid(tiny), "initial observation preserves all gameplay values");
    tiny["countries"]["A"]["treasury"] = 73.25;
    tiny["countries"]["A"]["manpower"] = 250;
    auto observed = wc::hud_monthly::view(tiny, "A");
    check(observed["current"]["change"]["treasury"] == -26.75 && observed["current"]["change"]["manpower"] == 50., "same-day actions immediately affect actual MTD without a tick");
    check(observed["last_closed"].is_null(), "initial month never invents a completed monthly rate");
    const auto prior = tiny;
    wc::hud_monthly::view(tiny, "A");
    check(tiny == prior, "snapshot accounting is read-only");
    tiny["day"] = 31; tiny["date"] = wc::hud_monthly::date_at(tiny, 31);
    const auto ledger = tiny["hud_monthly"];
    wc::hud_monthly::begin_day(tiny);
    check(tiny["hud_monthly"] == ledger, "ordinary day leaves saved ledger untouched");
    tiny["day"] = 32; tiny["date"] = wc::hud_monthly::date_at(tiny, 32);
    wc::hud_monthly::begin_day(tiny);
    check(wc::hud_monthly::valid(tiny) && tiny["hud_monthly"]["last_closed"]["to_day"] == 31, "January closes before February effects");
    tiny["countries"]["A"]["treasury"] = 83.25;
    observed = wc::hud_monthly::view(tiny, "A");
    check(observed["last_closed"]["change"]["treasury"] == -26.75 && observed["current"]["change"]["treasury"] == 10., "first-day payment cannot leak into prior month's actual net");
    check(observed["last_closed"]["full_month"] && !observed["last_closed"].contains("opening"), "view contains only selected country's derived changes");
    auto other = wc::hud_monthly::view(tiny, "B");
    check(other["country"] == "B" && other["last_closed"]["change"]["treasury"] == 0., "observer switch uses independent country openings");
    tiny["start_year"] = 1404;
    check(wc::hud_monthly::date_at(tiny, 60)["month"] == 2 && wc::hud_monthly::date_at(tiny, 60)["day"] == 29 && wc::hud_monthly::date_at(tiny, 61)["month"] == 3, "Gregorian leap day is not an artificial 30-day month");
    tiny["day"] = 15; tiny["date"] = wc::hud_monthly::date_at(tiny, 15);
    wc::hud_monthly::initialize(tiny, "load");
    tiny["day"] = 32; tiny["date"] = wc::hud_monthly::date_at(tiny, 32);
    wc::hud_monthly::begin_day(tiny);
    check(wc::hud_monthly::valid(tiny) && !wc::hud_monthly::view(tiny, "A")["last_closed"]["full_month"].get<bool>(), "partial load period retains truthful incomplete-month status");

    auto config = rules(); config["command"] = "start";
    wc::Simulation sim;
    auto snapshot = sim.request(config);
    check(snapshot.at("ok"), "real Japan campaign starts");
    auto initial = saved(sim);
    const auto opening = initial["hud_monthly"]["opening"];
    check(snapshot["hud_monthly_change"]["country"] == "JASH" && snapshot["hud_monthly_change"]["last_closed"].is_null(), "daily snapshots carry observer-specific monthly contract");
    for (const auto* field : wc::hud_monthly::fields)
        check(near(snapshot["hud_monthly_change"]["current"]["change"][field], initial["countries"]["JASH"][field].get<double>() - opening["JASH"][field].get<double>()), "campaign opening includes actual startup settlement changes");
    check(snapshot["hud_monthly_change"].contains("finance_settlement_net"), "existing Finance settlement net remains available");
    const double before_loan = initial["countries"]["JASH"]["treasury"];
    check(sim.request({{"command", "take_loan"}}).at("ok"), "normal same-day treasury action succeeds");
    snapshot = sim.request({{"command", "snapshot"}});
    auto after_loan = saved(sim);
    check(after_loan["countries"]["JASH"]["treasury"].get<double>() > before_loan &&
        near(snapshot["hud_monthly_change"]["current"]["change"]["treasury"], after_loan["countries"]["JASH"]["treasury"].get<double>() - opening["JASH"]["treasury"].get<double>()), "same-day loan is reflected without forecasting or advancing");
    advance_to(sim, 31);
    auto closing = saved(sim);
    advance_to(sim, 32);
    snapshot = sim.request({{"command", "snapshot"}});
    auto february = saved(sim);
    for (const auto* field : wc::hud_monthly::fields) {
        check(near(snapshot["hud_monthly_change"]["last_closed"]["change"][field], closing["countries"]["JASH"][field].get<double>() - opening["JASH"][field].get<double>()), "closed month equals real January opening-to-closing state");
        check(near(snapshot["hud_monthly_change"]["current"]["change"][field], february["countries"]["JASH"][field].get<double>() - closing["countries"]["JASH"][field].get<double>()), "February MTD contains only new calendar month's real changes");
    }
    check(snapshot["hud_monthly_change"]["last_closed"]["full_month"] && snapshot["hud_monthly_change"]["last_closed"]["to_date"]["day"] == 31, "actual January result is labelled a completed calendar month");
    const auto monthly = snapshot["hud_monthly_change"];
    check(load(sim, config, february).at("ok") && sim.request({{"command", "snapshot"}})["hud_monthly_change"] == monthly, "save/load preserves completed and current monthly history");
    auto repeat = saved(sim);
    sim.request({{"command", "snapshot"}}); sim.request({{"command", "snapshot"}});
    check(saved(sim) == repeat, "repeated full snapshots do not mutate saved accounting");
    auto switched = february; switched["player_tag"] = "JHOS"; switched["player_country"] = "JHOS";
    check(load(sim, config, switched).at("ok"), "campaign can restore a different observer");
    snapshot = sim.request({{"command", "snapshot"}});
    check(snapshot["hud_monthly_change"]["country"] == "JHOS" && near(snapshot["hud_monthly_change"]["last_closed"]["change"]["treasury"], closing["countries"]["JHOS"]["treasury"].get<double>() - opening["JHOS"]["treasury"].get<double>()), "country change cannot reuse player's former monthly result");
    auto legacy = february; legacy.erase("hud_monthly");
    check(load(sim, config, legacy).at("ok"), "legacy save explicitly upgrades accounting");
    snapshot = sim.request({{"command", "snapshot"}});
    check(snapshot["hud_monthly_change"]["current"]["origin"] == "load" && snapshot["hud_monthly_change"]["last_closed"].is_null(), "legacy save never fabricates missing history");
    for (const auto* field : wc::hud_monthly::fields) check(snapshot["hud_monthly_change"]["current"]["change"][field] == 0., "legacy baseline begins at actual restored values");
    for (int bad = 0; bad < 4; ++bad) {
        auto invalid = february;
        if (bad == 0) invalid["hud_monthly"]["opening"]["JASH"]["treasury"] = "invalid";
        if (bad == 1) invalid["hud_monthly"]["schema"] = 99;
        if (bad == 2) invalid["hud_monthly"]["opening_day"] = 5000;
        if (bad == 3) invalid["hud_monthly"]["last_closed"]["closing"]["JASH"]["manpower"] = -1;
        const auto unchanged = saved(sim);
        check(!load(sim, config, invalid).at("ok") && saved(sim) == unchanged, "malformed accounting fails atomically without replacing campaign");
    }
    config["seed"] = 236;
    snapshot = sim.request(config);
    check(snapshot.at("ok") && snapshot["hud_monthly_change"]["last_closed"].is_null() && snapshot["hud_monthly_change"]["current"]["origin"] == "campaign", "new campaign clears prior observer and monthly history");
    std::cout << "PASS " << checks << " focused monthly HUD accounting checks\n";
    return 0;
} catch (const std::exception& error) { std::cerr << "FAIL after " << checks << ": " << error.what() << '\n'; return 1; }

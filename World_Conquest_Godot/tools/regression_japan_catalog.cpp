// Standalone C++20 regression. Run from the game directory.
#include "native_test_support.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>

namespace {
using std::string;
constexpr auto tag = "JASH";
constexpr auto dispute = "JP_EVT_NOB_001";
constexpr auto inquiry = "JP_EVT_NOB_003";
constexpr auto settlement = "JP_EVT_NOB_004";
constexpr auto recurring = "JP_EVT_NOB_017";

const json& history(const json& save) {
    return save.at("state").at("events").at("jp").at(tag);
}
const json& front(const json& snapshot, const string& type, const string& id) {
    const auto& queue = snapshot.at("events");
    check(queue.size() == 1, "Exactly one player event");
    const auto& item = queue.front();
    check(item.at("type") == type && item.at("id") == id, "Expected event and stage");
    return item;
}
double treasury(const json& snapshot) {
    return snapshot.at("countries").at(tag).at("treasury");
}

struct Campaign {
    wc::Simulation sim;
    json input = rules();

    json start(const json& catalog) {
        input["command"] = "start";
        input["japan_technologies_json"] = read("data/content/japan_technologies.json").dump();
        input["japan_events_json"] = catalog.dump();
        auto result = sim.request(input);
        check(result.at("ok") && result.at("events").empty(), "New Japan campaign");
        return save();
    }
    json save() { return sim.request({{"command","save"}}); }
    json restore(const json& saved) {
        input["command"] = "load";
        input["save_json"] = saved.dump();
        auto result = sim.request(input);
        input.erase("save_json");
        if (!result.at("ok")) throw std::runtime_error(result.dump());
        return result;
    }
    json answer(int choice = -1) {
        return sim.request({{"command","event"},{"option",choice}});
    }
    json advance() {
        return sim.request({{"command","advance"},{"days",1},{"compact_snapshot",true}});
    }
    // Load the eve of a settlement to exercise calendar, income and queue
    // transitions without simulating unrelated wars across entire decades.
    json enter_month(json saved, int month) {
        using namespace std::chrono;
        const auto start = sys_days{year{1400}/January/1};
        const auto target = sys_days{year{1400}/January/1 + months{month - 1}};
        saved["state"]["day"] = (target - start).count();
        wc::hud_monthly::initialize(saved["state"], "load");
        restore(saved);
        auto result = advance();
        check(result.at("ok") && result.at("date").at("day") == 1, "First day of the month");
        return result;
    }
};

// Keep all definitions and AI choices intact. Restrict only the player's
// first draw through the normal per-event cooldown field in a fixture save.
json fixture(json saved, const json& catalog, const string& first) {
    auto& country = saved["state"]["countries"][tag];
    country["treasury"] = 1200.;
    country["stability"] = 50.;
    country["estates"]["nobility"]["loyalty"] = 40.;
    auto& cooldown = saved["state"]["events"]["jp"][tag]["cooldown"];
    for (const auto& event : catalog.at("events"))
        if (event.at("trigger") == "pool" && event.at("id") != first)
            cooldown[event.at("id").get<string>()] = 3;
    return saved;
}

void chain(Campaign& game, const json& initial, const json& catalog) {
    auto offered = game.enter_month(fixture(initial, catalog, dispute), 2);
    const auto& item = front(offered, "jp_choice", dispute);
    const auto context = item.at("context");
    check(context.contains("province") && item.at("place") != "", "Inheritance site named");
    check(item.at("options").at(1).at("enabled"), "Inquiry is affordable");
    const double mean = history(initial).at("income").back().at(1);
    const auto price = std::clamp(std::round(mean * 1.5), 5., 150.);
    check(item.at("income") == mean, "Price excludes the current settlement");
    check(game.advance().at("day") == offered.at("day"), "Pending choice blocks the clock");
    check(!game.answer(2).at("ok"), "Invalid option index rejected");
    auto pending = game.save();
    int ai = 0;
    for (const auto& [country, h] : pending.at("state").at("events").at("jp").items())
        if (country != tag && h.contains("history") && !h.at("history").empty()) ++ai;
    check(ai > 0, "AI resolves its own choices without player prompts");

    auto poor = pending;
    poor["state"]["countries"][tag]["treasury"] = price - 1.;
    game.restore(poor);
    auto denied = game.answer(1);
    const auto& options = front(denied, "jp_choice", dispute).at("options");
    check(options.at(0).at("enabled") && !options.at(1).at("enabled") &&
          options.at(1).at("reason") != "", "Unavailable choice refreshed with reason");
    check(treasury(denied) == price - 1. && history(game.save()) == history(pending),
          "Rejected payment does not mutate funds, history or follow-ups");

    auto loaded = game.restore(pending);
    check(front(loaded, "jp_choice", dispute) == item, "Pending preview survives JSON round-trip");
    auto resolved = game.answer(1);
    front(resolved, "jp_outcome", dispute);
    check(std::abs(treasury(loaded) - treasury(resolved) - price) < 1e-6, "Exact quoted payment");
    auto paid = game.save();
    const auto& h = history(paid);
    check(h.at("choices").at(dispute) == "B" && h.at("history").size() == 1, "Choice recorded once");
    const auto& due = h.at("due").at(0);
    check(due.at("id") == inquiry && due.at("due") == 5 && due.at("context") == context,
          "Three-month follow-up keeps the original estate");
    check(game.restore(paid).at("events") == resolved.at("events"), "Outcome persists");
    auto ack = game.answer();
    check(ack.at("events").empty() && treasury(ack) == treasury(resolved), "Dismissal never repeats costs");
    check(game.enter_month(game.save(), 4).at("events").empty(), "Global cooldown blocks early events");
    auto second = game.enter_month(game.save(), 5);
    check(front(second, "jp_choice", inquiry).at("context") == context, "Due inquiry outranks fresh pool");
    front(game.answer(0), "jp_outcome", inquiry);
    game.answer();
    auto third = game.enter_month(game.save(), 11);
    check(front(third, "jp_choice", settlement).at("context") == context, "Six-month follow-up keeps site");
    front(game.answer(1), "jp_outcome", settlement);
    game.answer();
    auto done = game.save();
    check(history(done).at("due").empty() && history(done).at("history").size() == 3, "Chain completed once");
}

void cooldown(Campaign& game, const json& initial, const json& catalog) {
    front(game.enter_month(fixture(initial, catalog, recurring), 2), "jp_choice", recurring);
    front(game.answer(0), "jp_outcome", recurring);
    game.answer();
    auto saved = game.save();
    game.restore(saved);
    auto loaded = game.save();
    const auto& h = history(loaded);
    check(h == history(saved) && h.at("cooldown").at(recurring) == 242, "Twenty-year cooldown persists");
    wc::jp_events::Catalog definitions;
    definitions.configure(catalog);
    check(!wc::jp_events::eligible_date(definitions.get(recurring), h, 1420, 241), "Cooldown exclusive before due month");
    check(wc::jp_events::eligible_date(definitions.get(recurring), h, 1420, 242), "Cooldown expires on exact month");
}

void court(Campaign& game, const json& initial, const json& catalog) {
    // Both the political stories and the new Shiba stories use the court sheets.
    for (int n : {222, 232}) {
        const auto& event = catalog.at("events").at(n - 1);
        const string id = event.at("id");
        auto offered = game.enter_month(fixture(initial, catalog, id), 2);
        const auto& choice = front(offered, "jp_choice", id);
        check(choice.at("court_art") == n - 221 && !choice.contains("shiba_art"), "Court painting in monthly draw");
        check(front(game.restore(game.save()), "jp_choice", id) == choice, "Court preview survives reload");
        auto resolved = game.answer(choice.at("options").at(0).at("enabled") ? 0 : 1);
        const auto& outcome = front(resolved, "jp_outcome", id);
        check(outcome.at("court_art") == choice.at("court_art") && !outcome.contains("shiba_art"), "Same court painting after decision");
        check(front(game.restore(game.save()), "jp_outcome", id) == outcome, "Court result survives reload");
        check(game.answer().at("events").empty(), "Dismiss court result");
    }
}
}

int main() try {
    auto catalog = read("data/events/japan_events_1400_1600.json");
    check(catalog.at("events").size() == 232, "Complete Japanese catalogue");
    for (auto& gate : catalog["selection_rules"]["monthly_gate_pct"]) gate = 100;
    Campaign game;
    auto initial = game.start(catalog);
    // A rebel occupation is hostile for pathfinding but cannot settle a
    // peace treaty. Old saves may still contain this transient countdown.
    auto occupied=initial;
    auto& w=occupied["state"];
    const string clan="JHOS";
    auto& ai=w["peace"]["ai"];
    ai["last_day"]=0;
    ai["defeated_since"][clan]={{"victor","Neutral"},{"since",0}};
    game.restore(occupied);
    check(!game.save().at("state").at("peace").at("ai").at("defeated_since").contains(clan),"Ignore obsolete rebel surrender countdown");
    w["military"]["armies"]=json::object();
    const auto seat=wc::military_detail::capital(w,clan);
    check(!seat.empty(),"AI capital exists");
    w["provinces"][seat]["controller"]="Neutral";
    w["nation"]["rebellions"][seat]={{"army_id","test"}};
    ai["defeated_since"].erase(clan);
    ai["last_day"]=-1;
    check(wc::military_detail::war(w,clan,"Neutral"),"Hostile rebels");
    auto step=wc::peace_ai_step(w,tag,1);
    check(step.at("ok") && !w.at("peace").at("ai").at("defeated_since").contains(clan),"No diplomatic surrender to rebels");
    check(wc::peace_validate_state(w).at("ok"),"Legal AI records");
    chain(game, initial, catalog);
    cooldown(game, initial, catalog);
    court(game, initial, catalog);
    std::cout << "Japan event catalogue: " << checks << " checks passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << "Japan event catalogue failed after " << checks << " checks: " << e.what() << '\n';
    return 1;
}

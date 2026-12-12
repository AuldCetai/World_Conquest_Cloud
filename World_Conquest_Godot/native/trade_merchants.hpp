#pragma once

#include <algorithm>
#include <limits>
#include <string>
#include <nlohmann/json.hpp>

namespace wc::trade_merchants {
using json = nlohmann::json;
inline constexpr long long people_per_merchant = 150000;

// agent_capacity stores the original corps size, including permanent decisions.
// Population and route occupancy are derived, never added to the saved base.
inline int capacity(const json& country) {
    const auto population = country.value("merchant_population", 0LL);
    if (population <= 0) return 0;
    const auto corps = country.find("agent_capacity");
    const auto base = corps == country.end() ? 1 : corps->value("merchant", 1);
    return static_cast<int>(std::min<long long>(std::numeric_limits<int>::max(), base + population / people_per_merchant));
}

inline int route_capacity(const json& world, const std::string& tag) {
    const auto& country = world.at("countries").at(tag);
    int slots = capacity(country);
    const auto actors = world.find("actors");
    if (actors != world.end() && actors->contains("tasks")) {
        for (const auto& task : actors->at("tasks")) {
            if (task.at("role") == "merchant" && task.at("owner") == tag) --slots;
        }
    }
    return std::max(0, slots);
}

inline void update_summary(json& country, int assigned) {
    const auto pop = country.value("merchant_population", 0LL);
    const int limit = capacity(country);
    const int routes = country.value("trade_routes_used", 0);
    auto& summary = country["agent_summary"]["merchant"];
    summary["max"] = limit;
    summary["tasks"] = assigned;
    summary["routes"] = routes;
    summary["available"] = std::max(0, limit - routes - assigned);
    summary["population"] = pop;
    summary["next_population"] = pop <= 0 ? 1LL : (pop / people_per_merchant + 1) * people_per_merchant;
}
} // namespace wc::trade_merchants

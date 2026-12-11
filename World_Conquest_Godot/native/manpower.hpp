#pragma once

#include <nlohmann/json.hpp>

namespace wc::manpower {

inline int spent_today(const nlohmann::json& country, int day) {
    const auto usage = country.find("manpower_usage");
    if (usage == country.end() || !usage->is_object() || usage->value("day", -1) != day) return 0;
    return usage->value("spent", 0);
}

inline void record_spending(nlohmann::json& country, int day, int amount) {
    if (amount <= 0) return;
    const int total = spent_today(country, day) + amount;
    country["manpower_usage"] = {{"day", day}, {"spent", total}};
}

} // namespace wc::manpower

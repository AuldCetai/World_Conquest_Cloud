#pragma once

#include <chrono>
#include <cmath>
#include "economy.hpp"

namespace wc::hud_monthly {
// Accounting observations only: never change a country or predict an outcome.
// All country openings are retained so changing the observer cannot mix tags.
inline constexpr const char* fields[] = {"treasury", "manpower", "stability", "prestige", "infamy", "corruption"};

inline json date_at(const json& world, int day) {
    using namespace std::chrono;
    const auto first = sys_days{year{world.at("start_year").get<int>()}/January/1};
    const year_month_day date{first + days{day - 1}};
    return {{"year", int(date.year())}, {"month", unsigned(date.month())}, {"day", unsigned(date.day())}};
}

inline json values(const json& world) {
    auto result = json::object();
    for (const auto& [tag, country] : world.at("countries").items()) {
        auto& row = result[tag];
        for (const auto* field : fields) row[field] = economy_detail::num(country, field);
    }
    return result;
}

inline void initialize(json& world, const std::string& origin) {
    const int day = world.at("day");
    const auto date = date_at(world, day);
    world["hud_monthly"] = {{"schema", 1}, {"opening_day", day}, {"opening_date", date},
        {"origin", origin}, {"full_month", origin != "load" && date.at("day") == 1},
        {"opening", values(world)}, {"last_closed", nullptr}};
}

// Called just after advancing the calendar, before any new day's effects. Thus
// January closes on January 31, and the February 1 payment belongs to February.
// Ordinary days do no country/province/army scan.
inline void begin_day(json& world) {
    auto& ledger = world.at("hud_monthly");
    const int day = world.at("day");
    const auto& date = world.at("date");
    const auto& opening_date = ledger.at("opening_date");
    if (date.at("year") == opening_date.at("year") && date.at("month") == opening_date.at("month")) return;
    auto closing = values(world);
    ledger["last_closed"] = {{"from_day", ledger.at("opening_day")}, {"to_day", day - 1},
        {"from_date", opening_date}, {"to_date", date_at(world, day - 1)},
        {"origin", ledger.at("origin")}, {"full_month", ledger.at("full_month")},
        {"opening", ledger.at("opening")}, {"closing", closing}};
    ledger["opening_day"] = day;
    ledger["opening_date"] = date;
    ledger["origin"] = "calendar";
    ledger["full_month"] = true;
    ledger["opening"] = std::move(closing);
}

inline bool valid_values(const json& rows, const json& countries) {
    if (!rows.is_object() || rows.size() != countries.size()) return false;
    for (const auto& [tag, country] : countries.items()) {
        if (!rows.contains(tag) || !rows.at(tag).is_object() || rows.at(tag).size() != 6) return false;
        for (const auto* field : fields) {
            const auto& row = rows.at(tag);
            if (!row.contains(field) || !row.at(field).is_number() || !std::isfinite(row.at(field).get<double>())) return false;
        }
    }
    return true;
}

inline bool valid(const json& world) {
    if (!world.contains("hud_monthly")) return true; // Explicit legacy upgrade on load.
    try {
        const auto& ledger = world.at("hud_monthly");
        const auto& countries = world.at("countries");
        if (!ledger.is_object() || ledger.at("schema") != 1 || !ledger.at("opening_day").is_number_integer() ||
            !ledger.at("full_month").is_boolean() || !ledger.at("origin").is_string()) return false;
        const int from = ledger.at("opening_day"), today = world.at("day");
        if (from < 1 || from > today || ledger.at("opening_date") != date_at(world, from)) return false;
        const auto date = date_at(world, today);
        if (ledger.at("opening_date").at("year") != date.at("year") || ledger.at("opening_date").at("month") != date.at("month")) return false;
        const auto origin = ledger.at("origin").get<std::string>();
        if (origin != "load" && origin != "campaign" && origin != "calendar") return false;
        if (ledger.at("full_month").get<bool>() && (origin == "load" || ledger.at("opening_date").at("day") != 1)) return false;
        if (!valid_values(ledger.at("opening"), countries)) return false;
        const auto& closed = ledger.at("last_closed");
        if (!closed.is_null()) {
            if (!closed.is_object() || !closed.at("from_day").is_number_integer() || !closed.at("to_day").is_number_integer() ||
                !closed.at("full_month").is_boolean() || !closed.at("origin").is_string()) return false;
            const int a = closed.at("from_day"), b = closed.at("to_day");
            if (a < 1 || a > b || b != from - 1 || ledger.at("opening_date").at("day") != 1 ||
                closed.at("from_date") != date_at(world, a) || closed.at("to_date") != date_at(world, b)) return false;
            if (closed.at("from_date").at("year") != closed.at("to_date").at("year") || closed.at("from_date").at("month") != closed.at("to_date").at("month")) return false;
            const auto source = closed.at("origin").get<std::string>();
            if (source != "load" && source != "campaign" && source != "calendar") return false;
            if (closed.at("full_month").get<bool>() && (source == "load" || closed.at("from_date").at("day") != 1)) return false;
            if (!valid_values(closed.at("opening"), countries) || !valid_values(closed.at("closing"), countries) || closed.at("closing") != ledger.at("opening")) return false;
        }
        return true;
    } catch (const json::exception&) { return false; }
}

inline json delta(const json& closing, const json& opening) {
    auto result = json::object();
    for (const auto* field : fields) {
        double change = closing.at(field).get<double>() - opening.at(field).get<double>();
        if (std::abs(change) < 1.e-9) change = 0.;
        result[field] = change;
    }
    return result;
}

inline json view(const json& world, const std::string& tag) {
    const auto& ledger = world.at("hud_monthly");
    const auto& country = world.at("countries").at(tag);
    auto current = json::object();
    for (const auto* field : fields) current[field] = economy_detail::num(country, field);
    json result = {{"country", tag}, {"current", {{"from_day", ledger.at("opening_day")}, {"to_day", world.at("day")},
        {"from_date", ledger.at("opening_date")}, {"to_date", world.at("date")}, {"origin", ledger.at("origin")},
        {"change", delta(current, ledger.at("opening").at(tag))}}}, {"last_closed", nullptr}};
    const auto& closed = ledger.at("last_closed");
    if (!closed.is_null()) {
        auto last = json::object();
        for (const auto* key : {"from_day", "to_day", "from_date", "to_date", "origin", "full_month"}) last[key] = closed.at(key);
        last["change"] = delta(closed.at("closing").at(tag), closed.at("opening").at(tag));
        result["last_closed"] = std::move(last);
    }
    const auto& report = economy_detail::object(country, "last_economy_report");
    if (report.contains("net") && report.at("net").is_number()) result["finance_settlement_net"] = report.at("net");
    return result;
}
} // namespace wc::hud_monthly

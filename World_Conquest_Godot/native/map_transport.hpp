#pragma once
#include <cstdint>
#include <string>
#include <utility>
#include <nlohmann/json.hpp>

namespace wc {
// One acknowledged background reply. Compare the final, visibility-filtered
// dictionaries, never province revisions or unfiltered world data. Always
// replace a changed dictionary in full, including a change to an empty one.
class MapTransport {
    using json = nlohmann::json;
    static constexpr const char* layers[] = {
        "visibility", "territory_owner", "territory_controller", "mine_limits",
        "settlement_development", "settlement_buildings", "road_upgrades"
    };
    json previous = json::object();
    std::uint64_t frame = 0;
public:
    void reset() { previous.clear(); }

    std::string encode(json reply, const json& request) {
        if (!request.contains("map_base") || !request.value("compact_snapshot", false) ||
            !reply.value("ok", false) || !reply.contains("visibility")) return reply.dump();

        const bool acknowledged = frame && request.at("map_base") == frame;
        auto reused = json::array();
        if (acknowledged) for (auto key : layers) {
            const auto prior = previous.find(key);
            const auto current = reply.find(key);
            if (prior != previous.end() && current != reply.end() && *prior == *current) {
                reused.push_back(key);
                reply.erase(current);
            }
        }
        if (!reused.empty()) {
            reply["map_base"] = frame;
            reply["reuse_map"] = std::move(reused);
        }
        reply["map_frame"] = ++frame;
        auto payload = reply.dump();
        for (auto key : layers) {
            const auto current = reply.find(key);
            if (current != reply.end()) previous[key] = std::move(*current);
        }
        return payload;
    }
};
} // namespace wc

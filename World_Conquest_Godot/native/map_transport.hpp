#pragma once
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <nlohmann/json.hpp>

namespace wc {
// One acknowledged background reply. Compare the final, visibility-filtered
// dictionaries, never province revisions or unfiltered world data. Older
// clients still receive every changed dictionary in full.
class MapTransport {
    using json = nlohmann::json;
    static constexpr const char* layers[] = {
        "visibility", "territory_owner", "territory_controller", "mine_limits",
        "settlement_development", "settlement_buildings", "road_upgrades", "road_voids", "historic_lanes", "ming_wall_ratings", "map_markers", "map_overlay", "weather_codes"
    };
    json previous = json::object();
    std::uint64_t frame = 0;
    // Both dictionaries are ordered. Each patch entry replaces one whole
    // province value (including nested building maps). Null means removal,
    // so a literal null value can only be sent in a full dictionary.
    static json small_delta(const json& prior,const json& current) {
        const auto& a=prior.get_ref<const json::object_t&>();
        const auto& b=current.get_ref<const json::object_t&>();
        constexpr std::size_t limit=64;
        if(a.size()>b.size()+limit || b.size()>a.size()+limit)return nullptr;
        auto patch=json::object();
        auto& changes=patch.get_ref<json::object_t&>();
        auto i=a.begin(),j=b.begin();
        while(i!=a.end() || j!=b.end()){
            if(j==b.end() || (i!=a.end() && i->first<j->first)){
                changes.emplace_hint(changes.end(),i->first,nullptr);
                ++i;
            }else{
                if(i!=a.end() && i->first==j->first){
                    const bool equal=i->second==j->second;
                    ++i;
                    if(equal){++j;continue;}
                }
                if(j->second.is_null())return nullptr;
                changes.emplace_hint(changes.end(),j->first,j->second);
                ++j;
            }
            if(changes.size()>limit)return nullptr;
        }
        return patch;
    }
public:
    void reset() { previous.clear(); }

    std::string encode(json reply, const json& request) {
        // The full start/load/event snapshot can serve as the first base.
        // Always send the whole map here, even if an old frame was supplied.
        const bool prime = request.value("prime_map", false);
        if ((!prime && (!request.contains("map_base") || !request.value("compact_snapshot", false))) ||
            !reply.value("ok", false) || !reply.contains("visibility")) return reply.dump();

        const bool acknowledged = !prime && frame && request.at("map_base") == frame;
        const bool allow_delta=acknowledged && request.value("map_delta",false);
        auto reused = json::array();
        auto patches = json::object();
        for (auto key : layers) {
            const auto prior = previous.find(key);
            const auto current = reply.find(key);
            if (current == reply.end()) {
                if(prior!=previous.end())previous.erase(prior);
                continue;
            }
            if(!acknowledged || prior==previous.end())continue;
            // The mode and its colour dictionary form one unit. Only clients
            // that negotiate map deltas retain this optional overlay.
            const bool overlay = std::string_view(key) == "map_overlay";
            if((overlay || std::string_view(key)=="weather_codes") && !allow_delta)continue;
            if (*prior == *current) {
                reused.push_back(key);
                reply.erase(current);
            } else if(allow_delta && !overlay && prior->is_object() && current->is_object()) {
                auto patch=small_delta(*prior,*current);
                if(patch.is_null())continue;
                patches[key]=std::move(patch);
                *prior=std::move(*current);
                reply.erase(current);
            }
        }
        if (!reused.empty() || !patches.empty()) reply["map_base"] = frame;
        if (!reused.empty()) reply["reuse_map"] = std::move(reused);
        if (!patches.empty()) reply["map_delta"] = std::move(patches);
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

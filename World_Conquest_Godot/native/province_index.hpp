#pragma once

#include <map>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>

namespace wc {

using ProvinceIds = std::vector<std::string>;

inline const std::string& province_owner(const nlohmann::json& province) {
    static const std::string neutral = "Neutral";
    const auto owner = province.find("owner");
    return owner != province.end() && owner->is_string() ? owner->get_ref<const std::string&>() : neutral;
}

// IDs follow the original world object order, including for AI tie breaks.
inline ProvinceIds owned_province_ids(const nlohmann::json& provinces, const std::string& tag) {
    ProvinceIds ids;
    for (const auto& entry : provinces.items())
        if (province_owner(entry.value()) == tag) ids.push_back(entry.key());
    return ids;
}

class ProvinceOwners {
    std::map<std::string, ProvinceIds> by_owner_;
public:
    explicit ProvinceOwners(const nlohmann::json& provinces) {
        for (const auto& entry : provinces.items())
            by_owner_[province_owner(entry.value())].push_back(entry.key());
    }

    const ProvinceIds& owned(const std::string& tag) const {
        static const ProvinceIds empty;
        const auto it = by_owner_.find(tag);
        return it == by_owner_.end() ? empty : it->second;
    }
};

} // namespace wc

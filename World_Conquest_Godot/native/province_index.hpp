#pragma once

#include <map>
#include <set>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>

namespace wc {

using ProvinceIds = std::vector<std::string>;
using Holdings = std::map<std::string, ProvinceIds>;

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
    Holdings by_owner_;
public:
    explicit ProvinceOwners(const nlohmann::json& provinces,const std::set<std::string>* due=nullptr,
                            std::set<std::string>* active=nullptr,bool gather_all=false) {
        for (const auto& entry : provinces.items()) {
            const auto& owner=province_owner(entry.value());
            const bool scheduled=!due || due->count(owner);
            if(scheduled || gather_all) by_owner_[owner].push_back(entry.key());
            if(scheduled && active && entry.value().at("habitable").get<bool>()) active->insert(owner);
        }
    }

    // A partially collected index must never be used to disprove contact.
    const Holdings& entries() const { return by_owner_; }

    const ProvinceIds& owned(const std::string& tag) const {
        static const ProvinceIds empty;
        const auto it = by_owner_.find(tag);
        return it == by_owner_.end() ? empty : it->second;
    }
};

} // namespace wc

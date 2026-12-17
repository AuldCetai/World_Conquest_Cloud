#pragma once
#include <nlohmann/json.hpp>
#include <string>
#include <algorithm>
namespace wc {
inline bool is_military_subject(const std::string& kind){return kind=="vassal"||kind=="personal_union";}
inline bool meets_values(const nlohmann::json& country,const nlohmann::json& spec){
    const auto values=country.value("values",nlohmann::json::object());
    const auto requirements=spec.value("requires_values",nlohmann::json::object());
    if(!country.value("ignore_values_requirements",false))for(const auto& item:requirements.items()){
        if(!item.value().is_number()||!values.contains(item.key())||!values[item.key()].is_number())return false;
        const double required=item.value().get<double>(),actual=values[item.key()].get<double>();
        if(required < -5||required>5||(required>=0?actual<required:actual>required))return false;
    }
    if(spec.contains("government_types")){const auto kind=country.value("government_type",std::string{});if(std::find(spec["government_types"].begin(),spec["government_types"].end(),kind)==spec["government_types"].end())return false;}
    return true;
}
}

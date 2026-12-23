#pragma once
#include <nlohmann/json.hpp>
#include <set>
#include <string>
namespace wc {
// Dependency-free ledger cleanup shared by player and AI insolvency. Hiring
// contracts return to their existing pool, including paid/promise ronin.
inline void bankruptcy_forces(nlohmann::json& w,const std::string& tag){
    using json=nlohmann::json;
    std::set<std::string> companies;
    auto& pool=w["ronin_court"]["companies"];
    if(pool.is_object())for(auto& [id,c]:pool.items())if(c.value("employer",std::string{})==tag){
        companies.insert(id);c["regiments"]=json::array();c["employer"]="";c["contract"]="";c["deadline_month"]=-1;
    }
    for(auto& [id,a]:w["military"]["armies"].items()){
        if(a.value("owner",std::string{})!=tag)continue;
        json kept=json::array();bool removed=false;int men=0;
        json composition={{"infantry",0},{"cavalry",0},{"artillery",0}};
        for(const auto& r:a["regiments"]){
            const auto company=r.value("ronin_company",std::string{});
            if(companies.count(company)||a.value("mercenary",false)||r.value("mercenary",false)){
                removed=true;if(companies.count(company)&&r.value("men",0)>0)pool[company]["regiments"].push_back(r);
            }else{kept.push_back(r);if(r.value("men",0)>0){men+=r.value("men",0);const auto unit=r.value("unit",std::string{});composition[unit]=composition.value(unit,0)+1;}}
        }
        if(!removed)continue;
        a["regiments"]=std::move(kept);a["men"]=men;a["composition"]=std::move(composition);
        const auto general=a.value("general_id",std::string{});
        bool hired_general=false;for(const auto& company:companies)hired_general|=pool[company].value("leader",std::string{})==general;
        if(men==0||hired_general){a.erase("general_id");a["leader_skills"]={{"fire",0},{"shock",0},{"maneuver",0},{"siege",0}};w["nation"]["assignments"].erase(id);}
        if(men==0){a["status"]="disbanded";a.erase("movement");}
    }
}
}

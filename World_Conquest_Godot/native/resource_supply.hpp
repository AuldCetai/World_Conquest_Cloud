#pragma once
#include "economy.hpp"

namespace wc::resource_supply {
struct Output { double iron=0.,saltpeter=0.,horses=0.; };
inline double staffed_levels(const json& p,const json& rules,const json& labor,const std::string& building) {
    using namespace economy_detail;
    const auto& spec=object(object(rules,"buildings"),building);
    const auto group=str(spec,"workforce","rural");
    const double required=num(labor,group);
    const double ratio=num(spec,"workers")>0 && required>0
        ? std::clamp(workforce_available(p,group)/required,0.,1.) : 1.;
    return num(object(p,"buildings"),building)*ratio;
}
inline Output monthly(const json& p,const json& rules) {
    using namespace economy_detail;
    if(!habitable(p)||owner(p)=="Neutral"||!controlled(p))return {};
    const auto labor=labor_used(p,rules);
    const auto good=str(p,"resource","");
    const auto extract=[](double base,double levels){return base*(1.+.1*levels)+.01*levels;};
    return {extract(good=="iron"?2.:0.,staffed_levels(p,rules,labor,"Mine")),
            extract(good=="saltpeter"?num(p,"saltpeter_value",1.5):0.,staffed_levels(p,rules,labor,"Nitrary")),
            extract(good=="livestock"?2.:0.,staffed_levels(p,rules,labor,"Pasture"))};
}
} // namespace wc::resource_supply

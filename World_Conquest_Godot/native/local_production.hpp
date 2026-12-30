#pragma once
#include "economy.hpp"
namespace wc::local_production {
// The value economy accounts for civilian output in gold, not invented physical
// stock. Keep those amounts distinct from actual iron/saltpeter supply units.
inline json view(const json& p,const json& rules,const json& technology) {
    using namespace economy_detail;
    json out=json::array();if(!habitable(p)||owner(p)=="Neutral")return out;
    const auto labor=labor_used(p,rules);
    const std::map<std::string,std::string> goods={{"Farm","food"},{"Irrigated Rice","food"},{"Lumber Camp","wood"},{"Fishery","fish"},{"Smithy","tools"},{"Weavery","cloth"},{"Paper Mill","paper"},{"Porcelain Kiln","porcelain"},{"Luxury Weavery","fine_cloth"},{"Glassworks","glass"},{"Jeweler","jewelry"},{"Wineyard","wine"},{"Harbor","fish"}};
    std::map<std::string,double> values;
    const double factor=controlled(p)?systems::effect(p,"production")*std::clamp(num(p,"authority",100.)/100.,0.,1.):0.;
    for(const auto& [building,level]:levels(p).items()) {
        const auto& spec=object(object(rules,"buildings"),building);
        const auto group=str(spec,"workforce","urban");const auto required=num(labor,group);
        const double staffing=num(spec,"workers")>0&&required>0?std::min(1.,workforce_available(p,group)/required):1.;
        const auto good=building=="Mine"?str(p,"resource","stone"):goods.contains(building)?goods.at(building):"";
        if(!good.empty()&&num(spec,"output")>0)values[good]+=num(level)*staffing*num(spec,"output")*production_factor(technology,p,building,spec)*factor;
    }
    for(const auto& [good,amount]:values)out.push_back({{"good",good},{"amount",economy_money(amount)},{"unit","gold/month"}});
    const double active=controlled(p)?1.:0.;
    const auto& mine=object(object(rules,"buildings"),"Mine");const auto kind=str(mine,"workforce","rural");const auto needed=num(labor,kind);const double staffing=num(mine,"workers")>0&&needed>0?std::min(1.,workforce_available(p,kind)/needed):1.;
    const double iron=(str(p,"resource")=="iron"?2.:0.)+.1*num(object(p,"buildings"),"Mine")*staffing;
    const double salt=num(p,"saltpeter_value")*(1.+.5*num(object(p,"buildings"),"Mine")*staffing);
    if(iron>0)out.push_back({{"good","iron"},{"amount",iron*active},{"unit","supply/month"}});
    if(salt>0)out.push_back({{"good","saltpeter"},{"amount",salt*active},{"unit","supply/month"}});
    return out;
}
}

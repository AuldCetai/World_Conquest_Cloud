// Included inside wc::military_detail. A short-lived search is shared by
// units of the same country. Never persist reachability across captures.
struct SupplyLine {
    double ratio=0.;
    int links=0;
    int improved=0;
    std::string capital_id;
    bool off_road=false;
    double morale_gain()const{return ratio>0.? .02*ratio : .003;}
    double rate()const{return ratio*3.;}
    json view()const{
        return {{"capital",capital_id},{"connected",ratio>0.},{"links",links},{"improved",improved},
                {"efficiency",ratio},{"morale_gain",morale_gain()},{"replacement_rate",rate()}};
    }
};
class SupplyAtlas {
    std::map<std::string,std::map<std::string,SupplyLine>> networks;
public:
    SupplyLine line(const json& w,const std::string& tag,const std::string& dest){
        auto& table=networks[tag];
        if(table.empty()){
            const auto city=capital(w,tag);
            const auto& ps=object(w,"provinces");
            if(city.empty() || controller(object(ps,city))!=tag) {
                table[""]={0.,0,0,city};
                return table.at("");
            }
            const auto& home=ps.at(city);
            if(dest==city) {
                // A garrison at the capital needs no network traversal. Leave
                // the table empty so a later remote query still builds it.
                const auto& country=object(object(w,"countries"),tag);
                const double factor=1.+.01*real(object(country,"jp_tech_effects"),"supply_capacity_pct");
                return {japan_roads::delivery(home)*factor,0,japan_roads::level(home)>0?1:0,city};
            }
            table[""]={0.,0,0,city};
            std::map<std::string,bool> passage;
            table[city]={japan_roads::delivery(home),0,japan_roads::level(home)>0?1:0,city};
            using Step=std::pair<double,std::string>;
            std::priority_queue<Step,std::vector<Step>,std::greater<Step>> open;
            std::map<std::string,double> costs;
            costs[city]=0.;
            open.emplace(0.,city);
            while(!open.empty()){
                const auto [cost,id]=open.top();
                open.pop();
                if(cost>costs.at(id))continue;
                const auto& source=ps.at(id);
                const double outgoing=japan_roads::delivery(source);
                for(const auto& road:travel_neighbors(source)){
                    if(!road.is_string())continue;
                    const auto& neighbor=road.get_ref<const std::string&>();
                    const auto& p=object(ps,neighbor);
                    const auto host=controller(p);
                    if(p.empty() || !land(p))continue;
                    if(host!=tag) {
                        auto [entry,added]=passage.try_emplace(host);
                        if(added)entry->second=!neutral(host)&&!war(w,tag,host)&&access(w,tag,host);
                        if(!entry->second)continue;
                    }
                    const double ferry=japan_roads::ferry_cost(source,neighbor,p);
                    const bool off_road=ferry>0. || !japan_roads::settled(source) || !japan_roads::settled(p);
                    const double candidate=cost+(off_road?std::max(1.,ferry):.5/outgoing+.5/japan_roads::delivery(p));
                    if(costs.count(neighbor) && candidate>=costs[neighbor]-1e-8)continue;
                    costs[neighbor]=candidate;
                    const auto& prev=table.at(id);
                    const int hops=prev.links+1;
                    // End-to-end capacity is a harmonic mean: a dirt stretch
                    // remains a bottleneck even when the last mile is excellent.
                    const double strength=hops/candidate/(1.+.055*(hops-1));
                    // Count each upgraded district only when the route actually uses
                    // its roads, including the first road after a sea crossing.
                    int improved=prev.improved;
                    if(off_road){
                        if(prev.links==0)improved=0;
                    }else{
                        if(prev.off_road && japan_roads::level(source)>0)++improved;
                        if(japan_roads::level(p)>0)++improved;
                    }
                    table[neighbor]={strength,hops,improved,city,off_road};
                    open.emplace(candidate,neighbor);
                }
            }
        }
        auto it=table.find(dest);
        auto result=it==table.end()?table.at(""):it->second;
        if(result.ratio>0.){
            const auto& country=object(object(w,"countries"),tag);
            result.ratio*=1.+.01*real(object(country,"jp_tech_effects"),"supply_capacity_pct");
        }
        return result;
    }
};
inline int japan_missing(const json& a){
    int missing=0;
    for(const auto& r:array(a,"regiments"))if(number(r,"men")>0&&manpower::peasant(r))missing+=std::max(0,manpower::regiment_capacity(r)-number(r,"men"));
    return missing;
}
inline void japan_rest(json& w,json& army,SupplyAtlas& atlas){
    const auto tag=str(army,"owner");
    const bool replacing=army.value("request_replacements",false);
    if(!replacing && morale(army)>=1.)return;
    const auto line=atlas.line(w,tag,str(army,"province"));
    auto& country=w["countries"][tag];
    int budget=0,per=0;
    if(replacing && number(object(w,"date"),"day")==1 && replacement_home(w,army) && line.ratio>0.){
        const double raw=30.*line.rate()+real(army,"replacement_credit");
        per=static_cast<int>(raw);
        for(const auto& r:army["regiments"])if(number(r,"men")>0&&manpower::peasant(r))
            budget+=std::min(per,std::max(0,manpower::regiment_capacity(r)-number(r,"men")));
        budget=std::min(budget,number(country,"manpower"));
        army["replacement_credit"]=raw-std::floor(raw);
        if(budget>0){
            const double cost=state_finance::price(w,tag,budget*.01);
            if(real(country,"treasury")>=cost){
                country["treasury"]=state_finance::money(real(country,"treasury")-cost);
                country["manpower"]=number(country,"manpower")-budget;
                manpower::record_spending(country,day(w),budget);
            }else budget=0;
        }
    }
    const int available=budget;
    for(auto& regiment:army["regiments"])if(number(regiment,"men")>0){
        regiment["morale"]=std::min(1.,real(regiment,"morale",1.)+line.morale_gain());
        if(budget>0&&manpower::peasant(regiment)){
            const int n=std::min({budget,per,std::max(0,manpower::regiment_capacity(regiment)-number(regiment,"men"))});
            regiment["men"]=number(regiment,"men")+n;
            budget-=n;
        }
    }
    if(available>0)update(army);
    if(replacing && !japan_missing(army)){
        army.erase("request_replacements");
        army.erase("replacement_credit");
    }
}

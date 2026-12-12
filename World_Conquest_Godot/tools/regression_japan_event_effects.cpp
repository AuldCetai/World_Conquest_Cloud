#include "../native/japan_event_effects.hpp"
#include <fstream>
#include <iostream>

using wc::json;
namespace fx=wc::jp_effects;
static int checks=0;
static void check(bool passed,const char* note){
    if(!passed)throw std::runtime_error(note);
    ++checks;
}
static json read(const char* file){
    std::ifstream input(file);
    return json::parse(input);
}
static json effect(const char* kind,double value,const char* ref="",int duration=0){
    return {{"kind",kind},{"value",value},{"reference",ref},{"duration_months",duration}};
}
static json fixture(){
    json world={{"id","japan_1400"},{"day",1},{"player_tag","A"},{"date",{{"year",1500},{"month",1},{"day",1}}}};
    world["countries"]["A"]={{"treasury",40.},{"stability",99.},{"manpower",50},{"manpower_capacity",1200},
        {"estates",{{"nobility",{{"loyalty",1.}}}}},{"technologies",json::array()},
        {"jp_research",{{"progress",json::object()},{"active",""},{"points",0.},{"sponsor","court"}}}};
    for(const auto* province:{"a","b"}){
        world["provinces"][province]={{"owner","A"},{"controller","A"},{"urban",2000},{"rural",8000},{"habitable",true},
            {"terrain","Plains"},{"resource","iron"},{"market",province},{"buildings",json::object()}};
    }
    return world;
}
int main()try{
    auto economy=read("data/content/trade_type_1.json");
    wc::economy_japan_buildings(economy);
    wc::japan_tech::Catalog catalog;
    catalog.configure({{"japan_technologies",read("data/content/japan_technologies.json").at("entries")}},true);
    const fx::Scope scope(economy,catalog);
    auto w=fixture();
    auto& c=w.at("countries").at("A");
    auto& a=w.at("provinces").at("a");
    auto& b=w.at("provinces").at("b");
    const json context={{"province","a"},{"destination","b"}};
    auto grant=[&](const json& items){
        check(fx::can_apply(w,"A",items,context,20.),"effect allowed");
        return fx::apply(w,"A",items,context,20.,"E",5);
    };
    check(fx::gold(effect("gold_fixed",-125),1)==-125,"fixed cost");
    check(fx::gold(effect("gold_months",.5),0.)==5,"minimum reward");
    check(fx::gold(effect("gold_months",-2),120.)==-150,"maximum charge");
    check(fx::gold(effect("gold_months",-1.5),25.)==-38,"half rounds away from zero");
    auto before=w;
    const auto unaffordable=json::array({effect("stability",-4),effect("gold_months",-3.)});
    check(!fx::can_apply(w,"A",unaffordable,context,20.),"upfront cost enforced");
    fx::apply(w,"A",unaffordable,context,20.,"E",5);
    check(w==before,"no partial changes on invalid option");
    grant(json::array({effect("gold_fixed",-30),effect("gold_months",.5),effect("stability",4),effect("nobility_loyalty",-2)}));
    check(c["treasury"]==20 && c["stability"]==100 && fx::nobility(c)["loyalty"]==0,"money and scale bounds");
    fx::apply(w,"A",json::array({effect("gold_fixed",-50)}),context,0.,"E",5,true);
    check(c["treasury"]==0,"unexpected loss creates no debt");
    grant(json::array({effect("manpower_fixed",-200),effect("manpower_pct",2)}));
    check(c["manpower"]==0 && a["rural"]==8000,"small percentage grant rounds to zero");
    grant(json::array({effect("manpower_pct",5),effect("manpower_fixed",73)}));
    check(c["manpower"]==173,"percent of capacity rounds to 100 and fixed personnel stay exact");
    grant(json::array({effect("manpower_fixed",2000)}));
    check(c["manpower"]==1200,"reserve upper bound");
    const auto transfer=json::array({effect("population_transfer_pct",.5)});
    check(!fx::can_apply(w,"A",transfer,{{"province","a"},{"destination","a"}},0.),"no transfer to self");
    b["owner"]="B";
    check(!fx::can_apply(w,"A",transfer,context,0.),"no foreign destination");
    b["owner"]="A";
    // A fully worked province retains its buildings while the workforce
    // drops. Booked jobs survive and further demand remains prohibited.
    a["buildings"]={{"Farm",8},{"Smithy",19}};
    w["building_projects"]["a"]["Smithy"]=json::object();
    const auto full=wc::province_economy(a,economy);
    grant(transfer);
    const auto partial=wc::province_economy(a,economy);
    check(a.at("jp_vacancies").at("urban")==20 && a.at("jp_vacancies").at("rural")==80,"vacancies include reservations");
    check(partial.at("gross")<full.at("gross") && partial.at("operating")==full.at("operating"),"staff shortage affects production, not building upkeep");
    check(wc::valid_labor(a,partial.at("labor"),"rural",true) && !wc::valid_labor(a,partial.at("labor"),"rural",false),"only Japan can record temporary labor shortages");
    check(!wc::valid_labor(a,{{"rural",9000}},"rural",true) && !wc::economy_workforce_message(w,economy,"a","Farm").empty(),"no overbooking");
    w.erase("building_projects");
    a["buildings"]=json::object();
    wc::japan_record_vacancies(w,economy,"a");
    check(!a.contains("jp_vacancies"),"vacancy cleared");
    check(wc::systems::population(a)==9900 && wc::systems::population(b)==10100,"half-hundred rounded once");
    check(a["urban"]==1980 && b["urban"]==2020,"urban balance");
    grant(json::array({effect("population_pct",-.2)}));
    check(wc::systems::population(a)==9900,"small losses can round to zero");
    grant(json::array({effect("population_pct",-100)}));
    check(wc::systems::population(a)==100,"last hundred protected");
    a["urban"]=2000;a["rural"]=8000;
    grant(json::array({effect("research_points",600)}));
    check(c["jp_research"]["points"]==600 && c["technologies"].empty(),"research stays in the bank");
    const char* innovation="JP_INV_AGR_03A";
    check(!fx::innovation_allowed(w,"A",innovation),"parent needed");
    c["technologies"].push_back("JP_AGR_03");
    w["date"]["year"]=1400;
    check(!fx::innovation_allowed(w,"A",innovation),"year required");
    w["date"]["year"]=1500;
    grant(json::array({effect("innovation_unlock",0,innovation)}));
    check(!fx::innovation_allowed(w,"A",innovation) && c["jp_tech_effects"]["agriculture_output_pct"]==3,"innovation grants effects once");
    check(!fx::building_allowed(w,"A","a","gunsmith"),"matchlock prerequisite");
    c["technologies"].push_back("JP_MIL_07");
    grant(json::array({effect("building_level",1,"gunsmith")}));
    check(a["buildings"]["Gunsmith"]==1 && c["treasury"]==0,"free level pays no second construction cost");
    a["buildings"]["Gunsmith"]=3;
    check(!fx::building_allowed(w,"A","a","gunsmith"),"cap checked");
    check(!fx::building_allowed(w,"A","a","fishery"),"inland site blocked");
    a["rural"]=0;
    check(!fx::building_allowed(w,"A","a","farm"),"workers checked");
    a["rural"]=8000;
    grant(json::array({effect("building_level",1,"fort")}));
    check(!fx::building_allowed(w,"A","a","fort"),"one fort per province");
    grant(json::array({effect("building_level",-1,"fort")}));
    check(!a["buildings"].contains("Fort") && !fx::building_allowed(w,"A","a","fort",-1),"no phantom removals");
    const int base=wc::military_detail::force_capacity(w,"A");
    auto rate=[&](){return wc::economy_detail::trade_rate(wc::economy_model(w,economy),"A");};
    const double normal=rate();
    grant(json::array({effect("trade_bonus_pp",2,"",12),effect("army_limit_flat",300,"",12)}));
    check(std::abs(rate()-normal-.02)<1e-8 && c["army_capacity"]==base+300,"live trade and capacity");
    fx::apply(w,"A",json::array({effect("trade_bonus_pp",3,"",12)}),context,0.,"E",8);
    fx::apply(w,"A",json::array({effect("trade_bonus_pp",-1,"",12),effect("army_limit_flat",-100,"",12)}),context,0.,"F",6);
    check(std::abs(rate()-normal-.02)<1e-8 && c["army_capacity"]==base+200,"same source refresh, others stack");
    {
        const wc::military_detail::CapitalScope index(w);
        check(wc::military_detail::force_capacity(w,"A")==base+200 && wc::economy_army_capacity(w,economy,"A")==base+200,"AI and economy see limit");
    }
    auto restored=json::parse(w.dump());
    fx::expire(restored,17);
    check(restored["countries"]["A"]["army_capacity"]==base-100,"saved modifier expires independently");
    fx::expire(w,18);
    check(std::abs(rate()-normal-.03)<1e-8 && c["army_capacity"]==base,"replacement retains refreshed expiry");
    fx::expire(w,20);
    check(!c.contains("jp_event_modifiers") && std::abs(rate()-normal)<1e-8,"automatic expiry");
    w["id"]="world_1400";
    check(!fx::can_apply(w,"A",transfer,context,10.),"Japan only");
    std::cout<<"PASS "<<checks<<" Japan event effect checks\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<checks<<": "<<e.what()<<"\n";return 1;}

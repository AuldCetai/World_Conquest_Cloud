// Run from the game directory after compiling with the native test toolchain.
#include "native_test_support.hpp"
#include <array>

namespace ed = wc::economy_detail;
using std::string;

struct Grade {
    const char* name;
    const char* example;
    int farms, vineyards, stone, ore, opening;
};
static constexpr Grade grades[] = {
    {"Lowlands","JPN-000184",35,5,0,5,0},
    {"Foothills","JPN-000356",29,4,0,7,0},
    {"Uplands","JPN-000164",23,3,8,10,1},
    {"High mountains","JPN-000405",17,2,12,14,3}
};

static void campaign(const json& cfg) {
    auto input=rules();
    input["command"]="start";
    wc::Simulation game;
    check(game.request(input).at("ok"),"Japan starts");
    auto save=game.request({{"command","save"}});
    auto& w=save.at("state");
    std::array<int,4> count{},farms{},mines{},quarries{};
    for (const auto& [id,p]:w.at("provinces").items()) {
        const auto& b=p.at("buildings");
        if (!p.at("habitable")) {
            check(!b.contains("Mine") && !b.contains("Farm"),"No farms or mines in water or impassable terrain");
            continue;
        }
        const auto site=wc::japan_land_site(p,id);
        check(site.name!=nullptr,"All inhabited provinces have a survey");
        if(id=="JPN-000500" || id=="JPN-000656") {
            check(site.mines==0 && !b.contains("Mine") && b.at("Farm")<=site.farms,"Tiny islets have no extraction footprint");
            continue;
        }
        int i=0;
        while (i<4 && string(grades[i].name)!=site.name) ++i;
        check(i<4,"Known landform");
        const auto& g=grades[i];
        const int farm=b.at("Farm"),mine=b.value("Mine",0),rural=p.at("rural");
        check(mine==g.opening && farm==rural/1000-mine-int(mine>0),"One free crew at a newly mined site");
        check(farm<=site.farms && mine<=site.mines,"Opening inventory within local limits");
        check(wc::labor_used(p,cfg).at("rural")==rural-(mine?1000:0),"Opening workforce balanced");
        check(b.at("Smithy")==ed::integer(p,"urban")/200,"Urban jobs unchanged");
        check(p.at("resource")==input.at("map").at("provinces").at(id).at("resource"),"Keep original trade good");
        ++count[i]; farms[i]+=farm; mines[i]+=mine; quarries[i]+=site.quarry;
    }
    for (int i=0;i<4;++i)
        std::cout<<grades[i].name<<": "<<count[i]<<" provinces, "<<farms[i]<<" farms, "<<mines[i]
                 <<" mines, "<<quarries[i]<<" secondary stone sites\n";
    check(count==std::array<int,4>{108,146,119,119},"Land survey coverage by grade");

    // Load pre-survey stock plus a paid Farm project that exceeds today's cap.
    const string id="JPN-000359";
    auto& p=w.at("provinces").at(id);
    check(p.at("owner")=="JASH" && p.at("buildings").value("Mine",0)==3,"Mountain fixture");
    p["buildings"].erase("Mine");
    p["buildings"]["Farm"]=ed::integer(p,"rural")/1000-1;
    const auto built=p.at("buildings");
    auto& queue=w["building_projects"][id];
    queue={{"Farm",{{"owner","JASH"},{"progress",9},{"days",10},{"start_day",1},{"last_day",10}}}};
    input["command"]="load";
    input["save_json"]=save.dump();
    check(game.request(input).at("ok"),"Legacy above-limit campaign loads");
    auto restored=game.request({{"command","save"}}).at("state");
    auto& province=restored.at("provinces").at(id);
    check(province.at("buildings")==built && restored.at("building_projects").at(id)==queue,
          "Restore never reseeds old levels or erases paid construction");
    wc::construction_advance(restored,cfg,11);
    check(province.at("buildings").at("Farm")==ed::integer(built,"Farm")+1,"Paid project completes");
    const auto quote=wc::construction_previews(restored,cfg,province,id,"JASH",input.at("construction_rules")).at("Farm");
    check(!quote.at("can_build") && ed::integer(quote,"built")>ed::integer(quote,"max_level"),
          "Legacy excess is visible but cannot grow further");
    check(wc::construction_removal_blocker(restored,id,"Farm","JASH").empty(),"Legacy excess can be removed");
}

static void boundaries(const json& cfg,const json& clock,const Grade& g) {
    const string id=g.example;
    json w={{"id","japan_1400"},{"day",1},{"player_tag","A"}};
    w["countries"]["A"]={{"treasury",5000},{"capital",id}};
    auto& p=w["provinces"][id];
    p={{"owner","A"},{"terrain",id=="JPN-000184"?"Plains":"Hills"},{"habitable",true},
       {"vegetation","Forest"},{"resource","wood"},{"development",{{"Agriculture",0}}}};
    wc::seed_economy(w,cfg,true);
    auto preview=[&](const string& b){return wc::construction_previews(w,cfg,p,id,"A",clock).at(b);};
    auto grant=[&](const string& b){return wc::construction_check(w,cfg,id,b,"A",clock,true).at("ok").get<bool>();};
    auto view=preview("Mine");
    check(view.at("landform")==g.name && view.at("max_level")==g.stone,"Quarry cap by relief");
    check(view.at("trade_good")=="wood" && view.value("secondary_deposit","")==string(g.stone?"stone":""),
          "Only rocky provinces gain secondary stone");
    check(view.at("can_build")==bool(g.stone) && grant("Mine")==bool(g.stone),"Deposit check applies to grants");
    if (g.stone) {
        check(view.at("free_workers")==1000 && view.at("built")==g.opening,"Initial mine quote");
        auto job=wc::construction_start_ready(w,cfg,id,"Mine","A",1,clock);
        check(job.at("ok") && job.at("cost")==view.at("cost"),"Start at quoted cost");
        auto queued=preview("Mine");
        check(!queued.at("can_build") && queued.at("queued")==1 && queued.at("free_workers")==0,
              "Reserved crew not available for a second project");
        check(!grant("Mine") && !grant("Farm"),"No duplicate or overbooked event grants");
        for (int day=2;day<=1+ed::integer(job,"days");++day) wc::construction_advance(w,cfg,day);
        check(preview("Mine").at("built")==g.opening+1,"Completion adds exactly one mine");
    }
    p["rural"]=100000;
    p["resource"]="iron";
    view=preview("Mine");
    check(view.at("max_level")==g.ore && view.at("trade_good")=="iron" && !view.contains("secondary_deposit"),
          "Ore expands mine capacity without secondary stone");
    check(!grant("Wineyard"),"Slope alone cannot satisfy vineyard requirements");
    for (const string b:{"Farm","Mine","Wineyard"}) {
        if (b=="Wineyard") p["resource"]="fruit";
        const int cap=b=="Farm"?g.farms:b=="Mine"?g.ore:g.vineyards;
        p["buildings"][b]=cap-1;
        const auto last=preview(b);
        check(last.at("max_level")==cap && last.at("can_build") && grant(b),"Final legal level is available");
        p["buildings"][b]=cap;
        const auto full=preview(b);
        check(!full.at("can_build") && !grant(b) && ed::str(full,"reason","").find(g.name)!=string::npos,
              "Terrain cap applies equally to previews and grants");
    }
    p["development"]["Agriculture"]=1;
    check(grant("Farm") && preview("Farm").at("max_level")==g.farms+1,"Agricultural development opens land");
    p["development"]["Agriculture"]=9;
    p["vegetation"]="Farmlands";
    check(preview("Farm").at("max_level")==std::min(40,g.farms+7) && preview("Farm").at("farm_expansion")==0,
          "Development and farmland bonuses saturate");
}

int main() try {
    const auto raw=read("data/content/trade_type_1.json");
    auto cfg=raw;
    wc::economy_japan_buildings(cfg);
    const auto clock=read("data/content/construction.json");
    campaign(cfg);
    for (const auto& g:grades) boundaries(cfg,clock,g);
    for (const string scenario:{"world_1400","north_america","japan_1400"}) {
        const bool japan=scenario=="japan_1400";
        const string id=japan?"CUSTOM":"JPN-000405";
        json w={{"id",scenario}};
        auto& p=w["provinces"][id];
        p={{"owner","A"},{"habitable",true},{"terrain","Mountains"},{"resource","wood"}};
        w["countries"]["A"]={{"treasury",5000}};
        const auto& config=japan?cfg:raw;
        wc::seed_economy(w,config,true);
        check(p["buildings"]["Farm"]==20 && !p["buildings"].contains("Mine"),"Unsurveyed starts unchanged");
        p["rural"]=60000;
        const auto offer=wc::construction_previews(w,config,p,id,"A",clock);
        check(!offer.at("Farm").contains("landform") && offer.at("Farm").at("can_build"),"No foreign farm caps");
        check(offer.at("Mine").at("can_build")==!japan,"Unsurveyed deposits retain original rules");
    }
    std::cout<<"Japan land use: "<<checks<<" checks passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}

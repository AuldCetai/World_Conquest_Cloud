#include "native_test_support.hpp"
int main() try {
    json p = {{"owner","TEST"},{"habitable",true},{"urban",2000},{"rural",20000},
        {"demographics",{{"cultures",{{"Local",80},{"Uninhabited",20}}},
                         {"social_profile",{{"elite_share",.015},{"nomad_share",.25}}}}}};
    wc::refresh_social_status(p);
    auto counts=p["demographics"]["social_counts"];
    check(counts["Elite"]==330 && counts["Nomads"]==5500,"elite and nomad counts use total population");
    long long total=0;for(const auto& n:counts)total+=n.get<long long>();
    check(total==22000 && p["urban"]==2000 && p["rural"]==20000,"exclusive statuses conserve population and settlement/workforce inputs");
    check(p["demographics"]["cultures"]==json{{"Local",100.0}},"placeholder culture removed and remaining share normalized");
    p["owner"]="Neutral";wc::refresh_social_status(p);
    check(p["demographics"]["social_groups"]["Nomads"]==100 && p["demographics"]["social_counts"]["Elite"]==0,"neutral inhabited population is entirely nomadic");
    p["owner"]="TEST";wc::refresh_social_status(p);
    check(p["demographics"]["social_counts"]==counts,"ownership transition restores authored social partition");
    p["urban"]=0;p["rural"]=0;wc::refresh_social_status(p);
    check(p["demographics"]["social_counts"]["Elite"]==0,"empty provinces do not invent elites");
    p["urban"]=11;p["rural"]=90;wc::refresh_social_status(p);
    check(p["demographics"]["social_counts"]["Elite"]==1,"integer rounding never exceeds 1.5 percent elite");
    for (const auto* campaign:{"world_1400","north_america","japan_1400"}) {
        auto input=rules();input["command"]="start";input["map"]=read(std::string("data/scenarios/")+campaign+"/map.json");
        if(std::string(campaign)!="japan_1400") input["country"]=input["map"]["country_order"][0];
        wc::Simulation sim;check(sim.request(input).at("ok"),"maintained campaign starts with social model");
        auto saved=sim.request({{"command","save"}});auto& world=saved["state"];
        bool valid=true,nomads=false,elite=false;
        for(const auto& v:world["provinces"]) {
            const auto& d=v["demographics"];
            double sum=0;for(const auto& n:d["social_groups"])sum+=n.get<double>();
            const auto population=v.value("urban",0)+v.value("rural",0);
            if(v.value("habitable",false)&&!v.value("water",false)&&population>0) {
                long long people=0;for(const auto& n:d["social_counts"])people+=n.get<long long>();
                valid=valid&&people==population&&std::abs(sum-100)<1e-8;
                valid=valid&&d["social_counts"]["Elite"].get<double>()<=population*.015;
            }
            valid=valid&&!d["cultures"].contains("Uninhabited");
            nomads=nomads||d["social_counts"]["Nomads"].get<int>()>0;
            elite=elite||d["social_counts"]["Elite"].get<int>()>0;
        }
        check(valid,"all provinces conserve population, bound elites and remove placeholder culture");
        check(elite,"owned inhabited provinces contain elites");
        if(std::string(campaign)!="japan_1400")check(nomads,"world and American setups contain nomad population");
        auto load=input;load["command"]="load";load["save"]=saved;
        check(sim.request(load).at("ok"),"social status campaign round trip");
        check(sim.request({{"command","save"}})["state"]["provinces"]==world["provinces"],"round trip preserves social and economy data");
        auto first=world["provinces"].begin();
        load["save"]["state"]["provinces"][first.key()]["demographics"]["social_profile"]["elite_share"]=.5;
        bool rejected=false;try {rejected=!sim.request(load).value("ok",false);}catch(const std::exception&){rejected=true;}
        check(rejected,"invalid social profile rejected before restore");
        if(std::string(campaign)=="japan_1400") {
            load["save"]=saved;load["save"]["state"].erase("social_model_version");
            for(auto& v:load["save"]["state"]["provinces"])v["demographics"].erase("social_profile");
            check(sim.request(load).at("ok"),"older save has explicit additive social upgrade");
            check(sim.request({{"command","save"}})["state"]["log"].back().get<std::string>().find("Social population model upgraded")!=std::string::npos,"legacy upgrade recorded in campaign log");
            auto before=sim.request({{"command","save"}})["state"]["provinces"];
            check(sim.request({{"command","advance"},{"days",35}}).at("ok"),"monthly society/economy processing accepts new statuses");
            auto after=sim.request({{"command","save"}})["state"]["provinces"];
            bool statuses=true;for(const auto& v:after){statuses=statuses&&v["demographics"]["social_groups"].contains("Elite");long long people=0;for(const auto& n:v["demographics"]["social_counts"])people+=n.get<long long>();if(v.value("habitable",false)&&!v.value("water",false))statuses=statuses&&people==v.value("urban",0)+v.value("rural",0);}
            check(statuses,"monthly refresh retains elite/nomad social categories");
        }
    }
    std::cout<<"PASS "<<checks<<" focused v241 social population checks\n";return 0;
} catch(const std::exception& error){std::cerr<<"FAIL "<<error.what()<<" after "<<checks<<" checks\n";return 1;}

#include "native_test_support.hpp"
#include <chrono>
using Clock=std::chrono::steady_clock;
template<class Fn>double measure(Fn fn){const auto start=Clock::now();fn();return std::chrono::duration<double,std::milli>(Clock::now()-start).count();}
json stats(std::vector<double> values){std::sort(values.begin(),values.end());double sum=0;for(auto v:values)sum+=v;return {{"samples",values.size()},{"mean_ms",sum/values.size()},{"median_ms",values[values.size()/2]},{"p95_ms",values[static_cast<std::size_t>((values.size()-1)*.95)]},{"max_ms",values.back()}};}
int main()try{
    std::cout<<std::unitbuf;json report={{"scope","Native C++ isolated timings; current build, no renderer or JSON transport; not a paired release A/B benchmark."}};
    for(const std::string scenario:{"japan_1400","world_1400"}){
        auto config=rules();config["map"]=read("data/scenarios/"+scenario+"/map.json");config["country"]=scenario=="world_1400"?"SWED":"JASH";config["command"]="start";
        wc::Simulation sim;double start=measure([&]{sim.request(config);});auto world=sim.request({{"command","save"}}).at("state");
        std::vector<std::string> active;std::set<std::string> tags;
        for(const auto& p:world["provinces"])if(p.value("habitable",false)&&p.value("owner",std::string{})!="Neutral")tags.insert(p["owner"].get<std::string>());
        for(const auto& tag:tags)if(tag!=config["country"].get<std::string>())active.push_back(tag);
        json row={{"locations",world["provinces"].size()},{"active_ai_tags",active.size()},{"start_ms",start}};
        std::vector<double> months,decisions;std::map<int,double> paydays;
        for(int repeat=0;repeat<3;++repeat){auto copy=world;months.push_back(measure([&]{wc::systems::monthly(copy,2,2);}));}
        for(const auto& tag:active){auto copy=world;double time=measure([&]{wc::ai_country_month(copy,config["nation_rules"],config["content_rules"],config["economy_rules"],tag,2);});decisions.push_back(time);paydays[wc::ai_review_day(tag)]+=time;}
        row["new_system_month_batch"]=stats(months);row["new_ai_per_country"]=stats(decisions);row["new_ai_scheduled_day_ms"]=json::object();for(const auto& [day,value]:paydays)row["new_ai_scheduled_day_ms"][std::to_string(day)]=value;
        std::vector<double> days;json calendar=json::array();int completed=0;
        for(int i=0;i<90;++i){
            // Fixtures exclude random campaign events. Explicit player diplomacy
            // proposals are declined outside the measured simulation advance.
            for(int j=0;j<20;++j){auto saved=sim.request({{"command","save"}});if(saved["state"]["events"]["pending"].empty())break;sim.request({{"command","event"},{"option",0}});}
            json result;double elapsed=measure([&]{result=sim.request({{"command","advance"},{"days",1},{"compact_snapshot",true}});});days.push_back(elapsed);completed=result.value("day",0);calendar.push_back({{"day",completed},{"ms",elapsed}});
        }
        row["daily_advance_compact"]=stats(days);row["daily_samples"]=calendar;row["last_day"]=completed;
        auto final=sim.request({{"command","save"}}).at("state");int acted=0,successful=0;for(const auto& country:wc::systems::obj(wc::systems::obj(final,"ai_capabilities"),"decisions"))for(const auto& capability:country){acted+=wc::systems::num(capability,"attempts");successful+=wc::systems::num(capability,"successes");}
        std::vector<double> authority;for(int sample=0;sample<30;++sample)authority.push_back(measure([&]{wc::state_finance::refresh_if_needed(final);}));row["authority_unchanged_check"]=stats(authority);
        row["ai_attempts"]=acted;row["ai_successes"]=successful;report[scenario]=row;
        std::cout<<scenario<<" start="<<start<<"ms daily="<<row["daily_advance_compact"]<<" newAI="<<row["new_ai_per_country"]<<'\n';
    }
    auto fixture=read("reports/v246_world_battle_fixture.wcport")["state"];const auto province=wc::military_detail::capital(fixture,"SWED");std::vector<std::string> units;for(const auto& a:fixture["military"]["armies"].items())units.push_back(a.key());std::vector<double> combat;
    for(int repeat=0;repeat<20;++repeat){auto copy=fixture;copy["day"]=2;copy["military"]["current_day"]=2;combat.push_back(measure([&]{wc::military_detail::fight(copy,province,units);}));}report["isolated_battle_32_regiments"]=stats(combat);
    std::ofstream("reports/v246_simulation_timings.json")<<report.dump(2)<<'\n';return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}

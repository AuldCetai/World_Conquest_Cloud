#include "native_test_support.hpp"
namespace md=wc::military_detail;
using std::string;

int main()try{
    auto input=rules();input["command"]="start";
    input["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
    wc::Simulation sim;check(sim.request(input).at("ok"),"Japan starts");
    auto save=sim.request({{"command","save"}});
    auto& w=save["state"];
    const string p="JASH",npc="JHOS",key=md::pair(p,npc);
    auto& military=w["military"];
    military["relations"]=json::object();
    w["events"]["pending"]=json::array();
    auto& rel=military["relations"][key];
    auto& actor=w["countries"][npc];
    actor["prestige"]=20.;actor["treasury"]=300.;actor.erase("jp_next_embassy");
    auto& player=w["countries"][p];
    player["inflation"]=12.;player["corruption"]=10.;player["prestige"]=15.;player["treasury"]=50.;
    player.erase("last_ai_offer");
    {
        auto untouched=w;
        auto& ledger=untouched["military"]["relations"];
        ledger=json::object();
        untouched["events"]["pending"]=json::array({{{"type","ai_diplomacy"},{"sender",npc},{"action","alliance"}}});
        check(wc::ai_diplomatic_answer(untouched,1).at("ok") && ledger.at(key).at("status")=="alliance",
              "Legacy envoy can be accepted without a prior bilateral record");
        const string foe="JTAK";
        check(!ledger.contains(md::pair(npc,foe)),"No previous contact between ally and enemy");
        check(wc::military_declare_war(untouched,p,foe,"no_cb",json(),json::array({npc})).at("ok") &&
              md::war(untouched,npc,foe),"Ally joins a war against a previously unknown clan");
    }
    check(!md::clan_war_candidate(w,p,npc,0),"Shogun avoids opportunistic land grabs");
    check(md::clan_war_candidate(w,p,npc,-50),"Shogun may respond to a hostile clan");
    check(!md::clan_war_candidate(w,npc,p,40),"AI does not attack friendly neighbours");
    auto quote=md::clan_treaty_preview(w,p,npc,"improve_relations");
    check(quote.at("gold")==28. && quote.at("prestige")==1.1 && quote.at("chance")==1.,"Adjusted envoy price");
    const auto prior=md::opinion(w,npc,p);
    const auto prior_chance=md::clan_treaty_preview(w,p,npc,"alliance").at("chance").get<double>();
    check(wc::military_treaty(w,p,npc,"improve_relations").at("ok"),"Envoy succeeds");
    check(player.at("treasury")==22.&&player.at("prestige")==13.9,"Gold and prestige deducted once");
    check(md::opinion(w,npc,p)==prior+25,"Recipient improved opinion");
    check(md::clan_treaty_preview(w,p,npc,"alliance").at("chance").get<double>()>prior_chance,"Alliances become likelier");
    const auto before=player;
    check(!wc::military_treaty(w,p,npc,"improve_relations").at("ok") && before==player,"Poor sender cannot pay twice");
    rel["opinion"]=65;
    auto propose=[&](){wc::clan_envoys(w,input.at("nation_rules"),npc,{p});};
    propose();
    const auto& pending=w.at("events").at("pending");
    check(pending.size()==1 && pending.front().at("action")=="alliance","Useful neighbouring clan approaches player");
    check(md::str(rel,"status")!="alliance" && actor.at("prestige")==20.,"Offer does not bind player or pay prematurely");
    auto reload=input;reload["command"]="load";reload["save_json"]=save.dump();
    check(sim.request(reload).at("ok"),"Save with pending envoy loads");
    auto restored=sim.request({{"command","save"}}).at("state");
    check(restored.at("events").at("pending")==pending && restored.at("ai_capabilities")==w.at("ai_capabilities"),"Offer and planning receipts persisted");
    check(wc::ai_diplomatic_answer(restored,0).at("ok") && !md::access(restored,npc,p),"Player can decline");
    check(md::opinion(restored,npc,p)<md::opinion(w,npc,p) && md::opinion(restored,p,npc)==md::opinion(w,p,npc),"Only the rejected clan minds");
    restored["military"]["current_day"]=210;
    wc::clan_envoys(restored,input.at("nation_rules"),npc,{p});
    check(restored.at("events").at("pending").empty(),"Decline cooldown survives monthly planning");
    check(!wc::ai_diplomatic_answer(w,8).at("ok") && pending.size()==1,"Invalid response preserves offer");
    check(wc::ai_diplomatic_answer(w,1).at("ok") && pending.empty() && rel.at("status")=="alliance","Consent bypasses random acceptance");
    check(actor.at("prestige")==15. && md::access(w,p,npc),"Sender pays once and alliance grants access");
    check(!wc::military_treaty(w,p,npc,"alliance").at("ok"),"Cannot duplicate a treaty");
    check(wc::military_treaty(w,p,npc,"end_alliance").at("ok") && rel.at("jp_breach_by")==p,"Breaking the alliance is remembered");
    for(const auto& [action,field,length]:std::vector<std::tuple<string,string,int>>{
            {"access","access_until",90},{"non_aggression","non_aggression_until",365}}){
        auto branch=w;
        branch["military"]["rng_state"]=1;
        const auto offered=md::clan_treaty_preview(branch,p,npc,action);
        auto answer=wc::military_treaty(branch,p,npc,action);
        check(answer.at("accepted") && answer.at("chance")==offered.at("chance"),"Treaty matches displayed chance");
        check(md::relation(branch,p,npc).at(field)==md::day(branch)+length-1,"Treaty duration");
        check(!wc::military_treaty(branch,p,npc,action).at("ok"),"Duplicate blocked");
        branch["military"]["current_day"]=length+1;
        check(md::str(md::clan_treaty_preview(branch,p,npc,action),"reason").empty(),"Renewal at expiry");
    }
    rel["opinion"]=0;
    const auto peace_baseline=md::opinion(w,npc,p);
    check(wc::military_declare_war(w,p,npc).at("ok"),"War begins");
    const auto willing=md::clan_opinion(w,npc,p,nullptr,true);
    check(willing<peace_baseline && willing>md::opinion(w,npc,p),"Harvest truce ignores wartime penalty but remembers invasion");
    const auto previous=rel;
    check(!wc::military_treaty(w,p,npc,"improve_relations").at("ok") && previous==rel,"War blocks gifts without mutating opinion");
    check(wc::military_make_peace(w,p,npc).at("ok"),"Peace");
    auto view=md::clan_opinion_view(w,npc,p);
    int sum=0;for(auto& part:view.at("reasons"))sum+=part.at("value").get<int>();
    check(view.at("score")==sum && sum==md::opinion(w,npc,p) && sum<0,"Shown score and AI reasons agree");
    military["current_day"]=2000;
    check(md::opinion(w,npc,p)>sum+40,"Hostilities fade");
    auto legacy=w;legacy["id"]="world_1400";
    check(!md::str(md::clan_treaty_preview(legacy,p,npc,"alliance"),"reason").empty(),"Clan APIs scoped to Japan");
    check(md::opinion(legacy,npc,p)==-int(md::real(player,"infamy")*.6),"Legacy opinion unchanged");
    std::cout<<"Clan diplomacy: "<<checks<<" checks passed\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}

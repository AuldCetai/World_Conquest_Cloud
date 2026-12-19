#pragma once
#include "events.hpp"
#include "frontier_events.hpp"
#include "japan_event_conditions.hpp"
#include <map>
#include <vector>

// The design catalogue remains separate from campaign saves. Persist country
// history, rolled destinations, outstanding decisions and their exact targets.
namespace wc::jp_events {
using namespace std::string_literals;
using std::string;
using military_detail::number;
using military_detail::real;
using military_detail::str;
using military_detail::object;
using military_detail::array;
using campaign_events::sample;

inline void log(json& w,const string& line) {
    auto& history=w["log"];
    history.push_back(line);
    if(history.size()>150)history.erase(history.begin());
}

inline bool eligible_date(const json& event,const json& history,int year,int month) {
    if(year<event.at("earliest_year") || year>event.at("latest_year"))return false;
    const auto id=str(event,"id");
    const auto& choices=object(history,"choices");
    if((event.at("once_only")==true && choices.contains(id)) || month<number(object(history,"cooldown"),id))return false;
    for(const auto& req:array(event,"required_choices"))
        if(str(choices,str(req,"event_id"))!=str(req,"option_id"))return false;
    return true;
}

inline bool available(const json& w,const string& tag,const json& option,const json& target,double mean) {
    if(!jp_effects::can_apply(w,tag,option.at("effects"),target,mean))return false;
    for(const auto& roll:array(option,"random_outcomes"))
        if(!jp_effects::can_apply(w,tag,roll.at("effects"),target,mean,true))return false;
    return true;
}

inline string place(const json& w,const json& target) {
    string result;
    for(const auto& key:{"province","destination","partner","partner2"}) {
        const auto id=str(target,key);
        if(id.empty())continue;
        const bool partner=string(key).find("partner")==0;
        const auto& item=object(object(w,partner?"countries":"provinces"),id);
        if(!result.empty())result+=(partner?"  ·  ":" → ");
        result+=str(item,"name",id);
    }
    return result;
}

inline void describe_gold(json& effects,double mean) {
    for(auto& effect:effects)if(effect.at("kind")=="gold_months"){
        const int g=jp_effects::gold(effect,mean);
        effect["text_en"]=(g>0?"+":"")+std::to_string(g)+" gold";
    }
}

class Catalog {
    json events_=json::array(), rules_;
    std::map<string,std::size_t> ids_;
    std::map<string,string> categories_;
    static void copy_art(const json& source,json& dest) {
        for(const auto* key:{"shiba_art","court_art","regional_art"})
            if(source.contains(key))dest[key]=source.at(key);
    }
public:
    bool enabled()const{return !ids_.empty();}
    void configure(const json& source, const json& regional=json()) {
        ids_.clear();categories_.clear();events_=json::array();
        if(source.empty())return;
        if(source.at("schema_version")!="1.0")throw std::invalid_argument("Unknown Japan event schema");
        rules_=source.at("selection_rules");
        for(const auto& item:source.at("categories"))categories_[item.at("id")]=item.at("label_en");
        for(const auto& e:source.at("events")){
            if(!ids_.emplace(str(e,"id"),events_.size()).second || e.at("options").size()!=2 ||
               !categories_.count(str(e,"category")) || number(e,"number")<1 || number(e,"number")>jp_conditions::last_catalog_number)
                throw std::invalid_argument("Invalid Japan event definition");
            events_.push_back(e);
        }
        if(!regional.empty())for(const auto& story:regional.at("stories")){
            auto definition=frontier_events::definition(story,regional.at("policies"));
            if(!ids_.emplace(str(definition,"id"),events_.size()).second ||
               !categories_.count(str(definition,"category")) || number(definition,"regional_art",-1)<0 ||
               number(definition,"regional_art")>=36)throw std::invalid_argument("Invalid regional story");
            events_.push_back(std::move(definition));
        }
        for(const auto& e:events_)for(const auto& opt:e.at("options")) {
            const auto& follow=object(opt,"followup");
            if(!follow.empty() && (!ids_.count(str(follow,"event_id")) ||
               get(str(follow,"event_id")).at("trigger")!="chain_followup"))
                throw std::invalid_argument("Unknown Japan follow-up");
        }
    }
    const json& get(const string& id)const{return events_.at(ids_.at(id));}

    // One entry per ordinary settlement, independently of event money,
    // battle loot, credit, construction and the player's spending.
    void income(json& w,const string& tag,int month,double amount)const {
        if(!enabled())return;
        auto& ledger=w["events"]["jp"][tag]["income"];
        if(!ledger.is_array())ledger=json::array();
        if(!ledger.empty() && ledger.back().at(0)==month)ledger.erase(ledger.end()-1);
        ledger.push_back(json::array({month,std::max(0.,amount)}));
        while(ledger.size()>13)ledger.erase(ledger.begin());
    }
    static double average(const json& h,int month) {
        double gross=0.;int count=0;
        for(const auto& line:array(h,"income")){
            const int paid=line.at(0);
            if(paid>=month || paid<month-12)continue;
            gross+=line.at(1).get<double>();++count;
        }
        if(count)return gross/count;
        const auto& ledger=array(h,"income");
        return ledger.empty()?0.:ledger.back().at(1).get<double>();
    }

    json preview(const json& w,const string& tag,const json& event,const json& target,double mean)const {
        const auto category=str(event,"category");
        json view={{"id",event.at("id")},{"type","jp_choice"},{"category",category},{"heading",categories_.at(category)},
            {"title",event.at("title_en")},{"description",event.at("description_en")},{"context",target},
            {"chain",str(event,"chain_id")},{"place",place(w,target)},{"income",mean},{"options",json::array()}};
        copy_art(event,view);
        for(const auto& original:event.at("options")){
            const bool ok=available(w,tag,original,target,mean);
            int cost=0;
            for(const auto& fx:original.at("effects"))cost+=std::max(0,-jp_effects::gold(fx,mean));
            const bool poor=cost>real(w.at("countries").at(tag),"treasury")&&cost>0;
            json opt={{"label",original.at("label_en")},{"enabled",ok},{"effects",original.at("effects")},
                {"random_outcomes",original.at("random_outcomes")},{"followup",original.at("followup")},
                {"reason",ok?"":poor?"Not enough gold. Required amount "+std::to_string(cost):"This target or reward is no longer available."}};
            describe_gold(opt["effects"],mean);
            for(auto& r:opt["random_outcomes"])describe_gold(r["effects"],mean);
            view["options"].push_back(std::move(opt));
        }
        return view;
    }

    // One draw for the immediate random outcome, one for a conditional branch.
    // Reopening, previewing and loading never draw a new outcome.
    string resolve(json& w,const string& tag,const json& event,int choice,const json& target,double mean,int month)const {
        auto& rng=w["events"];
        auto& history=rng["jp"][tag];
        const string id=event.at("id");
        const auto& option=event.at("options").at(choice);
        history["choices"][id]=option.at("option_id");
        history["last"]=month;
        history["cooldown"][id]=month+number(event,"cooldown_months");
        json record={{"id",id},{"month",month},{"choice",option.at("option_id")},{"context",target}};
        string summary=jp_effects::apply(w,tag,option.at("effects"),target,mean,id,month);
        if(id=="JP_EVT_DIS_013" && target.contains("province"))w["provinces"].at(str(target,"province"))["jp_last_plague_month"]=month;
        const auto& outcomes=array(option,"random_outcomes");
        if(!outcomes.empty()){
            int roll=int(sample(rng,100));
            for(const auto& outcome:outcomes){
                roll-=number(outcome,"chance_pct");
                if(roll>=0)continue;
                const auto extra=jp_effects::apply(w,tag,outcome.at("effects"),target,mean,id,month,true);
                record["outcome"]=outcome.at("text_en");
                summary+="\n"+str(outcome,"text_en")+" "+extra;
                break;
            }
        }
        const auto& follow=object(option,"followup");
        if(!follow.empty()){
            const int chance=number(follow,"chance_pct");
            const bool success=chance>=100 || int(sample(rng,100))<chance;
            record["continued"]=success;
            if(success){
                const int due=month+number(follow,"delay_months");
                const string next=follow.at("event_id");
                record["next"]=next;record["due"]=due;
                if(number(w,"start_year",1400)+(due-1)/12<=1600) {
                    history["due"].push_back({{"id",next},{"due",due},{"context",target},{"chain",event.at("chain_id")}});
                    summary+="\nA follow-up may arrive in "+std::to_string(due-month)+" months.";
                } else log(w,tag+" · "+next+" – the follow-up falls after 1600.");
            }
        }
        history["history"].push_back(std::move(record));
        if(tag==str(w,"player_tag"))log(w,str(event,"title_en")+" · "+str(option,"label_en")+" "+summary);
        return summary;
    }

    json answer(json& w,int choice,int month)const {
        auto& queue=w.at("events").at("pending");
        const auto item=queue.front();
        const auto tag=str(w,"player_tag"),id=str(item,"id");
        auto& history=w["events"]["jp"][tag];
        if(choice<0 || choice>1)return {{"ok",false},{"message","Select one of the two options."}};
        const auto year=number(w.at("date"),"year");
        const auto& target=object(item,"context");
        const double mean=real(item,"income");
        auto close=[&](const string& description){
            queue.erase(queue.begin());
            (void)description;
            return json{{"ok",true}};
        };
        if(!ids_.count(id) || !eligible_date(get(id),history,year,month) ||
            str(get(id),"regional_style")!=frontier_events::style(w,tag) ||
            (!get(id).contains("regional_style") && jp_conditions::target(w,tag,get(id),target)!=target)) {
            log(w,id+" – conditions have changed.");
            return close("Conditions have changed. The event ended without further consequences.");
        }
        const auto& event=get(id);
        const auto& opt=event.at("options").at(choice);
        if(!available(w,tag,opt,target,mean)){
            queue.front()=preview(w,tag,event,target,mean);
            for(const auto& item:queue.front().at("options"))if(item.at("enabled")==true)return {{"ok",true}};
            return close("Neither option is still available. The event has ended.");
        }
        return close(str(opt,"label_en")+"\n\n"+resolve(w,tag,event,choice,target,mean,month));
    }

    // Call once on the first day of a month. Shared fields are read first;
    // a province scan is only needed after passing a gate or on a due branch.
    void monthly(json& w,int month)const {
        if(!enabled() || number(w.at("date"),"day")!=1)return;
        auto& rng=w["events"];
        const int year=number(w.at("date"),"year");
        if(year<1400 || year>1600 || number(rng,"jp_month",-1)>=month)return;
        rng["jp_month"]=month;
        // Personal events are for the player. A loaded AI history stays inert.
        const auto tag=str(w,"player_tag");
        if(!rng.at("pending").empty() || military_detail::neutral(tag))return;
        const auto& country=w.at("countries").at(tag);
        if(country.value("eliminated",false))return;
        const auto local=frontier_events::style(w,tag);
        if(local.empty() && frontier::external(country))return;
        const auto& provinces=w.at("provinces");
        if(std::none_of(provinces.begin(),provinces.end(),[&](const json& p){
            return p.at("owner")==tag && military_detail::national_land(p);
        }))return;
        const auto& gate=rules_.at("monthly_gate_pct");
        auto& history=rng["jp"][tag];
        if(month-number(history,"last",-100)<std::max(12,number(rules_,"minimum_month_index_gap",12)))return;
        auto& due=history["due"];
        if(!due.is_array())due=json::array();
        std::sort(due.begin(),due.end(),[](const auto& a,const auto& b){
            return a.at("due")!=b.at("due") ? a.at("due")<b.at("due") : a.at("id")<b.at("id");
        });
        const double mean=average(history,month);
        std::optional<jp_conditions::Context> scope;
        auto valid=[&](const json& definition,const json& previous=json()) -> json {
            if(str(definition,"regional_style")!=local || !eligible_date(definition,history,year,month))return nullptr;
            json target;
            if(local.empty()){
                if(!scope)scope.emplace(w,tag);
                target=scope->target(definition,previous);
            }else{
                if(!frontier_events::in_season(definition,w.at("date")))return nullptr;
                target={{"province",str(country,"capital")}};
            }
            if(target.is_null())return nullptr;
            for(const auto& choice:definition.at("options"))
                if(available(w,tag,choice,target,mean))return target;
            return nullptr;
        };
        string selected;
        json context;
        while(!due.empty() && number(due.front(),"due")<=month){
            const auto next=due.front();
            due.erase(due.begin());
            const auto id=str(next,"id");
            if(ids_.count(id) && get(id).at("trigger")=="chain_followup"){
                context=valid(get(id),object(next,"context"));
                if(!context.is_null()){selected=id;break;}
            }
            log(w,tag+" · "+id+" – the conditions for this follow-up no longer hold.");
        }
        if(selected.empty()){
            int chance=number(gate,"peace");
            if(real(country,"stability",75)<40)chance=std::max(chance,number(gate,"stability_below_40"));
            for(const auto& war:object(object(w,"military"),"wars")){
                if(war.value("active",false) && (war.at("a")==tag || war.at("b")==tag)){
                    chance=std::max(chance,number(gate,"at_war"));
                    break;
                }
            }
            if(int(sample(rng,100))>=chance)return;
            struct Entry {string id;json target;int cumulative;};
            std::vector<Entry> bag;
            int total=0;
            for(bool repeat:{false,true}){
                for(const auto& e:events_){
                    if(e.at("trigger")!="pool" || number(e,"selection_weight")<1)continue;
                    const auto id=str(e,"id");
                    if(object(history,"choices").contains(id)!=repeat)continue;
                    if(e.at("chain_id").is_string() && std::any_of(due.begin(),due.end(),[&](const json& pending){
                        return str(pending,"chain")==str(e,"chain_id");}))continue;
                    json found=valid(e);
                    if(found.is_null())continue;
                    total+=number(e,"selection_weight");
                    bag.push_back({id,std::move(found),total});
                }
                if(total)break;
            }
            if(!total)return;
            const int roll=int(sample(rng,total));
            for(const auto& entry:bag)if(roll<entry.cumulative){selected=entry.id;context=entry.target;break;}
        }
        const auto& event=get(selected);
        rng["pending"].push_back(preview(w,tag,event,context,mean));
        history["last"]=month;
    }
};
} // namespace wc::jp_events

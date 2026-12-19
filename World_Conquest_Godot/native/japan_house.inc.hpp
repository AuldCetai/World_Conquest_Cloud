// Included from people.hpp, inside wc::people. Only the Japan scenario uses
// the clan simulation. Its journal lives with the person records, not in daily HUD snapshots.
namespace house {
using std::string;
namespace md=military_detail;
inline bool japan(const json& w){return text(w,"id")=="japan_1400";}
inline int month(const json& w){const auto& d=obj(w,"date");return (year(w)-1400)*12+int(num(d,"month",1));}
inline const json& records(const json& w){return obj(obj(w,"people"),"records");}
inline const json& clan(const json& w,const string& t){return obj(obj(obj(w,"people"),"clans"),t);}
inline const json& seat(const json& w,const string& t){return obj(obj(w,"countries"),t);}
inline string role(const json& w,const string& tag,const string& key){return text(obj(seat(w,tag),"household_people"),key);}
inline string name(const json& w,const string& id){return text(obj(records(w),id),"name","Vacant");}
inline bool lives(const json& w,const string& id){return records(w).contains(id)&&alive(records(w).at(id));}
inline bool active(const json& c){return c.contains("household_people")&&!c.value("eliminated",false);}
inline bool has(const json& items,const string& s){return items.is_array() && std::find(items.begin(),items.end(),s)!=items.end();}
inline bool wears(const json& p,const string& key){return has(md::array(p,"roles"),key);}
inline void drop(json& p,const string& key){
    auto& r=p.at("roles");r.erase(std::remove(r.begin(),r.end(),key),r.end());
}
inline unsigned hash_id(const string& s){
    unsigned value=2166136261u;for(unsigned char ch:s)value=(value^ch)*16777619u;return value;
}
inline string given(const string& key,bool female,const json& country=json()){
    if(frontier::member(country))return frontier::given(country,hash_id(key),female);
    if(ming::member(country))return ming::given(hash_id(key),female);
    if(key.ends_with("JJOS")){
        static constexpr const char* women[]={"Hwa","Yeon","Gyeong","Eun","Jeong","Hui","Ok","Suk","Wol","Sun","Myeong","Bok"};
        static constexpr const char* men[]={"Do","Bang-gan","Jun","Gye","Hwan","Yeong","In","Jeong","Gil","Jong","Seong","Suk"};
        return (female?women:men)[hash_id(key)%12];
    }
    static constexpr const char* women[]={"Chiyo","Yae","Haru","Kame","Aya","Matsu","Suzu","Kiyo","Tama","Taki","Chika","Fuyu","Yuki","Hana","Nao","Hatsu","Saki","Kinu","Kiku","Natsu","Tsuru","Ume","Hisa","Tomo","Koharu","Yori","Miyo","Tsuki","Rin","Sayo","Sada","Nene"};
    static constexpr const char* first[]={"Taka","Nobu","Hisa","Yoshi","Mitsu","Tomo","Haru","Kiyo","Mori","Yasu","Katsu","Sada","Yori","Masa","Tane","Moto"};
    static constexpr const char* last[]={"tada","yuki","nori","masa","mitsu","hisa","yoshi","take","mori","hiko","sada","tomo","kazu","suke","ie","teru"};
    unsigned n=hash_id(key);
    return female?string(women[n%32]):string(first[(n>>7)%16])+last[n%16];
}
inline string surname(const json& c,const string& tag){
    if(tag=="JJOS")return "Yi";
    const auto title=text(c,"short_name",tag);
    return tag=="JKAM"?"Ashikaga":title;
}
inline string origin(const string& tag){
    if(tag=="JJOS")return "Scholars";
    if(tag=="JASH"||tag=="JKAM"||tag=="JHAT"||tag=="JSIB"||tag=="JISS")return "Stewards";
    if(tag=="JSOU"||tag=="JHOS"||tag=="JOUC"||tag=="JKON"||tag=="JAND"||tag=="JSHM"||tag=="JITO")return "Mariners";
    if(tag=="JUES"||tag=="JTAK"||tag=="JDAT"||tag=="JNAN"||tag=="JASN"||tag=="JAIN")return "Wardens";
    if(tag=="JIMA"||tag=="JROK"||tag=="JTOG"||tag=="JKYO"||tag=="JYAM")return "Scholars";
    return "Landholders";
}
inline string origin_effect(const string& kind){
    if(kind=="Stewards")return "An extra 1 legitimacy each January.";
    if(kind=="Mariners")return "An extra 8 gold each January.";
    if(kind=="Wardens")return "Up to 200 extra manpower each January.";
    if(kind=="Scholars")return "An extra 75 research points each January.";
    return "An extra 4 gold and 1 prestige each January.";
}
inline void journal(json& w,const string& t,int art,const string& note) {
    auto& j=w["people"]["clans"][t]["journal"];
    j.push_back({{"month",month(w)},{"art",art},{"text",note}});
    if(j.size()>48)j.erase(j.begin());
    notify(w,t,note);
}
inline string family_member(json& w,const string& tag,const string& family,const string& kind,int years,bool female){
    auto id=create(w,tag,"",kind,year(w)-years,family,female?"female":"male");
    auto& p=w["people"]["records"][id];
    p["name"]=family+" "+given(id+tag,female,seat(w,tag));
    p["source"]="Simulated member of the household";
    add(w["countries"][tag]["court_people"],id);
    return id;
}
inline void assign(json& w,const string& t,const string& key,const string& id){
    auto& slot=w["countries"][t]["household_people"][key];
    if(slot==id)return;
    auto& r=w["people"]["records"];
    if(slot.is_string() && r.contains(slot.get<string>()))drop(r[slot.get<string>()],key);
    slot=id;
    if(!id.empty())add(r.at(id)["roles"],key);
}
inline bool child_of(const json& p,const string& id){
    return !id.empty() && (has(md::array(p,"parents"),id)||text(p,"adopted_by")==id);
}
inline std::vector<string> heirs(const json& w,const string& tag){
    const auto& c=seat(w,tag);
    const auto ruler=role(w,tag,"ruler");
    std::vector<string> out;
    for(const string id:md::array(c,"court_people")){
        if(!lives(w,id)||id==ruler||id==role(w,tag,"consort"))continue;
        const auto& p=records(w).at(id);
        if(wears(p,"retired_ruler")||wears(p,"dowager")||wears(p,"consort")||wears(p,"envoy")||text(p,"country")!=tag)continue;
        if(child_of(p,ruler) || (text(p,"dynasty")==text(c,"dynasty") &&
             (wears(p,"cadet")||wears(p,"child")||wears(p,"heir")||wears(p,"adopted"))))out.push_back(id);
    }
    auto score=[&](const string& id){
        const auto& p=records(w).at(id);
        return (child_of(p,ruler)?1000:0)+age(w,p);
    };
    std::stable_sort(out.begin(),out.end(),[&](const string& a,const string& b){return score(a)>score(b);});
    return out;
}
inline std::vector<string> regents(const json& w,const string& tag){
    std::vector<string> officers;
    const auto ruler=role(w,tag,"ruler");
    for(const string id:md::array(seat(w,tag),"court_people")){
        if(id==ruler || !lives(w,id))continue;
        const auto& p=records(w).at(id);
        if(age(w,p)>=18 && (wears(p,"retired_ruler")||wears(p,"advisor")||wears(p,"cadet")||wears(p,"dowager")))officers.push_back(id);
    }
    return officers;
}
inline void reconcile(json& w,const string& tag){
    auto& h=w["people"]["clans"][tag];
    const auto ruler=role(w,tag,"ruler");
    if(!lives(w,ruler))return;
    const auto& lord=records(w).at(ruler);
    const auto partner=text(lord,"partner");
    assign(w,tag,"consort",lives(w,partner)?partner:"");
    auto options=heirs(w,tag);
    auto pick=text(h,"designated");
    if(std::find(options.begin(),options.end(),pick)==options.end()){
        h.erase("designated");pick=options.empty()?"":options.front();
    }
    assign(w,tag,"heir",pick);
    const bool underage=age(w,lord)<16;
    if(underage){
        auto adults=regents(w,tag);
        if(std::find(adults.begin(),adults.end(),text(h,"regent"))==adults.end()){
            if(adults.empty())adults.push_back(family_member(w,tag,frontier::realm(w,tag)?frontier::family(seat(w,tag),hash_id(tag)):ming::realm(w,tag)?"Shen":tag=="JJOS"?"Sim":"Kondo","advisor",35,false));
            h["regent"]=adults.front();
            journal(w,tag,1,name(w,adults.front())+" governs until "+name(w,ruler)+" turns 16.");
        }
    }else if(h.contains("regent")){
        h.erase("regent");
        journal(w,tag,4,name(w,ruler)+" has come of age and now rules in person.");
    }
}
inline void validate_clans(const json& w){
    const auto& model=obj(w,"people");
    if(!japan(w)||!model.contains("clans"))return; // Old campaigns are upgraded by setup.
    const auto& houses=model.at("clans");
    auto require=[](bool valid){if(!valid)throw std::invalid_argument("Invalid Japanese household in saved game.");};
    require(houses.is_object());
    for(const auto& [t,h]:houses.items()){
        require(h.is_object() && !seat(w,t).empty() && text(h,"origin")==origin(t));
        for(auto key:{"legitimacy","renown"})require(num(h,key,-1)>=0 && num(h,key,-1)<=100);
        for(auto key:{"regent","designated","student"})if(h.contains(key))
            require(records(w).contains(text(h,key)) && has(md::array(seat(w,t),"court_people"),text(h,key)));
        for(auto key:{"education","legacy"})if(h.contains(key)){
            const auto v=text(h,key);
            require(v=="administrative"||v=="diplomatic"||v=="military");
        }
        if(h.contains("student"))require(h.contains("education") && num(h,"graduation")>0);
        require(h.contains("journal")&&h.at("journal").is_array()&&h.at("journal").size()<=48);
        for(const auto& e:h.at("journal"))require(e.is_object()&&num(e,"month")>=1&&num(e,"art",-1)>=0&&num(e,"art")<8&&!text(e,"text").empty());
    }
    for(const auto& [id,p]:records(w).items()){
        if(p.contains("adopted_by")){
            const auto parent=text(p,"adopted_by");
            require(records(w).contains(parent)&&text(records(w).at(parent),"adopted_heir")==id&&
                num(records(w).at(parent),"birth_year")<num(p,"birth_year"));
        }
        if(p.contains("previous_partners")){
            require(p.at("previous_partners").is_array());
            for(const auto& partner:p.at("previous_partners"))require(partner.is_string() && records(w).contains(partner.get<string>()) && partner!=id);
        }
    }
}
inline void setup(json& w){
    if(!japan(w))return;
    auto& model=w["people"];auto& r=model["records"];
    for(auto& [tag,c]:w.at("countries").items()){
        if(!active(c)||clan(w,tag).contains("legitimacy"))continue;
        auto& h=model["clans"][tag];
        const string short_name=surname(c,tag);
        auto ruler=role(w,tag,"ruler");
        const auto old=text(c,"dynasty");
        auto family=(old.starts_with("Local house of ")||old.empty())?short_name:old;
        c["dynasty"]=family;
        h={{"legitimacy",70},{"renown",10},{"origin",origin(tag)},{"accession",month(w)},{"journal",json::array()}};
        for(const string id:md::array(c,"court_people")){
            auto& p=r.at(id);const auto raw=text(p,"name"),birth_house=text(p,"dynasty");
            if(birth_house==old)p["dynasty"]=family;
            const auto guessed=text(p,"provenance")!="authored_historical";
            if(!guessed)continue;
            if(id==ruler && (raw.starts_with("Acting steward")||raw.starts_with("Successor of ")||
                raw.find("representative")!=string::npos||raw.find("household leadership")!=string::npos)){
                p["name"]=family+" "+given(id+tag,false,c);
                p["provenance"]="generated";p["source"]="Fictional ruler of a scenario household";
            } else if(raw.starts_with("Reconstructed consort")||raw.starts_with("Spouse of ")||
                      raw.starts_with("Child of ")||wears(p,"advisor")){
                if(birth_house.starts_with("Reconstructed ")||birth_house.starts_with("Generated ")){
                    static constexpr const char* houses[]={"Arai","Kondo","Ogawa","Sakai","Inoue","Ono","Kaji","Fujiwara","Toda","Mizuno","Hori","Abe"};
                    static constexpr const char* korean[]={"Han","Sim","Choe","Min","Kim","Jeong","Yun","Pak","Seo","Jo","Kwon","Kang"};
                    p["dynasty"]=frontier::member(c)?frontier::family(c,hash_id(id+tag)>>8):ming::member(c)?ming::family(hash_id(id+tag)>>8):(tag=="JJOS"?korean:houses)[hash_id(id+tag)%12];
                }
                p["name"]=text(p,"dynasty")+" "+given(id+tag,text(p,"sex")=="female",c);
            }
        }
        // Collateral relatives are explicitly simulated. No spurious biological
        // parent links are attached to a historical person.
        if(heirs(w,tag).empty()){
            family_member(w,tag,family,"cadet",20+hash_id(tag)%10,false);
            family_member(w,tag,family,"cadet",8+hash_id("kid"+tag)%7,true);
        }
        h["journal"].push_back({{"month",month(w)},{"art",0},{"text","The household of "+family+" enters the chronicle under "+name(w,ruler)+"."}});
        reconcile(w,tag);
    }
}

inline void ascend(json& w,const string& t,bool retirement){
    auto& c=w["countries"][t];auto& r=w["people"]["records"];auto& h=w["people"]["clans"][t];
    const auto old=role(w,t,"ruler"),consort=role(w,t,"consort"),heir=role(w,t,"heir");
    if(!retirement && lives(w,old))return;
    const auto choices=heirs(w,t);
    const bool appointed=std::find(choices.begin(),choices.end(),heir)!=choices.end();
    auto next=appointed?heir:choices.empty()?string{}:choices.front();
    bool emergency=next.empty();
    if(emergency)next=family_member(w,t,text(c,"dynasty"),"cadet",25+hash_id(t+std::to_string(month(w)))%14,false);
    const bool direct=child_of(r.at(next),old);
    if(retirement)add(r.at(old)["roles"],"retired_ruler");
    if(lives(w,consort))add(r.at(consort)["roles"],"dowager");
    const int cost=emergency?24:retirement?0:(direct?4:text(h,"designated")==next?7:13);
    h["legitimacy"]=std::clamp(int(num(h,"legitimacy"))-cost,0,100);
    c["stability"]=std::max(0.,num(c,"stability")-(emergency?8.:cost>10?3.:0.));
    assign(w,t,"heir","");assign(w,t,"consort","");assign(w,t,"ruler",next);
    h.erase("designated");h.erase("regent");h["accession"]=month(w);
    c["dynasty"]=r.at(next).at("dynasty");
    const auto line=name(w,old)+(retirement?" stepped down. ":" died. ")+name(w,next)+
        (emergency?" was chosen by the council.":direct?" inherited the house.":" succeeded from a collateral branch.");
    journal(w,t,retirement?4:5,line);
    reconcile(w,t);
    if(t==text(w,"player_tag") && w.contains("events")){
        string note=line+"\n\nLegitimacy "+std::to_string(int(num(h,"legitimacy")))+"/100.";
        if(h.contains("regent"))note+=" "+name(w,text(h,"regent"))+" serves as regent.";
        w["events"]["pending"].push_back({{"type","notice"},{"house_art",retirement?4:5},{"heading","Clan succession"},
            {"title",name(w,next)+" takes office"},{"description",note}});
    }
}
inline string bachelor(const json& w,const string& t){
    // Only the reigning head or a named successor can contract a match.
    for(const auto key:{"ruler","heir"}){
        auto id=role(w,t,key);
        if(!lives(w,id))continue;
        const auto& p=records(w).at(id);
        if(age(w,p)>=18 && !lives(w,text(p,"partner")))return id;
    }
    return "";
}
inline bool local_match(const json& w,const string& t){
    // After unification the household can still continue through a local match.
    for(const auto& [other,c]:w.at("countries").items())
        if(other!=t&&active(c)&&text(c,"dynasty")!=text(seat(w,t),"dynasty"))return false;
    return true;
}
inline string marriage_block(const json& w,const string& t,const string& other){
    if(!japan(w)||!active(seat(w,t))||clan(w,t).empty())return "This action requires an active Japanese clan.";
    auto id=bachelor(w,t);
    if(id.empty())return "The ruler or heir must be at least 18 and single.";
    if(other=="local"&&local_match(w,t))return num(seat(w,t),"treasury")>=35?"":"The ceremony costs 35 gold.";
    const auto& c=seat(w,other);
    if(!active(c)||t==other||!lives(w,role(w,other,"ruler")))return "Choose another active clan.";
    if(text(c,"dynasty")==text(seat(w,t),"dynasty"))return "Choose a different family.";
    if(md::war(w,t,other))return "Peace between the two clans is required.";
    if(md::opinion(w,t,other)<0)return "Requires nonnegative opinion. Improve relations first.";
    const auto& r=md::relation(w,t,other);
    if(num(r,"jp_ties_until")>month(w))return "These clans already have an active marriage pact.";
    if(num(seat(w,t),"treasury")<35)return "The ceremony costs 35 gold.";
    return "";
}
inline json wed(json& w,const string& t,const string& other){
    const auto reason=marriage_block(w,t,other);
    if(!reason.empty())return systems::result(false,reason);
    auto& c=w["countries"][t];const bool local=other=="local";
    auto& dest=local?c:w["countries"][other];
    auto& r=w["people"]["records"];
    auto id=bachelor(w,t);auto& p=r[id];
    const auto previous=text(p,"partner");
    if(!previous.empty()){
        add(p["previous_partners"],previous);add(r.at(previous)["previous_partners"],id);
        r.at(previous)["partner"]="";
    }
    // A simulated adult from a collateral branch joins this court. Neither
    // country loses a ruler, and a child follows the host dynasty.
    string family=text(dest,"dynasty");
    if(local){
        const auto current=text(c,"dynasty");
        if(frontier::member(c)){
            const auto n=hash_id(t);
            family=frontier::family(c,n);
            if(family==current)family=frontier::family(c,n+1);
        }else if(ming::member(c))family=current=="Xu"?"Wu":"Xu";
        else if(t=="JJOS")family=current=="Kim"?"Min":"Kim";
        else family=current=="Arai"?"Ogawa":"Arai";
    }
    auto mate=family_member(w,t,family,"envoy",std::clamp(age(w,p)-2,18,34),text(p,"sex")!="female");
    p["partner"]=mate;r[mate]["partner"]=id;r[mate]["home"]=other;
    r[mate]["source"]=local?"Simulated member of a local family":"Simulated marriage envoy from "+text(dest,"name");
    c["treasury"]=state_finance::money(num(c,"treasury")-35);
    if(local){
        const auto line=name(w,id)+" married "+name(w,mate)+" of a local family.";
        journal(w,t,2,line);reconcile(w,t);sync_households(w);
        return systems::result(true,line);
    }
    dest["treasury"]=state_finance::money(num(dest,"treasury")+10);
    auto& relation=w["military"]["relations"][md::pair(t,other)];
    relation["opinion"]=std::clamp(int(num(relation,"opinion"))+20,-200,200);
    relation["jp_ties_until"]=month(w)+120;
    auto& h=w["people"]["clans"][t];
    h["legitimacy"]=std::min(100.,num(h,"legitimacy")+3);
    const auto line=name(w,id)+" married "+name(w,mate)+". Their houses pledged ten years of friendship.";
    journal(w,t,2,line);journal(w,other,2,line);
    reconcile(w,t);sync_households(w);
    return systems::result(true,line);
}

inline bool skill(const string& key){return key=="administrative"||key=="diplomatic"||key=="military";}
inline string advisor(const json& w,const string& t){
    const auto& h=clan(w,t);
    return h.contains("regent")?text(h,"regent"):role(w,t,"ruler");
}
inline int price(const string& action){
    if(action=="designate")return 15;
    if(action=="adopt")return 90;
    if(action=="educate")return 30;
    if(action=="regent")return 15;
    if(action=="festival")return 60;
    if(action=="abdicate")return 50;
    return 0;
}
inline string block(const json& w,const string& t,const string& act,const string& choice){
    const auto& c=seat(w,t);const auto& h=clan(w,t);
    if(!japan(w)||!active(c)||h.empty())return "This action requires an active Japanese clan.";
    if(act=="marry")return marriage_block(w,t,choice);
    const auto ruler=role(w,t,"ruler");
    if(!lives(w,ruler))return "The household is awaiting succession.";
    const auto& p=records(w).at(ruler);
    if(act=="designate"){
        auto options=heirs(w,t);
        if(std::find(options.begin(),options.end(),choice)==options.end())return "Choose a living relative in the line of succession.";
        if(choice==text(h,"designated"))return "Already confirmed by the council.";
        if(month(w)<num(h,"nomination_until")&&lives(w,text(h,"designated")))return "The council can confirm a new heir every 12 months.";
    }else if(act=="regent"){
        if(!h.contains("regent"))return "A regent is needed only before the ruler turns 16.";
        if(text(h,"regent")==choice)return "Already serving as regent.";
        auto choices=regents(w,t);
        if(std::find(choices.begin(),choices.end(),choice)==choices.end())return "Choose an adult member of the council or family.";
    }else if(act=="educate"){
        auto id=text(h,"student");
        if(lives(w,id))return "A pupil is already receiving instruction.";
        if(!lives(w,choice) || age(w,records(w).at(choice))>=16)return "Tutoring starts before age 16.";
        auto options=heirs(w,t);
        if(choice!=ruler && std::find(options.begin(),options.end(),choice)==options.end())return "Choose a young ruler or a successor.";
        if(num(records(w).at(choice),"lessons")>=2)return "This pupil has completed both courses.";
    }else if(act=="adopt"){
        if(month(w)<num(h,"nomination_until")&&lives(w,text(h,"designated")))return "Wait until the current nomination can be changed.";
        if(age(w,p)<26)return "The ruler must be at least 26.";
        if(p.contains("adopted_heir"))return "This ruler has already adopted a child.";
    }else if(act=="festival"){
        if(month(w)<num(h,"festival_until"))return "Hold one festival every three years.";
        if(num(h,"legitimacy")>=100)return "Legitimacy is already at its maximum.";
    }else if(act=="abdicate"){
        if(age(w,p)<50)return "Voluntary retirement starts at age 50.";
        auto heir=role(w,t,"heir");
        if(!lives(w,heir)||age(w,records(w).at(heir))<18)return "A living adult heir is required.";
        if(!choice.empty()&&choice!=heir)return "The named successor has changed.";
    }else if(act=="elders"){
        if(!h.contains("legacy"))return "Establish a permanent legacy first.";
        if(num(h,"renown")<20)return "Requires 20 renown.";
        if(month(w)<num(h,"elders_until"))return "The elders convene once every five years.";
        if(num(c,"stability")>=100)return "Stability is already at its maximum.";
    }else if(act=="legacy"){
        if(!skill(choice))return "Choose a tradition.";
        if(h.contains("legacy"))return "Your family has already chosen a tradition.";
        if(num(h,"renown")<30)return "Requires 30 renown. Earn renown each January.";
    }else return "Unknown household action.";
    if(num(c,"treasury")<price(act))return "Requires "+std::to_string(price(act))+" gold.";
    return "";
}

inline json order(json& w,const string& tag,const json& in){
    const auto act=text(in,"action"),arg=text(in,"target");
    const auto why=block(w,tag,act,arg);
    if(!why.empty())return systems::result(false,why);
    if(act=="marry")return wed(w,tag,arg);
    auto& c=w["countries"][tag];auto& h=w["people"]["clans"][tag];auto& r=w["people"]["records"];
    const auto ruler=role(w,tag,"ruler");const auto field=text(in,"field");
    if(act=="educate"&&(!skill(field)||num(r.at(arg).at("skills"),field)>=6))
        return systems::result(false,"Choose a skill below 6.");
    c["treasury"]=state_finance::money(num(c,"treasury")-price(act));
    string line;int art=1;
    if(act=="designate"){
        h["designated"]=arg;h["nomination_until"]=month(w)+12;
        assign(w,tag,"heir",arg);
        line="The council confirmed "+name(w,arg)+" as heir.";art=4;
    }else if(act=="regent"){
        h["regent"]=arg;line=name(w,arg)+" now serves as regent.";
    }else if(act=="educate"){
        h["student"]=arg;h["education"]=field;h["graduation"]=month(w)+12;
        line=name(w,arg)+" began a year of "+field+" training.";art=3;
    }else if(act=="adopt"){
        auto ward=family_member(w,tag,text(c,"dynasty"),"adopted",10,(hash_id(tag+ruler)%2)==1);
        r[ward]["adopted_by"]=ruler;r[ruler]["adopted_heir"]=ward;
        h["designated"]=ward;h["nomination_until"]=month(w)+12;
        assign(w,tag,"heir",ward);
        line=name(w,ruler)+" adopted "+name(w,ward)+" and named a new heir.";art=4;
    }else if(act=="festival"){
        h["legitimacy"]=std::min(100.,num(h,"legitimacy")+12);
        h["festival_until"]=month(w)+36;systems::reputation(w,tag,2,0);
        line="The clan hosted a shrine festival and renewed its oaths.";art=6;
    }else if(act=="abdicate"){
        ascend(w,tag,true);sync_households(w);
        return systems::result(true,"The new ruler has taken office.");
    }else if(act=="elders"){
        h["renown"]=int(num(h,"renown"))-20;h["elders_until"]=month(w)+60;
        c["stability"]=std::min(100.,num(c,"stability")+3.);
        line="The clan elders settled local disputes. Stability increased by up to 3.";art=1;
    }else if(act=="legacy"){
        h["renown"]=int(num(h,"renown"))-30;h["legacy"]=arg;
        line="The clan established a permanent "+arg+" tradition.";art=0;
    }
    journal(w,tag,art,line);sync_households(w);
    return systems::result(true,line);
}

// Both the interface and settlement call the same projection. It uses only
// the living officeholder's skills, including during a regency.
inline json benefits(const json& w,const string& tag){
    const auto& h=clan(w,tag);
    const auto& stats=obj(obj(records(w),advisor(w,tag)),"skills");
    const auto kind=text(h,"origin"),legacy=text(h,"legacy");
    const int adm=int(num(stats,"administrative")),dip=int(num(stats,"diplomatic")),mil=int(num(stats,"military"));
    const int legitimacy=int(num(h,"legitimacy"));
    const int ties=legitimacy>=75?1:0;
    return {{"gold",adm*2+(kind=="Mariners"?8:kind=="Landholders"?4:0)+(legacy=="administrative"?20:0)},
        {"prestige",(dip>=4?1:0)+(kind=="Landholders"?1:0)+(legacy=="diplomatic"?2:0)},
        {"manpower",mil*25+(kind=="Wardens"?200:0)+(legacy=="military"?300:0)},
        {"research",kind=="Scholars"?75:0},{"renown",2+ties+(dip>=5?1:0)}};
}
inline void yearly(json& w,const string& tag){
    auto& c=w["countries"][tag];auto& h=w["people"]["clans"][tag];
    const auto payout=benefits(w,tag);
    const auto before=num(c,"manpower");
    c["treasury"]=state_finance::money(num(c,"treasury")+num(payout,"gold"));
    c["manpower"]=int(std::max(before,std::min(num(c,"manpower_capacity"),before+num(payout,"manpower"))));
    if(c.contains("jp_research"))c["jp_research"]["points"]=num(c["jp_research"],"points")+num(payout,"research");
    systems::reputation(w,tag,num(payout,"prestige"),0.);
    h["renown"]=std::min(100,int(num(h,"renown")+num(payout,"renown")));
    int change=(text(h,"origin")=="Stewards"?1:0)+(num(c,"stability")>=60?2:num(c,"stability")<40?-3:0);
    change+=role(w,tag,"heir").empty()?-4:1;
    change-=int(num(c,"war_exhaustion")/30.);
    h["legitimacy"]=std::clamp(int(num(h,"legitimacy"))+change,0,100);
    if(num(h,"legitimacy")<40)c["stability"]=std::max(0.,num(c,"stability")-3);
    else if(num(h,"legitimacy")>=80)c["stability"]=std::min(100.,num(c,"stability")+1);
}
inline void birth(json& w,const string& t,const string& id,int index){
    auto& r=w["people"]["records"];
    if(!lives(w,id))return;
    const auto partner=text(r.at(id),"partner");
    if(!lives(w,partner))return;
    const bool female=text(r.at(id),"sex")=="female";
    const auto father=female?partner:id,mother=female?id:partner;
    if(text(r[mother],"sex")!="female"||text(r[father],"sex")!="male")return;
    const auto ma=age(w,r[mother]),fa=age(w,r[father]);
    if(ma<18||ma>45||fa<18||fa>70||index<num(r[mother],"last_birth_month",-1000)+num(rules(w),"birth_cooldown_months",12))return;
    if(random(w)>=num(rules(w),"monthly_birth_chance",.02))return;
    const auto child=family_member(w,t,text(seat(w,t),"dynasty"),"child",0,random(w)<.5);
    auto& p=r[child];p["parents"]=json::array({father,mother});p["birth_month"]=int(num(w.at("date"),"month",1));
    p["birth_day"]=1;p["birth_precision"]="day";r[mother]["last_birth_month"]=index;
    journal(w,t,3,name(w,child)+" was born to "+name(w,father)+" and "+name(w,mother)+".");
}
inline void plan(json& w,const string& t,int index){
    auto& c=w["countries"][t];auto& h=w["people"]["clans"][t];
    if(int(num(h,"renown"))>=30&&!h.contains("legacy")){
        const auto& stats=obj(obj(records(w),advisor(w,t)),"skills");
        string best="administrative";
        for(const auto key:{"diplomatic","military"})if(num(stats,key)>num(stats,best))best=key;
        order(w,t,{{"action","legacy"},{"target",best}});
    }
    const auto funds=num(c,"treasury");
    if(num(c,"stability")<60&&block(w,t,"elders","").empty()){order(w,t,{{"action","elders"}});return;}
    if(funds>110&&num(h,"legitimacy")<50&&block(w,t,"festival","").empty()){order(w,t,{{"action","festival"}});return;}
    if(funds>130 && role(w,t,"heir").empty()&&block(w,t,"adopt","").empty()){order(w,t,{{"action","adopt"}});return;}
    if(funds>80 && !bachelor(w,t).empty()){
        int best=-1;string choice;
        for(const auto& [other,partner]:w.at("countries").items()){
            if(other==text(w,"player_tag")||!active(partner)||other==t)continue;
            const int score=md::opinion(w,t,other)+int(hash_id(t+other+std::to_string(index))%20);
            if(score>best&&marriage_block(w,t,other).empty()){choice=other;best=score;}
        }
        if(choice.empty()&&local_match(w,t))choice="local";
        if(!choice.empty()){wed(w,t,choice);return;}
    }
    if(funds>65 && !h.contains("student")){
        for(auto key:{"ruler","heir"}){
            auto id=role(w,t,key);
            if(!block(w,t,"educate",id).empty())continue;
            for(auto field:{"administrative","diplomatic","military"}){
                if(num(records(w).at(id).at("skills"),field)<6){
                    order(w,t,{{"action","educate"},{"target",id},{"field",field}});return;
                }
            }
        }
    }
}
inline void tick(json& w,int index){
    auto& r=w["people"]["records"];
    for(auto& [t,c]:w.at("countries").items()){
        if(!active(c))continue;
        if(clan(w,t).empty())setup(w);
        auto& h=w["people"]["clans"][t];
        if(!lives(w,role(w,t,"ruler")))ascend(w,t,false);
        const auto pupil=text(h,"student");
        if(!pupil.empty() && (!lives(w,pupil)||num(h,"graduation")<=index)){
            const auto key=text(h,"education");
            if(lives(w,pupil)&&skill(key)){
                auto& p=r.at(pupil);
                p["skills"][key]=std::min(6,int(num(p["skills"],key))+1);
                p["lessons"]=int(num(p,"lessons"))+1;
                journal(w,t,3,name(w,pupil)+" completed "+key+" training. Skill +1.");
            }
            h.erase("student");h.erase("graduation");h.erase("education");
        }
        birth(w,t,role(w,t,"ruler"),index);
        birth(w,t,role(w,t,"heir"),index);
        reconcile(w,t);
        if((index-1)%12==0)yearly(w,t);
        if(t!=text(w,"player_tag") && index%6==int(hash_id(t)%6))plan(w,t,index);
    }
    for(auto& [key,relation]:w["military"]["relations"].items()){
        if(!relation.contains("jp_ties_until"))continue;
        auto bar=key.find('|');if(bar==string::npos)continue;
        auto a=key.substr(0,bar),b=key.substr(bar+1);
        const bool breached=md::war(w,a,b);
        if(breached)md::break_clan_pact(w,relation,a,b);
        else if(index>=num(relation,"jp_ties_until")||!active(seat(w,a))||!active(seat(w,b))){
            relation.erase("jp_ties_until");
        }else if((index-1)%12==0){
            relation["opinion"]=std::min(200.,num(relation,"opinion")+2.);
        }
    }
    sync_households(w);
}
// National modifiers use percentage points, except decay (infamy per month).
// Keep the arithmetic shared by the monthly simulation and the visible breakdown.
// Only the UI requests member rows, never the monthly country loop.
struct Influence {
    double income=0,trade=0,upkeep=0,decay=0;
    void add(const Influence& part){
        income+=part.income; trade+=part.trade; upkeep+=part.upkeep; decay+=part.decay;
    }
    json values() const {
        return {{"income",income},{"trade",trade},{"upkeep",upkeep},{"decay",decay}};
    }
};
inline Influence council(const json& w,const string& t,json* rows=nullptr){
    Influence total;
    const auto& c=seat(w,t);const auto& h=clan(w,t);
    if(!japan(w)||!active(c)||h.empty())return total;
    const auto ruler=role(w,t,"ruler"),regent=text(h,"regent"),consort=role(w,t,"consort"),heir=role(w,t,"heir");
    const bool minority=lives(w,regent);
    const auto& governor=minority?regent:ruler;
    auto contribute=[&](const json& p,const char* office,const Influence& bonus,bool active,const char* note){
        total.add(bonus);
        if(!rows)return;
        auto line=bonus.values();
        line["person"]=p;line["person"]["age"]=age(w,p);
        line["role"]=office;line["active"]=active;line["note"]=note;
        rows->push_back(std::move(line));
    };
    auto family=[&](const string& id,const char* office,double weight,const char* note){
        if(!lives(w,id))return;
        const auto& p=records(w).at(id);
        const auto& skills=obj(p,"skills");
        const auto adm=(num(skills,"administrative")-3.)*weight;
        const auto dip=(num(skills,"diplomatic")-3.)*weight;
        const auto mil=(num(skills,"military")-3.)*weight;
        contribute(p,office,{adm*1.5,dip,-mil*1.5,dip*.05},weight>0,note);
    };
    family(ruler,"Ruler",minority?0.:1.,minority?"The regent governs until age 16.":"Governs in person at full influence.");
    if(minority)family(regent,"Regent",1.,"Governs at full influence in place of the minor.");
    if(consort!=governor)family(consort,"Consort",.4,"Shares court duties at 40% influence.");
    if(!heir.empty()&&heir!=consort&&lives(w,heir)){
        const bool adult=age(w,records(w).at(heir))>=16;
        family(heir,"Heir",heir==governor||!adult?0.:.2,heir==governor?"Already counted as regent.":adult?"Assists the council at 20% influence.":"Begins council duties at age 16.");
    }
    for(const auto& item:md::array(c,"employed_advisors")){
        const auto& id=item.get_ref<const string&>();
        if(!lives(w,id))continue;
        const auto& p=records(w).at(id);
        const auto& stats=obj(p,"skills");const auto job=text(p,"advisor_trait");
        Influence effect;
        const char* title;const char* description;
        if(job=="steward"){
            title="Steward";description="Adds 1% income plus 1% per ADM.";effect.income=1+num(stats,"administrative");
        }else if(job=="quartermaster"){
            title="Quartermaster";description="Cuts army upkeep by 1% plus 1% per MIL.";effect.upkeep=-1-num(stats,"military");
        }else{
            title="Negotiator";description="Removes 0.05 infamy plus 0.05 per DIP.";effect.decay=.05*(1+num(stats,"diplomatic"));
        }
        const bool engaged=id!=governor&&id!=consort&&id!=heir;
        contribute(p,title,engaged?effect:Influence{},engaged,engaged?description:"Specialist duties suspended while governing.");
    }
    return total;
}
inline json council_view(const json& w,const string& t){
    auto rows=json::array();
    auto amounts=council(w,t,&rows);
    return {{"members",std::move(rows)},{"totals",amounts.values()}};
}
inline json view(const json& w,const string& t){
    if(!japan(w)||!active(seat(w,t))||clan(w,t).empty())return systems::result(false,"No active Japanese household.");
    const auto& h=clan(w,t);const auto& c=seat(w,t);
    json result={{"ok",true},{"dynasty",text(c,"dynasty")},{"month",month(w)},{"clan",h},{"income",benefits(w,t)},
        {"council",council_view(w,t)},{"origin_effect",origin_effect(text(h,"origin"))},{"heirs",heirs(w,t)},{"regents",regents(w,t)},
        {"household",obj(c,"household_people")},{"applicant",bachelor(w,t)},{"matches",json::array()},
        {"people",json::object()},{"locked",json::object()},{"costs",json::object()}};
    for(const string id:md::array(c,"court_people")){
        if(!records(w).contains(id))continue;
        const auto& p=records(w).at(id);
        if(!alive(p) || ((wears(p,"agent")||wears(p,"general")||wears(p,"admiral"))&&
            !wears(p,"heir")&&!wears(p,"ruler")&&!wears(p,"cadet")&&!wears(p,"child")&&!wears(p,"advisor")&&!wears(p,"retired_ruler")))continue;
        auto row=p;
        row["age"]=alive(p)?age(w,p):int(num(p,"age_at_death",age(w,p)));
        row["direct"]=child_of(p,role(w,t,"ruler"));
        if(lives(w,text(p,"partner")))row["spouse_name"]=name(w,text(p,"partner"));
        for(const auto key:{"regent","designate","educate"})row["blocked"][key]=block(w,t,key,id);
        result["people"][id]=std::move(row);
    }
    for(const auto key:{"festival","adopt","abdicate","legacy","elders","regent","designate","educate"}){
        result["costs"][key]=price(key);
        result["locked"][key]=block(w,t,key,string(key)=="legacy"?"administrative":"");
    }
    for(const auto& [other,dest]:w.at("countries").items()){
        if(other==t||!active(dest))continue;
        result["matches"].push_back({{"tag",other},{"name",text(dest,"short_name",other)},{"lord",name(w,role(w,other,"ruler"))},
            {"opinion",md::opinion(w,t,other)},{"until",num(md::relation(w,t,other),"jp_ties_until")},
            {"blocked",marriage_block(w,t,other)}});
    }
    if(local_match(w,t))result["matches"].push_back({{"tag","local"},{"name","Local household"},{"lord","Local household"},
        {"opinion",0},{"until",0},{"blocked",marriage_block(w,t,"local")}});
    return result;
}
} // namespace house

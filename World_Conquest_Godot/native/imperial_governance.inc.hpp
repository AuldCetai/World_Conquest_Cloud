// Included inside jp_service. Court membership follows capital geography and
// government, never a country-ID prefix. Support belongs to the current ruler.
inline bool japanese_capital(const json& w,const std::string& tag){
 return jp_shogunate::japanese_capital(w,tag);
}
inline bool court_member(const json& w,const std::string& tag){return tag!="Neutral"&&text(obj(obj(w,"countries"),tag),"government_type")=="monarchy"&&text(obj(obj(obj(w,"countries"),tag),"reforms"),"1")=="japanese_clans"&&text(obj(obj(w,"countries"),tag),"primary_culture")=="Japanese"&&japanese_capital(w,tag)&&owns(w,tag);}
inline double support(const json& w,const std::string& tag){return num(obj(obj(obj(w,"ronin_court"),"court"),"support"),tag);}
inline std::string ruler_id(const json& w,const std::string& tag){return text(obj(obj(obj(w,"countries"),tag),"household_people"),"ruler");}
inline double support_delta(const json& w,const std::string& tag,json* breakdown=nullptr){
 if(!court_member(w,tag))return 0.;
 double result=0;auto add=[&](const std::string& name,double v){result+=v;if(breakdown&&std::abs(v)>1e-9)(*breakdown)[name]=v;};
 const auto& court=obj(obj(w,"ronin_court"),"court");const auto& p=obj(obj(obj(w,"people"),"records"),ruler_id(w,tag));
 add("Emperor's sponsoring clan",text(court,"sponsor")==tag?.05:0.);
 add("Ownership of Kyoto",text(obj(obj(w,"provinces"),jp_shogunate::kyoto),"owner")==tag?.1:0.);
 add("Ruler legitimacy",-.2+.003*std::clamp(num(p,"legitimacy",100),0.,100.));
 for(const auto& [id,m]:obj(p,"modifiers").items())if(num(m,"expires_day",1e9)>num(w,"day")&&num(m,"expires_month",1e9)>month(w)){
  if(id=="favor_of_the_emperor")add("Favor of the Emperor",.25);
  if(id=="ire_of_the_emperor")add("Ire of the Emperor",-.25);
 }
 return result;
}
inline std::string claimant(const json& w){
 std::string best;double maximum=-1;
 for(const auto& [tag,c]:obj(w,"countries").items())if(court_member(w,tag)){
  const auto& p=obj(obj(obj(w,"people"),"records"),ruler_id(w,tag));if(!people::alive(p))continue;
  if(support(w,tag)>maximum){best=tag;maximum=support(w,tag);}
 }
 return best;
}
inline void court_review(json& w){
 if(!enabled(w))return;
 auto& court=w["ronin_court"]["court"];
 if(!court.contains("title_holder")){const auto incumbent=jp_shogunate::holder(w);court["title_holder"]=incumbent;if(!incumbent.empty())court["support"][incumbent]=50.;}
 const auto previous=text(court,"shogun_person");
 const bool died=!previous.empty()&&(!obj(w["people"],"records").contains(previous)||!people::alive(w["people"]["records"][previous]));
 for(const auto& [tag,c]:w["countries"].items())if(court_member(w,tag)){
  const auto ruler=ruler_id(w,tag),old=text(obj(court,"support_rulers"),tag);
  if(!old.empty()&&old!=ruler)court["support"][tag]=0.;
  if(!obj(court,"support").contains(tag))court["support"][tag]=0.;
  court["support_rulers"][tag]=ruler;
 }
 if(died||!court_member(w,text(court,"title_holder"))){
  const auto next=claimant(w);court["title_holder"]=next;court["shogun_person"]=ruler_id(w,next);
  if(died)note(w,"After the shogun's death, "+origin_name(w,next)+" received the title with the greatest imperial support.");
 }else if(previous.empty())court["shogun_person"]=ruler_id(w,text(court,"title_holder"));
 const auto emperor=text(court,"emperor");
 if(!obj(w["people"],"records").contains(emperor)||!people::alive(w["people"]["records"][emperor])){
  const bool opening=emperor.empty()&&people::year(w)==1400;const auto sponsor=text(court,"sponsor",text(court,"title_holder"));
  const auto id=people::create(w,sponsor,opening?"Go-Komatsu":people::service_name(w,sponsor,"emperor"),"emperor",opening?1377:people::year(w)-22,opening?"Yamato":family(w,sponsor));
  court["emperor"]=id;court["sponsor"]=sponsor;w["people"]["records"][id]["source"]=opening?"Historical opening Emperor":"Simulated imperial succession";
 }
}
inline std::string court_block(const json& w,const std::string& tag,const std::string& action){
 if(!enabled(w)||!court_member(w,tag))return "Requires the Japanese Clans reform, Japanese primary culture and a capital in Japan.";
 const auto& c=w["countries"][tag];const auto& court=w["ronin_court"]["court"];
 if(action=="influence"){
  if(month(w)<num(obj(court,"last_influence"),tag,-100)+3)return "An audience is available once every three months.";
  if(num(c,"treasury")<state_finance::price(w,tag,25)||num(c,"prestige")<5)return "Requires 25 gold before inflation and 5 prestige.";
  if(support(w,tag)>=100)return "The Emperor already gives full support.";return "";
 }
 if(action=="depose"){
  const auto& kyoto=obj(obj(w,"provinces"),jp_shogunate::kyoto);
  if(text(kyoto,"owner")!=tag||!military_detail::title(w,kyoto,"cores",tag))return "Requires ownership and a core on Kyoto.";
  if(num(c,"prestige")<80||num(obj(obj(w["people"],"records"),ruler_id(w,tag)),"legitimacy",100)<40)return "Requires 80 prestige and 40 ruler legitimacy.";
  if(month(w)<num(court,"last_deposition",-100)+12)return "An emperor was deposed within the last twelve months.";return "";
 }
 if(action!="petition")return "Unknown court action.";
 const auto holder=jp_shogunate::holder(w);
 if(holder==tag)return "Your clan already holds the shogunate.";
 if(support(w,tag)<60)return "At least 60 imperial support is required.";
 if(!holder.empty()&&support(w,tag)<support(w,holder)+10)return "Exceed the incumbent's support by at least 10.";
 if(num(c,"prestige")<25)return "At least 25 prestige is required; investiture costs 20.";
 if(text(obj(obj(w,"provinces"),jp_shogunate::kyoto),"owner")!=tag)return "Ownership of Kyoto is required.";
 if(month(w)<num(court,"last_appointment",-100)+12)return "An investiture occurred within the last twelve months.";return "";
}
inline json court_order(json& w,const std::string& tag,const std::string& action){
 const auto blocked=court_block(w,tag,action);if(!blocked.empty())return systems::result(false,blocked);
 auto& c=w["countries"][tag];auto& court=w["ronin_court"]["court"];
 if(action=="influence"){
  const auto& p=obj(obj(w["people"],"records"),ruler_id(w,tag));const double gain=std::max(2.,10.+num(obj(p,"skills"),"diplomatic")-num(c,"infamy")*.1);
  court["support"][tag]=std::min(100.,support(w,tag)+gain);court["last_influence"][tag]=month(w);
  c["treasury"]=state_finance::money(num(c,"treasury")-state_finance::price(w,tag,25));c["prestige"]=num(c,"prestige")-5;return systems::result(true,"The imperial audience strengthened your support.");
 }
 if(action=="depose"){
  const auto old_emperor=text(court,"emperor");const auto old_clan=text(court,"sponsor");
  if(!old_emperor.empty())people::kill(w,old_emperor);
  c["prestige"]=num(c,"prestige")-80;auto& ruler=w["people"]["records"][ruler_id(w,tag)];ruler["legitimacy"]=num(ruler,"legitimacy",100)-40;
  const auto emperor=people::create(w,tag,people::service_name(w,tag,"emperor"),"emperor",people::year(w)-18-int(people::random(w)*25),family(w,tag));
  court["emperor"]=emperor;court["sponsor"]=tag;court["last_deposition"]=month(w);
  for(const auto& [observer,other]:w["countries"].items())if(observer!=tag&&(observer==old_clan||text(military_detail::relation(w,observer,old_clan),"status")=="alliance")){
   w["military"]["relations"][military_detail::pair(observer,tag)]["emperor_deposition"][observer]={{"month",month(w)},{"offender",tag}};
  }
  note(w,origin_name(w,tag)+" deposed the Emperor and installed a member of its own family.");return systems::result(true,"A new Emperor has ascended the Chrysanthemum Throne.");
 }
 court["title_holder"]=tag;court["shogun_person"]=ruler_id(w,tag);court["last_appointment"]=month(w);c["prestige"]=num(c,"prestige")-20;
 note(w,"The Emperor invested "+origin_name(w,tag)+" with the shogunal title.");return systems::result(true,"Imperial investiture completed.");
}
inline void court_month(json& w){
 if(!enabled(w))return;court_review(w);auto& court=w["ronin_court"]["court"];
 if(num(court,"last_month",-1)>=month(w))return;court["last_month"]=month(w);
 for(const auto& [tag,c]:w["countries"].items())if(court_member(w,tag))court["support"][tag]=std::clamp(support(w,tag)+support_delta(w,tag),0.,100.);
}
inline json court_view(const json& w,const std::string& tag){
 const auto& court=obj(obj(w,"ronin_court"),"court");json standings=json::array();
 for(const auto& [id,c]:obj(w,"countries").items())if(court_member(w,id)){
  const auto person=ruler_id(w,id);json breakdown=json::object();const auto delta=support_delta(w,id,&breakdown);
  standings.push_back({{"tag",id},{"name",origin_name(w,id)},{"ruler",person},{"ruler_name",text(obj(obj(w["people"],"records"),person),"name")},{"support",support(w,id)},{"monthly_change",delta},{"breakdown",breakdown}});
 }
 std::sort(standings.begin(),standings.end(),[](const auto& a,const auto& b){if(num(a,"support")==num(b,"support"))return text(a,"tag")<text(b,"tag");return num(a,"support")>num(b,"support");});
 json sources=json::object();const auto monthly=support_delta(w,tag,&sources);const auto next=claimant(w);return {{"ok",true},{"member",court_member(w,tag)},{"holder",jp_shogunate::holder(w)},{"emperor",text(court,"emperor")},{"sponsor",text(court,"sponsor")},{"claimant",next},{"claimant_person",ruler_id(w,next)},{"claimant_name",text(obj(obj(w["people"],"records"),ruler_id(w,next)),"name")},{"monthly_change",monthly},{"breakdown",sources},{"shogun_person",ruler_id(w,jp_shogunate::holder(w))},{"shogun_name",text(obj(obj(w["people"],"records"),ruler_id(w,jp_shogunate::holder(w))),"name")},{"annual_support",court_member(w,tag)?5.:0.},{"support",support(w,tag)},{"standings",standings},{"influence_reason",court_block(w,tag,"influence")},{"petition_reason",court_block(w,tag,"petition")},{"depose_reason",court_block(w,tag,"depose")}};
}
inline void court_ai(json& w,const std::string& tag){
 if(!enabled(w)||tag==text(w,"player_tag")||!court_member(w,tag))return;
 if(court_block(w,tag,"petition").empty()){court_order(w,tag,"petition");return;}
 const auto& c=w["countries"][tag];if(num(c,"treasury")>150&&num(c,"prestige")>=35&&court_block(w,tag,"influence").empty())court_order(w,tag,"influence");
 // A threatened, strongly supported ruler may overthrow a hostile sponsor.
 if(num(c,"prestige")>=95&&support(w,tag)>=60&&text(obj(w["ronin_court"],"court"),"sponsor")!=tag&&court_block(w,tag,"depose").empty())court_order(w,tag,"depose");
}

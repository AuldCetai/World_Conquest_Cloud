// Included in jp_service. One saved pool per company kind, shared by every realm.
inline bool japanese_capital(const json& w,const std::string& tag);
inline bool pool_available(const json& w,const std::string& tag,const std::string& kind){
 const bool japanese=japanese_capital(w,tag);
 if((kind=="ronin"&&japanese)||(kind=="mercenary"&&!japanese))return true;
 const auto& ps=obj(w,"provinces");
 auto qualifies=[&](const json& p){
  if(!military_detail::national_land(p))return false;
  static const std::set<std::string> regions={"Hokkaido","Tohoku","Kanto","Chubu","Kansai","Chugoku","Shikoku","Kyushu and islands","Japan"};
  const bool local=regions.count(text(p,"region"));
  return (kind=="ronin"&&local)||(kind=="mercenary"&&!local);
 };
 if(auto ids=ContactScope::owned(w,tag)){
  for(const auto& id:*ids)if(qualifies(ps.at(id)))return true;
 }else for(const auto& p:ps)if(province_owner(p)==tag && qualifies(p))return true;
 return false;
}
inline void initialize_mercenaries(json& w){
 auto& model=w["ronin_court"];if(model.value("mercenaries_initialized",false))return;
 model["mercenaries_initialized"]=true;std::vector<std::string> origins,exiles;
 for(const auto& [tag,c]:w["countries"].items())if(tag!="Neutral"&&!japanese_capital(w,tag)&&owns(w,tag))origins.push_back(tag);
 if(origins.empty())for(const auto& [tag,c]:w["countries"].items())if(tag!="Neutral"&&owns(w,tag))origins.push_back(tag);
 if(origins.empty())return;
 for(const auto& [tag,c]:w["countries"].items())if(tag!="Neutral"&&!owns(w,tag)){
  bool claim=false;for(const auto& p:obj(w,"provinces"))if(military_detail::title(w,p,"cores",tag)){claim=true;break;}
  if(claim)exiles.push_back(tag);
 }
 static const char* names[]={"Jade Banner","Northern Spears","River Guard","Iron Company","White Crane","Mountain Shields","Golden Lances","Azure Company","Red Willow","Stone Gate","Silver Tiger","Longbow Company","Eastern Watch","Restoration League","Exiles' Covenant"};
 for(int i=0;i<15;++i){const auto& origin=i>=13&&!exiles.empty()?exiles[(i-13)%exiles.size()]:origins[i%origins.size()];const auto id=add_company(w,origin,infantry(w,3+i%5),names[i],true);auto& c=model["companies"][id];c["kind"]="mercenary";c["allows_promise"]=i>=13;}
}

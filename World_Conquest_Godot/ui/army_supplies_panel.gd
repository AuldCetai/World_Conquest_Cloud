extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
func configure(host: Control) -> void:
 app=host;name="Army Supplies";refresh()
func refresh() -> void:
 for child in get_children():remove_child(child);child.queue_free()
 var data:=Native.invoke("army_supplies");var c:Dictionary=data.get("country",{});var s:Dictionary=data.get("supply",{})
 app._label(self,"Army equipment & monthly supplies").add_theme_font_size_override("font_size",23)
 app._label(self,"Soldiers: %.0f   |   Weapon coverage: %.1f%%   |   Equipment effectiveness: %.1f%%"%[s.get("men",0),100*float(s.get("coverage",1)),100*float(s.get("effectiveness",1))]).autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 app._label(self,"Iron: %.2f reserve / +%.2f monthly\nSaltpeter: %.2f reserve / +%.2f supply / %.2f demand monthly"%[c.get("weapon_iron",0),s.get("iron_income",0),c.get("weapon_saltpeter",0),s.get("saltpeter_income",0),s.get("saltpeter_demand",0)])
 app._label(self,"Horses: %.2f reserve / +%.2f monthly"%[c.get("weapon_horses",0),s.get("horse_income",0)]).tooltip_text="Military horse supply from Pastures and Livestock provinces. Stored for future use; recruitment and consumption rules are unchanged."
 app._label(self,"Smithies %.0f   |   Armories %.0f   |   Gun workshops %.0f\nLast month: %.0f weapons made   |   Stored for future armies: %.0f"%[s.get("smithies",0),s.get("armories",0),s.get("gun_workshops",0),s.get("weapons_created",0),s.get("reserve",0)])
 var stock:Array=c.get("weapon_stock",[0,0,0]);var mix:Array=s.get("quality_mix",[0,0,0])
 for i in 3:app._label(self,"%s weapons: %.0f total / %.0f in army mix"%[["Common","Service","Fine"][i],stock[i],mix[i]])
 app._label(self,"Gunpowder ammunition fill: %.1f%%"%(100*float(c.get("weapon_ammo_ratio",1))))
 var row:=HBoxContainer.new();add_child(row)
 for i in 3:
  var button: Button=app._button(row,["Common","Service","Fine"][i],func():await app._act("weapon_policy",{"quality":i});refresh())
  button.toggle_mode=true;button.button_pressed=int(c.get("weapon_quality_target",1))==i
  button.tooltip_text=["Smithies; 0.02 iron per weapon.","An Armory or gun workshop; 0.04 iron per weapon.","Three Armory levels, two gun workshops, or Modernization 3; 0.06 iron per weapon."][i]
 app._label(self,"Monthly production is limited by iron. Firearms and artillery consume saltpeter. Weapons wear and are lost with casualties. Armies draw a mixture from the national stockpile; shortages reduce effectiveness. Higher grades automatically replace common equipment as stocks grow.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART

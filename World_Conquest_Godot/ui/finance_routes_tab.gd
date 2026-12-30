extends "res://ui/finance_menu.gd"
## Reuse the existing live route ledger, picker and trade-policy actions.
func configure_routes(rows: Array[Dictionary], markets: Array[Dictionary], selected: String, merchants: Dictionary) -> void:
 name="Trade Routes"
 theme=Style.make_theme()
 _rows.assign(rows)
 _build_routes(markets,selected)
 _update_merchant(merchants)

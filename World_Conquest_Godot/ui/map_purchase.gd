extends RefCounted
const Native = preload("res://ui/native_campaign.gd")
static func open(app: Control, target: String) -> void:
	var result := Native.invoke("map_purchase_options", {"country":target})
	var body: VBoxContainer = app._dialog("Purchase Maps")
	body.custom_minimum_size.x = 560
	app._label(body, "Only fully charted regions can be sold. Maps reveal geography, never current army sight.").autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if not result.get("ok", false): app._label(body, str(result.get("message", "Unavailable")))
	elif result.get("regions", []).is_empty(): app._label(body, "This nation has no fully charted region unknown to us.").autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for offer: Dictionary in result.get("regions", []):
		var button: Button = app._button(body, "%s - %.2f gold" % [offer.region, offer.gold], func():
			await app._act("purchase_maps", {"country":target, "region":offer.region})
			body.get_meta("dialog").queue_free())
		button.disabled = not str(offer.reason).is_empty()
		button.tooltip_text = "%d new locations. Seller opinion: %+.0f. Strategic acceptance %.1f / 65.\n%s" % [offer.new_locations, offer.opinion, offer.acceptance, offer.reason if not str(offer.reason).is_empty() else "Seller agrees at this price. Quotes are checked again on purchase."]
	app.PopupLayout.show_body(body)

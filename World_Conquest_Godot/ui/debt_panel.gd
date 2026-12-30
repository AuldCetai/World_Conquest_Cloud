extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control

func configure(host: Control) -> void:
	app = host
	refresh()

func refresh() -> void:
	for child: Node in get_children(): remove_child(child); child.queue_free()
	var country: Dictionary = app.state.countries[app.state.player_tag]
	app._label(self, "Administration and credit")
	var capacity: Label = app._label(self, "Governed territories: %d / %.1f administrative capacity" % [country.get("governed_territories", 0), country.get("administrative_capacity", 0)])
	capacity.mouse_filter = Control.MOUSE_FILTER_STOP
	capacity.tooltip_text = "Capacity = base + development contribution + Courthouses + national modifiers. Excess territories grow corruption monthly. Courthouses require at least 5 total development."
	app._label(self, "Corruption %.2f%% | Inflation %.2f%% | Credit %.1f / 100" % [country.get("corruption", 0), country.get("inflation", 0), country.get("credit", 0)])
	var loans: Dictionary = country.get("loans", {})
	var total := 0.0
	var interest := 0.0
	for loan: Dictionary in loans.values():
		total += float(loan.principal)
		interest += float(loan.principal) * float(loan.annual_rate) / 12.0
	app._label(self, "Debt %.2f gold | Monthly interest %.2f | Loans %d / 5" % [total, interest, loans.size()])
	var row := HFlowContainer.new(); add_child(row)
	var borrow: Button = app._button(row, "Take loan", func(): await app._act("take_loan"); refresh())
	borrow.tooltip_text = "100 gold for 365 days. Base 15% annual interest, paid monthly. Credit lowers new-loan rates to a 5% floor. Borrowing adds 0.10 inflation. Timely repayments earn credit at the next yearly review."
	borrow.disabled = loans.size() >= 5 or int(country.get("bankrupt_until", -1)) > int(app.state.day)
	var bankruptcy: Button = app._button(row, "Declare bankruptcy", _confirm_bankruptcy)
	bankruptcy.disabled = loans.is_empty() and float(country.get("treasury", 0)) >= 0
	bankruptcy.tooltip_text = "Clear debt and inflation; dismiss all hired forces. Stability -100, ruler legitimacy -40, owned provincial Authority -10, prestige -30, credit -25. For 5 years: no loans, income -25%, power costs +25%."
	for id: String in loans:
		var loan: Dictionary = loans[id]
		var entry := HBoxContainer.new(); add_child(entry)
		app._label(entry, "%s | %.2f gold | %.1f%% yearly | Due %s" % [id, loan.principal, 100.0 * float(loan.annual_rate), preload("res://ui/campaign_date.gd").expires(int(loan.due_day),app.state)])
		var due := snappedf(float(loan.principal) * (1.0 + float(loan.annual_rate) * maxf(0, float(app.state.day) - float(loan.get("last_interest_day", loan.get("start_day", app.state.day)))) / 365.0), 0.01)
		var repay: Button = app._button(entry, "Repay", func(): await app._act("repay_loan", {"loan": id}); refresh())
		repay.disabled = float(country.get("treasury", 0)) < due
		repay.tooltip_text = "Pay principal and unbilled daily interest: %.2f gold" % due
	if int(country.get("bankrupt_until", -1)) > int(app.state.day): app._label(self, "Bankruptcy recovery ends: " + preload("res://ui/campaign_date.gd").expires(int(country.bankrupt_until),app.state))

func _confirm_bankruptcy() -> void:
	var body: VBoxContainer = app._dialog("Confirm bankruptcy")
	app._label(body, "Discharge all loans with five years of reduced income, higher power costs and closed credit.\nAll hired forces dismissed; stability -100, ruler legitimacy -40, provincial Authority -10, prestige -30, credit -25. Inflation cleared.")
	app._button(body, "Confirm bankruptcy", func():
		await app._act("bankruptcy")
		body.get_meta("dialog").queue_free()
		refresh())
	app.PopupLayout.show_body(body)

extends "res://tools/regression_frontier.gd"

func run() -> void:
	root.set_disable_input(true)
	root.gui_embed_subwindows=true
	root.size=SIZE
	root.content_scale_size=SIZE
	var app=load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup(app.scenarios[0].map)
	await settle()
	app._choose_setup_tag("JAIN")
	app.setup_window.hide()
	if not check(app.start_campaign(app.scenarios[0],"JAIN"),"Ainu campaign starts"):
		quit(1)
		return
	app._pause_clock()
	app._resume_after_event=false
	await settle()
	var target:="JPN-000248"
	app._select_province(target)
	await settle()
	var inspector=app._province_inspector
	var terms:Dictionary=Native.invoke("inspect",{"province":target}).get("colonize",{})
	if not check(terms.get("available",false),"Tomakomai can be settled"):
		printerr(terms)
		quit(1)
		return
	check(inspector._colonize.is_visible_in_tree() and not inspector._colonize.disabled,"Settlement button enabled")
	check(("%.2f gold" % terms.cost) in inspector._colonize.text,"Exact charge visible")
	check(("%d days" % terms.days) in inspector._colony_status.text and ("/ %d" % terms.required) in inspector._colony_status.text,"Time and target visible")
	print("Settlement quote ",inspector._colonize.text," / ",inspector._colony_status.text)
	var offer:Dictionary=Native.invoke("actors",{"target":target}).options.colonize.settlement
	check(terms==offer,"Matching Adventurer terms")
	await capture("settlers_terms_v302")
	check(Native.invoke("agent_task",{"type":"colonize","target":target}).get("ok",false),"Commission one Adventurer")
	app._render_state(Native.invoke("snapshot"))
	app._render_inspection(target)
	await settle()
	check(inspector._colonize.disabled and "Paid" in inspector._colony_status.text,"Paid progress visible and repeat dispatch disabled")
	await capture("settlers_progress_v302")
	print("Settlement UI ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)

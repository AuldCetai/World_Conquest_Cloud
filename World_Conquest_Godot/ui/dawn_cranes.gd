extends Node2D
## A pair of cranes in the open strip of sky between the pines and the keep.
## Positions are in dawn-art pixels. The parent supplies one 24-second cycle.

const ENTRY := Vector2(1704,38)
const ABOVE_KEEP := Vector2(1410,41)
const ABOVE_RIDGE := Vector2(1090,250)
const VALLEY := Vector2(742,257)

var _phase := 0.0

func sample_at(phase: float) -> void:
	_phase = fposmod(phase, 1.0)
	queue_redraw()

func _draw() -> void:
	# The second bird is a little farther away. Draw it first.
	for i: int in [1, 0]:
		var t := fposmod(_phase + (.503 if i else .543), 1.0)
		var u := t - .044 * sin(TAU*t)
		var haze := smoothstep(.60, 1., u)
		var opacity := smoothstep(.012, .094, u) * (1. - smoothstep(.74, .987, u))
		if opacity < .001: continue
		var at := ENTRY.bezier_interpolate(ABOVE_KEEP, ABOVE_RIDGE, VALLEY, u)
		# The bill points along the actual path. Include the thermal's gentle
		# rise and fall, but keep the neck steady through individual wingbeats.
		var velocity := ENTRY.bezier_derivative(ABOVE_KEEP, ABOVE_RIDGE, VALLEY, u)
		velocity *= 1. - .044 * TAU * cos(TAU*t)
		velocity.y += 1.6 * TAU * 3. * cos(TAU*3.*t)
		# Long glides separate bursts of slow strokes. The companion follows
		# the same thermals a little later, but never beats in lockstep.
		var effort := smoothstep(-.38, .56, sin(TAU*(3.*t - .49)) + .3*sin(TAU*7.*t))
		var beat := TAU*(t*(29. if i else 27.) + .13*sin(TAU*4.*t) + .27*i)
		at.y += -4.5*i + 1.6*sin(TAU*3.*t) + .45*effort*sin(beat - .36)
		var span := (.93 if i else 1.) * (.60 + .40*smoothstep(.04,.44,u) - .59*haze)
		draw_set_transform(at, Vector2.LEFT.angle_to(velocity), Vector2.ONE*span)
		_crane(beat, effort, opacity*(1.-.09*i))

func _crane(beat: float, effort: float, ink: float) -> void:
	# The wrist trails the elbow and folds farther back on the upstroke.
	var elbow := .115 + .64*effort*sin(beat)
	var wrist := .04 + .89*effort*sin(beat - .69)
	_wing(1., elbow, wrist, ink)
	var warm := Color(Color("ffe6ad"), ink)
	var umber := Color(Color("715033"), ink)
	# Trailing feet, tail and light along the back.
	draw_line(Vector2(2,.3), Vector2(13,.3), umber, .74, true)
	draw_line(Vector2(3,.8), Vector2(12.1,1.45), umber, .65, true)
	draw_line(Vector2(-3,.3), Vector2(4,.25), umber, 2.95, true)
	draw_line(Vector2(-3,-.3), Vector2(5.5,-.4), warm, 2.05, true)
	# Cranes fly with the neck outstretched. A slim red crown caps the bill.
	draw_line(Vector2(-2,.15), Vector2(-9.3,-.36), umber, 1.42, true)
	draw_line(Vector2(-2,-.45), Vector2(-9.5,-.97), warm, 1.14, true)
	draw_line(Vector2(-9.6,-.84), Vector2(-14.6,-.51), umber, .73, true)
	draw_line(Vector2(-10.2,-.98), Vector2(-8.6,-.94), warm, 1.78, true)
	draw_line(Vector2(-10.2,-1.86), Vector2(-8.8,-1.88), Color(Color("a54427"), ink), .8, true)
	_wing(-1., elbow, wrist, ink)

func _wing(side: float, upper: float, outer: float, ink: float) -> void:
	# Oblique view. Both wings lift together but span opposite sides of the
	# body. The primaries trail along the flight axis as the wing folds.
	var shoulder := Vector2(.35*side,-.36*side)
	var joint := shoulder + Vector2(3.35*side,-3.35*side)*cos(upper) + Vector2(-1.65,-6.6*sin(upper))
	var tip := joint + Vector2(5.2*side,-2.9*side)*cos(outer) + Vector2(4.25,-8.7*sin(outer))
	var dark := Color(Color("4c3622") if side > 0 else Color("68452a"),ink)
	var edge := Color(Color("966844"),ink*.86)
	draw_line(shoulder, joint, dark, 3.6, true)
	draw_line(joint, joint.lerp(tip,.60), dark, 2.9, true)
	draw_line(joint, tip, dark, 1.48, true)
	draw_line(joint+Vector2(1.,.55*side), tip+Vector2(.8,1.28*side), dark, .84, true)
	draw_line(shoulder+Vector2(-1.,0), joint+Vector2(-1.,-.6), edge, .86, true)

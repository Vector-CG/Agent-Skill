# Animation patterns

Patterns from building a full broadcast score bug in RML: a bug In/Out, a shot clock with its own In/Out, injury panels, and selectable looping chevrons. They were matched frame by frame to a Viz Engine reference video, then played on the VECTOR CG engine and recorded over NDI. Conditions (trigger, boolean, number…) are written as in [rml-contract-recipes.md](rml-contract-recipes.md#conditions-on-view-model-values). Trigger conditions use `BindablePropertyTrigger`, `propertyKey="686"` and `TransitionValueTriggerComparator`.

Related: matching a reference video and frame-by-frame review are in [design-matching.md](design-matching.md); getting video out is in [video-out.md](video-out.md); writing RML by hand (not with a generator) and Windows tooling are in [tooling.md](tooling.md).

## Contents

- [Build it ready to animate](#build-it-ready-to-animate)
- [Sub-elements with their own In/Out](#sub-elements-with-their-own-inout)
- [A looping animation chosen by a boolean, starting after another lands](#a-looping-animation-chosen-by-a-boolean-starting-after-another-lands)
- [A background that slides for ever](#a-background-that-slides-for-ever)
- [Spawning pieces with a script](#spawning-pieces-with-a-script)
- [A blinking dot](#a-blinking-dot)
- [Wipes and reveals with clips](#wipes-and-reveals-with-clips)
- [An In and Out that follow the text's length](#an-in-and-out-that-follow-the-texts-length)
- [Several copies of one part, staggered](#several-copies-of-one-part-staggered)
- [A list that comes on one row after the other](#a-list-that-comes-on-one-row-after-the-other)
- [Swipe from one list item to the next](#swipe-from-one-list-item-to-the-next)
- [A full-screen graphic that stays up from load](#a-full-screen-graphic-that-stays-up-from-load)
- [A panel that flips over](#a-panel-that-flips-over)
- [Designing the Out](#designing-the-out)
- [Sound lands one frame late](#sound-lands-one-frame-late)
- [Judging a move](#judging-a-move)

## Build it ready to animate

Users often want the look first and the animation later, so a new graphic cuts in and out to begin with. Build it so the movement can be added without redrawing it. In one package, two finished graphics had to have their bars rebuilt before they could move, because the bars were the fills of layout boxes.

**Ask once, with your other questions:** will it animate later, and roughly how (wipe, slide, a change between list items)? If the user doesn't know yet, still build it this way.

- **Draw a bar or panel as a `Shape`, not as a layout box's own `Fill`.** A clip doesn't cut that fill ([why](#wipes-and-reveals-with-clips)), so the bar could never wipe on. Let the layout box size itself to the text with no fill, read its `computedWidth` (810) into a hidden number with `direction="true"`, and bind the right-hand corners of the shape to that number. The bar in [`swipe_items`](../examples/swipe_items/main.rml) is drawn this way. The fill of a layout box is fine for a panel that will only ever cut or fade.
- **Group what will move together,** with names a person would use: the bar, the text, the label tab, the accent slash. Put them all in one wrapper that can hide the whole graphic.
- **Let the layout place, and let timelines move something inside it.** Keep a `Node` inside each layout box for the part that will move, and key the `Node`. Don't key the position or size of the box that the layout works out.
- **Put the states in now, as cuts:** Hidden, In and Out on the component, and steps on their own layer. Hidden must be completely empty. Animating it later means filling in the timelines, not rewiring the state machine.
- **If list items replace each other,** draw them all in the same place, and let each one compare its own index with `step`. A swipe or a crossfade then needs only new timelines.
- **Share one move across a package.** Once the first graphic's animation is approved, write it in the Motion section of the style sheet, and use it for the rest.

**Stop there.** Leave out clocks, clip shapes, timing formulas and spare timelines until the user asks for movement. They're a lot of markup for a move nobody has chosen. Tell the user at hand-off that the graphic cuts in and out for now.

## Sub-elements with their own In/Out

A graphic often has parts that come and go while it stays up: a shot clock, an injury panel, a stats row. Give each one **its own state machine layer** and its own pair of triggers (`shotClockIn` / `shotClockOut`). In a memory-map graphic they go in the global; otherwise they go in the main view model. Each layer keys only its own element's properties: no two layers may key the same property.

| State | Plays | Transitions |
|---|---|---|
| Hidden | the element's In timeline at `speed="0"` (holds frame 0, its hidden pose) | → In on its in trigger |
| In | the In timeline | → Out on its own out trigger; → Quick Out on the **graphic's** out trigger |
| Out | the In at `speed="-1"` | → In on the in trigger; → Hidden on exit time 100% |
| Quick Out | the In at `speed="-3"` | the same as Out |

```xml
<StateMachineLayer name="Shot Clock" id="6:1">
    <EntryState><StateTransition stateToId="5:1873"/></EntryState>
    <AnyState y="300"/><ExitState x="900" y="300"/>
    <AnimationState animationId="6:62" speed="0" x="200" id="5:1873">            <!-- Hidden -->
        <StateTransition stateToId="5:1874"><!-- trigger condition: shotClockIn --></StateTransition>
    </AnimationState>
    <AnimationState animationId="6:62" x="450" y="-100" id="5:1874">              <!-- In -->
        <StateTransition stateToId="5:1875"><!-- trigger: shotClockOut --></StateTransition>
        <StateTransition stateToId="5:1876"><!-- trigger: the graphic's out --></StateTransition>
    </AnimationState>
    <AnimationState animationId="6:62" speed="-1" x="450" y="150" id="5:1875">    <!-- Out -->
        <StateTransition stateToId="5:1874"><!-- trigger: shotClockIn --></StateTransition>
        <StateTransition stateToId="5:1873" enableExitTime="true" exitTimeIsPercetange="true" exitTime="100"/>
    </AnimationState>
    <AnimationState animationId="6:62" speed="-3" x="700" y="150" id="5:1876">    <!-- Quick Out -->
        <!-- the same two transitions as Out -->
    </AnimationState>
</StateMachineLayer>
```

**Why Quick Out:** without it, when the whole graphic goes out with a sub-element up, the sub-element stays in its In state. It lingers, or pops on the next In. Driving it out at 3× from the graphic's own out trigger clears it within the graphic's Out. Any Out transition leaves exit time off, so an Out sent during the In isn't dropped.

**Content inside a sub-element:** when the sub-element appears, its readout often has to move (a lower row slides down and the frame grows), not only appear. Key the frame's `y` and `height` and its gradient's `startY` / `endY` in the sub-element's own timeline. Never key them in the graphic's In, which already owns those properties.

## A looping animation chosen by a boolean, starting after another lands

Example: chevrons that pulse on whichever side a boolean selects (`leftChevrons`, `rightChevrons`), starting only once the shot clock has landed, so they play on rather than appearing mid-cycle.

- **Loop timeline:** `<LinearAnimation duration="96" loopValue="loop">`. Make the stagger and fades fit inside one cycle, so frame 0 and frame 96 match.
- **Off timeline:** 1 frame with every element hidden, using `hold` keys.
- **Wait timeline:** as long as the In it waits for (here the shot clock's 30 frames), holding the off pose.

| State | Plays | Transitions |
|---|---|---|
| Hidden | Off | → Wait on the shot clock's in trigger |
| Wait | Wait | → On at exit time 100% **and** bool true; → Standby at exit time 100% **and** bool false |
| Standby | Off | → On when the bool becomes true |
| On | the loop | → Standby when the bool becomes false |
| (Wait, Standby, On) | | → Hidden on the shot clock's out trigger or the graphic's out trigger |

An exit-time transition can carry a condition: put `enableExitTime="true" exitTimeIsPercetange="true" exitTime="100"` on the `StateTransition` and the condition inside it. Entering On always starts the loop from frame 0, so turning a side on mid-show plays the loop on from its first element. One layer per side means either side, both or neither can run.

## A background that slides for ever

Bars (or any repeating shapes) that drift across a full-screen graphic for as long as it's up, each at its own speed, with no visible join. Example: [`sliding_bars`](../examples/sliding_bars/main.rml). It repeats after one loop, and takes hundreds of keys; where the engine runs scripts, [spawning the bars](#spawning-pieces-with-a-script) is shorter and never repeats.

- **One shape per bar,** the full height of the frame and never cut into pieces. Where something sits in front, draw it on top, or clip the bars ([see-through windows](layout-recipes.md#see-through-windows)).
- **Wrap off screen.** Key each bar's `x` from just off the left to just off the right (add the distance it leans), with a `hold` key at the end and the start value on the next frame. Nobody sees the jump.
- **No seam:** every bar makes a whole number of laps in the loop, and ends on the `x` it started from. A bar starting at `x0` first wraps at `(end − x0) / travel × lap` frames, then once per lap.
- **Make the loop long.** Speeds come from the lap counts, so a short loop allows only a few speeds, and the pattern soon repeats. Sports Talk uses 36000 frames (10 minutes at 60 fps).
- **Match the slant to the package.** Bars at another angle than the name bars and slashes looked foreign. Changing the angle changes more than the angle: going from 45° to 15° off upright, the same bars look a third thicker, and fewer are in frame. Scale their widths and travel by about 0.7 to keep the look.
- **Accent bars behind a list pull the eye** to the gaps between the rows, and merge with accent slashes at the same slant. If the backing panel goes, use only quiet tones.
- **Two sets in opposite directions** add depth. To turn a bar round, mirror its keys in time.
- **Vary everything:** speed, width and spacing. Bars moving together at one speed looked stiff; different speeds fixed it. Keep the accent colour to a few bars and put the rest in a quiet tone, slower and behind. There, 4 accent bars at 57 to 103 px per second run in front of 11 dark ones at 17 to 74.
- **Its own layer,** with a one-frame rest state and the loop, switched by `onAir`. It starts from frame 0 on every take and never touches the In or Out.
- **Keep it out of the gaps.** Movement between the rows of a list distracts: put a plain backing panel in the background colour behind the list, with equal padding all round.
- **The same in every full-screen graphic** of a package: copy the bars, the layer and the timeline unchanged.
- **Check** that the frame at the loop's end matches frame 0, and look at `GET /api/performance` with it on air: it draws on every frame.

## Spawning pieces with a script

For pieces that come and go at random for as long as the graphic is up: background bars, sparks, confetti. A timeline can only repeat a fixed set; a script can remove a piece that has left the frame and create a new random one. Example: [`spawning_bars`](../examples/spawning_bars/main.rml). Read [the rules for scripts](contract-rules.md#luau-scripts) first.

- **Script only the moving pieces.** A `ScriptedDrawable` sits among ordinary shapes, in the same draw order, and a `ClippingShape` clips it. Text, fields and In/Out stay in the RML.
- **Keep the number fixed:** replace each piece as it leaves, so the drawing cost is known.
- **Start on the take.** Bind `onAir` to an input. Off air, `advance` returns `false` and the script sleeps until an input changes. On a take, make a new first set, already spread over the frame.
- **Bars bunch up.** With random speeds alone, an hour's simulation left gaps of up to half the frame. Making new bars wait at the edge fixes only the entry. Also let each bar speed up a little when the gap ahead is wider than the one behind, and slow down when it's narrower: the widest gap fell from about 1000 px to 400, and it still looks random.
- **Tune it with a simulation:** copy the rule into a few lines of Python and measure the widest gap over an hour. It takes seconds; watching a render doesn't show the rare bad moment.
- **Move by `seconds`,** not by a fixed step per frame.
- **Build each path once** and move it with `renderer:transform`. A path mustn't change after it has been drawn in a frame.
- **Colours:** bind a `ScriptInputColor` (`propertyKey="836"`) to the brand global, as for any fill.
- **Check** frames at the start, 5 and 30 minutes in (`--advance=108000`), two takes on the engine (the sets must differ; the CLI always draws the same one), and `GET /api/performance`.

## A blinking dot

A live dot, or anything that pulses for as long as the graphic is up. Give it its own layer, keying only the dot's opacity.

- **Loop:** `loopValue="loop"`, on and off for equal times, with short fades. Sports Talk uses 80 frames (1.33 s): 34 on, 6 fading off, 34 off, 6 fading on. Start the loop on the "on" part, so the dot is solid while the In uncovers it.
- **Layer:** Rest (the loop at `speed="0"`) → Blink when `onAir` is true. Blink → Rest when `onAir` is false **and** at exit time 100%. The dot then finishes its cycle during the Out; without the exit time it can pop back on as the graphic leaves.
- **To make it optional,** remove its box, not only its opacity: [layout-recipes.md](layout-recipes.md#a-part-that-can-be-switched-off).

## Wipes and reveals with clips

A `ClippingShape` clips to any shape, not only a rectangle, and the clip follows its source shape's **world transform**. So you can animate the source shape, which is left unpainted, instead of the content:

- **Wipe:** place the source `Shape` at the wipe's pivot edge, draw its path relative to that point, and animate the shape's `scaleX` from 0 to 1. The clip grows from the pivot. A `PointsPath` source can have a chevron or angled leading edge that matches the design.
- **Reveal from an edge:** a `Rectangle` with `originY="0"` grows downward from its top edge as you animate `height`, revealing a row that slides out from under a panel. Animating `y` on the content inside it at the same time makes the content slide while the clip uncovers it.
- **Retract:** animate the source shape's `x` to pull the visible area away. A clip that moves with its panel takes the panel's border with it on an Out, rather than leaving it behind.
- **Slide text out of a fixed panel:** clip the text to the panel area and animate only the text's `x`. The panel stays and the text leaves through the clip edge.

Clip sources are unpainted shapes that must stay **shown**. Keep them together (a "clip helpers" group) so they're easy to find in the editor.

**A clip doesn't hide a layout box's own background.** A `ClippingShape` clips the shapes and text inside a `LayoutComponent`, but a `Fill` on the `LayoutComponent` itself still draws in full. For a bar that has to wipe on, draw the bar as a `Shape` and leave the layout box without a fill.

**Don't nest a clipped `Node` inside a clipped layout box.** With a `ClippingShape` on a `LayoutComponent` and another on a plain `Node` inside it, the CLI render (1.14.1) drew the rest of the box in the wrong place: the text moved by the node's offset and a slash disappeared. It compiles clean. Take the clips off the outer box and give each part (the text's box, the bar's node, the slash) the full set of clips side by side. Several clips on one object are fine.

**A clip edge that rests exactly on the content's edge shows a hairline.** Start the clip a pixel or two outside the content.

## An In and Out that follow the text's length

A keyed wipe has one fixed distance, so on a bar that grows with its text it stops short or runs on after the bar has ended. Key a **clock** instead, and work out the positions with formulas. Example: [`slash_reveal`](../examples/slash_reveal/main.rml), where a small slash grows, holds, then brings the bar in behind it.

- **Clock:** an empty `Node` whose `x` the In keys from 0 upwards, read into a hidden number with `direction="true"` (`propertyKey="13"`). The Out has its own clock. The timelines key nothing else that moves.
- **Width:** read the panel's `computedWidth` (810) into a hidden number the same way.
- **Positions:** move one thing. Bind the `x` (13) of a single node to a formula of the clocks and the width, and let it carry the slash and a big unpainted shape that ends one gap behind it. Draw the bar too long, leave it still, and clip it and the text to that shape. An earlier version bound every corner of every shape to its own formula: the same picture, but nearly 1.5 times the markup. For the slash's own width, bind or key its corners (`StraightVertex` `x`, 24), which keeps the slant; `scaleX` would change it. Shapes without a `LayoutParticipant` stay out of the layout and start at the panel's left end.
- **How the time follows the length.** The user compared all three on air. A constant speed made long labels slow, and a fixed time made short ones slow. What worked was in between: a base time plus a part that grows with the width, up to a limit. In the example that is 10 frames for "LIVE" and 20 for the longest label, set by `share = min(1, 0.35 + 0.00085 * width)`.
- **Ease inside the formula,** because the keys don't know where the move ends. With `p` the progress from 0 to 1: `1 - (1 - p^1.4)^2.2` is a soft start and a longer settle, and `1 - q^2` takes the Out from 1 to 0, gently at first. Use `functionType="pow"`, and clamp `p` with `min` and `max` first.
- **The ease must end where the eye sees the end.** If the moving edge is clamped to the bar's end before the progress reaches 1, the settle is cut off and it stops dead.
- **Don't play this In backwards for the Out.** The timeline is as long as the longest label needs, so a short label would wait before it starts to leave. Write an Out timeline with its own clock.
- **An Out in the middle of the In:** leave the In's clock unkeyed in the Out. It keeps the value it had reached, and the formula multiplies that by what the Out has left, so the bar closes from where it was. The In sets the Out's clock back to 0.
- **Empty when cued:** key the wrapper's opacity 0 on frame 0 and 1 on frame 1, both `hold`. The engine leaves a trace (alpha 1 of 255) for a shape of no width, and the CLI render doesn't show it.

Check frames of the In and the Out with the shortest and the longest label, an Out part-way through the In, and the cued frame on the engine.

## Several copies of one part, staggered

Name tags on a multi-box, cards: one component placed a fixed number of times, each coming on a little after the one before. For a list of any length, see [the next section](#a-list-that-comes-on-one-row-after-the-other).

- **One number per copy.** Give each copy's view model instance a fixed hidden index (`_i` = 0, 1, 2…). All copies share one In timeline that keys a clock in frames, and the formulas use `t = clock - gap * _i`, clamped at 0. One timeline and one number set the whole rhythm. Make the timeline as long as the longest In plus the last copy's delay.
- **Gap:** about 25% into the previous one's In is a good start (8 frames for an In of about 30); 4 frames looked almost simultaneous. Keep it the same for every copy even when their lengths differ: the rhythm stays even.
- **Out:** all together.
- **Let each copy decide when it's up.** Give it its own In/Out state machine, driven by a hidden `_show` number: its slot is used × the names are on × on air (× the step, if it waits for one). Switching names off, or a layout that adds a slot, then plays the right move for only the copies it affects. Write `_show` from a hidden layout box in the parent ([registers](data-recipes.md)).
- **A slot that goes hides its copy at once:** bind the placement's opacity to the slot flag alone, not to `_show`, or the Out never shows.

## A list that comes on one row after the other

Stat rows, standings, a running order: as many rows as the list holds, each starting a little after the one above. Example: [`staggered_list`](../examples/staggered_list/main.rml).

1. **One clock for the whole list,** in the graphic's own In: an empty `Node` whose `x` counts frames, read into a hidden `_in`. A second one, `_out`, in the Out. The rows have no timelines.
2. **Each row works out its own time** from its list `index`: `t = _in - _gap * index`. Bind what moves (the runner's `x`, the slash's corners) from `index` through a formula that reads `_in`, `_out` and `_gap`, with the progress clamped from 0 to 1.
3. **`_gap` is one hidden number** in `Default`: the delay in frames. About 25% of a row's In is a good start (8 for 36).
4. **Make the In long enough for the longest list:** a row's In + `_gap` × (most rows - 1). Rows past that stop part-way. The example's 156 frames hold 16 rows.
5. **Out:** no stagger, all the rows together, and it doesn't key `_in`, so an early Out closes each row from where it was.

Why one clock and not an In per row: [the engine rebuilds every row when the list is edited](data-recipes.md#items-are-rebuilt-when-the-list-is-edited). Rows with their own state machines would play their In again on air. These read a clock that has already finished, so an edited row is simply there. A row added on air also appears at once.

Rows as wide as their text need their own width and run time: take `_w` and `share` from [`slash_reveal`](../examples/slash_reveal/main.rml), with `_w` in the row's view model.

Check on the engine: the longest list you allow, one row, an edit and an added row on air, and an Out part-way through the In. In the CLI, give each row of a longer test copy its own instance: the same instance used twice has only one `index`.

## Swipe from one list item to the next

On each step, a slash (or any edge) sweeps across and uncovers the next item, so the bar never leaves the screen. Example: [`swipe_items`](../examples/swipe_items/main.rml).

- **Every item draws in the same place and runs its own state machine:** In Place, Waiting, Swipe In, Swipe Away. The conditions compare its index with `step` (the Is Current formula on a `BindablePropertyNumber`). Two items are up at once during the swipe.
- **Mask, don't move.** The new item draws only behind the sweep, the old one only ahead of it, with a gap on each side. One node carries the slash and two big unpainted shapes, one for everything behind it and one for everything ahead; clip the bar, its end and the text to both. At rest, key both far out of the way so they clip nothing. The first version slid the old bar's end to the new length at the same time, and the user preferred plain uncovering.
- **Different lengths:** the sweep crosses the longer bar. A shorter new bar is uncovered at its own length, and the slash goes on to the old end and narrows to nothing there, at an even rate over about 4 frames. An ease that starts slowly looks as if the slash just vanishes. A longer new bar is carried out past the old end, and the slash becomes its end.
- **Both items need both widths:** [let the list measure them](data-recipes.md#share-the-current-items-size).
- **Same keys in both timelines.** The two items work out the same slash from their own clocks, so Swipe In and Swipe Away must key that clock identically.
- **An edit on air rebuilds the items,** which would play an In again: [data-recipes.md](data-recipes.md#items-are-rebuilt-when-the-list-is-edited).
- **Keep a step under 0.7 s.** The engine ignores a CONTINUE that comes within 0.7 s of the last CONTINUE or OUT (it answers 409, "double-press lockout"), so a shorter move can't be interrupted by the next step. Don't build a queue for it.

## A panel that flips over

A panel turns about its long centre line: up into view, over to show its other side (a question and its answer, a name and a stat), and away. Example: [`flip_reveal`](../examples/flip_reveal/main.rml).

- **One angle drives everything.** The timelines key clocks in degrees (In -90 to 0, flip 0 to 180), a formula adds them up, and hidden numbers hold its `cosine` and `sine` (the functions take radians: degrees × 0.0174533).
- **Give it perspective.** `scaleY` alone looks like a squash. Draw the panel as a path and bind each corner: width × `600 / (600 ∓ halfHeight * sin)`, so the edge coming forward widens and the other narrows. A smaller 600 is stronger. Text can't be bent this way; `scaleY` = cos is enough for it at this speed.
- **Swap the sides at edge-on:** front text `max(0, cos)`, back text `max(0, -cos)`. Give the back its own panel colour, or the flip looks like it returned to the same side.
- **Darken it as it turns:** a black paint, opacity 0.55 × sin². Use a `LinearGradient`, whose `opacity` (46) can be bound.
- **Keep the slant.** A slanted panel really turned over leans the other way. Multiply the slant by cos and it leans the same way on both sides.
- **Ease:** most of the height comes back early in the turn, so a strong ease-out looks like a pop. Use a soft one for the In (20 frames), an even in-and-out for the flip (26), and a speeding-up Out (10).
- **Out:** go on to the next edge-on angle from wherever it is, and stop the flip's own clock when `onAir` goes false. An Out in the middle of the In or the flip then ends edge-on and not with a jump.
- **Rows one after the other:** use [one clock and the row's index](#a-list-that-comes-on-one-row-after-the-other) for the angle, with no timelines in the rows.

## Designing the Out

The usual Out is the In at `speed="-1"`. For a complex graphic, a reversed In is rarely what the designer did. Write the Out as its own timeline: start from the In's keys reversed and time-scaled (a 3× faster Out is common), then make **per-track overrides**:

- **Text leaves before the panels:** the names slide out through their clips while the silver panels stay, then the panels retract.
- **Borders and bevels move with the panels they frame.** If a border shape isn't a child of the moving panel, give it the same keys, or the frame is left behind.
- **Small parts follow their parent:** indicators under a readout (round pills under a clock) go out with it, not after it.
- **Hide in the Out what showed only in the In:** a flag that slid through during the In shouldn't reappear on the way out. Hold it hidden.

When reversing keys, mirror each ease. A cubic `(x1,y1,x2,y2)` played backwards becomes `(1-x2, 1-y2, 1-x1, 1-y1)`, and a `hold` stays a `hold`. For a 1-frame jump use a `hold` key: a linear key 1 frame apart works, but the CLI warns `interpolated-step`.

## A full-screen graphic that stays up from load

**Only when the user asks for it.** Every other graphic is blank until it's on air. For a multi-box or another full-screen background, the user may want the picture up as soon as it's loaded, with CONTINUE bringing only the names on and off.

- **Build:** the `Main` layer has one state that shows the wrapper from its second frame (frame 0 at opacity 0, so nobody sees the layout formulas settle). `onAir` drives only the parts that come and go. A script that sleeps off air needs its `onAir` input keyed to true by that state, not bound to `onAir`.
- **Tell the user what changes for the operator:** loading puts it on screen; Out doesn't clear it, only an unload or another load on that layer does; the engine lists it as "cued" while it's showing.
- **Send the layout with the load** (`"fields": {"layout": "Two 1:1"}` in the LOAD body), or viewers see the default first.
- **The "blank when cued" and "blank after Out" checks fail by design.** Say so in the report and in the package's style sheet; don't change the scripts, and still read every other result.

## Sound lands one frame late

Rive applies audio triggers once per frame, so a sound fired on frame N (by an `AudioEvent` keyed in a timeline, a state change, a listener or a script) starts playing on frame N+1, not on frame N.

- **To land a sound on a visual hit** (a slash arriving, a panel flipping), fire it one frame earlier than the hit.
- **A sound fired by the first frame of a state** (for example the In starting on CONTINUE) can't be moved earlier, so it always starts one frame after the picture. Say so if the user needs it frame-accurate.
- **Check it by frames, not by ear:** the frame the trigger fires on and the frame the audio starts on should differ by exactly one.

## Judging a move

- **Recolour the moving part.** When it is the same colour as what it uncovers, nobody can follow it. Publish a throwaway copy of the project with that one part in a loud colour, play it, then go back to the real one. Don't change the project.
- **Don't send test edits or odd sequences to a graphic the user is watching,** or say so first. A text edit that changes in place looked to them like a missing animation.
- **To find a jump, render every frame** of the move, then compare each with the one before: the position of the moving edge and the amount of change should both run smoothly. A few sample frames can miss it. Include the interrupted cases the engine allows.
- **Play it with a short and a long text,** one after the other: a time that suits one often doesn't suit the other.
- **Give a pause as frames.** An eased stop already looks like a short hold, so a 6-frame beat after it reads as longer.

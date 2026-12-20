# Animation patterns

Patterns from building a full broadcast score bug in RML: a bug In/Out, a shot clock with its own In/Out, injury panels, and selectable looping chevrons. They were matched frame by frame to a Viz Engine reference video, then played on the VECTOR CG engine and recorded over NDI. Conditions (trigger, boolean, number…) are written as in [rml-contract-recipes.md](rml-contract-recipes.md#conditions-on-view-model-values). Trigger conditions use `BindablePropertyTrigger`, `propertyKey="686"` and `TransitionValueTriggerComparator`.

Related: matching a reference video and frame-by-frame review are in [design-matching.md](design-matching.md); getting video out is in [video-out.md](video-out.md); writing RML by hand (not with a generator) and Windows tooling are in [tooling.md](tooling.md).

## Contents

- [Sub-elements with their own In/Out](#sub-elements-with-their-own-inout)
- [A looping animation chosen by a boolean, starting after another lands](#a-looping-animation-chosen-by-a-boolean-starting-after-another-lands)
- [A background that slides for ever](#a-background-that-slides-for-ever)
- [Wipes and reveals with clips](#wipes-and-reveals-with-clips)
- [Designing the Out](#designing-the-out)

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

Bars (or any repeating shapes) that drift across a full-screen graphic for as long as it's up, each at its own speed, with no visible join. Example: [`sliding_bars`](../examples/sliding_bars/main.rml).

- **One shape per bar,** the full height of the frame and never cut into pieces. Where something sits in front, draw it on top, or clip the bars ([see-through windows](layout-recipes.md#see-through-windows)).
- **Wrap off screen.** Key each bar's `x` from just off the left to just off the right (add the distance it leans), with a `hold` key at the end and the start value on the next frame. Nobody sees the jump.
- **No seam:** every bar makes a whole number of laps in the loop, and ends on the `x` it started from. A bar starting at `x0` first wraps at `(end − x0) / travel × lap` frames, then once per lap.
- **Make the loop long.** Speeds come from the lap counts, so a short loop allows only a few speeds, and the pattern soon repeats. Sports Talk uses 36000 frames (10 minutes at 60 fps).
- **Vary everything:** speed, width and spacing. Bars moving together at one speed looked stiff; different speeds fixed it. Keep the accent colour to a few bars and put the rest in a quiet tone, slower and behind. There, 4 accent bars at 57 to 103 px per second run in front of 11 dark ones at 17 to 74.
- **Its own layer,** with a one-frame rest state and the loop, switched by `onAir`. It starts from frame 0 on every take and never touches the In or Out.
- **Keep it out of the gaps.** Movement between the rows of a list distracts: put a plain backing panel in the background colour behind the list, with equal padding all round.
- **The same in every full-screen graphic** of a package: copy the bars, the layer and the timeline unchanged.
- **Check** that the frame at the loop's end matches frame 0, and look at `GET /api/performance` with it on air: it draws on every frame.

## Wipes and reveals with clips

A `ClippingShape` clips to any shape, not only a rectangle, and the clip follows its source shape's **world transform**. So you can animate the source shape, which is left unpainted, instead of the content:

- **Wipe:** place the source `Shape` at the wipe's pivot edge, draw its path relative to that point, and animate the shape's `scaleX` from 0 to 1. The clip grows from the pivot. A `PointsPath` source can have a chevron or angled leading edge that matches the design.
- **Reveal from an edge:** a `Rectangle` with `originY="0"` grows downward from its top edge as you animate `height`, revealing a row that slides out from under a panel. Animating `y` on the content inside it at the same time makes the content slide while the clip uncovers it.
- **Retract:** animate the source shape's `x` to pull the visible area away. A clip that moves with its panel takes the panel's border with it on an Out, rather than leaving it behind.
- **Slide text out of a fixed panel:** clip the text to the panel area and animate only the text's `x`. The panel stays and the text leaves through the clip edge.

Clip sources are unpainted shapes that must stay **shown**. Keep them together (a "clip helpers" group) so they're easy to find in the editor.

## Designing the Out

The usual Out is the In at `speed="-1"`. For a complex graphic, a reversed In is rarely what the designer did. Write the Out as its own timeline: start from the In's keys reversed and time-scaled (a 3× faster Out is common), then make **per-track overrides**:

- **Text leaves before the panels:** the names slide out through their clips while the silver panels stay, then the panels retract.
- **Borders and bevels move with the panels they frame.** If a border shape isn't a child of the moving panel, give it the same keys, or the frame is left behind.
- **Small parts follow their parent:** indicators under a readout (round pills under a clock) go out with it, not after it.
- **Hide in the Out what showed only in the In:** a flag that slid through during the In shouldn't reappear on the way out. Hold it hidden.

When reversing keys, mirror each ease. A cubic `(x1,y1,x2,y2)` played backwards becomes `(1-x2, 1-y2, 1-x1, 1-y1)`, and a `hold` stays a `hold`. For a 1-frame jump use a `hold` key: a linear key 1 frame apart works, but the CLI warns `interpolated-step`.

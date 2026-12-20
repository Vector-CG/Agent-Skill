# RML recipes for the VECTOR CG contract

Every snippet here comes from `templates/lower_third/` and builds there. Copy from the template files for the full context.

## Contents

- [Id convention](#id-convention)
- [Project](#project)
- [View model and the `Default` instance](#view-model-and-the-default-instance)
- [`Main` artboard and placement](#main-artboard-and-placement)
- [Conditions on view model values](#conditions-on-view-model-values)
- [Layer `Main`: Hidden / In / Out](#layer-main-hidden--in--out)
- [Layer `Steps`](#layer-steps)
- [Variant layer (enum)](#variant-layer-enum)
- [Trigger layer](#trigger-layer)
- [Global view model (memory map)](#global-view-model-memory-map)
- [Memory-map-driven In/Out](#memory-map-driven-inout)
- [Bound text, colour, font weight](#bound-text-colour-font-weight)
- [Clipping](#clipping)
- [Not yet covered by the template](#not-yet-covered-by-the-template)

## Id convention

Ids are `a:b`, unique across all `.rml` files of the project. Only elements something references need one. The template uses `1:x` for the main view model, enums, fonts and `Main`, `2:x` for the graphic's component artboard, and `3:x` for globals. Keep a block per file and nothing collides.

## Project

```
rive.yaml        name: my_graphic / main: Main
data.rml         enums, view models, FontAsset
main.rml         Main artboard + placement state machine
<graphic>.rml    the component artboard (art, state machine, timelines) + ComponentAsset
Font.ttf
```

## View model and the `Default` instance

```xml
<ViewModel defaultInstanceId="1:2" name="LowerThird" id="1:1">
    <ViewModelPropertyBoolean name="onAir" id="1:10"/>
    <ViewModelPropertyNumber name="step" id="1:11"/>
    <ViewModelPropertyNumber name="stepCount" id="1:12"/>
    <ViewModelPropertyString name="name" id="1:13"/>
    <ViewModelPropertyColor name="accentColor" id="1:16"/>
    <ViewModelPropertyEnumCustom enumId="1:30" name="side" id="1:17"/>
    <ViewModelPropertyTrigger name="flash" id="1:18"/>
    <ViewModelInstance exports="true" name="Default" id="1:2">
        <ViewModelInstanceBoolean propertyValue="false" viewModelPropertyId="1:10"/>
        <ViewModelInstanceNumber propertyValue="0" viewModelPropertyId="1:11"/>
        <ViewModelInstanceNumber propertyValue="2" viewModelPropertyId="1:12"/>
        <ViewModelInstanceString propertyValue="ALEX MORGAN" viewModelPropertyId="1:13"/>
        <ViewModelInstanceColor propertyValue="FFE63946" viewModelPropertyId="1:16"/>
        <ViewModelInstanceEnum propertyValue="1:31" viewModelPropertyId="1:17"/>
        <ViewModelInstanceTrigger viewModelPropertyId="1:18"/>
    </ViewModelInstance>
</ViewModel>

<DataEnumCustom name="Side" id="1:30">
    <DataEnumValue key="left" value="left" id="1:31"/>
    <DataEnumValue key="right" value="right" id="1:32"/>
</DataEnumCustom>
```

- The instance **must be named `Default`**: the engine looks it up by name.
- Every property gets an instance value: one without a value reads as empty.
- An enum value is referenced by its `DataEnumValue` id. The engine and `--data` address it by `key` (`--data=side=right`, `"side":"right"`).
- An enum no property references isn't exported.

## `Main` artboard and placement

```xml
<Artboard defaultStateMachineId="1:110" viewModelId="1:1" viewModelInstanceId="1:2"
          width="1920" height="1080" styleId="1:105" name="Main" id="1:100">
    <LayoutComponentStyle name="Main Style" id="1:105"/>
    <!-- no <Fill>: transparent -->
    <NestedArtboard artboardId="2:1" x="0" y="0" name="Lower Third" id="1:101">
        <NestedStateMachine animationId="2:50" name="Lower Third"/>
    </NestedArtboard>
    <StateMachine name="Main" id="1:110"> … placement layers only … </StateMachine>
</Artboard>

<Artboard isComponent="true" defaultStateMachineId="2:50" x="0" y="1300"
          width="1920" height="1080" styleId="2:2" name="Lower Third" id="2:1"> … </Artboard>
<ComponentAsset artboardId="2:1" name="Lower Third"/>
```

- `NestedStateMachine animationId` names the component's state machine, so the placement runs it.
- No `dataBindPathIds` on the placement: it inherits `Main`'s data context. The component has **no `viewModelId`**.
- `isComponent="true"` and the `ComponentAsset` always go together.

## Conditions on view model values

The pattern is the same for every type. The left side reads the property through a `BindableProperty*`, the right side is a literal:

```xml
<StateTransition stateToId="2:71">
    <TransitionViewModelCondition opValue="equal">
        <TransitionPropertyViewModelComparator>
            <BindablePropertyBoolean>
                <DataBindContext sourcePathIds="1:1-1:10" propertyKey="634"/>
            </BindablePropertyBoolean>
        </TransitionPropertyViewModelComparator>
        <TransitionValueBooleanComparator value="true"/>
    </TransitionViewModelCondition>
</StateTransition>
```

| View model type | Bindable | `propertyKey` | Literal |
|---|---|---|---|
| boolean | `BindablePropertyBoolean` | 634 | `TransitionValueBooleanComparator value="true"` |
| number | `BindablePropertyNumber` | 636 | `TransitionValueNumberComparator value="1"` |
| enum | `BindablePropertyEnum` | 637 | `TransitionValueEnumComparator value="<DataEnumValue id>"` |
| trigger | `BindablePropertyTrigger` | 686 | `TransitionValueTriggerComparator` (no value) |
| string | `BindablePropertyString` | 635 | `TransitionValueStringComparator value="…"` |

`opValue`: `equal` (default), `notEqual`, `lessThan`, `lessThanOrEqual`, `greaterThan`, `greaterThanOrEqual`. `problems` doesn't check that the two sides match: check them against this table.

## Layer `Main`: Hidden / In / Out

```xml
<StateMachineLayer name="Main" id="2:51">
    <EntryState x="0" y="0"><StateTransition stateToId="2:70"/></EntryState>
    <AnyState x="0" y="300"/>
    <ExitState x="700" y="300"/>
    <AnimationState animationId="2:60" speed="0" x="200" y="0" id="2:70">      <!-- Hidden -->
        <StateTransition stateToId="2:71"> onAir == true </StateTransition>
    </AnimationState>
    <AnimationState animationId="2:60" speed="1" x="450" y="-100" id="2:71">   <!-- In -->
        <StateTransition stateToId="2:72"> onAir == false </StateTransition>
    </AnimationState>
    <AnimationState animationId="2:60" speed="-1" x="450" y="150" id="2:72">   <!-- Out -->
        <StateTransition stateToId="2:71"> onAir == true </StateTransition>
        <StateTransition stateToId="2:70" enableExitTime="true" exitTimeIsPercetange="true" exitTime="100"/>
    </AnimationState>
</StateMachineLayer>
```

States have no `name` attribute (a build error). The comments are the names.

**In** keys only the wrapper. Frame 0 shows nothing, and the last frame is the full Step 0 look:

```xml
<LinearAnimation duration="40" name="In" id="2:60">
    <KeyedObject objectId="2:22">                       <!-- Mask Panel -->
        <KeyedProperty property="scaleX">
            <KeyFrameDouble value="0" frame="0" interpolationType="hold"/>
            <KeyFrameDouble value="0" frame="8" interpolationType="cubic">
                <CubicEaseInterpolator x1="0.2" y1="0" x2="0" y2="1"/>
            </KeyFrameDouble>
            <KeyFrameDouble value="1" frame="40" interpolationType="linear"/>
        </KeyedProperty>
    </KeyedObject>
</LinearAnimation>
```

**Cut on/off** (guide §4.4): make `In` 1 frame long and key the wrapper's `opacity` 0 at frame 0 and 1 at frame 1, both `hold`.

## Layer `Steps`

```xml
<StateMachineLayer name="Steps" id="2:52">
    <EntryState x="0" y="0"><StateTransition stateToId="2:73"/></EntryState>
    <AnyState x="0" y="300">
        <StateTransition stateToId="2:73" duration="300"> step == 0 </StateTransition>
        <StateTransition stateToId="2:74" duration="300"> step == 1 </StateTransition>
    </AnyState>
    <ExitState x="700" y="300"/>
    <AnimationState animationId="2:61" x="250" y="0" id="2:73"/>   <!-- Step 0 -->
    <AnimationState animationId="2:62" x="500" y="0" id="2:74"/>   <!-- Step 1 -->
</StateMachineLayer>
```

Each `Step N` timeline is a 1-frame pose of `hold` keys on **every** content layer's opacity, so any step can follow any other. The 300 ms transition does the crossfade. Set `stepCount` in `Default` to the number of steps.

## Variant layer (enum)

On `Main`'s state machine (placement) or in its own layer of the graphic (look). From Any State, one transition per option, duration 0, and a 1-frame `hold` pose per option:

```xml
<AnyState x="0" y="200">
    <StateTransition stateToId="1:113">
        <TransitionViewModelCondition opValue="equal">
            <TransitionPropertyViewModelComparator>
                <BindablePropertyEnum><DataBindContext sourcePathIds="1:1-1:17" propertyKey="637"/></BindablePropertyEnum>
            </TransitionPropertyViewModelComparator>
            <TransitionValueEnumComparator value="1:32"/>
        </TransitionViewModelCondition>
    </StateTransition>
</AnyState>
<AnimationState animationId="1:121" x="250" y="300" id="1:113"/>

<LinearAnimation duration="1" name="Side Right" id="1:121">
    <KeyedObject objectId="1:101">
        <KeyedProperty property="x"><KeyFrameDouble value="760" frame="0" interpolationType="hold"/></KeyedProperty>
    </KeyedObject>
</LinearAnimation>
```

## Trigger layer

```xml
<StateMachineLayer name="Flash" id="2:53">
    <EntryState x="0" y="0"><StateTransition stateToId="2:75"/></EntryState>
    <AnimationState animationId="2:64" x="250" y="0" id="2:75">          <!-- Rest: empty 1-frame timeline -->
        <StateTransition stateToId="2:76">
            <TransitionViewModelCondition>
                <TransitionPropertyViewModelComparator>
                    <BindablePropertyTrigger><DataBindContext sourcePathIds="1:1-1:18" propertyKey="686"/></BindablePropertyTrigger>
                </TransitionPropertyViewModelComparator>
                <TransitionValueTriggerComparator/>
            </TransitionViewModelCondition>
        </StateTransition>
    </AnimationState>
    <AnimationState animationId="2:63" x="500" y="0" id="2:76">          <!-- Flash -->
        <StateTransition stateToId="2:75" enableExitTime="true" exitTimeIsPercetange="true" exitTime="100"/>
    </AnimationState>
</StateMachineLayer>
```

The flash timeline starts and ends at rest (opacity 0 → 0.6 → 0) on an object no other layer keys. Test in the CLI with `--data=onAir=true --advance=1s --data=flash=true --advance=5 --probe=x,y`.

## Global view model (memory map)

```xml
<ViewModel viewModelType="global" defaultInstanceId="3:3" name="Show" id="3:1">
    <ViewModelPropertyString name="tag" id="3:2"/>
    <ViewModelInstance exports="true" name="Default" id="3:3">
        <ViewModelInstanceString propertyValue="LIVE" viewModelPropertyId="3:2"/>
    </ViewModelInstance>
</ViewModel>

<TextValueRun styleId="2:31" text="TAG-LITERAL" name="Run">
    <DataBindContext sourcePathIds="3:1-3:2" propertyKey="268"/>
</TextValueRun>
```

Memory map key: `Show/tag`. In the CLI, set it with `--data=globals/Show/tag=REPLAY` (or a `data globals/Show/tag=REPLAY` line in a `--commands` file). `--data-dump=-` lists globals.

## Memory-map-driven In/Out

For a graphic driven entirely from the memory map (see [memory-map-graphics.md](memory-map-graphics.md)). In a combat-sports score bug, the contract view model keeps only `onAir`/`step`/`stepCount`, and every value plus the in/out triggers live in the global.

```xml
<ViewModel viewModelType="global" defaultInstanceId="4:2" name="Bout" id="4:1">
    <ViewModelPropertyString name="leftName" id="4:14"/>
    <!-- … every other value … -->
    <ViewModelPropertyTrigger name="in" id="4:21"/>
    <ViewModelPropertyTrigger name="out" id="4:22"/>
    <ViewModelInstance exports="true" name="Default" id="4:2">
        <ViewModelInstanceString propertyValue="RED CORNER" viewModelPropertyId="4:14"/>
        <ViewModelInstanceTrigger viewModelPropertyId="4:21"/>
        <ViewModelInstanceTrigger viewModelPropertyId="4:22"/>
    </ViewModelInstance>
</ViewModel>
```

The component's `Main` layer swaps the `onAir` conditions for trigger conditions on the global's paths:

```xml
<AnimationState animationId="…" name="Hidden" id="…">                 <!-- Hidden → In on Bout/in -->
    <StateTransition stateToId="<In>">
        <TransitionViewModelCondition>
            <TransitionPropertyViewModelComparator>
                <BindablePropertyTrigger><DataBindContext sourcePathIds="4:1-4:21" propertyKey="686"/></BindablePropertyTrigger>
            </TransitionPropertyViewModelComparator>
            <TransitionValueTriggerComparator/>
        </TransitionViewModelCondition>
    </StateTransition>
</AnimationState>
<!-- In → Out:     same condition on 4:1-4:22, no exit time (an Out during the In isn't lost)
     Out → In:     same condition on 4:1-4:21
     Out → Hidden: enableExitTime="true" exitTimeIsPercetange="true" exitTime="100", as in the standard layer -->
```

Binds point at the global (`sourcePathIds="4:1-4:14"`), not the main view model. Check in the CLI with a `--commands` file:

```
data globals/Bout/leftName=WOJCIECHOWSKA
data globals/Bout/in=true
advance 60
screenshot shots/in.png
data globals/Bout/out=true
advance 60
screenshot shots/out.png
```

## Bound text, colour, font weight

```xml
<Text x="40" y="18" sizingValue="autoWidth" name="Name" id="2:32">
    <TextStylePaint fontSize="58" fontAssetId="1:90" name="Name Style" id="2:33">
        <Fill name="Fill"><SolidColor colorValue="FFFFFFFF" name="Color"/></Fill>
        <TextStyleAxis tag="2003265652" axisValue="800" name="Weight"/>
    </TextStylePaint>
    <TextValueRun styleId="2:33" text="NAME-LITERAL" name="Run">
        <DataBindContext sourcePathIds="1:1-1:13" propertyKey="268"/>
    </TextValueRun>
</Text>

<SolidColor colorValue="FFE63946" name="Color">
    <DataBindContext sourcePathIds="1:1-1:16" propertyKey="37"/>
</SolidColor>

<FontAsset file="Montserrat.ttf" name="Montserrat" id="1:90"/>
```

- A text box anchored right: `originX="1"` with `sizingValue="autoWidth"`.
- Wrapping or fit-to-box: `sizingValue="fixed"` with `width`/`height`, `wrapValue="wrap"`, `overflowValue="fitFontSize"`, `verticalAlignValue="middle"` (`rive docs text`).
- A number into text needs a converter (`DataConverterToString`): `rive docs data`, "Converters".

## Clipping

```xml
<Node name="Body" id="2:11">
    <ClippingShape sourceId="2:22" name="Clip"/>   <!-- clips every drawable under Body -->
    …
</Node>
<Shape name="Mask Panel" id="2:22">                 <!-- shown, no paint -->
    <Rectangle width="920" height="150" originX="0" originY="0" name="Path"/>
</Shape>
```

## Not yet covered by the template

Layout and data techniques that the template doesn't use have their own recipes, each with a minimal example project: [layout-recipes.md](layout-recipes.md) (panels fitted to text, wrapping, title-safe caps, slanted ends, keyed layout values, fitted images, see-through windows) and [data-recipes.md](data-recipes.md) (converters, formulas, registers, looks that follow data, layouts from an enum, flat fields into components, lists).

For anything else, look it up before use, build it in a scratch project first, and test it in the engine:

- **List fields** (`ViewModelPropertyList`, `ArtboardComponentList`, `listIndex`): [data-recipes.md](data-recipes.md#lists), and `rive docs data` → "Lists and repeated artboards". The `Default` instance must hold at least one item (contract §6).
- **Image fields** (`ViewModelPropertyAssetImage`, `ImageAsset`): `rive docs data` → "Changing assets through data binding", `rive docs assets`. Embed a default image (a 1 × 1 transparent PNG keeps an empty slot clear). Bind the `Image` with `propertyKey="206"`. Tested in the engine (workflow-test.md, "Tenth test"):
  - **Fit:** a bare `Image` draws at its own pixel size, so a replacement of another size or aspect breaks the slot. To fit any image, put the `Image` with `fit="contain"` (or `cover`) and a `fill`/`fill` `LayoutParticipant` inside a fixed-size `LayoutComponent` ([layout-recipes.md](layout-recipes.md#fit-a-replaceable-image)).
  - **Global images (contract 1.9 and later):** an image property of a global view model is a memory map key, set with `PATCH /api/memory-map {"Brand/logo": {"image": "<path or data URI>"}}` (never over UDP). Every graphic showing the key shows the same image. `{"image": ""}` empties it (it doesn't restore the embedded default; only a LOAD does). On an older engine, image properties of globals are ignored: put them on the graphic's own view model.
  - **Where images come from:** a file path must be inside the engine's `graphic.folders`, or it's refused. A data URI (`data:image/png;base64,...`) needs no copying. From contract 1.10, `ndi/<sender name>` plays a live NDI source in the image. `aux/1` plays the engine's aux source: on a test engine that's a moving test picture, handy for checking crops and clips with no camera.
  - **Every live picture costs GPU time.** In a multi-box on a test engine with built-in graphics (Intel UHD 770), none took 9 ms a frame, two 14 ms (60 fps) and four 24 ms (41 fps; the limit is 16.7). Fill every window at once and read `GET /api/performance` before promising a layout. Video keyed underneath by the desk, through a see-through window, costs the graphic nothing.
  - **CLI:** `--data` can't set an image field ("no property at this path"). To render other pictures, change the default asset in a scratch copy.
- **Panels fitted to text:** a layout does it with no binds ([layout-recipes.md](layout-recipes.md#a-panel-that-grows-with-its-text)).
- **A computed `stepCount`:** from a list's length through a hidden layout box ([data-recipes.md](data-recipes.md#one-item-per-step-and-stepcount-from-the-list)).

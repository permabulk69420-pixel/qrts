# Still Hours

A furnished one-bedroom apartment set in October 1993. Open `project.godot` in **Godot 4.7.2** and press **F5**. The OpenGL Compatibility project includes the meshes, lighting, collisions and textures. Blender and network access are optional for playing.

## Walkthrough

- **Desktop** — Walk with WASD and look with the mouse. Esc releases the cursor. Click to recapture. Approach the frosted balcony glass within 90 cm, face it and press **E** or left-click.
- **OpenXR** — With an initialized runtime, walk with the left stick and turn smoothly with the right (up to 100°/s). The trigger bends the index and the grip closes the remaining fingers. Touch the glass with a hand to cross.
- **Hand tracking** — Walk and turn physically, or pinch your left thumb and index together and move that hand horizontally in the direction you want to walk. The pinch starts at rest. Release to stop. A tracking loss also stops movement. Open your fingers before starting again. Touch the glass with your palm or index finger.
- **Balcony** — The glass stays shut. A short black loading screen covers the scene change. Turn around and touch the glass again to return. The fixed bedroom window faces east. Its two panes are also frosted, and the courtyard only loads on the balcony.
- **Other objects** — The furniture, clocks, television and bathroom mirror are static. The internal doors stay open and the front door stays locked.

OpenXR is enabled for Android. A desktop OpenXR runtime can be selected with `godot --xr-mode on`. Tracking was tested with simulated input. Physical headset tracking, stereo rendering and device performance still need verification.

## Quest APK

The **Still Hours Quest APK** workflow builds an arm64 APK on `quest-apk` and `main`. Download the signed test APK from a successful run, then install with SideQuest or `adb install -r StillHours.apk`. The package name is `com.permabulk.stillhours`. To use a stable test certificate between runs, configure the optional repository secret `QUEST_TEST_KEY_BASE64` from a base64-encoded Android debug keystore (standard alias and passwords). Otherwise CI creates a fresh key per run, so updating may require uninstalling the old test build.

Local builds use Godot 4.7.2 with its matching Android export templates, JDK 21, Android SDK platform 36 and build tools 36.1.0. Set the Android and Java paths in Godot Editor Settings and export `ANDROID_HOME` and `JAVA_HOME`. Run `bash tools/quest.sh` to install the pinned Godot OpenXR Vendors plugin, test, export and verify `build/StillHours.apk`. The local test keystore is kept outside the project.

The rigged hand models, skin textures and controller pose logic come from the owner's [Open World RPG](https://github.com/permabulk69420-pixel/openworldrpg/tree/3040dc27d1bca5a051adf2e691f7b4c9d20d80c1/player). The apartment adds optical finger tracking and lighting for the windows and lamps.

## Layout and lighting

The apartment measures 8.2 × 7.2 m inside the perimeter, with 2.58 m ceilings and 140 mm partitions. The origin is the living room’s northwest floor corner. In Godot, +X is east, +Y is up and +Z is south. Blender uses (X, −Z, Y) in metres.

- `scenes/walkthrough.tscn` keeps the player and handles the loading screen. `scripts/xr_walk.gd` handles tracked input and stereo fades.
- `scenes/apartment.tscn` instances `scenes/furniture.tscn`. Hide Ceiling and Lintels for a plan view.
- `scenes/balcony.tscn` holds the railing, canopy and exterior view. Only one side of the frosted glass is active at a time.
- The shell uses a 2048² UV2 light atlas, packed normal and roughness maps, and baked shadows. Furniture uses baked vertex lighting and 46 surfaces grouped by room and finish. Moving lights, walls or furniture requires a rebake to update shadows.

## Checks and captures

From the project root, run the following commands. Captures need an OpenGL display.

```sh
godot --headless --import
godot --headless --script tools/smoke.gd
godot --resolution 1680x1120 --script tools/capture.gd -- "$PWD/../apartment-shots"
```

The smoke test checks paths, solid boundaries, scene unloading, spawn points, palm contact, release and controller fallback. The capture script records 19 views including a square floor plan. The busiest sampled desktop frames reported **340,280 triangle primitives and 82 draw calls** against the per-frame ceilings of 1.1 million and 500. These samples use Godot’s visible viewport counters on Mesa software OpenGL with the HUD hidden. They do not predict Quest frame time.

## Editing in Blender

Open **`source/Apartment.blend`** with Blender 4.3 or later. The cutaway opens with ceiling and neighbouring buildings hidden. Expand **Furniture** for the Lounge, Bedroom, Kitchen, Washroom and Hall collections. Each contains smaller groups of editable objects. Base colours are packed. Godot applies the final lighting.

Keep furniture meshes in their room collection with UVs and an existing Interior material. For new variants, duplicate a material to preserve its `finish` property and change its viewport colour. Large obstacles use hidden, axis-aligned cube empties called `Clearance` with the `collider` property. Move and resize those with the objects. Only the Furniture collection is exported from Blender. The structural shell is generated separately in `tools/build.py`. The Hall collection contains the front door joinery, brass hardware and key ledge. The bedroom and bathroom hardware lives with each room. The exporter checks that the brass parts are closed with consistent outward winding.

### Rebuild after editing

Run these optional commands from the repository root on Linux. The bake uses Python 3 with NumPy, SciPy and Pillow, Blender, a C++17 compiler with OpenMP, and the Embree 4 headers and library. This replaces generated resources, including the apartment, balcony and furniture scenes. Keep gameplay changes in separate scripts or scenes.

```sh
work="$PWD/../apartment-build"
mkdir -p "$work"
blender -b source/Apartment.blend --python-exit-code 1 --python tools/export_props.py -- "$work"
g++ -fopenmp -O3 -std=c++17 -shared -fPIC tools/bake.cpp -lembree4 -o "$work/bake.so"
OMP_NUM_THREADS=4 python3 tools/build.py "$work"
godot --headless --import
godot --headless --script tools/pack.gd -- "$work/shell.json"
godot --headless --script tools/smoke.gd
```

To regenerate the original Blender source from the design scripts, use the same work directory. This creates a separate file so hand edits remain safe. To bake this version, substitute `"$work/Furnished.blend"` for `source/Apartment.blend` in the export command above.

```sh
python3 tools/build.py "$work" --shell-only
blender -b --factory-startup --python-exit-code 1 --python tools/blender_shell.py -- "$work/shell.json" "$work/empty.blend"
blender -b "$work/empty.blend" --python-exit-code 1 --python tools/furnish.py -- "$work/Furnished.blend"
```

## Texture sources

`tools/prints.py` draws the original shoreline prints, paper goods, packaging and rug atlas using Pillow and DejaVu fonts. To refresh the scan maps, run `python3 tools/materials.py "$work/polyhaven"` with network access.

The following [Poly Haven assets](https://polyhaven.com/license) are CC0. The game includes locally processed maps, recoloured for each finish.

[White Plaster 02](https://polyhaven.com/a/white_plaster_02) ·
[Dirty Carpet](https://polyhaven.com/a/dirty_carpet) ·
[Old Linoleum Flooring 01](https://polyhaven.com/a/old_linoleum_flooring_01) ·
[Square Tiles 03](https://polyhaven.com/a/square_tiles_03) ·
[Old Wood Floor](https://polyhaven.com/a/old_wood_floor) ·
[Fine Grained Wood](https://polyhaven.com/a/fine_grained_wood) ·
[Concrete Floor Worn 001](https://polyhaven.com/a/concrete_floor_worn_001) ·
[Painted Plaster Wall](https://polyhaven.com/a/painted_plaster_wall) ·
[Decrepit Wallpaper](https://polyhaven.com/a/decrepit_wallpaper) ·
[Rusty Metal 05](https://polyhaven.com/a/rusty_metal_05) ·
[Rough Linen](https://polyhaven.com/a/rough_linen) ·
[Poly Wool Herringbone](https://polyhaven.com/a/poly_wool_herringbone) ·
[Wool Boucle](https://polyhaven.com/a/wool_boucle)

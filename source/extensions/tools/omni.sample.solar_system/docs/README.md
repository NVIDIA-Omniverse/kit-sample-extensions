# Solar System Lab

A procedural scene-authoring sample: eight colored planets, Saturn's tilted
rings, glowing orbit guides, a sun, lighting, and an overview camera. The orbits
use real approximate orbital periods, with deliberately compressed distances and
planet sizes. This is an illustration, not an astronomical simulator.

## Run in Kit

Launch the included app with your released Kit SDK from the repository root:

```sh
/path/to/kit source/apps/omni.sample.solar_system.kit
```

On Windows use `C:/path/to/kit.exe` for the executable. The app loads this sample
directly from source, opens a stage, builds the scene, and docks its controls next
to the RTX viewport. Press **Play** to start the orbits. The first launch may
download Kit extension dependencies and compile shaders.

### Add the extension to another app

After building the repository, enable `omni.sample.solar_system` in your Kit
application's Extension Manager. Open **Window > Solar System Lab**, create a
stage with **File > New** if needed, and click **Build / Rebuild Solar System**.
Press **Play** to animate, **Pause** to inspect, and **Overview** to return to the
camera. Use your application's timeline to scrub through the baked USD animation.

You can also load the source extension directly from an existing Kit application:

```sh
/path/to/kit /path/to/your-app.kit \
  --ext-folder /path/to/kit-sample-extensions/source/extensions/tools \
  --enable omni.sample.solar_system
```

Adjust orbit spacing, planet size, or days per second and rebuild to apply them.
The animation lasts 30 seconds at 24 fps and loops in Kit. Mercury moves much
faster than Neptune; increase days per second to see the outer planets move.

Building replaces this sample's `/SolarSystem` root and changes the stage's shared
timeline range. Other prims are retained. A preexisting `/SolarSystem` without the
sample's marker is rejected. Stage content is authored in the root layer; rebuilding
is not undoable. For best results, start in a fresh stage. Both Y-up and Z-up are
supported. **Export Stage** saves the entire current composed stage, including
animation, to a new file. Existing files are refused.

## Generate without Kit

Only the OpenUSD Python bindings (`pxr`) are needed. With a compatible Python and
platform, install `usd-core` in a virtual environment, or use the Python environment
provided by your OpenUSD SDK. From the repository root:

```sh
python source/extensions/tools/omni.sample.solar_system/omni/sample/solar_system/scene.py \
  solar-system.usda --days-per-second 180 --duration 30
```

Open the resulting USD in a Kit application or another USD viewer, select the
`/SolarSystem/Overview` camera, and play the timeline. No network assets, textures,
external references, or simulation plugins are required. The CLI refuses to
overwrite an existing file.

## Validate

With the same OpenUSD Python environment:

```sh
python source/extensions/tools/omni.sample.solar_system/omni/sample/solar_system/tests/test_scene.py
```

Checks cover an Earth orbit, material bindings, ring topology, export and reopen,
rebuilds, preservation of unrelated content, invalid inputs, name collisions, and
Z-up stages. Kit's extension test runner discovers these tests too.

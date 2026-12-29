# Technology and tools

The platform is chosen from the place where the customer will use the product, before the team exists. Every option receives scores with
reasons, and Python adds what it knows about this machine. A web page or a script needs a stated reason to win against a native option.

## State of each tool

| Tool | Detected | Installed by the factory | Opens, runs and measures the work |
| --- | --- | --- | --- |
| Godot 4.8 | yes | yes | yes: plays steps with keyboard and gamepad, pictures, exports to Linux and Windows |
| Chromium | yes | no: `npx playwright install chromium-headless-shell` | yes: uses the page on two screens like a customer |
| OpenSCAD 2021.01 | yes | yes | yes: builds the solid and measures it, exports STL |
| Python, Node.js | yes | no | yes: tests in isolation |
| Python service with SQLite | yes | no | yes: real requests of two customers, refused data and a restart; its page is used through it |
| Blender 5.3 | yes | yes | not yet |
| Unity, Unreal, Visual Studio, Android Studio, FreeCAD, .NET, FFmpeg | yes | no: licence, account or size | not yet |

`aifactory run <project> hr -- tools` shows the state on your machine.

A tool that needs a payment, an account or a licence is never installed or accepted for you. If it is the best option, the report says so
and the project goes on with the best one that is possible.

## Deliverables

Documents, JSON and CSV data, SVG images, HTML applications, services with stored data, Python and JavaScript modules with tests, source
files of other languages (reviewed, not compiled), Godot projects, scenes, scripts and
shaders, OpenSCAD models, DXF drawings and STL meshes. `aifactory run <project> company -- guide` gives sizes and the level each one can
reach.

## Limits

- The isolated display is drawn by software. It serves to see and play, not to measure the frames of your graphics card.
- Every deliverable is one file of limited size. A large product is made of many small ones, or continues in your usual tools.

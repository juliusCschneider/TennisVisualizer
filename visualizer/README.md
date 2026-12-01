# OpenGL Tennis Serve Rendering Demo

Renders a basic stick figure model performing a tennis serve from the corrosponding json created by the cv portion of this project (see `cv/README.md`).

![Demo Screenshot](demo/demo.png)

## Controls

Left click to move the camera, right click to rotate the camera, scroll to zoom.

Middle click resets the camera.

## Building
The following commands are all from repository root. Project is dependent on CMake.

Mac
```
cmake -S visualizer -B visualizer/build
cmake --build visualizer/build
./visualizer/build/app PATH_TO_CV_OPENGL_JSON.json
```

Windows:
```
cmake -S visualizer -B visualizer/build
cmake --build visualizer/build --config Release
.\visualizer\build\Release\app.exe PATH_TO_CV_OPENGL_JSON.json
```

### Run an example:

Windows:
```
.\visualizer\build\Release\app.exe visualizer\demo\serve_opengl.json
```

Mac/Linux:
```
./visualizer/build/app visualizer\demo\serve_opengl.json
```

## Organization

`assets/`: Contains 3D models (I made) and shaders (taken from HW1 I think)

`lib/`: Autogeneerated GLAD bindings

`src/`: Code folder

`src/core`: World and state implementation

`src/gl`: GLFW engine implementation (can be reused across projects)

`src/gui`: Graphical interface

`src/util`: Extranneous project specific utilities (similar to `gl` but more specific)

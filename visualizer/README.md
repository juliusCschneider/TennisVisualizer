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
```

Windows:

```
cmake -S visualizer -B visualizer/build -G "MinGW Makefiles"
```

After building, run with: 
```
./visualizer/build/app PATH_TO_CV_OPENGL_JSON.json
```


Alternatively, try the bash file in root:
```
./build.sh PATH_TO_CV_OPENGL_JSON.json
```

### Run an example:

```
./build.sh visualizer/demo/serve_opengl.json
```

## Organization

`assets`: Contains 3D models (I made) and shaders (taken from HW1 I think)
`lib`: GLAD
`src/`: Code folder
`src/core`: World and state implementation
`src/gl`: GLFW engine implementation (can be reused across projects)
`src/gui`: Graphical interface
`src/util`: Extranneous project specific utilities (similar to `gl` but more specific)

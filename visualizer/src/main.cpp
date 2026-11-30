#include "core/world.hpp"
#include "gl/camera.hpp"
#include "gl/window.hpp"

#include <iostream>

int main(int argc, char* argv[]){
    if(!initGL()) return -1;
    if(argc > 1) jsonFile = argv[1];
    else{
        std::cerr << "Requires json filepath as first CLI arg" << std::endl;
        return 0;
    }
    initCamera();
    start();
    dispose();
    return 0;
}
#include "core/world.hpp"

#include "core/ball.hpp"
#include "core/figure.hpp"
#include "gl/mesh.hpp"
#include "util/parse.hpp"

#include <glm/gtc/type_ptr.hpp>
#include <iostream>

Mesh court;
char* jsonFile;
CVJSON data;
int frame;

// TODO: Loaded frame data
void initWorld(){
    court.load(ASSET_DIR "models/Court.obj");

    ball.init();
    player.init();

    std::cout << "Loading json: " << jsonFile << std::endl;
    data = parseCVJSON(jsonFile);

    frame = 0;
}

void updateWorld(){
    // TODO: Probably put the timeline integration in here ?

    // Update ball and figure
    if(frame < (int)data.frames.size()){
        const Frame& f = data.frames[frame];

        player.lFoot = f.lFoot;
        player.lKnee = f.lKnee;
        player.lTorso = f.lTorso;
        player.lShoulder = f.lShoulder;
        player.lElbow = f.lElbow;
        player.lHand = f.lHand;

        player.rFoot = f.rFoot;
        player.rKnee = f.rKnee;
        player.rTorso = f.rTorso;
        player.rShoulder = f.rShoulder;
        player.rElbow = f.rElbow;
        player.rHand = f.rHand;

        player.head = f.head;
        player.racket = f.racket;

        ball.pos = f.ball;
        ball.update();

        frame++;
    }
    else{
        frame = 0;
        ball.trail.clear();
    }
}

void renderWorld(){
    court.draw(glm::translate(glm::mat4(1.0f), glm::vec3(0.0f, 0.0f, 0.0f)));

    ball.draw();
    player.draw();
}
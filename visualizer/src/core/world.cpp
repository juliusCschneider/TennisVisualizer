#include "core/world.hpp"

#include "core/ball.hpp"
#include "core/figure.hpp"
#include "gl/mesh.hpp"

#include <glm/gtc/type_ptr.hpp>

Mesh court;

void initWorld(){
    court.load(ASSET_DIR "models/Court.obj");

    ball.init();
    player.init();
}

void updateWorld(){
    // TODO: Probably put the timeline integration in here ?

    // Update ball and figure

    ball.update();
    ball.pos.z -= 0.02f;
}

void renderWorld(){
    court.draw(glm::translate(glm::mat4(1.0f), glm::vec3(0.0f, 0.0f, 0.0f)));

    ball.draw();
    player.draw();
}
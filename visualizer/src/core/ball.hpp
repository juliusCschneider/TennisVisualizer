// TODO: Maybe eventually a ball physics simulation/hit the net check? This seems like it would be more on the input pipeine side though
#pragma once

#include <glad/glad.h>
#include <glm/gtc/type_ptr.hpp>
#include <vector>

struct Ball{
    GLuint vao, vbo;

    glm::vec3 pos;
    std::vector <glm::vec3 > trail;

    void init();
    void update();
    void draw();
};

extern Ball ball;
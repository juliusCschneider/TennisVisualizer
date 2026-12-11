#include "ball.hpp"

#include "core/world.hpp"
#include "gl/camera.hpp"
#include "gl/mesh.hpp"
#include "gl/window.hpp"

#include <algorithm>
#include <cstddef>
#include <iostream>
#include <vector>

#include <assimp/Importer.hpp>
#include <assimp/postprocess.h>
#include <assimp/scene.h>
#include <glad/glad.h>

Ball ball;
Mesh model;

const float FAST_MPS = 40.0f;
const glm::vec3 FAST_TRAIL_COLOR = {0.8f, 0.2f, 0.1f};
const glm::vec3 SLOW_TRAIL_COLOR = {0.3f, 0.9f, 0.3f};

void Ball::init(){
    model.load(ASSET_DIR "models/Ball.obj");

    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);

    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), (void*)offsetof(Vertex, pos));
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), (void*)offsetof(Vertex, norm));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), (void*)offsetof(Vertex, color));
    glEnableVertexAttribArray(2);

    // In default left hand
    pos = {1.10f, 1.08f, 11.62f};
}

void Ball::update(){
    trail.push_back(pos);
}

void Ball::draw(){
    if(trail.size() > 1){
        std::vector<Vertex> trailVertices;

        for(unsigned i = 0;i < trail.size() - 1;i++){
            float speed = glm::length(trail[i + 1] - trail[i]) * data.fps;
            float lerp = std::clamp(speed / FAST_MPS, 0.0f, 1.0f);
            glm::vec3 color = glm::mix(SLOW_TRAIL_COLOR, FAST_TRAIL_COLOR, lerp);
            trailVertices.push_back({trail[i],{0, 1, 0},color});
            trailVertices.push_back({trail[i + 1],{0, 1, 0},color});
        }

        glUniformMatrix4fv(xformLoc, 1, GL_FALSE, glm::value_ptr(cameraProj() * cameraView()));
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);

        glBufferData(GL_ARRAY_BUFFER, trailVertices.size() * sizeof(Vertex), trailVertices.data(), GL_DYNAMIC_DRAW);
        glDrawArrays(GL_LINES, 0, (GLsizei)trailVertices.size());
    }

    model.draw(glm::translate(glm::mat4(1.0f), pos));
}
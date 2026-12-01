#pragma once

#include <glm/glm.hpp>
#include <vector>

struct Frame{
    glm::vec3 lFoot, lKnee, lTorso, lShoulder, lElbow, lHand;
    glm::vec3 rFoot, rKnee, rTorso, rShoulder, rElbow, rHand;
    glm::vec3 head;//, racket;

    bool hasBall = false;
    glm::vec3 ball;
};

struct CVJSON{
    double fps = 60.0;
    std::vector<Frame> frames;
};

CVJSON parseCVJSON(const char* path);

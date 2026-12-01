#include "parse.hpp"

#include <fstream>
#include <iostream>
#include <nlohmann/json.hpp>

// Do we really need the fallback and error checking? Ideally the cv pipeline would always just output the right format
// I suppose this is good coding style though
glm::vec3 toVec3(const nlohmann::json& j, const char* key, glm::vec3 fallback = {0.0f, 0.0f, 0.0f}){
    if(!j.contains(key) || j[key].is_null() || j[key].size() < 3) return fallback;
    return {j[key][0].get<float>(), j[key][1].get<float>(), j[key][2].get<float>()};
}

CVJSON parseCVJSON(const char* path){
    CVJSON result;
    // TODO: Offset player/ball data by certain amount based on where player is standing? This might be more of a CV side problem though.

    std::ifstream file(path);
    if(!file.is_open()){
        std::cerr << "Failed to open JSON file: " << path << "\n";
        return result;
    }

    nlohmann::json root = nlohmann::json::parse(file);
    result.fps = root.value("fps", 60.0);

    Frame prev{};
    for(const auto& jf : root["frames"]){
        Frame f = prev;

        if(jf.contains("player_joints_3d") && !jf["player_joints_3d"].is_null()){
            const auto& p = jf["player_joints_3d"];
            f.lFoot = toVec3(p, "left_ankle", prev.lFoot);
            f.lKnee = toVec3(p, "left_knee", prev.lKnee);
            f.lTorso = toVec3(p, "left_hip", prev.lTorso);
            f.lShoulder = toVec3(p, "left_shoulder", prev.lShoulder);
            f.lElbow = toVec3(p, "left_elbow", prev.lElbow);
            f.lHand = toVec3(p, "left_wrist", prev.lHand);

            f.rFoot = toVec3(p, "right_ankle", prev.rFoot);
            f.rKnee = toVec3(p, "right_knee", prev.rKnee);
            f.rTorso = toVec3(p, "right_hip", prev.rTorso);
            f.rShoulder = toVec3(p, "right_shoulder", prev.rShoulder);
            f.rElbow = toVec3(p, "right_elbow", prev.rElbow);
            f.rHand = toVec3(p, "right_wrist", prev.rHand);

            f.head = toVec3(p, "head_center", prev.head);

            // f.racket = toVec3(p, "racket", f.rHand);
            // if(p.contains("racket") && !p["racket"].is_null()){
            //     f.racket = toVec3(p, "racket", f.rHand);
            // }
            // else{
            //     glm::vec3 forearm = f.rHand - f.rElbow;
            //     float len = glm::length(forearm);
            //     f.racket = len > 1e-4f ? f.rHand + (forearm / len) * 0.55f : f.rHand;
            // }
        }

        if(jf.contains("ball_3d") && !jf["ball_3d"].is_null() && jf["ball_3d"].size() >= 3){
            f.ball = {jf["ball_3d"][0].get<float>(), jf["ball_3d"][1].get<float>(), jf["ball_3d"][2].get<float>()};
            f.hasBall = true;
        }
        else{
            f.ball = f.lHand;
            f.hasBall = false;
        }

        result.frames.push_back(f);
        prev = f;
    }

    return result;
}

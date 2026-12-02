#include "gui/gui.hpp"

#include "imgui.h"
#include "imgui_impl_glfw.h"
#include "imgui_impl_opengl3.h"

#include "core/world.hpp"
#include "gl/window.hpp"

#include <algorithm>
#include <glad/glad.h>
#include <GLFW/glfw3.h>

ImGuiIO* io = nullptr;
bool playing = true;
float playbackSpeed = 1.0f;
double accumFrames = 0.0;
double lastTime = 0.0;

void initGUI(){
    float main_scale = ImGui_ImplGlfw_GetContentScaleForMonitor(glfwGetPrimaryMonitor());

    IMGUI_CHECKVERSION();
    ImGui::CreateContext();

    io = &ImGui::GetIO();
    io->ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
    io->ConfigFlags |= ImGuiConfigFlags_NavEnableGamepad;

    ImGuiStyle& style = ImGui::GetStyle();
    ImGui::StyleColorsDark();
    style.FrameRounding = 3.0f;
    style.GrabRounding = 3.0f;
    style.ScaleAllSizes(main_scale);
    style.FontScaleDpi = main_scale;

    ImGui_ImplGlfw_InitForOpenGL(window, true);
    ImGui_ImplOpenGL3_Init(nullptr);

    lastTime = glfwGetTime();
}

void renderGUI(){
    if(glfwGetWindowAttrib(window, GLFW_ICONIFIED) != 0){
        ImGui_ImplGlfw_Sleep(10);
        return;
    }

    double now = glfwGetTime();
    double dt = now - lastTime;
    lastTime = now;

    int totalFrames = (int)data.frames.size();
    int maxFrame = std::max(0, totalFrames - 1);

    if(playing && totalFrames > 1){
        accumFrames += dt * data.fps * playbackSpeed;
        int step = (int)accumFrames;
        if(step > 0){
            accumFrames -= step;
            frame = (frame + step) % totalFrames;
        }
    }

    ImGui_ImplOpenGL3_NewFrame();
    ImGui_ImplGlfw_NewFrame();
    ImGui::NewFrame();

    ImGuiViewport* viewport = ImGui::GetMainViewport();
    ImGui::SetNextWindowPos(viewport->WorkPos);

    ImGuiWindowFlags windowFlags =
        ImGuiWindowFlags_AlwaysAutoResize |
        ImGuiWindowFlags_NoMove;

    ImGui::SetNextWindowBgAlpha(0.0f);
    ImGui::Begin("Controls", nullptr, windowFlags);
    ImGui::Text(
        "Left click to move\n"\
        "Right click to rotate\n"\
        "Scroll to zoom\n"\
        "Middle click to reset");
    ImGui::End();

    const float pad = 12.0f;
    const float barHeight = 58.0f;
    ImVec2 displaySize = io->DisplaySize;
    ImGui::SetNextWindowPos(ImVec2(pad, displaySize.y - barHeight - pad), ImGuiCond_Always);
    ImGui::SetNextWindowSize(ImVec2(displaySize.x - pad * 2.0f, barHeight), ImGuiCond_Always);

    ImGuiWindowFlags flags =
        ImGuiWindowFlags_NoTitleBar |
        ImGuiWindowFlags_NoResize |
        ImGuiWindowFlags_NoMove |
        ImGuiWindowFlags_NoCollapse;
    ImGui::Begin("Timeline", nullptr, flags);

    if(ImGui::Button(playing ? "Pause" : "Play", ImVec2(60, 0))){
        playing = !playing;
        accumFrames = 0.0;
    }
    ImGui::SameLine();
    if(ImGui::Button("<")){
        playing = false;
        frame = std::max(0, frame - 1);
    }
    ImGui::SameLine();
    if(ImGui::Button(">")){
        playing = false;
        frame = std::min(maxFrame, frame + 1);
    }
    ImGui::SameLine();
    ImGui::SetNextItemWidth(110.0f);
    ImGui::SliderFloat("Speed", &playbackSpeed, 0.1f, 3.0f, "%.2fx");

    double curSec = data.fps > 0.0 ? frame / data.fps : 0.0;
    double totSec = data.fps > 0.0 ? maxFrame / data.fps : 0.0;
    ImGui::SameLine();
    ImGui::Text(" %.2fs/%.2fs (%d/%d)", curSec, totSec, frame, maxFrame);

    ImGui::SetNextItemWidth(-1.0f);
    if(ImGui::SliderInt("##frame", &frame, 0, maxFrame, "")) accumFrames = 0.0;
    ImGui::End();

    ImGui::Render();
    int display_w, display_h;
    glfwGetFramebufferSize(window, &display_w, &display_h);
    glViewport(0, 0, display_w, display_h);
    ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());
}

void cleanupGUI(){
    ImGui_ImplOpenGL3_Shutdown();
    ImGui_ImplGlfw_Shutdown();
    ImGui::DestroyContext();
}

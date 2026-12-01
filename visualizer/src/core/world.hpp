#pragma once

#include "util/parse.hpp"
#include <vector>

extern char* jsonFile;
extern CVJSON data;

void initWorld();
void updateWorld();
void renderWorld();
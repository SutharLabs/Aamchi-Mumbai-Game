#pragma once

#include "CoreMinimal.h"

struct FRanwarWeather
{
    FVector Sun;
    FVector Moon;
    float IlluminatedMoon;
    float Monsoon;
    float HotSeason;
    float CloudCover;
    float RoadWetness;
};

// Date and minutes are Bandra local civil time (UTC+05:30).
FRanwarWeather SampleRanwarWeather(FDateTime Date, double Minutes);

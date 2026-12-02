#pragma once

#include "CoreMinimal.h"

class ARanwarTraffic;
class SWidget;

namespace RanwarMap
{
    FBox2D GetPlayableBounds(const ARanwarTraffic& Traffic);

    void Draw(const ARanwarTraffic& Traffic, const FVector2D& Origin, const FVector2D& Size,
        const FVector& Player, const FVector& Forward, const TOptional<FVector>& Objective,
        TFunctionRef<void(const FVector2D&, const FVector2D&, const FLinearColor&, float)> Line,
        bool bCompact);

    void DrawMinimap(const ARanwarTraffic& Traffic, const FVector2D& Center, double Radius,
        const FVector& Player, const FVector& Forward, const TOptional<FVector>& ActiveObjective,
        TFunctionRef<void(const FVector2D&, const FVector2D&, const FLinearColor&, float)> Line,
        TFunctionRef<FVector2D(const TCHAR*)> MeasureLabel,
        TFunctionRef<void(const TCHAR*, const FVector2D&, bool)> DrawLabel);

    TSharedRef<SWidget> BuildWidget(const ARanwarTraffic& Traffic, const FVector& Player,
        const FVector& Forward, const TOptional<FVector>& Objective);

    TSharedRef<SWidget> BuildCityWidget();
}

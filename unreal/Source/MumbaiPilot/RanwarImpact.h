#pragma once

#include "CoreMinimal.h"

struct FRanwarVehicleImpact
{
    FVector Velocity = FVector::ZeroVector;
    double ClosingSpeed = 0.0;
    double TurnRate = 0.0;
    float ConditionLoss = 0.0f;
    float DentDepth = 0.0f;
};

// Units are Unreal centimetres and seconds. MassShare is the other body's
// share of the pair's mass, or one for an immovable wall.
FRanwarVehicleImpact ResolveRanwarVehicleImpact(const FVector& Incoming, const FVector& OtherVelocity,
    const FVector& Normal, const FVector& ContactOffset, double HalfWidth, double MassShare);

struct FRanwarPanelDent
{
    FVector Position;
    FVector Inward;
    double Depth;
};

FVector DentRanwarVehiclePanel(const FVector& Position, TConstArrayView<FRanwarPanelDent> Dents);

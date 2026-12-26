#pragma once

#include "CoreMinimal.h"
#include "RanwarBulletPhysics.generated.h"

USTRUCT(BlueprintType)
struct FRanwarBulletPhysicsProfile
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Bullet")
    double DryMassKg = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    FVector DryCenterCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    double FuelCapacityLitres = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    double FuelDensityKgPerLitre = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    FVector FuelCenterEmptyCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    FVector FuelCenterFullCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    double KerbFuelFraction = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    double RiderMassKg = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    FVector RiderCenterCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    double FrontBrakeShare = 0.0;

    UPROPERTY(EditAnywhere, Category = "Vehicle load")
    double FrontDriveShare = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    bool bHasFrontAbs = true;

    UPROPERTY(EditAnywhere, Category = "Bullet")
    bool bHasRearAbs = false;

    bool IsValid() const;
};

namespace RanwarBulletPhysics
{
    struct FLoad
    {
        double MassKg;
        FVector CenterCm;
    };

    struct FTireContact
    {
        double AppliedAcceleration;
        double LateralAcceleration;
        bool bFrontLocked;
        bool bRearLocked;
    };

    FLoad CalculateLoad(const FRanwarBulletPhysicsProfile& Profile, double FuelLitres, bool bHasRider);
    FTireContact CalculateTireContact(const FLoad& Load, double FrontAxleCm, double RearAxleCm,
        double Friction, double FrontBrakeShare, double Demand, bool bBraking,
        bool bHasFrontAbs = true, bool bHasRearAbs = false, double FrontDriveShare = 0.0);
    double SteeredRoadAngle(const FVector& HeadstockAxis, double ForkAngle);
    double RollingTravel(const FVector& BodyTravel, double StartYaw, double EndYaw, double RoadPitch,
        double AxleCm, double RoadSteer);
}

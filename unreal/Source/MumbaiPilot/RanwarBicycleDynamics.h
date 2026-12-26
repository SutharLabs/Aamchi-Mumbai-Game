#pragma once

#include "CoreMinimal.h"
#include "RanwarBulletPhysics.h"
#include "RanwarBicycleDynamics.generated.h"

USTRUCT()
struct FRanwarBicycleDynamicsProfile
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double DryMassKg = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double RiderMassKg = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    FVector DryCenterCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    FVector RiderCenterCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double SpeedLimitKph = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double ReverseLimitKph = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double LaunchAccelerationMps2 = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double BrakeDecelerationMps2 = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double DryGrip = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double FrontBrakeShare = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double MaxRiderPowerW = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double RollingResistance = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double DragAreaM2 = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double MaxCurbRiseCm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double SaddleFrequencyHz = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double SaddleDampingRatio = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double SaddleTravelCm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Bicycle")
    double TireDeflectionCm = 0.0;

    bool IsValid() const;
};

namespace RanwarBicycleDynamics
{
    struct FShock
    {
        double CompressionCm = 0.0;
        double VelocityCmS = 0.0;

        void Step(double Seconds, double FrequencyHz, double DampingRatio, double LimitCm);
        bool IsMoving() const;
    };

    struct FRoadContact
    {
        bool bHasGround = false;
        FVector FrontGroundCm = FVector::ZeroVector;
        FVector RearGroundCm = FVector::ZeroVector;
        FShock FrontTire;
        FShock RearTire;
        FShock Saddle;

        FVector2D GroundRise(const FVector& FrontCm, const FVector& RearCm,
            const FVector& FrontNormal, const FVector& RearNormal) const;
        void Observe(const FRanwarBicycleDynamicsProfile& Profile, const FVector& FrontCm, const FVector& RearCm,
            const FVector2D& StepRiseCm, double SpeedCmS, bool bHasRider);
        void Step(const FRanwarBicycleDynamicsProfile& Profile, double Seconds);
        bool IsMoving() const;
    };

    RanwarBulletPhysics::FLoad Load(const FRanwarBicycleDynamicsProfile& Profile, bool bHasRider,
        double SaddleCompressionCm);
    double RequestedAccelerationCm(const FRanwarBicycleDynamicsProfile& Profile, double SpeedCmS, double Throttle,
        bool bBraking, double MassKg, double ConditionFraction);
}

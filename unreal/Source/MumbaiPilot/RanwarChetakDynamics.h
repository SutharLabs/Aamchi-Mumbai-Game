#pragma once

#include "CoreMinimal.h"
#include "RanwarChetakDynamics.generated.h"

USTRUCT(BlueprintType)
struct FRanwarChetakDriveProfile
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Chetak|Powertrain")
    double RatedPowerW = 0.0;

    UPROPERTY(EditAnywhere, Category = "Chetak|Powertrain")
    double RatedPowerRpm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Chetak|Powertrain")
    double PeakTorqueNm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Chetak|Powertrain")
    double PeakTorqueRpm = 0.0;

    // Overall crank-to-wheel reductions in first through fourth, including the primary drive.
    UPROPERTY(EditAnywhere, Category = "Chetak|Powertrain")
    TArray<double> GearRatios;

    bool IsValid() const;
};

namespace RanwarChetakDynamics
{
    // SI units. Throttle < 0 walks the scooter backward, as its gearbox has no reverse.
    double LongitudinalAcceleration(const FRanwarChetakDriveProfile& Profile, double SpeedMps, double Throttle,
        bool bBraking, double MassKg, double ReferenceMassKg, double RearRadiusM, double TopSpeedMps,
        double PaddleSpeedMps, double BrakeDecelerationMps2, double Condition);
}

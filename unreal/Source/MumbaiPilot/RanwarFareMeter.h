#pragma once

#include "CoreMinimal.h"

enum class ERanwarFareMeterState : uint8
{
    Available,
    Engaged,
    Stopped
};

struct FRanwarFareTariff
{
    int32 PaisePerKilometre = 0;
    double MinimumDistanceMetres = 1500.0;
    double WaitingSpeedMetresPerSecond = 100.0 / 60.0;
};

class MUMBAIPILOT_API FRanwarFareMeter
{
public:
    bool Start(const FRanwarFareTariff& InTariff, double InRateMultiplier = 1.0);
    void SetRateMultiplier(double InRateMultiplier);
    // The caller supplies movement produced by driving, excluding vehicle repositioning.
    void Advance(double DeltaSeconds, double TravelledMetres);
    void Stop();
    void Reset();

    ERanwarFareMeterState GetState() const { return State; }
    int32 GetFarePaise() const;
    double GetDistanceMetres() const { return DistanceMetres; }
    double GetDistanceInDistanceModeMetres() const { return DistanceInDistanceModeMetres; }
    FString GetDistanceText() const;
    double GetWaitingSeconds() const { return WaitingSeconds; }
    double GetElapsedSeconds() const { return ElapsedSeconds; }
    double GetRateMultiplier() const { return RateMultiplier; }

private:
    ERanwarFareMeterState State = ERanwarFareMeterState::Available;
    FRanwarFareTariff Tariff;
    double RateMultiplier = 1.0;
    double DistanceMetres = 0.0;
    double DistanceInDistanceModeMetres = 0.0;
    double WaitingSeconds = 0.0;
    double ElapsedSeconds = 0.0;
    double ChargedSteps = 0.0;
    double UnroundedFarePaise = 0.0;
};

#include "RanwarChetakDynamics.h"

namespace
{
    constexpr double ChetakGravityMetresPerSecondSquared = 9.80665;
    constexpr double RollingResistance = 0.015;
    constexpr double TransmissionEfficiency = 0.82;

    double EngineTorque(const FRanwarChetakDriveProfile& Profile, double Rpm)
    {
        const double RatedTorque = 60.0 * Profile.RatedPowerW / (2.0 * UE_PI * Profile.RatedPowerRpm);
        if (Rpm < Profile.PeakTorqueRpm)
        {
            const double Rise = FMath::SmoothStep(0.0, Profile.PeakTorqueRpm, Rpm);
            return Profile.PeakTorqueNm * FMath::Lerp(0.48, 1.0, Rise);
        }
        if (Rpm < Profile.RatedPowerRpm)
        {
            const double Taper = (Rpm - Profile.PeakTorqueRpm) / (Profile.RatedPowerRpm - Profile.PeakTorqueRpm);
            return FMath::Lerp(Profile.PeakTorqueNm, RatedTorque, Taper);
        }
        const double Overrun = FMath::SmoothStep(Profile.RatedPowerRpm, Profile.RatedPowerRpm * 1.24, Rpm);
        return RatedTorque * (Profile.RatedPowerRpm / Rpm) * (1.0 - 0.62 * Overrun);
    }

    double WheelForce(const FRanwarChetakDriveProfile& Profile, double RoadSpeedMps, double RearRadiusM, double GearRatio)
    {
        const double WheelRpm = RoadSpeedMps * 60.0 / (2.0 * UE_PI * RearRadiusM);
        const double EngineRpm = FMath::Max(WheelRpm * GearRatio, Profile.PeakTorqueRpm * 0.65);
        const double Clutch = FMath::Lerp(0.58, 1.0, FMath::SmoothStep(0.0, 4.0, RoadSpeedMps));
        return EngineTorque(Profile, EngineRpm) * GearRatio * TransmissionEfficiency * Clutch / RearRadiusM;
    }
}

bool FRanwarChetakDriveProfile::IsValid() const
{
    return FMath::IsFinite(RatedPowerW) && RatedPowerW > 0.0
        && FMath::IsFinite(PeakTorqueNm) && PeakTorqueNm > 0.0
        && FMath::IsFinite(PeakTorqueRpm) && PeakTorqueRpm > 0.0
        && FMath::IsFinite(RatedPowerRpm) && RatedPowerRpm > PeakTorqueRpm
        && RatedPowerW <= PeakTorqueNm * RatedPowerRpm * (2.0 * UE_PI / 60.0)
        && GearRatios.Num() == 4
        && FMath::IsFinite(GearRatios[0]) && GearRatios[0] > GearRatios[1]
        && GearRatios[1] > GearRatios[2] && GearRatios[2] > GearRatios[3] && GearRatios[3] > 1.0;
}

double RanwarChetakDynamics::LongitudinalAcceleration(const FRanwarChetakDriveProfile& Profile,
    double SpeedMps, double Throttle, bool bBraking, double MassKg, double ReferenceMassKg,
    double RearRadiusM, double TopSpeedMps, double PaddleSpeedMps, double BrakeDecelerationMps2, double Condition)
{
    const double Speed = FMath::Abs(SpeedMps);
    const double RatedTopForce = WheelForce(Profile, TopSpeedMps, RearRadiusM, Profile.GearRatios.Last());
    const double RollingForce = MassKg * ChetakGravityMetresPerSecondSquared * RollingResistance;
    const double DragCoefficient = FMath::Max(0.02, (RatedTopForce - ReferenceMassKg * ChetakGravityMetresPerSecondSquared * RollingResistance)
        / FMath::Square(TopSpeedMps));
    const double RoadResistance = RollingForce + DragCoefficient * FMath::Square(Speed);
    if (bBraking)
    {
        const double BrakeForce = BrakeDecelerationMps2 * ReferenceMassKg * (0.70 + 0.30 * Condition);
        return -FMath::Sign(SpeedMps) * (BrakeForce + RoadResistance) / MassKg;
    }
    if (FMath::Abs(Throttle) <= 0.06)
    {
        const double EngineDrag = 17.0 * FMath::SmoothStep(1.0, 5.0, Speed);
        return -FMath::Sign(SpeedMps) * (RoadResistance + EngineDrag) / MassKg;
    }
    if (Throttle < 0.0)
    {
        return FMath::Clamp((-PaddleSpeedMps * -Throttle - SpeedMps) * 3.0, -1.10, 1.10);
    }

    // The scooter retains the existing throttle input. A virtual rider upshifts the four-speed box.
    const double WheelRpm = Speed * 60.0 / (2.0 * UE_PI * RearRadiusM);
    const double ShiftRpm = FMath::Lerp(Profile.PeakTorqueRpm + 200.0, Profile.RatedPowerRpm + 200.0, Throttle);
    double Reduction = Profile.GearRatios.Last();
    for (double Ratio : Profile.GearRatios)
    {
        if (WheelRpm * Ratio <= ShiftRpm)
        {
            Reduction = Ratio;
            break;
        }
    }
    const double DriveForce = WheelForce(Profile, Speed, RearRadiusM, Reduction) * Throttle * (0.40 + 0.60 * Condition);
    return (DriveForce - RoadResistance) / MassKg;
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarChetakDynamicsTest, "AamchiMumbai.Ranwar.ChetakDynamics",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarChetakDynamicsTest::RunTest(const FString&)
{
    FRanwarChetakDriveProfile Profile;
    TestFalse(TEXT("An unset powertrain does not replace the default scooter dynamics"), Profile.IsValid());
    Profile.RatedPowerW = 5500.0;
    Profile.RatedPowerRpm = 5500.0;
    Profile.PeakTorqueNm = 10.8;
    Profile.PeakTorqueRpm = 3500.0;
    Profile.GearRatios = {15.381, 10.462, 7.238, 5.397};
    TestTrue(TEXT("The Chetak accepts its four decreasing overall gear reductions"), Profile.IsValid());
    constexpr double TopSpeed = 85.0 / 3.6;
    const auto Demand = [&Profile](double Speed, double Throttle, bool bBrake = false,
        double Mass = 178.0, double Condition = 1.0)
    {
        return RanwarChetakDynamics::LongitudinalAcceleration(Profile, Speed, Throttle,
            bBrake, Mass, 178.0, 0.216, TopSpeed, 4.0 / 3.6, 5.2, Condition);
    };
    const double Launch = Demand(0.0, 1.0);
    TestTrue(TEXT("Clutch engagement gives a modest positive launch"), Launch > 1.0 && Launch < 2.6);
    TestTrue(TEXT("Rider or cargo load reduces acceleration"), Demand(8.0, 1.0, false, 210.0) < Demand(8.0, 1.0));
    TestTrue(TEXT("Damage reduces available drive below the healthy value"),
        Demand(8.0, 1.0, false, 178.0, 0.5) < Demand(8.0, 1.0));
    TestTrue(TEXT("Full throttle approaches the authored road speed and settles at it"),
        Demand(19.0, 1.0) > 0.0 && FMath::IsNearlyZero(Demand(TopSpeed, 1.0), 0.001)
            && Demand(TopSpeed + 0.5, 1.0) < 0.0);
    TestTrue(TEXT("Drum braking is stronger than closed-throttle engine braking"),
        Demand(8.0, 1.0, true) < -5.0 && Demand(8.0, 0.0) < 0.0 && Demand(8.0, 0.0) > -1.0);
    TestTrue(TEXT("Paddling stays at walking pace and has no acceleration at its target"),
        Demand(0.0, -1.0) < 0.0 && FMath::IsNearlyZero(Demand(-4.0 / 3.6, -1.0), 0.001));
    return true;
}
#endif

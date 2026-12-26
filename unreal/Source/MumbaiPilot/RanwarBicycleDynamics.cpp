#include "RanwarBicycleDynamics.h"

bool FRanwarBicycleDynamicsProfile::IsValid() const
{
    return DryMassKg >= 8.0 && DryMassKg <= 35.0 && RiderMassKg >= 25.0 && RiderMassKg <= 140.0
        && !DryCenterCm.ContainsNaN() && DryCenterCm.Z > 0.0
        && !RiderCenterCm.ContainsNaN() && RiderCenterCm.Z > 0.0
        && SpeedLimitKph >= 8.0 && SpeedLimitKph <= 45.0 && ReverseLimitKph >= 1.0 && ReverseLimitKph <= 8.0
        && LaunchAccelerationMps2 >= 0.25 && LaunchAccelerationMps2 <= 4.0
        && BrakeDecelerationMps2 >= 1.0 && BrakeDecelerationMps2 <= 9.0
        && DryGrip >= 0.25 && DryGrip <= 1.2 && FrontBrakeShare >= 0.25 && FrontBrakeShare <= 0.90
        && MaxRiderPowerW >= 60.0 && MaxRiderPowerW <= 500.0
        && RollingResistance >= 0.002 && RollingResistance <= 0.035 && DragAreaM2 >= 0.25 && DragAreaM2 <= 1.2
        && MaxCurbRiseCm >= 3.0 && MaxCurbRiseCm <= 15.0
        && SaddleFrequencyHz >= 2.0 && SaddleFrequencyHz <= 10.0
        && SaddleDampingRatio >= 0.35 && SaddleDampingRatio <= 1.5
        && SaddleTravelCm >= 0.3 && SaddleTravelCm <= 4.0 && TireDeflectionCm >= 0.3 && TireDeflectionCm <= 3.0;
}

double RanwarBicycleDynamics::RequestedAccelerationCm(const FRanwarBicycleDynamicsProfile& Profile, double SpeedCmS,
    double Throttle, bool bBraking, double MassKg, double ConditionFraction)
{
    if (bBraking)
    {
        return FMath::IsNearlyZero(SpeedCmS) ? 0.0 : -100.0 * FMath::Sign(SpeedCmS) * Profile.BrakeDecelerationMps2;
    }
    const double SpeedMps = FMath::Abs(SpeedCmS) * 0.01;
    const double RatedLaunch = (Profile.DryMassKg + Profile.RiderMassKg) * Profile.LaunchAccelerationMps2;
    const double Resistance = MassKg * 9.80665 * Profile.RollingResistance
        + 0.5 * 1.2 * Profile.DragAreaM2 * FMath::Square(SpeedMps);
    double DriveForce = 0.0;
    if (Throttle > 0.06)
    {
        DriveForce = FMath::Min(RatedLaunch, Profile.MaxRiderPowerW / FMath::Max(0.5, SpeedMps)) * Throttle;
    }
    else if (Throttle < -0.06)
    {
        const double ReverseFraction = FMath::Clamp(1.0 - 3.6 * SpeedMps / Profile.ReverseLimitKph, 0.0, 1.0);
        DriveForce = RatedLaunch * 0.55 * Throttle * ReverseFraction;
    }
    const double EffectiveDrive = DriveForce * ConditionFraction;
    if (FMath::IsNearlyZero(SpeedCmS) && FMath::Abs(EffectiveDrive) <= Resistance)
    {
        return 0.0;
    }
    const double Direction = FMath::IsNearlyZero(SpeedCmS) ? FMath::Sign(EffectiveDrive) : FMath::Sign(SpeedCmS);
    return 100.0 * (EffectiveDrive - Direction * Resistance) / MassKg;
}

RanwarBulletPhysics::FLoad RanwarBicycleDynamics::Load(
    const FRanwarBicycleDynamicsProfile& Profile, bool bHasRider, double SaddleCompressionCm)
{
    const double RiderMass = bHasRider ? Profile.RiderMassKg : 0.0;
    const double Mass = Profile.DryMassKg + RiderMass;
    const FVector RiderCenter = Profile.RiderCenterCm - FVector::UpVector * SaddleCompressionCm;
    return {Mass, (Profile.DryCenterCm * Profile.DryMassKg + RiderCenter * RiderMass) / Mass};
}

void RanwarBicycleDynamics::FShock::Step(double Seconds, double FrequencyHz, double DampingRatio, double LimitCm)
{
    const double AngularFrequency = 2.0 * UE_PI * FrequencyHz;
    for (double Remaining = Seconds; Remaining > UE_SMALL_NUMBER;)
    {
        const double Dt = FMath::Min(Remaining, 1.0 / 240.0);
        VelocityCmS -= Dt * (2.0 * DampingRatio * AngularFrequency * VelocityCmS
            + FMath::Square(AngularFrequency) * CompressionCm);
        const double ExtensionLimit = -0.5 * LimitCm;
        CompressionCm = FMath::Clamp(CompressionCm + VelocityCmS * Dt, ExtensionLimit, LimitCm);
        if ((CompressionCm == ExtensionLimit && VelocityCmS < 0.0) || (CompressionCm == LimitCm && VelocityCmS > 0.0))
        {
            VelocityCmS = 0.0;
        }
        Remaining -= Dt;
    }
}

bool RanwarBicycleDynamics::FShock::IsMoving() const
{
    return FMath::Abs(CompressionCm) > 0.001 || FMath::Abs(VelocityCmS) > 0.02;
}

FVector2D RanwarBicycleDynamics::FRoadContact::GroundRise(const FVector& FrontCm, const FVector& RearCm,
    const FVector& FrontNormal, const FVector& RearNormal) const
{
    if (!bHasGround)
    {
        return FVector2D::ZeroVector;
    }
    // Measure the step perpendicular to each current surface. A wheel moving along
    // a continuous ramp stays in its support plane and does not excite the shocks.
    return FVector2D(FVector::DotProduct(FrontCm - FrontGroundCm, FrontNormal) / FMath::Max(0.55, FrontNormal.Z),
        FVector::DotProduct(RearCm - RearGroundCm, RearNormal) / FMath::Max(0.55, RearNormal.Z));
}

void RanwarBicycleDynamics::FRoadContact::Observe(const FRanwarBicycleDynamicsProfile& Profile,
    const FVector& FrontCm, const FVector& RearCm, const FVector2D& StepRiseCm, double SpeedCmS, bool bHasRider)
{
    const double SpeedGain = FMath::Clamp(FMath::Abs(SpeedCmS) / 250.0, 0.0, 1.8);
    const double ImpulseGain = 2.0 * UE_PI * Profile.SaddleFrequencyHz * SpeedGain;
    const auto Kick = [&Profile, ImpulseGain](double Rise)
    {
        return FMath::Abs(Rise) > 1.2
            ? FMath::Clamp(Rise, -Profile.MaxCurbRiseCm, Profile.MaxCurbRiseCm) * ImpulseGain : 0.0;
    };
    const double FrontKick = Kick(StepRiseCm.X);
    const double RearKick = Kick(StepRiseCm.Y);
    FrontTire.VelocityCmS += FrontKick * 2.0 * 0.55;
    RearTire.VelocityCmS += RearKick * 2.0 * 0.55;
    if (bHasRider)
    {
        Saddle.VelocityCmS += FrontKick * 0.40 + RearKick * 0.75;
    }
    bHasGround = true;
    FrontGroundCm = FrontCm;
    RearGroundCm = RearCm;
}

void RanwarBicycleDynamics::FRoadContact::Step(const FRanwarBicycleDynamicsProfile& Profile, double Seconds)
{
    FrontTire.Step(Seconds, 2.0 * Profile.SaddleFrequencyHz, Profile.SaddleDampingRatio, Profile.TireDeflectionCm);
    RearTire.Step(Seconds, 2.0 * Profile.SaddleFrequencyHz, Profile.SaddleDampingRatio, Profile.TireDeflectionCm);
    Saddle.Step(Seconds, Profile.SaddleFrequencyHz, Profile.SaddleDampingRatio, Profile.SaddleTravelCm);
}

bool RanwarBicycleDynamics::FRoadContact::IsMoving() const
{
    return FrontTire.IsMoving() || RearTire.IsMoving() || Saddle.IsMoving();
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBicycleDynamicsTest, "AamchiMumbai.Ranwar.BicycleDynamics",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarBicycleDynamicsTest::RunTest(const FString&)
{
    using namespace RanwarBicycleDynamics;
    FRanwarBicycleDynamicsProfile Profile;
    Profile.DryMassKg = 18.2;
    Profile.RiderMassKg = 72.0;
    Profile.DryCenterCm = FVector(-5.7618, 0.2967, 49.5064);
    Profile.RiderCenterCm = FVector(-15.0, 0.0, 104.0);
    Profile.SpeedLimitKph = 26.0;
    Profile.ReverseLimitKph = 4.0;
    Profile.LaunchAccelerationMps2 = 1.15;
    Profile.BrakeDecelerationMps2 = 3.9;
    Profile.DryGrip = 0.68;
    Profile.FrontBrakeShare = 0.68;
    Profile.MaxRiderPowerW = 190.0;
    Profile.RollingResistance = 0.008;
    Profile.DragAreaM2 = 0.60;
    Profile.MaxCurbRiseCm = 7.5;
    Profile.SaddleFrequencyHz = 4.5;
    Profile.SaddleDampingRatio = 0.82;
    Profile.SaddleTravelCm = 2.4;
    Profile.TireDeflectionCm = 1.4;
    TestTrue(TEXT("The roadster load and rigid-frame calibration are valid"), Profile.IsValid());

    const RanwarBulletPhysics::FLoad Empty = Load(Profile, false, 0.0);
    const RanwarBulletPhysics::FLoad Ridden = Load(Profile, true, 0.0);
    TestTrue(TEXT("The measured axle positions put 38.3 percent of the ridden load on the front"),
        FMath::IsNearlyEqual(Empty.MassKg, 18.2, 0.01) && FMath::IsNearlyEqual(Ridden.MassKg, 90.2, 0.01)
        && FMath::IsNearlyEqual((Ridden.CenterCm.X + 56.0737) / 112.1502, 0.38286, 0.0005)
        && FMath::IsNearlyEqual(Ridden.CenterCm.Z, 93.0046, 0.01));
    const double Launch = RequestedAccelerationCm(Profile, 0.0, 1.0, false, Ridden.MassKg, 1.0);
    const double AtSpeedLimit = RequestedAccelerationCm(Profile, 100.0 * 26.0 / 3.6, 1.0, false, Ridden.MassKg, 1.0);
    TestTrue(TEXT("The rider has useful starting torque and reaches the power-limited speed gently"),
        Launch > 90.0 && Launch < 115.0 && AtSpeedLimit >= 0.0 && AtSpeedLimit < 5.0);
    TestTrue(TEXT("Quiet coasting loses speed to resistance and the brakes stop more sharply"),
        RequestedAccelerationCm(Profile, 600.0, 0.0, false, Ridden.MassKg, 1.0) < 0.0
        && RequestedAccelerationCm(Profile, 600.0, 0.0, true, Ridden.MassKg, 1.0) == -390.0);

    FRoadContact Road;
    const FVector Rear = FVector::ZeroVector;
    const FVector Front(112.15, 0.0, 0.0);
    Road.Observe(Profile, Front, Rear, FVector2D::ZeroVector, 0.0, true);
    const FVector RampNormal = FVector(-0.2, 0.0, 1.0).GetSafeNormal();
    const FVector2D Ramp = Road.GroundRise(Front + FVector(15.0, 0.0, 3.0), Rear,
        RampNormal, FVector::UpVector);
    TestTrue(TEXT("Continuous ramp travel produces no sharp step impulse"), FMath::Abs(Ramp.X) < 0.001);
    const FVector RaisedFront = Front + FVector(2.0, 0.0, 6.0);
    const FVector2D SpeedBump = Road.GroundRise(RaisedFront, Rear, FVector::UpVector, FVector::UpVector);
    const FVector2D HighCurb = Road.GroundRise(Front + FVector(2.0, 0.0, 11.0), Rear,
        FVector::UpVector, FVector::UpVector);
    TestTrue(TEXT("A 6 cm edge is traversable while a sharp 11 cm curb exceeds the climb allowance"),
        SpeedBump.X <= Profile.MaxCurbRiseCm && HighCurb.X > Profile.MaxCurbRiseCm);
    Road.Observe(Profile, RaisedFront, Rear, SpeedBump, 250.0, true);
    double PeakSaddle = 0.0;
    double PeakTire = 0.0;
    for (int32 Index = 0; Index < 100; ++Index)
    {
        Road.Step(Profile, 1.0 / 60.0);
        PeakSaddle = FMath::Max(PeakSaddle, Road.Saddle.CompressionCm);
        PeakTire = FMath::Max(PeakTire, Road.FrontTire.CompressionCm);
    }
    TestTrue(TEXT("The front tire and sprung saddle absorb a bump within travel and settle"),
        PeakTire > 0.1 && PeakTire <= Profile.TireDeflectionCm && PeakSaddle > 0.1
        && PeakSaddle <= Profile.SaddleTravelCm && !Road.IsMoving());
    return true;
}
#endif


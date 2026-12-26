#include "RanwarBulletPhysics.h"

namespace
{
    constexpr double BulletGravityCm = 980.665;
}

bool FRanwarBulletPhysicsProfile::IsValid() const
{
    return FMath::IsFinite(DryMassKg) && DryMassKg > 0.0
        && FMath::IsFinite(FuelCapacityLitres) && FuelCapacityLitres > 0.0
        && FMath::IsFinite(FuelDensityKgPerLitre) && FuelDensityKgPerLitre > 0.0
        && FMath::IsFinite(KerbFuelFraction) && KerbFuelFraction > 0.0 && KerbFuelFraction <= 1.0
        && FMath::IsFinite(RiderMassKg) && RiderMassKg > 0.0
        && FrontBrakeShare > 0.0 && FrontBrakeShare < 1.0
        && FrontDriveShare >= 0.0 && FrontDriveShare <= 1.0
        && !DryCenterCm.ContainsNaN() && DryCenterCm.Z > 0.0
        && !FuelCenterEmptyCm.ContainsNaN() && FuelCenterEmptyCm.Z > 0.0
        && !FuelCenterFullCm.ContainsNaN() && FuelCenterFullCm.Z >= FuelCenterEmptyCm.Z
        && !RiderCenterCm.ContainsNaN() && RiderCenterCm.Z > 0.0;
}

RanwarBulletPhysics::FLoad RanwarBulletPhysics::CalculateLoad(
    const FRanwarBulletPhysicsProfile& Profile, double FuelLitres, bool bHasRider)
{
    const double Fuel = FMath::Clamp(FuelLitres, 0.0, Profile.FuelCapacityLitres);
    const double FuelMass = Fuel * Profile.FuelDensityKgPerLitre;
    const FVector FuelCenter = FMath::Lerp(Profile.FuelCenterEmptyCm, Profile.FuelCenterFullCm,
        Fuel / Profile.FuelCapacityLitres);
    const double RiderMass = bHasRider ? Profile.RiderMassKg : 0.0;
    const double Mass = Profile.DryMassKg + FuelMass + RiderMass;
    const FVector Moment = Profile.DryCenterCm * Profile.DryMassKg + FuelCenter * FuelMass
        + Profile.RiderCenterCm * RiderMass;
    return {Mass, Moment / Mass};
}

RanwarBulletPhysics::FTireContact RanwarBulletPhysics::CalculateTireContact(const FLoad& Load,
    double FrontAxleCm, double RearAxleCm, double Friction, double FrontBrakeShare, double Demand, bool bBraking,
    bool bHasFrontAbs, bool bHasRearAbs, double FrontDriveShare)
{
    const double Grip = BulletGravityCm * Friction;
    const double Wheelbase = FrontAxleCm - RearAxleCm;
    const double StaticFrontShare = (Load.CenterCm.X - RearAxleCm) / Wheelbase;
    // Bound the transfer at the available grip. This kinematic chassis keeps both tyres on the road.
    const double Transfer = FMath::Clamp(Demand, -Grip, Grip) * Load.CenterCm.Z / (BulletGravityCm * Wheelbase);
    const double FrontGrip = Grip * FMath::Clamp(StaticFrontShare - Transfer, 0.04, 0.96);
    const double RearGrip = Grip - FrontGrip;
    const double Requested = FMath::Abs(Demand);
    const double FrontDemand = Requested * (bBraking ? FrontBrakeShare : FrontDriveShare);
    const double RearDemand = Requested - FrontDemand;
    const double FrontApplied = FMath::Min(FrontDemand, FrontGrip);
    const double RearApplied = FMath::Min(RearDemand, RearGrip);
    const double LateralAcceleration = FMath::Sqrt(FMath::Max(0.0, FMath::Square(FrontGrip) - FMath::Square(FrontApplied)))
        + FMath::Sqrt(FMath::Max(0.0, FMath::Square(RearGrip) - FMath::Square(RearApplied)));
    return {FMath::Sign(Demand) * (FrontApplied + RearApplied), LateralAcceleration,
        bBraking && !bHasFrontAbs && FrontDemand > FrontGrip + 20.0,
        bBraking && !bHasRearAbs && RearDemand > RearGrip + 20.0};
}

double RanwarBulletPhysics::SteeredRoadAngle(const FVector& HeadstockAxis, double ForkAngle)
{
    const FVector Direction = FQuat(HeadstockAxis, ForkAngle).RotateVector(FVector::ForwardVector);
    return FMath::Atan2(Direction.Y, Direction.X);
}

double RanwarBulletPhysics::RollingTravel(const FVector& BodyTravel, double StartYaw, double EndYaw,
    double RoadPitch, double AxleCm, double RoadSteer)
{
    const FVector StartForward = FRotator(0.0, StartYaw, 0.0).Vector();
    const FVector EndForward = FRotator(0.0, EndYaw, 0.0).Vector();
    const FVector MidForward = (StartForward + EndForward).GetSafeNormal2D();
    const FVector MidRight = FVector::CrossProduct(FVector::UpVector, MidForward);
    const FVector SlopeDirection = MidForward * FMath::Cos(RoadPitch) + FVector::UpVector * FMath::Sin(RoadPitch);
    const FVector RollingDirection = SlopeDirection * FMath::Cos(RoadSteer) + MidRight * FMath::Sin(RoadSteer);
    const FVector AxleTravel = BodyTravel + (EndForward - StartForward) * (AxleCm * FMath::Cos(RoadPitch));
    return FVector::DotProduct(AxleTravel, RollingDirection);
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBulletPhysicsTest, "AamchiMumbai.Ranwar.BulletPhysics",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarBulletPhysicsTest::RunTest(const FString&)
{
    using namespace RanwarBulletPhysics;
    FRanwarBulletPhysicsProfile Profile;
    Profile.DryMassKg = 176.94825;
    Profile.DryCenterCm = FVector(-3.18225, 0.40181, 48.15862);
    Profile.FuelCapacityLitres = 13.5;
    Profile.FuelDensityKgPerLitre = 0.745;
    Profile.FuelCenterEmptyCm = FVector(8.0, 0.0, 73.5);
    Profile.FuelCenterFullCm = FVector(7.0, 0.0, 83.0);
    Profile.KerbFuelFraction = 0.90;
    Profile.RiderMassKg = 75.0;
    Profile.RiderCenterCm = FVector(-24.0, 0.0, 102.0);
    Profile.FrontBrakeShare = 0.72;
    TestTrue(TEXT("Bullet profile includes valid fuel, rider, and dry mass data"), Profile.IsValid());
    const FLoad Empty = CalculateLoad(Profile, 0.0, false);
    const FLoad Kerb = CalculateLoad(Profile, 12.15, false);
    const FLoad Full = CalculateLoad(Profile, 13.5, false);
    const FLoad Ridden = CalculateLoad(Profile, 13.5, true);
    TestTrue(TEXT("The 90-percent tank matches factory mass and a full tank adds the remaining fuel"),
        FMath::IsNearlyEqual(Kerb.MassKg, 186.0, 0.0001) && Full.MassKg > Kerb.MassKg);
    TestTrue(TEXT("Fuel moves the center up and forward while the rider moves it farther up and back"),
        Full.CenterCm.X > Empty.CenterCm.X && Full.CenterCm.Z > Empty.CenterCm.Z
        && Ridden.CenterCm.X < Full.CenterCm.X && Ridden.CenterCm.Z > Full.CenterCm.Z);
    const FTireContact Parking = CalculateTireContact(Ridden, 69.75, -69.75, 0.84, 0.72, 0.0, false);
    const FTireContact Pull = CalculateTireContact(Ridden, 69.75, -69.75, 0.84, 0.72, 200.0, false);
    const FTireContact Emergency = CalculateTireContact(Ridden, 69.75, -69.75, 0.84, 0.72, -900.0, true);
    TestTrue(TEXT("Rear grip supports normal acceleration and longitudinal force consumes available lateral grip"),
        Pull.AppliedAcceleration == 200.0 && Pull.LateralAcceleration < Parking.LateralAcceleration);
    TestTrue(TEXT("Brake demand transfers weight forward and can lock the rear tyre alone"),
        Emergency.AppliedAcceleration > -900.0 && Emergency.AppliedAcceleration < 0.0
        && !Emergency.bFrontLocked && Emergency.bRearLocked);
    const FTireContact NoABS = CalculateTireContact(Ridden, 69.75, -69.75, 0.44, 0.72, -900.0, true, false, false);
    const FTireContact DualABS = CalculateTireContact(Ridden, 69.75, -69.75, 0.44, 0.72, -900.0, true, true, true);
    TestTrue(TEXT("Braking can lock both wheels on wet roads without ABS"), NoABS.bFrontLocked && NoABS.bRearLocked);
    TestTrue(TEXT("Dual-channel ABS keeps both wheels rolling"), !DualABS.bFrontLocked && !DualABS.bRearLocked);
    const FVector Advance(50.0, 0.0, 0.0);
    TestEqual(TEXT("An unsteered forward axle tracks swept distance"), RollingTravel(Advance, 0, 0, 0, 69.75, 0), 50.0);
    TestEqual(TEXT("Reverse travel reverses both wheel angles"), RollingTravel(-Advance, 0, 0, 0, -69.75, 0), -50.0);
    TestTrue(TEXT("The steering angle follows the tilted physical fork axis"),
        SteeredRoadAngle(FVector(-0.49, 0.0, 0.87).GetSafeNormal(), 0.5) < 0.5);
    TestTrue(TEXT("Turning rolls the front and rear wheels along different paths"),
        RollingTravel(Advance, 0, 10, 0, 69.75, 0.28) > RollingTravel(Advance, 0, 10, 0, -69.75, 0));
    return true;
}
#endif

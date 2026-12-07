#include "RanwarImpact.h"

FRanwarVehicleImpact ResolveRanwarVehicleImpact(const FVector& Incoming, const FVector& OtherVelocity,
    const FVector& Normal, const FVector& ContactOffset, double HalfWidth, double MassShare)
{
    FRanwarVehicleImpact Result;
    const FVector Outward = Normal.GetSafeNormal2D();
    Result.Velocity = Incoming;
    Result.ClosingSpeed = FMath::Max(0.0, -FVector::DotProduct(Incoming - OtherVelocity, Outward));
    if (Result.ClosingSpeed < 1.0 || Outward.IsNearlyZero() || FMath::Abs(Normal.Z) > 0.65)
    {
        return Result;
    }

    // Road driving uses a swept body. Remove incoming motion along the wall
    // and retain grazing travel, with a small rebound on higher-speed impacts.
    const double Restitution = FMath::GetMappedRangeValueClamped(FVector2D(280.0, 1350.0),
        FVector2D(0.02, 0.14), Result.ClosingSpeed);
    const double Impulse = Result.ClosingSpeed * (1.0 + Restitution) * MassShare;
    Result.Velocity = FVector::VectorPlaneProject(Incoming, Outward) * 0.90
        + Outward * (FVector::DotProduct(OtherVelocity, Outward) + Result.ClosingSpeed * Restitution * MassShare);
    const double Leverage = FMath::Clamp(FVector::CrossProduct(ContactOffset, Outward).Z / FMath::Max(40.0, HalfWidth), -1.15, 1.15);
    Result.TurnRate = FMath::Clamp(Leverage * Impulse * 0.043, -52.0, 52.0);
    const double DamageSpeed = FMath::Max(0.0, Impulse - 370.0);
    Result.ConditionLoss = static_cast<float>(FMath::Min(44.0, DamageSpeed * DamageSpeed * 0.000025));
    Result.DentDepth = static_cast<float>(FMath::Clamp((Impulse - 620.0) * 0.021, 0.0, 28.0));
    return Result;
}

FVector DentRanwarVehiclePanel(const FVector& Position, TConstArrayView<FRanwarPanelDent> Dents)
{
    FVector Offset = FVector::ZeroVector;
    for (const FRanwarPanelDent& Dent : Dents)
    {
        const FVector FromImpact = Position - Dent.Position;
        const double Inset = FVector::DotProduct(FromImpact, Dent.Inward);
        const double NormalWeight = 1.0 - FMath::SmoothStep(7.0, 47.0, FMath::Abs(Inset));
        const double Across = FVector::VectorPlaneProject(FromImpact, Dent.Inward).Length();
        const double Radius = FMath::Lerp(42.0, 68.0, Dent.Depth / 28.0);
        const double EdgeWeight = 1.0 - FMath::SmoothStep(6.0, Radius, Across);
        // A shallow deterministic fold helps a dent read in diffuse daylight.
        const double Fold = 0.86 + 0.14 * FMath::Cos(FromImpact.Z * 0.21 + Across * 0.11);
        Offset += Dent.Inward * (Dent.Depth * NormalWeight * EdgeWeight * Fold);
    }
    return Position + Offset.GetClampedToMaxSize(34.0);
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarImpactModelTest, "AamchiMumbai.Ranwar.VehicleImpactModel",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarImpactModelTest::RunTest(const FString&)
{
    const FVector Speed(1300.0, 0.0, 0.0);
    const FVector Front(-1.0, 0.0, 0.0);
    const FVector Center(190.0, 0.0, 0.0);
    const auto HeadOn = ResolveRanwarVehicleImpact(Speed, FVector::ZeroVector, Front, Center, 82.0, 1.0);
    TestTrue(TEXT("A head-on impact rebounds with damage and no yaw"), HeadOn.Velocity.X < 0.0
        && HeadOn.ConditionLoss > 20.0f && HeadOn.DentDepth > 10.0f && FMath::IsNearlyZero(HeadOn.TurnRate));
    const auto Glance = ResolveRanwarVehicleImpact(Speed + FVector(0.0, 100.0, 0.0), FVector::ZeroVector,
        FVector(0.0, -1.0, 0.0), Center, 82.0, 1.0);
    TestTrue(TEXT("A low-speed sideswipe keeps lateral travel along the barrier without damage"),
        Glance.Velocity.X > 1100.0 && Glance.Velocity.Y < 0.0 && Glance.ConditionLoss == 0.0f);
    const auto SameLane = ResolveRanwarVehicleImpact(Speed, FVector(1260.0, 0.0, 0.0), Front, Center, 82.0, 0.57);
    TestTrue(TEXT("A co-moving vehicle takes impact only from relative closing speed"),
        SameLane.ClosingSpeed == 40.0 && SameLane.DentDepth == 0.0f);
    const auto Offset = ResolveRanwarVehicleImpact(Speed, FVector::ZeroVector, Front,
        Center + FVector(0.0, 60.0, 0.0), 82.0, 1.0);
    TestTrue(TEXT("An offset hit turns the nose"), Offset.TurnRate > 25.0 && Offset.TurnRate <= 52.0);
    const FRanwarPanelDent Dent{Center, Front, HeadOn.DentDepth};
    const FVector Far = Center + FVector(0.0, 82.0, 0.0);
    TestTrue(TEXT("The dent is local to the impacted panel"), DentRanwarVehiclePanel(Center, MakeArrayView(&Dent, 1)).X < 180.0
        && DentRanwarVehiclePanel(Far, MakeArrayView(&Dent, 1)).Equals(Far));
    return true;
}
#endif

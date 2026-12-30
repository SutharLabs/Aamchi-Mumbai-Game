#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "RanwarBusStop.h"
#include "RanwarEnvironment.h"
#include "RanwarGame.h"
#include "UnrealClient.h"

namespace
{
    const FName CollisionRanwarV1Map(TEXT("/Game/Ranwar/RanwarV1"));

    FVector GameMetresToUnreal(double GameX, double GameZ, double HeightM = 0.0)
    {
        return 100.0 * FVector(-GameZ, GameX, HeightM);
    }

    FVector FrontagePoint(const FVector2D& Start, const FVector2D& End, double Along, double Outward, double Height)
    {
        const FVector2D Tangent = (End - Start).GetSafeNormal();
        const FVector2D Normal(Tangent.Y, -Tangent.X);
        const FVector2D Point = Start + Tangent * Along + Normal * Outward;
        return GameMetresToUnreal(Point.X, Point.Y, Height);
    }

    UWorld* FindActiveRanwarWorld()
    {
        if (!GEngine)
        {
            return nullptr;
        }
        for (const FWorldContext& Context : GEngine->GetWorldContexts())
        {
            UWorld* World = Context.World();
            if (World && World->HasBegunPlay()
                && (Context.WorldType == EWorldType::Game || Context.WorldType == EWorldType::PIE)
                && World->GetOutermost()->GetFName() == CollisionRanwarV1Map)
            {
                return World;
            }
        }
        return nullptr;
    }

    class FCheckJimmeAccess final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckJimmeAccess(FAutomationTestBase& InTest)
            : Test(InTest), LoadDeadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < LoadDeadline) { return false; }
                Test.AddError(TEXT("RanwarV1 did not start for the Care-N-Cure access check"));
                return true;
            }

            APlayerController* Controller = World->GetFirstPlayerController();
            ARanwarCharacter* Walker = Controller ? Cast<ARanwarCharacter>(Controller->GetPawn()) : nullptr;
            if (!Test.TestNotNull(TEXT("Care-N-Cure access test has a walking player"), Walker)) { return true; }

            const FVector2D Corner(133.677, -472.041);
            const FVector2D FrontCorner(151.538, -472.826);
            const FVector2D FarCorner(150.941, -462.700);
            // Check the long side wall separately from the stair opening on the Waroda return.
            const auto StairPoint = [&](double Depth, double Height)
            {
                constexpr double MouthCenter = (0.18 + 1.52) * 0.5;
                const FVector2D Tangent = (FarCorner - FrontCorner).GetSafeNormal();
                const FVector2D Point = FrontCorner + Tangent * MouthCenter + FVector2D(Depth, 0.0);
                return GameMetresToUnreal(Point.X, Point.Y, Height);
            };
            constexpr double LowerLanding = -0.22;
            constexpr double UpperLanding = LowerLanding - 16.0 * 0.272 - 0.50;
            const UCapsuleComponent* Capsule = Walker->GetCapsuleComponent();
            const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();

            if (Waypoint == INDEX_NONE)
            {
                const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), HalfHeight);
                const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarJimmeAccess), false, Walker);
                FHitResult Hit;
                const bool bWallBlocked = World->SweepSingleByChannel(Hit,
                    FrontagePoint(Corner, FrontCorner, 2.2, 0.75, 1.06),
                    FrontagePoint(Corner, FrontCorner, 2.2, -0.55, 1.06), FQuat::Identity, ECC_Pawn, Shape, Query);
                Test.TestTrue(TEXT("The long side wall blocks the full player capsule"),
                    bWallBlocked && !Hit.bStartPenetrating && Hit.ImpactNormal.Z < 0.20);
                const double ShopDoor = (FarCorner - FrontCorner).Size() * 0.40;
                const bool bShopBlocked = World->SweepSingleByChannel(Hit,
                    FrontagePoint(FrontCorner, FarCorner, ShopDoor, 0.7, 1.06),
                    FrontagePoint(FrontCorner, FarCorner, ShopDoor, -0.5, 1.06),
                    FQuat::Identity, ECC_Pawn, Shape, Query);
                Test.TestFalse(TEXT("The adjoining shop entrance permits the player capsule"), bShopBlocked);
                const bool bShopBackBlocked = World->SweepSingleByChannel(Hit,
                    FrontagePoint(FrontCorner, FarCorner, ShopDoor, -1.75, 1.06),
                    FrontagePoint(FrontCorner, FarCorner, ShopDoor, -2.65, 1.06),
                    FQuat::Identity, ECC_Pawn, Shape, Query);
                Test.TestTrue(TEXT("The shop's recessed back wall stops the player"),
                    bShopBackBlocked && !Hit.bStartPenetrating && Hit.ImpactNormal.Z < 0.20);

                const FVector Approach = StairPoint(1.50, 0.0);
                FHitResult Floor;
                if (!Test.TestTrue(TEXT("Stair approach has a floor"), World->LineTraceSingleByChannel(Floor,
                    Approach + FVector(0, 0, 100), Approach - FVector(0, 0, 50), ECC_Pawn, Query)))
                {
                    return true;
                }
                SavedTransform = Walker->GetActorTransform();
                Walker->SetActorLocation(Floor.ImpactPoint + FVector(0, 0, HalfHeight + 3),
                    false, nullptr, ETeleportType::TeleportPhysics);
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Waypoint = 0;
                WalkDeadline = World->GetTimeSeconds() + 9.0;
                return false;
            }

            const FVector Target = StairPoint(Waypoint == 0 ? LowerLanding : UpperLanding, 0.0);
            const FVector Delta = Target - Walker->GetActorLocation();
            if (Delta.Size2D() <= 12.0)
            {
                Walker->GetCharacterMovement()->StopMovementImmediately();
                if (Waypoint++ == 0) { return false; }
                const double FootZ = Walker->GetActorLocation().Z - HalfHeight;
                Test.TestTrue(TEXT("Walk reached the upper landing at 2.88 m"), FMath::IsNearlyEqual(FootZ, 288.0, 12.0));
            }
            else if (World->GetTimeSeconds() < WalkDeadline)
            {
                Walker->AddMovementInput(Delta.GetSafeNormal2D(), FMath::Clamp(Delta.Size2D() / 65.0, 0.35, 1.0), true);
                return false;
            }
            else
            {
                Test.AddError(FString::Printf(TEXT("Player stopped %.1f cm short of the %s while walking the stairs"),
                    Delta.Size2D(), Waypoint == 0 ? TEXT("lower landing") : TEXT("upper landing")));
            }
            Walker->SetActorTransform(SavedTransform, false, nullptr, ETeleportType::TeleportPhysics);
            Walker->GetCharacterMovement()->StopMovementImmediately();
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double LoadDeadline;
        FTransform SavedTransform;
        double WalkDeadline = 0.0;
        int32 Waypoint = INDEX_NONE;
    };

    class FCheckExteriorSolids final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckExteriorSolids(FAutomationTestBase& InTest)
            : Test(InTest), LoadDeadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < LoadDeadline) { return false; }
                Test.AddError(TEXT("RanwarV1 did not start for the exterior roof checks"));
                return true;
            }

            const struct
            {
                const TCHAR* Name;
                double X;
                double Z;
                double RoofHeight;
            } Roofs[] = {
                { TEXT("Balaji Hill Road pitched roof"), 10.50, -489.60, 9.792 },
                { TEXT("Sarkar Plaza shop roof"), 6.00, -519.00, 4.77 },
                { TEXT("Bazar 131 stair block roof"), 157.00, -509.00, 8.93 },
                { TEXT("Bazar worksite roof"), 143.27, -491.60, 7.199 },
                { TEXT("Chapel clay roof beside Aryan Villa"), 175.91697, -424.69681, 7.004 },
                { TEXT("White Rose Cleaners hip roof"), 159.77, -457.52, 8.549 },
            };
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarExteriorSolids), true);
            for (const auto& Roof : Roofs)
            {
                FHitResult Hit;
                const bool bBlocksPawn = World->LineTraceSingleByChannel(Hit,
                    GameMetresToUnreal(Roof.X, Roof.Z, Roof.RoofHeight + 1.0),
                    GameMetresToUnreal(Roof.X, Roof.Z, Roof.RoofHeight - 0.4), ECC_Pawn, Query);
                Test.TestTrue(FString::Printf(TEXT("%s blocks at its visible height"), Roof.Name),
                    bBlocksPawn && FMath::IsNearlyEqual(Hit.ImpactPoint.Z, Roof.RoofHeight * 100.0, 6.0));
            }
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double LoadDeadline;
    };

    class FCheckScarlettAccess final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckScarlettAccess(FAutomationTestBase& InTest)
            : Test(InTest), LoadDeadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < LoadDeadline) { return false; }
                Test.AddError(TEXT("RanwarV1 did not start for the Scarlett Heritage access check"));
                return true;
            }
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarScarlettAccess), true);
            FHitResult Hit;
            const FVector Approach = GameMetresToUnreal(185.400, -409.715, 0.82);
            const FVector Inside = GameMetresToUnreal(184.267, -409.422, 0.82);
            const FVector Gate = GameMetresToUnreal(184.649, -409.521, 0.82);
            const bool bHitGate = World->LineTraceSingleByChannel(Hit, Approach, Inside, ECC_Pawn, Query);
            Test.TestTrue(TEXT("The photographed closed compound gate blocks the approach"),
                bHitGate && FVector::Dist2D(Hit.ImpactPoint, Gate) < 12.0);

            const FVector WallApproach = GameMetresToUnreal(187.072, -404.576, 0.68);
            const FVector WallInside = GameMetresToUnreal(186.346, -404.388, 0.68);
            Test.TestTrue(TEXT("The continuous street-facing compound wall blocks entry"),
                World->LineTraceSingleByChannel(Hit, WallApproach, WallInside, ECC_Pawn, Query));

            const FVector RoofStart = GameMetresToUnreal(178.763, -404.747, 15.0);
            const FVector RoofEnd = GameMetresToUnreal(178.763, -404.747, 7.0);
            Test.TestTrue(TEXT("The modern building body reaches the mapped roof datum"),
                World->LineTraceSingleByChannel(Hit, RoofStart, RoofEnd, ECC_Pawn, Query)
                && FMath::IsNearlyEqual(Hit.ImpactPoint.Z, 1220.0, 4.0));

            const FVector MadheshwariAbove = GameMetresToUnreal(180.031, -451.980, 7.0);
            const FVector MadheshwariBelow = GameMetresToUnreal(180.031, -451.980, 4.9);
            Test.TestTrue(TEXT("The Madheshwari roof extends behind its street frontage"),
                World->LineTraceSingleByChannel(Hit, MadheshwariAbove, MadheshwariBelow, ECC_Pawn, Query)
                && FMath::IsNearlyEqual(Hit.ImpactPoint.Z, 538.0, 4.0));
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double LoadDeadline;
    };

    class FCheckKgnPalaceGate final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckKgnPalaceGate(FAutomationTestBase& InTest)
            : Test(InTest), LoadDeadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < LoadDeadline) { return false; }
                Test.AddError(TEXT("RanwarV1 did not start for the KGN Palace driveway check"));
                return true;
            }

            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarKgnPalaceGate), true);
            for (const double X : {344.28, 344.78, 345.31})
            {
                FHitResult Hit;
                const FVector Approach = GameMetresToUnreal(X, -214.20, 0.85);
                const FVector Inside = GameMetresToUnreal(X, -210.50, 0.85);
                const FVector Gate = GameMetresToUnreal(X, -211.80, 0.85);
                const bool bBlocked = World->LineTraceSingleByChannel(Hit, Approach, Inside, ECC_Pawn, Query);
                Test.TestTrue(TEXT("The KGN Palace boundary blocks its private driveway at the gate"),
                    bBlocked && FVector::Dist2D(Hit.ImpactPoint, Gate) < 18.0);
            }
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double LoadDeadline;
    };

    class FWalkAnniePassage final : public IAutomationLatentCommand
    {
    public:
        explicit FWalkAnniePassage(FAutomationTestBase& InTest)
            : Test(InTest), LoadDeadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < LoadDeadline) { return false; }
                Test.AddError(TEXT("RanwarV1 did not start for the Annie Villa passage check"));
                return true;
            }
            const APlayerController* Controller = World->GetFirstPlayerController();
            ARanwarCharacter* Walker = Controller ? Cast<ARanwarCharacter>(Controller->GetPawn()) : nullptr;
            if (!Test.TestNotNull(TEXT("Annie Villa has an active walking player"), Walker)) { return true; }

            const FVector Approach = GameMetresToUnreal(178.27477, -449.05754);
            const FVector UnderCover = GameMetresToUnreal(180.92391, -449.83285, 0.38);
            const UCapsuleComponent* Capsule = Walker->GetCapsuleComponent();
            const double HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarAnniePassage), false, Walker);
            UCharacterMovementComponent* Movement = Walker->GetCharacterMovement();
            if (!bStarted)
            {
                FHitResult Floor;
                const FVector Up(0.0, 0.0, 70.0);
                if (!Test.TestTrue(TEXT("The left passage approach has a ground surface"),
                    World->LineTraceSingleByChannel(Floor, Approach + Up, Approach - Up, ECC_Pawn, Query)))
                {
                    return true;
                }
                SavedTransform = Walker->GetActorTransform();
                Walker->SetActorLocation(Floor.ImpactPoint + FVector(0.0, 0.0, HalfHeight + 3.0),
                    false, nullptr, ETeleportType::TeleportPhysics);
                Movement->StopMovementImmediately();
                WalkDeadline = World->GetTimeSeconds() + 10.0;
                bStarted = true;
                return false;
            }

            const FVector Goal = bReturning ? Approach : UnderCover;
            const FVector Delta = Goal - Walker->GetActorLocation();
            if (Delta.Size2D() <= 11.0)
            {
                Movement->StopMovementImmediately();
                if (!bReturning)
                {
                    const FVector Center = Walker->GetActorLocation();
                    const FVector Seal = GameMetresToUnreal(181.68007, -450.05274);
                    const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), HalfHeight);
                    FHitResult EndWall;
                    Test.TestTrue(TEXT("The walking player reaches the covered landing at 0.38 m"),
                        FMath::IsNearlyEqual(Center.Z - HalfHeight, UnderCover.Z, 11.0));
                    Test.TestTrue(TEXT("The sealed end stops a standing capsule beyond the landing"),
                        World->SweepSingleByChannel(EndWall, Center + FVector(0, 0, 4),
                            FVector(Seal.X, Seal.Y, Center.Z + 4), FQuat::Identity, ECC_Pawn, Shape, Query)
                        && !EndWall.bStartPenetrating && FMath::Abs(EndWall.ImpactNormal.Z) < 0.2);
                    bReturning = true;
                    WalkDeadline = World->GetTimeSeconds() + 10.0;
                    return false;
                }
                Test.TestTrue(TEXT("The player walks back to Chapel Road"), Movement->IsMovingOnGround());
            }
            else if (World->GetTimeSeconds() < WalkDeadline)
            {
                Walker->AddMovementInput(Delta.GetSafeNormal2D(), FMath::Clamp(Delta.Size2D() / 75.0, 0.30, 0.75), true);
                return false;
            }
            else
            {
                Test.AddError(FString::Printf(TEXT("The player stopped %.1f cm short of %s"), Delta.Size2D(),
                    bReturning ? TEXT("Chapel Road") : TEXT("the covered landing")));
            }
            Walker->SetActorTransform(SavedTransform, false, nullptr, ETeleportType::TeleportPhysics);
            Movement->StopMovementImmediately();
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double LoadDeadline;
        FTransform SavedTransform;
        double WalkDeadline = 0.0;
        bool bStarted = false;
        bool bReturning = false;
    };

    class FCheckStreetFixtures final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckStreetFixtures(FAutomationTestBase& InTest)
            : Test(InTest), LoadDeadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < LoadDeadline) { return false; }
                Test.AddError(TEXT("RanwarV1 did not start for the street fixture collision check"));
                return true;
            }

            APlayerController* Controller = World->GetFirstPlayerController();
            const ARanwarCharacter* Walker = Controller ? Cast<ARanwarCharacter>(Controller->GetPawn()) : nullptr;
            if (!Test.TestNotNull(TEXT("Street fixture test has a walking player"), Walker)) { return true; }
            const UCapsuleComponent* Capsule = Walker->GetCapsuleComponent();
            const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),
                Capsule->GetScaledCapsuleHalfHeight());
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarStreetFixtures), false, Walker);
            const auto CheckFixture = [&](const TCHAR* Name, double GameX, double GameZ, double ClearX, double Height)
            {
                FHitResult Hit;
                const auto Sweep = [&](double AtX)
                {
                    return World->SweepSingleByChannel(Hit, GameMetresToUnreal(AtX, GameZ - 0.85, Height),
                        GameMetresToUnreal(AtX, GameZ + 0.85, Height), FQuat::Identity, ECC_Pawn, Shape, Query);
                };
                const bool bFixtureHit = Sweep(GameX);
                Test.TestTrue(FString::Printf(TEXT("%s blocks a full player capsule"), Name),
                    bFixtureHit && !Hit.bStartPenetrating && FMath::Abs(Hit.ImpactPoint.X + GameZ * 100.0) < 45.0);
                Test.TestFalse(FString::Printf(TEXT("Walking past %s remains clear"), Name), Sweep(ClearX));
            };
            CheckFixture(TEXT("The roadside tree trunk"), 71.884, -51.221, 72.734, 1.15);
            CheckFixture(TEXT("The utility feeder cabinet"), 70.725, -54.220, 71.735, 1.28);

            const auto ProbeGuard = [&](double FromX, double FromZ, double ToX, double ToZ)
            {
                FHitResult Hit;
                return World->LineTraceSingleByChannel(Hit, GameMetresToUnreal(FromX, FromZ, 0.91),
                    GameMetresToUnreal(ToX, ToZ, 0.91), ECC_Pawn, Query);
            };
            Test.TestTrue(TEXT("The left Hetwadi veranda rail blocks at its visible height"),
                ProbeGuard(111.313, -142.716, 113.482, -142.640));
            Test.TestTrue(TEXT("The right Hetwadi veranda rail blocks at its visible height"),
                ProbeGuard(115.041, -142.586, 119.355, -142.434));
            FHitResult EntranceHit;
            const FVector HetwadiEntrance = GameMetresToUnreal(114.262, -142.640, 1.05);
            const FVector HetwadiVeranda = GameMetresToUnreal(114.242, -142.060, 1.05);
            Test.TestFalse(TEXT("The full player capsule fits through the open centre of Hetwadi's veranda"),
                World->SweepSingleByChannel(EntranceHit, HetwadiEntrance, HetwadiVeranda,
                    FQuat::Identity, ECC_Pawn, Shape, Query));
            Test.TestTrue(TEXT("The rear wall of the Hetwadi veranda stops the full player capsule"),
                World->SweepSingleByChannel(EntranceHit, HetwadiVeranda, GameMetresToUnreal(114.234, -141.840, 1.05),
                    FQuat::Identity, ECC_Pawn, Shape, Query) && !EntranceHit.bStartPenetrating
                    && FMath::Abs(EntranceHit.ImpactNormal.Z) < 0.2);
            Test.TestTrue(TEXT("The left Bhalla House veranda rail blocks at its visible height"),
                ProbeGuard(2.393, 50.950, 3.091, 50.995));
            Test.TestTrue(TEXT("The right Bhalla House veranda rail blocks at its visible height"),
                ProbeGuard(2.776, 44.931, 3.475, 44.976));
            Test.TestFalse(TEXT("The centre of Bhalla House's veranda remains open"),
                ProbeGuard(2.629, 47.249, 3.427, 47.300));
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double LoadDeadline;
    };

    class FCheckRanwarCollisionContainment final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarCollisionContainment(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            UWorld* World = FindActiveRanwarWorld();
            if (!World)
            {
                if (FPlatformTime::Seconds() < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("RanwarV1 game world did not start within 60s for CollisionContainment test."));
                return true;
            }

            ARanwarCharacter* Walker = nullptr;
            for (TActorIterator<ARanwarCharacter> It(World); It; ++It)
            {
                Walker = *It;
                break;
            }
            if (!Test.TestNotNull(TEXT("Live ARanwarCharacter exists in RanwarV1"), Walker))
            {
                return true;
            }

            ARanwarEnvironment* Env = nullptr;
            for (TActorIterator<ARanwarEnvironment> It(World); It; ++It)
            {
                Env = *It;
                break;
            }
            if (!Test.TestNotNull(TEXT("ARanwarEnvironment exists in RanwarV1"), Env))
            {
                return true;
            }

            // Phase 0: Static & geometric sweeps across EVERY segment, corner joint, end wing, divider & shelter
            if (Phase == 0)
            {
                const UCharacterMovementComponent* Move = Walker->GetCharacterMovement();
                const UCapsuleComponent* Cap = Walker->GetCapsuleComponent();
                const float CapRadius = Cap ? Cap->GetScaledCapsuleRadius() : 31.0f;
                const float CapHalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 84.0f;

                Test.TestTrue(TEXT("MaxStepHeight in realistic Mumbai curb range [28..40 cm]"),
                    Move && Move->MaxStepHeight >= 28.0f && Move->MaxStepHeight <= 40.0f);
                Test.TestTrue(TEXT("WalkableFloorAngle in [44..48 deg]"),
                    Move && Move->GetWalkableFloorAngle() >= 44.0f && Move->GetWalkableFloorAngle() <= 48.0f);
                Test.TestTrue(TEXT("bUseFlatBaseForFloorChecks enabled for road-to-curb stepping"),
                    Move && Move->bUseFlatBaseForFloorChecks);

                ARanwarBusStop* DefaultStop = GetMutableDefault<ARanwarBusStop>();
                Test.TestNotNull(TEXT("ARanwarBusStop CDO exists"), DefaultStop);
                if (DefaultStop)
                {
                    Test.TestFalse(TEXT("StopNameMarathi configured"), DefaultStop->StopNameMarathi.IsEmpty());
                    Test.TestTrue(TEXT("Default RouteNumbers populated"), DefaultStop->RouteNumbers.Num() >= 3);
                }

                const TArray<FVector>& Shore = Env->GetCoastShoreline();
                UProceduralMeshComponent* BarrierComp = Env->GetSeawallBarrierComponent();
                if (!Test.TestTrue(TEXT("CoastShoreline >= 2 pts & dedicated SeawallBarrier exists"),
                        Shore.Num() >= 2 && BarrierComp != nullptr))
                {
                    return true;
                }
                Test.TestEqual(TEXT("SeawallBarrier explicitly ignores ECC_Camera"),
                    BarrierComp->GetCollisionResponseToChannel(ECC_Camera), ECR_Ignore);
                Test.TestEqual(TEXT("SeawallBarrier explicitly ignores ECC_Visibility"),
                    BarrierComp->GetCollisionResponseToChannel(ECC_Visibility), ECR_Ignore);
                Test.TestEqual(TEXT("SeawallBarrier explicitly blocks ECC_Pawn"),
                    BarrierComp->GetCollisionResponseToChannel(ECC_Pawn), ECR_Block);

                // Sweep EVERY shoreline segment midpoint + EVERY interior corner joint!
                int32 ProbesTested = 0;
                int32 ProbesBlocked = 0;
                int32 CamProbesClear = 0;
                const double SeaZ = Env->GetSeaLevelZ();
                const FCollisionShape PawnCap = FCollisionShape::MakeCapsule(CapRadius, CapHalfH);
                const FCollisionQueryParams QParams(SCENE_QUERY_STAT(RanwarCollisionContainment), false);

                auto CheckBarrierProbe = [&](const FVector& BasePt, const FVector& SeaDir)
                {
                    const FVector Start = FVector(BasePt.X, BasePt.Y, SeaZ + 220.0) - SeaDir * 300.0;
                    const FVector End = FVector(BasePt.X, BasePt.Y, SeaZ + 220.0) + SeaDir * 300.0;
                    FHitResult Hit;
                    const bool bHit = BarrierComp->SweepComponent(Hit, Start, End, FQuat::Identity, PawnCap, false);
                    ++ProbesTested;
                    if (bHit) { ++ProbesBlocked; }

                    TArray<FHitResult> CamHits;
                    World->SweepMultiByChannel(CamHits, Start, End, FQuat::Identity, ECC_Camera,
                        FCollisionShape::MakeSphere(12.0f), QParams);
                    bool bHitBarrier = false;
                    for (const FHitResult& CH : CamHits)
                    {
                        if (CH.GetComponent() == BarrierComp) { bHitBarrier = true; break; }
                    }
                    if (!bHitBarrier) { ++CamProbesClear; }
                };

                for (int32 i = 0; i + 1 < Shore.Num(); ++i)
                {
                    const FVector Edge = (Shore[i + 1] - Shore[i]).GetSafeNormal2D();
                    if (Edge.IsNearlyZero()) { continue; }
                    FVector Seaward(-Edge.Y, Edge.X, 0.0);
                    if (Seaward.Y > 0.0) { Seaward = -Seaward; }
                    CheckBarrierProbe(0.5 * (Shore[i] + Shore[i + 1]), Seaward);
                    if (i > 0)
                    {
                        CheckBarrierProbe(Shore[i], Seaward); // Verify corner joint has ZERO gap!
                    }
                }
                Test.TestTrue(TEXT("Tested shoreline midpoints and corners"), ProbesTested > 0);
                Test.TestEqual(TEXT("ALL shoreline midpoints & corner joints block player capsule"), ProbesBlocked, ProbesTested);
                Test.TestEqual(TEXT("Follow-camera 12cm sphere probe NEVER hits SeawallBarrier"), CamProbesClear, ProbesTested);

                // Verify solid collision exists on Hill Road unified BMC median divider (above curb height at z = 0.25m, spanning median center!)
                FHitResult DivHit;
                const FVector DivFrom = GameMetresToUnreal(6.0, -130.0, 0.24);
                const FVector DivTo = GameMetresToUnreal(14.5, -130.0, 0.24);
                const bool bDividerHit = World->SweepSingleByChannel(DivHit, DivFrom, DivTo, FQuat::Identity,
                    ECC_Pawn, FCollisionShape::MakeSphere(12.0f), QParams);
                Test.TestTrue(TEXT("Hill Road unified BMC median divider blocks player cleanly"), bDividerHit);

                // Verify solid collision exists on St. Peter's 3D BEST Bus Shelter back wall in the live world!
                FHitResult StopHit;
                const FVector StopFrom = GameMetresToUnreal(14.0, -352.0, 1.20);
                const FVector StopTo = GameMetresToUnreal(18.5, -352.0, 1.20);
                const bool bShelterBlocked = World->SweepSingleByChannel(StopHit, StopFrom, StopTo, FQuat::Identity,
                    ECC_Pawn, FCollisionShape::MakeSphere(25.0f), QParams);
                Test.TestTrue(TEXT("St. Peter's 3D BEST Bus Shelter back wall blocks player capsule"), bShelterBlocked);

                // Phase 3 Fix #3: Verify solid WALKABLE 14 cm concrete plinth floor on St. Peter's BEST Bus Stop
                // so Omkar's feet stand cleanly ON TOP of the interlocking pavers (Z >= +10 cm, NEVER sinking to 0)!
                FHitResult PlinthHit;
                const FVector PlinthTop = GameMetresToUnreal(16.0, -352.0, 1.00);
                const FVector PlinthBot = GameMetresToUnreal(16.0, -352.0, -0.50);
                const bool bPlinthFloor = World->LineTraceSingleByChannel(PlinthHit, PlinthTop, PlinthBot,
                    ECC_WorldStatic, QParams);
                Test.TestTrue(
                    FString::Printf(TEXT("St. Peter's BEST bus stop footpath plinth is solid & walkable (ImpactZ=%.1fcm >= 10cm)"),
                        bPlinthFloor ? PlinthHit.ImpactPoint.Z : -999.0),
                    bPlinthFloor && PlinthHit.ImpactPoint.Z >= 10.0);

                // Phase 3 Fix #4: Verify real boundary walls & closed gates are 100% solid (NEVER walkable-through!)
                // Verified directly against ranwar-L5.blend world geometry:
                //   - St. Stanislaus School Gate (L2_gate_school_gate_03): GameXZ (17.87, -327.19), normal (+1, 0)
                //   - Gate boundary wall (L2_gate_walls):                  GameXZ (-141.09, -91.56), normal (0, +1)
                //   - Boundary walls & fences (boundary_walls_and_fences): GameXZ (-137.26, -91.51), normal (0, -1)
                FHitResult SchoolGateHit, GateWallHit, BoundaryWallHit;
                const bool bSchoolGateBlocked = World->SweepSingleByChannel(SchoolGateHit,
                    GameMetresToUnreal(15.5, -327.19, 1.35), GameMetresToUnreal(20.5, -327.19, 1.35),
                    FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(22.0f), QParams);
                const bool bGateWallBlocked = World->SweepSingleByChannel(GateWallHit,
                    GameMetresToUnreal(-141.09, -93.8, 1.00), GameMetresToUnreal(-141.09, -89.2, 1.00),
                    FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(22.0f), QParams);
                const bool bBoundaryWallBlocked = World->SweepSingleByChannel(BoundaryWallHit,
                    GameMetresToUnreal(-137.26, -93.8, 1.00), GameMetresToUnreal(-137.26, -89.2, 1.00),
                    FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(22.0f), QParams);
                Test.TestTrue(TEXT("St. Stanislaus closed school gate (L2_gate_school_gate_03) blocks player capsule"), bSchoolGateBlocked);
                Test.TestTrue(TEXT("Boundary gate wall (L2_gate_walls) blocks player capsule"), bGateWallBlocked);
                Test.TestTrue(TEXT("Boundary walls & fences (boundary_walls_and_fences) block player capsule"), bBoundaryWallBlocked);

                // Prepare Phase 1: Live 2.5-second grounded seaward walk directly on Bandstand Promenade pavers!
                // Bandstand paved promenade at Game(-17.5, 295.0) sits ~3.0m landward of COAST stone parapet;
                // Seaward direction is Game -X => Unreal -Y (0, -1, 0).
                SavedTransform = Walker->GetActorTransform();
                InitialRescues = Walker->GetOceanGuardRescueCount();
                WalkSeawardDir = FVector(0.0, -1.0, 0.0);
                const FVector PromXY = GameMetresToUnreal(-17.0, 295.0, 0.0);
                FHitResult FloorHit;
                double StartZ = 180.0;
                if (World->LineTraceSingleByChannel(FloorHit, FVector(PromXY.X, PromXY.Y, 600.0),
                        FVector(PromXY.X, PromXY.Y, -200.0), ECC_WorldStatic, QParams))
                {
                    StartZ = FloorHit.ImpactPoint.Z + CapHalfH + 4.0;
                }
                WalkStartLoc = FVector(PromXY.X, PromXY.Y, StartZ);
                Walker->SetActorLocation(WalkStartLoc, false, nullptr, ETeleportType::TeleportPhysics);
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Phase = 1;
                PhaseEndTime = World->GetTimeSeconds() + 2.5;
                return false;
            }

            // Phase 1: Actively walk Omkar seaward across Bandstand Promenade pavers into the solid COAST parapet!
            if (Phase == 1)
            {
                if (World->GetTimeSeconds() < PhaseEndTime)
                {
                    Walker->AddMovementInput(WalkSeawardDir, 1.0f);
                    return false;
                }
                const double MovedSeaward = FVector::DotProduct(Walker->GetActorLocation() - WalkStartLoc, WalkSeawardDir);
                const double FinalShoreDist = Env->GetSignedShorelineDistance(Walker->GetActorLocation());
                const double FinalFootZ = Walker->GetActorLocation().Z
                    - (Walker->GetCapsuleComponent() ? Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 84.0);
                const int32 RescuesDuringWalk = Walker->GetOceanGuardRescueCount() - InitialRescues;
                Test.TestTrue(
                    FString::Printf(TEXT("Omkar physically walked seaward toward Bandstand parapet (Moved=%.1fcm)"), MovedSeaward),
                    MovedSeaward >= 40.0);
                Test.TestEqual(TEXT("Zero OceanGuard rescues during promenade walk — solid parapet physically held Omkar!"),
                    RescuesDuringWalk, 0);
                Test.TestTrue(
                    FString::Printf(TEXT("Live seaward walk kept Omkar strictly dry & inland of ocean (SignedDist=%.1fcm, FootZ=%.1fcm)"),
                        FinalShoreDist, FinalFootZ),
                    FinalShoreDist >= 0.0 && FinalFootZ > Env->GetSeaLevelZ() + 20.0);

                // Prepare Phase 2: Live Hill Road road-to-curb step-up walk onto St. Peter's footpath!
                const float CapHalfH = Walker->GetCapsuleComponent() ? Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 84.0f;
                const FVector RoadXY = GameMetresToUnreal(13.8, -352.0, 0.0);
                FHitResult RoadHit;
                double RoadZ = 95.0;
                if (World->LineTraceSingleByChannel(RoadHit, FVector(RoadXY.X, RoadXY.Y, 500.0),
                        FVector(RoadXY.X, RoadXY.Y, -200.0), ECC_WorldStatic,
                        FCollisionQueryParams(SCENE_QUERY_STAT(RanwarCurbStart), false)))
                {
                    RoadZ = RoadHit.ImpactPoint.Z + CapHalfH + 3.0;
                }
                CurbStartLoc = FVector(RoadXY.X, RoadXY.Y, RoadZ);
                CurbStepDir = FVector(0.0, 1.0, 0.0); // Game +X => Unreal +Y (from Hill Rd asphalt onto St. Peter's curb!)
                Walker->SetActorLocation(CurbStartLoc, false, nullptr, ETeleportType::TeleportPhysics);
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Phase = 2;
                PhaseEndTime = World->GetTimeSeconds() + 1.2;
                return false;
            }

            // Phase 2: Walk Omkar from Hill Road asphalt up over the 15cm BMC kerb onto the St. Peter's sidewalk!
            if (Phase == 2)
            {
                if (World->GetTimeSeconds() < PhaseEndTime)
                {
                    Walker->AddMovementInput(CurbStepDir, 1.0f);
                    return false;
                }
                const double CurbAdvance = FVector::DotProduct(Walker->GetActorLocation() - CurbStartLoc, CurbStepDir);
                Test.TestTrue(
                    FString::Printf(TEXT("Omkar stepped smoothly from Hill Road asphalt onto St. Peter's curb/sidewalk (Advance=%.1fcm)"), CurbAdvance),
                    CurbAdvance >= 80.0);

                // Phase 2b: Verify Bandstand seaside promenade benches & SM_Bench apron bench have solid collision (NOT hollow!)
                int32 SolidBenchHits = 0;
                const FCollisionQueryParams BenchQuery(SCENE_QUERY_STAT(RanwarBenchCollision), false);
                // Probe across Bandstand promenade bench strip (1.5 m inland of COAST parapet, height 0.55 m)
                const FVector PromSweepStart = GameMetresToUnreal(-22.5, 255.0, 0.55);
                const FVector PromSweepEnd   = GameMetresToUnreal(-28.5, 345.0, 0.55);
                TArray<FHitResult> BenchHits;
                if (World->SweepMultiByChannel(BenchHits, PromSweepStart, PromSweepEnd, FQuat::Identity,
                        ECC_Pawn, FCollisionShape::MakeBox(FVector(450.0, 450.0, 35.0)), BenchQuery))
                {
                    SolidBenchHits = BenchHits.Num();
                }
                Test.TestTrue(FString::Printf(TEXT("Bandstand promenade benches provide solid blocking geometry (%d hits)"), SolidBenchHits),
                    SolidBenchHits > 0);
                // Check any placed SM_Bench actor explicitly has BlockAll (not NoCollision)
                for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
                {
                    UStaticMeshComponent* SMC = It->GetStaticMeshComponent();
                    const FString MeshName = (SMC && SMC->GetStaticMesh()) ? SMC->GetStaticMesh()->GetName() : FString();
                    if (MeshName.Contains(TEXT("Bench"), ESearchCase::IgnoreCase))
                    {
                        Test.TestNotEqual(
                            FString::Printf(TEXT("Bench mesh %s has solid collision enabled"), *MeshName),
                            SMC->GetCollisionEnabled(), ECollisionEnabled::NoCollision);
                    }
                }

                // Restore Omkar cleanly
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Walker->SetActorTransform(SavedTransform, false, nullptr, ETeleportType::TeleportPhysics);
                return true;
            }
            return true;
        }

    private:
        FAutomationTestBase& Test;
        double Deadline = 0.0;
        int32 Phase = 0;
        double PhaseEndTime = 0.0;
        int32 InitialRescues = 0;
        FVector WalkStartLoc = FVector::ZeroVector;
        FVector WalkSeawardDir = FVector(0.0, -1.0, 0.0);
        FVector CurbStartLoc = FVector::ZeroVector;
        FVector CurbStepDir = FVector(0.0, 1.0, 0.0);
        FTransform SavedTransform;
    };

    // Native Unreal Engine 5.8.4 8-Stop Showcase Screenshot Capture (M01..M08) for AAA dual-model review!
    class FCaptureRanwarShowcase final : public IAutomationLatentCommand
    {
    public:
        explicit FCaptureRanwarShowcase(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 60.0)
        {
            const FShowcaseView BandstandNight = {
                TEXT("UE_M11_night_sky_bandstand"), { -15.5, 270.0, 2.50 }, { 24.0, 330.0, 10.50 }, 84.0f, 1290.0, 12
            };
            const TCHAR* CommandLine = FCommandLine::Get();
            FString ShotList;
            const bool bHasShotList = FParse::Value(CommandLine, TEXT("RanwarShowcaseShots="), ShotList, false);
            if (FParse::Param(CommandLine, TEXT("RanwarDuskSequence")))
            {
                if (bHasShotList)
                {
                    Test.AddError(TEXT("Use either -RanwarDuskSequence or -RanwarShowcaseShots, in separate runs."));
                    return;
                }
                // Sample both the former dome cutoff near 17:39 and sunset near 18:00 from the fixed M11 camera.
                constexpr int32 SampleMinutes[] = {
                    1030, 1050, 1057, 1058, 1059, 1060, 1065, 1073, 1076, 1078, 1079, 1080,
                    1081, 1082, 1085, 1090, 1100, 1110, 1130, 1140
                };
                for (const int32 SampleMinute : SampleMinutes)
                {
                    FShowcaseView& View = Views.Add_GetRef(BandstandNight);
                    View.Name = FString::Printf(TEXT("UE_Dusk_Bandstand_%02d%02d"), SampleMinute / 60, SampleMinute % 60);
                    View.TimeMinutes = SampleMinute;
                }
                return;
            }

            // 12-Stop Phase-3 Showcase Matrix covering Daytime, Nighttime (9:30 PM — ZERO LED clouds!),
            // Monsoon (July 15), Opposite Wanton House gully, B.J. Road undivided ocean boulevard,
            // anti-tiling plaster, balconies + access doors, unique shops & approved 3D hero models!
            Views = {
                { TEXT("UE_M01_bus_stop_stpeters"),       {   7.0, -361.5, 1.72 }, {  15.6, -350.5, 1.85 }, 72.0f,  630.0, 12 },
                { TEXT("UE_M02_bus_stop_bandstand"),      {  21.8,  287.0, 1.82 }, {  30.8,  295.0, 2.00 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M03_hill_unified_divider"),    {   8.5, -108.0, 1.72 }, {  12.0, -148.0, 1.45 }, 72.0f,  630.0, 12 },
                { TEXT("UE_M04_3d_shopfronts_logos"),     {  -2.2, -478.2, 1.72 }, {   7.5, -475.5, 2.25 }, 76.0f,  630.0, 12 },
                { TEXT("UE_M05_realistic_murals_chapel"), { 303.24, -225.11, 1.75 }, { 310.37, -216.16, 3.30 }, 76.0f,  630.0, 12 },
                { TEXT("UE_M06_ranwar_cross_alley"),      { 116.8, -149.2, 1.65 }, { 125.0, -148.5, 2.05 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M07_bandstand_prom_shore"),    { -17.5,  290.0, 2.15 }, { -34.0,  330.0, 0.35 }, 80.0f,  630.0, 12 },
                { TEXT("UE_M07B_night_bandstand_water"), { -17.5,  290.0, 2.15 }, { -34.0,  330.0, 0.35 }, 80.0f, 1290.0, 12 },
                { TEXT("UE_M07C_sea_link_at_night"),     { -17.5,  290.0, 2.15 }, { -260.0, 1150.0, 48.0 }, 68.0f, 1290.0, 12 },
                { TEXT("UE_M07D_sea_link_in_daylight"),  { -17.5,  290.0, 2.15 }, { -260.0, 1150.0, 48.0 }, 68.0f,  630.0, 12 },
                { TEXT("UE_M08_bandstand_bj_road"),       {  18.0,  265.0, 1.68 }, {  12.0,  302.0, 2.20 }, 78.0f,  630.0, 12 },
                { TEXT("UE_M09_wanton_opposite_gully"),   {  -3.0,   14.5, 1.72 }, {  14.0,   15.5, 2.20 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M10_plaster_balconies"),       {   5.5, -215.0, 2.20 }, {  24.0, -215.0, 5.50 }, 74.0f,  630.0, 12 },
                BandstandNight,
                { TEXT("UE_M12_monsoon_sky_hill_rd"),     {   8.5, -108.0, 1.90 }, {  12.0, -148.0, 8.50 }, 76.0f,  630.0,  7 },
                { TEXT("UE_M13_night_hill_road_lamps"),   {   7.0, -361.5, 1.72 }, {  15.6, -350.5, 1.85 }, 72.0f, 1290.0, 12 },
                // 14-Point Audit & 9-Point Upgrade Verification Views (M14..M22):
                { TEXT("UE_M14_wanton_house_bus_stop"),   {  -3.5,   36.5, 1.75 }, { -14.0,   28.5, 1.80 }, 72.0f,  630.0, 12 },
                { TEXT("UE_M15_promenade_wall_cutout"),   {  15.5,  286.0, 1.72 }, {  10.0,  302.0, 0.90 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M16_night_shopboards_lit"),    {   2.55, -483.2, 1.90 }, {  7.35, -474.2, 2.45 }, 58.0f, 1290.0, 12 },
                { TEXT("UE_M17_night_compounds_lit"),     {   3.5, -380.0, 2.35 }, {  24.0, -372.0, 2.85 }, 78.0f, 1290.0, 12 },
                { TEXT("UE_M18_balconies_sidewalls"),     {   5.5, -210.0, 2.80 }, {  22.0, -218.0, 7.60 }, 78.0f,  630.0, 12 },
                { TEXT("UE_M19_waroda_manoville_mural"),  { 148.68, -378.40, 1.75 }, { 156.66, -377.88, 3.20 }, 76.0f, 630.0, 12 },
                { TEXT("UE_M20_stpeters_straight_road"),  {  10.5, -305.0, 4.20 }, {  16.0, -342.0, 1.40 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M21_slanted_roof_gables"),     { 272.2, -180.4, 5.45 }, { 270.4, -168.5, 4.10 }, 66.0f,  630.0, 12 },
                { TEXT("UE_M22_drivable_curbside_fleet"), {   8.5, -372.0, 1.85 }, {  15.5, -356.0, 1.35 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M23_stpeters_curb_ramp"),      {  14.2, -285.0, 1.85 }, {  19.0, -296.0, 0.45 }, 72.0f,  630.0, 12 },
                { TEXT("UE_M24_stpeters_single_wall"),    {  -7.5, -376.0, 21.5 }, {  24.0, -310.0, 1.50 }, 80.0f,  630.0, 12 },
                { TEXT("UE_M25_wanton_upper_railing"),    {  -5.5,    9.5, 4.20 }, { -17.5,   17.5, 7.20 }, 74.0f,  630.0, 12 },
                { TEXT("UE_M26_roof_tiles_eaves_closeup"),{ 277.8, -175.8, 6.10 }, { 272.2, -163.5, 4.25 }, 58.0f,  630.0, 12 },
                { TEXT("UE_M27_chapel_louver_reveal"),    { 307.9, -221.2, 1.60 }, { 310.7, -217.0, 1.55 }, 42.0f,  630.0, 12 },
                // View Tibbs and Jimme's from beyond the sidewalk lamp, at the same time as M16.
                { TEXT("UE_M16B_night_shopboards_closeup"), { 2.75, -468.80, 1.92 }, { 7.33, -472.15, 2.28 }, 66.0f, 1290.0, 12 },
                { TEXT("UE_M28_jimme_stair_approach"),    { 135.8, -480.6, 2.30 }, { 141.6, -471.5, 2.50 }, 62.0f, 630.0, 12 },
                { TEXT("UE_M29_waroda_roof_row"),         { 144.6, -442.0, 1.65 }, { 161.0, -435.6, 3.30 }, 72.0f, 630.0, 12 },
                { TEXT("UE_M30_veronica_night_street"),   {  91.8,  -73.5, 2.00 }, { 108.0,  -87.4, 2.80 }, 74.0f, 1290.0, 12 },
            };

            if (!bHasShotList)
            {
                return;
            }

            Views.Append({
                { TEXT("UE_M31_chapel_waroda_shopfront"), { 158.2, -474.2, 1.68 }, { 164.2, -471.15, 1.90 }, 70.0f, 630.0, 12 },
                { TEXT("UE_M32_waroda_shawarma_frontage"), { 140.8, -348.7, 1.68 }, { 142.35, -340.57, 1.90 }, 68.0f, 630.0, 12 },
                { TEXT("UE_M33_somnath_wayside_cross"), { -44.8, -190.4, 1.68 }, { -51.90, -194.40, 1.22 }, 72.0f, 630.0, 12 },
                { TEXT("UE_M34_blue_nile_frontage"), { 107.6, -281.7, 1.68 }, { 109.7, -274.4, 2.00 }, 68.0f, 630.0, 12 },
                { TEXT("UE_M35_chapel_timber_house_front"), { 189.669, -407.470, 4.950 }, { 183.456, -405.891, 3.160 }, 88.0f, 850.0, 12 },
                { TEXT("UE_M36_chapel_timber_porch_detail"), { 186.813, -413.228, 1.520 }, { 182.166, -407.881, 2.160 }, 73.0f, 850.0, 12 },
                { TEXT("UE_M37_chapel_adjacent_rooflines"), { 189.669, -407.470, 5.200 }, { 182.900, -407.860, 3.550 }, 116.0f, 850.0, 12 },
                { TEXT("UE_M38_aryan_villa_cover_and_grilles"), { 189.669, -407.470, 5.200 }, { 181.900, -413.400, 5.300 }, 55.0f, 850.0, 12 },
                { TEXT("UE_M39_chapel_west_screened_gallery"), { 195.250, -395.250, 4.300 }, { 188.950, -396.350, 2.950 }, 95.0f, 850.0, 12 },
                { TEXT("UE_M40_chapel_hipped_veranda"), { 185.900, -422.350, 5.650 }, { 180.080, -423.160, 3.350 }, 106.0f, 850.0, 12 },
                { TEXT("UE_M41_annie_villa_arched_frontage"), { 175.458, -445.827, 2.780 }, { 179.463, -446.738, 3.100 }, 105.0f, 850.0, 12 },
                // Chapel Road reference cameras, seated in the game lane for clear sightlines.
                { TEXT("UE_M42_cordeliers_photo_angle"), { 190.719, -406.545, 1.800 }, { 186.968, -397.275, 4.667 }, 75.0f, 655.0, 2 },
                { TEXT("UE_M43_chapel_veranda_photo_angle"), { 179.155, -435.407, 2.450 }, { 177.505, -425.545, 4.818 }, 75.0f, 665.0, 11 },
                { TEXT("UE_M44_chapel_hip_roof_photo_angle"), { 185.550, -413.160, 2.450 }, { 178.183, -419.922, 5.507 }, 75.0f, 665.0, 11 },
                { TEXT("UE_M45_annie_villa_photo_angle"), { 175.862, -448.186, 1.840 }, { 179.440, -446.783, 2.600 }, 54.0f, 660.0, 10, 0.75f, 2.2f },
                { TEXT("UE_M46_annie_villa_stair_and_passage"), { 176.449, -447.784, 1.690 }, { 179.256, -448.552, 1.620 }, 88.0f, 660.0, 10 },
                { TEXT("UE_M47_annie_villa_crucifix_detail"), { 177.890, -445.882, 1.360 }, { 179.648, -445.536, 0.880 }, 54.0f, 660.0, 10 },
                { TEXT("UE_M48_annie_corpus_alignment"), { 178.939, -445.501, 0.960 }, { 179.629, -445.531, 0.845 }, 35.0f, 660.0, 10, 0.75f },
                { TEXT("UE_M49_hill_waroda_corner"), { 8.347, 2.685, 1.72 }, { 14.10, 7.20, 2.80 }, 82.0f, 705.0, 12 },
                { TEXT("UE_M50_waroda_best_approach"), { 78.378, -170.297, 1.72 }, { 76.570, -166.959, 1.62 }, 80.0f, 705.0, 12 },
                { TEXT("UE_M51_hill_reading_window"), { 6.159, -278.410, 1.70 }, { 1.764, -279.971, 1.39 }, 51.0f, 750.0, 12 },
                { TEXT("UE_M52_waroda_sitting_room"), { 84.026, -157.293, 1.70 }, { 75.632, -150.235, 4.17 }, 52.0f, 750.0, 12 },
                { TEXT("UE_M53_st_andrews_supported_portal"), { -55.60, 80.75, 1.70 }, { -54.835, 88.85, 2.72 }, 77.0f, 705.0, 12 },
                { TEXT("UE_M54_st_peters_hill_gate"), { 6.5, -409.85, 1.72 }, { 12.24, -410.34, 1.70 }, 77.0f, 705.0, 12 },
                { TEXT("UE_M55_waroda_kitchen_window"), { 137.266, -461.773, 1.70 }, { 137.361, -460.496, 1.45 }, 67.0f, 750.0, 12 },
                { TEXT("UE_M56_st_andrews_full_frontage"), { -56.20, 78.85, 1.70 }, { -54.835, 88.85, 2.82 }, 77.0f, 705.0, 12 },
                { TEXT("UE_M57_hill_corner_storefront"), { 0.75, -500.70, 1.72 }, { 5.35, -495.60, 1.73 }, 75.0f, 705.0f, 12 },
                { TEXT("UE_M58_mehboob_bus_stop"), { 6.2, -45.2, 1.72 }, { 14.8, -42.0, 1.70 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M59_hill_studio_waiting_shelter"), { 176.148, 230.361, 1.70 }, { 178.750, 235.350, 1.32 }, 67.0f, 705.0f, 12 },
                { TEXT("UE_M60_bazar_mosque_road"), { 144.45, -587.50, 1.70 }, { 143.90, -609.20, 1.90 }, 68.0f, 705.0f, 12 },
                { TEXT("UE_M61_waroda_mosque_footway"), { 155.07, -593.90, 1.70 }, { 168.75, -596.34, 1.96 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M62_waroda_mosque_entrance"), { 172.50, -612.60, 1.70 }, { 169.50, -600.40, 2.05 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M63_bazar_overhang_clearance"), { 145.95, -615.35, 1.70 }, { 146.75, -620.10, 3.10 }, 76.0f, 705.0f, 12 },
                { TEXT("UE_M64_bazar_road_past_former_gate"), { 143.20, -552.0, 2.35 }, { 143.12, -573.20, 1.70 }, 78.0f, 705.0f, 12 },
                { TEXT("UE_M65_bazar_road_junction_paving"), { 153.35, -485.1, 2.05 }, { 155.0, -479.90, 0.22 }, 74.0f, 705.0f, 12 },
                { TEXT("UE_M66_hill_road_east_continuation"), { -6.52, -534.8, 3.00 }, { -6.38, -565.54, 1.35 }, 76.0f, 705.0f, 12 },
                { TEXT("UE_M67_bandra_mariam_facade"), { 347.71, 132.38, 2.25 }, { 363.86, 150.05, 6.05 }, 70.0f, 705.0f, 12 },
                { TEXT("UE_M68_st_andrew_road_glazed_block"), { -183.43, -93.4, 2.20 }, { -186.92, -69.93, 10.4 }, 78.0f, 705.0f, 12 },
                { TEXT("UE_M69_manuel_gonsalves_raised_court"), { -168.72, -414.82, 2.15 }, { -164.98, -379.80, 6.55 }, 67.0f, 705.0f, 12 },
                { TEXT("UE_M70_st_andrews_college_entry"), { -203.75, -326.10, 2.20 }, { -161.72, -330.97, 7.35 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M71_mehboob_studio_north_elevation"), { 133.57, 117.81, 3.15 }, { 208.26, 139.36, 11.4 }, 62.0f, 705.0f, 12 },
                { TEXT("UE_M72_best_k7_on_hill_road"), { 6.75, -440.40, 2.20 }, { -0.9, -431.4, 1.52 }, 68.0f, 705.0f, 12 },
                { TEXT("UE_M73_k7_right_windscreen_seam"), { 1.83, -437.60, 2.00 }, { -.10, -435.30, 1.86 }, 38.0f, 705.0f, 12 },
                { TEXT("UE_M74_k7_left_windscreen_seam"), { -4.20, -437.60, 2.00 }, { -2.21, -435.20, 1.86 }, 38.0f, 705.0f, 12 },
                { TEXT("UE_M75_k7_front_wheel_fit"), { 2.92, -434.38, .74 }, { .18, -433.67, .53 }, 38.0f, 705.0f, 12 },
                { TEXT("UE_M76_k7_rear_wheel_fit"), { 3.25, -428.83, .74 }, { .32, -429.38, .53 }, 38.0f, 705.0f, 12 },
                { TEXT("UE_M77_k7_paint_near"), { 3.27, -432.50, .87 }, { .27, -432.28, .87 }, 40.0f, 705.0f, 12 },
                { TEXT("UE_M78_k7_paint_far"), { 17.58, -433.53, .87 }, { .27, -432.28, .87 }, 40.0f, 705.0f, 12 },
                { TEXT("UE_M79_k7_rear_quarter"), { 5.5, -421.1, 2.00 }, { -.9, -430.6, 1.45 }, 63.0f, 705.0f, 12 },
                { TEXT("UE_M80_k7_passenger_aisle"), { -1.06, -434.27, 1.93 }, { -.84, -429.32, 1.50 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M81_k7_rear_lamp_mount"), { 1.85, -424.00, 1.14 }, { .30, -427.18, .92 }, 31.0f, 705.0f, 12 },
                { TEXT("UE_M82_k7_front_tread"), { 1.63, -434.83, 1.00 }, { .20, -433.67, .54 }, 44.0f, 705.0f, 12 },
                { TEXT("UE_M83_k7_rear_tread"), { 2.15, -427.36, .88 }, { .30, -429.36, .51 }, 37.0f, 705.0f, 12 },
                { TEXT("UE_M84_k7_front_cap_and_route_display"), { -1.04, -440.05, 2.65 }, { -1.04, -435.30, 2.34 }, 36.0f, 705.0f, 12 },
                { TEXT("UE_M85_k7_pillar_and_route_display"), { 2.10, -438.00, 2.68 }, { -.70, -435.05, 2.38 }, 39.0f, 705.0f, 12 },
                { TEXT("UE_M86_thar_coat_near"), { 14.40, -255.60, 1.80 }, { 19.20, -252.00, .97 }, 50.0f, 705.0f, 12 },
                { TEXT("UE_M87_thar_coat_far"), { 6.24, -261.72, 3.21 }, { 19.20, -252.00, .97 }, 19.6f, 705.0f, 12 },
                { TEXT("UE_M88_bazar_bakery_noor_street_view"), { 143.05, -547.80, 2.37 }, { 143.60, -563.0, 2.37 }, 94.0f, 705.0f, 12 },
                { TEXT("UE_M89_bazar_kapasi_door_approach"), { 146.0, -507.50, 1.70 }, { 150.2, -498.9, 1.80 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M90_bazar_jeff_corner"), { 152.55, -481.85, 1.70 }, { 159.6, -477.6, 2.15 }, 76.0f, 705.0f, 12 },
                { TEXT("UE_M91_bazar_st_josephs_chapel"), { 143.85, -629.9, 1.80 }, { 150.16, -628.7, 3.48 }, 100.0f, 705.0f, 12 },
                { TEXT("UE_M92_chapel_house_entry"), { 190.652, -401.274, 1.48 }, { 193.276, -401.543, 1.23 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M93_waroda_residence_entry"), { 77.695, -138.650, 1.48 }, { 75.160, -139.338, 1.21 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M94_veronica_avlin_ville_entry"), { 101.978, -72.764, 1.48 }, { 104.480, -71.967, 1.22 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M95_hill_gulsherabad_lobby"), { -23.111, -600.697, 1.48 }, { -25.730, -601.011, 1.23 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M96_nagrana_lane_entry"), { 68.282, -156.514, 1.48 }, { 69.477, -158.853, 1.22 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M97_veronica_open_entrance"), { 120.593, -233.395, 1.50 }, { 122.027, -236.567, 1.23 }, 76.0f, 705.0f, 12 },
                { TEXT("UE_M98_bazar_open_entrance"), { 143.853, -602.744, 1.50 }, { 140.487, -603.636, 1.23 }, 76.0f, 705.0f, 12 },
                { TEXT("UE_M99_chapel_pharmacy_front_stair"), { 151.42, -468.25, 1.73 }, { 144.50, -469.18, 2.63 }, 82.0f, 705.0f, 12 },
                { TEXT("UE_M100_chapel_waroda_tree_line"), { 156.12, -474.58, 1.73 }, { 148.90, -447.90, 3.75 }, 89.0f, 705.0f, 12 },
                { TEXT("UE_M101_chapel_bazar_market_approach"), { 153.70, -473.85, 1.73 }, { 152.37, -502.0, 4.0 }, 87.0f, 705.0f, 12 },
                { TEXT("UE_M102_chapel_junction_reverse"), { 155.02, -482.40, 1.73 }, { 155.02, -461.50, 2.6 }, 83.0f, 705.0f, 12 },
                { TEXT("UE_M103_bazar_market_shopfronts"), { 149.28, -489.00, 1.76 }, { 153.93, -489.09, 3.50 }, 90.0f, 705.0f, 12 },
                { TEXT("UE_M104_bazar_worksite_shades"), { 152.55, -487.00, 1.74 }, { 148.90, -485.70, 2.58 }, 89.0f, 705.0f, 12 },
                { TEXT("UE_M105_bazar_junction_approach"), { 150.30, -488.55, 1.73 }, { 153.40, -473.60, 2.30 }, 92.0f, 705.0f, 12 },
                { TEXT("UE_M106_bazar_market_reverse"), { 152.88, -484.32, 1.71 }, { 150.67, -499.86, 2.90 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M107_bazar_131_cream_shop_row"), { 146.68, -506.20, 1.71 }, { 149.95, -507.91, 3.36 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M108_bazar_131_shree_laxmi"), { 149.39, -500.12, 1.73 }, { 145.76, -499.43, 3.50 }, 93.0f, 705.0f, 12 },
                { TEXT("UE_M109_bazar_131_toward_junction"), { 147.45, -507.60, 1.71 }, { 150.35, -488.50, 3.3 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M110_bazar_131_into_market"), { 149.38, -498.14, 1.71 }, { 146.55, -517.90, 3.10 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M111_bazar_laxmi_entrance"), { 149.39, -500.12, 1.73 }, { 145.66, -499.52, 1.45 }, 94.0f, 705.0f, 12 },
                { TEXT("UE_M112_bazar_cream_row_doors"), { 146.68, -506.20, 1.71 }, { 149.92, -508.53, 1.40 }, 94.0f, 705.0f, 12 },
                { TEXT("UE_M113_bazar_opening_shop_doors"), { 149.28, -489.00, 1.76 }, { 153.78, -489.27, 1.43 }, 90.0f, 705.0f, 12 },
                { TEXT("UE_M114_bazar_variety_gate"), { 149.20, -492.95, 1.67 }, { 147.81, -493.24, 1.38 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M115_bazar_sanz_closures"), { 152.64, -482.70, 1.72 }, { 155.64, -482.48, 1.46 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M116_hill_road_market_shelter"), { -7.35, -493.78, 1.78 }, { -13.72, -488.68, 1.72 }, 92.0f, 705.0f, 12 },
                { TEXT("UE_M117_hill_road_convent_stalls"), { -9.47, -495.69, 1.76 }, { -17.39, -501.38, 1.60 }, 93.0f, 705.0f, 12 },
                { TEXT("UE_M118_hill_road_balaji_corner"), { -7.95, -498.58, 1.78 }, { 3.86, -490.12, 4.17 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M119_hill_road_westbound_reference"), { -10.81, -502.27, 1.86 }, { -8.20, -479.10, 2.22 }, 94.0f, 705.0f, 12 },
                { TEXT("UE_M120_hill_road_east_island"), { -6.02, -502.18, 1.80 }, { -5.50, -523.75, 1.43 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M121_cheap_jack_shop_row"), { -6.40, -458.65, 1.83 }, { 9.0, -461.0, 3.50 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M122_hill_road_green_frontage"), { -7.65, -450.8, 1.81 }, { 12.0, -429.8, 3.12 }, 89.0f, 705.0f, 12 },
                { TEXT("UE_M123_st_josephs_convent_gate_five"), { -3.1, -445.3, 1.83 }, { -13.0, -442.0, 2.35 }, 83.0f, 705.0f, 12 },
                { TEXT("UE_M124_manuel_gonsalves_junction"), { 5.65, -432.8, 1.80 }, { 0.0, -415.0, 3.58 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M125_landmark_building_glass_frontage"), { 4.2, -416.5, 1.85 }, { -8.30, -400.3, 7.43 }, 85.0f, 705.0f, 12 },
                { TEXT("UE_M126_manuel_gonsalves_road_from_hill_road"), { 2.54, -420.83, 1.80 }, { -24.0, -420.25, 3.83 }, 92.0f, 705.0f, 12 },
                { TEXT("UE_M127_hill_road_bakery_and_corner_shops"), { 0.34, -514.18, 1.83 }, { 12.7, -514.1, 2.63 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M128_hill_market_stop_across_the_crossing"), { 0.34, -514.18, 1.83 }, { -14.0, -493.0, 2.90 }, 92.0f, 705.0f, 12 },
                { TEXT("UE_M129_st_peters_road_market_approach"), { 17.27, -503.77, 1.83 }, { 45.0, -493.9, 2.20 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M130_st_peters_sports_court_gate"), { 26.80, -501.48, 1.83 }, { 31.20, -493.60, 2.10 }, 89.0f, 705.0f, 12 },
                { TEXT("UE_M131_st_peters_clothing_and_fruit_stalls"), { 36.43, -498.76, 1.83 }, { 25.0, -510.0, 2.03 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M132_st_peters_muthaji_and_twinkle"), { 36.43, -498.76, 1.83 }, { 38.0, -508.0, 3.08 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M133_landmark_linked_hill_road_frontage"), { 6.95, -409.4, 1.83 }, { -11.9, -396.8, 7.34 }, 90.0f, 705.0f, 12 },
                { TEXT("UE_M134_landmark_manuel_compound_return"), { 2.9, -420.2, 1.82 }, { -21.8, -408.0, 5.25 }, 93.0f, 705.0f, 12 },
                { TEXT("UE_M135_st_peters_playground_and_shop_linkage"), { 19.4, -503.5, 1.81 }, { 43.2, -498.5, 2.75 }, 96.0f, 705.0f, 12 },
                { TEXT("UE_M136_cell_city_hill_road_footpath"), { -5.2, -518.8, 2.02 }, { 5.0, -514.6, 2.46 }, 89.0f, 705.0f, 12 },
                { TEXT("UE_M137_cell_city_st_peters_footpath"), { 9.1, -503.1, 1.85 }, { 6.55, -509.0, 2.45 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M138_st_peters_kg_footpath"), { 85.6, -485.4, 1.78 }, { 92.1, -488.7, 1.62 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M139_st_peters_court_frontage"), { 97.0, -485.0, 1.86 }, { 83.5, -481.9, 1.46 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M140_st_peters_market_frontage"), { 117.7, -482.3, 1.85 }, { 124.8, -474.7, 2.30 }, 94.0f, 705.0f, 12 },
                { TEXT("UE_M141_st_peters_market_hoarding"), { 132.0, -477.8, 1.85 }, { 139.4, -482.6, 1.50 }, 95.0f, 705.0f, 12 },
                { TEXT("UE_M142_st_peters_waroda_approach"), { 136.9, -478.1, 1.85 }, { 149.4, -477.2, 1.74 }, 87.0f, 705.0f, 12 },
                { TEXT("UE_M143_jimmes_kitchen_wall_finish"), { 128.0, -479.15, 1.85 }, { 127.8, -472.70, 2.72 }, 85.0f, 705.0f, 12 },
                { TEXT("UE_M144_st_peters_weathered_shop_walls"), { 138.1, -478.32, 1.85 }, { 138.0, -472.05, 2.95 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M145_chapel_junction_shops"), { 159.0, -471.1, 1.69 }, { 163.6, -466.9, 2.1 }, 78.0f, 705.0f, 12 },
                { TEXT("UE_M146_chapel_tony_stores"), { 163.1, -467.8, 1.68 }, { 159.9, -466.7, 2.06 }, 77.0f, 705.0f, 12 },
                { TEXT("UE_M147_chapel_cross_and_yellow_gallery"), { 169.05, -459.24, 1.65 }, { 173.8, -457.58, 2.44 }, 84.0f, 705.0f, 12 },
                { TEXT("UE_M148_chapel_pink_wall_and_eaves"), { 173.9, -454.2, 1.68 }, { 168.8, -455.9, 2.45 }, 82.0f, 705.0f, 12 },
                { TEXT("UE_M149_chapel_passage_and_electronics"), { 174.90, -450.42, 1.66 }, { 177.70, -451.97, 1.98 }, 77.0f, 705.0f, 12 },
                { TEXT("UE_M150_chapel_red_planter_house"), { 179.25, -444.1, 1.67 }, { 174.9, -443.9, 2.58 }, 82.0f, 705.0f, 12 },
                { TEXT("UE_M151_chapel_tiled_arch"), { 176.158, -448.064, 1.68 }, { 179.433, -446.807, 2.45 }, 81.0f, 705.0f, 12 },
                { TEXT("UE_M152_chapel_chana_and_site_n_sign"), { 177.0, -447.75, 1.68 }, { 179.24, -436.4, 2.04 }, 77.0f, 705.0f, 12 },
                { TEXT("UE_M153_chapel_classic_and_ferns"), { 162.2, -467.9, 1.65 }, { 164.1, -470.75, 2.15 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M154_chapel_chana_timber_and_stair"), { 180.57, -440.07, 1.78 }, { 177.39, -438.10, 1.97 }, 78.0f, 705.0f, 12 },
                { TEXT("UE_M155_waroda_chemist_blue_tarp"), { 148.42, -476.30, 1.84 }, { 144.35, -471.98, 4.62 }, 62.0f, 705.0f, 12 },
                { TEXT("UE_M156_chapel_tony_side_access"), { 162.16, -467.99, 1.72 }, { 158.84, -467.40, 1.60 }, 78.0f, 705.0f, 12 },
                { TEXT("UE_M157_chapel_connected_shop_row"), { 157.90, -474.20, 1.77 }, { 167.15, -467.90, 2.25 }, 81.0f, 705.0f, 12 },
                { TEXT("UE_M158_waroda_crossing_island"), { 151.76, -460.88, 1.72 }, { 156.60, -469.35, 1.57 }, 84.0f, 705.0f, 12 },
                { TEXT("UE_M159_waroda_at_grade_verge"), { 153.45, -469.30, 1.70 }, { 150.45, -457.30, 1.53 }, 81.0f, 705.0f, 12 },
                { TEXT("UE_M160_chapel_safe_classic_alley"), { 160.46, -472.94, 1.71 }, { 162.02, -474.22, 1.49 }, 73.0f, 705.0f, 12 },
                { TEXT("UE_M161_chapel_residential_rears"), { 155.85, -441.70, 19.50 }, { 173.15, -446.10, 3.35 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M162_chapel_shop_footprints"), { 177.30, -477.60, 17.60 }, { 164.50, -470.50, 2.65 }, 67.0f, 705.0f, 12 },
                { TEXT("UE_M163_waroda_travel_band"), { 151.76, -460.88, 1.72 }, { 150.55, -442.20, 1.50 }, 76.0f, 705.0f, 12 },
                { TEXT("UE_M164_scarlett_heritage_facade"), { 186.31, -409.41, 1.73 }, { 183.94, -405.55, 5.20 }, 88.0f, 705.0f, 12 },
                { TEXT("UE_M165_scarlett_heritage_cross_and_wall"), { 189.37, -404.09, 1.71 }, { 186.75, -402.30, 2.13 }, 84.0f, 705.0f, 12 },
                { TEXT("UE_M166_scarlett_heritage_upper_bays"), { 189.36, -407.25, 4.60 }, { 182.91, -406.08, 8.25 }, 77.0f, 705.0f, 12 },
                { TEXT("UE_M167_scarlett_heritage_chapel_context"), { 186.88, -416.20, 1.73 }, { 183.94, -405.85, 3.46 }, 79.0f, 705.0f, 12 },
                { TEXT("UE_M168_chapel_cafe_roof_gap"), { 189.93, -404.0, 1.75 }, { 184.70, -400.97, 6.03 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M169_scarlett_compound_return"), { 188.00, -411.25, 1.70 }, { 184.41, -408.78, 1.68 }, 77.0f, 705.0f, 12 },
                { TEXT("UE_M170_chapel_annie_frontage"), { 175.462, -445.276, 2.25 }, { 179.519, -446.546, 2.88 }, 106.0f, 705.0f, 12 },
                { TEXT("UE_M171_chapel_roof_footprints"), { 171.429, -444.285, 16.0 }, { 180.843, -446.828, 2.65 }, 77.0f, 705.0f, 12 },
                { TEXT("UE_M172_chapel_cafe_bend"), { 190.31, -402.33, 1.71 }, { 191.72, -394.56, 2.12 }, 80.0f, 705.0f, 12 },
                { TEXT("UE_M173_chapel_former_annie_parcel"), { 178.04, -440.72, 1.72 }, { 182.94, -440.43, 3.03 }, 89.0f, 705.0f, 12 },
                { TEXT("UE_M174_ranwar_square_cottage"), { 126.80, -147.26, 1.72 }, { 115.4, -142.9, 3.10 }, 87.0f, 705.0f, 12 },
                { TEXT("UE_M175_kgn_palace_gate"), { 342.84, -218.33, 1.72 }, { 344.80, -211.80, 1.80 }, 75.0f, 705.0f, 12 },
                { TEXT("UE_M176_shah_villa_frontage"), { 147.10, -372.10, 1.72 }, { 151.53, -371.30, 1.72 }, 68.0f, 705.0f, 12 },
                { TEXT("UE_M177_holy_cross_fork_approach"), { 157.15, -474.85, 1.72 }, { 158.45, -469.14, 1.42 }, 82.0f, 705.0f, 12 },
                { TEXT("UE_M178_holy_cross_tiled_footpath"), { 154.66, -465.64, 1.72 }, { 158.95, -468.85, 0.90 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M179_holy_cross_island_plan"), { 157.58, -472.48, 6.80 }, { 158.72, -469.00, 0.39 }, 72.0f, 705.0f, 12 },
                { TEXT("UE_M180_tony_shutter_beam_and_openings"), { 160.83, -469.31, 1.89 }, { 159.02, -467.44, 2.10 }, 91.0f, 705.0f, 12 },
                { TEXT("UE_M181_tony_narrow_chapel_shutter"), { 161.56, -468.16, 1.77 }, { 159.87, -466.62, 1.90 }, 78.0f, 705.0f, 12 },
                { TEXT("UE_M182_meena_balcony_side_return"), { 4.646, -201.869, 1.76 }, { -5.933, -199.426, 24.739 }, 43.0f, 705.0f, 12 },
                { TEXT("UE_M183_chapel_tony_neighbor_corner"), { 163.25, -467.95, 1.72 }, { 160.58, -465.71, 2.05 }, 86.0f, 705.0f, 12 },
                { TEXT("UE_M184_chapel_island_and_waroda_hut"), { 154.0, -470.9, 2.45 }, { 159.10, -466.4, 1.55 }, 71.0f, 705.0f, 12 },
                { TEXT("UE_M185_chapel_island_alignment_plan"), { 156.3, -473.1, 11.8 }, { 159.05, -466.4, 0.45 }, 62.0f, 705.0f, 12 },
                { TEXT("UE_M186_tony_chapel_side_door"), { 163.12, -468.72, 1.61 }, { 161.35, -467.49, 1.23 }, 72.0f, 705.0, 12 },
                { TEXT("UE_M187_tony_counter"), { 159.44, -468.38, 1.95 }, { 160.70, -467.34, 0.99 }, 79.0f, 705.0, 12 },
                { TEXT("UE_M188_tony_chapel_shutter"), { 164.01, -469.16, 1.67 }, { 161.50, -467.62, 1.34 }, 67.0f, 705.0, 12 },
                { TEXT("UE_M189_chapel_classic_road_edge"), { 160.91, -470.35, 2.42 }, { 162.58, -471.97, 0.71 }, 86.0f, 705.0, 12 },
                { TEXT("UE_M190_waroda_banyan"), { 152.45, -461.75, 1.94 }, { 146.00, -456.90, 5.42 }, 85.0f, 705.0, 12 },
                { TEXT("UE_M191_waroda_juice_and_cleaners"), { 151.48, -456.50, 1.76 }, { 156.37, -452.81, 3.36 }, 89.0f, 705.0, 12 },
                { TEXT("UE_M192_waroda_frontage_overview"), { 150.41, -461.21, 2.47 }, { 157.07, -456.53, 2.92 }, 92.0f, 705.0, 12 },
                { TEXT("UE_M193_waroda_joined_shopfronts"), { 152.28, -465.3, 2.8 }, { 159.1, -460.8, 3.25 }, 95.0f, 705.0, 12 },
                { TEXT("UE_M194_waroda_banyan_behind_juice"), { 150.3, -462.0, 5.85 }, { 160.1, -460.85, 4.65 }, 88.0f, 705.0, 12 },
                { TEXT("UE_M195_waroda_cross_curved_footpath"), { 153.35, -472.6, 3.5 }, { 158.8, -467.25, 0.93 }, 91.0f, 705.0, 12 },
                { TEXT("UE_M196_waroda_banyan_roof_coverage"), { 157.6, -471.2, 24.2 }, { 159.0, -466.5, 0.3 }, 66.0f, 705.0, 12 },
                { TEXT("UE_M197_waroda_fronts_at_road_edge"), { 152.28, -465.3, 2.8 }, { 158.3, -460.8, 3.05 }, 95.0f, 705.0, 12 },
                { TEXT("UE_M198_chapel_dentist_and_garden"), { 196.15, -382.56, 3.45 }, { 190.8, -385.8, 1.70 }, 100.0f, 705.0, 12 },
                { TEXT("UE_M199_waroda_care_n_cure_corner"), { 155.10, -476.40, 2.20 }, { 146.0, -466.20, 2.35 }, 100.0f, 705.0, 12 },
                { TEXT("UE_M200_waroda_care_n_cure_and_wall_line"), { 158.166, -475.212, 1.965 }, { 150.986, -468.251, 0.777 }, 77.47f, 705.0f, 12 },
            });

            TArray<FString> ShotTokens;
            ShotList.ParseIntoArray(ShotTokens, TEXT(","), false);
            TSet<FString> RequestedIds;
            for (FString& Token : ShotTokens)
            {
                Token.TrimStartAndEndInline();
                Token.ToUpperInline();
                RequestedIds.Add(MoveTemp(Token));
            }

            TArray<FShowcaseView> SelectedViews;
            for (const FShowcaseView& View : Views)
            {
                const int32 IdEnd = View.Name.Find(TEXT("_"), ESearchCase::CaseSensitive, ESearchDir::FromStart, 3);
                if (RequestedIds.Remove(View.Name.Mid(3, IdEnd - 3)) != 0)
                {
                    SelectedViews.Add(View);
                }
            }
            if (!RequestedIds.IsEmpty() || SelectedViews.IsEmpty())
            {
                Test.AddError(FString::Printf(TEXT("Expected a comma-separated list of showcase shot IDs, got '%s'."), *ShotList));
                Views.Reset();
                return;
            }
            Views = MoveTemp(SelectedViews);
        }

        bool Update() override
        {
            if (Views.IsEmpty()) { return true; }
            UWorld* World = FindActiveRanwarWorld();
            APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
            if (!World || !PC)
            {
                if (FPlatformTime::Seconds() < Deadline) { return false; }
                Test.AddError(TEXT("RanwarV1 world did not start within 60s for CaptureShowcase."));
                return true;
            }
            if (!FApp::CanEverRender())
            {
                Test.AddInfo(TEXT("Skipping CaptureShowcase screenshots under -NullRHI."));
                return true;
            }
            if (!CamActor.IsValid())
            {
                // Explicitly hide gameplay HUD during architectural showcase captures so distant landmark
                // waypoints / St. Peter's prompts never appear over Bandstand or Chapel Road frames!
                if (AHUD* Hud = PC->GetHUD())
                {
                    Hud->bShowHUD = false;
                }
                // Freeze the clock while allowing player-centred lighting to follow each camera cut.
                for (TActorIterator<ARanwarEnvironment> EnvIt(World); EnvIt; ++EnvIt)
                {
                    EnvIt->PauseClock();
                    EnvIt->SetTimeMinutes(630.0);
                    break;
                }
                FActorSpawnParameters SP;
                SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                CamActor = World->SpawnActor<ACameraActor>(SP);
                if (!CamActor.IsValid())
                {
                    Test.AddError(TEXT("Failed to spawn native showcase ACameraActor."));
                    return true;
                }
                PC->SetViewTarget(CamActor.Get());
                bCutCamera = true;
                return false;
            }
            if (CurrentIdx >= Views.Num())
            {
                if (AHUD* Hud = PC->GetHUD()) { Hud->bShowHUD = true; }
                return true;
            }
            const FShowcaseView& V = Views[CurrentIdx];
            const FVector Eye = GameMetresToUnreal(V.EyeXZ_H.X, V.EyeXZ_H.Y, V.EyeXZ_H.Z);
            const FVector Aim = GameMetresToUnreal(V.AimXZ_H.X, V.AimXZ_H.Y, V.AimXZ_H.Z);
            if (bCutCamera)
            {
                // Apply per-view seasonal date & time-of-day (Winter Day, Night 9:30 PM, Monsoon July 15!)
                for (TActorIterator<ARanwarEnvironment> EnvIt(World); EnvIt; ++EnvIt)
                {
                    EnvIt->SetCalendarDate(FDateTime(2026, V.Month, 15));
                    EnvIt->SetTimeMinutes(V.TimeMinutes);
                    break;
                }
                // Guard against accidentally placing any showcase camera inside a vehicle/canopy mesh!
                const bool bCamBlocked = World->OverlapBlockingTestByChannel(
                    Eye, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(18.0f),
                    FCollisionQueryParams(SCENE_QUERY_STAT(RanwarShowcaseClearance), false));
                Test.TestFalse(FString::Printf(TEXT("Showcase camera %s is clear of blocking geometry"), *V.Name), bCamBlocked);
            }
            FRotator Rotation = (Aim - Eye).Rotation();
            Rotation.Roll = V.RollDegrees;
            CamActor->SetActorLocationAndRotation(Eye, Rotation);
            if (UCameraComponent* CC = CamActor->GetCameraComponent())
            {
                CC->SetFieldOfView(V.FovDeg);
                CC->SetAspectRatio(V.AspectRatio);
            }
            if (bCutCamera)
            {
                if (PC->PlayerCameraManager)
                {
                    PC->PlayerCameraManager->SetGameCameraCutThisFrame();
                }
                bCutCamera = false;
            }
            if (WarmupFrames > 0)
            {
                // Recapture SkyLight AFTER ClearSky & SkyAtmosphere have rendered 12 frames in the new
                // time-of-day state so night/moonlight ambient fill on M11/M13/M16 is 100% deterministic!
                if (WarmupFrames == 36)
                {
                    for (TActorIterator<ARanwarEnvironment> EnvIt(World); EnvIt; ++EnvIt)
                    {
                        EnvIt->RecaptureSkyNow();
                        break;
                    }
                }
                --WarmupFrames;
                return false;
            }
            const FString OutPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Showcase"), V.Name + TEXT(".png"));
            if (!bShotRequested)
            {
                FScreenshotRequest::RequestScreenshot(OutPath, false, false);
                bShotRequested = true;
                PostWaitFrames = 12;
                return false;
            }
            if (PostWaitFrames > 0)
            {
                --PostWaitFrames;
                return false;
            }
            const int64 FileBytes = IFileManager::Get().FileSize(*OutPath);
            Test.TestTrue(FString::Printf(TEXT("Native UE screenshot %s written and non-blank (%lld bytes)"), *V.Name, FileBytes),
                FileBytes > 150000);
            ++CurrentIdx;
            bShotRequested = false;
            WarmupFrames = CaptureWarmupFrames;
            bCutCamera = true;
            return false;
        }

    private:
        static constexpr int32 CaptureWarmupFrames = 48;

        struct FShowcaseView
        {
            FString Name;
            FVector EyeXZ_H;
            FVector AimXZ_H;
            float FovDeg;
            double TimeMinutes;
            int32 Month;
            float AspectRatio = 16.0f / 9.0f;
            float RollDegrees = 0.0f;
        };
        FAutomationTestBase& Test;
        double Deadline = 0.0;
        TArray<FShowcaseView> Views;
        TWeakObjectPtr<ACameraActor> CamActor;
        int32 CurrentIdx = 0;
        int32 WarmupFrames = CaptureWarmupFrames;
        int32 PostWaitFrames = 0;
        bool bShotRequested = false;
        bool bCutCamera = true;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarCollisionContainmentTest,
    "AamchiMumbai.Ranwar.CollisionContainment",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarCollisionContainmentTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarCollisionContainment(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarJimmeAccessTest,
    "AamchiMumbai.Ranwar.JimmeAccess",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarJimmeAccessTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckJimmeAccess(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarExteriorSolidsTest,
    "AamchiMumbai.Ranwar.ExteriorSolids",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarExteriorSolidsTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckExteriorSolids(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarScarlettAccessTest,
    "AamchiMumbai.Ranwar.ScarlettHeritageAccess",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarScarlettAccessTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckScarlettAccess(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarKgnPalaceGateTest,
    "AamchiMumbai.Ranwar.KgnPalaceGate",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarKgnPalaceGateTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckKgnPalaceGate(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarAnniePassageTest,
    "AamchiMumbai.Ranwar.AnniePassage",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarAnniePassageTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FWalkAnniePassage(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarStreetFixtureCollisionTest,
    "AamchiMumbai.Ranwar.StreetFixtureCollision",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarStreetFixtureCollisionTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckStreetFixtures(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FRanwarCaptureShowcaseTest,
    "AamchiMumbai.Ranwar.CaptureShowcase",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarCaptureShowcaseTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCaptureRanwarShowcase(*this));
    return true;
}

#endif

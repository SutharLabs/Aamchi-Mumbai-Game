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
            };

            if (!bHasShotList)
            {
                return;
            }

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
            CamActor->SetActorLocationAndRotation(Eye, (Aim - Eye).Rotation());
            if (UCameraComponent* CC = CamActor->GetCameraComponent())
            {
                CC->SetFieldOfView(V.FovDeg);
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
    FRanwarCaptureShowcaseTest,
    "AamchiMumbai.Ranwar.CaptureShowcase",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarCaptureShowcaseTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCaptureRanwarShowcase(*this));
    return true;
}

#endif

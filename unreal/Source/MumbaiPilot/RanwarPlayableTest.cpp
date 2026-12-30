#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Algo/AllOf.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "Engine/Light.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformTime.h"
#include "Input/Reply.h"
#include "InputKeyEventArgs.h"
#include "ImageUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "MumbaiMapData.h"
#include "ProceduralMeshComponent.h"
#include "RanwarAtm.h"
#include "RanwarBankEntrance.h"
#include "RanwarBus.h"
#include "RanwarGame.h"
#include "RanwarEnvironment.h"
#include "RanwarAstronomy.h"
#include "RanwarTrafficSignal.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "RanwarFareMeterDisplay.h"
#include "RanwarMap.h"
#include "RanwarParcelContact.h"
#include "RanwarPlayerController.h"
#include "RanwarRoute.h"
#include "RanwarStrideAnimation.h"
#include "RanwarTraffic.h"
#include "RanwarVehicle.h"
#include "RanwarVehicleHeadlamps.h"
#include "RanwarVehicleWipers.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TextureResource.h"
#include "UnrealClient.h"
#include "UObject/Package.h"

namespace
{
    const FName RanwarV1Map(TEXT("/Game/Ranwar/RanwarV1"));
    const FName RanwarLegacyMap(TEXT("/Game/Ranwar/RanwarStreet"));

    UWorld* GetRanwarGameWorld()
    {
        const bool bRequireV1 = FParse::Param(FCommandLine::Get(), TEXT("RanwarV1Smoke"));
        if (GEngine)
        {
            for (const FWorldContext& Context : GEngine->GetWorldContexts())
            {
                UWorld* World = Context.World();
                if (Context.WorldType == EWorldType::Game && World && World->HasBegunPlay())
                {
                    const FName Map = World->GetOutermost()->GetFName();
                    if (Map == RanwarV1Map || (!bRequireV1 && Map == RanwarLegacyMap))
                    {
                        return World;
                    }
                }
            }
        }
        return nullptr;
    }

    ARanwarBus* FindSingleDeckCoach(UWorld& World)
    {
        for (TActorIterator<ARanwarBus> Bus(&World); Bus; ++Bus)
        {
            if (!Bus->IsDoubleDecker())
            {
                return *Bus;
            }
        }
        return nullptr;
    }

    bool PlaceWalkerOnClearGround(UWorld& World, ARanwarCharacter& Walker, const FVector& Position)
    {
        const UCapsuleComponent* Capsule = Walker.GetCapsuleComponent();
        const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
        const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), HalfHeight);
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarPlayablePlacement), true, &Walker);
        const FCollisionObjectQueryParams StaticSurfaces(ECC_WorldStatic);
        FHitResult Ground;
        if (!World.LineTraceSingleByObjectType(Ground, Position + FVector(0.0, 0.0, 90.0),
            Position - FVector(0.0, 0.0, 180.0), StaticSurfaces, Query) || Ground.ImpactNormal.Z < 0.7)
        {
            return false;
        }
        const FVector Stand = Ground.ImpactPoint + FVector(0.0, 0.0, HalfHeight + 5.0);
        const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
        if (World.OverlapBlockingTestByChannel(Stand, FQuat::Identity, Capsule->GetCollisionObjectType(), Shape, Query, Responses))
        {
            return false;
        }
        Walker.SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
        return true;
    }

    class FCheckLicensedRoadside : public IAutomationLatentCommand
    {
    public:
        explicit FCheckLicensedRoadside(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!Walker)
            {
                if (FPlatformTime::Seconds() - Started < 90.0)
                {
                    return false;
                }
                Test.AddError(TEXT("The Ranwar player did not spawn."));
                return true;
            }
            ARanwarRoute* Route = nullptr;
            for (TActorIterator<ARanwarRoute> It(World); It; ++It)
            {
                Route = *It;
                break;
            }
            if (!Test.TestNotNull(TEXT("Ranwar route"), Route))
            {
                return true;
            }
            const URanwarLicensedFleet* Fleet = LoadObject<URanwarLicensedFleet>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/Licensed/VehicleFleet.VehicleFleet"));
            if (!Test.TestNotNull(TEXT("Cooked roadside catalog"), Fleet))
            {
                return true;
            }

            const URanwarVehicleVisualProfile* Electric = LoadObject<URanwarVehicleVisualProfile>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/Licensed/best_electric_ac_bus/Profile.Profile"));
            if (Test.TestNotNull(TEXT("K7 electric bus profile is cooked"), Electric)
                && Test.TestNotNull(TEXT("K7 electric bus body is cooked"), Electric->Body.Get()))
            {
                const FBox BodyBounds = Electric->Body->GetBoundingBox();
                Test.TestTrue(TEXT("K7 body imports at approximately 8.9 m long and 2.93 m tall"),
                    FMath::IsNearlyEqual(BodyBounds.GetSize().X, 892.3, 4.0) && FMath::IsNearlyEqual(BodyBounds.Max.Z, 293.0, 4.0));
                if (Test.TestEqual(TEXT("Independent K7 wheel pivots"), Electric->RoadWheelPivots.Num(), 4))
                {
                    Test.TestTrue(TEXT("The cooked K7 steering and visual axles share the 4.4 m wheelbase"),
                        Electric->SteeredWheelCount == 2 && FMath::IsNearlyEqual(Electric->WheelbaseCm, 440.0, 0.1)
                        && FMath::IsNearlyEqual(Electric->RoadWheelPivots[0].X - Electric->RoadWheelPivots[2].X, 440.0, 0.1));
                }
                bool bParkedElectric = false;
                for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
                {
                    const UStaticMeshComponent* NativeBody = It->GetVehicleMesh();
                    if (NativeBody && NativeBody->GetStaticMesh() == Electric->Body.Get())
                    {
                        bParkedElectric = true;
                        break;
                    }
                }
                Test.TestTrue(TEXT("The K7 body is displayed by a placed Ranwar vehicle"), bParkedElectric);
            }

            TArray<TWeakObjectPtr<ARanwarVehicle>> Bays;
            for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
            {
                if (Route->CanCycleParkedVehicle(**It))
                {
                    Bays.Add(*It);
                }
            }
            Test.TestEqual(TEXT("Compatible roadside bays"), Bays.Num(), 3);
            const FTransform Before = Walker->GetActorTransform();
            TSet<FString> Available;
            for (const TWeakObjectPtr<ARanwarVehicle>& Starting : Bays)
            {
                ARanwarVehicle* Vehicle = Starting.Get();
                if (!Vehicle)
                {
                    continue;
                }
                const FVector Bay = Vehicle->GetActorLocation();
                const FString Original = Vehicle->GetVehicleName().ToString();
                for (int32 Choice = 0; Choice <= Fleet->Profiles.Num(); ++Choice)
                {
                    if (!SelectNext(*World, *Route, *Walker, Vehicle))
                    {
                        Test.AddError(FString::Printf(TEXT("Failed to cycle roadside bay for %s at %s, choice %d."),
                            *Original, *Bay.ToCompactString(), Choice + 1));
                        break;
                    }
                    Vehicle = nullptr;
                    for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
                    {
                        if (FVector::DistSquared2D(It->GetActorLocation(), Bay) < FMath::Square(110.0)
                            && Route->CanCycleParkedVehicle(**It))
                        {
                            Vehicle = *It;
                            break;
                        }
                    }
                    if (!Test.TestNotNull(TEXT("Replacement in the same parking bay"), Vehicle))
                    {
                        break;
                    }
                    const FString Label = Vehicle->GetVehicleName().ToString();
                    if (Label == Original)
                    {
                        break;
                    }
                    Test.TestNotNull(TEXT("Replacement has imported body geometry"), Vehicle->GetVehicleMesh());
                    Available.Add(Label);
                }
            }
            for (const FString& Label : Available)
            {
                Test.AddInfo(FString::Printf(TEXT("Selectable roadside vehicle: %s"), *Label));
            }
            Walker->SetActorTransform(Before, false, nullptr, ETeleportType::TeleportPhysics);
            Test.TestEqual(TEXT("All licensed models accessible in Ranwar"), Available.Num(), Fleet->Profiles.Num());
            return true;
        }

    private:
        static bool SelectNext(UWorld& World, ARanwarRoute& Route, ARanwarCharacter& Walker, ARanwarVehicle* Vehicle)
        {
            const FVector Center = Vehicle->GetActorLocation();
            const FVector Right = Vehicle->GetActorRightVector();
            const FVector Forward = Vehicle->GetActorForwardVector();
            const FVector Positions[] = { Center + Right * 142.0, Center - Right * 142.0,
                Center + Right * 172.0, Center - Right * 172.0,
                Center + Forward * 280.0, Center - Forward * 280.0 };
            for (const FVector& Position : Positions)
            {
                if (!PlaceWalkerOnClearGround(World, Walker, Position))
                {
                    continue;
                }
                Walker.GetCharacterMovement()->SetMovementMode(MOVE_Walking);
                if (Route.CycleParkedVehicle(Walker, *Vehicle))
                {
                    return true;
                }
            }
            return false;
        }

        FAutomationTestBase& Test;
        const double Started = FPlatformTime::Seconds();
    };

    bool InteractNear(UWorld& World, ARanwarRoute& Route, ARanwarCharacter& Walker, const FVector& Point)
    {
        const FVector Offsets[] = {
            FVector::ZeroVector,
            FVector(92.0, 0.0, 0.0), FVector(-92.0, 0.0, 0.0),
            FVector(0.0, 92.0, 0.0), FVector(0.0, -92.0, 0.0),
            FVector(112.0, 112.0, 0.0), FVector(112.0, -112.0, 0.0),
            FVector(-112.0, 112.0, 0.0), FVector(-112.0, -112.0, 0.0),
        };
        for (const FVector& Offset : Offsets)
        {
            if (PlaceWalkerOnClearGround(World, Walker, Point + Offset) && !Route.GetPrompt(Walker).IsEmpty()
                && Route.Interact(Walker))
            {
                return true;
            }
        }
        return false;
    }

    void CheckLedgerRun(FAutomationTestBase& Test, UWorld& World, ARanwarRoute& Route, ARanwarCharacter& Walker,
        const FVector& GuideStop)
    {
        FVector Pickup;
        if (!Test.TestTrue(TEXT("The imported Hill Road Tea Room is the next story destination"),
            Route.GetWaypoint(Pickup) && Route.GetObjective(Walker.GetActorLocation()).ToString().Contains(TEXT("Hill Road Tea Room"))))
        {
            return;
        }
        Test.TestFalse(TEXT("The ledger cannot be collected remotely"), Route.Interact(Walker));
        if (!Test.TestTrue(TEXT("Asha accepts an on-foot interaction inside the tea room"), InteractNear(World, Route, Walker, Pickup)))
        {
            return;
        }
        Test.TestEqual(TEXT("Asha captions the ledger copy pickup"), Route.GetDialogueSpeaker().ToString(), FString(TEXT("Asha")));
        Test.TestEqual(TEXT("The pickup alone pays no ledger reward"), Route.GetCash(), 650);
        FVector Handoff;
        if (!Test.TestTrue(TEXT("The route now points to the Chapel Corner Grocer"),
            Route.GetWaypoint(Handoff) && !Pickup.Equals(Handoff)
            && Route.GetObjective(Walker.GetActorLocation()).ToString().Contains(TEXT("Chapel Corner Grocer"))))
        {
            return;
        }

        Route.SelectProfile(3);
        Test.TestFalse(TEXT("Another profile does not inherit the first profile's ledger checkpoint"), Route.HasSavedProgress());
        Route.SelectProfile(1);
        FVector Restored;
        Test.TestTrue(TEXT("The active ledger objective survives checkpoint reload"), Route.GetWaypoint(Restored) && Handoff.Equals(Restored));
        Test.TestTrue(TEXT("The active ledger job can be abandoned"), Route.CanAbandonJob() && Route.AbandonJob());
        Test.TestTrue(TEXT("Abandonment restores Asha and preserves already paid jobs"),
            Route.GetWaypoint(Restored) && Pickup.Equals(Restored) && Route.GetCash() == 650);
        if (!Test.TestTrue(TEXT("The ledger can be collected again after abandonment"), InteractNear(World, Route, Walker, Pickup))
            || !Test.TestTrue(TEXT("The grocer accepts the copy inside the second shop"),
                Route.GetWaypoint(Restored) && Restored.Equals(Handoff) && InteractNear(World, Route, Walker, Handoff)))
        {
            return;
        }
        Test.TestEqual(TEXT("The grocer captions the ledger handoff"), Route.GetDialogueSpeaker().ToString(), FString(TEXT("Grocer")));
        Test.TestEqual(TEXT("The independent ledger payment adds INR 400"), Route.GetCash(), 1050);
        Test.TestFalse(TEXT("The ledger handoff cannot be repeated for money"), Route.Interact(Walker));
        Test.TestFalse(TEXT("Completing the ledger clears the active story waypoint"), Route.GetWaypoint(Restored));

        const URanwarProgress* Saved = Cast<URanwarProgress>(UGameplayStatics::LoadGameFromSlot(TEXT("RanwarProgress1"), 0));
        Test.TestTrue(TEXT("The migrated checkpoint stores the original delivery plus the ledger receipt"),
            Saved && Saved->Version == 4 && Saved->Stage == ERanwarJobStage::Complete
            && Saved->DabbaDeliveries == 1 && Saved->LedgerStage == ERanwarLedgerStage::Complete);
        if (FParse::Param(FCommandLine::Get(), TEXT("RanwarCaptureLedger")))
        {
            FScreenshotRequest::RequestScreenshot(true);
            return;
        }
        Route.SelectProfile(3);
        Route.SelectProfile(1);
        Test.TestEqual(TEXT("The ledger reward survives checkpoint reload"), Route.GetCash(), 1050);
        if (!Test.TestTrue(TEXT("Anjali still offers the repeatable dabba route after the ledger"),
            InteractNear(World, Route, Walker, GuideStop)))
        {
            return;
        }
        for (const TCHAR* Action : {TEXT("Pick up the second dabba from Hill Road"), TEXT("Hand the second dabba to Nandini")})
        {
            FVector Waypoint;
            if (!Test.TestTrue(Action, Route.GetWaypoint(Waypoint) && InteractNear(World, Route, Walker, Waypoint)))
            {
                return;
            }
        }
        Test.TestEqual(TEXT("The alternating repeatable still adds INR 150"), Route.GetCash(), 1200);
        Test.TestEqual(TEXT("Nandini captions the alternate dabba handoff"), Route.GetDialogueSpeaker().ToString(), FString(TEXT("Nandini")));
    }

    const ARanwarParcelContact* ParcelContactNear(UWorld& World, const FVector& Point)
    {
        for (TActorIterator<ARanwarParcelContact> It(&World); It; ++It)
        {
            if (FVector::DistSquared2D(It->GetActorLocation(), Point) < FMath::Square(130.0))
            {
                return *It;
            }
        }
        return nullptr;
    }

    void CheckParcelContact(FAutomationTestBase& Test, UWorld& World, const ARanwarCharacter& Walker,
        const ARanwarParcelContact* Contact, const TCHAR* MeshName, const TCHAR* Fallback)
    {
        if (!Test.TestNotNull(TEXT("The exchange has a real actor beside the access lane"), Contact))
        {
            return;
        }
        const UStaticMeshComponent* Visual = Contact->FindComponentByClass<UStaticMeshComponent>();
        const UStaticMesh* Mesh = Visual ? Visual->GetStaticMesh() : nullptr;
        const AActor* MetaHuman = Contact->GetMetaHumanVisual();
        Test.TestTrue(TEXT("The contact has a deliberate standing appearance"),
            (IsValid(MetaHuman) && MetaHuman->GetAttachParentActor() == Contact && !MetaHuman->IsHidden())
            || (Mesh && (Mesh->GetFName() == FName(MeshName) || Mesh->GetFName() == FName(Fallback))));
        const UCapsuleComponent* Body = Contact->FindComponentByClass<UCapsuleComponent>();
        Test.TestTrue(FString::Printf(TEXT("%s blocks walkers and vehicle sweeps"), MeshName),
            Body && Body->GetCollisionEnabled() == ECollisionEnabled::QueryOnly
            && Body->GetCollisionObjectType() == ECC_Pawn
            && Body->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block
            && Body->GetCollisionResponseToChannel(ECC_WorldDynamic) == ECR_Block);
        const FVector Feet = Contact->GetActorLocation();
        FHitResult Floor;
        const FCollisionObjectQueryParams Surfaces(ECC_WorldStatic);
        const FCollisionQueryParams Collision(SCENE_QUERY_STAT(RanwarParcelContactGrounding), true, Contact);
        Test.TestTrue(TEXT("The contact is grounded on the imported street collider"),
            World.LineTraceSingleByObjectType(Floor, Feet + FVector(0.0, 0.0, 30.0),
                Feet - FVector(0.0, 0.0, 30.0), Surfaces, Collision)
            && Floor.ImpactNormal.Z > 0.70 && FMath::Abs(Floor.ImpactPoint.Z - Feet.Z) < 2.0);
        Test.TestTrue(TEXT("The contact turns to face Omkar at a successful exchange"),
            FVector::DotProduct(Contact->GetActorForwardVector(), (Walker.GetActorLocation() - Feet).GetSafeNormal2D()) > 0.97);
    }

    bool CheckParcelRun(FAutomationTestBase& Test, UWorld& World, ARanwarRoute& Route, ARanwarCharacter& Walker, FVector& GuideStop)
    {
        if (!Test.TestTrue(TEXT("Anjali's arrival waypoint is available"), Route.GetWaypoint(GuideStop)))
        {
            return false;
        }
        const ERanwarJobStage Stages[] = {
            ERanwarJobStage::Offer, ERanwarJobStage::Pickup, ERanwarJobStage::Dropoff, ERanwarJobStage::Complete,
        };
        const TCHAR* Actions[] = {
            TEXT("Talk to Anjali"), TEXT("Accept the parcel run"), TEXT("Pick up the parcel"), TEXT("Deliver the parcel"),
        };
        constexpr int32 StageCount = UE_ARRAY_COUNT(Stages);
        static_assert(UE_ARRAY_COUNT(Actions) == StageCount);
        for (int32 Index = 0; Index < StageCount; ++Index)
        {
            FVector Waypoint;
            if (!Test.TestTrue(Actions[Index], Route.GetWaypoint(Waypoint)))
            {
                return false;
            }
            const bool bPickup = Stages[Index] == ERanwarJobStage::Dropoff;
            const bool bHandoff = Stages[Index] == ERanwarJobStage::Complete;
            const bool bContactExchange = bPickup || bHandoff;
            Test.TestEqual(TEXT("The named parcel contact uses a ground-only mission waypoint"), Route.UsesParcelGroundHint(), bContactExchange);
            const ARanwarParcelContact* Contact = bContactExchange ? ParcelContactNear(World, Waypoint) : nullptr;
            if (!Test.TestTrue(FString::Printf(TEXT("%s from a clear location at the authored waypoint"), Actions[Index]),
                InteractNear(World, Route, Walker, Waypoint)))
            {
                return false;
            }
            const int32 Revision = Index + 1;
            if (Stages[Index] == ERanwarJobStage::Offer || bContactExchange)
            {
                const FString ExpectedSpeaker = bPickup ? TEXT("Ravi") : bHandoff ? TEXT("Kavita") : TEXT("Anjali");
                Test.TestEqual(TEXT("The packaged route loads the expected dialogue speaker"), Route.GetDialogueSpeaker().ToString(), ExpectedSpeaker);
                Test.TestFalse(TEXT("The packaged route loads the speaker's subtitle"), Route.GetDialogueText().IsEmpty());
            }
            if (bContactExchange)
            {
                CheckParcelContact(Test, World, Walker, Contact, bPickup ? TEXT("Ravi") : TEXT("Kavita"), bPickup ? TEXT("Iqbal") : TEXT("Leena"));
            }
            if (bHandoff && Contact && FParse::Param(FCommandLine::Get(), TEXT("RanwarCaptureParcel")))
            {
                const FVector Across = (Waypoint - Contact->GetActorLocation()).GetSafeNormal2D();
                const FVector Along(-Across.Y, Across.X, 0.0);
                PlaceWalkerOnClearGround(World, Walker, Waypoint + Along * 88.0);
                FRotator View = (Contact->GetActorLocation() - Walker.GetActorLocation()).Rotation();
                View.Pitch = -8.0;
                View.Yaw += 17.0;
                Walker.GetController()->SetControlRotation(View);
                FScreenshotRequest::RequestScreenshot(true);
            }
            const FString Slot = FString::Printf(TEXT("RanwarProgress%d"), Revision % 2);
            const URanwarProgress* Saved = Cast<URanwarProgress>(UGameplayStatics::LoadGameFromSlot(Slot, 0));
            if (!Test.TestTrue(TEXT("Parcel checkpoint saves the next stage in the isolated user directory"),
                Saved && Saved->Revision == Revision && Saved->Stage == Stages[Index]))
            {
                return false;
            }
        }
        Test.TestEqual(TEXT("Completing the parcel run pays INR 500"), Route.GetCash(), 500);
        Test.TestFalse(TEXT("Re-interacting after delivery cannot complete the run again"), Route.Interact(Walker));
        Test.TestEqual(TEXT("Repeated interaction leaves the payout at INR 500"), Route.GetCash(), 500);
        return true;
    }

    void CheckDabbaAndLedger(FAutomationTestBase& Test, UWorld& World, ARanwarRoute& Route, ARanwarCharacter& Walker,
        const FVector& GuideStop)
    {
        if (!Test.TestTrue(TEXT("Anjali offers the optional dabba job"), InteractNear(World, Route, Walker, GuideStop)))
        {
            return;
        }
        Test.TestEqual(TEXT("The optional job starts with a caption from Anjali"), Route.GetDialogueSpeaker().ToString(), FString(TEXT("Anjali")));
        for (const TCHAR* Action : {TEXT("Pick up the dabba"), TEXT("Hand off the dabba")})
        {
            FVector Waypoint;
            if (!Test.TestTrue(Action, Route.GetWaypoint(Waypoint) && InteractNear(World, Route, Walker, Waypoint)))
            {
                return;
            }
        }
        Test.TestEqual(TEXT("The dabba delivery adds INR 150"), Route.GetCash(), 650);
        Test.TestEqual(TEXT("Prakash captions the first delivery"), Route.GetDialogueSpeaker().ToString(), FString(TEXT("Prakash")));
        FVector RemainingGoal;
        Test.TestTrue(TEXT("Completing the dabba clears its own waypoint"),
            !Route.GetWaypoint(RemainingGoal) || Route.GetObjective(Walker.GetActorLocation()).ToString().Contains(TEXT("Asha")));
        if (FParse::Param(FCommandLine::Get(), TEXT("RanwarLedgerSmoke")))
        {
            CheckLedgerRun(Test, World, Route, Walker, GuideStop);
        }
    }

    void CheckSeparateProfile(FAutomationTestBase& Test, UWorld& World, ARanwarRoute& Route, ARanwarCharacter& Walker)
    {
        if (UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProfile2Progress0"), 0)
            || UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProfile2Progress1"), 0))
        {
            Test.AddError(TEXT("The profile smoke check requires an empty second profile in the isolated user directory."));
            return;
        }
        const int32 DefaultCash = Route.GetCash();
        Route.SelectProfile(2);
        Test.TestFalse(TEXT("A new second profile does not inherit the first profile's Continue action"), Route.HasSavedProgress());
        Test.TestEqual(TEXT("A new second profile has its own cash"), Route.GetCash(), 0);
        FVector Waypoint;
        if (Test.TestTrue(TEXT("The second profile can reach Anjali"),
                Route.GetWaypoint(Waypoint) && InteractNear(World, Route, Walker, Waypoint))
            && Test.TestTrue(TEXT("The second profile can accept the parcel run"),
                Route.GetWaypoint(Waypoint) && InteractNear(World, Route, Walker, Waypoint)))
        {
            Test.TestTrue(TEXT("An active delivery can be abandoned"), Route.CanAbandonJob() && Route.AbandonJob());
            Test.TestFalse(TEXT("Abandonment removes the active delivery"), Route.CanAbandonJob());
            const URanwarProgress* Saved = Cast<URanwarProgress>(UGameplayStatics::LoadGameFromSlot(TEXT("RanwarProfile2Progress1"), 0));
            Test.TestTrue(TEXT("Abandonment commits the offer checkpoint to the second profile"),
                Saved && Saved->Revision == 3 && Saved->Stage == ERanwarJobStage::Offer);
            Test.TestTrue(TEXT("Confirmed New Game writes a fresh checkpoint"), Route.ResetProgress());
            Test.TestFalse(TEXT("The current profile has no Continue after a new game"), Route.HasSavedProgress());
            Route.SelectProfile(1);
            Route.SelectProfile(2);
            Test.TestFalse(TEXT("Returning to the second profile retains the reset across reload"),
                Route.HasSavedProgress() || Route.CanAbandonJob());
        }
        Route.SelectProfile(1);
        Test.TestEqual(TEXT("Default-profile legacy slots still hold completed payouts"), Route.GetCash(), DefaultCash);
    }

    FName ParkedVehicleMeshKey(const UStaticMesh& Mesh)
    {
        // The articulated stock WagonR uses the same cabin contact points as the legacy hatchback.
        if (Mesh.GetOutermost()->GetName().StartsWith(TEXT("/Game/Ranwar/Vehicles/Licensed/wagonr_taxi/")))
        {
            return FName(TEXT("Hatchback"));
        }
        return Mesh.GetFName();
    }

    void CheckSeatedContacts(FAutomationTestBase& Test, ARanwarVehicle& Vehicle, FName Mesh,
        const USkeletalMeshComponent& AvatarBody, bool bMetaHuman)
    {
        struct FContactFixture
        {
            FName Mesh;
            FVector RightGrip;
            FVector RightGripInward;
            double GripRadius;
            FVector RightFootContact;
            double CenterY;
            bool bMovingFork = false;
            bool bFootBallSupport = false;
        };
        static const FContactFixture Fixtures[] = {
            { TEXT("Hatchback"), FVector(50.05, 13.2, 120.17), FVector(0.283, -0.442, 0.852), 1.8,
                FVector(47.5, 8.5, 65.0), 35.0 },
            { TEXT("Rickshaw"), FVector(57.5, 21.5, 86.7), FVector(0.0, -1.0, 0.0), 2.4,
                FVector(34.0, 10.5, 55.5), 0.0 },
            { TEXT("Motorcycle"), FVector(51.1, 30.95, 101.4), FVector(0.0, -1.0, 0.0), 1.8,
                FVector(-13.5, 23.0, 37.5), 0.0 },
            { TEXT("Scooter"), FVector(33.1, 30.85, 105.8), FVector(0.0, -1.0, 0.0), 1.8,
                FVector(26.7, 14.1, 36.4), 0.0 },
            { TEXT("MotorcycleVinishBody"), FVector(29.55, 32.5, 106.91), FVector(0.40, -1.0, 0.025), 1.8,
                FVector(-27.0, 21.0, 39.5), 0.0, true },
            { TEXT("ScooterVinishBody"), FVector(20.88, 28.8, 97.55), FVector(0.31, -1.0, 0.01), 1.8,
                FVector(-4.0, 14.8, 41.6), 0.0, true },
            // The Activa targets the ball of each shoe over the measured floor mat.
            { TEXT("Activa6GBody"), FVector(15.25, 27.85, 106.15), FVector(0.456050, -0.889671, 0.022429), 1.7,
                FVector(17.5, 12.1, 28.7), 0.0, true, true }
        };
        const FContactFixture* Fixture = nullptr;
        for (const FContactFixture& Candidate : Fixtures)
        {
            if (Candidate.Mesh == Mesh)
            {
                Fixture = &Candidate;
                break;
            }
        }
        const USkinnedMeshComponent* Rider = bMetaHuman
            ? static_cast<const USkinnedMeshComponent*>(&AvatarBody) : Vehicle.FindComponentByClass<UPoseableMeshComponent>();
        if (!Test.TestNotNull(TEXT("The parked mesh has a measured cockpit"), Fixture)
            || !Test.TestNotNull(TEXT("The occupied vehicle has an evaluated rider"), Rider))
        {
            return;
        }
        const auto* Fork = Cast<UStaticMeshComponent>(Vehicle.GetDefaultSubobjectByName(TEXT("VisualFork")));
        if (Fixture->bMovingFork && !Test.TestNotNull(TEXT("The detailed bike has its steering fork"), Fork))
        {
            return;
        }
        const auto CheckPose = [&](const TCHAR* Position)
        {
            const FTransform& Chassis = Vehicle.GetVehicleMesh()->GetComponentTransform();
            const FTransform& GripTransform = Fixture->bMovingFork ? Fork->GetComponentTransform() : Chassis;
            const FVector GripPivot = Fixture->bMovingFork ? Fork->GetRelativeLocation() : FVector::ZeroVector;
            const TArray<FTransform>& Pose = Rider->GetComponentSpaceTransforms();
            const FTransform& RiderTransform = Rider->GetComponentTransform();
            const auto ReadBone = [&](FName Bone, FVector& Point)
            {
                const int32 Index = Rider->GetBoneIndex(Bone);
                if (!Test.TestTrue(FString::Printf(TEXT("Seated driver evaluates %s"), *Bone.ToString()), Pose.IsValidIndex(Index)))
                {
                    return false;
                }
                Point = RiderTransform.TransformPosition(Pose[Index].GetLocation());
                return true;
            };
            for (int32 Side : {-1, 1})
            {
                const bool bRight = Side > 0;
                const FString Label = FString::Printf(TEXT("%s %s %s"), *Mesh.ToString(), Position,
                    bRight ? TEXT("right") : TEXT("left"));
                FVector LocalGrip = Fixture->RightGrip;
                LocalGrip.Y = Fixture->CenterY + Side * LocalGrip.Y;
                const FVector Grip = GripTransform.TransformPosition(LocalGrip - GripPivot);
                FVector LocalFootContact = Fixture->RightFootContact;
                LocalFootContact.Y = Fixture->CenterY + Side * LocalFootContact.Y;
                FName FootBone(bMetaHuman ? (bRight ? TEXT("foot_r") : TEXT("foot_l"))
                                          : (bRight ? TEXT("RightFoot") : TEXT("LeftFoot")));
                if (Fixture->bFootBallSupport)
                {
                    // The toe joint is inside the shoe, 2.2 cm above the sole contact.
                    LocalFootContact.Z += 2.2;
                    FootBone = FName(bMetaHuman ? (bRight ? TEXT("ball_r") : TEXT("ball_l"))
                                               : (bRight ? TEXT("RightToes") : TEXT("LeftToes")));
                }
                else if (bMetaHuman)
                {
                    LocalFootContact.Z += 1.4;
                }
                FVector Contact;
                if (ReadBone(FootBone, Contact))
                {
                    const double Error = FVector::Distance(Contact, Chassis.TransformPosition(LocalFootContact));
                    const TCHAR* ContactName = Fixture->bFootBallSupport ? TEXT("shoe ball") : TEXT("ankle");
                    Test.TestTrue(FString::Printf(TEXT("%s %s stays at its support (%.2f cm)"), *Label, ContactName, Error),
                        Error <= 6.0);
                }

                FVector Wrist;
                const FName WristBone(bMetaHuman ? (bRight ? TEXT("hand_r") : TEXT("hand_l"))
                                                 : (bRight ? TEXT("RightHand") : TEXT("LeftHand")));
                if (!ReadBone(WristBone, Wrist))
                {
                    continue;
                }
                if (!bMetaHuman)
                {
                    const FVector Offset = GripTransform.TransformVectorNoScale(FVector(4.0, 0.0, -0.6));
                    const double Error = FVector::Distance(Wrist, Grip - Offset);
                    Test.TestTrue(FString::Printf(TEXT("%s legacy wrist stays by the grip (%.2f cm)"), *Label, Error), Error <= 10.0);
                    continue;
                }

                FVector Knuckle, Thumb, Fingertip, Index, Pinky;
                if (!ReadBone(bRight ? TEXT("middle_01_r") : TEXT("middle_01_l"), Knuckle)
                    || !ReadBone(bRight ? TEXT("middle_03_r") : TEXT("middle_03_l"), Fingertip)
                    || !ReadBone(bRight ? TEXT("thumb_03_r") : TEXT("thumb_03_l"), Thumb)
                    || !ReadBone(bRight ? TEXT("index_01_r") : TEXT("index_01_l"), Index)
                    || !ReadBone(bRight ? TEXT("pinky_01_r") : TEXT("pinky_01_l"), Pinky))
                {
                    continue;
                }

                FVector LocalAxis = Fixture->RightGripInward;
                LocalAxis.Y *= Side;
                const FVector Axis = GripTransform.TransformVectorNoScale(LocalAxis).GetSafeNormal();
                const FVector Forward = FVector::VectorPlaneProject(
                    GripTransform.TransformVectorNoScale(FVector::ForwardVector), Axis).GetSafeNormal();
                const FVector Down = Side * FVector::CrossProduct(Forward, Axis);
                const FVector Palm = FMath::Lerp(Wrist, Knuckle, 0.75);
                const FVector Desired = Grip - Down * (Fixture->GripRadius + 1.3 * RiderTransform.GetScale3D().X);
                const double Error = FVector::Distance(Palm, Desired);
                Test.TestTrue(FString::Printf(TEXT("%s palm locks onto the grip (%.2f cm)"), *Label, Error), Error <= 1.5);
                Test.TestTrue(Label + TEXT(" knuckles follow the grip axis"),
                    FVector::DotProduct((Index - Pinky).GetSafeNormal(), Axis) >= 0.90);
                const FVector FingerOffset = Fingertip - Grip;
                Test.TestTrue(Label + TEXT(" fingers wrap under the grip with the thumb opposed"),
                    FVector::DotProduct(FingerOffset, Down) > 0.7
                    && FVector::DotProduct(Thumb - Grip, Down) > 0.7
                    && FVector::VectorPlaneProject(FingerOffset, Axis).Size() <= Fixture->GripRadius + 2.2);
            }
        };
        CheckPose(TEXT("centered"));
        if (Fixture->bMovingFork)
        {
            const FInputAxisBinding* Steering = Vehicle.InputComponent
                ? Vehicle.InputComponent->AxisBindings.FindByPredicate([](const FInputAxisBinding& Binding)
                    { return Binding.AxisName == TEXT("MoveRight"); })
                : nullptr;
            if (!Test.TestNotNull(TEXT("The detailed bike has its normal steering input"), Steering))
            {
                return;
            }
            const auto Steer = [&](float Axis)
            {
                Steering->AxisDelegate.Execute(Axis);
                const bool bActiva = Mesh == TEXT("Activa6GBody");
                // The Activa needs five capped ticks to sweep from one lock to the other.
                for (int32 Step = 0; Step < (bActiva ? 5 : 1); ++Step)
                {
                    static_cast<AActor&>(Vehicle).Tick(bActiva ? 0.10f : 0.24f);
                }
            };
            const FQuat Center = Fork->GetRelativeRotation().Quaternion();
            Steer(0.5f);
            CheckPose(TEXT("mid-turn"));
            Steer(1.0f);
            const FQuat Right = Fork->GetRelativeRotation().Quaternion();
            Test.TestTrue(TEXT("Steering input turns the detailed fork right"), Center.AngularDistance(Right) > 0.3);
            CheckPose(TEXT("right lock"));
            Steer(-1.0f);
            Steer(-1.0f);
            Test.TestTrue(TEXT("Steering input turns the detailed fork across to left lock"),
                Right.AngularDistance(Fork->GetRelativeRotation().Quaternion()) > 0.7);
            CheckPose(TEXT("left lock"));
            Steer(0.0f);
        }
    }

    void CheckVehicleTransfer(FAutomationTestBase& Test, UWorld& World, APlayerController& Player, ARanwarCharacter& Walker)
    {
        const FVector Original = Walker.GetActorLocation();
        const float Radius = Walker.GetCapsuleComponent()->GetScaledCapsuleRadius();
        TSet<FName> CheckedFamilies;
        for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
        {
            ARanwarVehicle* Vehicle = *It;
            const UBoxComponent* Body = Cast<UBoxComponent>(Vehicle->GetRootComponent());
            const UStaticMesh* Mesh = Vehicle->GetVehicleMesh()->GetStaticMesh();
            if (!Body || !Mesh || Vehicle->IsCargoRickshaw()
                || Vehicle->ActorHasTag(TEXT("RanwarCurbsideFleet"))
                || (Vehicle->ActorHasTag(TEXT("RanwarArrivalLoanMotorcycle"))
                    && Vehicle->GetVehicleName().ToString() == TEXT("Royal Enfield Bullet 350")))
            {
                continue;
            }
            const FName MeshKey = ParkedVehicleMeshKey(*Mesh);
            const bool bDabbaCourier = Vehicle->ActorHasTag(TEXT("TevyDabbaScooter"));
            if (!bDabbaCourier && CheckedFamilies.Contains(MeshKey))
            {
                continue;
            }
            const double Side = Body->GetScaledBoxExtent().Y + Radius + 45.0;
            for (const double Direction : {1.0, -1.0})
            {
                const FVector Position = Vehicle->GetActorLocation() + Vehicle->GetActorRightVector() * Side * Direction;
                if (!PlaceWalkerOnClearGround(World, Walker, Position) || !Vehicle->CanEnter(&Walker))
                {
                    continue;
                }
                const USkeletalMeshComponent* AvatarBody = Walker.GetAvatarBody();
                const bool bBodyTickEnabledOnFoot = AvatarBody->IsComponentTickEnabled();
                if (!Test.TestTrue(TEXT("Parked vehicle accepts Omkar"), Vehicle->TryEnter(&Walker)))
                {
                    break;
                }
                Test.TestTrue(TEXT("Local controller possesses occupied vehicle"),
                    Player.GetPawn() == Vehicle && Vehicle->HasDriver());
                if (const AActor* MetaHuman = Walker.GetMetaHumanVisual())
                {
                    Test.TestTrue(TEXT("The same visible MetaHuman follows the seated driver pose"),
                        MetaHuman->GetAttachParentActor() == Vehicle && !MetaHuman->IsHidden()
                            && !AvatarBody->LeaderPoseComponent.IsValid()
                            && !AvatarBody->IsComponentTickEnabled()
                            && AvatarBody->GetAnimationMode() == EAnimationMode::AnimationCustomMode);
                }
                if (!bDabbaCourier)
                {
                    CheckSeatedContacts(Test, *Vehicle, MeshKey, *AvatarBody, IsValid(Walker.GetMetaHumanVisual()));
                }
                if (!Test.TestTrue(TEXT("Omkar exits the stationary vehicle into clear space"), Vehicle->ExitDriver()))
                {
                    return;
                }
                Test.TestTrue(TEXT("Exit returns a visible, solid Omkar to the local controller"),
                    Player.GetPawn() == &Walker && !Vehicle->HasDriver() && !Walker.IsHidden() && Walker.GetActorEnableCollision());
                if (const AActor* MetaHuman = Walker.GetMetaHumanVisual())
                {
                    Test.TestTrue(TEXT("The same visible MetaHuman returns to the walking capsule"),
                        MetaHuman->GetAttachParentActor() == &Walker && !MetaHuman->IsHidden()
                            && !AvatarBody->LeaderPoseComponent.IsValid()
                            && AvatarBody->IsComponentTickEnabled() == bBodyTickEnabledOnFoot
                            && Cast<URanwarStrideAnimation>(AvatarBody->GetAnimInstance()) != nullptr);
                }
                if (bDabbaCourier)
                {
                    Test.AddInfo(TEXT("Omkar boarded and exited the Dabba Delivery Scooter."));
                }
                else
                {
                    CheckedFamilies.Add(MeshKey);
                }
                break;
            }
        }
        Walker.SetActorLocation(Original, false, nullptr, ETeleportType::TeleportPhysics);
        Test.TestEqual(TEXT("Omkar boards and exits all four vehicle families"), CheckedFamilies.Num(), 4);

        // Verify all newly added curbside fleet vehicles are 100% solid (no pass-through) and player-drivable!
        int32 SolidCurbsideCount = 0;
        int32 DrivableCurbsideTested = 0;
        TSet<FString> TestedCurbsideNames;
        for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
        {
            ARanwarVehicle* Vehicle = *It;
            if (!Vehicle->ActorHasTag(TEXT("RanwarCurbsideFleet")))
            {
                continue;
            }
            const UBoxComponent* Body = Cast<UBoxComponent>(Vehicle->GetRootComponent());
            bool bBlocksPawn = Body && Body->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block;
            if (Vehicle->HasWalkableK7Cabin())
            {
                // A walkable K7 uses a collision shell with door apertures. Probe all four
                // fixed walls on the vehicle's own components, clear of the two doorways.
                const FTransform Frame = Vehicle->GetVehicleMesh()->GetComponentTransform();
                TInlineComponentArray<UBoxComponent*> CabinBoxes(Vehicle);
                const TPair<FVector, FVector> WallProbes[] = {
                    {FVector(-180, -142, 140), FVector(-180, -94, 140)},
                    {FVector(-180, 142, 140), FVector(-180, 94, 140)},
                    {FVector(444, 0, 140), FVector(397, 0, 140)},
                    {FVector(-432, 0, 140), FVector(-382, 0, 140)},
                };
                const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarCurbsideK7Shell), false);
                bBlocksPawn = Algo::AllOf(WallProbes, [&](const TPair<FVector, FVector>& Probe)
                {
                    for (UBoxComponent* Box : CabinBoxes)
                    {
                        FHitResult Hit;
                        if (Box->GetCollisionEnabled() != ECollisionEnabled::NoCollision
                            && Box->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block
                            && Box->LineTraceComponent(Hit, Frame.TransformPosition(Probe.Key),
                                Frame.TransformPosition(Probe.Value), Query))
                        {
                            return true;
                        }
                    }
                    return false;
                });
            }
            if (Body && Body->GetCollisionEnabled() != ECollisionEnabled::NoCollision
                && bBlocksPawn
                && Body->GetCollisionResponseToChannel(ECC_WorldDynamic) == ECR_Block)
            {
                ++SolidCurbsideCount;
            }
            else
            {
                Test.AddError(FString::Printf(TEXT("Curbside vehicle %s lacks solid pawn/vehicle collision!"),
                    *Vehicle->GetVehicleName().ToString()));
            }
            const FString Label = Vehicle->GetVehicleName().ToString();
            if (Body && !TestedCurbsideNames.Contains(Label))
            {
                const double Side = Body->GetScaledBoxExtent().Y + Radius + 45.0;
                for (const double Direction : {1.0, -1.0})
                {
                    const FVector Position = Vehicle->GetActorLocation() + Vehicle->GetActorRightVector() * Side * Direction;
                    if (!PlaceWalkerOnClearGround(World, Walker, Position) || !Vehicle->CanEnter(&Walker))
                    {
                        continue;
                    }
                    if (Vehicle->TryEnter(&Walker))
                    {
                        Test.TestTrue(FString::Printf(TEXT("Curbside %s possessed by player"), *Label),
                            Player.GetPawn() == Vehicle && Vehicle->HasDriver());
                        Test.TestTrue(FString::Printf(TEXT("Curbside %s exits cleanly"), *Label),
                            Vehicle->ExitDriver());
                        TestedCurbsideNames.Add(Label);
                        ++DrivableCurbsideTested;
                        break;
                    }
                }
            }
        }
        Walker.SetActorLocation(Original, false, nullptr, ETeleportType::TeleportPhysics);
        if (World.GetOutermost()->GetFName() == RanwarV1Map)
        {
            Test.TestTrue(FString::Printf(TEXT("At least 18 solid curbside fleet vehicles spawned (%d)"), SolidCurbsideCount),
                SolidCurbsideCount >= 18);
            Test.TestTrue(FString::Printf(TEXT("At least 8 distinct newly added curbside models boarded & exited (%d)"),
                DrivableCurbsideTested), DrivableCurbsideTested >= 8);
        }
    }

    class FCheckRanwarRiderPhoto final : public IAutomationLatentCommand
    {
    public:
        FCheckRanwarRiderPhoto(FAutomationTestBase& InTest, FName InBike, UStaticMesh* InProfileBody)
            : Test(InTest), Bike(InBike), ProfileBody(InProfileBody), Deadline(FPlatformTime::Seconds() + 12.0)
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            if (ARanwarVehicle* Vehicle = Mounted.Get())
            {
                if (bRequested)
                {
                    if (FScreenshotRequest::IsScreenshotRequested() && Now < FrameAt + 5.0)
                    {
                        return false;
                    }
                    Test.TestFalse(TEXT("The mounted screenshot was rendered"), FScreenshotRequest::IsScreenshotRequested());
                    Test.TestTrue(TEXT("Omkar dismounts safely after the photo"), Vehicle->ExitDriver());
                    if (ACameraActor* View = Camera.Get())
                    {
                        View->Destroy();
                    }
                    return true;
                }

                if (const FInputAxisBinding* Steer = Bike != TEXT("Bullet350Mirrors") && Vehicle->InputComponent
                    ? Vehicle->InputComponent->AxisBindings.FindByPredicate([](const FInputAxisBinding& Binding)
                        { return Binding.AxisName == TEXT("MoveRight"); }) : nullptr)
                {
                    Steer->AxisDelegate.Execute(-0.72f);
                    static_cast<AActor&>(*Vehicle).Tick(0.24f);
                }
                if (Now >= FrameAt)
                {
                    if (Bike == TEXT("Bullet350Mirrors"))
                    {
                        CheckMirrorImages(*Vehicle);
                    }
                    FScreenshotRequest::RequestScreenshot(false);
                    bRequested = true;
                }
                return false;
            }

            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!World || !Walker)
            {
                if (Now < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("Ranwar did not start for the mounted screenshot."));
                return true;
            }
            if (!Test.TestNotNull(TEXT("The current MetaHuman Omkar is available for the mounted photo"),
                Walker->GetMetaHumanVisual()))
            {
                return true;
            }

            for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
            {
                ARanwarVehicle* Vehicle = *It;
                const UStaticMesh* Mesh = Vehicle->GetVehicleMesh()->GetStaticMesh();
                const UBoxComponent* Chassis = Cast<UBoxComponent>(Vehicle->GetRootComponent());
                const bool bMirrors = Bike == TEXT("Bullet350Mirrors");
                const bool bBulletPhoto = Bike == TEXT("Bullet350") || bMirrors;
                const bool bMatches = bBulletPhoto
                    ? Vehicle->ActorHasTag(TEXT("RanwarArrivalLoanMotorcycle"))
                        && Vehicle->GetVehicleName().ToString() == TEXT("Royal Enfield Bullet 350")
                    : Mesh && (ProfileBody.IsValid() ? Mesh == ProfileBody.Get() : Mesh->GetFName() == Bike);
                if (!Mesh || !Chassis || !bMatches)
                {
                    continue;
                }
                const double Clearance = Chassis->GetScaledBoxExtent().Y
                    + Walker->GetCapsuleComponent()->GetScaledCapsuleRadius() + 45.0;
                bool bMounted = false;
                for (const double Side : {-1.0, 1.0})
                {
                    const FVector Stand = Vehicle->GetActorLocation() + Vehicle->GetActorRightVector() * Clearance * Side;
                    if (PlaceWalkerOnClearGround(*World, *Walker, Stand) && Vehicle->TryEnter(Walker))
                    {
                        bMounted = true;
                        break;
                    }
                }
                if (!bMounted)
                {
                    continue;
                }
                const FTransform& Rig = Vehicle->GetVehicleMesh()->GetComponentTransform();
                const FVector Eye = Rig.TransformPosition(bMirrors ? FVector(-123.0, 0.0, 194.0)
                    : FVector(160.0, -247.0, 164.0));
                const FVector Focus = Rig.TransformPosition(bMirrors ? FVector(34.0, 0.0, 125.0)
                    : FVector(0.0, 0.0, 85.0));
                ACameraActor* View = World->SpawnActor<ACameraActor>(Eye, (Focus - Eye).Rotation());
                if (!Test.TestNotNull(TEXT("The rider verification camera spawns"), View))
                {
                    Vehicle->ExitDriver();
                    return true;
                }
                View->GetCameraComponent()->SetFieldOfView(bMirrors ? 46.0f : 51.0f);
                Player->SetViewTargetWithBlend(View, 0.0f);
                Camera = View;
                Mounted = Vehicle;
                FrameAt = Now + (bMirrors ? 2.0 : 1.0);
                return false;
            }
            Test.AddError(TEXT("No detailed parked bike had a clear boarding side for the screenshot."));
            return true;
        }

    private:
        void CheckMirrorImages(ARanwarVehicle& Vehicle)
        {
            TInlineComponentArray<UStaticMeshComponent*> Parts(&Vehicle);
            UStaticMeshComponent** Fork = Parts.FindByPredicate([](const UStaticMeshComponent* Part)
                { return Part->GetFName() == TEXT("VisualFork"); });
            if (!Test.TestNotNull(TEXT("The Bullet has an articulated mirror mount"), Fork ? *Fork : nullptr))
            {
                return;
            }
            TArray<FColor> Images[2];
            const FName Slots[] = {TEXT("MirrorGlassLeft"), TEXT("MirrorGlassRight")};
            const FString OutputDir = FPaths::ScreenShotDir();
            IFileManager::Get().MakeDirectory(*OutputDir, true);
            for (int32 Side = 0; Side < UE_ARRAY_COUNT(Slots); ++Side)
            {
                const int32 Index = (*Fork)->GetMaterialIndex(Slots[Side]);
                UMaterialInstanceDynamic* Lens = Cast<UMaterialInstanceDynamic>((*Fork)->GetMaterial(Index));
                UTextureRenderTarget2D* Target = Lens ? Cast<UTextureRenderTarget2D>(
                    Lens->K2_GetTextureParameterValue(TEXT("RearViewTexture"))) : nullptr;
                FTextureRenderTargetResource* Resource = Target ? Target->GameThread_GetRenderTargetResource() : nullptr;
                const bool bRead = Resource && Resource->ReadPixels(Images[Side]);
                for (FColor& Pixel : Images[Side])
                {
                    Pixel.A = 255;
                }
                Test.TestTrue(FString::Printf(TEXT("%s receives a live rear camera image"), *Slots[Side].ToString()),
                    bRead && Images[Side].Num() == Target->SizeX * Target->SizeY
                    && Images[Side].ContainsByPredicate([&Image = Images[Side]](const FColor& Pixel) { return Pixel != Image[0]; }));
                if (bRead)
                {
                    TArray64<uint8> Png;
                    FImageUtils::PNGCompressImageArray(Target->SizeX, Target->SizeY, Images[Side], Png);
                    Test.TestTrue(FString::Printf(TEXT("%s scene image is saved"), *Slots[Side].ToString()),
                        FFileHelper::SaveArrayToFile(Png, *(OutputDir / (Slots[Side].ToString() + TEXT(".png")))));
                }
            }
            Test.TestTrue(TEXT("The two Bullet mirrors show different views"), Images[0] != Images[1]);
        }

        FAutomationTestBase& Test;
        FName Bike;
        TWeakObjectPtr<UStaticMesh> ProfileBody;
        const double Deadline;
        double FrameAt = 0.0;
        bool bRequested = false;
        TWeakObjectPtr<ACameraActor> Camera;
        TWeakObjectPtr<ARanwarVehicle> Mounted;
    };

    class FCheckStreetFurniture final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckStreetFurniture(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 45.0) {}

        ~FCheckStreetFurniture() override
        {
            if (AWorldSettings* WorldSettings = Settings.Get())
            {
                WorldSettings->SetTimeDilation(OriginalDilation);
            }
        }

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            if (FPlatformTime::Seconds() > Deadline)
            {
                Test.AddError(TEXT("The installed signal did not complete a live red, amber and green cycle."));
                return true;
            }
            if (!World || !World->GetFirstPlayerController() || !World->GetFirstPlayerController()->GetPawn())
            {
                return false;
            }
            if (!Signal.IsValid() && !Settings.IsValid())
            {
                int32 SignalCount = 0;
                for (TActorIterator<ARanwarTrafficSignal> It(World); It; ++It)
                {
                    ++SignalCount;
                    if (FVector::Dist2D(It->GetActorLocation(), FVector(8140, 1260, 0)) < 30.0)
                    {
                        Signal = *It;
                    }
                }
                if (!Test.TestTrue(TEXT("The v1 map has nine grounded, timed signal heads and a Hill Road stop controlled by one"),
                    SignalCount == 9 && Signal.IsValid()))
                {
                    return true;
                }
                Test.TestEqual(TEXT("The main approach shows amber before clearing"), ARanwarTrafficSignal::AspectAt(29.0, false), ERanwarSignalAspect::Amber);
                Test.TestEqual(TEXT("Main approach shows red during clearance"), ARanwarTrafficSignal::AspectAt(32.0, false), ERanwarSignalAspect::Red);
                Test.TestEqual(TEXT("The crossing approach also shows red during clearance"), ARanwarTrafficSignal::AspectAt(32.0, true), ERanwarSignalAspect::Red);
                Test.TestEqual(TEXT("Only the crossing approach gets green after the clearance"), ARanwarTrafficSignal::AspectAt(36.0, true), ERanwarSignalAspect::Green);

                const TActorIterator<ARanwarEnvironment> Clock(World);
                if (!Test.TestTrue(TEXT("The streetlights share the Ranwar clock"), static_cast<bool>(Clock)))
                {
                    return true;
                }
                ARanwarEnvironment& Environment = **Clock;
                const double Time = Environment.GetTimeMinutes();
                TArray<ULightComponent*> Lamps;
                const ALight* Moon = nullptr;
                int32 RoadwayProfiles = 0;
                for (TActorIterator<ALight> It(World); It; ++It)
                {
                    if (It->ActorHasTag(TEXT("RanwarStreetLight")))
                    {
                        ULightComponent* Light = It->GetLightComponent();
                        Lamps.Add(Light);
                        RoadwayProfiles += Light && Light->IESTexture ? 1 : 0;
                    }
                    if (It->ActorHasTag(TEXT("RanwarMoon")))
                    {
                        Moon = *It;
                    }
                }
                Test.TestTrue(TEXT("The replaced curb, median, and fork assemblies have practical lights"), Lamps.Num() >= 38);
                Test.TestTrue(TEXT("The surveyed road fixtures use the cooked asymmetric roadway profile"),
                    RoadwayProfiles >= 109);
                Environment.SetTimeMinutes(720.0);
                const auto* Sky = Cast<UStaticMeshComponent>(Environment.GetDefaultSubobjectByName(TEXT("ClearSky")));
                Test.TestTrue(TEXT("The native level has a non-solid clear sky and no daytime practical weight"),
                    Sky && Sky->GetStaticMesh() && Sky->GetMaterial(0) && Environment.GetNightLightWeight() < 0.01f);
                Test.TestTrue(TEXT("Streetlights are off at noon"), Algo::AllOf(Lamps,
                    [](const ULightComponent* Light) { return Light && Light->Intensity < 1.0f; }));
                const ULightComponent* MoonLight = Moon ? Moon->GetLightComponent() : nullptr;
                Test.TestTrue(TEXT("Moonlight is off at noon"), MoonLight && MoonLight->Intensity == 0.0f && !MoonLight->CastShadows);
                if (MoonLight)
                {
                    const FDateTime OriginalDate = Environment.GetCalendarDate();
                    const FDateTime FullMoonDate(2026, 12, 24);
                    Environment.SetCalendarDate(FullMoonDate);
                    Environment.SetTimeMinutes(1170.0);
                    const FVector EveningMoon = -Moon->GetActorForwardVector();
                    const float EveningLight = MoonLight->Intensity;
                    Environment.SetTimeMinutes(1410.0);
                    const FVector LateMoon = -Moon->GetActorForwardVector();
                    Test.TestTrue(TEXT("The December full moon climbs from the east"),
                        EveningMoon.X > 0.6 && LateMoon.Z > EveningMoon.Z + 0.3
                        && EveningLight > 0.0f && MoonLight->Intensity > EveningLight
                        && MoonLight->CastShadows);
                    Environment.SetCalendarDate(FDateTime(2026, 12, 25));
                    Environment.SetTimeMinutes(330.0);
                    const FVector DawnMoon = -Moon->GetActorForwardVector();
                    Test.TestTrue(TEXT("The same moon crosses into the western sky"), DawnMoon.X < -0.6);
                    Environment.SetCalendarDate(OriginalDate);
                }
                Environment.SetTimeMinutes(1320.0);
                const FVector PlayerPosition = World->GetFirstPlayerController()->GetPawn()->GetActorLocation();
                int32 NearLamps = 0;
                int32 FarLamps = 0;
                for (const ULightComponent* Light : Lamps)
                {
                    const double Range = FVector::Dist(Light->GetComponentLocation(), PlayerPosition);
                    if (Range < 8000.0)
                    {
                        ++NearLamps;
                        Test.TestTrue(TEXT("Nearby streetlights already cast their light at night"),
                            Light->IsVisible() && Light->Intensity > 200.0f);
                    }
                    if (Range > 25000.0)
                    {
                        ++FarLamps;
                        Test.TestTrue(TEXT("Faraway road pools are outside the active lighting radius"),
                            !Light->IsVisible() && Light->Intensity == 0.0f);
                    }
                }
                Test.TestTrue(TEXT("The lamp test samples both near and far poles"), NearLamps > 0 && FarLamps > 0);
                CheckVehicleBeams(*World, Environment);
                Environment.SetTimeMinutes(Time);

                Settings = World->GetWorldSettings();
                OriginalDilation = Settings->TimeDilation;
                Settings->SetTimeDilation(7.0f);
            }
            ARanwarTrafficSignal& Live = *Signal.Get();
            const ERanwarSignalAspect Aspect = Live.GetAspect();
            if (!Seen.Contains(Aspect))
            {
                Seen.Add(Aspect);
                const TCHAR* Optics[] = {TEXT("RedLens"), TEXT("AmberLens"), TEXT("GreenLens")};
                for (int32 Index = 0; Index < UE_ARRAY_COUNT(Optics); ++Index)
                {
                    const auto* Lens = Cast<UStaticMeshComponent>(Live.GetDefaultSubobjectByName(Optics[Index]));
                    auto* Finish = Lens ? Cast<UMaterialInstanceDynamic>(Lens->GetMaterial(0)) : nullptr;
                    const float Intensity = Finish ? Finish->K2_GetScalarParameterValue(TEXT("SignalIntensity")) : -1.0f;
                    Test.TestTrue(TEXT("Only the current optic uses its emitting LED texture"),
                        Index == static_cast<int32>(Aspect) ? Intensity > 0.0f : Intensity == 0.0f);
                }
                const double Stop = Live.GetStopDistance(FVector(8600, 860, 0), FVector(-1, 0, 0), 1200.0);
                Test.TestTrue(TEXT("The Hill Road traffic stop constraint clears only on green"),
                    Aspect == ERanwarSignalAspect::Green ? Stop == 1200.0 : FMath::IsNearlyEqual(Stop, 300.0, 2.0));
            }
            return Seen.Num() == 3;
        }

    private:
        void CheckVehicleBeams(UWorld& World, ARanwarEnvironment& Environment)
        {
            APlayerController* Player = World.GetFirstPlayerController();
            auto* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
            if (!Test.TestNotNull(TEXT("Omkar is ready to test the car lamps"), Walker))
            {
                return;
            }
            const FVector Original = Walker->GetActorLocation();
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                ARanwarVehicle* Vehicle = *It;
                const TInlineComponentArray<USpotLightComponent*> Lights(Vehicle);
                if (Vehicle->IsBus() || Lights.Num() != 2)
                {
                    continue;
                }
                const FVector Side = Vehicle->GetActorRightVector() * 160.0;
                for (const FVector& Stand : {Vehicle->GetActorLocation() + Side, Vehicle->GetActorLocation() - Side})
                {
                    if (!PlaceWalkerOnClearGround(World, *Walker, Stand) || !Vehicle->CanEnter(Walker))
                    {
                        continue;
                    }
                    Test.TestTrue(TEXT("A parked vehicle stays dark at night"), Algo::AllOf(Lights,
                        [](const USpotLightComponent* Light) { return !Light->IsVisible(); }));
                    if (!Test.TestTrue(TEXT("Omkar starts a vehicle at night"), Vehicle->TryEnter(Walker)))
                    {
                        return;
                    }
                    Test.TestTrue(TEXT("Two dipped road beams point forward and down from the occupied vehicle"), Algo::AllOf(Lights,
                        [Vehicle](const USpotLightComponent* Light)
                        {
                            const FVector Beam = Light->GetForwardVector();
                            return Light->ComponentHasTag(TEXT("RanwarHeadlamp")) && Light->IsVisible()
                                && Light->Intensity >= 15000.0f && Light->AttenuationRadius >= 4000.0f
                                && Light->LightFunctionMaterial
                                && FVector::DotProduct(Beam, Vehicle->GetActorForwardVector()) > 0.96 && Beam.Z < -0.04;
                        }));
                    Environment.SetTimeMinutes(720.0);
                    Vehicle->FindComponentByClass<URanwarVehicleHeadlamps>()->SetPowered(true);
                    Test.TestTrue(TEXT("An occupied vehicle has no projected lamps at noon"), Algo::AllOf(Lights,
                        [](const USpotLightComponent* Light) { return !Light->IsVisible(); }));
                    Environment.SetTimeMinutes(1320.0);
                    Vehicle->FindComponentByClass<URanwarVehicleHeadlamps>()->SetPowered(true);
                    Test.TestTrue(TEXT("Omkar exits the stationary nighttime vehicle"), Vehicle->ExitDriver());
                    Test.TestTrue(TEXT("Leaving the vehicle switches both beams off"), Algo::AllOf(Lights,
                        [](const USpotLightComponent* Light) { return !Light->IsVisible(); }));
                    Walker->SetActorLocation(Original, false, nullptr, ETeleportType::TeleportPhysics);
                    return;
                }
            }
            Walker->SetActorLocation(Original, false, nullptr, ETeleportType::TeleportPhysics);
            Test.AddError(TEXT("No accessible parked vehicle could be used to check the headlights."));
        }

        FAutomationTestBase& Test;
        const double Deadline;
        TWeakObjectPtr<ARanwarTrafficSignal> Signal;
        TWeakObjectPtr<AWorldSettings> Settings;
        TSet<ERanwarSignalAspect> Seen;
        float OriginalDilation = 1.0f;
    };

    void CheckEnvironmentClock(FAutomationTestBase& Test, UWorld& World, ARanwarEnvironment& Environment)
    {
        const double Start = Environment.GetTimeMinutes();
        const FDateTime OriginalDate = Environment.GetCalendarDate();
        Environment.SetCalendarDate(FDateTime(2026, 12, 24));
        const UInstancedStaticMeshComponent* Skyline = Environment.FindComponentByClass<UInstancedStaticMeshComponent>();
        Test.TestTrue(TEXT("The horizon is a single bounded, non-solid instance batch"),
            Skyline && Skyline->GetInstanceCount() >= 50 && Skyline->GetInstanceCount() <= 80
            && Skyline->GetCollisionEnabled() == ECollisionEnabled::NoCollision);
        const UStaticMeshComponent* Cloud = Cast<UStaticMeshComponent>(Environment.GetDefaultSubobjectByName(TEXT("CloudLayer")));
        Test.TestTrue(TEXT("The Ranwar sky uses a non-solid, single sheet with its real material"),
            Cloud && Cloud->GetStaticMesh() && Cloud->GetMaterial(0)
            && Cloud->GetCollisionEnabled() == ECollisionEnabled::NoCollision);

        const ULightComponent* Sun = nullptr;
        const ULightComponent* Moon = nullptr;
        TArray<const ULightComponent*> Streets;
        TArray<const ULightComponent*> Shops;
        for (TActorIterator<ALight> It(&World); It; ++It)
        {
            const ULightComponent* Light = It->GetLightComponent();
            if (Light && It->ActorHasTag(TEXT("RanwarSun"))) { Sun = Light; }
            if (Light && It->ActorHasTag(TEXT("RanwarMoon"))) { Moon = Light; }
            if (Light && It->ActorHasTag(TEXT("RanwarStreetLight"))) { Streets.Add(Light); }
            if (Light && It->ActorHasTag(TEXT("RanwarShopLight"))) { Shops.Add(Light); }
        }
        if (!Test.TestTrue(TEXT("The editor baked sunlight, cool fill, ten road fixtures, the BEST lamp and two fixtures per shop"),
            Sun && Moon && Streets.Num() == 11 && Shops.Num() == 4))
        {
            Environment.SetCalendarDate(OriginalDate);
            return;
        }

        Environment.SetTimeMinutes(630.0);
        Test.TestTrue(TEXT("Daytime has natural sunlight, unlit street fixtures and both shop interiors lit"),
            Sun->Intensity > 20000.0f && Moon->Intensity < 1.0f
            && Algo::AllOf(Streets, [](const ULightComponent* Light) { return Light->Intensity < 1.0f; })
            && Algo::AllOf(Shops, [](const ULightComponent* Light) { return Light->Intensity > 1000.0f; }));
        Environment.SetTimeMinutes(1075.0);
        const float DuskLampIntensity = Streets[0]->Intensity;
        Test.TestTrue(TEXT("Street lamps begin glowing while the sun is still above the horizon"),
            Sun->Intensity > 1000.0f && Sun->Intensity < 26000.0f && DuskLampIntensity > 10.0f);
        Environment.SetTimeMinutes(1290.0);
        Test.TestTrue(TEXT("Night has faint directional moonlight and warm local light"),
            Sun->Intensity < 1.0f && Moon->Intensity > 50.0f && Moon->Intensity < 150.0f && Moon->CastShadows
            && Algo::AllOf(Streets, [DuskLampIntensity](const ULightComponent* Light)
                { return Light->Intensity > DuskLampIntensity && !Light->CastShadows; })
            && Algo::AllOf(Shops, [](const ULightComponent* Light)
                { return Light->Intensity > 150.0f; }));
        Environment.SetTimeMinutes(1442.0);
        Test.TestEqual(TEXT("The minute clock wraps through midnight"), Environment.GetTimeMinutes(), 2.0);
        Environment.SetCalendarDate(OriginalDate);
        Environment.SetTimeMinutes(Start);
    }

    class FCheckRanwarPlayable final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarPlayable(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 12.0)
        {
        }

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player && Player->IsLocalController()
                ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!World || !Walker)
            {
                if (FPlatformTime::Seconds() < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("The requested Ranwar map did not start with a locally possessed Omkar."));
                return true;
            }

            const ARanwarGameMode* Mode = World->GetAuthGameMode<ARanwarGameMode>();
            ARanwarRoute* Route = Mode ? Mode->GetRoute() : nullptr;
            if (MiraDeadline > 0.0)
            {
                if (MotionDeadline > 0.0)
                {
                    USkeletalMeshComponent* Avatar = Walker->GetAvatarBody();
                    const double ToeHeight = Avatar->GetBoneLocation(TEXT("ball_l"), EBoneSpaces::ComponentSpace).Z;
                    const double HandPosition = Avatar->GetBoneLocation(TEXT("hand_l"), EBoneSpaces::ComponentSpace).Y;
                    MinToe = FMath::Min(MinToe, ToeHeight);
                    MaxToe = FMath::Max(MaxToe, ToeHeight);
                    MinHand = FMath::Min(MinHand, HandPosition);
                    MaxHand = FMath::Max(MaxHand, HandPosition);
                    if (!bMotionPhotoRequested && FApp::CanEverRender()
                        && FPlatformTime::Seconds() >= MotionDeadline - 0.65
                        && FParse::Param(FCommandLine::Get(), TEXT("RanwarWalkPhoto")))
                    {
                        bMotionPhotoRequested = true;
                        FScreenshotRequest::RequestScreenshot(true);
                    }
                    if (FPlatformTime::Seconds() < MotionDeadline)
                    {
                        Walker->AddMovementInput(MotionDirection, 1.0f);
                        return false;
                    }
                    Test.TestTrue(TEXT("On-foot movement evaluates a real Omkar toe lift and hand swing"),
                        FVector::DistSquared2D(MotionStart.GetLocation(), Walker->GetActorLocation()) > FMath::Square(35.0)
                        && MaxToe - MinToe > 5.0 && MaxHand - MinHand > 6.0);
                    Avatar->VisibilityBasedAnimTickOption = MotionVisibility;
                    Walker->GetCharacterMovement()->StopMovementImmediately();
                    Walker->SetActorTransform(MotionStart, false, nullptr, ETeleportType::TeleportPhysics);
                    CheckVehicleTransfer(Test, *World, *Player, *Walker);
                    if (Route && FParse::Param(FCommandLine::Get(), TEXT("RanwarProfileSmoke")))
                    {
                        CheckSeparateProfile(Test, *World, *Route, *Walker);
                    }
                    return true;
                }
                const FString Speaker = Route ? Route->GetDialogueSpeaker().ToString() : FString();
                if (Route && Speaker != TEXT("Mira") && FPlatformTime::Seconds() < MiraDeadline)
                {
                    return false;
                }
                Test.TestEqual(TEXT("Mira's story lead follows the completed Kavita exchange"), Speaker, FString(TEXT("Mira")));
                if (ClockProbe.IsValid() && !FParse::Param(FCommandLine::Get(), TEXT("RanwarTime")))
                {
                    Test.TestTrue(TEXT("The clock advances naturally during unpaused gameplay"),
                        ClockProbe->GetTimeMinutes() > ClockStart);
                }
                if (Route)
                {
                    CheckDabbaAndLedger(Test, *World, *Route, *Walker, GuideStop);
                }
                if (Walker->GetMetaHumanVisual())
                {
                    MotionStart = Walker->GetActorTransform();
                    const FVector Origin = MotionStart.GetLocation() + FVector(0.0, 0.0, 4.0);
                    const UCapsuleComponent* Capsule = Walker->GetCapsuleComponent();
                    const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarPlayableGait), false, Walker);
                    for (const FVector& Direction : {FVector::ForwardVector, -FVector::ForwardVector,
                        FVector::RightVector, -FVector::RightVector})
                    {
                        if (!World->SweepTestByChannel(Origin, Origin + Direction * 160.0, FQuat::Identity,
                            Capsule->GetCollisionObjectType(), Capsule->GetCollisionShape(-2.0f), Query))
                        {
                            USkeletalMeshComponent* Avatar = Walker->GetAvatarBody();
                            MotionVisibility = Avatar->VisibilityBasedAnimTickOption;
                            Avatar->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
                            MotionDirection = Direction;
                            MotionDeadline = FPlatformTime::Seconds() + 1.5;
                            return false;
                        }
                    }
                    Test.AddError(TEXT("Could not find a clear stretch for the Omkar walking test."));
                }
                CheckVehicleTransfer(Test, *World, *Player, *Walker);
                if (Route && FParse::Param(FCommandLine::Get(), TEXT("RanwarProfileSmoke")))
                {
                    CheckSeparateProfile(Test, *World, *Route, *Walker);
                }
                return true;
            }

            int32 CarCount = 0;
            for (TActorIterator<ARanwarTrafficCar> It(World); It; ++It)
            {
                ++CarCount;
                ARanwarTrafficCar* Car = *It;
                if (!TrackedCar.IsValid())
                {
                    TrackedCar = Car;
                    TrafficOrigin = Car->GetActorLocation();
                }
            }
            const bool bTrafficMoved = TrackedCar.IsValid()
                && FVector::DistSquared2D(TrackedCar->GetActorLocation(), TrafficOrigin) >= FMath::Square(100.0);
            if (!bTrafficMoved && FPlatformTime::Seconds() < Deadline)
            {
                return false;
            }

            Test.TestNotNull(TEXT("Ranwar uses Omkar's active skeletal body"), Walker->GetAvatarBody()->GetSkeletalMeshAsset());
            if (FPackageName::DoesPackageExist(TEXT("/Game/OmkarAssembled/r004/Omkar/BP_Omkar"), nullptr, false))
            {
                const AActor* OmkarVisual = Walker->GetMetaHumanVisual();
                Test.TestTrue(TEXT("Cooked MetaHuman Omkar is active, visible, and collision-free"),
                    IsValid(OmkarVisual) && !OmkarVisual->IsHidden()
                        && !OmkarVisual->GetActorEnableCollision() && OmkarVisual->GetAttachParentActor() == Walker);
                if (IsValid(OmkarVisual))
                {
                    const TInlineComponentArray<USkeletalMeshComponent*> Parts(OmkarVisual);
                    Test.TestTrue(TEXT("MetaHuman Omkar has a visible skinned outfit"),
                        Parts.ContainsByPredicate([](const USkeletalMeshComponent* Part)
                        {
                            const USkeletalMesh* Garment = Part->GetSkeletalMeshAsset();
                            return Garment && Part->IsVisible() && Garment->GetPathName().Contains(TEXT("/Omkar/Clothing/"));
                        }));
                }
            }
            TActorIterator<APlayerStart> Arrival(World);
            Test.TestTrue(TEXT("Omkar spawns by the map's BEST arrival start"),
                Arrival && FVector::DistSquared2D(Arrival->GetActorLocation(), Walker->GetActorLocation())
                    < FMath::Square(175.0));

            Test.TestNotNull(TEXT("Ranwar native game mode is active"), Mode);
            if (Test.TestNotNull(TEXT("Game mode uses the authored parcel route"), Route))
            {
                FVector Guide;
                Test.TestFalse(TEXT("New player has no prior progress"), Route->HasSavedProgress());
                Test.TestTrue(TEXT("New player starts with an Anjali objective within 30 metres"),
                    Route->GetWaypoint(Guide) && FVector::DistSquared2D(Guide, Walker->GetActorLocation())
                        < FMath::Square(3000.0) && !Route->GetObjective(Walker->GetActorLocation()).IsEmpty());
                Test.TestEqual(TEXT("New player starts with no parcel payout"), Route->GetCash(), 0);
                Test.TestEqual(TEXT("New player starts with no police alert"), Route->GetPoliceAlert(), 0);
            }

            TSet<FName> ArrivalAssets;
            int32 V1VisualActors = 0;
            int32 V1CollisionActors = 0;
            for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
            {
                const UStaticMesh* Asset = It->GetStaticMeshComponent()->GetStaticMesh();
                if (Asset && Asset->GetPathName().StartsWith(TEXT("/Game/Ranwar/Arrival/")))
                {
                    ArrivalAssets.Add(Asset->GetFName());
                }
                if (Asset && It->ActorHasTag(TEXT("RanwarV1Geometry")) && !It->IsHidden()
                    && It->GetStaticMeshComponent()->GetCollisionEnabled() == ECollisionEnabled::NoCollision)
                {
                    ++V1VisualActors;
                }
                if (Asset && It->ActorHasTag(TEXT("RanwarV1Collision")) && It->IsHidden()
                    && It->GetStaticMeshComponent()->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
                {
                    ++V1CollisionActors;
                }
            }
            if (World->GetOutermost()->GetFName() == RanwarV1Map)
            {
                Test.TestTrue(TEXT("Ranwar v1 contains its visible tile geometry"), V1VisualActors > 0);
                Test.TestTrue(TEXT("Ranwar v1 has separate shell and wall collision"), V1CollisionActors > 0);
            }
            const FName CoachMesh = FPackageName::DoesPackageExist(TEXT("/Game/Ranwar/Arrival/BestBusBody"))
                ? FName(TEXT("BestBusBody")) : FName(TEXT("BestBus"));
            Test.TestTrue(TEXT("The map contains the imported BEST coach"), ArrivalAssets.Contains(CoachMesh));
            if (FPackageName::DoesPackageExist(TEXT("/Game/OmkarAssembled/r005/Omkar/BP_Omkar")))
            {
                TSet<FName> NativeCast;
                int32 NativeWalkers = 0;
                for (TActorIterator<AActor> It(World); It; ++It)
                {
                    const AActor* CastAnchor = *It;
                    const bool bNamed = CastAnchor->ActorHasTag(TEXT("RanwarMetaHumanCast"));
                    const bool bWalker = CastAnchor->ActorHasTag(TEXT("RanwarMetaHumanWalker"));
                    if (!bNamed && !bWalker)
                    {
                        continue;
                    }
                    TArray<AActor*> Attached;
                    CastAnchor->GetAttachedActors(Attached);
                    const AActor* NativeVisual = Attached.IsEmpty() ? nullptr : Attached[0];
                    if (!Test.TestTrue(TEXT("A cast member spawns its visible, attached MetaHuman"),
                        IsValid(NativeVisual) && !NativeVisual->IsHidden()
                        && NativeVisual->GetClass()->GetPathName().StartsWith(TEXT("/Game/OmkarAssembled/"))))
                    {
                        continue;
                    }
                    if (CastAnchor->ActorHasTag(TEXT("RanwarRivalCourier")))
                    {
                        Test.TestTrue(TEXT("Vikram uses the previous Omkar design"),
                            NativeVisual->GetClass()->GetPathName().StartsWith(TEXT("/Game/OmkarAssembled/r004/")));
                    }
                    NativeWalkers += bWalker ? 1 : 0;
                    for (const FName Tag : CastAnchor->Tags)
                    {
                        NativeCast.Add(Tag);
                    }
                }
                for (const TCHAR* Name : {TEXT("Anjali"), TEXT("Vikram"), TEXT("Farah"), TEXT("Nitin"), TEXT("Leena"),
                    TEXT("Iqbal"), TEXT("Asha"), TEXT("ChapelCornerGrocer"), TEXT("Ravi"), TEXT("Kavita")})
                {
                    const FName Tag(*FString::Printf(TEXT("RanwarNPC.%s"), Name));
                    Test.TestTrue(FString::Printf(TEXT("Ranwar contains the native %s"), Name), NativeCast.Contains(Tag));
                }
                Test.TestEqual(TEXT("The three pavement routes use native MetaHumans"), NativeWalkers, 3);
                Test.TestEqual(TEXT("The native cast replaces legacy arrival meshes in the level"), ArrivalAssets.Num(), 1);
            }
            else
            {
                for (const TCHAR* Name : {TEXT("AnjaliKurta"), TEXT("Pedestrian"), TEXT("Farah"), TEXT("Nitin"),
                    TEXT("Leena"), TEXT("Iqbal")})
                {
                    Test.TestTrue(FString::Printf(TEXT("The public map contains the imported %s arrival mesh"), Name),
                        ArrivalAssets.Contains(FName(Name)));
                }
            }

            ARanwarBus* StopBus = FindSingleDeckCoach(*World);
            if (Test.TestNotNull(TEXT("St Peter's has an interactive BEST bus"), StopBus) && Route)
            {
                const FTransform BeforeBus = Walker->GetActorTransform();
                const FVector Door = StopBus->GetBoardingPoint();
                if (Test.TestTrue(TEXT("A player capsule fits on the curb beside the BEST door"),
                    PlaceWalkerOnClearGround(*World, *Walker, Door)))
                {
                    Test.TestFalse(TEXT("Boarding offers an interaction prompt"), Route->GetPrompt(*Walker).IsEmpty());
                    if (Test.TestTrue(TEXT("The curb-side interaction boards the bus"), Route->Interact(*Walker)))
                    {
                        Test.TestTrue(TEXT("Boarding keeps Omkar visible and leaves normal movement and camera active"),
                            StopBus->IsPassenger(*Walker) && Player->GetPawn() == Walker && Player->GetViewTarget() == Walker
                                && Walker->GetActorEnableCollision() && !Walker->IsHidden()
                                && Walker->GetCharacterMovement()->MovementMode == MOVE_Walking);
                        Test.TestTrue(TEXT("The player can use the same interaction to step off"), Route->Interact(*Walker));
                        Test.TestTrue(TEXT("Alighting restores the player camera and collision safely on the curb"),
                            !StopBus->IsPassenger(*Walker) && Player->GetViewTarget() == Walker
                                && Walker->GetActorEnableCollision() && !Walker->IsHidden()
                                && FVector::DistSquared2D(Walker->GetActorLocation(), Door) < FMath::Square(100.0));
                    }
                }
                Walker->SetActorTransform(BeforeBus, false, nullptr, ETeleportType::TeleportPhysics);
            }

            TMap<FName, ARanwarVehicle*> ParkedMeshes;
            ARanwarVehicle* ArrivalMotorcycle = nullptr;
            for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
            {
                if (const UStaticMesh* Asset = It->GetVehicleMesh()->GetStaticMesh())
                {
                    ParkedMeshes.Add(ParkedVehicleMeshKey(*Asset), *It);
                }
                if (It->ActorHasTag(TEXT("RanwarArrivalLoanMotorcycle")))
                {
                    ArrivalMotorcycle = *It;
                }
            }
            const FString BulletRoot(TEXT("/Game/Ranwar/Vehicles/Licensed/royal_enfield_bullet_350/"));
            if (FPackageName::DoesPackageExist(BulletRoot + TEXT("Profile"), nullptr, false)
                && Test.TestNotNull(TEXT("The BEST arrival has a parked loan motorcycle"), ArrivalMotorcycle))
            {
                const UStaticMesh* Body = ArrivalMotorcycle->GetVehicleMesh()->GetStaticMesh();
                Test.TestTrue(TEXT("The arrival motorcycle uses the authored Bullet 350 body"),
                    Body && Body->GetOutermost()->GetName().StartsWith(BulletRoot)
                        && ArrivalMotorcycle->GetVehicleName().ToString() == TEXT("Royal Enfield Bullet 350"));
                if (Body && FApp::CanEverRender())
                {
                    Test.TestTrue(TEXT("The Bullet keeps its close-range detail and distance LODs"),
                        Body->GetNumTriangles(0) > 20000 && Body->GetNumLODs() >= 2);
                }
                for (const TCHAR* Part : {TEXT("Fork"), TEXT("FrontWheel"), TEXT("RearWheel")})
                {
                    const auto* Component = Cast<UStaticMeshComponent>(
                        ArrivalMotorcycle->GetDefaultSubobjectByName(FName(FString(TEXT("Visual")) + Part)));
                    const UStaticMesh* Mesh = Component ? Component->GetStaticMesh() : nullptr;
                    Test.TestTrue(FString::Printf(TEXT("The Bullet retains its independent %s"), Part),
                        Mesh && Mesh->GetOutermost()->GetName().StartsWith(BulletRoot));
                }
            }
            for (const TCHAR* Family : {TEXT("Hatchback"), TEXT("Rickshaw"), TEXT("Motorcycle"), TEXT("Scooter")})
            {
                const bool bUsesActiva = FCString::Strcmp(Family, TEXT("Scooter")) == 0
                    && FPackageName::DoesPackageExist(TEXT("/Game/Ranwar/Vehicles/Activa6GProfile"), nullptr, false);
                const FString DetailPrefix = bUsesActiva ? TEXT("Activa6G") : FString(Family) + TEXT("Vinish");
                const FString ProfilePath = TEXT("/Game/Ranwar/Vehicles/") + DetailPrefix + TEXT("Profile");
                const bool bHasDetailProfile = FPackageName::DoesPackageExist(ProfilePath, nullptr, false);
                const FName ExpectedMesh = bHasDetailProfile ? FName(DetailPrefix + TEXT("Body")) : FName(Family);
                ARanwarVehicle* Parked = ParkedMeshes.FindRef(ExpectedMesh);
                Test.TestTrue(FString::Printf(TEXT("A parked %s uses its imported mesh"), Family),
                    Parked != nullptr);
                if (bHasDetailProfile && Parked)
                {
                    if (FApp::CanEverRender())
                    {
                        const UStaticMesh* Body = Parked->GetVehicleMesh()->GetStaticMesh();
                        Test.TestTrue(FString::Printf(TEXT("The %s body keeps close-range geometry and distance LODs"), Family),
                            Body->GetNumTriangles(0) > 20000 && Body->GetNumLODs() >= 2);
                    }
                    for (const TCHAR* Part : {TEXT("Fork"), TEXT("FrontWheel"), TEXT("RearWheel")})
                    {
                        const auto* Component = Cast<UStaticMeshComponent>(
                            Parked->GetDefaultSubobjectByName(FName(FString(TEXT("Visual")) + Part)));
                        const UStaticMesh* Mesh = Component ? Component->GetStaticMesh() : nullptr;
                        Test.TestTrue(FString::Printf(TEXT("The %s has its separate %s geometry"), Family, Part),
                            Mesh && Mesh->GetFName() == FName(DetailPrefix + Part));
                    }
                }
            }
            const TActorIterator<ARanwarTraffic> Traffic(World);
            if (Route && Route->HasCargoRickshawBay())
            {
                const ARanwarVehicle* Cargo = ParkedMeshes.FindRef(FName(TEXT("CargoRickshawBody")));
                Test.TestTrue(TEXT("Wanton House has its independently drivable cargo rickshaw"),
                    Cargo && Cargo->IsCargoRickshaw() && Cargo->HasWindshieldWipers() && !Cargo->HasFareMeter()
                        && Cargo->IsCargoLoaded() && Cargo->IsCargoTailgateClosed());
            }
            Test.TestTrue(TEXT("Map contains its native traffic system"), static_cast<bool>(Traffic));
            if (Traffic)
            {
                Test.TestEqual(TEXT("The pause map shares all four imported road polylines"), Traffic->GetRoads().Num(), 4);
                if (World->GetOutermost()->GetFName() == RanwarV1Map && Traffic->GetRoads().Num() == 4)
                {
                    const FRanwarTrafficRoad& Westbound = Traffic->GetRoads()[0];
                    const FRanwarTrafficRoad& Eastbound = Traffic->GetHillRoadEastbound();
                    Test.TestTrue(TEXT("Ranwar v1 has two distinct, mapped 6.5 m Hill Road carriageways"),
                        Westbound.Points.Num() > 6 && Eastbound.Points.Num() > 6
                        && !Westbound.Points[0].Equals(Eastbound.Points[0], 200.0)
                        && FMath::IsNearlyEqual(Westbound.Width, 650.0) && FMath::IsNearlyEqual(Eastbound.Width, 650.0));
                    Test.TestTrue(TEXT("Hill Road traffic follows opposing one-way carriageways"),
                        Westbound.Directions == 2 && Eastbound.Directions == 1);
                    const FRanwarTrafficRoad& WestExit = Traffic->GetHillRoadWestExit();
                    Test.TestTrue(TEXT("The westbound carriageway reaches beyond the removed early closure"),
                        WestExit.Points.Num() >= 2 && WestExit.Points[0].X > 0.0 && WestExit.Points.Last().X < -5900.0);
                }
                Test.TestTrue(TEXT("The pause map includes the imported Nagrana Lane footway"), Traffic->GetMapFootway().Num() > 1);
                int32 DrawnSegments = 0;
                RanwarMap::Draw(**Traffic, FVector2D::ZeroVector, FVector2D(400.0, 250.0),
                    Walker->GetActorLocation(), Walker->GetActorForwardVector(), {},
                    [&DrawnSegments](const FVector2D&, const FVector2D&, const FLinearColor&, float)
                    {
                        ++DrawnSegments;
                    }, false);
                Test.TestTrue(TEXT("The normal map projection emits mapped road, lane and player-frame segments"), DrawnSegments > 10);
            }
            Test.TestTrue(TEXT("Between one and four ambient traffic vehicles are active"), CarCount >= 1 && CarCount <= 4);
            Test.TestTrue(TEXT("An ambient vehicle travels along the registered roads"), bTrafficMoved);
            if (FParse::Param(FCommandLine::Get(), TEXT("RanwarClockSmoke")))
            {
                TActorIterator<ARanwarEnvironment> Environment(World);
                if (Test.TestTrue(TEXT("The playable map has a native environment clock"), static_cast<bool>(Environment)))
                {
                    CheckEnvironmentClock(Test, *World, **Environment);
                    ClockProbe = *Environment;
                    ClockStart = Environment->GetTimeMinutes();
                }
            }
            if (Route && CheckParcelRun(Test, *World, *Route, *Walker, GuideStop))
            {
                MiraDeadline = FPlatformTime::Seconds() + 25.0;
                return false;
            }
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double Deadline;
        double MiraDeadline = 0.0;
        double MotionDeadline = 0.0;
        bool bMotionPhotoRequested = false;
        EVisibilityBasedAnimTickOption MotionVisibility = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        FTransform MotionStart;
        FVector MotionDirection = FVector::ZeroVector;
        double MinToe = TNumericLimits<double>::Max();
        double MaxToe = TNumericLimits<double>::Lowest();
        double MinHand = TNumericLimits<double>::Max();
        double MaxHand = TNumericLimits<double>::Lowest();
        FVector GuideStop = FVector::ZeroVector;
        TWeakObjectPtr<ARanwarTrafficCar> TrackedCar;
        TWeakObjectPtr<ARanwarEnvironment> ClockProbe;
        double ClockStart = 0.0;
        FVector TrafficOrigin = FVector::ZeroVector;
    };

    class FCheckRanwarVoicedArrival final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarVoicedArrival(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 12.0)
        {
        }

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            ARanwarGameMode* Mode = World ? World->GetAuthGameMode<ARanwarGameMode>() : nullptr;
            ARanwarRoute* Route = Mode ? Mode->GetRoute() : nullptr;
            if (!Walker || !Route)
            {
                if (FPlatformTime::Seconds() < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("The voiced arrival could not load Ranwar."));
                return true;
            }
            FVector Stop;
            if (Test.TestTrue(TEXT("Anjali speaks from the arrival stop"),
                !Route->HasSavedProgress() && Route->GetWaypoint(Stop) && InteractNear(*World, *Route, *Walker, Stop)))
            {
                Test.TestEqual(TEXT("The voice subtitle identifies Anjali"), Route->GetDialogueSpeaker().ToString(), FString(TEXT("Anjali")));
                Test.TestFalse(TEXT("The subtitle is readable even with sound disabled"), Route->GetDialogueText().IsEmpty());
                if (FParse::Param(FCommandLine::Get(), TEXT("RanwarCaptureDialogue")))
                {
                    const FVector CameraSide = Stop - Walker->GetActorForwardVector() * 110.0
                        + Walker->GetActorRightVector() * 55.0;
                    if (PlaceWalkerOnClearGround(*World, *Walker, CameraSide))
                    {
                        FRotator View = (Stop - Walker->GetActorLocation()).Rotation();
                        View.Pitch = -8.0;
                        Player->SetControlRotation(View);
                    }
                    FScreenshotRequest::RequestScreenshot(true);
                }
            }
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double Deadline;
    };
    struct FWalkaroundPoint
    {
        FVector Position;
        FString Photo;
        bool bCheckVaidyaSurface = false;
    };

    struct FWalkaroundLeg
    {
        FString Name;
        TArray<FWalkaroundPoint> Points;
        double VaidyaRouteLength = 0.0;
        double BandraExtensionLength = 0.0;
    };

    constexpr const TCHAR* SurveyRoadNames[] = {
        TEXT("Hill"), TEXT("StPeters"), TEXT("WarodaEast"), TEXT("WarodaWest"),
        TEXT("HillEastbound"), TEXT("HillWestExit"), TEXT("Vaidya"), TEXT("Bandra"),
        TEXT("BandraBJ"), TEXT("Bandstand"), TEXT("Mehboob"),
        TEXT("DistrictCore"), TEXT("DistrictVaidya"), TEXT("DistrictEastLinks"), TEXT("DistrictBandra"),
        TEXT("DistrictLocal"), TEXT("DistrictSideStreets"), TEXT("DistrictEntrances")
    };
    enum ESurveyRoad
    {
        VaidyaSurveyRoad = 6, BandraSurveyRoad, BandraBJSurveyRoad, BandstandSurveyRoad, MehboobSurveyRoad, DistrictCoreSurvey,
        DistrictVaidyaSurvey, DistrictEastLinksSurvey, DistrictBandraSurvey, DistrictLocalSurvey, DistrictSideStreetsSurvey,
        DistrictEntrancesSurvey,
    };

    bool GetSurveyRoad(FAutomationTestBase& Test, int32& SelectedRoad)
    {
        SelectedRoad = INDEX_NONE;
        FString Name;
        if (!FParse::Value(FCommandLine::Get(), TEXT("RanwarSurveyRoad="), Name))
        {
            return true;
        }
        for (int32 Index = 0; Index < UE_ARRAY_COUNT(SurveyRoadNames); ++Index)
        {
            if (Name.Equals(SurveyRoadNames[Index], ESearchCase::IgnoreCase))
            {
                SelectedRoad = Index;
                return true;
            }
        }
        Test.AddError(FString::Printf(TEXT("Unknown Ranwar survey road '%s'."), *Name));
        return false;
    }

    FVector FromGameMetres(double X, double Z, double Height = 0.0)
    {
        return 100.0 * FVector(-Z, X, Height);
    }

    class FCheckWantonHouseWalk final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckWantonHouseWalk(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 90.0)
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player && Player->IsLocalController() ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (Now >= Deadline)
            {
                if (Walker)
                {
                    Walker->GetCharacterMovement()->StopMovementImmediately();
                }
                Test.AddError(TEXT("Timed out walking from Hill Road into Wanton House."));
                return true;
            }
            if (!Walker)
            {
                return false;
            }

            UCharacterMovementComponent& Movement = *Walker->GetCharacterMovement();
            if (Waypoint == 0)
            {
                if (!Test.TestTrue(TEXT("The Hill Road sidewalk at Wanton House has clear starting ground"),
                    PlaceWalkerOnClearGround(*World, *Walker, Route[0].Position)))
                {
                    return true;
                }
                Movement.StopMovementImmediately();
                LastPosition = Walker->GetActorLocation();
                LastProgressAt = Now;
                ++Waypoint;
                return false;
            }

            const FVector Position = Walker->GetActorLocation();
            WalkedDistance += FVector::Dist2D(LastPosition, Position);
            LastPosition = Position;
            const FVector Delta = Route[Waypoint].Position - Position;
            const double Distance = Delta.Size2D();
            if (Distance <= 12.0 && Movement.IsMovingOnGround())
            {
                Movement.StopMovementImmediately();
                Test.AddInfo(FString::Printf(TEXT("Reached %s on foot at %s."),
                    Route[Waypoint].Name, *Position.ToCompactString()));
                if (++Waypoint == UE_ARRAY_COUNT(Route))
                {
                    Test.TestTrue(TEXT("Omkar walked at least 10.5 metres from the sidewalk without repositioning"),
                        WalkedDistance >= 1050.0);
                    Test.TestTrue(TEXT("Omkar reached the back aisle while standing on the restaurant floor"),
                        Movement.CurrentFloor.IsWalkableFloor()
                        && FMath::IsNearlyEqual(Movement.CurrentFloor.HitResult.ImpactPoint.Z, 4.5, 4.0));
                    Test.AddInfo(FString::Printf(TEXT("Wanton House route measured %.2f m on foot."), WalkedDistance / 100.0));
                    return true;
                }
                BestDistance = TNumericLimits<double>::Max();
                LastProgressAt = Now;
                return false;
            }
            if (Distance < BestDistance - 4.0)
            {
                BestDistance = Distance;
                LastProgressAt = Now;
            }
            if (Now - LastProgressAt > 5.0)
            {
                Movement.StopMovementImmediately();
                Test.AddError(FString::Printf(TEXT("Wanton House walk stalled %.2f m before %s near %s."),
                    Distance / 100.0, Route[Waypoint].Name, *Position.ToCompactString()));
                return true;
            }

            const FVector Direction = Delta.GetSafeNormal2D();
            Player->SetControlRotation(FRotator(-8.0, Direction.Rotation().Yaw, 0.0));
            Walker->AddMovementInput(Direction);
            return false;
        }

    private:
        struct FRoutePoint
        {
            FVector Position;
            const TCHAR* Name;
        };

        // Surveyed from the forecourt wall and storefront frames, then down the dining aisle.
        const FRoutePoint Route[4] = {
            {FromGameMetres(-14.540, 16.332), TEXT("Hill Road sidewalk")},
            {FromGameMetres(-15.589, 16.301), TEXT("inside the forecourt gate")},
            {FromGameMetres(-17.169, 15.898), TEXT("the storefront threshold")},
            {FromGameMetres(-25.083, 14.318, 0.045), TEXT("the back of the dining aisle")},
        };
        FAutomationTestBase& Test;
        const double Deadline;
        FVector LastPosition = FVector::ZeroVector;
        double WalkedDistance = 0.0;
        double BestDistance = TNumericLimits<double>::Max();
        double LastProgressAt = 0.0;
        int32 Waypoint = 0;
    };

    TArray<FVector> OpenVaidyaSurveyPath(const TArray<FVector>& Source)
    {
        TArray<FVector> Path = Source;
        if (Path.Num() < 2)
        {
            return Path;
        }
        // These are the five outside points of the explicit closure gates in vaidya-roads.json.
        const FVector Outside[] = {FromGameMetres(425.0835, -320.994), FromGameMetres(423.5405, -329.1529),
            FromGameMetres(282.6844, -533.2065), FromGameMetres(303.9685, -522.3558),
            FromGameMetres(331.5521, -456.8458)};
        const auto Trim = [&Outside, &Path](bool bFirst)
        {
            const FVector OriginalEnd = bFirst ? Path[0] : Path.Last();
            bool bClosed = false;
            for (const FVector& GateEnd : Outside)
            {
                if (FVector::DistSquared2D(OriginalEnd, GateEnd) <= FMath::Square(30.0))
                {
                    bClosed = true;
                    break;
                }
            }
            if (!bClosed)
            {
                return;
            }
            double Remaining = 500.0;
            while (Remaining > 0.0)
            {
                const int32 EndIndex = bFirst ? 0 : Path.Num() - 1;
                const FVector Approach = Path[bFirst ? 1 : EndIndex - 1] - Path[EndIndex];
                const double Length = Approach.Size2D();
                if (Length >= Remaining || Path.Num() == 2)
                {
                    Path[EndIndex] += Approach.GetSafeNormal2D() * FMath::Min(Remaining, Length * 0.9);
                    break;
                }
                Remaining -= Length;
                Path.RemoveAt(EndIndex);
            }
        };
        Trim(true);
        Trim(false);
        return Path;
    }

    bool AppendSurveyPath(FAutomationTestBase& Test, TArray<FWalkaroundLeg>& Legs, const FString& Name,
        const TArray<FVector>& Path)
    {
        if (Path.Num() < 2)
        {
            Test.AddError(FString::Printf(TEXT("No surveyed path for %s."), *Name));
            return false;
        }
        FWalkaroundLeg Leg;
        Leg.Name = Name;
        for (const FVector& Point : Path)
        {
            if (Leg.Points.IsEmpty() || FVector::Dist2D(Leg.Points.Last().Position, Point) > 20.0)
            {
                Leg.Points.Add({Point});
            }
        }
        if (Leg.Points.Num() < 2)
        {
            Test.AddError(FString::Printf(TEXT("The surveyed path for %s has no usable length."), *Name));
            return false;
        }
        // Start and finish on the open part of each approach, away from its intersection.
        auto InsetEnd = [](FVector& End, const FVector& Next)
        {
            const FVector Delta = Next - End;
            End += Delta.GetSafeNormal2D() * FMath::Min(125.0, Delta.Size2D() * 0.15);
        };
        InsetEnd(Leg.Points[0].Position, Leg.Points[1].Position);
        InsetEnd(Leg.Points.Last().Position, Leg.Points[Leg.Points.Num() - 2].Position);
        if (Leg.Points.Num() == 2)
        {
            const FVector Middle = (Leg.Points[0].Position + Leg.Points[1].Position) * 0.5;
            Leg.Points.Insert({Middle}, 1);
        }
        Leg.Points[Leg.Points.Num() / 2].Photo =
            FPaths::MakeValidFileName(FString::Printf(TEXT("%02d-%s"), Legs.Num() + 1, *Name));
        Legs.Add(MoveTemp(Leg));
        return true;
    }

    bool IsInPlayableOutline(const TArray<FVector>& Outline, const FVector& Position)
    {
        const FVector2D Point(Position);
        bool bInside = false;
        for (int32 Index = 0, Previous = Outline.Num() - 1; Index < Outline.Num(); Previous = Index++)
        {
            const FVector2D A(Outline[Previous]);
            const FVector2D B(Outline[Index]);
            if (FVector2D::DistSquared(Point, FMath::ClosestPointOnSegment2D(Point, A, B)) <= FMath::Square(35.0))
            {
                return true;
            }
            if ((A.Y > Point.Y) != (B.Y > Point.Y)
                && Point.X < A.X + (B.X - A.X) * (Point.Y - A.Y) / (B.Y - A.Y))
            {
                bInside = !bInside;
            }
        }
        return bInside;
    }

    bool BuildVaidyaSurvey(FAutomationTestBase& Test, UWorld& World, const ARanwarTraffic& Traffic, bool bDrive,
        FWalkaroundLeg& Leg)
    {
        const TArray<FVector>& Path = bDrive ? Traffic.GetVaidyaDriveRoute() : Traffic.GetVaidyaWalkRoute();
        const TArray<FVector>& Outline = Traffic.GetVaidyaBoundary();
        const auto IsFinite = [](const FVector& Point) { return !Point.ContainsNaN(); };
        if (!Test.TestTrue(TEXT("Vaidya has registered roads, a survey path and a playable outline"),
            !Traffic.GetVaidyaRoads().IsEmpty() && Path.Num() >= 3 && Outline.Num() >= 3
            && Algo::AllOf(Path, IsFinite) && Algo::AllOf(Outline, IsFinite)))
        {
            return false;
        }
        const FBox2D OldBounds = MumbaiMapData::RanwarBoundsCm;
        const FBox2D MapBounds = RanwarMap::GetPlayableBounds(Traffic);
        if (!Test.TestTrue(TEXT("The Vaidya travel leg starts inside the original Ranwar district"),
            OldBounds.IsInsideOrOn(FVector2D(Path[0]))))
        {
            return false;
        }

        Leg.Name = TEXT("General Arunkumar Vaidya Marg via MET and Lilavati");
        TArray<int32> ExtensionPoints;
        for (int32 Index = 0; Index < Path.Num(); ++Index)
        {
            const FVector& Point = Path[Index];
            if (!MapBounds.IsInsideOrOn(FVector2D(Point)) || !IsInPlayableOutline(Outline, Point))
            {
                Test.AddError(FString::Printf(TEXT("Vaidya waypoint %d is outside the registered playable map at %s."),
                    Index, *Point.ToCompactString()));
                return false;
            }
            if (Index > 0)
            {
                const double Segment = FVector::Dist2D(Path[Index - 1], Point);
                if (Segment < 1.0)
                {
                    Test.AddError(FString::Printf(TEXT("Vaidya waypoints %d and %d have duplicate positions."), Index - 1, Index));
                    return false;
                }
                Leg.VaidyaRouteLength += Segment;
            }
            const bool bExtension = !OldBounds.IsInsideOrOn(FVector2D(Point));
            Leg.Points.Add({Point, {}, bExtension});
            if (bExtension && Index > 0 && Index < Path.Num() - 1)
            {
                ExtensionPoints.Add(Index);
            }
        }
        if (!Test.TestTrue(TEXT("The Vaidya route goes beyond the original district at several waypoints"),
            ExtensionPoints.Num() >= 2))
        {
            return false;
        }
        Leg.Points[ExtensionPoints[ExtensionPoints.Num() / 2]].Photo = TEXT("Vaidya-Marg-MET-Lilavati");

        bool bMET = false;
        bool bLilavati = false;
        for (TActorIterator<AStaticMeshActor> It(&World); It; ++It)
        {
            const UStaticMeshComponent* Component = It->GetStaticMeshComponent();
            if (!It->IsHidden() && Component && Component->IsVisible() && Component->GetStaticMesh())
            {
                bMET |= It->ActorHasTag(TEXT("RanwarVaidyaMET"));
                bLilavati |= It->ActorHasTag(TEXT("RanwarVaidyaLilavati"));
            }
        }
        return Test.TestTrue(TEXT("The packaged map contains visible Vaidya MET and Lilavati landmark meshes"), bMET && bLilavati);
    }

    bool IsOnVaidyaSurface(const UWorld& World, const APawn& Pawn, bool bDrive)
    {
        const FVector Position = Pawn.GetActorLocation();
        if (MumbaiMapData::RanwarBoundsCm.IsInsideOrOn(FVector2D(Position)))
        {
            return false;
        }
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVaidyaSurveyGround), true, &Pawn);
        FHitResult Ground;
        if (!World.LineTraceSingleByObjectType(Ground, Position + FVector(0.0, 0.0, 30.0),
            Position - FVector(0.0, 0.0, 200.0), FCollisionObjectQueryParams(ECC_WorldStatic), Query))
        {
            return false;
        }
        const AActor* GroundActor = Ground.GetActor();
        const double SurfaceHeight = bDrive ? 2.9 : 14.9;
        return GroundActor && GroundActor->ActorHasTag(TEXT("RanwarV1Collision")) && Ground.ImpactNormal.Z >= 0.7
            && FMath::IsNearlyEqual(Ground.ImpactPoint.Z, SurfaceHeight, 5.0);
    }

    bool BuildBandraSurvey(FAutomationTestBase& Test, UWorld& World, const ARanwarTraffic& Traffic, FWalkaroundLeg& Leg)
    {
        if (!Test.TestTrue(TEXT("The expanded map registers the Hill and B.J. Road junction"),
            Traffic.GetBandraJunctionRoads().Num() >= 6 && Traffic.GetBandraIsland().Name == TEXT("I Love Bandra")))
        {
            return false;
        }
        const auto At = FromGameMetres;
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarBandraOldClosures), true);
        bool bClear = true;
        const FVector From[] = {At(3.7, 127.0, 1.0), At(-4.6, 124.0, 1.0)};
        const FVector To[] = {At(8.1, 142.0, 1.0), At(-1.65, 137.0, 1.0)};
        for (int32 Index = 0; Index < UE_ARRAY_COUNT(From); ++Index)
        {
            FHitResult Hit;
            if (World.SweepSingleByObjectType(Hit, From[Index], To[Index], (To[Index] - From[Index]).Rotation().Quaternion(),
                FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeBox(FVector(75.0, 47.0, 37.0)), Query))
            {
                Test.AddError(FString::Printf(TEXT("The old Hill Road closure %d still blocks the lane at %s (%s)."),
                    Index + 1, *Hit.ImpactPoint.ToCompactString(), *GetNameSafe(Hit.GetActor())));
                bClear = false;
            }
        }
        if (!bClear)
        {
            return false;
        }

        // Sample the earlier and newer pavement together at both carriageway joins.
        // A 14.5 cm sidewalk cap passed the vehicle sweep but still crossed the road.
        const FVector SeamStarts[] = {At(9.97, 142.97, 0.0), At(0.22, 138.73, 0.0)};
        const FVector SeamEnds[] = {At(11.78, 144.66, 0.0), At(1.21, 141.12, 0.0)};
        constexpr double MaximumRoadSurfaceHeightCm = 10.0;
        for (int32 Index = 0; Index < UE_ARRAY_COUNT(SeamStarts); ++Index)
        {
            const FVector Across = FVector::CrossProduct(FVector::UpVector, SeamEnds[Index] - SeamStarts[Index])
                .GetSafeNormal() * 85.0;
            for (int32 Track = -1; Track <= 1; ++Track)
            {
                for (int32 Sample = 0; Sample <= 10; ++Sample)
                {
                    const FVector Point = FMath::Lerp(SeamStarts[Index], SeamEnds[Index], Sample / 10.0) + Across * Track;
                    FHitResult Ground;
                    if (!World.LineTraceSingleByObjectType(Ground, Point + FVector(0, 0, 50), Point - FVector(0, 0, 25),
                        FCollisionObjectQueryParams(ECC_WorldStatic), Query)
                        || Ground.ImpactPoint.Z > MaximumRoadSurfaceHeightCm)
                    {
                        Test.AddError(FString::Printf(TEXT("Hill Road approach %d must have continuous pavement near %s."),
                            Index + 1, *Point.ToCompactString()));
                        return false;
                    }
                }
            }
        }
        Leg.Name = TEXT("Hill Road through the former hoardings to I Love Bandra");
        Leg.Points = {
            {FromGameMetres(1.5, 115.0)}, {FromGameMetres(4.61, 132.14)},
            {FromGameMetres(8.28, 140.50), TEXT("Hill-Road-Former-Closure-Clear")},
            {FromGameMetres(14.31, 145.92)}, {FromGameMetres(35.1452, 157.3374)},
            {FromGameMetres(46.2042, 163.3936), TEXT("Hill-Road-Bandra-Junction")},
            {FromGameMetres(61.0, 171.5)}, {FromGameMetres(74.8, 179.0)},
        };
        return true;
    }

    bool BuildBandraExtensionSurvey(FAutomationTestBase& Test, const ARanwarTraffic& Traffic, bool bDrive,
        bool bBandstand, FWalkaroundLeg& Leg)
    {
        const TCHAR* DestinationName = bBandstand ? TEXT("Bandstand Promenade") : TEXT("Mehboob Studios");
        const FRanwarMapLandmark* Destination = Traffic.GetBandraExtensionLandmarks().FindByPredicate(
            [DestinationName](const FRanwarMapLandmark& Landmark) { return Landmark.Name == DestinationName; });
        const TArray<FVector>& Path = bBandstand ? Traffic.GetBandstandSurvey(bDrive) : Traffic.GetMehboobSurvey(bDrive);
        const FRanwarMapLandmark& Island = Traffic.GetBandraIsland();
        if (!Test.TestTrue(TEXT("The survey route connects I Love Bandra to the mapped destination"),
            Destination && Path.Num() >= 3 && Island.Name == TEXT("I Love Bandra")
            && FVector::DistSquared2D(Path[0], Island.Position) <= FMath::Square(4500.0)
            && FVector::DistSquared2D(Path.Last(), Destination->Position) <= FMath::Square(5500.0)))
        {
            return false;
        }

        double Length = 0.0;
        for (int32 Index = 1; Index < Path.Num(); ++Index)
        {
            const double Segment = FVector::Dist2D(Path[Index - 1], Path[Index]);
            if (!FMath::IsFinite(Segment) || Segment < 1.0)
            {
                Test.AddError(FString::Printf(TEXT("The route to %s has an invalid waypoint at index %d."), DestinationName, Index));
                return false;
            }
            Length += Segment;
        }
        if (!Test.TestTrue(TEXT("The Bandra extension survey covers at least 55 m"), Length >= 5500.0))
        {
            return false;
        }

        Leg.Name = FString::Printf(TEXT("I Love Bandra to %s on %s"), DestinationName,
            bBandstand ? TEXT("B.J. Road") : TEXT("Hill Road"));
        Leg.BandraExtensionLength = Length;
        Leg.Points.Add({Path[0]});
        const TCHAR* Stem = bBandstand ? TEXT("Bandstand") : TEXT("Mehboob");
        const TCHAR* Photos[] = {TEXT("Start"), TEXT("Mid"), TEXT("End")};
        const double PhotoDistances[] = {0.10 * Length, 0.50 * Length, 0.90 * Length};
        int32 Photo = 0;
        double Along = 0.0;
        for (int32 Index = 1; Index < Path.Num(); ++Index)
        {
            const FVector& From = Path[Index - 1];
            const FVector& To = Path[Index];
            const double Segment = FVector::Dist2D(From, To);
            FString PhotoAtWaypoint;
            while (Photo < UE_ARRAY_COUNT(PhotoDistances) && PhotoDistances[Photo] <= Along + Segment)
            {
                FString Name = FString::Printf(TEXT("%s-Route-%s"), Stem, Photos[Photo]);
                if (Along + Segment - PhotoDistances[Photo] <= 1.0)
                {
                    PhotoAtWaypoint = MoveTemp(Name);
                }
                else
                {
                    Leg.Points.Add({FMath::Lerp(From, To, (PhotoDistances[Photo] - Along) / Segment), MoveTemp(Name)});
                }
                ++Photo;
            }
            Leg.Points.Add({To, MoveTemp(PhotoAtWaypoint)});
            Along += Segment;
        }
        return true;
    }

    bool BuildStreetSurvey(FAutomationTestBase& Test, UWorld& World, bool bDrive, int32 SelectedRoad,
        FWalkaroundLeg& Leg)
    {
        const TActorIterator<ARanwarTraffic> Traffic(&World);
        if (SelectedRoad == BandraSurveyRoad)
        {
            const ARanwarTraffic* RegisteredTraffic = Traffic ? *Traffic : nullptr;
            return Test.TestNotNull(TEXT("The Bandra junction has its map actor"), RegisteredTraffic)
                && BuildBandraSurvey(Test, World, *RegisteredTraffic, Leg);
        }
        if (SelectedRoad == BandraBJSurveyRoad)
        {
            if (!Traffic)
            {
                Test.AddError(TEXT("B.J. Road has no registered map actor."));
                return false;
            }
            const FRanwarTrafficRoad* Inbound = Traffic->GetBandraJunctionRoads().FindByPredicate(
                [](const FRanwarTrafficRoad& Road) { return Road.Name == TEXT("B.J. Road"); });
            if (!Inbound || Inbound->Points.Num() < 3)
            {
                Test.AddError(TEXT("The B.J. Road approach has no registered route."));
                return false;
            }
            Leg.Name = TEXT("B.J. Road to I Love Bandra");
            for (int32 Index = 0; Index < Inbound->Points.Num(); ++Index)
            {
                Leg.Points.Add({Inbound->Points[Index], Index == 1 ? TEXT("BJ-Road-Bandra-Junction") : TEXT("")});
            }
            return true;
        }
        if (SelectedRoad == BandstandSurveyRoad || SelectedRoad == MehboobSurveyRoad)
        {
            const ARanwarTraffic* RegisteredTraffic = Traffic ? *Traffic : nullptr;
            return Test.TestNotNull(TEXT("The Bandra extension has its map actor"), RegisteredTraffic)
                && BuildBandraExtensionSurvey(Test, *RegisteredTraffic, bDrive, SelectedRoad == BandstandSurveyRoad, Leg);
        }
        if (SelectedRoad >= DistrictCoreSurvey)
        {
            Test.AddError(TEXT("District-wide survey groups use StreetRouteAudit with a RanwarStreetRoute JSON file."));
            return false;
        }
        if (SelectedRoad == VaidyaSurveyRoad)
        {
            const ARanwarTraffic* RegisteredTraffic = Traffic ? *Traffic : nullptr;
            return Test.TestNotNull(TEXT("Vaidya has a registered traffic and map actor"), RegisteredTraffic)
                && BuildVaidyaSurvey(Test, World, *RegisteredTraffic, bDrive, Leg);
        }
        // Eastbound Hill Road is a through carriageway, outside the closed Waroda loop.
        constexpr int32 RoadCount = 4;
        if (!Traffic || Traffic->GetRoads().Num() != RoadCount)
        {
            Test.AddError(TEXT("The street survey needs all four registered Ranwar roads."));
            return false;
        }
        Leg.Name = SelectedRoad == INDEX_NONE ? TEXT("Ranwar perimeter") : SurveyRoadNames[SelectedRoad];
        if (bDrive && SelectedRoad == RoadCount)
        {
            const TArray<FVector>& Lane = Traffic->GetHillRoadEastboundDriveLane();
            if (!Test.TestTrue(TEXT("Hill Road eastbound has a registered driving lane"), Lane.Num() >= 3))
            {
                return false;
            }
            for (int32 Index = 0; Index < Lane.Num(); ++Index)
            {
                Leg.Points.Add({Lane[Index], Index == Lane.Num() / 2 ? TEXT("Hill-Road-eastbound") : nullptr});
            }
            return true;
        }
        const TArray<FRanwarTrafficRoad>& Roads = Traffic->GetRoads();
        const TCHAR* Photos[] = {TEXT("Hill-Road-westbound"), TEXT("St-Peters-Road"),
            TEXT("Waroda-Road-east"), TEXT("Waroda-Road-west"), TEXT("Hill-Road-eastbound"), TEXT("Hill-Road-western-exit")};
        TArray<TArray<FWalkaroundPoint>> Approaches;
        FVector PreviousEnd = FVector::ZeroVector;
        FVector FirstStart = FVector::ZeroVector;
        const int32 Count = SelectedRoad == INDEX_NONE ? RoadCount : 1;
        const auto LeftOf = [](const FVector& Vector) { return FVector::CrossProduct(Vector, FVector::UpVector); };
        for (int32 Step = 0; Step < Count; ++Step)
        {
            const int32 RoadIndex = SelectedRoad != INDEX_NONE ? SelectedRoad : (bDrive ? RoadCount - 1 - Step : Step);
            const FRanwarTrafficRoad* RoadSource = nullptr;
            if (RoadIndex < RoadCount)
            {
                RoadSource = &Roads[RoadIndex];
            }
            else if (RoadIndex == RoadCount)
            {
                RoadSource = &Traffic->GetHillRoadEastbound();
            }
            else
            {
                RoadSource = &Traffic->GetHillRoadWestExit();
            }
            const FRanwarTrafficRoad& Road = *RoadSource;
            const bool bReverse = bDrive && (Road.Directions & 2) != 0;
            const auto Point = [&Road, bReverse](int32 Index)
            {
                return Road.Points[bReverse ? Road.Points.Num() - 1 - Index : Index];
            };
            const int32 Last = Road.Points.Num() - 1;
            if (Last < 1 || (bDrive && !bReverse && (Road.Directions & 1) == 0))
            {
                Test.AddError(FString::Printf(TEXT("Invalid road registration for %s."), SurveyRoadNames[RoadIndex]));
                return false;
            }
            if (Step == 0)
            {
                FirstStart = Point(0);
            }
            else if (!PreviousEnd.Equals(Point(0), 25.0))
            {
                Test.AddError(FString::Printf(TEXT("Adjacent survey roads do not meet at %s."), SurveyRoadNames[RoadIndex]));
                return false;
            }
            PreviousEnd = Point(Last);
            TArray<FWalkaroundPoint>& Approach = Approaches.AddDefaulted_GetRef();
            const double Offset = bDrive ? Road.Width * 0.25 : Road.Width * 0.5 - 95.0;
            for (int32 Index = 0; Index <= Last; ++Index)
            {
                const FVector P = Point(Index);
                const FVector In = Index == 0 ? Point(1) - P : P - Point(Index - 1);
                const FVector Out = Index == Last ? In : Point(Index + 1) - P;
                const FVector InDirection = In.GetSafeNormal2D();
                const FVector OutDirection = Out.GetSafeNormal2D();
                const FVector Side = (LeftOf(InDirection) + LeftOf(OutDirection)).GetSafeNormal2D();
                const double Miter = Offset / FMath::Max(0.7, FVector::DotProduct(Side, LeftOf(InDirection)));
                FVector Position = P + Side * Miter;
                if (Index == 0 || Index == Last)
                {
                    const double Inset = FMath::Min(Road.Width * 0.4, In.Size2D() * 0.25);
                    Position += InDirection * (Index == 0 ? Inset : -Inset);
                }
                Approach.Add({Position, Index > 0 && Index < Last && Index == (Last + 1) / 2 ? Photos[RoadIndex] : nullptr});
            }
            if (Last == 1)
            {
                Approach.Insert({(Approach[0].Position + Approach[1].Position) * 0.5, Photos[RoadIndex]}, 1);
            }
        }
        const bool bLoop = SelectedRoad == INDEX_NONE;
        if (bLoop && !PreviousEnd.Equals(FirstStart, 25.0))
        {
            Test.AddError(TEXT("The Ranwar perimeter does not close at western Hill Road and Waroda Road."));
            return false;
        }
        for (int32 Index = 0; Index < Approaches.Num(); ++Index)
        {
            const TArray<FWalkaroundPoint>& Approach = Approaches[Index];
            Leg.Points.Append(Approach);
            if (!bLoop)
            {
                break;
            }
            const TArray<FWalkaroundPoint>& Next = Approaches[(Index + 1) % Approaches.Num()];
            const FVector Start = Approach.Last().Position;
            const FVector End = Next[0].Position;
            const double Tangent = FVector::Dist2D(Start, End) * 1.2;
            const FVector In = (Start - Approach[Approach.Num() - 2].Position).GetSafeNormal2D() * Tangent;
            const FVector Out = (Next[1].Position - End).GetSafeNormal2D() * Tangent;
            for (int32 Knot = 1; Knot < 8; ++Knot)
            {
                const TCHAR* Photo = Knot == 4 && Index == Approaches.Num() - 1 ? TEXT("Western-Hill-Road-Waroda-closure") : nullptr;
                Leg.Points.Add({FMath::CubicInterp(Start, In, End, Out, Knot / 8.0), Photo});
            }
        }
        if (bLoop)
        {
            const FWalkaroundPoint Finish = Leg.Points[0];
            Leg.Points.Add(Finish);
        }
        return true;
    }

    class FCheckRanwarWalkaround final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarWalkaround(FAutomationTestBase& InTest, bool bInStreetSurvey = false, int32 InSelectedRoad = INDEX_NONE)
            : Test(InTest), bStreetSurvey(bInStreetSurvey), SelectedRoad(InSelectedRoad),
              Deadline(FPlatformTime::Seconds() + (bStreetSurvey ? 660.0 : 90.0))
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player && Player->IsLocalController()
                ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("The rendered Ranwar walkaround exceeded its time limit."));
                if (Walker && OriginalSpeed > 0.0f)
                {
                    Walker->GetCharacterMovement()->MaxWalkSpeed = OriginalSpeed;
                }
                RestoreSurveyClock();
                return true;
            }
            if (!Walker)
            {
                return false;
            }
            UCharacterMovementComponent& Movement = *Walker->GetCharacterMovement();
            if (Legs.IsEmpty())
            {
                bool bHasRoute = false;
                if (!bStreetSurvey)
                {
                    bHasRoute = BuildRoute(*World);
                }
                else if (SelectedRoad >= DistrictCoreSurvey)
                {
                    bHasRoute = BuildDistrictRoute(*World);
                }
                else
                {
                    bHasRoute = BuildStreetSurvey(Test, *World, false, SelectedRoad, Legs.AddDefaulted_GetRef());
                }
                if (!bHasRoute)
                {
                    return true;
                }
                OriginalSpeed = Movement.MaxWalkSpeed;
                if (SelectedRoad >= DistrictCoreSurvey && FParse::Param(FCommandLine::Get(), TEXT("RanwarFastWalkSurvey")))
                {
                    SurveySettings = World->GetWorldSettings();
                    if (AWorldSettings* Settings = SurveySettings.Get())
                    {
                        OriginalDilation = Settings->TimeDilation;
                        Settings->SetTimeDilation(1.85f);
                    }
                }
            }
            if (LegIndex == Legs.Num())
            {
                Movement.MaxWalkSpeed = OriginalSpeed;
                Movement.StopMovementImmediately();
                RestoreSurveyClock();
                return true;
            }

            const FWalkaroundLeg& Leg = Legs[LegIndex];
            const FWalkaroundPoint& Point = Leg.Points[PointIndex];
            if (PointIndex == 0)
            {
                const FVector Along = (Leg.Points[1].Position - Point.Position).GetSafeNormal2D();
                const FVector Across = FVector::CrossProduct(FVector::UpVector, Along) * 65.0;
                if (PlaceWalkerOnClearGround(*World, *Walker, Point.Position)
                    || PlaceWalkerOnClearGround(*World, *Walker, Point.Position + Across)
                    || PlaceWalkerOnClearGround(*World, *Walker, Point.Position - Across))
                {
                    Movement.StopMovementImmediately();
                    Movement.MaxWalkSpeed = bStreetSurvey ? 360.0f : 260.0f;
                    WalkedDistance = 0.0;
                    VaidyaPavementSamples = 0;
                    LastPosition = Walker->GetActorLocation();
                    AdvancePoint(Now);
                }
                else
                {
                    Test.AddError(FString::Printf(TEXT("No clear starting ground for %s."), *Leg.Name));
                    AdvanceLeg();
                }
                return false;
            }

            const FVector Position = Walker->GetActorLocation();
            WalkedDistance += FVector::Dist2D(LastPosition, Position);
            LastPosition = Position;
            const FVector Delta = Point.Position - Position;
            const double Distance = Delta.Size2D();
            if (PanStart >= 0.0 || (Distance <= 65.0 && Movement.IsMovingOnGround()))
            {
                Movement.StopMovementImmediately();
                if (Point.bCheckVaidyaSurface && PanStart < 0.0 && IsOnVaidyaSurface(*World, *Walker, false))
                {
                    ++VaidyaPavementSamples;
                }
                if (!Point.Photo.IsEmpty() && !CaptureView(*Player, Leg, Point.Photo, Now))
                {
                    return false;
                }
                if (PointIndex == Leg.Points.Num() - 1)
                {
                    if (Leg.VaidyaRouteLength > 0.0)
                    {
                        Test.TestTrue(TEXT("Omkar walked the connected Vaidya leg at normal gameplay scale"),
                            WalkedDistance >= Leg.VaidyaRouteLength * 0.85);
                        Test.TestTrue(FString::Printf(TEXT("The walk touched Vaidya's raised collision pavement at %d exterior waypoints"),
                            VaidyaPavementSamples), VaidyaPavementSamples >= 2);
                    }
                    if (Leg.BandraExtensionLength > 0.0)
                    {
                        Test.TestTrue(TEXT("Omkar walked the Bandra extension at gameplay scale"),
                            WalkedDistance >= Leg.BandraExtensionLength * 0.85);
                    }
                    Test.AddInfo(FString::Printf(TEXT("Walked %.1f m in %s without repositioning between its waypoints."),
                        WalkedDistance / 100.0, *Leg.Name));
                    AdvanceLeg();
                }
                else
                {
                    AdvancePoint(Now);
                }
                return false;
            }

            if (Distance < BestDistance - 20.0)
            {
                BestDistance = Distance;
                LastProgressAt = Now;
            }
            const double BlockedSeconds = Now - LastProgressAt;
            if (BlockedSeconds > 5.0 || Delta.Z > 200.0)
            {
                Test.AddError(FString::Printf(TEXT("%s stalled or lost ground at waypoint %d, %.1f m short, near %s."),
                    *Leg.Name, PointIndex, Distance / 100.0, *Position.ToCompactString()));
                AdvanceLeg();
                return false;
            }
            FVector Direction = Delta.GetSafeNormal2D();
            Player->SetControlRotation(FRotator(-12.0, Direction.Rotation().Yaw, 0.0));
            if (BlockedSeconds > 1.0)
            {
                // Try passing on either side without changing capsule or traffic collision.
                Direction = Direction.RotateAngleAxis(BlockedSeconds < 2.5 ? 52.0 : -52.0, FVector::UpVector);
            }
            // Slow the walking input near each survey waypoint so an accelerated world tick
            // cannot send the character past it before the arrival check can run.
            const float Input = static_cast<float>(FMath::GetMappedRangeValueClamped(
                FVector2D(65.0, 220.0), FVector2D(0.25, 1.0), Distance));
            Walker->AddMovementInput(Direction, Input);
            return false;
        }

    private:
        bool BuildDistrictRoute(UWorld& World)
        {
            const TActorIterator<ARanwarTraffic> Traffic(&World);
            if (!Traffic)
            {
                Test.AddError(TEXT("The map needs its registered roads for a district walk."));
                return false;
            }
            const auto Add = [this](const FString& Name, const TArray<FVector>& Points)
            {
                return AppendSurveyPath(Test, Legs, Name, Points);
            };
            bool bValid = true;
            if (SelectedRoad == DistrictCoreSurvey)
            {
                bValid = BuildRoute(World);
                const TCHAR* CoreNames[] = {TEXT("Hill Road westbound"), TEXT("St Peter's Road"), TEXT("Waroda Road east"),
                    TEXT("Waroda Road west")};
                if (!Test.TestEqual(TEXT("The core walk has all four main road routes"), Traffic->GetRoads().Num(),
                    static_cast<int32>(UE_ARRAY_COUNT(CoreNames))))
                {
                    return false;
                }
                for (int32 Index = 0; Index < UE_ARRAY_COUNT(CoreNames); ++Index)
                {
                    bValid &= Add(CoreNames[Index], Traffic->GetRoads()[Index].Points);
                }
                bValid &= Add(TEXT("Hill Road eastbound"), Traffic->GetHillRoadEastbound().Points);
                bValid &= Add(TEXT("Hill Road western exit"), Traffic->GetHillRoadWestExit().Points);
                bValid &= Add(TEXT("Bazar Road approach"), {FromGameMetres(155.67, -477.46),
                    FromGameMetres(145.62, -510.93), FromGameMetres(143.48, -548.0)});
            }
            else if (SelectedRoad == DistrictBandraSurvey)
            {
                FWalkaroundLeg Hill;
                if (!BuildBandraSurvey(Test, World, **Traffic, Hill))
                {
                    return false;
                }
                Legs.Add(MoveTemp(Hill));
                for (const FRanwarTrafficRoad& Road : Traffic->GetBandraJunctionRoads())
                {
                    bValid &= Add(Road.Name, Road.Points);
                }
            }
            else if (SelectedRoad == DistrictLocalSurvey)
            {
                // These rendered paths are outside the traffic graph. Survey the accessible portions in game coordinates.
                const auto At = [](double X, double Z) { return FromGameMetres(X, Z); };
                bValid &= Add(TEXT("St Roque Road"), {At(219.83, -118.22), At(224.00, 4.85), At(224.63, 41.89),
                    At(226.45, 47.06), At(231.16, 51.87), At(238.58, 53.99), At(318.37, 47.92)});
                bValid &= Add(TEXT("Rebello Road"), {At(342.09, 16.94), At(333.34, 7.11), At(220.28, -118.40)});
                bValid &= Add(TEXT("Veronica Street"), {At(110.14, -121.63), At(219.11, -118.94)});
                bValid &= Add(TEXT("Veronica Street"), {At(69.02, -76.10), At(96.47, -72.88), At(101.65, -74.70),
                    At(104.53, -78.07), At(105.49, -86.70), At(107.13, -101.16), At(108.18, -110.52), At(109.36, -120.95)});
                bValid &= Add(TEXT("St. Paul Road"), {At(-14.55, 67.52), At(-31.78, 71.87), At(-43.62, 73.62),
                    At(-55.79, 78.30), At(-95.59, 78.49), At(-106.39, 82.98), At(-125.65, 91.83), At(-133.72, 92.50),
                    At(-143.99, 91.46), At(-180.21, 78.74)});
                bValid &= Add(TEXT("Chimbai Road"), {At(-56.08, 78.94), At(-58.58, 84.39), At(-55.90, 88.80),
                    At(-56.00, 89.70), At(-57.00, 90.30), At(-62.46, 92.84), At(-81.42, 134.16),
                    At(-106.13, 147.34), At(-115.18, 149.04)});
                bValid &= Add(TEXT("Manuel Gonsalves Road"), {At(-162.34, -422.14), At(-132.29, -422.27),
                    At(-55.27, -422.60), At(-44.99, -422.64), At(-4.94, -422.81)});
                bValid &= Add(TEXT("Manuel Gonsalves Road"), {At(-4.29, -416.70), At(-45.18, -416.45),
                    At(-55.33, -416.39), At(-132.19, -415.92), At(-168.36, -415.69)});
                bValid &= Add(TEXT("St. Andrews Road"), {At(-151.27, -87.79), At(-107.74, -84.35), At(-105.68, -84.19),
                    At(-5.43, -77.56)});
                bValid &= Add(TEXT("Somnath Lane"), {At(5.12, -183.10), At(-69.18, -195.15), At(-82.05, -196.36),
                    At(-102.62, -198.28), At(-117.77, -199.22), At(-137.25, -200.65)});
            }
            else if (SelectedRoad == DistrictSideStreetsSurvey)
            {
                // The additional open street sections have asphalt and capsule clearance in the exported map.
                const auto At = [](double X, double Z) { return FromGameMetres(X, Z); };
                bValid &= Add(TEXT("St Roque connection"), {At(223.30, 4.85), At(195.80, 4.75), At(166.44, 4.88),
                    At(149.15, 4.96), At(106.39, 5.18), At(106.37, 3.74)});
                // OSM way 31217233 ends at the surface approach. Its lower-layer continuation
                // crosses the mapped house block and is checked separately by the site cameras.
                bValid &= Add(TEXT("St Roque connection - surface approach"), {At(105.08, 0.10),
                    At(105.18, -2.10), At(105.26, -4.50), At(105.81, -8.30), At(106.20, -11.11)});
                bValid &= Add(TEXT("Local road 31201838"), {At(-4.49, -578.21), At(29.87, -578.24), At(56.49, -578.27)});
                bValid &= Add(TEXT("Local road 31214151"), {At(180.93, 119.60), At(120.80, 117.33), At(117.54, 117.32),
                    At(99.64, 117.31), At(95.57, 119.40), At(93.23, 124.95), At(86.40, 155.42)});
                bValid &= Add(TEXT("Local road 31938654"), {At(218.37, -198.56), At(226.14, -223.64)});
                bValid &= Add(TEXT("Local road 437250545"), {At(152.19, -217.36), At(145.54, -179.07)});
                bValid &= Add(TEXT("Hill Road residential spur"), {At(3.20, -350.36), At(-79.75, -357.11)});
                bValid &= Add(TEXT("Hill Road residential connection"), {At(3.54, 4.92), At(68.32, 19.36),
                    At(71.02, 25.82), At(71.02, 29.89), At(72.69, 33.04), At(74.35, 33.30)});
                bValid &= Add(TEXT("Local road 1236536845"), {At(193.83, -201.92), At(187.12, -166.12)});
                bValid &= Add(TEXT("Local road 1421601970"), {At(117.54, 117.32), At(116.95, 84.93),
                    At(110.44, 74.20), At(96.35, 66.58)});
                bValid &= Add(TEXT("Waroda residential connection"), {At(103.24, -267.54), At(140.89, -254.16),
                    At(159.56, -282.66)});
                bValid &= Add(TEXT("Local shared street 1472015931"), {At(249.89, -254.23), At(254.72, -268.97),
                    At(255.21, -271.41), At(255.21, -273.59), At(252.62, -283.01)});
            }
            else if (SelectedRoad == DistrictEntrancesSurvey)
            {
                // The offset crossing goes through the strip previously occupied by the fence plinth.
                const double Heading = FMath::DegreesToRadians(293.7);
                const FVector Gate = FromGameMetres(307.07, -451.13);
                const FVector Along = FromGameMetres(FMath::Cos(Heading), -FMath::Sin(Heading));
                const FVector Outside = FromGameMetres(-FMath::Sin(Heading), -FMath::Cos(Heading));
                const FVector Opening = Gate - Along * 1.15;
                bValid &= Add(TEXT("Vaidya Playground gate"), {Opening + Outside * 2.8, Opening, Opening - Outside * 2.8});
            }
            else
            {
                const bool bTrunkGroup = SelectedRoad == DistrictVaidyaSurvey;
                for (const FRanwarTrafficRoad& Road : Traffic->GetVaidyaRoads())
                {
                    const bool bTrunkRoad = Road.Name.StartsWith(TEXT("General")) || Road.Name.StartsWith(TEXT("Vaidya"));
                    if (bTrunkRoad == bTrunkGroup)
                    {
                        bValid &= Add(Road.Name, OpenVaidyaSurveyPath(Road.Points));
                    }
                }
                if (!bTrunkGroup)
                {
                    for (const FRanwarTrafficRoad& Path : Traffic->GetVaidyaFootways())
                    {
                        bValid &= Add(Path.Name, Path.Points);
                    }
                }
            }
            return Test.TestTrue(TEXT("The district walk has usable registered routes"), bValid && !Legs.IsEmpty());
        }

        bool BuildRoute(UWorld& World)
        {
            const TActorIterator<ARanwarTraffic> Traffic(&World);
            if (!Traffic || Traffic->GetMapFootway().Num() < 3 || Traffic->GetRoads().Num() < 3)
            {
                Test.AddError(TEXT("Ranwar v1 needs its registered Nagrana footway and road network."));
                return false;
            }
            const TArray<FVector>& NagranaFootway = Traffic->GetMapFootway();
            FWalkaroundLeg& Lane = Legs.AddDefaulted_GetRef();
            Lane.Name = TEXT("Nagrana Lane from Hill Road to Waroda Road");
            const FVector HillOut = (NagranaFootway.Last() - NagranaFootway[NagranaFootway.Num() - 2]).GetSafeNormal2D();
            const FVector WarodaOut = (NagranaFootway[0] - NagranaFootway[1]).GetSafeNormal2D();
            Lane.Points.Add({NagranaFootway.Last() + HillOut * 200.0});
            for (int32 Index = NagranaFootway.Num() - 1; Index >= 0; --Index)
            {
                const TCHAR* Photo = nullptr;
                if (Index == NagranaFootway.Num() - 1)
                {
                    Photo = TEXT("01-Nagrana-Hill-Road-mouth");
                }
                else if (Index == NagranaFootway.Num() / 2)
                {
                    Photo = TEXT("02-Nagrana-Lane");
                }
                else if (Index == 0)
                {
                    Photo = TEXT("03-Nagrana-Waroda-Road-mouth");
                }
                Lane.Points.Add({NagranaFootway[Index], Photo});
            }
            Lane.Points.Add({NagranaFootway[0] + WarodaOut * 200.0});

            const TArray<FRanwarTrafficRoad>& Roads = Traffic->GetRoads();
            return AddJunction(Roads[0], Roads[1], TEXT("Hill Road and St Peter's Road"), TEXT("04-Hill-Road-St-Peters-junction"))
                && AddJunction(Roads[1], Roads[2], TEXT("St Peter's Road and Waroda Road"), TEXT("05-St-Peters-Waroda-junction"));
        }

        bool AddJunction(const FRanwarTrafficRoad& Incoming, const FRanwarTrafficRoad& Outgoing,
            const TCHAR* Name, const TCHAR* Photo)
        {
            if (Incoming.Points.Num() < 2 || Outgoing.Points.Num() < 2
                || !Incoming.Points.Last().Equals(Outgoing.Points[0], 25.0))
            {
                Test.AddError(FString::Printf(TEXT("The registered road endpoints do not meet at %s."), Name));
                return false;
            }
            const FVector Corner = Incoming.Points.Last();
            const FVector Start = Corner + (Incoming.Points[Incoming.Points.Num() - 2] - Corner).GetSafeNormal2D() * 650.0;
            const FVector End = Corner + (Outgoing.Points[1] - Corner).GetSafeNormal2D() * 650.0;
            Legs.Add({Name, {{Start}, {Corner, Photo}, {End}}});
            return true;
        }

        bool CaptureView(APlayerController& Player, const FWalkaroundLeg& Leg, const FString& Photo, double Now)
        {
            if (!Screenshot.IsEmpty())
            {
                if (FScreenshotRequest::IsScreenshotRequested() && Now - PanStart < 5.0)
                {
                    return false;
                }
                Test.TestTrue(FString::Printf(TEXT("Captured %s"), *Photo), FPaths::FileExists(Screenshot));
                return true;
            }
            if (PanStart < 0.0)
            {
                PanStart = Now;
            }
            const FVector Along = Leg.Points[PointIndex + 1].Position - Leg.Points[PointIndex - 1].Position;
            const double Alpha = FMath::Clamp((Now - PanStart) / 0.9, 0.0, 1.0);
            Player.SetControlRotation(FRotator(-11.0, Along.Rotation().Yaw + FMath::Lerp(-32.0, 14.0, Alpha), 0.0));
            if (Now - PanStart >= 1.1)
            {
                Screenshot = FPaths::Combine(FPaths::ScreenShotDir(), Photo + TEXT(".png"));
                if (!Test.TestFalse(TEXT("The walkaround screenshot path must start empty"), FPaths::FileExists(Screenshot)))
                {
                    return true;
                }
                FScreenshotRequest::RequestScreenshot(Screenshot, true, false);
            }
            return false;
        }

        void AdvancePoint(double Now)
        {
            ++PointIndex;
            BestDistance = TNumericLimits<double>::Max();
            LastProgressAt = Now;
            PanStart = -1.0;
            Screenshot.Reset();
        }

        void AdvanceLeg()
        {
            ++LegIndex;
            PointIndex = 0;
        }

        void RestoreSurveyClock()
        {
            if (AWorldSettings* Settings = SurveySettings.Get())
            {
                Settings->SetTimeDilation(OriginalDilation);
            }
            SurveySettings.Reset();
        }

        FAutomationTestBase& Test;
        const bool bStreetSurvey;
        const int32 SelectedRoad;
        const double Deadline;
        TArray<FWalkaroundLeg> Legs;
        TWeakObjectPtr<AWorldSettings> SurveySettings;
        float OriginalDilation = 1.0f;
        FVector LastPosition = FVector::ZeroVector;
        FString Screenshot;
        int32 LegIndex = 0;
        int32 PointIndex = 0;
        int32 VaidyaPavementSamples = 0;
        float OriginalSpeed = 0.0f;
        double WalkedDistance = 0.0;
        double BestDistance = TNumericLimits<double>::Max();
        double LastProgressAt = 0.0;
        double PanStart = -1.0;
    };

    void DriveInput(APlayerController& Player, float Throttle, float Steer)
    {
        const auto Send = [&Player](const FKey& Key, float Value)
        {
            FInputAxisProperties Axis;
            if (Value != 0.0f && Player.PlayerInput && Player.PlayerInput->GetAxisProperties(Key, Axis))
            {
                const float Magnitude = FMath::Clamp(FMath::Abs(Value) / FMath::Max(Axis.Sensitivity, 0.01f), 0.0f, 1.0f);
                Value = FMath::Lerp(Axis.DeadZone, 1.0f, FMath::Pow(Magnitude, 1.0f / FMath::Max(Axis.Exponent, 0.01f)))
                    * FMath::Sign(Value) * (Axis.bInvert ? -1.0f : 1.0f);
            }
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key,
                Value, Player.GetWorld()->GetDeltaSeconds(), 1, 0));
        };
        Send(EKeys::Gamepad_LeftY, Throttle);
        Send(EKeys::Gamepad_LeftX, Steer);
    }

    class FCheckRanwarVehicleCrash final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarVehicleCrash(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            const double Now = FPlatformTime::Seconds();
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("No qualifying crash occurred in the time limit."));
                Finish(Player);
                return true;
            }
            if (!Player || !Player->IsLocalController())
            {
                return false;
            }
            if (!Car.IsValid())
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Walker)
                {
                    return false;
                }
                Entry = Walker->GetActorTransform();
                const FVector Start = Walker->GetActorLocation() + FVector(0.0, 0.0, 6000.0);
                Floor = SpawnBox(*World, Start + FVector(1450.0, 0.0, -40.0), FVector(2300.0, 400.0, 40.0));
                Wall = SpawnBox(*World, Start + FVector(2700.0, 0.0, 130.0), FVector(35.0, 350.0, 130.0));
                Car = World->SpawnActor<ARanwarVehicle>(Start + FVector(0.0, 0.0, 300.0), FRotator::ZeroRotator);
                if (!Test.TestTrue(TEXT("Omkar can enter the normal taxi on the isolated test road"),
                    Floor.IsValid() && Wall.IsValid() && Car.IsValid() && Car->PlaceOnGround(Start, FRotator::ZeroRotator)
                    && PlaceWalkerOnClearGround(*World, *Walker, Start + FVector(0.0, 155.0, 0.0)) && Car->TryEnter(Walker)))
                {
                    Walker->SetActorTransform(Entry, false, nullptr, ETeleportType::TeleportPhysics);
                    Finish(Player);
                    return true;
                }
                return false;
            }
            if (Car->GetCondition() < 99.0f)
            {
                if (FApp::CanEverRender())
                {
                    const auto* DamageMesh = Car->FindComponentByClass<UProceduralMeshComponent>();
                    Test.TestTrue(TEXT("A qualifying crash produces a dent mesh with collision disabled"),
                        DamageMesh && DamageMesh->GetNumSections() > 0
                        && DamageMesh->GetCollisionEnabled() == ECollisionEnabled::NoCollision);
                }
                else
                {
                    Test.AddInfo(TEXT("NullRHI discards cooked static mesh render buffers. Visual denting requires a rendered run."));
                }
                Test.TestTrue(TEXT("The taxi stays on the approach side of the barrier and takes a substantial hit"),
                    Car->GetActorLocation().X < Wall->GetActorLocation().X - 180.0 && Car->GetCondition() < 80.0f);
                Test.AddInfo(FString::Printf(TEXT("Peak approach %.1f km/h, remaining condition %.1f%%."),
                    PeakKph, Car->GetCondition()));
                Finish(Player);
                return true;
            }
            PeakKph = FMath::Max(PeakKph, Car->GetSpeedKph());
            DriveInput(*Player, 1.0f, 0.0f);
            return false;
        }

    private:
        static AActor* SpawnBox(UWorld& World, const FVector& Position, const FVector& Extent)
        {
            AActor* Actor = World.SpawnActor<AActor>();
            if (Actor)
            {
                UBoxComponent* Box = NewObject<UBoxComponent>(Actor);
                Actor->SetRootComponent(Box);
                Box->SetBoxExtent(Extent);
                Box->SetCollisionProfileName(TEXT("BlockAll"));
                Box->SetWorldLocation(Position);
                Box->RegisterComponent();
            }
            return Actor;
        }

        void Finish(APlayerController* Player)
        {
            if (Player && Car.IsValid())
            {
                DriveInput(*Player, 0.0f, 0.0f);
                Car->ExitDriver();
                if (ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn()))
                {
                    Walker->SetActorTransform(Entry, false, nullptr, ETeleportType::TeleportPhysics);
                }
            }
            for (AActor* Actor : {static_cast<AActor*>(Car.Get()), Floor.Get(), Wall.Get()})
            {
                if (Actor)
                {
                    Actor->Destroy();
                }
            }
        }

        FAutomationTestBase& Test;
        TWeakObjectPtr<ARanwarVehicle> Car;
        TWeakObjectPtr<AActor> Floor;
        TWeakObjectPtr<AActor> Wall;
        FTransform Entry;
        double PeakKph = 0.0;
        double Deadline = FPlatformTime::Seconds() + 180.0;
    };

    class FCheckCargoRickshaw final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckCargoRickshaw(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 70.0) {}

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (Now >= Deadline)
            {
                Test.AddError(FString::Printf(TEXT("The cargo rickshaw check timed out at stage %d."),
                    static_cast<int32>(Stage)));
                return true;
            }
            if (!Player || !Player->GetPawn())
            {
                return false;
            }
            if (Stage == EStage::Setup)
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Walker)
                {
                    return false;
                }
                const TActorIterator<ARanwarRoute> Route(World);
                for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
                {
                    if (It->IsCargoRickshaw())
                    {
                        Cargo = *It;
                        break;
                    }
                }
                if (!Test.TestTrue(TEXT("Wanton House has a native cargo bay and a parked cargo rickshaw"),
                    Route && Route->HasCargoRickshawBay() && Cargo.IsValid()))
                {
                    return true;
                }
                ARanwarVehicle& Vehicle = *Cargo.Get();
                Origin = Vehicle.GetActorLocation();
                Test.TestTrue(TEXT("The green cargo rickshaw is beside Wanton House on Hill Road"),
                    FVector::DistSquared2D(Origin, FVector(-2170.0, -1110.0, 0.0)) <= FMath::Square(12.0));
                Test.TestTrue(TEXT("The cargo cab has its wiper and no passenger fare meter"),
                    Vehicle.HasWindshieldWipers() && !Vehicle.HasFareMeter());
                const UStaticMesh* Body = Vehicle.GetVehicleMesh()->GetStaticMesh();
                if (!Test.TestTrue(TEXT("The cargo rickshaw uses its full-detail playable body"),
                    Body && Body->GetFName() == FName(TEXT("CargoRickshawBody"))
                        && Body->GetNumTriangles(0) > 55000 && Body->GetNumLODs() >= 2))
                {
                    return true;
                }
                const FTransform Frame = Vehicle.GetVehicleMesh()->GetComponentTransform();
                if (!Test.TestTrue(TEXT("Omkar can stand behind the parked cargo rickshaw"),
                    PlaceWalkerOnClearGround(*World, *Walker, Frame.TransformPosition(FVector(-272.0, 12.0, 0.0)))))
                {
                    return true;
                }
                for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
                {
                    if (!It->IsCargoRickshaw() && It->HasFareMeter())
                    {
                        Test.TestFalse(TEXT("Passenger fare vehicles have no cargo transfer"), It->TryTransferCargo(*Walker));
                    }
                }
                Camera = World->SpawnActor<ACameraActor>();
                if (!Test.TestTrue(TEXT("The parked cargo capture camera exists"), Camera.IsValid()))
                {
                    return true;
                }
                AimCamera(Vehicle, FVector(288.0, 471.0, 234.0), FVector(-10.0, 0.0, 134.0), 61.0f);
                Player->SetViewTarget(Camera.Get());
                ReadyAt = Now + 1.1;
                Stage = EStage::Parked;
                return false;
            }

            ARanwarVehicle* Vehicle = Cargo.Get();
            if (!Test.TestNotNull(TEXT("The spawned cargo rickshaw is still present"), Vehicle))
            {
                return true;
            }
            switch (Stage)
            {
            case EStage::Parked:
                if (Now < ReadyAt)
                {
                    break;
                }
                if (Capture(TEXT("Cargo-Rickshaw-Wanton-House")))
                {
                    ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                    if (!Test.TestTrue(TEXT("The rear gives an on-foot tailgate prompt"),
                        Walker && Vehicle->CanUseCargoRear(*Walker) && !Walker->GetInteractionPrompt().IsEmpty()))
                    {
                        return true;
                    }
                    Test.TestFalse(TEXT("Cargo transfer requires an open tailgate"), Vehicle->TryTransferCargo(*Walker));
                    Tap(*Player, EKeys::E);
                    AimCamera(*Vehicle, FVector(-489.0, 230.0, 222.0), FVector(-100.0, 0.0, 118.0), 57.0f);
                    ReadyAt = Now + 0.70;
                    Stage = EStage::RearLoaded;
                }
                break;
            case EStage::RearLoaded:
                if (Now >= ReadyAt && Vehicle->IsCargoTailgateOpen() && Capture(TEXT("Cargo-Rickshaw-Rear-Loaded")))
                {
                    ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                    if (!Test.TestNotNull(TEXT("Omkar remains on foot behind the open tailgate"), Walker))
                    {
                        return true;
                    }
                    Test.TestTrue(TEXT("The open tailgate keeps the initial secured load visible"), Vehicle->IsCargoLoaded());
                    Test.TestFalse(TEXT("Omkar cannot board with the tailgate down"), Vehicle->CanEnter(Walker));
                    Tap(*Player, EKeys::F);
                    Stage = EStage::RearEmpty;
                }
                break;
            case EStage::RearEmpty:
                if (!Vehicle->IsCargoLoaded() && Capture(TEXT("Cargo-Rickshaw-Rear-Empty")))
                {
                    Tap(*Player, EKeys::F);
                    Stage = EStage::Reload;
                }
                break;
            case EStage::Reload:
                if (Vehicle->IsCargoLoaded())
                {
                    Tap(*Player, EKeys::E);
                    AimCamera(*Vehicle, FVector(37.0, -42.0, 133.0), FVector(112.0, 12.0, 100.0), 88.0f);
                    ReadyAt = Now + 0.6;
                    Stage = EStage::Cabin;
                }
                break;
            case EStage::Cabin:
                if (Now >= ReadyAt && Vehicle->IsCargoTailgateClosed() && Capture(TEXT("Cargo-Rickshaw-Cabin")))
                {
                    ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                    const FTransform Frame = Vehicle->GetVehicleMesh()->GetComponentTransform();
                    const FVector Curbside = Frame.TransformPosition(FVector(44.0, -146.0, 0.0));
                    const FVector Roadside = Frame.TransformPosition(FVector(44.0, 147.0, 0.0));
                    if (!Test.TestTrue(TEXT("Omkar can stand beside the cab once the load is secured"),
                        Walker && (PlaceWalkerOnClearGround(*World, *Walker, Curbside)
                            || PlaceWalkerOnClearGround(*World, *Walker, Roadside))))
                    {
                        return true;
                    }
                    Player->SetViewTarget(Walker);
                    Camera->Destroy();
                    ReadyAt = Now + 0.3;
                    Stage = EStage::CabApproach;
                }
                break;
            case EStage::CabApproach:
                if (Now >= ReadyAt)
                {
                    Tap(*Player, EKeys::E);
                    ReadyAt = Now + 1.0;
                    Stage = EStage::Board;
                }
                break;
            case EStage::Board:
                if (Player->GetPawn() == Vehicle && Vehicle->HasDriver())
                {
                    Test.TestTrue(TEXT("The tailgate is shut and the crates are secured before driving"),
                        Vehicle->IsCargoTailgateClosed() && Vehicle->IsCargoLoaded());
                    if (const ARanwarCharacter* Driver = Vehicle->GetDriver())
                    {
                        Test.TestFalse(TEXT("Occupied cargo cannot transfer"), Vehicle->TryTransferCargo(*Driver));
                        Test.TestFalse(TEXT("Occupied cargo cannot open its tailgate"), Vehicle->TryToggleCargoTailgate(*Driver));
                    }
                    Tap(*Player, EKeys::V);
                    Stage = EStage::Drive;
                }
                else if (Now >= ReadyAt)
                {
                    Test.AddError(TEXT("Interact E could not enter the cargo rickshaw at Wanton House."));
                    return true;
                }
                break;
            case EStage::Drive:
            {
                const FVector Position = Vehicle->GetActorLocation();
                const double Progress = FVector::Dist2D(Position, Origin);
                DriveInput(*Player, 0.58f, Progress < 220.0 ? 0.12f : 0.0f);
                const auto* Fork = Cast<UStaticMeshComponent>(Vehicle->GetDefaultSubobjectByName(TEXT("VisualFork")));
                const auto* FrontWheel = Cast<UStaticMeshComponent>(Vehicle->GetDefaultSubobjectByName(TEXT("VisualFrontWheel")));
                const auto* RearWheel = Cast<UStaticMeshComponent>(Vehicle->GetDefaultSubobjectByName(TEXT("VisualRearWheel")));
                bForkSteered |= Fork && Fork->GetStaticMesh() && !Fork->GetRelativeRotation().IsNearlyZero(1.0);
                bWheelsRolled |= FrontWheel && RearWheel && FrontWheel->GetStaticMesh() && RearWheel->GetStaticMesh()
                    && !FrontWheel->GetRelativeRotation().IsNearlyZero(1.0) && !RearWheel->GetRelativeRotation().IsNearlyZero(1.0);
                const auto* Wipers = Vehicle->FindComponentByClass<URanwarVehicleWipersComponent>();
                bUsedWiper |= Wipers && Wipers->IsRunning();
                if (Progress >= 560.0 && !bDrivingCaptured)
                {
                    bDrivingCaptured = Capture(TEXT("Cargo-Rickshaw-Driving"));
                }
                if (Progress >= 1150.0 && bDrivingCaptured)
                {
                    Test.AddInfo(FString::Printf(TEXT("Drove the cargo rickshaw %.1f m from its Wanton House bay."),
                        Progress / 100.0));
                    Test.TestTrue(TEXT("The vehicle articulates its fork, three wheels and windshield wiper"),
                        bForkSteered && bWheelsRolled && bUsedWiper);
                    DriveInput(*Player, 0.0f, 0.0f);
                    Key(*Player, EKeys::SpaceBar, IE_Pressed);
                    Stage = EStage::Brake;
                }
                break;
            }
            case EStage::Brake:
                if (Vehicle->GetSpeedKph() <= 0.12)
                {
                    Key(*Player, EKeys::SpaceBar, IE_Released);
                    Tap(*Player, EKeys::E);
                    ReadyAt = Now + 1.0;
                    Stage = EStage::Exit;
                }
                break;
            case EStage::Exit:
                if (Cast<ARanwarCharacter>(Player->GetPawn()) && !Vehicle->HasDriver())
                {
                    Test.TestTrue(TEXT("The load and tailgate state remain secure after the drive and exit"),
                        Vehicle->IsCargoLoaded() && Vehicle->IsCargoTailgateClosed());
                    return true;
                }
                if (Now >= ReadyAt)
                {
                    Test.AddError(TEXT("Interact E could not exit the stopped cargo rickshaw."));
                    return true;
                }
                break;
            case EStage::Setup:
                break;
            }
            return false;
        }

    private:
        enum class EStage { Setup, Parked, RearLoaded, RearEmpty, Reload, Cabin, CabApproach, Board, Drive, Brake, Exit };

        void AimCamera(const ARanwarVehicle& Vehicle, const FVector& LocalEye, const FVector& LocalAim, float Fov)
        {
            const FTransform Frame = Vehicle.GetVehicleMesh()->GetComponentTransform();
            const FVector Eye = Frame.TransformPosition(LocalEye);
            const FVector Aim = Frame.TransformPosition(LocalAim);
            Camera->SetActorLocationAndRotation(Eye, (Aim - Eye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(Fov);
        }

        static void Key(APlayerController& Player, const FKey& Button, EInputEvent Event)
        {
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Button, Event, 0));
        }

        static void Tap(APlayerController& Player, const FKey& Button)
        {
            Key(Player, Button, IE_Pressed);
            Key(Player, Button, IE_Released);
        }

        static bool Capture(const TCHAR* Name)
        {
            const FString Path = FPaths::ScreenShotDir() / (FString(Name) + TEXT(".png"));
            if (FPaths::FileExists(Path))
            {
                return true;
            }
            if (!FScreenshotRequest::IsScreenshotRequested())
            {
                FScreenshotRequest::RequestScreenshot(Path, true, false);
            }
            return false;
        }

        FAutomationTestBase& Test;
        const double Deadline;
        TWeakObjectPtr<ARanwarVehicle> Cargo;
        TWeakObjectPtr<ACameraActor> Camera;
        FVector Origin = FVector::ZeroVector;
        EStage Stage = EStage::Setup;
        double ReadyAt = 0.0;
        bool bForkSteered = false;
        bool bWheelsRolled = false;
        bool bUsedWiper = false;
        bool bDrivingCaptured = false;
    };

    class FCheckHillBikeDivider final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckHillBikeDivider(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 80.0)
        {
        }

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            const double Now = FPlatformTime::Seconds();
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for Hill Road bike traversal."));
                return true;
            }
            if (!Player || !Player->GetPawn())
            {
                return false;
            }
            if (Index == UE_ARRAY_COUNT(Runs))
            {
                for (const FRun& Run : Runs)
                {
                    Test.TestTrue(Run.Name, FPaths::FileExists(PhotoPath(Run.Name)));
                }
                return true;
            }

            const FRun& Run = Runs[Index];
            const FVector Across = Run.Across.GetSafeNormal2D();
            ARanwarVehicle* Rider = Vehicle.Get();
            if (!Rider)
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                return Walker && !Mount(*World, *Walker, Run, Across, Now);
            }

            const FVector Position = Rider->GetActorLocation();
            const double Travel = FVector::DotProduct(Position - Run.Center, Across);
            Rise = FMath::Max(Rise, Position.Z - StartHeight);
            if (!bCaptured && Travel >= -35.0)
            {
                FScreenshotRequest::RequestScreenshot(PhotoPath(Run.Name), true, false);
                bCaptured = true;
            }
            if (!bCrossed && Travel >= 125.0)
            {
                bCrossed = true;
                Test.TestTrue(TEXT("The bike climbed the low separator"), Rise >= 3.0 && Rise <= 20.0);
                Test.TestTrue(TEXT("The bike retained full condition"), FMath::IsNearlyEqual(Rider->GetCondition(), 100.0f));
                Test.AddInfo(FString::Printf(TEXT("Crossed %s under rider input; peak chassis rise %.1f cm."), Run.Name, Rise));
            }
            DriveInput(*Player, bCrossed ? 0.0f : 0.10f, 0.0f);
            if (bCrossed && Rider->GetSpeedKph() < 2.0 && Rider->ExitDriver())
            {
                Rider->Destroy();
                Vehicle.Reset();
                ++Index;
            }
            else if (Now - StartedAt > 15.0)
            {
                Test.AddError(FString::Printf(TEXT("%s stalled at %.1f cm relative to the divider, with %.1f cm rise."),
                    Run.Name, Travel, Rise));
                return true;
            }
            return false;
        }

    private:
        struct FRun
        {
            const TCHAR* Name;
            FVector Center;
            FVector Across;
            ERanwarVehicleKind Kind;
        };

        bool Mount(UWorld& World, ARanwarCharacter& Walker, const FRun& Run, const FVector& Across, double Now)
        {
            const FVector Entry = Run.Center - Across * 220.0;
            const FRotator Heading = Across.Rotation();
            ARanwarVehicle* Rider = World.SpawnActor<ARanwarVehicle>(Entry + FVector(0.0, 0.0, 500.0), Heading);
            if (!Test.TestNotNull(TEXT("Spawned a stock bike for the crossing"), Rider))
            {
                return false;
            }
            Rider->SetVehicleKind(Run.Kind);
            if (Test.TestTrue(TEXT("The bike starts on the carriageway"), Rider->PlaceOnGround(Entry, Heading)))
            {
                const FVector Side = Rider->GetActorRightVector() * 108.0;
                for (const FVector& Stand : {Entry + Side, Entry - Side})
                {
                    if (PlaceWalkerOnClearGround(World, Walker, Stand) && Rider->TryEnter(&Walker))
                    {
                        Vehicle = Rider;
                        StartHeight = Rider->GetActorLocation().Z;
                        Rise = 0.0;
                        StartedAt = Now;
                        bCrossed = bCaptured = false;
                        return true;
                    }
                }
            }
            Rider->Destroy();
            Test.AddError(FString::Printf(TEXT("Could not mount the bike near %s."), Run.Name));
            return false;
        }

        static FString PhotoPath(const TCHAR* Name)
        {
            return FPaths::Combine(FPaths::ScreenShotDir(), FString(Name) + TEXT(".png"));
        }

        const FRun Runs[3] = {
            {TEXT("Bike-113-Hill-Road"), {-3300.0, -525.0, 0.0}, {-0.034, 1.0, 0.0}, ERanwarVehicleKind::Motorcycle},
            {TEXT("Bike-Eastern-Hill-Strip"), {5000.0, 32.6, 0.0}, {-0.084, 1.0, 0.0}, ERanwarVehicleKind::Motorcycle},
            {TEXT("Scooter-St-Andrews-Bend"), {-12000.0, -144.3, 0.0}, {0.15, 1.0, 0.0}, ERanwarVehicleKind::Scooter},
        };
        FAutomationTestBase& Test;
        const double Deadline;
        TWeakObjectPtr<ARanwarVehicle> Vehicle;
        double StartHeight = 0.0;
        double Rise = 0.0;
        double StartedAt = 0.0;
        int32 Index = 0;
        bool bCrossed = false;
        bool bCaptured = false;
    };

    class FCheckHillBusWalk final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckHillBusWalk(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 100.0)
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for the Hill Road bus interior walk."));
                return true;
            }
            if (!Walker)
            {
                return false;
            }
            ARanwarBus* StopBus = FindSingleDeckCoach(*World);
            if (!Test.TestNotNull(TEXT("Found the active BEST stop coach"), StopBus))
            {
                return true;
            }
            ARanwarBus& Bus = *StopBus;
            UCharacterMovementComponent& Movement = *Walker->GetCharacterMovement();
            if (StartedAt == 0.0)
            {
                if (!Test.TestTrue(TEXT("The curb beside the door has room for the player"),
                    PlaceWalkerOnClearGround(*World, *Walker, Bus.GetBoardingPoint())))
                {
                    return true;
                }
                Movement.StopMovementImmediately();
                Movement.MaxWalkSpeed = 132.0f;
                StartedAt = Now;
                return false;
            }
            constexpr int32 ExitPoint = 3;
            if (Point > ExitPoint)
            {
                Test.TestTrue(TEXT("The player walked out through the bus doorway"), !Bus.IsPassenger(*Walker));
                Test.TestTrue(TEXT("Captured the walk inside the BEST coach"), FPaths::FileExists(PhotoPath()));
                Test.AddInfo(TEXT("Walked through the curbside door, down the aisle to the rear rows, and back out."));
                return true;
            }
            const FTransform CoachFrame = Bus.GetActorTransform();
            const FVector Local = CoachFrame.InverseTransformPosition(Walker->GetActorLocation());
            const double DoorX = CoachFrame.InverseTransformPosition(Bus.GetBoardingPoint()).X;
            const FVector Destination = Point == ExitPoint ? Bus.GetBoardingPoint()
                : CoachFrame.TransformPosition(FVector(Point == 1 ? -330.0 : DoorX, 0.0, 0.0));
            const FVector Delta = Destination - Walker->GetActorLocation();
            if (Point == 2 && !bCaptured && Local.X >= -245.0)
            {
                FScreenshotRequest::RequestScreenshot(PhotoPath(), true, false);
                bCaptured = true;
            }
            if (Delta.Size2D() <= 10.0 && Movement.IsMovingOnGround())
            {
                Movement.StopMovementImmediately();
                if (Point < ExitPoint)
                {
                    const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(Walker->GetMovementBaseObject());
                    Test.TestTrue(TEXT("The visible player character is supported by the coach floor"),
                        Bus.IsPassenger(*Walker) && Base && Base->GetOwner() == &Bus && Player->GetViewTarget() == Walker
                            && Walker->GetActorEnableCollision() && !Walker->IsHidden());
                }
                ++Point;
                StartedAt = Now;
                return false;
            }
            if (Now - StartedAt > 12.0)
            {
                Test.AddError(FString::Printf(TEXT("The bus walk stalled at target %d near coach-local %s."),
                    Point + 1, *Local.ToCompactString()));
                return true;
            }
            const FVector Along = Delta.GetSafeNormal2D();
            Player->SetControlRotation(Along.Rotation());
            Walker->AddMovementInput(Along);
            return false;
        }

    private:
        static FString PhotoPath()
        {
            return FPaths::Combine(FPaths::ScreenShotDir(), TEXT("Hill-Road-BEST-Bus-Interior.png"));
        }

        FAutomationTestBase& Test;
        const double Deadline;
        double StartedAt = 0.0;
        int32 Point = 0;
        bool bCaptured = false;
    };

    class FCheckHillBusDrive final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckHillBusDrive(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 240.0)
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            const bool bTakingPhoto = Stage == EStage::ParkedPhoto || Stage == EStage::DoorPhoto || Stage == EStage::DetailPhoto;
            const double StageLimit = bTakingPhoto || Stage == EStage::Forward ? 60.0 : 28.0;
            if (Now >= Deadline || (StageAt > 0.0 && Now - StageAt > StageLimit))
            {
                if (Player && Driver.IsValid() && Player->GetPawn() == Driver.Get())
                {
                    DriveInput(*Player, 0.0f, 0.0f);
                }
                Test.AddError(FString::Printf(TEXT("BEST drive stalled at stage %d, waypoint %d, coach %s."),
                    static_cast<int32>(Stage), Waypoint, Bus.IsValid() ? *Bus->GetActorLocation().ToCompactString() : TEXT("unavailable")));
                return true;
            }
            if (!Player || !Player->GetPawn())
            {
                return false;
            }
            if (!Bus.IsValid())
            {
                ARanwarCharacter* OnFoot = Cast<ARanwarCharacter>(Player->GetPawn());
                return OnFoot && !Start(*World, *Player, *OnFoot, Now);
            }
            if (!Test.TestTrue(TEXT("The original Omkar pawn remains available"), Walker.IsValid()))
            {
                return true;
            }
            switch (Stage)
            {
            case EStage::ParkedPhoto:
                if (Now - StageAt >= 0.5 && !bParkedCaptured)
                {
                    Capture(TEXT("Hill-Road-BEST-Bus-Parked"));
                    bParkedCaptured = true;
                }
                if (FPaths::FileExists(PhotoPath(TEXT("Hill-Road-BEST-Bus-Parked"))))
                {
                    const FTransform Frame = Bus->GetActorTransform();
                    const double DoorX = Frame.InverseTransformPosition(Bus->GetBoardingPoint()).X;
                    SetCoachPhotoView(FVector(DoorX + 133.0, -390.0, 192.0), FVector(DoorX, -91.0, 113.0), 60.0f);
                    AdvanceTo(EStage::DoorPhoto, Now);
                }
                break;
            case EStage::DoorPhoto:
                if (Now - StageAt >= 0.5 && !bDoorCaptured)
                {
                    Capture(TEXT("Hill-Road-BEST-Bus-Boarding-Steps"));
                    bDoorCaptured = true;
                }
                if (FPaths::FileExists(PhotoPath(TEXT("Hill-Road-BEST-Bus-Boarding-Steps"))))
                {
                    SetCoachPhotoView(DetailViews[0].Eye, DetailViews[0].Aim, DetailViews[0].FieldOfView);
                    AdvanceTo(EStage::DetailPhoto, Now);
                }
                break;
            case EStage::DetailPhoto:
            {
                const TCHAR* Name = DetailViews[DetailViewIndex].Name;
                if (Now - StageAt >= 0.5 && !bDetailPhotoRequested)
                {
                    Capture(Name);
                    bDetailPhotoRequested = true;
                }
                if (!FPaths::FileExists(PhotoPath(Name)))
                {
                    break;
                }
                ++DetailViewIndex;
                if (DetailViewIndex == UE_ARRAY_COUNT(DetailViews))
                {
                    Player->SetViewTarget(Walker.Get());
                    OverviewCamera->Destroy();
                    AdvanceTo(EStage::Board, Now);
                }
                else
                {
                    const FCoachDetailView& View = DetailViews[DetailViewIndex];
                    SetCoachPhotoView(View.Eye, View.Aim, View.FieldOfView);
                    bDetailPhotoRequested = false;
                    AdvanceTo(EStage::DetailPhoto, Now);
                }
                break;
            }
            case EStage::Board:
                if (WalkTo(*Player, DoorInside()))
                {
                    if (!Test.TestTrue(TEXT("Omkar walks up the curbside steps onto the original coach floor"), OnCoachFloor()))
                    {
                        return true;
                    }
                    AdvanceTo(EStage::Cab, Now);
                }
                break;
            case EStage::Cab:
                if (WalkTo(*Player, Bus->GetActorTransform().TransformPosition(FVector(365.0, 14.0, 90.0)), 6.0))
                {
                    if (!Test.TestTrue(TEXT("The steering position offers the BEST driving prompt"),
                        Bus->GetPrompt(*Walker.Get()).ToString().Contains(TEXT("Drive"), ESearchCase::IgnoreCase)))
                    {
                        return true;
                    }
                    TapKey(*Player, EKeys::E);
                    AdvanceTo(EStage::Possess, Now);
                }
                break;
            case EStage::Possess:
                if (ARanwarVehicle* Proxy = Cast<ARanwarVehicle>(Player->GetPawn()))
                {
                    if (!Test.TestTrue(TEXT("The interaction seats Omkar and switches to the coach driving camera"),
                        Proxy->HasDriver() && Proxy->GetDriver() == Walker.Get() && Player->GetViewTarget() == Proxy))
                    {
                        return true;
                    }
                    Driver = Proxy;
                    StartPosition = Bus->GetActorLocation();
                    StartYaw = Bus->GetActorRotation().Yaw;
                    if (Bus->HasWindshieldWipers())
                    {
                        if (!StartWiperCheck(*World, *Player, Now))
                        {
                            return true;
                        }
                    }
                    else
                    {
                        AdvanceTo(EStage::Forward, Now);
                    }
                }
                break;
            case EStage::WiperSweep:
            {
                const double Left = WiperAngle(*WiperLeft.Get());
                const double Right = WiperAngle(*WiperRight.Get());
                if (!Test.TestTrue(TEXT("Both wipers move in opposite directions"), FMath::IsNearlyZero(Left + Right, 0.1)))
                {
                    return true;
                }
                MinWiperAngle = FMath::Min(MinWiperAngle, Left);
                MaxWiperAngle = FMath::Max(MaxWiperAngle, Left);
                if (!bWiperPhotoRequested && Left > 30.0)
                {
                    Capture(TEXT("Hill-Road-BEST-Wipers-Active"));
                    bWiperPhotoRequested = true;
                }
                if (MinWiperAngle < -20.0 && MaxWiperAngle > 30.0
                    && FPaths::FileExists(PhotoPath(TEXT("Hill-Road-BEST-Wipers-Active"))))
                {
                    TapKey(*Player, EKeys::V);
                    AdvanceTo(EStage::WiperPark, Now);
                }
                break;
            }
            case EStage::WiperPark:
                if (!Bus->IsActorTickEnabled())
                {
                    Test.TestTrue(TEXT("Both wipers returned to park after the driver turned them off"),
                        FMath::IsNearlyZero(WiperAngle(*WiperLeft.Get()), 0.1)
                        && FMath::IsNearlyZero(WiperAngle(*WiperRight.Get()), 0.1));
                    Test.AddInfo(FString::Printf(TEXT("BEST wipers swept from %.1f to %.1f degrees and parked."),
                        MinWiperAngle, MaxWiperAngle));
                    Player->SetViewTarget(Driver.Get());
                    OverviewCamera->Destroy();
                    AdvanceTo(EStage::Forward, Now);
                }
                break;
            case EStage::Forward:
                return DriveForward(*Player, Now);
            case EStage::BrakeForward:
            case EStage::BrakeReverse:
                if (!CheckDriving(*Player))
                {
                    return true;
                }
                DriveInput(*Player, 0.0f, 0.0f);
                if (Driver->GetSpeedKph() < 0.6 && Now - StageAt > 0.2)
                {
                    SendKey(*Player, EKeys::SpaceBar, IE_Released);
                    if (Stage == EStage::BrakeForward)
                    {
                        ReverseStart = Bus->GetActorLocation();
                        ReverseHeading = Bus->GetActorForwardVector().GetSafeNormal2D();
                        AdvanceTo(EStage::Reverse, Now);
                    }
                    else
                    {
                        TapKey(*Player, EKeys::E);
                        AdvanceTo(EStage::ExitCab, Now);
                    }
                }
                break;
            case EStage::Reverse:
                if (!CheckDriving(*Player))
                {
                    return true;
                }
                if (FVector::DotProduct(Bus->GetActorLocation() - ReverseStart, ReverseHeading) <= -70.0)
                {
                    Test.AddInfo(TEXT("The original BEST coach reversed under driver input."));
                    Brake(*Player, EStage::BrakeReverse, Now);
                }
                else
                {
                    DriveInput(*Player, -0.24f, 0.0f);
                }
                break;
            case EStage::ExitCab:
                if (Player->GetPawn() == Walker.Get() && OnCoachFloor())
                {
                    Test.TestTrue(TEXT("Stopped exit restores the visible walking pawn and camera on the same moved bus"),
                        Player->GetViewTarget() == Walker.Get() && Walker->GetActorEnableCollision() && !Walker->IsHidden()
                            && FVector::DistSquared2D(StartPosition, Bus->GetActorLocation()) > FMath::Square(2400.0));
                    AdvanceTo(EStage::Rear, Now);
                }
                break;
            case EStage::Rear:
                if (WalkTo(*Player, Bus->GetActorTransform().TransformPosition(FVector(-315.0, 0.0, 90.0))))
                {
                    Test.TestTrue(TEXT("Omkar can still walk from the cab to the rear of the moved BEST coach"), OnCoachFloor());
                    AdvanceTo(EStage::ReturnDoor, Now);
                }
                break;
            case EStage::ReturnDoor:
                if (!bAisleCaptured && Bus->GetActorTransform().InverseTransformPosition(Walker->GetActorLocation()).X >= -245.0)
                {
                    Capture(TEXT("Hill-Road-BEST-Bus-Post-Drive-Aisle"));
                    bAisleCaptured = true;
                }
                if (WalkTo(*Player, DoorInside()))
                {
                    AdvanceTo(EStage::Alight, Now);
                }
                break;
            case EStage::Alight:
                if (WalkTo(*Player, Bus->GetBoardingPoint()) && !FScreenshotRequest::IsScreenshotRequested())
                {
                    Test.TestTrue(TEXT("Omkar walks off the stopped coach safely with normal collision and camera"),
                        !Bus->IsPassenger(*Walker.Get()) && Player->GetViewTarget() == Walker.Get()
                            && Walker->GetActorEnableCollision() && !Walker->IsHidden());
                    for (const TCHAR* Photo : {TEXT("Hill-Road-BEST-Bus-Parked"), TEXT("Hill-Road-BEST-Bus-Boarding-Steps"),
                                              TEXT("Hill-Road-BEST-Bus-Chase"),
                                              TEXT("Hill-Road-BEST-Bus-Post-Drive-Aisle")})
                    {
                        Test.TestTrue(Photo, FPaths::FileExists(PhotoPath(Photo)));
                    }
                    for (const FCoachDetailView& View : DetailViews)
                    {
                        Test.TestTrue(View.Name, FPaths::FileExists(PhotoPath(View.Name)));
                    }
                    Walker->GetCharacterMovement()->MaxWalkSpeed = OriginalWalkSpeed;
                    return true;
                }
                break;
            }
            return false;
        }

    private:
        enum class EStage : uint8
        {
            ParkedPhoto, DoorPhoto, DetailPhoto, Board, Cab, Possess, WiperSweep, WiperPark,
            Forward, BrakeForward, Reverse, BrakeReverse, ExitCab, Rear, ReturnDoor, Alight,
        };

        struct FCoachDetailView
        {
            const TCHAR* Name;
            FVector Eye;
            FVector Aim;
            float FieldOfView;
        };

        const FCoachDetailView DetailViews[5] = {
            {TEXT("Hill-Road-BEST-Driver-Controls"), {352.0, 61.0, 200.0}, {415.0, 55.0, 143.0}, 85.0f},
            {TEXT("Hill-Road-BEST-Cab-Overview"), {272.0, -32.0, 192.0}, {401.0, 31.0, 148.0}, 88.0f},
            {TEXT("Hill-Road-BEST-Rear-Square"), {-910.0, 15.0, 202.0}, {-444.0, 0.0, 165.0}, 59.0f},
            {TEXT("Hill-Road-BEST-Rear-Three-Quarter"), {-929.0, -444.0, 228.0}, {-285.0, -13.0, 160.0}, 67.0f},
            {TEXT("Hill-Road-BEST-Wipers-Parked"), {760.0, 20.0, 243.0}, {450.0, 0.0, 243.0}, 64.0f},
        };

        static void SendKey(APlayerController& Player, const FKey& Key, EInputEvent Event)
        {
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key, Event, 0));
        }

        static void TapKey(APlayerController& Player, const FKey& Key)
        {
            SendKey(Player, Key, IE_Pressed);
            SendKey(Player, Key, IE_Released);
        }

        static FString PhotoPath(const TCHAR* Name)
        {
            return FPaths::ScreenShotDir() / (FString(Name) + TEXT(".png"));
        }

        void Capture(const TCHAR* Name)
        {
            const FString Path = PhotoPath(Name);
            if (Test.TestFalse(TEXT("The BEST drive screenshot path must start empty"), FPaths::FileExists(Path)))
            {
                FScreenshotRequest::RequestScreenshot(Path, false, false);
            }
        }

        void AdvanceTo(EStage Next, double Now)
        {
            Stage = Next;
            StageAt = Now;
        }

        void SetCoachPhotoView(const FVector& LocalEye, const FVector& LocalAim, float FieldOfView) const
        {
            const FTransform Frame = Bus->GetActorTransform();
            const FVector Eye = Frame.TransformPosition(LocalEye);
            OverviewCamera->SetActorLocationAndRotation(Eye, (Frame.TransformPosition(LocalAim) - Eye).Rotation());
            OverviewCamera->GetCameraComponent()->SetFieldOfView(FieldOfView);
        }

        static double WiperAngle(const UStaticMeshComponent& Wiper)
        {
            const FQuat Rotation = Wiper.GetRelativeRotation().Quaternion();
            return FMath::RadiansToDegrees(2.0 * FMath::Atan2(Rotation.X, Rotation.W));
        }

        bool StartWiperCheck(UWorld& World, APlayerController& Player, double Now)
        {
            WiperLeft = FindObjectFast<UStaticMeshComponent>(Bus.Get(), TEXT("BestBusWiperLeft"));
            WiperRight = FindObjectFast<UStaticMeshComponent>(Bus.Get(), TEXT("BestBusWiperRight"));
            OverviewCamera = World.SpawnActor<ACameraActor>();
            if (!Test.TestTrue(TEXT("The BEST coach has two mounted wiper assemblies and a survey camera"),
                WiperLeft.IsValid() && WiperRight.IsValid() && OverviewCamera.IsValid()))
            {
                return false;
            }
            const FCoachDetailView& View = DetailViews[UE_ARRAY_COUNT(DetailViews) - 1];
            SetCoachPhotoView(View.Eye, View.Aim, View.FieldOfView);
            Player.SetViewTarget(OverviewCamera.Get());
            TapKey(Player, EKeys::V);
            AdvanceTo(EStage::WiperSweep, Now);
            return true;
        }

        bool Start(UWorld& World, APlayerController& Player, ARanwarCharacter& OnFoot, double Now)
        {
            ARanwarBus* Found = FindSingleDeckCoach(World);
            if (!Test.TestNotNull(TEXT("There is a native BEST coach at the Hill Road stop"), Found))
            {
                return false;
            }
            Bus = Found;
            const bool bSplitWipers = FPackageName::DoesPackageExist(TEXT("/Game/Ranwar/Arrival/BestBusWiperLeft"));
            if (!Test.TestEqual(TEXT("Both imported windshield wipers are attached to the coach"), Bus->HasWindshieldWipers(), bSplitWipers))
            {
                return false;
            }
            Walker = &OnFoot;
            if (!Test.TestTrue(TEXT("The curb beside the BEST door is clear"), PlaceWalkerOnClearGround(World, OnFoot, Bus->GetBoardingPoint())))
            {
                return false;
            }
            UCharacterMovementComponent* Movement = OnFoot.GetCharacterMovement();
            Movement->StopMovementImmediately();
            OriginalWalkSpeed = Movement->MaxWalkSpeed;
            Movement->MaxWalkSpeed = 132.0f;

            OverviewCamera = World.SpawnActor<ACameraActor>();
            if (!Test.TestTrue(TEXT("Spawned the parked BEST comparison camera"), OverviewCamera.IsValid()))
            {
                return false;
            }
            SetCoachPhotoView(FVector(760.0, 515.0, 255.0), FVector(50.0, 0.0, 158.0), 78.0f);
            Player.SetViewTarget(OverviewCamera.Get());
            AdvanceTo(EStage::ParkedPhoto, Now);
            return true;
        }

        FVector DoorInside() const
        {
            const FTransform Frame = Bus->GetActorTransform();
            return Frame.TransformPosition(FVector(Frame.InverseTransformPosition(Bus->GetBoardingPoint()).X, 0.0, 90.0));
        }

        bool WalkTo(APlayerController& Player, const FVector& Target, double Radius = 10.0) const
        {
            const FVector Delta = Target - Walker->GetActorLocation();
            UCharacterMovementComponent* Movement = Walker->GetCharacterMovement();
            if (Delta.Size2D() <= Radius && Movement->IsMovingOnGround())
            {
                Movement->StopMovementImmediately();
                return true;
            }
            const FVector Along = Delta.GetSafeNormal2D();
            Player.SetControlRotation(Along.Rotation());
            Walker->AddMovementInput(Along);
            return false;
        }

        bool OnCoachFloor() const
        {
            const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(Walker->GetMovementBaseObject());
            return Bus->IsPassenger(*Walker.Get()) && Base && Base->GetOwner() == Bus.Get()
                && Walker->GetCharacterMovement()->IsMovingOnGround();
        }

        bool CheckDriving(const APlayerController& Player)
        {
            return Test.TestTrue(TEXT("Omkar continues to possess and view the BEST driving pawn"),
                Driver.IsValid() && Player.GetPawn() == Driver.Get() && Player.GetViewTarget() == Driver.Get()
                    && Driver->HasDriver() && Driver->GetDriver() == Walker.Get());
        }

        void Brake(APlayerController& Player, EStage Next, double Now)
        {
            DriveInput(Player, 0.0f, 0.0f);
            SendKey(Player, EKeys::SpaceBar, IE_Pressed);
            AdvanceTo(Next, Now);
        }

        bool DriveForward(APlayerController& Player, double Now)
        {
            if (!CheckDriving(Player))
            {
                return true;
            }
            const FVector Position = Bus->GetActorLocation();
            const double Displacement = FVector::Dist2D(Position, StartPosition);
            if (!bChaseCaptured && Displacement >= 850.0 && Driver->GetSpeedKph() > 2.0)
            {
                Capture(TEXT("Hill-Road-BEST-Bus-Chase"));
                bChaseCaptured = true;
            }
            if (FVector::Dist2D(Position, MergeRoute[Waypoint]) <= 115.0)
            {
                ++Waypoint;
            }
            if (Waypoint == UE_ARRAY_COUNT(MergeRoute))
            {
                Test.TestTrue(TEXT("The original BEST actor moved more than 29 m and turned into the westbound Hill Road lane"),
                    Displacement >= 2900.0 && PeakSteerDegrees >= 4.0);
                Test.TestTrue(TEXT("The bus was visibly moving in the chase view"), bChaseCaptured);
                Test.AddInfo(FString::Printf(TEXT("BEST drove %.1f m; peak heading change %.1f degrees."),
                    Displacement * 0.01, PeakSteerDegrees));
                Brake(Player, EStage::BrakeForward, Now);
                return false;
            }
            const double Yaw = Bus->GetActorRotation().Yaw;
            PeakSteerDegrees = FMath::Max(PeakSteerDegrees, FMath::Abs(FMath::FindDeltaAngleDegrees(StartYaw, Yaw)));
            const double Error = FMath::FindDeltaAngleDegrees(Yaw, (MergeRoute[Waypoint] - Position).Rotation().Yaw);
            const float Steer = static_cast<float>(FMath::Clamp(Error / 30.0, -1.0, 1.0));
            const float Throttle = static_cast<float>(FMath::GetMappedRangeValueClamped(
                FVector2D(6.0, 33.0), FVector2D(0.34, 0.21), FMath::Abs(Error)));
            DriveInput(Player, Throttle, Steer);
            return false;
        }

        // Game X/Z (10.9,-331), (11.2,-316), and (15.2,-304) in Unreal centimetres: pull cleanly past the straight-aligned double-decker into westbound Hill Road.
        const FVector MergeRoute[3] = {{33100.0, 1090.0, 0.0}, {31600.0, 1120.0, 0.0}, {30400.0, 1520.0, 0.0}};
        FAutomationTestBase& Test;
        const double Deadline;
        TWeakObjectPtr<ARanwarBus> Bus;
        TWeakObjectPtr<ARanwarCharacter> Walker;
        TWeakObjectPtr<ARanwarVehicle> Driver;
        TWeakObjectPtr<ACameraActor> OverviewCamera;
        TWeakObjectPtr<UStaticMeshComponent> WiperLeft;
        TWeakObjectPtr<UStaticMeshComponent> WiperRight;
        double MinWiperAngle = 0.0;
        double MaxWiperAngle = 0.0;
        FVector StartPosition = FVector::ZeroVector;
        FVector ReverseStart = FVector::ZeroVector;
        FVector ReverseHeading = FVector::ZeroVector;
        EStage Stage = EStage::ParkedPhoto;
        double StageAt = 0.0;
        double StartYaw = 0.0;
        double PeakSteerDegrees = 0.0;
        float OriginalWalkSpeed = 0.0f;
        int32 Waypoint = 0;
        bool bParkedCaptured = false;
        bool bDoorCaptured = false;
        int32 DetailViewIndex = 0;
        bool bDetailPhotoRequested = false;
        bool bWiperPhotoRequested = false;
        bool bChaseCaptured = false;
        bool bAisleCaptured = false;
    };

    class FCheckBestDoubleDecker final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckBestDoubleDecker(FAutomationTestBase& InTest, bool bRearPanelSurvey = false)
            : Test(InTest), bInspectRear(bRearPanelSurvey), StageAt(FPlatformTime::Seconds()) {}

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (Now - StageAt > (Stage == EStage::Forward ? 60.0 : 16.0))
            {
                if (Player)
                {
                    DriveInput(*Player, 0.0f, 0.0f);
                }
                const FString Local = Bus.IsValid() && Walker.IsValid()
                    ? Bus->GetActorTransform().InverseTransformPosition(Walker->GetActorLocation()).ToCompactString() : TEXT("unavailable");
                FHitResult Hit;
                if (World && Walker.IsValid() && Stage == EStage::Walk)
                {
                    const UCapsuleComponent& Capsule = *Walker->GetCapsuleComponent();
                    const FVector Start = Walker->GetActorLocation();
                    World->SweepSingleByChannel(Hit, Start, Start + WalkDirection * 58.0, FQuat::Identity,
                        Capsule.GetCollisionObjectType(), FCollisionShape::MakeCapsule(Capsule.GetScaledCapsuleRadius(),
                            Capsule.GetScaledCapsuleHalfHeight()),
                        FCollisionQueryParams(SCENE_QUERY_STAT(BestDoubleDeckerWalk), true, Walker.Get()),
                        FCollisionResponseParams(Capsule.GetCollisionResponseToChannels()));
                }
                if (World && Driver.IsValid() && Bus.IsValid() && Stage == EStage::Forward)
                {
                    const UBoxComponent* Chassis = Cast<UBoxComponent>(Driver->GetRootComponent());
                    if (Chassis)
                    {
                        FCollisionQueryParams Query(SCENE_QUERY_STAT(BestDoubleDeckerForward), true, Driver.Get());
                        Query.AddIgnoredActor(Bus.Get());
                        const FVector Start = Driver->GetActorLocation();
                        World->SweepSingleByChannel(Hit, Start, Start + Driver->GetActorForwardVector() * 130.0,
                            Driver->GetActorQuat(), Chassis->GetCollisionObjectType(),
                            FCollisionShape::MakeBox(Chassis->GetScaledBoxExtent()), Query,
                            FCollisionResponseParams(Chassis->GetCollisionResponseToChannels()));
                        Test.AddInfo(FString::Printf(TEXT("Double-decker world position %s, yaw %.2f, speed %.2f km/h."),
                            *Bus->GetActorLocation().ToCompactString(), Bus->GetActorRotation().Yaw, Driver->GetSpeedKph()));
                    }
                }
                Test.AddError(FString::Printf(TEXT("BEST double-decker stalled at stage %d, waypoint %d, coach-local %s, blocker %s / %s."),
                    static_cast<int32>(Stage), Point, *Local, *GetNameSafe(Hit.GetActor()), *GetNameSafe(Hit.GetComponent())));
                return true;
            }
            if (!Player)
            {
                return false;
            }
            if (!Bus.IsValid())
            {
                const ARanwarGameMode* Mode = World->GetAuthGameMode<ARanwarGameMode>();
                Bus = Mode ? Mode->GetDoubleDecker() : nullptr;
                Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Test.TestTrue(TEXT("The walking player is ready"), Walker.IsValid())
                    || !Test.TestTrue(TEXT("The classic double-decker is available in the main level"),
                    Bus.IsValid() && Bus->IsDoubleDecker() && Bus->HasWindshieldWipers())
                    || !Test.TestEqual(TEXT("The visual hull leaves the authored boarding opening clear"),
                        Bus->GetStaticMeshComponent()->GetCollisionEnabled(), ECollisionEnabled::NoCollision)
                    || !Test.TestTrue(TEXT("The open rear platform has curb access"),
                        PlaceWalkerOnClearGround(*World, *Walker.Get(), Bus->GetBoardingPoint())))
                {
                    return true;
                }
                Camera = World->SpawnActor<ACameraActor>();
                if (!Test.TestTrue(TEXT("The double-decker survey camera is ready"), Camera.IsValid()))
                {
                    return true;
                }
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Advance(EStage::FrontPhoto, Now);
            }

            const FTransform Frame = Bus->GetActorTransform();
            switch (Stage)
            {
            case EStage::FrontPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Front"), {790.0, 715.0, 365.0}, {72.0, 0.0, 235.0}, 70.0f))
                {
                    Advance(EStage::RearPhoto, Now);
                }
                break;
            case EStage::RearPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Rear-Platform"), {-830.0, -331.0, 342.0}, {-130.0, 0.0, 233.0}, 74.0f))
                {
                    Player->SetViewTarget(Walker.Get());
                    Advance(EStage::Walk, Now);
                }
                break;
            case EStage::Walk:
            {
                static const FVector Waypoints[] = {
                    {-360.0, -34.0, 78.0}, {-375.0, 62.0, 78.0}, {-270.0, 62.0, 158.0},
                    {-65.0, 62.0, 277.0}, {-65.0, 0.0, 277.0}, {226.0, 0.0, 277.0},
                    {-65.0, 0.0, 277.0}, {-65.0, 62.0, 277.0}, {-392.0, 62.0, 78.0},
                    {-392.0, -24.0, 78.0}, {285.0, -24.0, 78.0},
                };
                const bool bDriverPoint = Point == UE_ARRAY_COUNT(Waypoints);
                const FVector Target = bDriverPoint ? Bus->GetDriverStandingPoint() : Frame.TransformPosition(Waypoints[Point]);
                if (!WalkTo(*Player, Target))
                {
                    break;
                }
                const double Feet = Frame.InverseTransformPosition(Walker->GetActorLocation()).Z
                    - Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
                const double Surface = bDriverPoint ? Frame.InverseTransformPosition(Target).Z : Waypoints[Point].Z;
                const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(Walker->GetMovementBaseObject());
                if (!Test.TestTrue(TEXT("The player walks on the coach at the expected deck or stair height"),
                    Base && Base->GetOwner() == Bus.Get() && Bus->IsPassenger(*Walker.Get()) && FMath::Abs(Feet - Surface) < 30.0))
                {
                    Test.AddError(FString::Printf(TEXT("Walk waypoint %d reached at foot height %.1f cm, expected %.1f cm."), Point, Feet, Surface));
                    return true;
                }
                if (bDriverPoint)
                {
                    Advance(bInspectRear ? EStage::LowerRearPhoto : EStage::CabPhoto, Now);
                    break;
                }
                ++Point;
                if (Point == 3)
                {
                    Advance(EStage::StairPhoto, Now);
                }
                else if (Point == 6)
                {
                    Advance(EStage::UpperPhoto, Now);
                }
                else if (Point == 10)
                {
                    Advance(EStage::LowerPhoto, Now);
                }
                else
                {
                    StageAt = Now;
                }
                break;
            }
            case EStage::StairPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Stairs"), {-419.0, 57.0, 210.0}, {-162.0, 61.0, 245.0}, 78.0f))
                {
                    Player->SetViewTarget(Walker.Get());
                    Advance(EStage::Walk, Now);
                }
                break;
            case EStage::UpperPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Upper-Deck"), {-87.0, 0.0, 415.0}, {380.0, 0.0, 379.0}, 91.0f))
                {
                    Test.AddInfo(TEXT("Walked from the curb to the front of the upper deck via the rear staircase."));
                    if (!bInspectRear)
                    {
                        Player->SetViewTarget(Walker.Get());
                    }
                    Advance(bInspectRear ? EStage::UpperRearPhoto : EStage::Walk, Now);
                }
                break;
            case EStage::UpperRearPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Upper-Rear-Inside"), {-257.0, -23.0, 375.0}, {-450.0, 0.0, 372.0}, 90.0f))
                {
                    Player->SetViewTarget(Walker.Get());
                    Advance(EStage::Walk, Now);
                }
                break;
            case EStage::LowerPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Lower-Deck"), {-325.0, -24.0, 217.0}, {280.0, -12.0, 160.0}, 83.0f))
                {
                    Player->SetViewTarget(Walker.Get());
                    Advance(EStage::Walk, Now);
                }
                break;
            case EStage::LowerRearPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Lower-Rear-Inside"), {-232.0, -25.0, 177.0}, {-450.0, 0.0, 165.0}, 84.0f))
                {
                    Player->SetViewTarget(Walker.Get());
                    Camera->Destroy();
                    Test.AddInfo(TEXT("Captured the rear panels from inside both decks after boarding and climbing the stairs."));
                    return true;
                }
                break;
            case EStage::CabPhoto:
                if (Photo(*Player, TEXT("BEST-Double-Decker-Driver-Cab"), {302.0, 24.0, 217.0}, {398.0, 61.0, 139.0}, 78.0f))
                {
                    Player->SetViewTarget(Walker.Get());
                    SendKey(*Player, EKeys::E, IE_Pressed);
                    SendKey(*Player, EKeys::E, IE_Released);
                    Advance(EStage::Possess, Now);
                }
                break;
            case EStage::Possess:
                if (ARanwarVehicle* Seat = Cast<ARanwarVehicle>(Player->GetPawn()); Seat && Seat->GetDriver() == Walker.Get())
                {
                    Driver = Seat;
                    StartFrame = Frame;
                    Advance(EStage::Forward, Now);
                }
                break;
            case EStage::Forward:
            {
                const FVector WorldTarget(30600.0, 1520.0, Frame.GetLocation().Z);
                if (!bMergeStarted)
                {
                    // Wait in the berth until there is time to enter the westbound lane at coach speed.
                    const FVector LaneStart(32300.0, 1420.0, Frame.GetLocation().Z);
                    const FVector LaneDirection = (WorldTarget - LaneStart).GetSafeNormal2D();
                    TActorIterator<ARanwarTrafficCar> Car(World);
                    for (; Car; ++Car)
                    {
                        const FVector Offset = Car->GetActorLocation() - LaneStart;
                        const double Along = FVector::DotProduct(Offset, LaneDirection);
                        if (Along < 2300.0 && Along > -2600.0
                            && (Offset - LaneDirection * Along).Size2D() < 240.0)
                        {
                            break;
                        }
                    }
                    bMergeStarted = !Car;
                    if (!bMergeStarted)
                    {
                        break;
                    }
                    StageAt = Now;
                }
                const FVector Delta = WorldTarget - Frame.GetLocation();
                const double Travel = FVector::Dist2D(Frame.GetLocation(), StartFrame.GetLocation());
                if (Travel > 650.0 && !bPhotoRequested)
                {
                    FScreenshotRequest::RequestScreenshot(PhotoPath(TEXT("BEST-Double-Decker-Driving")), false, false);
                    bPhotoRequested = true;
                }
                if (Delta.Size2D() < 145.0 || Travel >= 1900.0)
                {
                    Test.TestTrue(TEXT("The boarded double-decker drove at least fifteen metres on Hill Road"), Travel >= 1500.0);
                    Test.TestTrue(TEXT("Captured the double-decker under player control"),
                        FPaths::FileExists(PhotoPath(TEXT("BEST-Double-Decker-Driving"))));
                    Test.AddInfo(FString::Printf(TEXT("The double-decker drove %.1f m on Hill Road."), Travel * 0.01));
                    DriveInput(*Player, 0.0f, 0.0f);
                    SendKey(*Player, EKeys::SpaceBar, IE_Pressed);
                    Advance(EStage::Stop, Now);
                    break;
                }
                const double Error = FMath::FindDeltaAngleDegrees(Frame.Rotator().Yaw, Delta.Rotation().Yaw);
                DriveInput(*Player, 0.30f, static_cast<float>(FMath::Clamp(Error / 30.0, -1.0, 1.0)));
                break;
            }
            case EStage::Stop:
                if (Driver.IsValid() && Driver->GetSpeedKph() < 0.6)
                {
                    SendKey(*Player, EKeys::SpaceBar, IE_Released);
                    SendKey(*Player, EKeys::E, IE_Pressed);
                    SendKey(*Player, EKeys::E, IE_Released);
                    Advance(EStage::Exit, Now);
                }
                break;
            case EStage::Exit:
                if (Player->GetPawn() == Walker.Get())
                {
                    Test.TestTrue(TEXT("Leaving the driver seat returns the player to the moved double-decker"),
                        Bus->IsPassenger(*Walker.Get()));
                    Camera->Destroy();
                    return true;
                }
                break;
            }
            return false;
        }

    private:
        enum class EStage : uint8
        {
            FrontPhoto, RearPhoto, Walk, StairPhoto, UpperPhoto, UpperRearPhoto, LowerPhoto, LowerRearPhoto,
            CabPhoto, Possess, Forward, Stop, Exit,
        };

        static void SendKey(APlayerController& Player, const FKey& Key, EInputEvent Event)
        {
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key, Event, 0));
        }

        static FString PhotoPath(const TCHAR* Name)
        {
            return FPaths::ScreenShotDir() / (FString(Name) + TEXT(".png"));
        }

        bool Photo(APlayerController& Player, const TCHAR* Name, const FVector& Eye, const FVector& Aim, float Fov)
        {
            if (bPhotoRequested)
            {
                return FPaths::FileExists(PhotoPath(Name));
            }
            const FTransform Frame = Bus->GetActorTransform();
            const FVector WorldEye = Frame.TransformPosition(Eye);
            Camera->SetActorLocationAndRotation(WorldEye, (Frame.TransformPosition(Aim) - WorldEye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(Fov);
            Player.SetViewTarget(Camera.Get());
            FScreenshotRequest::RequestScreenshot(PhotoPath(Name), false, false);
            bPhotoRequested = true;
            return false;
        }

        bool WalkTo(APlayerController& Player, const FVector& Target)
        {
            const FVector Delta = Target - Walker->GetActorLocation();
            UCharacterMovementComponent& Move = *Walker->GetCharacterMovement();
            const double Distance = Delta.Size2D();
            if (Distance < 3.0 && Move.IsMovingOnGround())
            {
                Move.StopMovementImmediately();
                return true;
            }
            WalkDirection = Delta.GetSafeNormal2D();
            Player.SetControlRotation(WalkDirection.Rotation());
            Walker->AddMovementInput(WalkDirection, static_cast<float>(FMath::GetMappedRangeValueClamped(
                FVector2D(3.0, 25.0), FVector2D(0.23, 1.0), Distance)));
            return false;
        }

        void Advance(EStage Next, double Now)
        {
            Stage = Next;
            StageAt = Now;
            bPhotoRequested = false;
        }

        FAutomationTestBase& Test;
        const bool bInspectRear;
        bool bMergeStarted = false;
        TWeakObjectPtr<ARanwarBus> Bus;
        TWeakObjectPtr<ARanwarCharacter> Walker;
        TWeakObjectPtr<ARanwarVehicle> Driver;
        TWeakObjectPtr<ACameraActor> Camera;
        FTransform StartFrame;
        FVector WalkDirection = FVector::ZeroVector;
        double StageAt;
        EStage Stage = EStage::FrontPhoto;
        int32 Point = 0;
        bool bPhotoRequested = false;
    };

    class FCheckMumbaiVehicleModels final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckMumbaiVehicleModels(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 150.0) {}

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("Timed out capturing the Mumbai vehicle models."));
                return true;
            }
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (!Player || !Player->GetPawn())
            {
                return false;
            }
            if (!Camera.IsValid())
            {
                Camera = World->SpawnActor<ACameraActor>();
                Vehicle = World->SpawnActor<AStaticMeshActor>();
                if (!Test.TestTrue(TEXT("The vehicle detail survey is ready"), Camera.IsValid() && Vehicle.IsValid()))
                {
                    return true;
                }
                UStaticMeshComponent* Body = Vehicle->GetStaticMeshComponent();
                Body->SetMobility(EComponentMobility::Movable);
                Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Wipers = NewObject<URanwarVehicleWipersComponent>(Vehicle.Get());
                Wipers->RegisterComponent();
                FVector Stand(30260.0, 1540.0, 0.0);
                FHitResult Road;
                if (World->LineTraceSingleByObjectType(Road, Stand + FVector(0.0, 0.0, 120.0),
                    Stand - FVector(0.0, 0.0, 100.0), FCollisionObjectQueryParams(ECC_WorldStatic),
                    FCollisionQueryParams(SCENE_QUERY_STAT(MumbaiVehicleSurveyGround), true)))
                {
                    Stand.Z = Road.ImpactPoint.Z + 0.3;
                }
                Vehicle->SetActorLocationAndRotation(Stand, FRotator(0.0, 177.0, 0.0));
                Player->SetViewTarget(Camera.Get());
            }
            if (Now < ReadyAt || FScreenshotRequest::IsScreenshotRequested())
            {
                return false;
            }
            if (ModelIndex == UE_ARRAY_COUNT(Models))
            {
                Player->SetViewTarget(Player->GetPawn());
                Camera->Destroy();
                Vehicle->Destroy();
                return true;
            }

            const FVehicleViews& Model = Models[ModelIndex];
            const FVehicleView& View = Model.Angles[AngleIndex];
            const FString Path = FPaths::ScreenShotDir() / (FString(View.Name) + TEXT(".png"));
            if (bRequested)
            {
                if (FPaths::FileExists(Path))
                {
                    bRequested = false;
                    bPositioned = false;
                    if (++AngleIndex == Model.Angles.Num())
                    {
                        Wipers->SetRunning(false);
                        Wipers->TickComponent(1.5f, LEVELTICK_All, nullptr);
                        for (const USceneComponent* Blade : Vehicle->GetStaticMeshComponent()->GetAttachChildren())
                        {
                            Test.TestTrue(TEXT("The blade returns to its parked pose"), Blade->GetRelativeRotation().IsNearlyZero());
                        }
                        ++ModelIndex;
                        AngleIndex = 0;
                    }
                }
                return false;
            }
            if (bPositioned)
            {
                FScreenshotRequest::RequestScreenshot(Path, false, false);
                bRequested = true;
                return false;
            }
            if (AngleIndex == 0)
            {
                UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Model.Asset);
                if (!Test.TestNotNull(Model.Label, Mesh) || !Test.TestTrue(TEXT("Vehicle keeps detailed near geometry and distance LODs"),
                    Mesh->GetNumTriangles(0) > 8000 && Mesh->GetNumLODs() >= 2))
                {
                    return true;
                }
                UStaticMeshComponent* Body = Vehicle->GetStaticMeshComponent();
                Body->SetStaticMesh(Mesh);
                Vehicle->SetActorEnableCollision(false);
                Wipers->Configure(*Body);
                const auto& Blades = Body->GetAttachChildren();
                if (!Test.TestTrue(TEXT("The ground-pivoted model has the matching articulated wiper count"),
                    Wipers->HasWipers() && Blades.Num() == Model.Blades))
                {
                    return true;
                }
                Pivots.Reset();
                for (const USceneComponent* Blade : Blades)
                {
                    Pivots.Add(Blade->GetRelativeLocation());
                }
                Test.AddInfo(FString::Printf(TEXT("%s uses %d near triangles and %d LODs."), Model.Label,
                    Mesh->GetNumTriangles(0), Mesh->GetNumLODs()));
            }
            if (View.bSweep)
            {
                Wipers->SetRunning(true);
                Wipers->SetComponentTickEnabled(false);
                // Sample the actual animation at its turnaround, then keep it still for capture.
                Wipers->TickComponent(0.725f, LEVELTICK_All, nullptr);
                const auto& Blades = Vehicle->GetStaticMeshComponent()->GetAttachChildren();
                for (int32 Index = 0; Index < Blades.Num(); ++Index)
                {
                    const USceneComponent* Blade = Blades[Index];
                    Test.TestTrue(TEXT("The blade sweeps around its fixed hinge"),
                        !Blade->GetRelativeRotation().IsNearlyZero() && Blade->GetRelativeLocation().Equals(Pivots[Index], 0.1));
                }
            }
            const FTransform Frame = Vehicle->GetActorTransform();
            const FVector Eye = Frame.TransformPosition(View.Eye);
            Camera->SetActorLocationAndRotation(Eye, (Frame.TransformPosition(View.Aim) - Eye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(View.Fov);
            bPositioned = true;
            ReadyAt = Now + 0.4;
            return false;
        }

    private:
        struct FVehicleView
        {
            const TCHAR* Name;
            FVector Eye;
            FVector Aim;
            float Fov;
            bool bSweep = false;
        };

        struct FVehicleViews
        {
            const TCHAR* Asset;
            const TCHAR* Label;
            int32 Blades;
            TArray<FVehicleView> Angles;
        };

        const FVehicleViews Models[4] = {
            {TEXT("/Game/Ranwar/Vehicles/Hatchback.Hatchback"), TEXT("WagonR Mumbai taxi"), 2, {
                {TEXT("Mumbai-WagonR-Taxi"), {332.0, -353.0, 178.0}, {25.0, 0.0, 81.0}, 62.0f},
                {TEXT("Mumbai-WagonR-Taxi-Side"), {0.0, -460.0, 125.0}, {0.0, 0.0, 89.0}, 64.0f},
                {TEXT("Mumbai-WagonR-Taxi-Rear"), {-355.0, 335.0, 168.0}, {-22.0, 0.0, 86.0}, 60.0f},
                {TEXT("Mumbai-WagonR-Taxi-Pillars"), {14.0, -290.0, 157.0}, {12.0, 0.0, 134.0}, 52.0f},
                {TEXT("Mumbai-WagonR-Taxi-Cab"), {-4.0, -35.0, 129.0}, {58.0, 24.0, 105.0}, 92.0f},
                {TEXT("Mumbai-WagonR-Taxi-Fare-Meter"), {18.0, -19.0, 128.0}, {63.3, -13.0, 112.5}, 39.0f},
                {TEXT("Mumbai-WagonR-Taxi-Wipers-Parked"), {254.0, -18.0, 165.0}, {80.0, 0.0, 137.0}, 57.0f},
                {TEXT("Mumbai-WagonR-Taxi-Wipers-Sweeping"), {254.0, -18.0, 165.0}, {80.0, 0.0, 137.0}, 57.0f, true},
            }},
            {TEXT("/Game/Ranwar/Vehicles/Rickshaw.Rickshaw"), TEXT("Bajaj RE rickshaw"), 1, {
                {TEXT("Mumbai-Bajaj-RE"), {255.0, -289.0, 151.0}, {14.0, 0.0, 80.0}, 61.0f},
                {TEXT("Mumbai-Bajaj-RE-Side"), {0.0, -350.0, 122.0}, {6.0, 0.0, 82.0}, 64.0f},
                {TEXT("Mumbai-Bajaj-RE-Passenger-Guard"), {-62.0, 262.0, 121.0}, {-49.0, 30.0, 85.0}, 56.0f},
                {TEXT("Mumbai-Bajaj-RE-Rear"), {-279.0, 285.0, 151.0}, {-20.0, 0.0, 88.0}, 62.0f},
                {TEXT("Mumbai-Bajaj-RE-Cabin"), {-14.0, -113.0, 128.0}, {30.0, 0.0, 91.0}, 83.0f},
                {TEXT("Mumbai-Bajaj-RE-Passenger-View"), {-76.0, -8.0, 130.0}, {38.0, 0.0, 105.0}, 102.0f},
                {TEXT("Mumbai-Bajaj-RE-Fare-Meter"), {25.0, -26.0, 127.0}, {78.5, -35.5, 107.5}, 41.0f},
                {TEXT("Mumbai-Bajaj-RE-Wipers-Parked"), {240.0, -12.0, 152.0}, {103.0, 0.0, 118.0}, 56.0f},
                {TEXT("Mumbai-Bajaj-RE-Wipers-Sweeping"), {240.0, -12.0, 152.0}, {103.0, 0.0, 118.0}, 56.0f, true},
            }},
            {TEXT("/Game/ModelLibrary/TataAceGold/TataAceGold.TataAceGold"), TEXT("Tata Ace Gold"), 2, {
                {TEXT("Mumbai-Tata-Ace-Gold"), {363.0, -360.0, 183.0}, {25.0, 0.0, 89.0}, 62.0f},
                {TEXT("Mumbai-Tata-Ace-Gold-Side"), {0.0, -470.0, 126.0}, {6.0, 0.0, 91.0}, 64.0f},
                {TEXT("Mumbai-Tata-Ace-Gold-Rear"), {-370.0, 358.0, 194.0}, {-20.0, 0.0, 88.0}, 62.0f},
                {TEXT("Mumbai-Tata-Ace-Gold-Cab"), {94.0, -42.0, 139.0}, {151.0, 35.0, 102.0}, 86.0f},
                {TEXT("Mumbai-Tata-Ace-Gold-Wipers-Parked"), {328.0, -14.0, 162.0}, {170.0, 0.0, 138.0}, 57.0f},
                {TEXT("Mumbai-Tata-Ace-Gold-Wipers-Sweeping"), {328.0, -14.0, 162.0}, {170.0, 0.0, 138.0}, 57.0f, true},
            }},
            {TEXT("/Game/ModelLibrary/ErtigaTourM/ErtigaTourM.ErtigaTourM"), TEXT("Ertiga Tour M"), 2, {
                {TEXT("Mumbai-Ertiga-Tour-M"), {366.0, -372.0, 176.0}, {20.0, 0.0, 82.0}, 63.0f},
                {TEXT("Mumbai-Ertiga-Tour-M-Side"), {0.0, -520.0, 124.0}, {6.0, 0.0, 88.0}, 63.0f},
                {TEXT("Mumbai-Ertiga-Tour-M-Rear"), {-398.0, 373.0, 171.0}, {-22.0, 0.0, 86.0}, 61.0f},
                {TEXT("Mumbai-Ertiga-Tour-M-Pillars"), {20.0, -300.0, 156.0}, {18.0, 0.0, 135.0}, 54.0f},
                {TEXT("Mumbai-Ertiga-Tour-M-Cabin"), {-48.0, -17.0, 128.0}, {75.0, 24.0, 91.0}, 85.0f},
                {TEXT("Mumbai-Ertiga-Tour-M-Wipers-Parked"), {278.0, -17.0, 153.0}, {88.0, 0.0, 129.0}, 56.0f},
                {TEXT("Mumbai-Ertiga-Tour-M-Wipers-Sweeping"), {278.0, -17.0, 153.0}, {88.0, 0.0, 129.0}, 56.0f, true},
            }},
        };

        FAutomationTestBase& Test;
        const double Deadline;
        TWeakObjectPtr<ACameraActor> Camera;
        TWeakObjectPtr<AStaticMeshActor> Vehicle;
        TWeakObjectPtr<URanwarVehicleWipersComponent> Wipers;
        TArray<FVector> Pivots;
        double ReadyAt = 0.0;
        int32 ModelIndex = 0;
        int32 AngleIndex = 0;
        bool bPositioned = false;
        bool bRequested = false;
    };

    class FCheckRanwarStreetDrive final : public IAutomationLatentCommand
    {
    public:
        FCheckRanwarStreetDrive(FAutomationTestBase& InTest, int32 InRoad)
            : Test(InTest), Road(InRoad), Deadline(FPlatformTime::Seconds() + 600.0)
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (Now >= Deadline)
            {
                if (Player)
                {
                    DriveInput(*Player, 0.0f, 0.0f);
                    if (bBrakeCapture && (BrakePhase == 1 || BrakePhase == 3))
                    {
                        SendBrakeKey(*Player, false);
                    }
                }
                Test.AddError(TEXT("The Ranwar street drive exceeded ten minutes."));
                return true;
            }
            if (!Player || !Player->IsLocalController())
            {
                return false;
            }

            ARanwarVehicle* Car = Vehicle.Get();
            if (!Car)
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                return Walker && !Start(*World, *Player, *Walker, Now);
            }
            if (!Test.TestTrue(TEXT("The same local player drives the survey hatchback"), Player->GetPawn() == Car && Car->HasDriver()))
            {
                return true;
            }
            if (bCheckWiperInput && !bWiperInputChecked)
            {
                if (WiperCheckAt == 0.0)
                {
                    for (const EInputEvent Event : {IE_Pressed, IE_Released})
                    {
                        Player->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::V, Event, 0));
                    }
                    WiperCheckAt = Now + 0.4;
                }
                else if (Now >= WiperCheckAt)
                {
                    const auto* Wipers = Car->FindComponentByClass<URanwarVehicleWipersComponent>();
                    if (Test.TestTrue(TEXT("The driver's V action starts the taxi wipers"), Wipers && Wipers->IsRunning()))
                    {
                        Test.AddInfo(TEXT("The driver's V input started both taxi wipers."));
                    }
                    bWiperInputChecked = true;
                }
            }
            const FVector Position = Car->GetActorLocation();
            DistanceDriven += FVector::Dist2D(PreviousPosition, Position);
            PreviousPosition = Position;

            if (Waypoint < Route.Points.Num())
            {
                const FWalkaroundPoint& Point = Route.Points[Waypoint];
                const FVector From = Route.Points[Waypoint - 1].Position;
                const FVector Along = (Point.Position - From).GetSafeNormal2D();
                const double PastWaypoint = FVector::DotProduct(Position - Point.Position, Along);
                const double SideError = FVector::Dist2D(Position, Point.Position + Along * PastWaypoint);
                if (FVector::Dist2D(Position, Point.Position) <= 150.0 || (PastWaypoint >= 0.0 && SideError <= 230.0))
                {
                    if (Point.bCheckVaidyaSurface && IsOnVaidyaSurface(*World, *Car, true))
                    {
                        ++VaidyaAsphaltSamples;
                    }
                    if (!Point.Photo.IsEmpty())
                    {
                        Capture(Point.Photo);
                    }
                    ++Waypoint;
                    ProgressPosition = Position;
                    ProgressTime = Now;
                }
            }
            if (Waypoint == Route.Points.Num() || FinishAt > 0.0)
            {
                DriveInput(*Player, 0.0f, 0.0f);
                if (FinishAt == 0.0)
                {
                    FinishAt = Now;
                    if (Route.VaidyaRouteLength > 0.0)
                    {
                        Test.TestTrue(TEXT("The hatchback drove the connected Vaidya leg at normal gameplay scale"),
                            DistanceDriven >= Route.VaidyaRouteLength * 0.85);
                        Test.TestTrue(FString::Printf(TEXT("The hatchback touched Vaidya's asphalt collision at %d exterior waypoints"),
                            VaidyaAsphaltSamples), VaidyaAsphaltSamples >= 2);
                    }
                    if (Route.BandraExtensionLength > 0.0)
                    {
                        Test.TestTrue(TEXT("The hatchback drove the Bandra extension at gameplay scale"),
                            DistanceDriven >= Route.BandraExtensionLength * 0.85);
                    }
                    Test.AddInfo(FString::Printf(TEXT("Drove %.1f m through %s in one continuous leg."), DistanceDriven * 0.01, *Route.Name));
                }
                if (bBrakeCapture && Waypoint == Route.Points.Num())
                {
                    if (!CaptureBrakePhase(*World, *Player, *Car))
                    {
                        return false;
                    }
                }
                else if (Now - FinishAt < 2.0)
                {
                    return false;
                }
                for (const FString& Photo : Photos)
                {
                    Test.TestTrue(FString::Printf(TEXT("Captured %s"), *FPaths::GetCleanFilename(Photo)), FPaths::FileExists(Photo));
                }
                if (Car->ExitDriver())
                {
                    Car->Destroy();
                }
                return true;
            }

            if (FVector::DistSquared2D(Position, ProgressPosition) >= FMath::Square(90.0))
            {
                ProgressPosition = Position;
                ProgressTime = Now;
            }
            if (Now - ProgressTime > 10.0)
            {
                Test.AddError(FString::Printf(TEXT("%s drive stalled after %.1f m at waypoint %d/%d near %s (%.1f%% vehicle condition)."),
                    *Route.Name, DistanceDriven * 0.01, Waypoint, Route.Points.Num() - 1,
                    *Position.ToCompactString(), Car->GetCondition()));
                Capture(TEXT("Drive-stall"));
                FinishAt = Now;
                DriveInput(*Player, 0.0f, 0.0f);
                return false;
            }

            const FVector Aim = LookAhead(Position, FMath::Clamp(Car->GetVelocity().Size2D() * 0.7, 210.0, 330.0));
            const double Error = FMath::FindDeltaAngleDegrees(Car->GetActorRotation().Yaw, (Aim - Position).Rotation().Yaw);
            const float Steer = static_cast<float>(FMath::Clamp(Error / 35.0, -1.0, 1.0));
            // At full condition 0.22 caps the hatchback at 4.84 m/s, below the game's damage threshold.
            const float Throttle = static_cast<float>(FMath::GetMappedRangeValueClamped(
                FVector2D(7.0, 42.0), FVector2D(0.22, 0.095), FMath::Abs(Error)));
            DriveInput(*Player, Throttle, Steer);
            return false;
        }

    private:
        bool Start(UWorld& World, APlayerController& Player, ARanwarCharacter& Walker, double Now)
        {
            if (!BuildStreetSurvey(Test, World, true, Road, Route))
            {
                return false;
            }
            const FVector StartPoint = Route.Points[0].Position;
            const FVector Along = (Route.Points[1].Position - StartPoint).GetSafeNormal2D();
            ARanwarVehicle* Car = World.SpawnActor<ARanwarVehicle>(StartPoint + FVector(0.0, 0.0, 500.0), Along.Rotation());
            if (!Test.TestNotNull(TEXT("A stock Ranwar hatchback spawns for the survey"), Car))
            {
                return false;
            }
            const UBoxComponent* Chassis = CastChecked<UBoxComponent>(Car->GetRootComponent());
            const double Side = Chassis->GetScaledBoxExtent().Y + Walker.GetCapsuleComponent()->GetScaledCapsuleRadius() + 45.0;
            for (const double Offset : {0.0, 200.0, -200.0})
            {
                const FVector Entry = StartPoint + Along * Offset;
                if (!Car->PlaceOnGround(Entry, Along.Rotation()))
                {
                    continue;
                }
                const FVector Across = Car->GetActorRightVector() * Side;
                for (const FVector& Stand : {Entry + Across, Entry - Across})
                {
                    if (PlaceWalkerOnClearGround(World, Walker, Stand) && Car->TryEnter(&Walker))
                    {
                        Vehicle = Car;
                        PreviousPosition = ProgressPosition = Car->GetActorLocation();
                        ProgressTime = Now;
                        Test.AddInfo(FString::Printf(TEXT("Driving %s in the road's left-hand lane from %s."), *Route.Name,
                            *PreviousPosition.ToCompactString()));
                        return Test.TestTrue(TEXT("Omkar possesses the stock hatchback"), Player.GetPawn() == Car);
                    }
                }
            }
            Car->Destroy();
            Test.AddError(FString::Printf(TEXT("No clear hatchback entry for %s at %s."), *Route.Name, *StartPoint.ToCompactString()));
            return false;
        }

        static void SendBrakeKey(APlayerController& Player, bool bPressed)
        {
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0),
                EKeys::SpaceBar, bPressed ? IE_Pressed : IE_Released, 0));
        }

        bool CaptureBrakePhase(UWorld& World, APlayerController& Player, ARanwarVehicle& Car)
        {
            // Game time gives each held state enough rendered frames even when offscreen capture is slow.
            static constexpr double Durations[] = {0.45, 0.70, 0.55, 0.70, 0.65};
            const double Time = World.GetTimeSeconds();
            if (BrakePhaseAt < 0.0)
            {
                BrakePhaseAt = Time;
                SendBrakeKey(Player, false);
            }
            if (Time - BrakePhaseAt < Durations[BrakePhase])
            {
                return false;
            }
            const bool bPressed = BrakePhase == 1 || BrakePhase == 3;
            const UStaticMeshComponent* Visual = Car.GetVehicleMesh();
            const UStaticMesh* Body = Visual ? Visual->GetStaticMesh() : nullptr;
            const auto LensLevel = [Visual, Body](FName Name)
            {
                if (Body)
                {
                    for (int32 Index = 0; Index < Body->GetStaticMaterials().Num(); ++Index)
                    {
                        const UMaterialInterface* Source = Body->GetMaterial(Index);
                        if (Source && Source->GetFName() == Name)
                        {
                            auto* Dynamic = Cast<UMaterialInstanceDynamic>(Visual->GetMaterial(Index));
                            return Dynamic ? Dynamic->K2_GetScalarParameterValue(TEXT("WagonRRearLampLevel")) : -1.0f;
                        }
                    }
                }
                return -1.0f;
            };
            const float Tail = LensLevel(TEXT("Hatchback_TailStop"));
            const float High = LensLevel(TEXT("Hatchback_HighStop"));
            const bool bExpected = bPressed ? Tail > 0.85f && High > 0.70f
                : Tail >= 0.0f && Tail <= 0.23f && FMath::IsNearlyZero(High);
            Test.TestTrue(FString::Printf(TEXT("WagonR brake capture phase %d pressed=%d game=%.3f tail=%.3f high=%.3f"),
                BrakePhase, bPressed, Time, Tail, High), bExpected);
            ++BrakePhase;
            if (BrakePhase == static_cast<int32>(UE_ARRAY_COUNT(Durations)))
            {
                return true;
            }
            BrakePhaseAt = Time;
            SendBrakeKey(Player, BrakePhase == 1 || BrakePhase == 3);
            return false;
        }

        FVector LookAhead(const FVector& Position, double Distance) const
        {
            const FVector Previous = Route.Points[Waypoint - 1].Position;
            const FVector Next = Route.Points[Waypoint].Position;
            Distance += FMath::Clamp(FVector::DotProduct(Position - Previous, (Next - Previous).GetSafeNormal2D()),
                0.0, FVector::Dist2D(Previous, Next));
            for (int32 Index = Waypoint; Index < Route.Points.Num(); ++Index)
            {
                const FVector A = Route.Points[Index - 1].Position;
                const FVector B = Route.Points[Index].Position;
                const double Length = FVector::Dist2D(A, B);
                if (Distance <= Length && Length > UE_SMALL_NUMBER)
                {
                    return FMath::Lerp(A, B, Distance / Length);
                }
                Distance -= Length;
            }
            return Route.Points.Last().Position;
        }

        void Capture(const FString& Name)
        {
            // DUMPMOVIE owns the rendered frames during this opt-in proof.
            if (bBrakeCapture)
            {
                return;
            }
            const FString Output = FPaths::Combine(FPaths::ScreenShotDir(), FString(TEXT("Drive-")) + Name + TEXT(".png"));
            if (Test.TestFalse(TEXT("The drive screenshot path must start empty"), FPaths::FileExists(Output)))
            {
                FScreenshotRequest::RequestScreenshot(Output, true, false);
                Photos.Add(Output);
            }
        }

        FAutomationTestBase& Test;
        const int32 Road;
        const double Deadline;
        FWalkaroundLeg Route;
        TWeakObjectPtr<ARanwarVehicle> Vehicle;
        TArray<FString> Photos;
        FVector PreviousPosition = FVector::ZeroVector;
        FVector ProgressPosition = FVector::ZeroVector;
        int32 Waypoint = 1;
        int32 VaidyaAsphaltSamples = 0;
        double ProgressTime = 0.0;
        double FinishAt = 0.0;
        double DistanceDriven = 0.0;
        double WiperCheckAt = 0.0;
        const bool bCheckWiperInput = FParse::Param(FCommandLine::Get(), TEXT("RanwarCheckDriverWipers"));
        const bool bBrakeCapture = FParse::Param(FCommandLine::Get(), TEXT("RanwarSurveyBrakeCapture"));
        bool bWiperInputChecked = false;
        int32 BrakePhase = 0;
        double BrakePhaseAt = -1.0;
    };

    #include "RanwarBulletTourCapture.inl"

    class FCheckRanwarFareMeterDrive final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarFareMeterDrive(FAutomationTestBase& InTest)
            : Test(InTest), bExtendedDrive(FParse::Param(FCommandLine::Get(), TEXT("RanwarFareLongDrive"))),
              Deadline(FPlatformTime::Seconds() + (bExtendedDrive ? 600.0 : 240.0))
        {
        }

        bool Update() override
        {
            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            const double Now = FPlatformTime::Seconds();
            if (Now >= Deadline)
            {
                Test.AddError(FString::Printf(TEXT("Fare meter drive timed out on vehicle %d, stage %d."),
                    VehicleIndex, static_cast<int32>(Stage)));
                if (World && Player)
                {
                    Cleanup(*World, *Player);
                }
                return true;
            }
            if (!Player || !Player->IsLocalController() || !Player->GetPawn())
            {
                return false;
            }

            if (Stage == EStage::Mount)
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Walker)
                {
                    return false;
                }
                if (!Mount(*World, *Walker, Now))
                {
                    Cleanup(*World, *Player);
                    return true;
                }
                return false;
            }

            ARanwarVehicle* Car = Vehicle.Get();
            if (!Test.TestTrue(TEXT("The local player remains in the metered vehicle"),
                Car && Player->GetPawn() == Car && Car->HasDriver()))
            {
                Cleanup(*World, *Player);
                return true;
            }
            if (RunStage(*World, *Player, *Car, Now))
            {
                Cleanup(*World, *Player);
                return true;
            }
            return false;
        }

    private:
        enum class EStage : uint8 { Mount, Start, Drive, Brake, RestartLeg, Wait, Stop, Street, Cabin, Reset, Night, Finish };

        static constexpr double ExtendedLegMetres = 88.0;
        static constexpr double ExtendedTripMetres = 1660.0;
        static constexpr double ExtendedDistanceModeMetres = 1600.0;

        struct FVehicleRun
        {
            ERanwarVehicleKind Kind;
            const TCHAR* Label;
            int32 DayPaise;
            int32 NightPaise;
            int32 PaisePerKilometre;
            FVector CameraEye;
            FVector CameraTarget;
        };

        static void Input(APlayerController& Player, const FKey& Key, EInputEvent Event)
        {
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key, Event, 0));
        }

        static void TapMeter(APlayerController& Player)
        {
            Input(Player, EKeys::F, IE_Pressed);
            Input(Player, EKeys::F, IE_Released);
        }

        bool Mount(UWorld& World, ARanwarCharacter& Walker, double Now)
        {
            constexpr int32 HillWestExit = 5;
            if (VehicleIndex == 0)
            {
                ARanwarEnvironment* Environment = Cast<ARanwarEnvironment>(
                    UGameplayStatics::GetActorOfClass(&World, ARanwarEnvironment::StaticClass()));
                if (!Test.TestNotNull(TEXT("Ranwar's clock is present for the meter"), Environment)
                    || !BuildStreetSurvey(Test, World, true, HillWestExit, Route))
                {
                    return false;
                }
                if (bExtendedDrive)
                {
                    // The first two points approach the Waroda junction on the ambient traffic circuit.
                    // Repeat the section west of that junction so each leg has the same clear start.
                    constexpr int32 FirstWestExitPoint = 2;
                    if (!Test.TestTrue(TEXT("Hill Road has a separate west-exit segment"), Route.Points.Num() > FirstWestExitPoint + 1))
                    {
                        return false;
                    }
                    Route.Points.RemoveAt(0, FirstWestExitPoint);
                    FVector& WestStart = Route.Points[0].Position;
                    WestStart += (Route.Points[1].Position - WestStart).GetSafeNormal2D() * 1000.0;
                    UE_LOG(LogTemp, Display, TEXT("Long fare drive starts west of the Waroda junction at %s."),
                        *WestStart.ToCompactString());
                }
                Clock = Environment;
                ClockBefore = Environment->GetTimeMinutes();
                DilationBefore = UGameplayStatics::GetGlobalTimeDilation(&World);
            }
            Clock->SetTimeMinutes(720.0);
            const FVehicleRun& Run = Runs[VehicleIndex];
            const FVector Start = Route.Points[0].Position;
            const FVector Along = (Route.Points[1].Position - Start).GetSafeNormal2D();
            const FRotator Heading = Along.Rotation();
            ARanwarVehicle* Car = World.SpawnActor<ARanwarVehicle>(Start + FVector(0.0, 0.0, 500.0), Heading);
            if (!Test.TestNotNull(TEXT("A stock fare-meter vehicle spawns"), Car))
            {
                return false;
            }
            Vehicle = Car;
            Car->SetVehicleKind(Run.Kind);
            if (!Test.TestTrue(TEXT("The production dashboard meter is installed"), Car->HasFareMeter()))
            {
                return false;
            }
            const UBoxComponent* Chassis = CastChecked<UBoxComponent>(Car->GetRootComponent());
            const double Side = Chassis->GetScaledBoxExtent().Y + Walker.GetCapsuleComponent()->GetScaledCapsuleRadius() + 45.0;
            for (const double Offset : {0.0, 200.0, -200.0})
            {
                const FVector Entry = Start + Along * Offset;
                if (!Car->PlaceOnGround(Entry, Heading))
                {
                    continue;
                }
                const FVector Across = Car->GetActorRightVector() * Side;
                for (const FVector& Stand : {Entry + Across, Entry - Across})
                {
                    if (PlaceWalkerOnClearGround(World, Walker, Stand) && Car->TryEnter(&Walker))
                    {
                        GroundEntry = Entry;
                        EntryHeading = Heading;
                        Waypoint = 1;
                        LastPosition = Car->GetActorLocation();
                        ProgressPosition = LastPosition;
                        ObservedMetres = 0.0;
                        LegStartMetres = 0.0;
                        CompletedLegs = 0;
                        ProgressAt = Now;
                        Stage = EStage::Start;
                        StageAt = Now;
                        return true;
                    }
                }
            }
            Test.AddError(FString::Printf(TEXT("No clear %s entry at the western Hill Road route."), Run.Label));
            return false;
        }

        bool RunStage(UWorld& World, APlayerController& Player, ARanwarVehicle& Car, double Now)
        {
            const FVehicleRun& Run = Runs[VehicleIndex];
            const FRanwarFareMeter& Meter = Car.GetFareMeter();
            const auto* Display = Car.FindComponentByClass<URanwarFareMeterDisplayComponent>();
            switch (Stage)
            {
            case EStage::Mount:
                break;
            case EStage::Start:
                if (Now - StageAt < 0.3)
                {
                    break;
                }
                if (!bKeySent)
                {
                    Test.TestTrue(TEXT("The meter begins available"), Meter.GetState() == ERanwarFareMeterState::Available);
                    TapMeter(Player);
                    bKeySent = true;
                }
                else if (Meter.GetState() == ERanwarFareMeterState::Engaged)
                {
                    Test.TestEqual(TEXT("F starts the correct daytime minimum"), Meter.GetFarePaise(), Run.DayPaise);
                    Test.TestTrue(TEXT("The dashboard lights up with the active hire fare"), Display && Display->HasDisplay()
                        && Display->GetLitSegmentCount() > 4
                        && Display->GetDisplayedFare() == FString::Printf(TEXT("%d.00"), Run.DayPaise / 100));
                    if (bExtendedDrive)
                    {
                        UGameplayStatics::SetGlobalTimeDilation(&World, 3.0f);
                    }
                    ProgressAt = Now;
                    SetStage(EStage::Drive, Now);
                }
                else if (Now - StageAt > 3.0)
                {
                    Test.AddError(TEXT("The meter's F binding did not engage the trip."));
                    return true;
                }
                break;
            case EStage::Drive:
                SamplePosition(Car);
                if (HasCompletedDrive(Meter)
                    || (bExtendedDrive && ObservedMetres - LegStartMetres >= ExtendedLegMetres))
                {
                    DriveInput(Player, 0.0f, 0.0f);
                    Input(Player, EKeys::SpaceBar, IE_Pressed);
                    SetStage(EStage::Brake, Now);
                }
                else if (!DriveRoute(Player, Car, Now))
                {
                    return true;
                }
                break;
            case EStage::Brake:
                SamplePosition(Car);
                if (Now - StageAt > (bExtendedDrive ? 0.15 : 0.4) && Car.GetSpeedKph() < 0.05)
                {
                    ++CompletedLegs;
                    if (!Test.TestTrue(TEXT("The live odometer measures the Hill Road drive"),
                        FMath::IsNearlyEqual(Meter.GetDistanceMetres(), ObservedMetres, 3.0)))
                    {
                        return true;
                    }
                    if (!HasCompletedDrive(Meter))
                    {
                        SetStage(EStage::RestartLeg, Now);
                        break;
                    }
                    WaitStarted = Meter.GetWaitingSeconds();
                    ParkedMetres = Meter.GetDistanceMetres();
                    ParkedDistanceModeMetres = Meter.GetDistanceInDistanceModeMetres();
                    FareBeforeWaiting = Meter.GetFarePaise();
                    if (bExtendedDrive)
                    {
                        const int32 DistanceOnlyFare = FareAt(Run, ParkedDistanceModeMetres, 0.0);
                        Test.TestTrue(TEXT("Distance alone earns a fare step beyond the 1.5 km minimum"),
                            DistanceOnlyFare > Run.DayPaise);
                        Test.TestEqual(TEXT("The parked meter applies the distance tariff plus earlier low-speed time"),
                            FareBeforeWaiting, FareAt(Run, ParkedDistanceModeMetres, WaitStarted));
                        CheckDistanceDisplay(Meter, Display);
                        Test.AddInfo(FString::Printf(TEXT("%s completed %d Hill Road driving legs, physically covering %.1f m. "
                            "Distance mode recorded %.1f m for a distance-only fare of INR %d. "
                            "The meter read INR %d before the separate wait, including %.1f s of earlier low-speed time."),
                            Run.Label, CompletedLegs, ParkedMetres, ParkedDistanceModeMetres, DistanceOnlyFare / 100,
                            FareBeforeWaiting / 100, WaitStarted));
                    }
                    UGameplayStatics::SetGlobalTimeDilation(&World, IsLongRickshawWait() ? 20.0f : 4.0f);
                    SetStage(EStage::Wait, Now);
                }
                break;
            case EStage::RestartLeg:
            {
                const double DistanceBeforeReposition = Meter.GetDistanceMetres();
                if (Car.PlaceOnGround(GroundEntry, EntryHeading))
                {
                    Test.TestEqual(TEXT("Repositioning the stationary vehicle does not add odometer distance"),
                        Meter.GetDistanceMetres(), DistanceBeforeReposition);
                    UE_LOG(LogTemp, Display, TEXT("%s fare drive: %d Hill Road legs, %.1f m driven."),
                        Run.Label, CompletedLegs, ObservedMetres);
                    LegStartMetres = ObservedMetres;
                    LastPosition = Car.GetActorLocation();
                    ProgressPosition = LastPosition;
                    ProgressAt = Now;
                    Waypoint = 1;
                    Input(Player, EKeys::SpaceBar, IE_Released);
                    SetStage(EStage::Drive, Now);
                }
                else if (Now - StageAt > 12.0)
                {
                    Test.AddError(TEXT("The Hill Road start stayed blocked between fare-meter driving legs."));
                    return true;
                }
                break;
            }
            case EStage::Wait:
                if (Meter.GetWaitingSeconds() - WaitStarted >= (IsLongRickshawWait() ? 960.0 : 60.0))
                {
                    UGameplayStatics::SetGlobalTimeDilation(&World, DilationBefore);
                    Test.TestTrue(TEXT("The meter accumulates a whole waiting minute while stationary"),
                        FMath::IsNearlyEqual(Meter.GetDistanceMetres(), ParkedMetres, 0.02));
                    if (bExtendedDrive)
                    {
                        ExpectedStoppedFare = FareAt(Run, ParkedDistanceModeMetres, Meter.GetWaitingSeconds());
                        Test.TestTrue(TEXT("A stationary minute adds fare without adding distance-mode metres"),
                            Meter.GetFarePaise() > FareBeforeWaiting
                            && FMath::IsNearlyEqual(Meter.GetDistanceInDistanceModeMetres(), ParkedDistanceModeMetres, 0.02));
                        CheckDistanceDisplay(Meter, Display);
                        Test.AddInfo(FString::Printf(TEXT("%s waited %.1f s without moving. The fare rose from INR %d to INR %d."),
                            Run.Label, Meter.GetWaitingSeconds() - WaitStarted, FareBeforeWaiting / 100, Meter.GetFarePaise() / 100));
                    }
                    else
                    {
                        // Over 100 m driven plus 16 minutes waiting crosses the 1.7 km fare step.
                        ExpectedStoppedFare = IsLongRickshawWait() ? 3100 : Run.DayPaise;
                    }
                    Test.TestEqual(TEXT("The travelled distance and waiting produce the expected fare"),
                        Meter.GetFarePaise(), ExpectedStoppedFare);
                    TapMeter(Player);
                    SetStage(EStage::Stop, Now);
                }
                break;
            case EStage::Stop:
                if (Meter.GetState() != ERanwarFareMeterState::Stopped)
                {
                    if (Now - StageAt > 3.0)
                    {
                        Test.AddError(TEXT("The meter's F binding did not stop the trip."));
                        return true;
                    }
                    break;
                }
                if (!bKeySent)
                {
                    StoppedElapsed = Meter.GetElapsedSeconds();
                    StoppedWaiting = Meter.GetWaitingSeconds();
                    StoppedMetres = Meter.GetDistanceMetres();
                    bKeySent = true;
                    StageAt = Now;
                    break;
                }
                if (Now - StageAt >= 1.5)
                {
                    Test.TestTrue(TEXT("Stop freezes the fare, physical distance, elapsed time and waiting time"),
                        Meter.GetFarePaise() == ExpectedStoppedFare && Meter.GetElapsedSeconds() == StoppedElapsed
                        && Meter.GetWaitingSeconds() == StoppedWaiting && Meter.GetDistanceMetres() == StoppedMetres);
                    if (bExtendedDrive)
                    {
                        CheckDistanceDisplay(Meter, Display);
                    }
                    Test.AddInfo(FString::Printf(TEXT("%s drove %.1f m on western Hill Road, waited %.1f seconds and stopped at INR %d."),
                        Run.Label, StoppedMetres, StoppedWaiting, Meter.GetFarePaise() / 100));
                    SetStage(EStage::Street, Now);
                }
                break;
            case EStage::Street:
                if (TakePhoto(Run, TEXT("Street"), Now))
                {
                    ACameraActor* CabCamera = World.SpawnActor<ACameraActor>();
                    if (!Test.TestNotNull(TEXT("A meter close-up camera spawns"), CabCamera))
                    {
                        return true;
                    }
                    Camera = CabCamera;
                    const FTransform Frame = Car.GetVehicleMesh()->GetComponentTransform();
                    const FVector Eye = Frame.TransformPosition(Run.CameraEye);
                    const FVector Target = Frame.TransformPosition(Run.CameraTarget);
                    CabCamera->SetActorLocationAndRotation(Eye, (Target - Eye).Rotation());
                    CabCamera->GetCameraComponent()->SetFieldOfView(38.0f);
                    Player.SetViewTarget(CabCamera);
                    SetStage(EStage::Cabin, Now);
                }
                break;
            case EStage::Cabin:
                if (TakePhoto(Run, TEXT("Cabin"), Now))
                {
                    Player.SetViewTarget(&Car);
                    Camera->Destroy();
                    Camera.Reset();
                    TapMeter(Player);
                    SetStage(EStage::Reset, Now);
                }
                break;
            case EStage::Reset:
                if (Meter.GetState() == ERanwarFareMeterState::Available)
                {
                    Test.TestTrue(TEXT("Reset clears the trip and restores the available dashboard"),
                        Meter.GetFarePaise() == 0 && Meter.GetDistanceMetres() == 0.0 && Meter.GetWaitingSeconds() == 0.0
                        && Display && Display->GetDisplayedFare() == TEXT("----"));
                    Clock->SetTimeMinutes(120.0);
                    TapMeter(Player);
                    SetStage(EStage::Night, Now);
                }
                else if (Now - StageAt > 3.0)
                {
                    Test.AddError(TEXT("The meter's F binding did not reset the trip."));
                    return true;
                }
                break;
            case EStage::Night:
                if (Meter.GetState() == ERanwarFareMeterState::Engaged)
                {
                    Test.TestEqual(TEXT("A 02:00 hire uses the correct midnight minimum"), Meter.GetFarePaise(), Run.NightPaise);
                    Test.TestEqual(TEXT("The midnight tariff is 25 percent higher"), Meter.GetRateMultiplier(), 1.25);
                    TapMeter(Player);
                    SetStage(EStage::Finish, Now);
                }
                else if (Now - StageAt > 3.0)
                {
                    Test.AddError(TEXT("The meter did not start after resetting in the same cab."));
                    return true;
                }
                break;
            case EStage::Finish:
                if (Meter.GetState() == ERanwarFareMeterState::Stopped)
                {
                    Input(Player, EKeys::SpaceBar, IE_Released);
                    if (!Test.TestTrue(TEXT("The player can leave the parked metered vehicle"), Car.ExitDriver()))
                    {
                        return true;
                    }
                    Car.Destroy();
                    Vehicle.Reset();
                    ++VehicleIndex;
                    if (VehicleIndex == UE_ARRAY_COUNT(Runs))
                    {
                        return true;
                    }
                    SetStage(EStage::Mount, Now);
                }
                break;
            }
            return false;
        }

        void SamplePosition(const ARanwarVehicle& Car)
        {
            const FVector Position = Car.GetActorLocation();
            ObservedMetres += FVector::Dist2D(LastPosition, Position) * 0.01;
            LastPosition = Position;
        }

        bool IsLongRickshawWait() const
        {
            return bLongWait && !bExtendedDrive && Runs[VehicleIndex].Kind == ERanwarVehicleKind::Rickshaw;
        }

        bool HasCompletedDrive(const FRanwarFareMeter& Meter) const
        {
            return bExtendedDrive ? ObservedMetres >= ExtendedTripMetres
                && Meter.GetDistanceInDistanceModeMetres() >= ExtendedDistanceModeMetres : ObservedMetres >= 105.0;
        }

        static int32 FareAt(const FVehicleRun& Run, double DistanceModeMetres, double WaitingSeconds)
        {
            const double EquivalentMetres = DistanceModeMetres + WaitingSeconds * (100.0 / 60.0);
            const int32 Steps = FMath::Max(15, FMath::FloorToInt32((EquivalentMetres + 1.e-6) / 100.0));
            return FMath::RoundToInt32(Steps * Run.PaisePerKilometre / 1000.0) * 100;
        }

        void CheckDistanceDisplay(const FRanwarFareMeter& Meter, const URanwarFareMeterDisplayComponent* Display)
        {
            Test.TestTrue(TEXT("The cabin odometer shows the same distance as the HUD"),
                Display && Display->GetDisplayedDistance() == Meter.GetDistanceText());
        }

        bool DriveRoute(APlayerController& Player, const ARanwarVehicle& Car, double Now)
        {
            const FVector Position = Car.GetActorLocation();
            const FVector Current = Route.Points[Waypoint].Position;
            const FVector Along = (Current - Route.Points[Waypoint - 1].Position).GetSafeNormal2D();
            const double AlongError = FVector::DotProduct(Position - Current, Along);
            if (FVector::Dist2D(Position, Current) <= 150.0
                || (AlongError >= 0.0 && FVector::Dist2D(Position, Current + Along * AlongError) <= 230.0))
            {
                ++Waypoint;
            }
            if (FVector::DistSquared2D(Position, ProgressPosition) >= FMath::Square(90.0))
            {
                ProgressPosition = Position;
                ProgressAt = Now;
            }
            if (Waypoint == Route.Points.Num() || Now - ProgressAt > 12.0)
            {
                FHitResult Obstruction;
                if (const UBoxComponent* Chassis = Cast<UBoxComponent>(Car.GetRootComponent()))
                {
                    const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarFareDriveObstruction), true, &Car);
                    const FCollisionResponseParams Responses(Chassis->GetCollisionResponseToChannels());
                    Car.GetWorld()->SweepSingleByChannel(Obstruction, Position, Position + Car.GetActorForwardVector() * 300.0,
                        Car.GetActorQuat(), Chassis->GetCollisionObjectType(),
                        FCollisionShape::MakeBox(Chassis->GetScaledBoxExtent() - FVector(1.0)), Query, Responses);
                }
                Test.AddError(FString::Printf(TEXT("%s did not complete fare-meter leg %d after %.1f m total near %s. "
                    "Waypoint %d/%d, speed %.1f km/h, ahead %s/%s."),
                    Runs[VehicleIndex].Label, CompletedLegs + 1, ObservedMetres, *Position.ToCompactString(),
                    Waypoint, Route.Points.Num(), Car.GetSpeedKph(), *GetNameSafe(Obstruction.GetActor()),
                    *GetNameSafe(Obstruction.GetComponent())));
                return false;
            }

            const FVector From = Route.Points[Waypoint - 1].Position;
            const FVector To = Route.Points[Waypoint].Position;
            double LookAhead = FMath::Clamp(Car.GetVelocity().Size2D() * 0.7, 210.0, 330.0)
                + FMath::Clamp(FVector::DotProduct(Position - From, (To - From).GetSafeNormal2D()),
                    0.0, FVector::Dist2D(From, To));
            FVector Aim = Route.Points.Last().Position;
            for (int32 Index = Waypoint; Index < Route.Points.Num(); ++Index)
            {
                const FVector A = Route.Points[Index - 1].Position;
                const FVector B = Route.Points[Index].Position;
                const double Length = FVector::Dist2D(A, B);
                if (LookAhead <= Length && Length > UE_SMALL_NUMBER)
                {
                    Aim = FMath::Lerp(A, B, LookAhead / Length);
                    break;
                }
                LookAhead -= Length;
            }
            const double Error = FMath::FindDeltaAngleDegrees(Car.GetActorRotation().Yaw, (Aim - Position).Rotation().Yaw);
            const float Steering = static_cast<float>(FMath::Clamp(Error / 35.0, -1.0, 1.0));
            const FVector2D ThrottleRange = !bExtendedDrive ? FVector2D(0.22, 0.095)
                : Runs[VehicleIndex].Kind == ERanwarVehicleKind::Rickshaw ? FVector2D(0.50, 0.18) : FVector2D(0.30, 0.12);
            const float Throttle = static_cast<float>(FMath::GetMappedRangeValueClamped(
                FVector2D(7.0, 42.0), ThrottleRange, FMath::Abs(Error)));
            DriveInput(Player, Throttle, Steering);
            return true;
        }

        bool TakePhoto(const FVehicleRun& Run, const TCHAR* View, double Now)
        {
            if (Now - StageAt < 0.4)
            {
                return false;
            }
            const FString Path = FPaths::ScreenShotDir() / FString::Printf(TEXT("Fare-Meter-%s-%s.png"), Run.Label, View);
            if (!bKeySent && !FScreenshotRequest::IsScreenshotRequested())
            {
                Test.TestFalse(TEXT("The meter screenshot path starts empty"), FPaths::FileExists(Path));
                FScreenshotRequest::RequestScreenshot(Path, true, false);
                bKeySent = true;
                return false;
            }
            return bKeySent && FPaths::FileExists(Path) && !FScreenshotRequest::IsScreenshotRequested();
        }

        void SetStage(EStage Next, double Now)
        {
            Stage = Next;
            StageAt = Now;
            bKeySent = false;
        }

        void Cleanup(UWorld& World, APlayerController& Player)
        {
            DriveInput(Player, 0.0f, 0.0f);
            Input(Player, EKeys::SpaceBar, IE_Released);
            UGameplayStatics::SetGlobalTimeDilation(&World, DilationBefore);
            if (ARanwarEnvironment* Environment = Clock.Get())
            {
                Environment->SetTimeMinutes(ClockBefore);
            }
            if (ACameraActor* CabCamera = Camera.Get())
            {
                Player.SetViewTarget(Player.GetPawn());
                CabCamera->Destroy();
            }
            if (ARanwarVehicle* Car = Vehicle.Get())
            {
                Car->ExitDriver();
                Car->Destroy();
            }
        }

        const FVehicleRun Runs[2] = {
            {ERanwarVehicleKind::Hatchback, TEXT("Taxi"), 3300, 4100, 2190, {18.0, -19.0, 128.0}, {63.3, -13.0, 112.5}},
            {ERanwarVehicleKind::Rickshaw, TEXT("Rickshaw"), 2700, 3400, 1822, {25.0, -26.0, 127.0}, {78.5, -35.5, 107.5}},
        };
        FAutomationTestBase& Test;
        const bool bExtendedDrive;
        const double Deadline;
        FWalkaroundLeg Route;
        TWeakObjectPtr<ARanwarVehicle> Vehicle;
        TWeakObjectPtr<ARanwarEnvironment> Clock;
        TWeakObjectPtr<ACameraActor> Camera;
        EStage Stage = EStage::Mount;
        FVector LastPosition = FVector::ZeroVector;
        FVector ProgressPosition = FVector::ZeroVector;
        FVector GroundEntry = FVector::ZeroVector;
        FRotator EntryHeading = FRotator::ZeroRotator;
        double ClockBefore = 720.0;
        float DilationBefore = 1.0f;
        double StageAt = 0.0;
        double ProgressAt = 0.0;
        double ObservedMetres = 0.0;
        double LegStartMetres = 0.0;
        double WaitStarted = 0.0;
        double ParkedMetres = 0.0;
        double ParkedDistanceModeMetres = 0.0;
        double StoppedMetres = 0.0;
        double StoppedWaiting = 0.0;
        double StoppedElapsed = 0.0;
        int32 VehicleIndex = 0;
        int32 Waypoint = 1;
        int32 CompletedLegs = 0;
        int32 FareBeforeWaiting = 0;
        int32 ExpectedStoppedFare = 0;
        const bool bLongWait = FParse::Param(FCommandLine::Get(), TEXT("RanwarFareLongWait"));
        bool bKeySent = false;
    };

    bool IsFreshSmokeProfile()
    {
        FString UserDir;
        FParse::Value(FCommandLine::Get(), TEXT("UserDir="), UserDir);
        const FString Saved = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir());
        return !UserDir.IsEmpty() && !FPaths::IsRelative(UserDir) && FPaths::IsUnderDirectory(Saved, UserDir)
            && !UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress0"), 0)
            && !UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress1"), 0);
    }

    bool IsRenderedRanwarSurvey(FAutomationTestBase& Test)
    {
        if (IsFreshSmokeProfile() && FApp::CanEverRender() && FApp::IsUnattended()
            && FParse::Param(FCommandLine::Get(), TEXT("RanwarV1Smoke")))
        {
            return true;
        }
        Test.AddError(TEXT("Use a rendered launch with -unattended, -RanwarV1Smoke and a fresh absolute -UserDir."));
        return false;
    }

    enum class ERanwarSiteSet : uint8
    {
        District,
        VaidyaFrontages,
        VillageFrontages,
        BandraJunction,
        BandraExtension,
        ArrivalFrontage,
        WantonHouse,
        BuildingReview,
        StorefrontBoundaries,
        CurbJunctions,
        StreetFurniture,
        RetailAndRoadEdges,
        BanksAndDoors,
    };

    class FCheckRanwarSiteViews final : public IAutomationLatentCommand
    {
    public:
        FCheckRanwarSiteViews(FAutomationTestBase& InTest, ERanwarSiteSet InSiteSet)
            : Test(InTest), SiteSet(InSiteSet), Deadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        ~FCheckRanwarSiteViews() override
        {
            if (AHUD* HUD = HiddenHUD.Get())
            {
                HUD->bShowHUD = true;
            }
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for the Ranwar site screenshots."));
                return true;
            }

            UWorld* World = GetRanwarGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (!Player || !Player->GetPawn())
            {
                return false;
            }

            if (!Camera.IsValid())
            {
                Camera = World->SpawnActor<ACameraActor>();
                if (!Test.TestTrue(TEXT("Spawned site survey camera"), Camera.IsValid()))
                {
                    return true;
                }
                if (SiteSet != ERanwarSiteSet::District && SiteSet != ERanwarSiteSet::ArrivalFrontage)
                {
                    UCameraComponent* ViewportCamera = Camera->GetCameraComponent();
                    ViewportCamera->SetConstraintAspectRatio(false);
                    ViewportCamera->SetAspectRatioAxisConstraint(EAspectRatioAxisConstraint::AspectRatio_MaintainXFOV);
                }
                if (SiteSet == ERanwarSiteSet::StorefrontBoundaries)
                {
                    VerifyBoundaryCollision(*World, *Player->GetPawn());
                }
                if (SiteSet == ERanwarSiteSet::CurbJunctions || SiteSet == ERanwarSiteSet::RetailAndRoadEdges)
                {
                    VerifyCurbJunctions(*World, *Player->GetPawn());
                }
                if (SiteSet == ERanwarSiteSet::BanksAndDoors)
                {
                    VerifyBankFrontages(*World, *Player->GetPawn());
                }
                if (SiteSet == ERanwarSiteSet::RetailAndRoadEdges)
                {
                    VerifyPublicShopEntrances(*World, *Player->GetPawn());
                }
                if (SiteSet == ERanwarSiteSet::WantonHouse || SiteSet == ERanwarSiteSet::BuildingReview
                    || SiteSet == ERanwarSiteSet::StorefrontBoundaries || SiteSet == ERanwarSiteSet::CurbJunctions
                    || SiteSet == ERanwarSiteSet::StreetFurniture || SiteSet == ERanwarSiteSet::RetailAndRoadEdges
                    || SiteSet == ERanwarSiteSet::BanksAndDoors)
                {
                    if (AHUD* HUD = Player->GetHUD(); HUD && HUD->bShowHUD)
                    {
                        HiddenHUD = HUD;
                        HUD->bShowHUD = false;
                    }
                }
                Player->SetViewTarget(Camera.Get());
            }

            if (Now < ReadyAt || FScreenshotRequest::IsScreenshotRequested())
            {
                return false;
            }

            const TConstArrayView<FSiteView> ActiveViews = GetViews();
            if (Index == ActiveViews.Num())
            {
                for (const FSiteView& View : ActiveViews)
                {
                    Test.TestTrue(FString::Printf(TEXT("Captured %s"), View.Name), FPaths::FileExists(PathFor(View)));
                }
                Player->SetViewTarget(Player->GetPawn());
                Camera->Destroy();
                return true;
            }

            const FSiteView& View = ActiveViews[Index];
            if (!bPositioned)
            {
                const FVector Eye = ToUnreal(View.Eye);
                Camera->SetActorLocationAndRotation(Eye, (ToUnreal(View.Aim) - Eye).Rotation());
                Camera->GetCameraComponent()->SetFieldOfView(View.Fov);
                if (SiteSet != ERanwarSiteSet::District)
                {
                    Test.AddInfo(FString::Printf(TEXT("%s camera game metres eye %s, aim %s, horizontal FOV %.1f degrees."),
                        View.Name, *View.Eye.ToCompactString(), *View.Aim.ToCompactString(), View.Fov));
                }
                if (View.Reference)
                {
                    Test.AddInfo(FString::Printf(TEXT("%s reference: %s."), View.Name, View.Reference));
                }
                ReadyAt = Now + 1.5;
            }
            else
            {
                FScreenshotRequest::RequestScreenshot(PathFor(View), false, false);
                ++Index;
            }
            bPositioned = !bPositioned;
            return false;
        }

    private:
        struct FSiteView
        {
            const TCHAR* Name;
            FVector Eye;
            FVector Aim;
            float Fov;
            const TCHAR* Reference = nullptr;
        };

        TConstArrayView<FSiteView> GetViews() const
        {
            switch (SiteSet)
            {
            case ERanwarSiteSet::VaidyaFrontages: return MakeArrayView(VaidyaFrontageViews);
            case ERanwarSiteSet::VillageFrontages: return MakeArrayView(VillageFrontageViews);
            case ERanwarSiteSet::BandraJunction: return MakeArrayView(BandraJunctionViews);
            case ERanwarSiteSet::BandraExtension: return MakeArrayView(BandraExtensionViews);
            case ERanwarSiteSet::ArrivalFrontage: return MakeArrayView(ArrivalFrontageViews);
            case ERanwarSiteSet::WantonHouse: return MakeArrayView(WantonHouseViews);
            case ERanwarSiteSet::BuildingReview: return MakeArrayView(BuildingReviewViews);
            case ERanwarSiteSet::StorefrontBoundaries: return MakeArrayView(StorefrontBoundaryViews);
            case ERanwarSiteSet::CurbJunctions: return MakeArrayView(CurbJunctionViews);
            case ERanwarSiteSet::StreetFurniture: return MakeArrayView(StreetFurnitureViews);
            case ERanwarSiteSet::RetailAndRoadEdges: return MakeArrayView(RetailAndRoadEdgeViews);
            case ERanwarSiteSet::BanksAndDoors: return MakeArrayView(BankAndDoorViews);
            default: return MakeArrayView(Views);
            }
        }

        static FVector ToUnreal(const FVector& GameMetres)
        {
            return 100.0 * FVector(-GameMetres.Z, GameMetres.X, GameMetres.Y);
        }

        void VerifyBoundaryCollision(UWorld& World, const APawn& Pawn) const
        {
            struct FBoundaryProbe
            {
                const TCHAR* Name;
                FVector Start;
                FVector End;
                bool bBlocked;
            };
            const FBoundaryProbe Probes[] = {
                {TEXT("Waroda school service gate"), {142.4, 0.87, -354.30}, {136.4, 0.87, -354.30}, true},
                {TEXT("Waroda school wall beside service gate"), {143.6, 0.87, -359.0}, {138.1, 0.87, -359.0}, true},
                {TEXT("Waroda school wall north"), {130.0, 0.87, -328.0}, {125.0, 0.87, -328.0}, true},
                {TEXT("Waroda school public approach"), {138.6, 0.87, -345.7}, {134.3, 0.87, -347.2}, false},
                {TEXT("Carmel corner return"), {-15.25, 1.05, -48.80}, {-15.25, 1.05, -46.90}, true},
                {TEXT("Carmel pavement"), {-11.0, 1.05, -50.0}, {-11.0, 1.05, -46.0}, false},
                {TEXT("Carmel service gate opening"), {-10.0, 1.05, -15.10}, {-18.0, 1.05, -15.10}, false},
                {TEXT("Shams side screen tie"), {-16.30, 0.18, 12.40}, {-16.30, 0.18, 11.40}, true},
                {TEXT("Studio west return"), {236.92, 0.87, 219.95}, {238.12, 0.87, 219.95}, true},
                {TEXT("Studio east masonry join"), {259.55, 0.87, 227.49}, {259.68, 0.87, 228.24}, true},
                {TEXT("Studio apron"), {240.37, 0.87, 228.89}, {240.23, 0.87, 229.98}, false},
                {TEXT("Galaxy timber side return"), {37.58, 0.87, 271.88}, {37.086, 0.87, 272.97}, true},
                {TEXT("Galaxy public shop apron"), {34.42, 0.87, 278.78}, {34.08, 0.87, 279.92}, false},
                {TEXT("Kinara driveway gate"), {393.375, 0.87, -319.561}, {393.056, 0.87, -320.295}, true},
                {TEXT("Kinara north gate flank"), {399.517, 0.87, -322.282}, {399.119, 0.87, -323.199}, true},
                {TEXT("Kinara south gate flank"), {388.140, 0.87, -317.267}, {387.814, 0.87, -318.019}, true},
                {TEXT("Phalshruti driveway gate"), {415.635, 0.766, -329.993}, {415.397, 0.766, -330.544}, true},
                {TEXT("Phalshruti north gate flank"), {421.374, 0.87, -332.476}, {421.136, 0.87, -333.026}, true},
                {TEXT("Phalshruti south gate flank"), {408.880, 0.87, -327.070}, {408.642, 0.87, -327.620}, true},
            };
            FCollisionQueryParams Params(SCENE_QUERY_STAT(RanwarBoundaryProbe), true, &Pawn);
            for (const FBoundaryProbe& Probe : Probes)
            {
                FHitResult Hit;
                const bool bBlocked = World.LineTraceSingleByChannel(Hit, ToUnreal(Probe.Start), ToUnreal(Probe.End),
                    ECC_Pawn, Params);
                Test.TestEqual(FString::Printf(TEXT("%s has the intended boundary collision"), Probe.Name),
                    bBlocked, Probe.bBlocked);
            }
        }

        void VerifyBankFrontages(UWorld& World, const APawn& Pawn) const
        {
            auto Clock = TActorIterator<ARanwarEnvironment>(&World);
            if (!Test.TestTrue(TEXT("The district clock drives branch schedules"), static_cast<bool>(Clock)))
            {
                return;
            }
            const double Minutes = Clock->GetTimeMinutes();
            const bool bExpectedOpen = Minutes >= 600.0 && Minutes < 930.0;
            FCollisionQueryParams Params(SCENE_QUERY_STAT(RanwarBankDoor), true, &Pawn);
            int32 Entries = 0;
            for (TActorIterator<ARanwarBankEntrance> Bank(&World); Bank; ++Bank)
            {
                ++Entries;
                const FVector Center = Bank->GetActorLocation() + FVector(0.0, 0.0, 140.0);
                const FVector Outside = Center + 85.0 * Bank->GetActorForwardVector();
                const FVector Inside = Center - 85.0 * Bank->GetActorForwardVector();
                FHitResult Hit;
                const bool bBlocked = World.LineTraceSingleByChannel(Hit, Outside, Inside, ECC_Pawn, Params);
                Test.TestEqual(FString::Printf(TEXT("%s matches the scheduled state"), *Bank->GetName()),
                    Bank->IsPassageOpen(), bExpectedOpen);
                Test.TestEqual(FString::Printf(TEXT("%s collision matches its shutter"), *Bank->GetName()),
                    bBlocked, !bExpectedOpen);
                if (bBlocked && !bExpectedOpen)
                {
                    Test.TestEqual(TEXT("A closed doorway is blocked by its scheduled shutter"),
                        Hit.GetActor(), static_cast<AActor*>(*Bank));
                }
            }
            Test.TestEqual(TEXT("Five scheduled banks are in the playable map"), Entries, 5);
            int32 Machines = 0;
            TSet<FString> Labels;
            for (TActorIterator<ARanwarAtm> Atm(&World); Atm; ++Atm)
            {
                ++Machines;
                Labels.Add(Atm->GetBankLabel().ToString());
                Test.TestTrue(TEXT("Each ATM has a visible cabinet mesh with its finish slot"), Atm->HasVisibleCabinet());
            }
            Test.TestEqual(TEXT("Two ATM placements share a reusable class"), Machines, 2);
            Test.TestTrue(TEXT("ATM instances have distinct bank labels"),
                Labels.Contains(TEXT("HDFC Bank")) && Labels.Contains(TEXT("Axis Bank")));
        }

        void VerifyPublicShopEntrances(UWorld& World, const APawn& Pawn) const
        {
            struct FShopEntrance
            {
                const TCHAR* Name;
                FVector From;
                FVector Into;
            };
            const FShopEntrance Entrances[] = {
                {TEXT("Hearsch courtyard customer area"), {-39.90, 0.96, -103.62}, {-41.40, 0.96, -103.62}},
                {TEXT("Yacht front room"), {-24.80, 1.19, 60.77}, {-26.02, 1.19, 60.39}},
            };
            const FCollisionQueryParams Params(SCENE_QUERY_STAT(RanwarPublicShopEntrances), true, &Pawn);
            const FCollisionShape Capsule = FCollisionShape::MakeCapsule(30.0, 84.0);
            for (const FShopEntrance& Entrance : Entrances)
            {
                FHitResult Hit;
                const bool bBlocked = World.SweepSingleByChannel(Hit, ToUnreal(Entrance.From),
                    ToUnreal(Entrance.Into), FQuat::Identity, ECC_Pawn, Capsule, Params);
                Test.TestFalse(FString::Printf(TEXT("%s remains clear for the player capsule"), Entrance.Name), bBlocked);
                if (bBlocked)
                {
                    Test.AddInfo(FString::Printf(TEXT("Shop entrance collision at %s against %s"),
                        *Hit.ImpactPoint.ToCompactString(), *GetNameSafe(Hit.GetActor())));
                }
            }
        }

        void VerifyCurbJunctions(UWorld& World, const APawn& Pawn) const
        {
            struct FRoadSurfaceProbe
            {
                const TCHAR* Name;
                FVector2D Site;
                double MinHeight;
                double MaxHeight;
            };
            const FRoadSurfaceProbe Probes[] = {
                {TEXT("Veronica Road junction"), {244.91, -129.06}, 0.0, 0.08},
                {TEXT("Veronica Road western side lane"), {152.49, -219.10}, 0.0, 0.08},
                {TEXT("Veronica Road eastern side lane"), {217.85, -196.88}, 0.0, 0.08},
                {TEXT("Veronica Road residential connection"), {194.14, -203.55}, 0.0, 0.08},
                {TEXT("Chapel Road public spur"), {233.39, -254.47}, 0.0, 0.08},
                {TEXT("Waroda and Church Street former curb island"), {132.949, -337.455}, 0.0, 0.08},
                {TEXT("B.J. Road former double curb"), {28.94, 174.80}, 0.0, 0.08},
                {TEXT("B.J. Road retained footway"), {26.57, 174.80}, 0.10, 0.18},
                {TEXT("Vaidya Playground MET driveway at grade"), {350.3442, -350.6234}, 0.0, 0.08},
                {TEXT("Vaidya Playground north driveway at grade"), {355.8184, -368.3322}, 0.0, 0.08},
                {TEXT("Vaidya Playground south driveway at grade"), {351.8032, -381.6174}, 0.0, 0.08},
            };
            const FCollisionQueryParams Params(SCENE_QUERY_STAT(RanwarCurbProbe), true, &Pawn);
            for (const FRoadSurfaceProbe& Probe : Probes)
            {
                const FVector Start = ToUnreal({Probe.Site.X, 0.45, Probe.Site.Y});
                const FVector End = ToUnreal({Probe.Site.X, -0.10, Probe.Site.Y});
                FHitResult Hit;
                const bool bFound = World.LineTraceSingleByChannel(Hit, Start, End, ECC_Pawn, Params);
                const double Height = Hit.ImpactPoint.Z / 100.0;
                Test.TestTrue(FString::Printf(TEXT("%s surface height %.3f m is within %.2f-%.2f m"),
                    Probe.Name, Height, Probe.MinHeight, Probe.MaxHeight),
                    bFound && Height >= Probe.MinHeight && Height <= Probe.MaxHeight);
            }
        }

        static FSiteView StreetView(const TCHAR* Name, const FVector& Eye, double Heading, double Pitch,
            float HorizontalFov, const TCHAR* Reference)
        {
            // Convert true compass bearings to the game's rotated coordinate frame.
            const double Yaw = FMath::DegreesToRadians(Heading - 83.453);
            const double Rise = FMath::Tan(FMath::DegreesToRadians(Pitch));
            const FVector Aim = Eye + 30.0 * FVector(FMath::Sin(Yaw), Rise, -FMath::Cos(Yaw));
            // Maps URLs and the 16:9 survey viewport both express FOV along the horizontal axis.
            return {Name, Eye, Aim, HorizontalFov, Reference};
        }

        static FString PathFor(const FSiteView& View)
        {
            return FPaths::ScreenShotDir() / (FString(View.Name) + TEXT(".png"));
        }

        const FSiteView BankAndDoorViews[8] = {
            {TEXT("Hill-Road-HDFC-Ocean-View"), {182.4, 1.69, 215.7}, {182.15, 1.39, 211.02}, 70.0f},
            {TEXT("Chapel-Road-Samata-Counter"), {355.2, 1.72, -216.1}, {354.65, 1.49, -211.31}, 68.0f},
            {TEXT("Hill-Road-Bank-of-Baroda"), {11.9, 1.72, -114.4}, {17.51, 1.55, -113.79}, 65.0f},
            {TEXT("Hill-Road-SBI-Meena"), {-1.7, 1.70, -194.0}, {-7.15, 1.49, -194.85}, 67.0f},
            {TEXT("Vaidya-Marg-Axis-MET-and-ATM"), {369.0, 1.73, -312.4}, {364.0, 1.56, -311.7}, 81.0f},
            {TEXT("MET-Bhujbal-Office-Facade"), {391.0, 2.0, -303.5}, {368.1, 10.0, -303.52}, 83.0f},
            {TEXT("Waroda-Care-N-Cure-Closed-Gable"), {136.0, 1.65, -477.0}, {136.55, 1.54, -472.11}, 63.0f},
            {TEXT("Hill-Road-Milagres-Office-Directory"), {10.7, 1.75, -112.0}, {17.35, 7.30, -112.31}, 74.0f},
        };

        const FSiteView RetailAndRoadEdgeViews[20] = {
            {TEXT("St-Roque-Royal-Manor-Road-Edge"), {221.60, 1.80, -115.90}, {218.56, 0.80, -106.47}, 72.0f},
            {TEXT("St-Roque-Surface-Connector-Bend"), {116.30, 1.75, 5.61}, {105.80, 0.42, 2.20}, 76.0f},
            {TEXT("St-Roque-Surface-Connector-Overhead"), {111.75, 33.0, -0.65}, {111.75, 0.0, -0.67}, 68.0f},
            {TEXT("Vaidya-Playground-South-Curb-Cut"), {343.5, 1.80, -381.0}, {351.803, 0.09, -381.617}, 72.0f},
            {TEXT("Vaidya-Playground-North-Curb-Cut"), {347.8, 1.80, -368.0}, {355.818, 0.09, -368.332}, 72.0f},
            {TEXT("Vaidya-Playground-MET-Curb-Cut"), {357.5, 1.80, -350.0}, {350.344, 0.09, -350.623}, 72.0f},
            {TEXT("Chapel-Marian-Terrace-Shop-Fascia"), {355.604, 1.70, -218.902}, {354.670, 2.05, -211.460}, 65.5f},
            {TEXT("Chapel-Avenue-Mapped-Shop-Bays"), {386.112, 1.70, -207.239}, {380.932, 2.05, -198.685}, 65.5f},
            {TEXT("Hill-Road-Ferns-Mansion-Yacht"), {-20.4, 1.68, 60.35}, {-24.8, 1.55, 59.8}, 67.0f},
            {TEXT("Hill-Road-Yacht-Front-Room"), {-25.26, 1.88, 60.60}, {-27.95, 1.34, 59.83}, 83.0f},
            {TEXT("Hill-Road-Wanton-Brush-Lettering"), {-11.7, 1.34, 15.05}, {-16.30, 2.78, 15.05}, 68.0f},
            {TEXT("Hill-Road-Wanton-Dining-Details"), {-17.597, 1.61, 15.793}, {-25.205, 1.58, 14.213}, 67.0f},
            {TEXT("St-Peters-Jimmes-Kitchen"), {128.373, 1.71, -477.932}, {127.490, 2.28, -472.726}, 67.0f},
            {TEXT("Waroda-Mr-Misu"), {110.448, 1.71, -288.460}, {113.921, 1.82, -287.552}, 67.0f},
            {TEXT("Hill-Road-Hearsch-Courtyard"), {-36.0, 1.65, -103.2}, {-40.6, 1.62, -105.6}, 68.0f},
            {TEXT("Hill-Road-Hearsch-Pastry-Counter"), {-41.18, 1.66, -104.50}, {-42.53, 1.28, -105.01}, 84.0f},
            {TEXT("Bazar-Road-Jeff-Caterers"), {152.45, 1.75, -476.10}, {159.49, 2.68, -477.82}, 65.5f},
            {TEXT("Bandstand-Galaxy-Shop-Bays"), {22.8, 1.72, 278.3}, {37.9, 2.00, 279.65}, 67.0f},
            {TEXT("Hill-Road-Anzar-Glazing-and-Ayaz"), {-5.75, 2.0, 116.0}, {10.0, 2.05, 119.0}, 92.0f},
            StreetView(TEXT("Mehboob-Approach-Damian-Shop-Fascias"), {103.11, 1.8, 196.69}, 201.0, 6.0, 73.0f,
                TEXT("Damian House, Hill Road, CK03xrOW2_1kMCJGyHXOxw")),
        };

        const FSiteView StreetFurnitureViews[6] = {
            {TEXT("Bazar-Road-Mapped-Building-Edges"), {148.36, 5.3, -509.60}, {145.62, 0.62, -510.93}, 77.0f},
            {TEXT("Chimbai-Road-St-Andrews-Clear-Approach"), {-58.42, 1.68, 84.10}, {-60.40, 0.82, 88.35}, 75.0f},
            {TEXT("Hill-Road-Internal-Lane-Mouth"), {82.93, 1.75, 170.91}, {80.70, 0.20, 180.00}, 75.0f},
            {TEXT("I-Love-Bandra-Mast-and-Signals"), {29.31, 2.35, 193.45}, {36.45, 4.1, 173.80}, 76.0f},
            {TEXT("Waroda-Road-Single-Arm-Lamp"), {82.65, 2.15, -159.50}, {76.45, 4.7, -155.29}, 80.0f},
            {TEXT("Hill-Road-Median-Twin-Lamp"), {7.5, 2.00, -244.0}, {14.65, 4.6, -213.0}, 73.0f},
        };
        const FSiteView CurbJunctionViews[9] = {
            {TEXT("St-Roque-Lower-End-Building-Comparison"), {108.74, 1.72, -27.24},
                {105.45, 0.85, -32.37}, 74.0f},
            {TEXT("St-Roque-Surface-Approach-Overhead"), {109.20, 54.0, -23.00},
                {109.2, 0.0, -23.01}, 67.0f},
            {TEXT("Veronica-Road-Junction-Curb"), {241.5, 1.70, -128.48}, {246.4, 0.14, -129.55}, 74.0f},
            {TEXT("Veronica-Road-West-Side-Lane"), {158.21, 2.25, -219.10}, {152.49, 0.22, -219.10}, 76.0f},
            {TEXT("Veronica-Road-East-Side-Lane"), {215.20, 1.75, -194.11}, {217.85, 0.18, -196.88}, 78.0f},
            {TEXT("Veronica-Road-Residential-Connection"), {190.96, 1.75, -201.40}, {194.14, 0.18, -203.55}, 74.0f},
            {TEXT("Chapel-Road-Public-Spur"), {233.15, 1.75, -248.10}, {233.39, 0.17, -254.47}, 75.0f},
            {TEXT("Waroda-Church-Street-Curb"), {136.2, 2.85, -337.9}, {133.2, 0.10, -337.4}, 81.0f},
            StreetView(TEXT("BJ-Road-I-Love-Bandra-Curb"), {29.31, 1.80, 193.45}, 105.0, 0.0, 87.0f,
                TEXT("B.J. Road November 2024 approach, looking toward I Love Bandra from the cemetery curve")),
        };
        const FSiteView StorefrontBoundaryViews[13] = {
            {TEXT("Hill-Road-Old-Street-Painted-Shutters"), {-3.4, 1.73, 30.47}, {3.88, 1.47, 29.02}, 65.0f},
            {TEXT("Waroda-Veronicas-Painted-Frontage"), {61.5, 1.80, -71.12}, {68.96, 2.94, -70.78}, 86.0f},
            {TEXT("Chapel-Cecilia-Villa-Wall-Painting"), {316.90, 1.90, -230.25}, {316.85, 2.77, -219.67}, 75.0f},
            {TEXT("Chapel-Cecilia-Villa-Painted-Face"), {316.0, 1.81, -227.60}, {316.30, 3.22, -219.90}, 55.0f},
            {TEXT("Waroda-St-Stanislaus-Service-Gate"), {143.50, 1.80, -353.89}, {139.01, 1.10, -353.89}, 76.0f},
            {TEXT("Waroda-Nagrana-Lane-Opening"), {79.92, 1.70, -154.18}, {87.77, 1.32, -153.34}, 75.0f},
            {TEXT("Waroda-Care-N-Cure-Painted-Fascia"), {152.82, 2.20, -472.08}, {144.25, 2.56, -467.48}, 76.0f},
            {TEXT("Carmel-Classic-Corner-Wall-Return"), {-8.4, 1.67, -51.3}, {-16.4, 1.30, -47.2}, 75.0f},
            {TEXT("Shams-Palace-Side-Fence-Join"), {-11.85, 1.67, 10.9}, {-16.5, 1.28, 11.8}, 70.0f},
            {TEXT("Mehboob-Studio-Gate-Returns"), {247.2, 24.0, 237.6}, {248.0, 0.1, 221.4}, 82.0f},
            {TEXT("Galaxy-Apartments-Timber-Gate-Return"), {26.5, 6.0, 268.0}, {37.0, 0.9, 272.2}, 68.0f},
            {TEXT("KC-Marg-Kinara-Gate"), {395.31, 1.75, -315.11}, {393.12, 1.02, -320.16}, 75.0f},
            {TEXT("KC-Marg-Phalshruti-Gate"), {417.18, 1.75, -326.47}, {415.45, 1.08, -330.43}, 75.0f},
        };
        const FSiteView ArrivalFrontageViews[2] = {
            {TEXT("Hill-Road-BEST-Bus-Lay-By"), {10.5, 2.10, -328.4}, {18.1, 1.65, -338.2}, 77.0f},
            {TEXT("St-Peters-Arrival-Frontage"), {12.0, 1.8, -350.9}, {17.8, 0.95, -352.4}, 64.0f},
        };
        const FSiteView WantonHouseViews[16] = {
            {TEXT("Wanton-House-Hill-Road"), {-2.956, 1.85, 29.509}, {-17.7, 3.55, 17.7}, 82.0f,
                TEXT("98 Hill Road across from Sham's Palace, November 2024 panorama GWXy5z3yKzC4Vs7WUVFUZA")},
            {TEXT("Hill-Road-Wanton-Block"), {3.00, 1.89, 41.10}, {-20.4, 5.20, 31.50}, 76.0f,
                TEXT("February 2026 approach showing Sham's Palace, the BEST stop, and the adjacent Ferns Mansion")},
            {TEXT("Hill-Road-BEST-Stop-and-Shops"), {-8.40, 1.84, 40.0}, {-17.2, 1.74, 28.30}, 74.0f,
                TEXT("February 2026 street photos showing the shop entrances behind the BEST stop")},
            {TEXT("Ferns-Mansion-and-Driveway"), {0.92, 1.82, 55.70}, {-21.0, 4.24, 45.20}, 59.0f,
                TEXT("February 2026 Ferns Mansion close-up with Nostalgia, a tiled gable and the spiral stair")},
            {TEXT("Wanton-House-Awning"), {-5.0, 2.16, 17.5}, {-16.02, 2.28, 15.87}, 47.0f,
                TEXT("February 2026 close view of the awning and the right Sham's Palace plaque pier")},
            {TEXT("Wanton-House-Gates-and-Carmel"), {-3.5, 1.85, 15.0}, {-17.1, 2.90, 6.00}, 76.0f,
                TEXT("February 2026 view from Wanton House past the wrought-iron gate and pavilion to Apostolic Carmel")},
            {TEXT("Apostolic-Carmel-Gate-1"), {-7.316, 1.74, 9.263}, {-15.322, 1.67, 5.323}, 79.0f,
                TEXT("February 2026 close view of the separate private service drive at Gate No. 1")},
            {TEXT("Apostolic-Carmel-Gate-1-Front"), {-6.25, 1.75, 0.10}, {-14.47, 1.76, 2.45}, 46.0f,
                TEXT("Front reference of Apostolic Carmel Gate No. 1 showing its paired leaves and piers")},
            {TEXT("Apostolic-Carmel-Gate-1-Forecourt"), {-3.70, 1.77, 0.50}, {-14.30, 1.78, 0.20}, 67.0f,
                TEXT("Wide February 2026 front reference showing the right-wing setback and red roadside cabinet")},
            {TEXT("Shams-Palace-Wrought-Iron-Gates"), {-9.169, 1.74, 11.008}, {-15.434, 1.56, 9.751}, 54.0f,
                TEXT("Paired iron leaves beside the restaurant with the left leaf folded against the side wall")},
            {TEXT("Shams-Carmel-Divider-Overhead"), {-17.3373, 55.0, 7.2718}, {-17.5070, 0.0, 7.2608}, 28.0f,
                TEXT("Plan view checking the right-angle plot divider and both approaches off Hill Road")},
            {TEXT("Hill-Road-Compound-Walls-Overhead"), {-16.50, 82.0, 29.00}, {-16.70, 0.0, 28.987}, 55.0f,
                TEXT("Wider plan view checking frontage joins from Carmel to Ferns Mansion against the Hill Road curb")},
            {TEXT("Wanton-House-Sign"), {-11.7, 1.34, 15.05}, {-16.30, 2.78, 15.05}, 68.0f,
                TEXT("October 2025 and January 2026 low-angle photographs of the illuminated sign")},
            {TEXT("Wanton-House-Restaurant-Interior"), {-17.597, 1.61, 15.793}, {-25.205, 1.58, 14.213}, 67.0f,
                TEXT("September 2024 dining room photo along the aisle from the entrance")},
            {TEXT("Wanton-House-Decor-Shelves"), {-18.316, 1.60, 16.078}, {-20.784, 1.88, 13.066}, 76.5f,
                TEXT("August 2026 seating photo showing the recessed display shelves")},
            {TEXT("Hill-Road-Green-Cargo-Rickshaw"), {-5.85, 1.82, 17.6}, {-12.9, 1.58, 21.2}, 77.0f,
                TEXT("Green caged cargo rickshaw outside Sham's Palace in the supplied February 2026 reference")},
        };
        const FSiteView BuildingReviewViews[15] = {
            {TEXT("Veronicas-Overhead"), {74.5, 31.0, -69.4}, {74.7, 0.0, -69.6}, 52.0f},
            {TEXT("Veronicas-Waroda-Front"), {64.95, 1.70, -72.15}, {69.06, 2.30, -71.57}, 78.0f,
                TEXT("Waroda Road Street View, February 2026, IH2L7ZXGMMEgiNFy-yGJnw")},
            {TEXT("Veronicas-Public-Counter"), {74.18, 1.62, -71.34}, {72.28, 1.10, -69.54}, 80.0f},
            {TEXT("Nostalgia-Overhead"), {-23.9, 41.0, 54.0}, {-24.1, 0.0, 54.2}, 58.0f},
            {TEXT("Nostalgia-Hill-Road-Front"), {-15.5, 1.68, 55.5}, {-23.65, 1.75, 54.27}, 65.0f},
            {TEXT("Nostalgia-Public-Counter"), {-24.4, 1.65, 52.1}, {-26.93, 1.42, 54.89}, 75.0f,
                TEXT("Owner photo of the public bakery, July 2024")},
            {TEXT("Stanislaus-Campus-Overhead"), {84.8, 138.0, -366.1}, {85.0, 0.0, -366.0}, 72.0f},
            {TEXT("Stanislaus-Openwork-Verandah"), {75.0, 2.5, -390.0}, {91.5, 6.5, -347.0}, 77.0f},
            {TEXT("Vaidya-MET-and-Lilavati-Overhead"), {411.8, 176.0, -271.9}, {412.0, 0.0, -272.0}, 72.0f},
            {TEXT("MET-Front"), {377.9, 1.70, -306.4}, {366.0, 4.2, -302.5}, 86.0f},
            {TEXT("MET-Public-Atrium"), {366.99, 1.76, -302.65}, {362.36, 2.00, -301.18}, 78.0f},
            {TEXT("Lilavati-KC-Marg-Forecourt"), {434.0, 1.80, -321.0}, {441.2, 6.5, -284.8}, 78.0f},
            {TEXT("Lilavati-Public-Lobby"), {441.38, 1.68, -288.72}, {440.12, 1.90, -282.80}, 75.0f},
            {TEXT("Mehboob-Approach-Overhead"), {188.0, 103.0, 190.1}, {188.2, 0.0, 190.3}, 67.0f},
            StreetView(TEXT("Patel-Shops-Mehboob-Approach"), {236.29, 1.80, 235.90}, 95.0, 0.0, 64.0f,
                TEXT("Mehboob Studios approach, February 2026, B0DuZV_lqnNuZlRbnGJlQw")),
        };
        const FSiteView Views[29] = {
            {TEXT("St-Peters-Church-and-Hall"), {-8.97, 2.5, -421.77}, {40.97, 6.0, -419.29}, 107.0f},
            {TEXT("Astro-Turf-and-Hall-Wing"), {65.56, 2.2, -455.09}, {25.6, 2.7, -441.8}, 93.0f},
            {TEXT("Waroda-Wayside-Cross"), {76.75, 2.1, -133.7}, {84.59, 1.8, -127.58}, 90.0f},
            {TEXT("St-Andrews-Gate"), {-55.88, 2.5, 76.8}, {-54.79, 4.25, 126.79}, 101.0f},
            {TEXT("St-Stanislaus-High-School"), {75.0, 2.5, -390.0}, {91.5, 6.5, -347.0}, 94.0f},
            {TEXT("Waroda-Turquoise-Half-Shutter"), {79.90, 1.65, -154.92}, {83.13, 0.85, -154.32}, 88.0f},
            {TEXT("Waroda-East-Balcony"), {148.07, 1.8, -369.87}, {138.57, 3.44, -373.30}, 65.0f},
            {TEXT("St-Peters-Campus-Overview"), {-17.0, 55.0, -465.0}, {61.0, 0.0, -452.0}, 96.0f},
            {TEXT("Hill-Road-Dual-Carriageways"), {1.0, 13.0, -244.0}, {6.0, 0.0, -302.0}, 87.0f},
            {TEXT("Hill-Road-Divider-and-Lamps"), {-1.2, 2.3, -60.0}, {4.4, 2.4, -97.5}, 83.0f},
            {TEXT("Hill-Road-Eastbound-BEST-Pavement"), {6.95, 2.95, -306.3}, {6.65, 1.3, -330.0}, 88.0f},
            {TEXT("Classic-Corner-and-Carmel-Frontage"), {15.0, 2.2, -45.0}, {-24.0, 6.0, -38.0}, 95.0f},
            {TEXT("Carmel-and-Classic-Corner-Overview"), {24.0, 23.0, -24.0}, {-29.0, 2.0, -28.0}, 94.0f},
            {TEXT("Vaidya-Marg-Lilavati-Frontage"), {381.3, 2.2, -294.0}, {413.0, 13.0, -303.2}, 101.0f},
            {TEXT("Vaidya-Marg-Along-Street"), {381.3, 2.2, -294.0}, {397.3, 3.4, -251.0}, 102.0f},
            {TEXT("Vaidya-Marg-MET-Frontage"), {381.3, 2.2, -294.0}, {371.0, 17.0, -274.0}, 101.0f},
            {TEXT("Vaidya-Marg-Playable-Street"), {390.0, 2.5, -273.0}, {401.0, 5.0, -221.0}, 94.0f},
            {TEXT("Vaidya-Marg-District-Overview"), {352.0, 80.0, -335.0}, {456.0, 8.0, -241.0}, 91.0f},
            {TEXT("Chapel-Road-Ranwar-Connection"), {184.0, 2.4, -424.0}, {196.0, 2.5, -379.0}, 86.0f},
            {TEXT("Hill-113-Shams-Palace-and-Divider"), {-1.1, 1.85, 9.5}, {-7.7, 3.8, 34.0}, 103.0f},
            {TEXT("Hill-113-Divider-Profile"), {-0.65, 0.95, 27.0}, {-5.2, 0.20, 48.0}, 68.0f},
            {TEXT("Chapel-27-Stone-Cross"), {189.0, 1.8, -379.0}, {192.43, 0.95, -380.67}, 72.0f},
            {TEXT("Chapel-17-Sheltered-Cross"), {187.15, 1.70, -414.69}, {184.18, 1.05, -413.78}, 58.0f},
            {TEXT("Hill-Old-Street-and-Bhalla-House"), {-2.96, 2.15, 29.52}, {9.5, 3.6, 26.0}, 103.0f},
            {TEXT("Chapel-26-House-Front"), {200.35, 1.82, -329.64}, {203.98, 2.52, -329.80}, 111.0f},
            {TEXT("Waroda-Junction-Storefront"), {152.82, 2.20, -472.08}, {141.0, 3.1, -468.5}, 98.0f},
            {TEXT("Hill-115-Anzar-Villa"), {-5.75, 2.17, 115.1}, {9.0, 8.5, 114.6}, 101.0f},
            {TEXT("Hill-115-St-Andrews-Bend"), {-0.35, 1.80, 103.0}, {-1.75, 1.2, 118.0}, 89.0f},
            ArrivalFrontageViews[0],
        };
        const FSiteView VaidyaFrontageViews[11] = {
            // February 2026 panorama positions and bearings projected into the game frame at a 2.50 m eye height.
            {TEXT("Vaidya-01-MET-Atrium"), {379.396, 2.50, -309.479}, {357.981, 20.526, -288.469}, 88.0f},
            {TEXT("Vaidya-02-MET-Solid-Wing"), {385.507, 2.50, -269.877}, {357.050, 20.526, -260.381}, 90.0f},
            {TEXT("Vaidya-03-Lilavati-Podium"), {385.507, 2.50, -269.877}, {415.452, 7.252, -271.684}, 88.0f},
            {TEXT("Vaidya-04-Lilavati-Tower"), {379.396, 2.50, -309.479}, {404.399, 14.016, -292.900}, 88.0f},
            {TEXT("Vaidya-05-K-C-Marg-Kinara"), {399.281, 2.50, -316.771}, {387.341, 5.125, -344.292}, 80.0f},
            {TEXT("Vaidya-06-K-C-Marg-Phalshruti"), {417.797, 2.50, -324.633}, {405.857, 7.252, -352.154}, 80.0f},
            {TEXT("Vaidya-07-Chapel-Road-Marian-Terrace"), {353.340, 2.50, -216.981}, {349.400, 6.716, -187.241}, 80.0f},
            {TEXT("Vaidya-08-Chapel-Road-Rukhsana-Manor"), {362.949, 2.50, -215.571}, {371.994, 9.426, -244.175}, 80.0f},
            {TEXT("Vaidya-09-Chapel-Avenue"), {382.181, 2.50, -210.430}, {372.144, 11.102, -182.159}, 80.0f},
            {TEXT("Vaidya-10-Parijat-B"), {358.058, 2.50, -356.314}, {385.783, 7.790, -367.772}, 80.0f},
            {TEXT("Vaidya-11-Kamal-Pushpa-B"), {340.322, 2.50, -392.844}, {368.047, 8.877, -404.302}, 80.0f},
        };
        const FSiteView VillageFrontageViews[9] = {
            {TEXT("Village-01-Veronicas-Cafe"), {60.70, 1.94, -71.12}, {68.96, 2.94, -70.78}, 94.0f,
                TEXT("Former St Jude's Bakery, OSM node 11301585072 and building way 1019698315")},
            {TEXT("Village-02-Waroda-to-Veronica-Street"), {65.40, 1.70, -74.20}, {93.90, 2.10, -73.17}, 94.0f,
                TEXT("Waroda junction at the start of Veronica Street, OSM way 431750135")},
            {TEXT("Village-03-Veronica-Street-to-Waroda"), {92.20, 1.68, -73.40}, {67.20, 1.80, -76.30}, 92.0f,
                TEXT("Return view along Veronica Street, OSM way 431750135")},
            {TEXT("Village-04-Ranwar-Square-East"), {124.00, 1.72, -148.70}, {132.90, 2.00, -150.20}, 95.0f,
                TEXT("Ranwar Village Square node 9404702300 looking toward building way 783730704")},
            {TEXT("Village-05-Ranwar-Square-West"), {126.80, 1.72, -147.26}, {115.50, 2.10, -140.50}, 94.0f,
                TEXT("Ranwar Village Square node 9404702300 looking toward gabled way 792086721")},
            {TEXT("Village-06-Mary-Lodge"), {215.50, 1.70, -398.30}, {217.40, 2.10, -401.00}, 105.0f,
                TEXT("Off Chapel Road, OSM node 11276749958 and building way 357472275")},
            {TEXT("Village-07-Chapel-26-House"), {200.35, 1.82, -329.64}, {203.98, 2.52, -329.80}, 111.0f,
                TEXT("Chapel Road frontage, OSM building way 1421889462")},
            {TEXT("Village-08-Chapel-27-Stone-Cross"), {189.00, 1.80, -379.00}, {192.43, 0.95, -380.67}, 72.0f,
                TEXT("Chapel Road wayside cross, OSM node 13067345291")},
            {TEXT("Village-09-Chapel-Painted-Wall"), {316.90, 1.90, -225.75}, {317.24, 2.48, -219.54}, 101.0f,
                TEXT("Chapel Road mural frontage at Cecilia Villa, OSM building way 541428940")},
        };
        // At 16:9, the Street View vertical 87 and 75 degree settings correspond to 118.69 and 107.51 horizontal.
        const FSiteView BandraJunctionViews[8] = {
            {TEXT("Bandra-Junction-Hill-Road-Approach"), {36.3912, 1.8, 156.1459}, {46.8612, 2.85, 184.2559}, 118.69f,
                TEXT("115 Hill Road, February 2026, WFU3eQVogwNR_oXE0LI0Vg, heading 243")},
            {TEXT("Bandra-Junction-BJ-Road-Approach"), {29.3090, 1.8, 193.4500}, {40.3190, 1.8, 165.5500}, 118.69f,
                TEXT("B.J. Road, November 2024, O4SEVwC5sDxeOr7X7IHsnQ, heading 105")},
            {TEXT("Bandra-Hipped-Roof-House"), {75.4439, 1.9, 174.3746}, {105.3864, 1.9, 176.2304}, 107.51f,
                TEXT("Hill Road hipped-roof house, February 2026, d4nvYuNV9eQCKu5F_JkQGg, heading 177")},
            {TEXT("Bandra-Junction-Cemetery-Wall"), {36.3912, 1.8, 156.1459}, {23.9112, 1.8, 183.4159}, 77.0f,
                TEXT("115 Hill Road, St Andrew's cemetery wall, February 2026, heading 288")},
            {TEXT("Bandra-Junction-Mehboob-Approach"), {36.3912, 1.8, 156.1459}, {60.1812, 1.8, 174.4159}, 75.0f,
                TEXT("115 Hill Road toward Mehboob Studio, February 2026, heading 211")},
            {TEXT("I-Love-Bandra-Island"), {36.9, 1.8, 165.6}, {37.88, 1.2, 172.2}, 63.0f,
                TEXT("I Love Bandra lettering and open heart")},
            {TEXT("Bandra-Junction-Overview"), {21.0, 26.0, 153.5}, {42.0, 0.5, 171.0}, 84.0f},
            {TEXT("Hill-Road-Open-Westbound"), {0.7, 2.05, 116.0}, {6.0, 1.5, 137.0}, 80.0f},
        };
        const FSiteView BandraExtensionViews[11] = {
            StreetView(TEXT("Bandstand-Approach-Start"), {29.31, 1.8, 193.45}, 105.0, 0.0, 87.0f,
                TEXT("B.J. Road at I Love Bandra, November 2024, O4SEVwC5sDxeOr7X7IHsnQ")),
            StreetView(TEXT("Bandstand-Approach-Mid"), {18.13, 1.8, 265.77}, 260.0, 0.0, 74.0f,
                TEXT("B.J. Road alongside Galaxy Apartments, November 2024, ICbdt3sjB4SrVUM5Rj_AdQ")),
            StreetView(TEXT("Bandstand-Galaxy-Frontage"), {18.13, 1.8, 265.77}, 222.0, 0.0, 85.0f,
                TEXT("Galaxy Apartments frontage, November 2024, ICbdt3sjB4SrVUM5Rj_AdQ")),
            StreetView(TEXT("Bandstand-Promenade"), {22.96, 1.8, 340.61}, 285.0, 0.0, 82.0f,
                TEXT("Promenade stone wall, November 2024, ueylf3llBGOLU4bHvNfqbw")),
            StreetView(TEXT("Bandstand-Bend"), {22.96, 1.8, 340.61}, 190.0, 0.0, 72.0f,
                TEXT("B.J. Road promenade bend, November 2024, ueylf3llBGOLU4bHvNfqbw")),
            StreetView(TEXT("Mehboob-Approach-Start"), {36.3912, 1.8, 156.1459}, 211.0, 0.0, 75.0f,
                TEXT("115 Hill Road toward Mehboob Studios, February 2026, WFU3eQVogwNR_oXE0LI0Vg")),
            StreetView(TEXT("Mehboob-Approach-Damian-House"), {103.11, 1.8, 196.69}, 201.0, 0.0, 73.0f,
                TEXT("Damian House, February 2026, CK03xrOW2_1kMCJGyHXOxw")),
            StreetView(TEXT("Mehboob-Approach-Mid"), {147.05, 1.8, 217.59}, 187.0, 0.0, 70.0f,
                TEXT("6 Hill Road, February 2026, xq3UweqSQblMO-P5ebafOQ")),
            StreetView(TEXT("Mehboob-Approach-Ocean-View"), {174.27, 1.8, 225.73}, 188.0, 0.0, 74.0f,
                TEXT("16 Hill Road, February 2026, u4PdoptRe23CuMAyNwQ4Gw")),
            StreetView(TEXT("Mehboob-Studios-Gate"), {236.29, 1.8, 235.90}, 95.0, 0.0, 64.0f,
                TEXT("Mehboob Studios gate, February 2026, B0DuZV_lqnNuZlRbnGJlQw")),
            StreetView(TEXT("Mehboob-Studios-Reverse"), {246.47, 1.8, 238.32}, 55.0, 0.0, 72.0f,
                TEXT("Mehboob Studios reverse approach, February 2026, E-wDga2ESqv3SJp4s5fjAg")),
        };
        FAutomationTestBase& Test;
        const ERanwarSiteSet SiteSet;
        const double Deadline;
        TWeakObjectPtr<ACameraActor> Camera;
        TWeakObjectPtr<AHUD> HiddenHUD;
        int32 Index = 0;
        double ReadyAt = 0.0;
        bool bPositioned = false;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarCounterCalendar, "AamchiMumbai.Ranwar.CounterCalendar",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarCounterCalendar::RunTest(const FString&)
{
    const auto OpenAt = [](int32 Day, double Minutes)
    {
        return ARanwarBankEntrance::IsCounterOpen(FDateTime(2026, 12, Day), Minutes, 570, 930);
    };
    TestFalse(TEXT("Before opening"), OpenAt(4, 569.99));
    TestTrue(TEXT("Open at the first service minute"), OpenAt(4, 570.0));
    TestFalse(TEXT("Closed at the last service minute"), OpenAt(4, 930.0));
    TestTrue(TEXT("Open on first Saturday"), OpenAt(5, 720.0));
    TestFalse(TEXT("Closed on second Saturday"), OpenAt(12, 720.0));
    TestTrue(TEXT("Open on third Saturday"), OpenAt(19, 720.0));
    TestFalse(TEXT("Closed on fourth Saturday"), OpenAt(26, 720.0));
    TestFalse(TEXT("Closed on Sunday"), OpenAt(6, 720.0));
    TestTrue(TEXT("Open on fifth Saturday when present"),
        ARanwarBankEntrance::IsCounterOpen(FDateTime(2027, 1, 30), 720.0, 570, 930));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarPlayableSmoke, "AamchiMumbai.Ranwar.Playable",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarPlayableSmoke::RunTest(const FString&)
{
    if (!IsFreshSmokeProfile())
    {
        AddError(TEXT("Run the Ranwar smoke test with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarPlayable(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarNewGameSmoke, "AamchiMumbai.Ranwar.NewGame",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarNewGameSmoke::RunTest(const FString&)
{
    if (!IsFreshSmokeProfile())
    {
        AddError(TEXT("Run New Game with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }

    ADD_LATENT_AUTOMATION_COMMAND(FFunctionLatentCommand([this, Deadline = FPlatformTime::Seconds() + 120.0,
        PreviousWorld = TWeakObjectPtr<UWorld>{}, bConfirmed = false,
        ArrivalPosition = FVector::ZeroVector, ArrivalWaypoint = FVector::ZeroVector]() mutable
    {
        UWorld* World = GetRanwarGameWorld();
        ARanwarPlayerController* Player = World ? Cast<ARanwarPlayerController>(World->GetFirstPlayerController()) : nullptr;
        ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
        const ARanwarGameMode* Mode = World ? World->GetAuthGameMode<ARanwarGameMode>() : nullptr;
        ARanwarRoute* Route = Mode ? Mode->GetRoute() : nullptr;
        if (FPlatformTime::Seconds() >= Deadline)
        {
            AddError(bConfirmed ? TEXT("Start New Game did not load a fresh playable Ranwar session.")
                : TEXT("The Ranwar map did not start with a player and route."));
            return true;
        }
        if (!Player || !Walker || !Route)
        {
            return false;
        }
        if (!bConfirmed)
        {
            ArrivalPosition = Walker->GetActorLocation();
            if (!TestTrue(TEXT("The old session advances beyond the arrival checkpoint"),
                Route->GetWaypoint(ArrivalWaypoint)
                && InteractNear(*World, *Route, *Walker, ArrivalWaypoint)
                && Route->HasSavedProgress()))
            {
                return true;
            }
            Walker->TakeDamage(25.0f, FDamageEvent(), nullptr, nullptr);
            if (!TestTrue(TEXT("Omkar starts the test away from the spawn and with reduced health"),
                FVector::DistSquared2D(Walker->GetActorLocation(), ArrivalPosition) > FMath::Square(200.0)
                && Walker->GetHealth() < 100.0f))
            {
                return true;
            }
            Player->bPausedByMenu = Player->SetPause(true);
            if (!TestTrue(TEXT("The confirmation runs while gameplay is paused"), World->IsPaused()))
            {
                return true;
            }
            bConfirmed = true;
            PreviousWorld = World;
            Deadline = FPlatformTime::Seconds() + 120.0;
            Player->ConfirmNewGame();
            return false;
        }
        if (PreviousWorld.Get() == World || !Player->bStartedPlaying)
        {
            return false;
        }

        FVector Waypoint;
        TestTrue(TEXT("New Game possesses a fresh Omkar at the original arrival spawn"),
            FVector::DistSquared2D(Walker->GetActorLocation(), ArrivalPosition) < FMath::Square(100.0));
        TestEqual(TEXT("New Game restores Omkar's health"), Walker->GetHealth(), 100.0f);
        TestTrue(TEXT("The reset checkpoint loads the opening Anjali objective"),
            !Route->HasSavedProgress() && Route->GetWaypoint(Waypoint) && Waypoint.Equals(ArrivalWaypoint, 1.0));
        TestFalse(TEXT("New Game enters gameplay directly without a menu or pause"), Player->IsMenuOpen() || World->IsPaused());
        return true;
    }));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarLicensedRoadside, "AamchiMumbai.Ranwar.LicensedRoadside",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarLicensedRoadside::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckLicensedRoadside(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVehicleCrash, "AamchiMumbai.Ranwar.VehicleCrash",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarVehicleCrash::RunTest(const FString&)
{
    if (!IsFreshSmokeProfile())
    {
        AddError(TEXT("Run the crash test with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarVehicleCrash(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarWalkaround, "AamchiMumbai.Ranwar.Walkaround",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarWalkaround::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarWalkaround(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarWantonHouseWalk, "AamchiMumbai.Ranwar.WantonHouseWalk",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarWantonHouseWalk::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckWantonHouseWalk(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarStreetFurniture, "AamchiMumbai.Ranwar.StreetFurniture",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarStreetFurniture::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckStreetFurniture(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarStreetWalk, "AamchiMumbai.Ranwar.StreetWalk",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarStreetWalk::RunTest(const FString&)
{
    int32 Road;
    if (!IsRenderedRanwarSurvey(*this) || !GetSurveyRoad(*this, Road))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarWalkaround(*this, true, Road));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarStreetDrive, "AamchiMumbai.Ranwar.StreetDrive",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarStreetDrive::RunTest(const FString&)
{
    int32 Road;
    if (!IsRenderedRanwarSurvey(*this) || !GetSurveyRoad(*this, Road))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarStreetDrive(*this, Road));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBulletTour, "AamchiMumbai.Ranwar.BulletTour",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarBulletTour::RunTest(const FString&)
{
    FString PlanFile;
    FString Profile;
    FString Input;
    TSharedPtr<FJsonObject> Plan;
    const TCHAR* CommandLine = FCommandLine::Get();
    if (!FParse::Value(CommandLine, TEXT("UserDir="), Profile) || Profile.IsEmpty()
        || !FParse::Value(CommandLine, TEXT("RanwarTourPlan="), PlanFile)
        || !FFileHelper::LoadFileToString(Input, *PlanFile)
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Input), Plan) || !Plan.IsValid())
    {
        AddError(TEXT("BulletTour requires an isolated -UserDir and a readable -RanwarTourPlan JSON object."));
        return false;
    }
    TArray<FBulletTourShot> Shots;
    if (!LoadBulletTourPlan(*this, *Plan, Shots))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FRecordBulletTour(*this, MoveTemp(Shots)));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarCargoRickshaw, "AamchiMumbai.Ranwar.CargoRickshaw",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarCargoRickshaw::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckCargoRickshaw(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarFareMeterDrive, "AamchiMumbai.Ranwar.FareMeterDrive",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarFareMeterDrive::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarFareMeterDrive(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarSiteViews, "AamchiMumbai.Ranwar.SiteViews",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarSiteViews::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ERanwarSiteSet SiteSet = ERanwarSiteSet::District;
    FString SiteSetArgument;
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarSiteSet="), SiteSetArgument))
    {
        if (SiteSetArgument.Equals(TEXT("VaidyaFrontages"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::VaidyaFrontages;
        }
        else if (SiteSetArgument.Equals(TEXT("VillageFrontages"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::VillageFrontages;
        }
        else if (SiteSetArgument.Equals(TEXT("BandraJunction"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::BandraJunction;
        }
        else if (SiteSetArgument.Equals(TEXT("BandraExtension"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::BandraExtension;
        }
        else if (SiteSetArgument.Equals(TEXT("ArrivalFrontage"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::ArrivalFrontage;
        }
        else if (SiteSetArgument.Equals(TEXT("WantonHouse"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::WantonHouse;
        }
        else if (SiteSetArgument.Equals(TEXT("BuildingReview"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::BuildingReview;
        }
        else if (SiteSetArgument.Equals(TEXT("StorefrontBoundaries"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::StorefrontBoundaries;
        }
        else if (SiteSetArgument.Equals(TEXT("CurbJunctions"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::CurbJunctions;
        }
        else if (SiteSetArgument.Equals(TEXT("StreetFurniture"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::StreetFurniture;
        }
        else if (SiteSetArgument.Equals(TEXT("BanksAndDoors"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::BanksAndDoors;
        }
        else if (SiteSetArgument.Equals(TEXT("RetailAndRoadEdges"), ESearchCase::IgnoreCase))
        {
            SiteSet = ERanwarSiteSet::RetailAndRoadEdges;
        }
        else
        {
            AddError(TEXT("Unknown -RanwarSiteSet. Use an established district survey set or omit the option."));
            return false;
        }
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarSiteViews(*this, SiteSet));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarHillBikeDivider, "AamchiMumbai.Ranwar.HillBikeDivider",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarHillBikeDivider::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckHillBikeDivider(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarHillBusWalk, "AamchiMumbai.Ranwar.HillBusWalk",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarHillBusWalk::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckHillBusWalk(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarHillBusDrive, "AamchiMumbai.Ranwar.HillBusDrive",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarHillBusDrive::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckHillBusDrive(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBestDoubleDecker, "AamchiMumbai.Ranwar.BestDoubleDecker",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarBestDoubleDecker::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckBestDoubleDecker(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBestDoubleDeckerRearPanels, "AamchiMumbai.Ranwar.RearPanelsDoubleDecker",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarBestDoubleDeckerRearPanels::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckBestDoubleDecker(*this, true));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarMumbaiVehicleModels, "AamchiMumbai.Ranwar.MumbaiVehicleModels",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarMumbaiVehicleModels::RunTest(const FString&)
{
    if (!IsRenderedRanwarSurvey(*this))
    {
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckMumbaiVehicleModels(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarRiderPhoto, "AamchiMumbai.Ranwar.RiderPhoto",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarRiderPhoto::RunTest(const FString&)
{
    FString Selection;
    FParse::Value(FCommandLine::Get(), TEXT("RanwarRiderPhoto="), Selection);
    const bool bBulletPhoto = Selection == TEXT("Bullet350") || Selection == TEXT("Bullet350Mirrors");
    const bool bLegacyPhoto = Selection == TEXT("Motorcycle") || Selection == TEXT("Scooter");
    static const TMap<FString, const TCHAR*> Profiles = {
        {TEXT("Activa"), TEXT("/Game/Ranwar/Vehicles/Activa6GProfile.Activa6GProfile")},
        {TEXT("RX100"), TEXT("/Game/Ranwar/Vehicles/Licensed/yamaha_rx100/Profile.Profile")},
        {TEXT("Bicycle"), TEXT("/Game/Ranwar/Vehicles/Licensed/indian_bicycle/Profile.Profile")},
    };
    const TCHAR* const* ProfilePath = Profiles.Find(Selection);
    if (!IsFreshSmokeProfile() || !FApp::CanEverRender() || (!bBulletPhoto && !bLegacyPhoto && !ProfilePath))
    {
        AddError(TEXT("Use a rendered launch with a fresh -UserDir and -RanwarRiderPhoto=Activa, RX100, Bicycle, Bullet350, Bullet350Mirrors, Motorcycle or Scooter."));
        return false;
    }
    UStaticMesh* ProfileBody = nullptr;
    if (ProfilePath)
    {
        const URanwarVehicleVisualProfile* Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr, *ProfilePath);
        if (!Profile || !Profile->Body)
        {
            AddError(FString::Printf(TEXT("The cooked rider photo profile has no body geometry: %s"), *Selection));
            return false;
        }
        ProfileBody = Profile->Body.Get();
    }
    const FName Bike(bLegacyPhoto ? Selection + TEXT("VinishBody") : Selection);
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarRiderPhoto(*this, Bike, ProfileBody));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVoicedArrivalSmoke, "AamchiMumbai.Ranwar.VoicedArrival",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarVoicedArrivalSmoke::RunTest(const FString&)
{
    if (!IsFreshSmokeProfile())
    {
        AddError(TEXT("Run the voiced arrival smoke test with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarVoicedArrival(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarAstronomyTest, "AamchiMumbai.Ranwar.Astronomy",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarAstronomyTest::RunTest(const FString& Parameters)
{
    const FRanwarWeather Summer = SampleRanwarWeather(FDateTime(2026, 7, 15), 720.0);
    const FRanwarWeather Winter = SampleRanwarWeather(FDateTime(2026, 12, 6), 720.0);
    const FRanwarWeather WinterSet = SampleRanwarWeather(FDateTime(2026, 12, 6), 1080.0);
    const FRanwarWeather HotSeason = SampleRanwarWeather(FDateTime(2026, 4, 21), 720.0);
    TestTrue(TEXT("Bandra mid-July noon Sun altitude is close to 79 degrees"), Summer.Sun.Z > 0.97);
    TestTrue(TEXT("Bandra early December noon Sun altitude is close to 48 degrees"),
        FMath::IsNearlyEqual(Winter.Sun.Z, 0.74, 0.025));
    TestTrue(TEXT("The December sunset Sun is near Bandra's western horizon"),
        WinterSet.Sun.X < -0.8 && FMath::Abs(WinterSet.Sun.Z) < 0.035);
    TestTrue(TEXT("Monsoon, hot season and dry winter have distinct conditions"),
        Summer.Monsoon > 0.95f && Summer.CloudCover > 0.8f
        && Winter.Monsoon < 0.01f && Winter.CloudCover < 0.25f
        && HotSeason.HotSeason > 0.9f && HotSeason.Monsoon < 0.1f);
    const auto Full = SampleRanwarWeather(FDateTime(2026, 12, 24), 1410.0);
    const auto New = SampleRanwarWeather(FDateTime(2026, 12, 9), 1410.0);
    TestTrue(TEXT("Moon phase and position advance with civil time"),
        Full.IlluminatedMoon > 0.9f && Full.Moon.Z > 0.65 && New.IlluminatedMoon < 0.12f);
    return true;
}

#endif

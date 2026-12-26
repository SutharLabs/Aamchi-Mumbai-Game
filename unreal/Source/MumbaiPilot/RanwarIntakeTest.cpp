#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/PointLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RanwarEnvironment.h"
#include "RanwarTraffic.h"
#include "RanwarVehicle.h"
#include "UnrealClient.h"

namespace
{
    constexpr TCHAR ChetakPath[] =
        TEXT("/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001/Profile.Profile");
    constexpr TCHAR DeliveryPath[] =
        TEXT("/Game/Ranwar/Vehicles/TevyDeliveryScooter/Profile.Profile");

    UWorld* GetIntakeWorld()
    {
        if (GEngine)
        {
            for (const FWorldContext& Context : GEngine->GetWorldContexts())
            {
                UWorld* World = Context.World();
                if (World && World->HasBegunPlay() && World->GetMapName().EndsWith(TEXT("RanwarV1")))
                {
                    return World;
                }
            }
        }
        return nullptr;
    }

    ARanwarVehicle* FindParkedScooter(UWorld& World, FName Tag, const URanwarVehicleVisualProfile& Profile)
    {
        for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
        {
            if ((Tag.IsNone() || It->ActorHasTag(Tag)) && It->GetVehicleMesh()
                && It->GetVehicleMesh()->GetStaticMesh() == Profile.Body)
            {
                return *It;
            }
        }
        return nullptr;
    }

    FBox GetVisibleVehicleBounds(AActor& Vehicle)
    {
        FBox Bounds(ForceInit);
        TInlineComponentArray<UStaticMeshComponent*> Parts(&Vehicle);
        for (const UStaticMeshComponent* Part : Parts)
        {
            if (Part->IsRegistered() && Part->IsVisible() && !Part->bHiddenInGame && Part->GetStaticMesh())
            {
                Bounds += Part->Bounds.GetBox();
            }
        }
        return Bounds;
    }

    double RequiredFieldOfView(const FVector& Eye, const FRotator& View, const FBox& Bounds)
    {
        double Tangent = 0.0;
        for (const double X : {Bounds.Min.X, Bounds.Max.X})
        {
            for (const double Y : {Bounds.Min.Y, Bounds.Max.Y})
            {
                for (const double Z : {Bounds.Min.Z, Bounds.Max.Z})
                {
                    const FVector CameraPoint = View.UnrotateVector(FVector(X, Y, Z) - Eye);
                    if (CameraPoint.X <= 1.0)
                    {
                        return 180.0;
                    }
                    Tangent = FMath::Max(Tangent, FMath::Max(FMath::Abs(CameraPoint.Y),
                        FMath::Abs(CameraPoint.Z) * (16.0 / 9.0)) / CameraPoint.X);
                }
            }
        }
        return FMath::RadiansToDegrees(2.0 * FMath::Atan(Tangent * 1.18));
    }

    bool FrameVehicle(UWorld& World, AActor& Target, ACameraActor& Camera, bool bFront)
    {
        const FBox Bounds = GetVisibleVehicleBounds(Target);
        if (!Bounds.IsValid)
        {
            return false;
        }
        const FVector Aim = Bounds.GetCenter();
        const double Radius = Bounds.GetExtent().Size();
        const FVector Axis = Target.GetActorForwardVector() * (bFront ? 1.0 : -1.0);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarIntakeCamera), true, &Target);
        FCollisionObjectQueryParams Obstacles;
        Obstacles.AddObjectTypesToQuery(ECC_WorldStatic);
        Obstacles.AddObjectTypesToQuery(ECC_WorldDynamic);
        Obstacles.AddObjectTypesToQuery(ECC_Pawn);
        for (const double Distance : {3.5, 4.1, 2.8, 2.1})
        {
            for (const double Angle : {40.0, -40.0, 61.0, -61.0, 78.0, -78.0, 92.0, -92.0})
            {
                const FVector Bearing = Axis.RotateAngleAxis(bFront ? Angle : -Angle, FVector::UpVector);
                for (const double Elevation : {0.24, 0.40, 0.55})
                {
                    const FVector Eye = Aim + (Bearing + FVector::UpVector * Elevation).GetSafeNormal() * (Distance * Radius);
                    const FRotator View = (Aim - Eye).Rotation();
                    const FVector Right = View.RotateVector(FVector::RightVector);
                    const double Span = FVector::DotProduct(Right.GetAbs(), Bounds.GetExtent()) * 0.58;
                    const double Height = Bounds.GetExtent().Z * 0.55;
                    FHitResult Hit;
                    if (World.LineTraceSingleByObjectType(Hit, Eye, Aim, Obstacles, Query)
                        || World.LineTraceSingleByObjectType(Hit, Eye, Aim + Right * Span, Obstacles, Query)
                        || World.LineTraceSingleByObjectType(Hit, Eye, Aim - Right * Span, Obstacles, Query)
                        || World.LineTraceSingleByObjectType(Hit, Eye, Aim - FVector::UpVector * Height, Obstacles, Query)
                        || World.OverlapBlockingTestByChannel(Eye, FQuat::Identity, ECC_Camera,
                            FCollisionShape::MakeSphere(14.0f), Query))
                    {
                        continue;
                    }
                    const double Fov = RequiredFieldOfView(Eye, View, Bounds);
                    if (Fov > 86.0)
                    {
                        continue;
                    }
                    Camera.SetActorLocationAndRotation(Eye, View);
                    Camera.GetCameraComponent()->SetFieldOfView(static_cast<float>(FMath::Max(Fov, 41.0)));
                    return true;
                }
            }
        }
        return false;
    }

    class FReviewRanwarVehicleIntake final : public IAutomationLatentCommand
    {
    public:
        explicit FReviewRanwarVehicleIntake(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = GetIntakeWorld();
            APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
            if (FPlatformTime::Seconds() >= Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for normal Ranwar traffic or capturing the intake."));
                return true;
            }
            if (!PC || !PC->GetPawn())
            {
                return false;
            }
            if (!bPrepared)
            {
                if (!Prepare(*World, *PC))
                {
                    return true;
                }
                bPrepared = true;
                return false;
            }
            if (!Traffic.IsValid())
            {
                for (TActorIterator<ARanwarTrafficCar> It(World); It; ++It)
                {
                    if (It->ActorHasTag(TEXT("MintTealTraffic")) && It->GetVelocity().Size2D() > 35.0)
                    {
                        Traffic = *It;
                        TrafficOrigin = It->GetActorLocation();
                        TInlineComponentArray<UStaticMeshComponent*> Parts(*It);
                        for (UStaticMeshComponent* Part : Parts)
                        {
                            if (Part->GetFName() == TEXT("MintTealFrontLeft"))
                            {
                                ObservedWheel = Part;
                                InitialWheelPose = Part->GetRelativeRotation().Quaternion();
                                break;
                            }
                        }
                        Test.TestTrue(TEXT("The traffic hatchback has four driven visual wheel pivots"),
                            It->HasRollingWheels());
                        Test.TestTrue(TEXT("The traffic hatchback has at least two cooked mesh detail levels"),
                            It->GetBodyMesh() && It->GetBodyMesh()->GetStaticMesh()
                            && It->GetBodyMesh()->GetStaticMesh()->GetNumLODs() >= 2);
                        break;
                    }
                }
                return false;
            }
            if (!bMotionVerified)
            {
                if (FVector::DistSquared2D(TrafficOrigin, Traffic->GetActorLocation()) < FMath::Square(90.0))
                {
                    return false;
                }
                Test.AddInfo(TEXT("The Mint hatchback spawned through regular traffic and travelled at least 0.9 m."));
                Test.TestTrue(TEXT("The hatchback wheel visibly rotates as the native car travels"),
                    ObservedWheel.IsValid()
                    && !InitialWheelPose.Equals(ObservedWheel->GetRelativeRotation().Quaternion(), 0.03));
                bMotionVerified = true;
                if (!FApp::CanEverRender())
                {
                    return true;
                }
                Targets = {Traffic.Get(), Traffic.Get(), Delivery.Get(), Delivery.Get(), Chetak.Get(), Chetak.Get()};
                if (Minivan.IsValid())
                {
                    Targets.Add(Minivan.Get());
                    Targets.Add(Minivan.Get());
                }
                Camera = World->SpawnActor<ACameraActor>();
                if (!Test.TestNotNull(TEXT("Vehicle capture camera"), Camera.Get()))
                {
                    return true;
                }
                if (AHUD* HUD = PC->GetHUD())
                {
                    HUD->bShowHUD = false;
                }
                PC->SetViewTarget(Camera.Get());
            }
            return Capture(*World);
        }

    private:
        bool Prepare(UWorld& World, APlayerController& PC)
        {
            // Start observation at the public Hill Road approach, with the
            // stock traffic generator and left-hand route still active.
            for (TActorIterator<ARanwarTraffic> It(&World); It; ++It)
            {
                const TArray<FVector>& Points = It->GetHillRoadEastboundDriveLane();
                if (Points.Num() > 7)
                {
                    const FVector Point = Points[Points.Num() / 2] + FVector(0, 0, 110);
                    PC.GetPawn()->SetActorLocation(Point, false, nullptr, ETeleportType::TeleportPhysics);
                    PC.SetControlRotation(FRotator(0.0, 90.0, 0.0));
                    break;
                }
            }
            for (TActorIterator<ARanwarEnvironment> It(&World); It; ++It)
            {
                It->PauseClock();
                It->SetTimeMinutes(640.0);
                break;
            }
            const auto* DeliveryProfile = LoadObject<URanwarVehicleVisualProfile>(nullptr, DeliveryPath);
            const auto* ChetakProfile = LoadObject<URanwarVehicleVisualProfile>(nullptr, ChetakPath);
            if (!VerifyProfile(TEXT("Delivery scooter"), DeliveryProfile)
                || !VerifyProfile(TEXT("Chetak"), ChetakProfile))
            {
                return false;
            }
            Delivery = FindParkedScooter(World, TEXT("TevyDabbaScooter"), *DeliveryProfile);
            Chetak = FindParkedScooter(World, NAME_None, *ChetakProfile);
            Test.TestNotNull(TEXT("Delivery scooter is placed by the dabba route"), Delivery.Get());
            Test.TestNotNull(TEXT("Chetak is grounded in its curbside bay"), Chetak.Get());
            if (FPackageName::DoesPackageExist(TEXT("/Game/Ranwar/Vehicles/IndianIntake/MintBoxyMinivan")))
            {
                for (TActorIterator<AActor> It(&World); It; ++It)
                {
                    if (It->ActorHasTag(TEXT("MintBoxyParked")))
                    {
                        Minivan = *It;
                        break;
                    }
                }
                Test.TestNotNull(TEXT("An imported boxy minivan has its parked shop bay"), Minivan.Get());
            }
            return Delivery.IsValid() && Chetak.IsValid();
        }

        bool VerifyProfile(const FString& Label, const URanwarVehicleVisualProfile* Profile)
        {
            return Test.TestTrue(Label + TEXT(" has a cooked body, independent steering and both road wheels"),
                Profile && Profile->HasValidGeometry() && Profile->Fork && Profile->FrontWheel
                && Profile->RearWheel && Profile->FrontWheelRadius > 14.0
                && Profile->RearWheelRadius > 14.0
                && Profile->FrontWheelPivot.X > Profile->RearWheelPivot.X);
        }

        bool Capture(UWorld& World)
        {
            AActor* Target = Targets[Shot].Get();
            if (!Test.TestNotNull(TEXT("Original spawned vehicle remains in the review"), Target))
            {
                return true;
            }
            const bool bFront = Shot % 2 == 0;
            ++ShotFrames;
            if (!bShotRequested && !FrameVehicle(World, *Target, *Camera.Get(), bFront))
            {
                if (ShotFrames < 95)
                {
                    return false;
                }
                Test.AddError(FString::Printf(TEXT("No clear, full-vehicle camera view for %s"), *Target->GetName()));
                ShotFrames = 0;
                return ++Shot == Targets.Num();
            }
            if (ShotFrames < 18)
            {
                return false;
            }
            const FString Directory = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("VehicleIntake"));
            static const TCHAR* Names[] = {TEXT("01-mint-teal-front"), TEXT("02-mint-teal-rear"),
                TEXT("03-dabba-tevy-front"), TEXT("04-dabba-tevy-rear"), TEXT("05-chetak-front"), TEXT("06-chetak-rear"),
                TEXT("07-mint-minivan-front"), TEXT("08-mint-minivan-rear")};
            const FString Path = FPaths::Combine(Directory, FString(Names[Shot]) + TEXT(".png"));
            if (!bShotRequested)
            {
                IFileManager::Get().MakeDirectory(*Directory, true);
                FScreenshotRequest::RequestScreenshot(Path, false, false);
                bShotRequested = true;
                return false;
            }
            if (FScreenshotRequest::IsScreenshotRequested())
            {
                return false;
            }
            Test.TestTrue(FString::Printf(TEXT("Saved rendered frame %s"), Names[Shot]),
                IFileManager::Get().FileSize(*Path) > 15000);
            bShotRequested = false;
            ShotFrames = 0;
            return ++Shot == Targets.Num();
        }

        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 150.0;
        bool bPrepared = false;
        bool bMotionVerified = false;
        bool bShotRequested = false;
        FVector TrafficOrigin = FVector::ZeroVector;
        FQuat InitialWheelPose = FQuat::Identity;
        int32 Shot = 0;
        int32 ShotFrames = 0;
        TWeakObjectPtr<ARanwarVehicle> Delivery;
        TWeakObjectPtr<ARanwarVehicle> Chetak;
        TWeakObjectPtr<ARanwarTrafficCar> Traffic;
        TWeakObjectPtr<UStaticMeshComponent> ObservedWheel;
        TWeakObjectPtr<AActor> Minivan;
        TWeakObjectPtr<ACameraActor> Camera;
        TArray<TWeakObjectPtr<AActor>> Targets;
    };

    class FReviewRanwarChetakUnderside final : public IAutomationLatentCommand
    {
    public:
        explicit FReviewRanwarChetakUnderside(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = GetIntakeWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (FPlatformTime::Seconds() >= Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for the packaged Chetak underside image."));
                return Finish(Player);
            }
            if (!Player || !Player->GetPawn())
            {
                return false;
            }
            if (!Camera.IsValid())
            {
                return !Prepare(*World, *Player) && Finish(Player);
            }
            if (++Frames < 20)
            {
                return false;
            }
            if (!bRequested)
            {
                FScreenshotRequest::RequestScreenshot(Screenshot, false, false);
                bRequested = true;
                return false;
            }
            if (FScreenshotRequest::IsScreenshotRequested())
            {
                return false;
            }
            if (!Test.TestTrue(FString::Printf(TEXT("Rendered %s"), *FPaths::GetCleanFilename(Screenshot)),
                IFileManager::Get().FileSize(*Screenshot) > 15000))
            {
                return Finish(Player);
            }
            if (View == EView::RightUnderside && FParse::Param(FCommandLine::Get(), TEXT("ChetakUndersideOpposite")))
            {
                View = EView::LeftUnderside;
                return !SetView() && Finish(Player);
            }
            if (View < EView::KickstartDetail && FParse::Param(FCommandLine::Get(), TEXT("ChetakKickstartDetail")))
            {
                View = EView::KickstartDetail;
                return !SetView() && Finish(Player);
            }
            if (View < EView::TailpipeDetail && FParse::Param(FCommandLine::Get(), TEXT("ChetakTailpipeDetail")))
            {
                View = EView::TailpipeDetail;
                return !SetView() && Finish(Player);
            }
            if (View < EView::TailpipeMatch && FParse::Param(FCommandLine::Get(), TEXT("ChetakTailpipeMatch")))
            {
                View = EView::TailpipeMatch;
                return !SetView() && Finish(Player);
            }
            return Finish(Player);
        }

    private:
        enum class EView : uint8
        {
            RightUnderside,
            LeftUnderside,
            KickstartDetail,
            TailpipeDetail,
            TailpipeMatch
        };

        bool Prepare(UWorld& World, APlayerController& Player)
        {
            const auto* Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr, ChetakPath);
            if (!Test.TestNotNull(TEXT("The packaged Chetak profile is available"), Profile))
            {
                return false;
            }
            ARanwarVehicle* ParkedScooter = FindParkedScooter(World, NAME_None, *Profile);
            if (!Test.TestTrue(TEXT("The unoccupied Ranwar Chetak has its cooked engine and exhaust fitted"),
                ParkedScooter && !ParkedScooter->HasDriver() && ParkedScooter->FindServicePart(TEXT("Engine"))
                    && ParkedScooter->FindServicePart(TEXT("Exhaust"))))
            {
                return false;
            }
            if (FParse::Param(FCommandLine::Get(), TEXT("ChetakKickstartDetail")))
            {
                const UStaticMeshComponent* Engine = ParkedScooter->FindServicePart(TEXT("Engine"));
                const UStaticMeshComponent* Exhaust = ParkedScooter->FindServicePart(TEXT("Exhaust"));
                const UStaticMeshComponent* Kickstarter = ParkedScooter->FindServicePart(TEXT("Kickstarter"));
                if (!Test.TestTrue(TEXT("The visible exhaust and kickstarter have independent mounts on the crankcase"),
                    Kickstarter && Kickstarter->GetStaticMesh() && Kickstarter->IsVisible()
                        && Exhaust->GetStaticMesh() && Exhaust->IsVisible()
                        && Kickstarter->GetAttachParent() == Engine && Exhaust->GetAttachParent() == Engine))
                {
                    return false;
                }
            }
            Scooter = ParkedScooter;
            Parked = Scooter->GetActorTransform();
            bWasTicking = Scooter->IsActorTickEnabled();
            Scooter->SetActorTickEnabled(false);
            // The original view looks up from below the tire contact plane. Lift the intact scooter for this shot.
            Scooter->SetActorLocation(Parked.GetLocation() + FVector(0.0, 0.0, 500.0),
                false, nullptr, ETeleportType::TeleportPhysics);
            Frame = Scooter->GetVehicleMesh()->GetComponentTransform();
            Camera = World.SpawnActor<ACameraActor>();
            if (!Test.TestNotNull(TEXT("The underside review camera spawned"), Camera.Get()))
            {
                return false;
            }
            UCameraComponent* Lens = Camera->GetCameraComponent();
            Lens->SetProjectionMode(ECameraProjectionMode::Orthographic);
            Lens->SetAutoCalculateOrthoPlanes(false);
            Lens->SetUpdateOrthoPlanes(false);
            Lens->SetOrthoNearClipPlane(1.0f);
            Lens->SetOrthoFarClipPlane(8000.0f);
            Lens->SetConstraintAspectRatio(true);
            Lens->SetAspectRatio(40.0f / 27.0f);

            Fill = World.SpawnActor<APointLight>();
            if (!Test.TestNotNull(TEXT("A fill light reaches the underside"), Fill.Get()))
            {
                return false;
            }
            UPointLightComponent* Light = Fill->PointLightComponent;
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetIntensityUnits(ELightUnits::Candelas);
            Light->SetIntensity(8200.0f);
            Light->SetAttenuationRadius(240.0f);
            Light->SetSourceRadius(18.0f);
            Light->SetCastShadows(false);

            OriginalView = Player.GetViewTarget();
            if (AHUD* HUD = Player.GetHUD())
            {
                bWasShowingHUD = HUD->bShowHUD;
                HUD->bShowHUD = false;
            }
            Player.SetViewTarget(Camera.Get());
            return SetView();
        }

        bool SetView()
        {
            struct FShot
            {
                FVector Eye;
                FVector Aim;
                FVector Fill;
                float Width;
                const TCHAR* Filename;
            };
            static const FShot Shots[] = {
                {{-51.0, 143.0, -73.0}, {-40.0, 13.0, 23.0}, {-15.0, 115.0, -54.0}, 67.0f, TEXT("chetak-underside.png")},
                {{-51.0, -143.0, -73.0}, {-40.0, -13.0, 23.0}, {-15.0, -115.0, -54.0}, 67.0f, TEXT("chetak-underside-left.png")},
                {{-104.0, 154.0, -12.0}, {-41.0, 16.0, 24.0}, {-33.0, 122.0, -18.0}, 58.0f, TEXT("chetak-kickstart-header.png")},
                // Look toward the outlet from behind and outside the rear tire to reveal the opening and the box joint.
                {{-126.0, -67.0, -1.0}, {-45.0, -11.0, 19.0}, {-66.0, -96.0, -18.0}, 43.0f, TEXT("chetak-tailpipe-tip.png")},
                // Match the 1995 Chetak reference's axle height, rear-left angle, and rear-wheel framing.
                {{-127.0, -126.0, 22.0}, {-45.8, -16.4, 16.9}, {-44.0, -91.0, 45.0}, 0.0f, TEXT("chetak-tailpipe-matched.png")}
            };
            static_assert(UE_ARRAY_COUNT(Shots) == static_cast<uint8>(EView::TailpipeMatch) + 1);
            const FShot& Shot = Shots[static_cast<uint8>(View)];
            // Keep the close-up's fill from lighting the inside through the pipe wall.
            const bool bTailpipe = View >= EView::TailpipeDetail;
            Fill->PointLightComponent->SetIntensity(bTailpipe ? 2400.0f : 8200.0f);
            Fill->PointLightComponent->SetCastShadows(bTailpipe);
            const FVector Eye = Frame.TransformPosition(Shot.Eye);
            const FVector Aim = Frame.TransformPosition(Shot.Aim);
            UCameraComponent* Lens = Camera->GetCameraComponent();
            if (View == EView::TailpipeMatch)
            {
                Lens->SetProjectionMode(ECameraProjectionMode::Perspective);
                Lens->SetFieldOfView(39.5f);
            }
            else
            {
                Lens->SetOrthoWidth(Shot.Width);
            }
            Camera->SetActorLocationAndRotation(Eye, (Aim - Eye).Rotation());
            Fill->SetActorLocation(Frame.TransformPosition(Shot.Fill));
            const FString Directory = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("ChetakUnderside"));
            IFileManager::Get().MakeDirectory(*Directory, true);
            Screenshot = FPaths::Combine(Directory, Shot.Filename);
            Frames = 0;
            bRequested = false;
            return Test.TestFalse(TEXT("The underside screenshot uses a fresh run directory"), FPaths::FileExists(Screenshot));
        }

        bool Finish(APlayerController* Player)
        {
            if (Scooter.IsValid())
            {
                Scooter->SetActorTransform(Parked, false, nullptr, ETeleportType::TeleportPhysics);
                Scooter->SetActorTickEnabled(bWasTicking);
            }
            if (Player && OriginalView.IsValid())
            {
                Player->SetViewTarget(OriginalView.Get());
                if (AHUD* HUD = Player->GetHUD())
                {
                    HUD->bShowHUD = bWasShowingHUD;
                }
            }
            if (Fill.IsValid())
            {
                Fill->Destroy();
            }
            if (Camera.IsValid())
            {
                Camera->Destroy();
            }
            return true;
        }

        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 120.0;
        TWeakObjectPtr<ARanwarVehicle> Scooter;
        TWeakObjectPtr<ACameraActor> Camera;
        TWeakObjectPtr<APointLight> Fill;
        TWeakObjectPtr<AActor> OriginalView;
        FTransform Parked;
        FTransform Frame;
        FString Screenshot;
        int32 Frames = 0;
        bool bWasTicking = false;
        bool bWasShowingHUD = false;
        bool bRequested = false;
        EView View = EView::RightUnderside;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVehicleIntakeTest, "AamchiMumbai.Ranwar.VehicleIntake",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarVehicleIntakeTest::RunTest(const FString& Parameters)
{
    ADD_LATENT_AUTOMATION_COMMAND(FReviewRanwarVehicleIntake(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarChetakUndersideTest, "AamchiMumbai.Ranwar.ChetakUnderside",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarChetakUndersideTest::RunTest(const FString& Parameters)
{
    FString UserDir;
    FParse::Value(FCommandLine::Get(), TEXT("UserDir="), UserDir);
    if (!FApp::CanEverRender() || !FApp::IsUnattended() || FParse::Param(FCommandLine::Get(), TEXT("NullRHI"))
        || UserDir.IsEmpty() || FPaths::IsRelative(UserDir)
        || !FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()), UserDir))
    {
        AddError(TEXT("Use a rendered unattended launch with a fresh absolute -UserDir."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FReviewRanwarChetakUnderside(*this));
    return true;
}

#endif

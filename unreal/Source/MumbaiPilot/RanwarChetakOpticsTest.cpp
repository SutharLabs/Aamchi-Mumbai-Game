#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RanwarEnvironment.h"
#include "RanwarGame.h"
#include "RanwarVehicle.h"
#include "UnrealClient.h"

namespace
{
    constexpr TCHAR ChetakProfilePath[] =
        TEXT("/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001/Profile.Profile");
    const FName ServicePartTag(TEXT("RanwarServicePart"));

    UWorld* FindRanwarWorld()
    {
        if (GEngine)
        {
            for (const FWorldContext& Context : GEngine->GetWorldContexts())
            {
                UWorld* World = Context.World();
                if (Context.WorldType == EWorldType::Game && World && World->HasBegunPlay()
                    && World->GetMapName().EndsWith(TEXT("RanwarV1")))
                {
                    return World;
                }
            }
        }
        return nullptr;
    }

    bool MountParkedChetak(UWorld& World, ARanwarCharacter& Walker, ARanwarVehicle& Bike)
    {
        const UCapsuleComponent* Capsule = Walker.GetCapsuleComponent();
        const UBoxComponent* Chassis = Bike.FindComponentByClass<UBoxComponent>();
        if (!Capsule || !Chassis)
        {
            return false;
        }
        const double Radius = Capsule->GetScaledCapsuleRadius();
        const double HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
        const double Clearance = Chassis->GetScaledBoxExtent().Y + Radius + 22.0;
        const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, HalfHeight);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ChetakOpticsEntry), true, &Walker);
        Query.AddIgnoredActor(&Bike);
        const FCollisionObjectQueryParams Ground(ECC_WorldStatic);
        const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
        for (const double Side : {-1.0, 1.0})
        {
            for (const double Along : {0.0, -45.0, 45.0})
            {
                const FVector Site = Bike.GetActorLocation() + Bike.GetActorRightVector() * Side * Clearance
                    + Bike.GetActorForwardVector() * Along;
                FHitResult Hit;
                if (!World.LineTraceSingleByObjectType(Hit, Site + FVector(0, 0, 90), Site - FVector(0, 0, 180),
                    Ground, Query) || Hit.ImpactNormal.Z < 0.7)
                {
                    continue;
                }
                const FVector Stand = Hit.ImpactPoint + FVector(0, 0, HalfHeight + 4.0);
                if (!World.OverlapBlockingTestByChannel(Stand, FQuat::Identity, Capsule->GetCollisionObjectType(),
                    Shape, Query, Responses))
                {
                    Walker.SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
                    if (Bike.TryEnter(&Walker))
                    {
                        return true;
                    }
                }
            }
        }
        return false;
    }

    const FInputActionBinding* FindAction(const UInputComponent& Input, FName Name, EInputEvent Event)
    {
        for (int32 Index = 0; Index < Input.GetNumActionBindings(); ++Index)
        {
            const FInputActionBinding& Binding = Input.GetActionBinding(Index);
            if (Binding.GetActionName() == Name && Binding.KeyEvent == Event)
            {
                return &Binding;
            }
        }
        return nullptr;
    }

    float LampGlow(const UStaticMeshComponent& Mesh, FName Slot)
    {
        const int32 Index = Mesh.GetMaterialIndex(Slot);
        float Glow = -1.0f;
        if (Index != INDEX_NONE)
        {
            const UMaterialInstanceDynamic* Material = Cast<UMaterialInstanceDynamic>(Mesh.GetMaterial(Index));
            if (Material)
            {
                Material->GetScalarParameterValue(FMaterialParameterInfo(TEXT("LampGlow")), Glow);
            }
        }
        return Glow;
    }

    class FCheckRanwarChetakOptics final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarChetakOptics(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            if (FPlatformTime::Seconds() > Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for the Ranwar Chetak optics fixture or its lamp update."));
                Restore();
                return true;
            }
            UWorld* World = FindRanwarWorld();
            if (!World)
            {
                return false;
            }
            if (Stage == EStage::FindFixture)
            {
                APlayerController* Player = World->GetFirstPlayerController();
                ARanwarCharacter* Character = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
                if (!Character)
                {
                    return false;
                }
                if (!Prepare(*World, *Character))
                {
                    Restore();
                    return true;
                }
                Stage = EStage::Day;
                SampleAfter = World->GetTimeSeconds() + 0.35;
                return false;
            }
            if (World->GetTimeSeconds() < SampleAfter)
            {
                return false;
            }
            if (!Bike.IsValid() || !Walker.IsValid() || !Clock.IsValid() || !Profile.IsValid() || !Beam.IsValid())
            {
                Test.AddError(TEXT("The mounted Chetak fixture disappeared during its optics test."));
                Restore();
                return true;
            }
            if (Stage == EStage::Day)
            {
                if (!CheckDay())
                {
                    Restore();
                    return true;
                }
                Clock->SetTimeMinutes(0.0);
                Stage = EStage::Night;
                SampleAfter = World->GetTimeSeconds() + 0.35;
                return false;
            }
            if (Stage == EStage::Night)
            {
                CheckNight();
                if (FParse::Param(FCommandLine::Get(), TEXT("ChetakOpticsCapture"))
                    && FApp::CanEverRender() && !FParse::Param(FCommandLine::Get(), TEXT("nullrhi"))
                    && GEngine->GameViewport && GEngine->GameViewport->Viewport)
                {
                    CaptureDirectory = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("ChetakOptics"),
                        FDateTime::UtcNow().ToString(TEXT("%Y%m%d-%H%M%S")));
                    IFileManager::Get().MakeDirectory(*CaptureDirectory, true);
                    Bike->ToggleChetakHighBeam();
                    Stage = EStage::CaptureDipped;
                    SampleAfter = World->GetTimeSeconds() + 0.16;
                    return false;
                }
            }
            if (Stage == EStage::CaptureDipped)
            {
                RequestCapture(TEXT("01-dipped.png"));
                Stage = EStage::WaitForDipped;
                return false;
            }
            if (!PendingCapture.IsEmpty())
            {
                if (IFileManager::Get().FileSize(*PendingCapture) <= 0)
                {
                    return false;
                }
                Test.AddInfo(FString::Printf(TEXT("Recorded mounted Chetak optics at %s."), *PendingCapture));
                PendingCapture.Reset();
            }
            if (Stage == EStage::WaitForDipped)
            {
                Bike->ToggleChetakHighBeam();
                Stage = EStage::CaptureMain;
                SampleAfter = World->GetTimeSeconds() + 0.16;
                return false;
            }
            if (Stage == EStage::CaptureMain)
            {
                RequestCapture(TEXT("02-main.png"));
                Stage = EStage::WaitForMain;
                return false;
            }
            CheckDismount();
            Restore();
            return true;
        }

    private:
        enum class EStage { FindFixture, Day, Night, CaptureDipped, WaitForDipped, CaptureMain, WaitForMain };

        void RequestCapture(const TCHAR* Name)
        {
            PendingCapture = FPaths::ConvertRelativePathToFull(FPaths::Combine(CaptureDirectory, Name));
            FScreenshotRequest::RequestScreenshot(PendingCapture, false, false);
        }

        bool Prepare(UWorld& World, ARanwarCharacter& Character)
        {
            Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr, ChetakProfilePath);
            if (!Test.TestTrue(TEXT("The cooked Chetak has its service and optics profiles"),
                Profile.IsValid() && Profile->HasValidGeometry() && Profile->Fork && Profile->MirrorMaterial
                && Profile->MirrorLenses.Num() == 1 && Profile->ClassicLamps.ReflectorMaterial
                && Profile->ClassicLamps.TailMaterial))
            {
                return false;
            }
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                if (It->GetVehicleMesh() && It->GetVehicleMesh()->GetStaticMesh() == Profile->Body)
                {
                    Bike = *It;
                    break;
                }
            }
            const TActorIterator<ARanwarEnvironment> Environment(&World);
            if (!Test.TestTrue(TEXT("The normal Ranwar spawn includes a parked Chetak and clock"),
                Bike.IsValid() && Environment))
            {
                return false;
            }
            if (!CheckServiceParts())
            {
                return false;
            }
            // Reapply the cooked service assembly before mounting. This exercises the same refit
            // path as the native spawn and detects lifecycle bugs such as duplicate lights or parts.
            Bike->SetVehicleKind(Profile->Family, Profile.Get());
            if (!CheckServiceParts())
            {
                return false;
            }
            UStaticMeshComponent* Headlamp = Bike->FindServicePart(TEXT("Headlamp"));
            TInlineComponentArray<USpotLightComponent*> Lights(Bike.Get());
            Lights.RemoveAll([](const USpotLightComponent* Light)
            {
                return !Light->ComponentHasTag(TEXT("RanwarHeadlamp"));
            });
            if (!Test.TestTrue(TEXT("Exactly one native candela beam refits to the headlamp lens"),
                Lights.Num() == 1 && Lights[0]->IsRegistered() && Lights[0]->GetAttachParent() == Headlamp
                && Lights[0]->GetLightUnits() == ELightUnits::Candelas
                && Lights[0]->GetRelativeLocation().Equals(Profile->ClassicLamps.BeamOffset, 0.02)))
            {
                return false;
            }
            Beam = Lights[0];
            UStaticMeshComponent* Mirror = Bike->FindServicePart(TEXT("Mirror"));
            MirrorIdle = Mirror->GetMaterial(Mirror->GetMaterialIndex(Profile->MirrorLenses[0].MaterialSlot));
            Clock = *Environment;
            OriginalTime = Clock->GetTimeMinutes();
            Walker = &Character;
            WalkerStart = Character.GetActorTransform();
            Clock->SetTimeMinutes(720.0);
            return Test.TestTrue(TEXT("The player mounts the refitted curbside Chetak through TryEnter"),
                MountParkedChetak(World, Character, *Bike.Get()) && Bike->GetDriver() == &Character);
        }

        bool CheckServiceParts()
        {
            const TInlineComponentArray<UStaticMeshComponent*> Meshes(Bike.Get());
            const UStaticMeshComponent* const* ForkMatch = Meshes.FindByPredicate(
                [](const UStaticMeshComponent* Mesh) { return Mesh->GetFName() == TEXT("VisualFork"); });
            if (!Test.TestTrue(TEXT("The authored fork is attached to the scooter body"),
                ForkMatch && (*ForkMatch)->GetAttachParent() == Bike->GetVehicleMesh()
                && (*ForkMatch)->GetStaticMesh() == Profile->Fork))
            {
                return false;
            }
            constexpr const TCHAR* PartIds[] = {TEXT("Headlamp"), TEXT("Mirror"), TEXT("FrontFender"),
                TEXT("LeftCowl"), TEXT("RightCowl"), TEXT("RiderSaddle"), TEXT("PillionSeat"), TEXT("FuelCap"),
                TEXT("CenterStand"), TEXT("RearSpare"), TEXT("Engine"), TEXT("Kickstarter"), TEXT("Exhaust"), TEXT("TailLamp")};
            const FName EngineId(TEXT("Engine"));
            const FName KickstarterId(TEXT("Kickstarter"));
            const FName ExhaustId(TEXT("Exhaust"));
            const UStaticMeshComponent* Engine = Bike->FindServicePart(EngineId);
            bool bValid = Test.TestEqual(TEXT("Each Chetak service mesh is registered on the actor"),
                Meshes.FilterByPredicate([](const UStaticMeshComponent* Mesh)
                {
                    return Mesh->IsRegistered() && Mesh->ComponentHasTag(ServicePartTag);
                }).Num(), static_cast<int32>(UE_ARRAY_COUNT(PartIds)));
            bValid &= Test.TestEqual(TEXT("The cooked Chetak authors every service module ID"),
                Profile->ServiceParts.Num(), static_cast<int32>(UE_ARRAY_COUNT(PartIds)));
            TSet<const UStaticMeshComponent*> Seen;
            for (int32 Index = 0; Index < UE_ARRAY_COUNT(PartIds); ++Index)
            {
                const FName Id(PartIds[Index]);
                const FRanwarVehicleServicePart* Definition = Profile->ServiceParts.FindByPredicate(
                    [Id](const FRanwarVehicleServicePart& Part) { return Part.PartId == Id; });
                const UStaticMeshComponent* Part = Bike->FindServicePart(Id);
                const bool bSteers = Index < 3;
                const bool bOnEngine = Id == ExhaustId || Id == KickstarterId;
                const FName ExpectedParentId = bOnEngine ? EngineId : NAME_None;
                const UStaticMeshComponent* ExpectedParent = bOnEngine ? Engine
                    : (bSteers ? *ForkMatch : Bike->GetVehicleMesh());
                bValid &= Test.TestTrue(FString::Printf(TEXT("%s is a unique visible module on its authored pivot"), PartIds[Index]),
                    Definition && Definition->bFollowsFork == bSteers && Definition->ParentPartId == ExpectedParentId
                    && Part && !Seen.Contains(Part)
                    && Part->IsRegistered() && Part->IsVisible() && Part->ComponentHasTag(Id)
                    && Definition->Mesh && Part->GetStaticMesh() == Definition->Mesh
                    && ExpectedParent && Part->GetAttachParent() == ExpectedParent
                    && Part->GetRelativeLocation().Equals(Definition->RelativePivot, 0.02)
                    && Part->GetCollisionEnabled() == ECollisionEnabled::NoCollision);
                if (Part)
                {
                    Seen.Add(Part);
                }
            }
            const UStaticMeshComponent* Exhaust = Bike->FindServicePart(ExhaustId);
            const UStaticMeshComponent* Kickstarter = Bike->FindServicePart(KickstarterId);
            const auto* RearWheel = Meshes.FindByPredicate([](const UStaticMeshComponent* Mesh)
            {
                return Mesh->GetFName() == TEXT("VisualRearWheel");
            });
            bValid &= Test.TestTrue(TEXT("The body-mounted engine carries the exhaust independently of the rolling rear wheel"),
                Engine && Engine->GetAttachParent() == Bike->GetVehicleMesh()
                && Exhaust && Exhaust->GetAttachParent() == Engine
                && RearWheel && (*RearWheel)->GetAttachParent() == Engine && *RearWheel != Exhaust);
            bValid &= Test.TestTrue(TEXT("The kickstarter has its own crankcase pivot beside the exhaust"),
                Kickstarter && Kickstarter != Exhaust && Kickstarter->GetAttachParent() == Engine);
            return bValid;
        }

        bool CheckDay()
        {
            UInputComponent* Input = Bike->InputComponent;
            if (!Test.TestNotNull(TEXT("The mounted scooter receives native inputs"), Input))
            {
                return false;
            }
            const FInputActionBinding* MainBeam = FindAction(*Input, TEXT("ChetakMainBeam"), IE_Pressed);
            const FInputActionBinding* Brake = FindAction(*Input, TEXT("Jump"), IE_Pressed);
            const FInputActionBinding* Release = FindAction(*Input, TEXT("Jump"), IE_Released);
            if (!Test.TestTrue(TEXT("The lighting and stop-lamp actions are bound"), MainBeam && Brake && Release))
            {
                return false;
            }
            const APlayerController* Player = Cast<APlayerController>(Bike->GetController());
            Test.TestTrue(TEXT("The normal L binding selects the manual main beam"),
                Player && Player->PlayerInput && Player->PlayerInput->GetKeysForAction(TEXT("ChetakMainBeam"))
                    .ContainsByPredicate([](const FInputActionKeyMapping& Key) { return Key.Key == EKeys::L; }));
            Test.TestTrue(TEXT("Daylight leaves the automatic beam, reflector and running lamp off"),
                Clock->GetNightLightWeight() < 0.02f && !Beam->IsVisible()
                && FMath::IsNearlyZero(HeadlampGlow()) && FMath::IsNearlyZero(TailLampGlow()));
            Brake->ActionDelegate.Execute(EKeys::SpaceBar);
            Test.TestTrue(TEXT("The stop lamp still responds to the brake in daylight"),
                !Beam->IsVisible() && FMath::IsNearlyEqual(TailLampGlow(), 1.0f));
            Release->ActionDelegate.Execute(EKeys::SpaceBar);
            MainBeam->ActionDelegate.Execute(EKeys::L);
            Test.TestTrue(TEXT("The bound manual main beam is available in daylight"),
                Beam->IsVisible() && FMath::IsNearlyEqual(Beam->Intensity, Profile->ClassicLamps.MainCandelas, 1.0f)
                && HeadlampGlow() > 1.0f);
            Bike->ToggleChetakHighBeam();
            Test.TestTrue(TEXT("Returning to automatic dipped mode turns the daytime beam off"),
                !Beam->IsVisible() && FMath::IsNearlyZero(HeadlampGlow()));
            return true;
        }

        void CheckNight()
        {
            const float Night = Clock->GetNightLightWeight();
            const float DippedCone = Beam->OuterConeAngle;
            DippedPitch = Beam->GetRelativeRotation().Pitch;
            const float DippedGlow = HeadlampGlow();
            Test.TestTrue(TEXT("A nighttime rider starts with a warm, downward dipped beam at the lens"),
                Night > 0.95f && Beam->IsVisible() && DippedPitch < -1.5
                && FMath::IsNearlyEqual(Beam->Intensity, Profile->ClassicLamps.DippedCandelas * Night, 1.0f)
                && Beam->GetLightColor().R > Beam->GetLightColor().B && DippedGlow > 0.0f
                && FMath::IsNearlyEqual(TailLampGlow(), Night * 0.22f, 0.01f));
            Bike->ToggleChetakHighBeam();
            Test.TestTrue(TEXT("The mounted main beam lifts and narrows its cone and brightens its lens"),
                Beam->IsVisible() && Beam->OuterConeAngle < DippedCone
                && Beam->GetRelativeRotation().Pitch > DippedPitch
                && FMath::IsNearlyEqual(Beam->Intensity, Profile->ClassicLamps.MainCandelas, 1.0f)
                && HeadlampGlow() > DippedGlow);
            CheckSteering();
            CheckMirror();
        }

        void CheckDismount()
        {
            if (!Test.TestTrue(TEXT("The rider can dismount the parked Chetak at night"), Bike->ExitDriver()))
            {
                return;
            }
            UStaticMeshComponent* Mirror = Bike->FindServicePart(TEXT("Mirror"));
            const int32 MirrorSlot = Mirror->GetMaterialIndex(Profile->MirrorLenses[0].MaterialSlot);
            Test.TestTrue(TEXT("Dismounting powers off the optics and restores the idle mirror finish"),
                !Beam->IsVisible() && FMath::IsNearlyZero(HeadlampGlow()) && FMath::IsNearlyZero(TailLampGlow())
                && MirrorSlot != INDEX_NONE && Mirror->GetMaterial(MirrorSlot) == MirrorIdle.Get());
            if (Test.TestTrue(TEXT("The walker can remount the same Chetak"), Bike->TryEnter(Walker.Get())))
            {
                Test.TestTrue(TEXT("A new ride defaults to the dipped mode after parking with main beam selected"),
                    Beam->IsVisible() && FMath::IsNearlyEqual(Beam->Intensity,
                        Profile->ClassicLamps.DippedCandelas * Clock->GetNightLightWeight(), 1.0f)
                    && FMath::IsNearlyEqual(Beam->GetRelativeRotation().Pitch, DippedPitch, 0.01));
            }
        }

        void CheckSteering()
        {
            const UInputComponent* Input = Bike->InputComponent;
            const FInputAxisBinding* Steer = Input ? Input->AxisBindings.FindByPredicate(
                [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveRight"); }) : nullptr;
            if (!Test.TestNotNull(TEXT("The mounted Chetak has the normal steering axis"), Steer))
            {
                return;
            }
            const UStaticMeshComponent* Headlamp = Bike->FindServicePart(TEXT("Headlamp"));
            const USceneComponent* Fork = Headlamp->GetAttachParent();
            const FVector StraightBeam = Beam->GetForwardVector();
            const FTransform LensToFork = Headlamp->GetRelativeTransform();
            const FTransform BeamToLens = Beam->GetRelativeTransform();
            for (const float Lock : {-1.0f, 1.0f, 0.0f})
            {
                Steer->AxisDelegate.Execute(Lock);
                for (int32 Step = 0; Step < 12; ++Step)
                {
                    static_cast<AActor&>(*Bike.Get()).Tick(0.05f);
                }
                const FQuat Expected(Profile->SteeringAxis, FMath::DegreesToRadians(Profile->MaxSteeringDegrees * Lock));
                Test.TestTrue(FString::Printf(TEXT("Steering input %.0f keeps beam and lens on the approved fork pivot"), Lock),
                    Fork->GetRelativeRotation().Quaternion().AngularDistance(Expected) < FMath::DegreesToRadians(0.3)
                    && Headlamp->GetRelativeTransform().Equals(LensToFork, 0.002)
                    && Beam->GetRelativeTransform().Equals(BeamToLens, 0.002)
                    && Beam->GetComponentLocation().Equals(
                        Headlamp->GetComponentTransform().TransformPosition(BeamToLens.GetLocation()), 0.02)
                    && (Lock == 0.0f || FVector::DotProduct(Beam->GetForwardVector(), StraightBeam) < 0.98));
            }
        }

        void CheckMirror()
        {
            UStaticMeshComponent* Mirror = Bike->FindServicePart(TEXT("Mirror"));
            const FRanwarVehicleMirrorLens& Lens = Profile->MirrorLenses[0];
            const int32 Slot = Mirror->GetMaterialIndex(Lens.MaterialSlot);
            URanwarVehicleMirrors* Mirrors = Bike->FindComponentByClass<URanwarVehicleMirrors>();
            const bool bHasMirrorRuntime = Test.TestNotNull(TEXT("The articulated mirror has a runtime capture component"), Mirrors);
            const bool bHasLensSlot = Test.TestTrue(TEXT("The articulated mirror has its authored lens slot"), Slot != INDEX_NONE);
            const bool bHasNormalizedNormal = Test.TestTrue(TEXT("The authored mirror lens normal is normalized"), Lens.Normal.IsNormalized());
            Test.TestNotNull(TEXT("The cooked mirror has its authored idle lens material"), MirrorIdle.Get());
            if (!bHasMirrorRuntime || !bHasLensSlot || !bHasNormalizedNormal)
            {
                return;
            }
            if (!FApp::CanEverRender() || FParse::Param(FCommandLine::Get(), TEXT("nullrhi"))
                || Bike->GetWorld()->GetFeatureLevel() < ERHIFeatureLevel::SM5)
            {
                Test.AddInfo(TEXT("The active mirror capture requires a rendering SM5 client. Lens mounting was verified."));
                return;
            }
            const FTransform& Frame = Mirror->GetComponentTransform();
            const FVector Center = Frame.TransformPosition(Lens.Center);
            const FVector Normal = Frame.TransformVectorNoScale(Lens.Normal);
            const FVector Eye = Bike->GetVehicleMesh()->GetComponentTransform().TransformPosition(
                Profile->DriverHip + FVector(6.0, 0.0, 63.5));
            const FVector ToLens = (Center - Eye).GetSafeNormal();
            const FVector Reflected = ToLens.MirrorByVector(Normal);
            Mirrors->Stop();
            Mirrors->Update(0.1f, Eye, Eye, -ToLens);
            Test.TestTrue(TEXT("Looking away leaves the stock mirror finish in place"),
                Mirror->GetMaterial(Slot) == MirrorIdle.Get());
            Mirrors->Update(0.1f, Eye, Eye, ToLens);
            UTexture* Reflection = nullptr;
            const UMaterialInstanceDynamic* Active = Cast<UMaterialInstanceDynamic>(Mirror->GetMaterial(Slot));
            const bool bHasReflection = Active && Active->GetTextureParameterValue(
                FMaterialParameterInfo(TEXT("RearViewTexture")), Reflection);
            const TInlineComponentArray<USceneCaptureComponent2D*> Captures(Bike.Get());
            const USceneCaptureComponent2D* const* Capture = Captures.FindByPredicate(
                [Reflection](const USceneCaptureComponent2D* Part) { return Part->TextureTarget == Reflection; });
            Test.TestTrue(TEXT("The mounted mirror presents its captured view along the authored rearward reflection"),
                bHasReflection && Cast<UTextureRenderTarget2D>(Reflection) && Capture && (*Capture)->IsRegistered()
                && (*Capture)->GetComponentLocation().Equals(Center + Normal, 0.04)
                && (*Capture)->GetForwardVector().Equals(Reflected, 0.01)
                && FVector::DotProduct(Reflected, Bike->GetActorForwardVector()) < -0.75);
        }

        float HeadlampGlow() const
        {
            return LampGlow(*Bike->FindServicePart(TEXT("Headlamp")), Profile->ClassicLamps.ReflectorSlot);
        }

        float TailLampGlow() const
        {
            return LampGlow(*Bike->FindServicePart(TEXT("TailLamp")), Profile->ClassicLamps.TailSlot);
        }

        void Restore()
        {
            if (Clock.IsValid())
            {
                Clock->SetTimeMinutes(OriginalTime);
            }
            if (Bike.IsValid() && Walker.IsValid() && Bike->GetDriver() == Walker.Get())
            {
                Test.TestTrue(TEXT("The optics fixture returns the player to their walker"), Bike->ExitDriver());
            }
            if (Walker.IsValid() && Walker->GetController())
            {
                Walker->SetActorTransform(WalkerStart, false, nullptr, ETeleportType::TeleportPhysics);
            }
        }

        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 65.0;
        EStage Stage = EStage::FindFixture;
        TWeakObjectPtr<URanwarVehicleVisualProfile> Profile;
        TWeakObjectPtr<ARanwarVehicle> Bike;
        TWeakObjectPtr<ARanwarCharacter> Walker;
        TWeakObjectPtr<ARanwarEnvironment> Clock;
        TWeakObjectPtr<USpotLightComponent> Beam;
        TWeakObjectPtr<UMaterialInterface> MirrorIdle;
        FTransform WalkerStart;
        FString CaptureDirectory;
        FString PendingCapture;
        double DippedPitch = 0.0;
        double OriginalTime = 0.0;
        double SampleAfter = 0.0;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarChetakOptics, "AamchiMumbai.Ranwar.ChetakOptics",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarChetakOptics::RunTest(const FString&)
{
    FString UserDir;
    FParse::Value(FCommandLine::Get(), TEXT("UserDir="), UserDir);
    if (UserDir.IsEmpty() || FPaths::IsRelative(UserDir)
        || !FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()), UserDir)
        || UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress0"), 0)
        || UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress1"), 0))
    {
        AddError(TEXT("Run ChetakOptics on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarChetakOptics(*this));
    return true;
}

#endif

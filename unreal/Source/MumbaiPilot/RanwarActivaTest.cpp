#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RanwarGame.h"
#include "RanwarVehicle.h"

namespace
{
    UWorld* ActivaGameWorld()
    {
        if (GEngine)
        {
            for (const FWorldContext& Context : GEngine->GetWorldContexts())
            {
                UWorld* World = Context.World();
                if ((Context.WorldType == EWorldType::Game || Context.WorldType == EWorldType::PIE)
                    && World && World->HasBegunPlay() && World->GetMapName().EndsWith(TEXT("RanwarV1")))
                {
                    return World;
                }
            }
        }
        return nullptr;
    }

    AActor* AddRoadBox(UWorld& World, const FVector& Position, const FVector& Extent, double Yaw = 0.0)
    {
        AActor* Actor = World.SpawnActor<AActor>();
        if (Actor)
        {
            UBoxComponent* Box = NewObject<UBoxComponent>(Actor);
            Actor->SetRootComponent(Box);
            Box->SetBoxExtent(Extent);
            Box->SetCollisionProfileName(TEXT("BlockAll"));
            Box->SetWorldLocationAndRotation(Position, FRotator(0.0, Yaw, 0.0));
            Box->RegisterComponent();
        }
        return Actor;
    }

    void ActivaDrive(APlayerController& Player, float Throttle, float Steer)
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

    void ActivaBrake(APlayerController& Player, bool bPressed)
    {
        Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0),
            EKeys::SpaceBar, bPressed ? IE_Pressed : IE_Released, 0));
    }

    class FDriveRanwarActiva final : public IAutomationLatentCommand
    {
    public:
        explicit FDriveRanwarActiva(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = ActivaGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (FPlatformTime::Seconds() > Deadline)
            {
                Test.AddError(FString::Printf(TEXT("Activa road check timed out in phase %d at %.1f km/h."),
                    static_cast<int32>(Phase), Scooter.IsValid() ? Scooter->GetSpeedKph() : 0.0));
                return Finish(Player);
            }
            if (!Player || !Player->IsLocalController())
            {
                return false;
            }
            if (!Scooter.IsValid())
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Walker || Walker->GetCharacterMovement()->IsFalling())
                {
                    return false;
                }
                if (!Prepare(*World, *Player, *Walker))
                {
                    return Finish(Player);
                }
                return false;
            }
            if (Player->GetPawn() != Scooter.Get())
            {
                Test.AddError(TEXT("The local player lost the Activa pawn during the road check."));
                return Finish(Player);
            }

            const FVector Position = Scooter->GetActorLocation();
            const double Speed = Scooter->GetSpeedKph();
            switch (Phase)
            {
            case EPhase::Launch:
                ActivaDrive(*Player, 1.0f, 0.0f);
                if (Speed >= 25.0)
                {
                    const double GroundTravel = Position.X - LaunchPosition.X;
                    const FQuat FrontExpected = FQuat(FVector::RightVector, GroundTravel / Profile->FrontWheelRadius) * FrontAtLaunch;
                    const FQuat RearExpected = FQuat(FVector::RightVector, GroundTravel / Profile->RearWheelRadius) * RearAtLaunch;
                    Test.TestTrue(TEXT("The normal throttle launches the Activa without an arcade speed jump"),
                        GroundTravel > 350.0 && GroundTravel < 3000.0 && World->GetTimeSeconds() - LaunchTime > 2.0);
                    Test.TestTrue(TEXT("Both wheel meshes roll independently at their respective radii"),
                        FrontExpected.AngularDistance(FrontWheel->GetRelativeRotation().Quaternion()) < 0.08
                            && RearExpected.AngularDistance(RearWheel->GetRelativeRotation().Quaternion()) < 0.08);
                    BrakeFrom = Position;
                    ActivaDrive(*Player, 0.0f, 0.0f);
                    ActivaBrake(*Player, true);
                    Phase = EPhase::Brake;
                }
                break;
            case EPhase::Brake:
                if (Speed < 0.25)
                {
                    const double Distance = FVector::Dist2D(Position, BrakeFrom);
                    Test.TestTrue(TEXT("The normal brake brings the Activa to a rolling stop from 25 km/h"),
                        Distance > 180.0 && Distance < 900.0 && Scooter->GetCondition() == 100.0f);
                    InitialYaw = Scooter->GetActorRotation().Yaw;
                    ActivaBrake(*Player, false);
                    Phase = EPhase::Turn;
                }
                break;
            case EPhase::Turn:
                ActivaDrive(*Player, 0.72f, 0.62f);
                if (FMath::FindDeltaAngleDegrees(InitialYaw, Scooter->GetActorRotation().Yaw) > 14.0
                    && Speed > 7.0)
                {
                    const FQuat ForkPose = Fork->GetRelativeRotation().Quaternion();
                    const double ForkAngle = FMath::RadiansToDegrees(FQuat::Identity.AngularDistance(ForkPose));
                    const FRotator BodyPose = Scooter->GetVehicleMesh()->GetRelativeRotation();
                    const double Lean = FMath::Abs(BodyPose.Roll);
                    Test.TestTrue(TEXT("Right steering turns the canted fork and banks the scooter into the turn"),
                        ForkAngle > 5.0 && ForkAngle <= 30.2 && ForkPose.RotateVector(FVector::ForwardVector).Y > 0.06
                            && Lean > 1.8 && Lean < 32.0 && BodyPose.Quaternion().RotateVector(FVector::UpVector).Y > 0.025);
                    Test.TestTrue(TEXT("The movement hull remains upright as the scooter body banks"),
                        FMath::Abs(Scooter->GetActorRotation().Roll) < 1.0);
                    ActivaDrive(*Player, 0.0f, 0.0f);
                    ActivaBrake(*Player, true);
                    Phase = EPhase::Reposition;
                }
                break;
            case EPhase::Reposition:
                if (Speed < 0.1 && Scooter->GetVelocity().Size2D() < 12.0)
                {
                    if (!Test.TestTrue(TEXT("A stable scooter can be positioned at the parking-approach line"),
                        Scooter->PlaceOnGround(Origin, FRotator::ZeroRotator)))
                    {
                        return Finish(Player);
                    }
                    Wall = AddRoadBox(*World, Origin + FVector(305.0, 0.0, 105.0), FVector(35.0, 420.0, 105.0));
                    if (!Wall.IsValid())
                    {
                        Test.AddError(TEXT("The parking fixture wall did not spawn."));
                        return Finish(Player);
                    }
                    ActivaBrake(*Player, false);
                    Phase = EPhase::ParkingBump;
                }
                break;
            case EPhase::ParkingBump:
                ActivaDrive(*Player, 0.26f, 0.0f);
                if (Position.X - Origin.X >= 171.0 && Speed < 0.8)
                {
                    Test.TestTrue(TEXT("A parking-speed wall contact leaves the Activa undamaged"),
                        Position.X - Origin.X < 181.0 && Scooter->GetCondition() == 100.0f && !Scooter->HasDeformedBody());
                    Wall->Destroy();
                    Wall = AddRoadBox(*World, Origin + FVector(3480.0, 0.0, 105.0), FVector(35.0, 470.0, 105.0), 45.0);
                    if (!Wall.IsValid() || !Scooter->PlaceOnGround(Origin, FRotator::ZeroRotator))
                    {
                        Test.AddError(TEXT("The angled impact approach was not clear."));
                        return Finish(Player);
                    }
                    Phase = EPhase::Impact;
                }
                break;
            case EPhase::Impact:
                if (Scooter->GetCondition() < 98.0f)
                {
                    Test.TestTrue(TEXT("An oblique moving impact takes condition and leaves the scooter outside the barrier"),
                        ImpactSpeed > 30.0 && Scooter->GetCondition() < 88.0f
                            && FVector::DotProduct(Position - Wall->GetActorLocation(), Wall->GetActorForwardVector()) < 0.0);
                    Test.TestTrue(TEXT("A substantial side impact deforms Activa bodywork"), Scooter->HasDeformedBody());
                    Test.AddInfo(FString::Printf(TEXT("Activa oblique impact approach %.1f km/h, condition %.1f%%."),
                        ImpactSpeed, Scooter->GetCondition()));
                    ActivaDrive(*Player, 0.0f, 0.0f);
                    ImpactTime = World->GetTimeSeconds();
                    Phase = EPhase::Slide;
                    break;
                }
                ImpactSpeed = FMath::Max(ImpactSpeed, Speed);
                ActivaDrive(*Player, 1.0f, 0.0f);
                break;
            case EPhase::Slide:
                PeakImpactLean = FMath::Max(PeakImpactLean, FMath::Abs(Scooter->GetVehicleMesh()->GetRelativeRotation().Roll));
                if (World->GetTimeSeconds() - ImpactTime > 2.8)
                {
                    Test.TestTrue(TEXT("The Activa goes down, scrubs speed and regains its balance"),
                        PeakImpactLean > 44.0 && Scooter->GetVelocity().Size2D() < 45.0
                            && FMath::Abs(Scooter->GetVehicleMesh()->GetRelativeRotation().Roll) < 8.0);
                    return Finish(Player);
                }
                break;
            }
            return false;
        }

    private:
        enum class EPhase : uint8 { Launch, Brake, Turn, Reposition, ParkingBump, Impact, Slide };

        bool Prepare(UWorld& World, APlayerController& Player, ARanwarCharacter& Walker)
        {
            Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/Activa6GProfile.Activa6GProfile"));
            if (!Test.TestTrue(TEXT("The native Activa profile supplies the real wheelbase, radii and caster"),
                Profile && Profile->HasValidGeometry()
                    && FMath::IsNearlyEqual(Profile->FrontWheelPivot.X - Profile->RearWheelPivot.X, 126.0, 0.05)
                    && FMath::IsNearlyEqual(Profile->FrontWheelRadius, 23.34, 0.05)
                    && FMath::IsNearlyEqual(Profile->RearWheelRadius, 21.70, 0.05)
                    && FMath::IsNearlyEqual(FMath::Abs(Profile->SteeringAxis.X), FMath::Sin(FMath::DegreesToRadians(27.5)), 0.01)))
            {
                return false;
            }
            bool bFoundPlacedActiva = false;
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                if (It->GetVehicleMesh()->GetStaticMesh() == Profile->Body)
                {
                    bFoundPlacedActiva = true;
                    break;
                }
            }
            if (!Test.TestTrue(TEXT("Ranwar has a real parked Activa available through its vehicle fleet"), bFoundPlacedActiva))
            {
                return false;
            }

            WalkerEntry = Walker.GetActorTransform();
            OriginalWalker = &Walker;
            Origin = Walker.GetActorLocation() + FVector(0.0, 0.0, 6000.0);
            Floor = AddRoadBox(World, Origin + FVector(2100.0, 0.0, -40.0), FVector(3000.0, 560.0, 40.0));
            Scooter = World.SpawnActor<ARanwarVehicle>(Origin + FVector(0.0, 0.0, 300.0), FRotator::ZeroRotator);
            if (!Floor.IsValid() || !Scooter.IsValid())
            {
                Test.AddError(TEXT("The Activa road fixture or scooter did not spawn."));
                return false;
            }
            Scooter->SetVehicleKind(ERanwarVehicleKind::Scooter);
            Fork = Cast<UStaticMeshComponent>(Scooter->GetDefaultSubobjectByName(TEXT("VisualFork")));
            FrontWheel = Cast<UStaticMeshComponent>(Scooter->GetDefaultSubobjectByName(TEXT("VisualFrontWheel")));
            RearWheel = Cast<UStaticMeshComponent>(Scooter->GetDefaultSubobjectByName(TEXT("VisualRearWheel")));
            if (!Test.TestTrue(TEXT("The stock scooter mounts the authored body, fork and two wheel meshes"), Fork
                && FrontWheel && RearWheel && Scooter->GetVehicleMesh()->GetStaticMesh() == Profile->Body
                && Fork->GetStaticMesh() == Profile->Fork && FrontWheel->GetStaticMesh() == Profile->FrontWheel
                && RearWheel->GetStaticMesh() == Profile->RearWheel && FrontWheel->GetAttachParent() == Fork))
            {
                return false;
            }
            Walker.SetActorLocation(Origin + FVector(0.0, 150.0, Walker.GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 5.0),
                false, nullptr, ETeleportType::TeleportPhysics);
            if (!Test.TestTrue(TEXT("Omkar can enter and possess the stock Activa through the normal interaction"),
                Scooter->PlaceOnGround(Origin, FRotator::ZeroRotator) && Scooter->TryEnter(&Walker) && Player.GetPawn() == Scooter.Get()))
            {
                return false;
            }
            FrontAtLaunch = FrontWheel->GetRelativeRotation().Quaternion();
            RearAtLaunch = RearWheel->GetRelativeRotation().Quaternion();
            LaunchPosition = Scooter->GetActorLocation();
            LaunchTime = World.GetTimeSeconds();
            return true;
        }

        bool Finish(APlayerController* Player)
        {
            if (Player && Scooter.IsValid() && Player->GetPawn() == Scooter.Get())
            {
                ActivaBrake(*Player, false);
                ActivaDrive(*Player, 0.0f, 0.0f);
                Scooter->ExitDriver();
            }
            if (OriginalWalker.IsValid())
            {
                OriginalWalker->SetActorTransform(WalkerEntry, false, nullptr, ETeleportType::TeleportPhysics);
            }
            for (AActor* Actor : {static_cast<AActor*>(Scooter.Get()), Floor.Get(), Wall.Get()})
            {
                if (Actor)
                {
                    Actor->Destroy();
                }
            }
            return true;
        }

        FAutomationTestBase& Test;
        TWeakObjectPtr<ARanwarVehicle> Scooter;
        TWeakObjectPtr<ARanwarCharacter> OriginalWalker;
        TWeakObjectPtr<AActor> Floor;
        TWeakObjectPtr<AActor> Wall;
        FTransform WalkerEntry;
        FVector Origin;
        FVector LaunchPosition;
        FVector BrakeFrom;
        const URanwarVehicleVisualProfile* Profile = nullptr;
        UStaticMeshComponent* Fork = nullptr;
        UStaticMeshComponent* FrontWheel = nullptr;
        UStaticMeshComponent* RearWheel = nullptr;
        FQuat FrontAtLaunch = FQuat::Identity;
        FQuat RearAtLaunch = FQuat::Identity;
        EPhase Phase = EPhase::Launch;
        double InitialYaw = 0.0;
        double LaunchTime = 0.0;
        double ImpactSpeed = 0.0;
        double ImpactTime = 0.0;
        double PeakImpactLean = 0.0;
        const double Deadline = FPlatformTime::Seconds() + 180.0;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarActivaGameplay, "AamchiMumbai.Ranwar.ActivaGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarActivaGameplay::RunTest(const FString&)
{
    FString UserDir;
    FParse::Value(FCommandLine::Get(), TEXT("UserDir="), UserDir);
    if (UserDir.IsEmpty() || FPaths::IsRelative(UserDir)
        || !FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()), UserDir)
        || UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress0"), 0)
        || UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress1"), 0))
    {
        AddError(TEXT("Run the Activa road check on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FDriveRanwarActiva(*this));
    return true;
}

#endif

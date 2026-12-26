#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "HAL/FileManager.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RanwarEnvironment.h"
#include "RanwarGame.h"
#include "RanwarVehicle.h"

namespace
{
    constexpr double ActivaShaftLockDegrees = 44.939558;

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
                    ActivaBrake(*Player, false);
                    SteeringSince = World->GetTimeSeconds();
                    Phase = EPhase::SteeringSweep;
                }
                break;
            case EPhase::SteeringSweep:
                if (CheckSteeringSweep(*Player, World->GetTimeSeconds()))
                {
                    Phase = EPhase::LockTurn;
                }
                break;
            case EPhase::LockTurn:
                ActivaDrive(*Player, static_cast<float>(FMath::Clamp(0.22 + 0.35 * (4.5 - Speed), 0.0, 0.7)), TurnSign);
                if (MeasureLockedTurn(Speed))
                {
                    ActivaDrive(*Player, 0.0f, 0.0f);
                    ActivaBrake(*Player, true);
                    Phase = EPhase::LockStop;
                }
                break;
            case EPhase::LockStop:
                if (Speed < 0.1 && Scooter->GetVelocity().Size2D() < 12.0)
                {
                    if (!Test.TestTrue(TEXT("The scooter stops and resets on the flat turning pad"),
                        Scooter->PlaceOnGround(Origin + FVector(600.0, 0.0, 0.0), FRotator::ZeroRotator)))
                    {
                        return Finish(Player);
                    }
                    ActivaBrake(*Player, false);
                    if (TurnSign > 0.0f)
                    {
                        TurnSign = -1.0f;
                        Turn = {};
                        Phase = EPhase::LockTurn;
                    }
                    else
                    {
                        InitialYaw = Scooter->GetActorRotation().Yaw;
                        Phase = EPhase::Turn;
                    }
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
                        ForkAngle > 5.0 && ForkAngle <= ActivaShaftLockDegrees + 0.2 && ForkPose.RotateVector(FVector::ForwardVector).Y > 0.06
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
        enum class EPhase : uint8 { Launch, Brake, SteeringSweep, LockTurn, LockStop, Turn, Reposition, ParkingBump, Impact, Slide };

        struct FTurnMeasurement
        {
            TArray<FVector2D> CirclePoints;
            FVector2D LastFront = FVector2D::ZeroVector;
            FVector LastRear = FVector::ZeroVector;
            FQuat LastFrontSpin = FQuat::Identity;
            FQuat LastRearSpin = FQuat::Identity;
            double LastYaw = 0.0;
            double SweptDegrees = 0.0;
            double FrontDistance = 0.0;
            double RearDistance = 0.0;
            double FrontRoll = 0.0;
            double RearRoll = 0.0;
        };

        bool CheckSteeringSweep(APlayerController& Player, double Time)
        {
            constexpr float Stops[] = {0.0f, 0.25f, 0.5f, 0.75f, 1.0f, 0.75f, 0.5f, 0.25f, 0.0f,
                -0.25f, -0.5f, -0.75f, -1.0f, -0.75f, -0.5f, -0.25f, 0.0f};
            const float Input = Stops[SteeringIndex];
            ActivaDrive(Player, 0.0f, Input);
            if (Time - SteeringSince < 0.25)
            {
                return false;
            }
            const FQuat Actual = Fork->GetRelativeRotation().Quaternion();
            const FQuat Expected(Profile->SteeringAxis, FMath::DegreesToRadians(ActivaShaftLockDegrees * Input));
            Test.TestTrue(FString::Printf(TEXT("Steering input %+.2f drives the visible fork about the canted axis"), Input),
                FMath::RadiansToDegrees(Actual.AngularDistance(Expected)) < 0.10);
            SteeringSince = Time;
            return ++SteeringIndex == UE_ARRAY_COUNT(Stops);
        }

        bool MeasureLockedTurn(double Speed)
        {
            const double Yaw = Scooter->GetActorRotation().Yaw;
            const FQuat ForkPose = Fork->GetRelativeRotation().Quaternion();
            const FQuat Expected(Profile->SteeringAxis, FMath::DegreesToRadians(ActivaShaftLockDegrees * TurnSign));
            const FVector LocalAxle = ForkPose.RotateVector(FVector::RightVector);
            const FVector LowestPoint = FVector::VectorPlaneProject(-FVector::UpVector, LocalAxle).GetSafeNormal()
                * Profile->FrontWheelRadius;
            const FVector LocalFront = Fork->GetRelativeTransform().TransformPosition(FrontWheel->GetRelativeLocation()) + LowestPoint;
            // Use the actual imported mount and steered tyre with the upright chassis as the road datum.
            const FVector2D Front(Scooter->GetActorTransform().TransformPosition(LocalFront));
            const FVector Rear = Scooter->GetActorTransform().TransformPosition(RearWheel->GetRelativeLocation());
            const FQuat FrontSpin = FrontWheel->GetRelativeRotation().Quaternion();
            const FQuat RearSpin = RearWheel->GetRelativeRotation().Quaternion();
            if (Turn.CirclePoints.IsEmpty())
            {
                if (Speed >= 3.5 && FMath::RadiansToDegrees(ForkPose.AngularDistance(Expected)) < 0.10)
                {
                    Turn.CirclePoints.Add(Front);
                    Turn.LastFront = Front;
                    Turn.LastRear = Rear;
                    Turn.LastFrontSpin = FrontSpin;
                    Turn.LastRearSpin = RearSpin;
                    Turn.LastYaw = Yaw;
                }
                return false;
            }

            Turn.SweptDegrees += TurnSign * FMath::FindDeltaAngleDegrees(Turn.LastYaw, Yaw);
            Turn.FrontDistance += FVector2D::Distance(Front, Turn.LastFront);
            Turn.RearDistance += FVector::Dist2D(Rear, Turn.LastRear);
            Turn.FrontRoll += Turn.LastFrontSpin.AngularDistance(FrontSpin) * Profile->FrontWheelRadius;
            Turn.RearRoll += Turn.LastRearSpin.AngularDistance(RearSpin) * Profile->RearWheelRadius;
            Turn.LastFront = Front;
            Turn.LastRear = Rear;
            Turn.LastFrontSpin = FrontSpin;
            Turn.LastRearSpin = RearSpin;
            Turn.LastYaw = Yaw;
            if (Turn.CirclePoints.Num() < 3 && Turn.SweptDegrees >= 120.0 * Turn.CirclePoints.Num())
            {
                Turn.CirclePoints.Add(Front);
            }
            if (Turn.SweptDegrees < 330.0)
            {
                return false;
            }

            const FVector2D A = Turn.CirclePoints[1] - Turn.CirclePoints[0];
            const FVector2D B = Turn.CirclePoints[2] - Turn.CirclePoints[0];
            const double TwiceTriangleArea = FMath::Abs(FVector2D::CrossProduct(A, B));
            const double CircleRadius = A.Size() * B.Size() * (B - A).Size() / (2.0 * TwiceTriangleArea);
            const double SweptRadius = Turn.FrontDistance / FMath::DegreesToRadians(Turn.SweptDegrees);
            const double WheelHeading = FMath::RadiansToDegrees(FMath::Atan2(-LocalAxle.X, LocalAxle.Y));
            const TCHAR* Side = TurnSign > 0.0f ? TEXT("Right") : TEXT("Left");
            Test.TestTrue(FString::Printf(TEXT("%s lock runs a sustained 1.96 m front-contact circle (fit %.4f m, arc %.4f m)"),
                Side, CircleRadius * 0.01, SweptRadius * 0.01),
                FMath::IsNearlyEqual(CircleRadius, 196.0, 0.8) && FMath::IsNearlyEqual(SweptRadius, 196.0, 0.8)
                    && Speed <= 6.12 && Scooter->GetCondition() == 100.0f);
            Test.TestTrue(FString::Printf(TEXT("%s lock independently rolls the correct front and rear distances"), Side),
                FMath::IsNearlyEqual(Turn.FrontRoll, Turn.FrontDistance, Turn.FrontDistance * 0.01)
                    && FMath::IsNearlyEqual(Turn.RearRoll, Turn.RearDistance, Turn.RearDistance * 0.01)
                    && FMath::IsNearlyEqual(WheelHeading, TurnSign * 41.513371, 0.10));
            Test.AddInfo(FString::Printf(TEXT("%s Activa lock measured %.4f m (fit) and %.4f m (arc) over %.1f degrees at %.2f km/h."),
                Side, CircleRadius * 0.01, SweptRadius * 0.01, Turn.SweptDegrees, Speed));
            return true;
        }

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
            const FVector SteeringGround = Profile->ForkPivot - Profile->SteeringAxis * (Profile->ForkPivot.Z / Profile->SteeringAxis.Z);
            Test.TestTrue(TEXT("The front axle aligns with the centerline and the steering axis gives Honda's 72 mm trail"),
                FMath::IsNearlyZero(SteeringGround.Y, 0.05) && FMath::IsNearlyZero(Profile->FrontWheelPivot.Y, 0.05)
                    && FMath::IsNearlyEqual(SteeringGround.X - Profile->FrontWheelPivot.X, 7.2, 0.05));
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
        FTurnMeasurement Turn;
        float TurnSign = 1.0f;
        int32 SteeringIndex = 0;
        double SteeringSince = 0.0;
        double InitialYaw = 0.0;
        double LaunchTime = 0.0;
        double ImpactSpeed = 0.0;
        double ImpactTime = 0.0;
        double PeakImpactLean = 0.0;
        const double Deadline = FPlatformTime::Seconds() + 180.0;
    };

    // This opt-in take uses a camera actor and real controls in the packaged
    // Development client. It leaves map placements and the driving model alone.
    class FRecordRanwarRide final : public IAutomationLatentCommand
    {
    public:
        FRecordRanwarRide(FAutomationTestBase& InTest, const FString& InVehicleName)
            : Test(InTest), VehicleName(InVehicleName) {}

        bool Update() override
        {
            UWorld* World = ActivaGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (FPlatformTime::Seconds() >= Deadline)
            {
                Test.AddError(TEXT("The packaged Ranwar vehicle take timed out."));
                return Finish(Player);
            }
            if (!Player || !Player->IsLocalController())
            {
                return false;
            }
            if (!Vehicle.IsValid())
            {
                ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Walker || Walker->GetCharacterMovement()->IsFalling())
                {
                    return false;
                }
                if (!Prepare(*World, *Player, *Walker))
                {
                    return false;
                }
            }

            const double Elapsed = World->GetTimeSeconds() - StartedAt;
            const FVector Position = Vehicle->GetActorLocation();
            const FVector Forward = Vehicle->GetActorForwardVector();
            const FVector Right = Vehicle->GetActorRightVector();
            const bool bSmall = Vehicle->GetVehicleName().ToString().Contains(TEXT("Activa"))
                || Vehicle->GetVehicleName().ToString().Contains(TEXT("Bullet"))
                || Vehicle->GetVehicleName().ToString().Contains(TEXT("RX100"));
            const double Scale = bSmall ? 1.0 : 1.45;
            const double Move = FMath::SmoothStep(2.1, 8.0, Elapsed);
            // Sweep around the outside of the vehicle into a trailing view.
            const double Angle = FMath::Lerp(0.59, 2.51, Move);
            const FVector Focus = Position + FVector(0.0, 0.0, bSmall ? 63.0 : 78.0);
            const FVector Desired = Focus + Scale * (Forward * (243.0 * FMath::Cos(Angle))
                + Right * (243.0 * FMath::Sin(Angle)) + FVector(0.0, 0.0, 72.0 + 26.0 * Move));
            FCollisionQueryParams CameraQuery(SCENE_QUERY_STAT(RanwarDevelopmentCamera), false);
            CameraQuery.AddIgnoredActor(Vehicle.Get());
            if (WalkerRef.IsValid())
            {
                CameraQuery.AddIgnoredActor(WalkerRef.Get());
            }
            FHitResult CameraHit;
            const FVector Eye = World->LineTraceSingleByChannel(CameraHit, Focus, Desired, ECC_Visibility, CameraQuery)
                ? CameraHit.ImpactPoint + (Focus - Desired).GetSafeNormal() * 15.0 : Desired;
            Camera->SetActorLocationAndRotation(Eye, (Focus - Eye).Rotation());

            if (Elapsed >= 3.0 && !bEntered)
            {
                ARanwarCharacter* Walker = WalkerRef.Get();
                if (Walker && Walker->GetCharacterMovement()->IsFalling() && Elapsed < 4.0)
                {
                    return false;
                }
                if (!Walker || !Vehicle->TryEnter(Walker) || Player->GetPawn() != Vehicle.Get())
                {
                    Test.AddError(TEXT("The local player could not take control of the selected curbside vehicle."));
                    return Finish(Player);
                }
                Player->SetViewTarget(Camera.Get());
                bEntered = true;
                UE_LOG(LogTemp, Display, TEXT("Ranwar development take entered '%s' at %.2f s."),
                    *Vehicle->GetVehicleName().ToString(), Elapsed);
            }
            if (bEntered)
            {
                const double Speed = Vehicle->GetSpeedKph();
                PeakSpeed = FMath::Max(PeakSpeed, Speed);
                const float Throttle = Elapsed < 12.0 && Speed < (bSmall ? 15.0 : 20.0) ? .72f : 0.0f;
                ActivaDrive(*Player, Throttle, .0f);
                if (Elapsed >= 12.0 && !bBrakePressed)
                {
                    ActivaBrake(*Player, true);
                    bBrakePressed = true;
                }
            }
            if (Elapsed < 15.0)
            {
                return false;
            }
            const double Travel = FVector::Dist2D(StartLocation, Position) / 100.0;
            Test.AddInfo(FString::Printf(TEXT("Ranwar development take drove %.1f m with a %.1f km/h peak."),
                Travel, PeakSpeed));
            Test.TestTrue(TEXT("Captured a continuous drive under ordinary player input"), Travel >= 7.0 && PeakSpeed >= 7.0);
            return Finish(Player);
        }

    private:
        bool Prepare(UWorld& World, APlayerController& Player, ARanwarCharacter& Walker)
        {
            double BestClearance = 0.0;
            ARanwarVehicle* Best = nullptr;
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                ARanwarVehicle* Candidate = *It;
                if (Candidate->HasDriver() || !Candidate->GetVehicleName().ToString().Contains(VehicleName))
                {
                    continue;
                }
                const FVector Point = Candidate->GetActorLocation() + FVector(0.0, 0.0, 65.0);
                FCollisionQueryParams RoadQuery(SCENE_QUERY_STAT(RanwarDevelopmentRoad), false);
                RoadQuery.AddIgnoredActor(Candidate);
                RoadQuery.AddIgnoredActor(&Walker);
                FHitResult ForwardHit;
                const bool bBlocked = World.LineTraceSingleByChannel(ForwardHit, Point,
                    Point + 2600.0 * Candidate->GetActorForwardVector(), ECC_Visibility, RoadQuery);
                const double Clearance = bBlocked ? ForwardHit.Distance : 2600.0;
                if (Clearance > BestClearance)
                {
                    Best = Candidate;
                    BestClearance = Clearance;
                }
            }
            if (!Best)
            {
                return false;
            }
            Camera = World.SpawnActor<ACameraActor>(Best->GetActorLocation(), FRotator::ZeroRotator);
            if (!Camera.IsValid())
            {
                return false;
            }
            Vehicle = Best;
            WalkerRef = &Walker;
            PlaceWalker(World, Walker, *Best);
            Camera->GetCameraComponent()->SetFieldOfView(53.0f);
            Camera->GetCameraComponent()->bConstrainAspectRatio = false;
            Player.SetViewTarget(Camera.Get());
            StartedAt = World.GetTimeSeconds();
            StartLocation = Best->GetActorLocation();
            UE_LOG(LogTemp, Display, TEXT("Ranwar development take selected '%s' at %s."),
                *Best->GetVehicleName().ToString(), *StartLocation.ToCompactString());
            return true;
        }

        static void PlaceWalker(UWorld& World, ARanwarCharacter& Walker, ARanwarVehicle& Target)
        {
            const FVector Center = Target.GetActorLocation();
            const FVector Right = Target.GetActorRightVector();
            const FVector High = FVector(0.0, 0.0, 140.0);
            FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarDevelopmentEntry), false);
            Query.AddIgnoredActor(&Target);
            Query.AddIgnoredActor(&Walker);
            for (const double Side : { 1.0, -1.0 })
            {
                FVector Stand = Center + Right * (Side * 110.0);
                FHitResult Surface;
                if (World.LineTraceSingleByChannel(Surface, Stand + High, Stand - High, ECC_Visibility, Query))
                {
                    Stand.Z = Surface.ImpactPoint.Z + Walker.GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0;
                }
                else
                {
                    Stand.Z += 36.0;
                }
                if (Side < 0.0 || !World.LineTraceTestByChannel(Stand, Center, ECC_Visibility, Query))
                {
                    Walker.SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
                    Walker.SetActorRotation((Center - Stand).GetSafeNormal2D().Rotation());
                    return;
                }
            }
        }

        bool Finish(APlayerController* Player)
        {
            if (Player && Vehicle.IsValid() && Player->GetPawn() == Vehicle.Get())
            {
                ActivaDrive(*Player, 0.0f, 0.0f);
                ActivaBrake(*Player, false);
                Vehicle->ExitDriver();
            }
            if (Player && Player->GetPawn())
            {
                Player->SetViewTarget(Player->GetPawn());
            }
            if (Camera.IsValid())
            {
                Camera->Destroy();
            }
            return true;
        }

        FAutomationTestBase& Test;
        FString VehicleName;
        TWeakObjectPtr<ARanwarVehicle> Vehicle;
        TWeakObjectPtr<ARanwarCharacter> WalkerRef;
        TWeakObjectPtr<ACameraActor> Camera;
        FVector StartLocation = FVector::ZeroVector;
        double StartedAt = 0.0;
        double PeakSpeed = 0.0;
        bool bEntered = false;
        bool bBrakePressed = false;
        const double Deadline = FPlatformTime::Seconds() + 240.0;
    };

    bool HasIsolatedRanwarProfile()
    {
        FString UserDir;
        FParse::Value(FCommandLine::Get(), TEXT("UserDir="), UserDir);
        return !UserDir.IsEmpty() && !FPaths::IsRelative(UserDir)
            && FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()), UserDir)
            && !UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress0"), 0)
            && !UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress1"), 0);
    }

    class FCheckVehicleBrakeLamps final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckVehicleBrakeLamps(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = ActivaGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (FPlatformTime::Seconds() > Deadline)
            {
                Test.AddError(FString::Printf(TEXT("The rear lamp test timed out on %s."), Models[Model]));
                return Finish(Player);
            }
            if (!Player || !Player->IsLocalController() || World->GetTimeSeconds() < SampleAfter)
            {
                return false;
            }
            if (!Clock.IsValid())
            {
                for (TActorIterator<ARanwarEnvironment> It(World); It; ++It)
                {
                    Clock = *It;
                    OriginalTime = It->GetTimeMinutes();
                    Clock->SetTimeMinutes(720.0);
                    break;
                }
                return false;
            }

            if (Phase == EPhase::Mount)
            {
                ARanwarCharacter* Character = Cast<ARanwarCharacter>(Player->GetPawn());
                if (!Character || Character->GetCharacterMovement()->IsFalling())
                {
                    return false;
                }
                if (!Walker.IsValid())
                {
                    Walker = Character;
                    WalkerStart = Character->GetActorTransform();
                }
                if (!Mount(*World, *Character) || Player->GetPawn() != Vehicle.Get())
                {
                    Test.AddError(FString::Printf(TEXT("The player could not mount a parked %s."), Models[Model]));
                    return Finish(Player);
                }
                const UStaticMeshComponent& Body = *Vehicle->GetVehicleMesh();
                DayMaterials.Reset(Body.GetNumMaterials());
                for (int32 Slot = 0; Slot < Body.GetNumMaterials(); ++Slot)
                {
                    DayMaterials.Add(Body.GetMaterial(Slot));
                }
                ActivaBrake(*Player, true);
                Phase = EPhase::Brake;
            }
            else if (Phase == EPhase::Brake)
            {
                const UStaticMeshComponent& Body = *Vehicle->GetVehicleMesh();
                BrakeSlot = INDEX_NONE;
                for (int32 Slot = 0; Slot < DayMaterials.Num(); ++Slot)
                {
                    if (Body.GetMaterial(Slot) != DayMaterials[Slot].Get())
                    {
                        const FString Name = Body.GetMaterialSlotNames()[Slot].ToString();
                        Test.TestTrue(FString::Printf(TEXT("%s changes only its red rear lens (%s)"), Models[Model], *Name),
                            Name.Contains(TEXT("Lens")) && (Name.Contains(TEXT("Tail")) || Name.Contains(TEXT("Rear"))));
                        Test.TestTrue(TEXT("There is one changed rear lens material slot"), BrakeSlot == INDEX_NONE);
                        BrakeSlot = Slot;
                    }
                }
                DayBrakeLevel = ReadGlow(Body, BrakeSlot);
                Test.TestTrue(FString::Printf(TEXT("%s has an emissive lens on Space brake in full daylight"), Models[Model]),
                    BrakeSlot != INDEX_NONE && DayBrakeLevel >= 2.0f);
                ActivaBrake(*Player, false);
                Phase = EPhase::Released;
            }
            else if (Phase == EPhase::Released)
            {
                const UStaticMeshComponent& Body = *Vehicle->GetVehicleMesh();
                Test.TestTrue(FString::Printf(TEXT("%s restores the passive daytime lens on release"), Models[Model]),
                    BrakeSlot != INDEX_NONE && Body.GetMaterial(BrakeSlot) == DayMaterials[BrakeSlot].Get());
                Clock->SetTimeMinutes(0.0);
                Phase = EPhase::Night;
            }
            else
            {
                const float TailLevel = ReadGlow(*Vehicle->GetVehicleMesh(), BrakeSlot);
                Test.TestTrue(FString::Printf(TEXT("%s has a separate dim powered tail light at night"), Models[Model]),
                    TailLevel > 0.1f && TailLevel < DayBrakeLevel * 0.25f);
                Vehicle->ExitDriver();
                const UStaticMeshComponent& Body = *Vehicle->GetVehicleMesh();
                Test.TestTrue(FString::Printf(TEXT("%s stops emitting when the driver dismounts"), Models[Model]),
                    ReadGlow(Body, BrakeSlot) == 0.0f);
                Vehicle.Reset();
                if (Model == UE_ARRAY_COUNT(Models) - 1)
                {
                    return Finish(Player);
                }
                Clock->SetTimeMinutes(720.0);
                ++Model;
                Phase = EPhase::Mount;
            }
            SampleAfter = World->GetTimeSeconds() + 0.35;
            return false;
        }

    private:
        enum class EPhase { Mount, Brake, Released, Night };
        static constexpr const TCHAR* Models[] = { TEXT("Activa"), TEXT("Padmini") };

        static float ReadGlow(const UStaticMeshComponent& Body, int32 Slot)
        {
            float Glow = 0.0f;
            if (const UMaterialInstanceDynamic* Lens = Slot == INDEX_NONE ? nullptr
                : Cast<UMaterialInstanceDynamic>(Body.GetMaterial(Slot)))
            {
                Lens->GetScalarParameterValue(FMaterialParameterInfo(TEXT("WagonRRearLampLevel")), Glow);
            }
            return Glow;
        }

        bool Mount(UWorld& World, ARanwarCharacter& Character)
        {
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                ARanwarVehicle& Candidate = **It;
                const UStaticMesh* Mesh = Candidate.GetVehicleMesh()->GetStaticMesh();
                const UBoxComponent* Chassis = Candidate.FindComponentByClass<UBoxComponent>();
                if (!Mesh || !Chassis || !Mesh->GetPathName().Contains(Models[Model]) || Candidate.HasDriver())
                {
                    continue;
                }
                FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarBrakeTestMount), false, &Candidate);
                Query.AddIgnoredActor(&Character);
                const UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
                const double Side = Chassis->GetScaledBoxExtent().Y + Capsule->GetScaledCapsuleRadius() + 22.0;
                for (const double Sign : {-1.0, 1.0})
                {
                    for (const double Along : {0.0, -45.0, 45.0})
                    {
                        const FVector Position = Candidate.GetActorLocation() + Candidate.GetActorRightVector() * Side * Sign
                            + Candidate.GetActorForwardVector() * Along;
                        FHitResult Ground;
                        if (!World.LineTraceSingleByObjectType(Ground, Position + FVector(0.0, 0.0, 100.0),
                            Position - FVector(0.0, 0.0, 230.0), FCollisionObjectQueryParams(ECC_WorldStatic), Query)
                            || Ground.ImpactNormal.Z < 0.7)
                        {
                            continue;
                        }
                        Character.SetActorLocation(Ground.ImpactPoint + FVector(0.0, 0.0,
                            Capsule->GetScaledCapsuleHalfHeight() + 4.0), false, nullptr, ETeleportType::TeleportPhysics);
                        if (Candidate.TryEnter(&Character))
                        {
                            Vehicle = &Candidate;
                            return true;
                        }
                    }
                }
            }
            return false;
        }

        bool Finish(APlayerController* Player)
        {
            if (Player && Vehicle.IsValid() && Player->GetPawn() == Vehicle.Get())
            {
                ActivaBrake(*Player, false);
                Vehicle->ExitDriver();
            }
            if (Walker.IsValid())
            {
                Walker->SetActorTransform(WalkerStart, false, nullptr, ETeleportType::TeleportPhysics);
            }
            if (Clock.IsValid())
            {
                Clock->SetTimeMinutes(OriginalTime);
            }
            return true;
        }

        FAutomationTestBase& Test;
        TWeakObjectPtr<ARanwarEnvironment> Clock;
        TWeakObjectPtr<ARanwarCharacter> Walker;
        TWeakObjectPtr<ARanwarVehicle> Vehicle;
        TArray<TWeakObjectPtr<UMaterialInterface>> DayMaterials;
        FTransform WalkerStart;
        double OriginalTime = 0.0;
        double SampleAfter = 0.0;
        int32 Model = 0;
        int32 BrakeSlot = INDEX_NONE;
        float DayBrakeLevel = 0.0f;
        EPhase Phase = EPhase::Mount;
        const double Deadline = FPlatformTime::Seconds() + 80.0;
    };

    struct FActivaReviewView
    {
        FString Name;
        FVector Eye;
        FVector Aim;
        float Fov;
    };

    const FActivaReviewView ActivaReviewViews[] = {
        {TEXT("01-right-profile"), {0.0, 560.0, 66.0}, {0.0, 0.0, 66.0}, 27.0f},
        {TEXT("02-right-neck-detail"), {35.0, 375.0, 90.0}, {35.0, 0.0, 90.0}, 17.0f},
        {TEXT("03-rider-three-quarter"), {-255.2, 104.0, 83.4}, {18.7, -18.0, 72.9}, 36.3f},
        {TEXT("04-cockpit-centred"), {-44.0, 0.0, 151.5}, {28.0, 0.0, 100.0}, 62.0f},
        {TEXT("05-front-three-quarter"), {216.0, -177.0, 118.0}, {7.0, 0.0, 65.0}, 51.0f},
        {TEXT("06-cockpit-top-down"), {29.0, 0.0, 244.0}, {30.0, 0.0, 100.0}, 41.0f},
    };

    class FCaptureActivaReview final : public IAutomationLatentCommand
    {
    public:
        FCaptureActivaReview(FAutomationTestBase& InTest, bool bCockpitOrbit)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + (bCockpitOrbit ? 180.0 : 110.0))
        {
            if (!bCockpitOrbit)
            {
                Views.Append(ActivaReviewViews, UE_ARRAY_COUNT(ActivaReviewViews));
                return;
            }

            // Use the same scale and elevation throughout the orbit. Zero degrees
            // faces the headlamp and angles advance toward the scooter's right.
            const FVector Aim(22.0, 0.0, 105.0);
            constexpr double Radius = 145.0;
            constexpr double Rise = 98.0;
            for (int32 Azimuth = 0; Azimuth < 360; Azimuth += 30)
            {
                const double Angle = FMath::DegreesToRadians(static_cast<double>(Azimuth));
                const FVector Offset(Radius * FMath::Cos(Angle), Radius * FMath::Sin(Angle), Rise);
                Views.Add({FString::Printf(TEXT("orbit-%03d"), Azimuth), Aim + Offset, Aim, 34.0f});
            }
            Views.Add(ActivaReviewViews[UE_ARRAY_COUNT(ActivaReviewViews) - 1]);
        }

        bool Update() override
        {
            UWorld* World = ActivaGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            const double Now = FPlatformTime::Seconds();
            if (Now >= Deadline)
            {
                Test.AddError(TEXT("Timed out preparing or rendering the Activa review."));
                return Finish(Player);
            }
            if (!Player || !Player->GetPawn())
            {
                return false;
            }
            if (!Camera.IsValid())
            {
                return Prepare(*World, *Player) ? false : Finish(Player);
            }
            if (Now < ReadyAt)
            {
                return false;
            }
            if (!Screenshot.IsEmpty())
            {
                if (FScreenshotRequest::IsScreenshotRequested())
                {
                    return false;
                }
                if (!Test.TestTrue(FString::Printf(TEXT("Captured %s"), *Views[Shot].Name),
                    IFileManager::Get().FileSize(*Screenshot) > 0))
                {
                    return Finish(Player);
                }
                Screenshot.Reset();
                if (++Shot == Views.Num())
                {
                    return Finish(Player);
                }
                SetView(Now);
                return false;
            }
            Screenshot = FPaths::Combine(FPaths::ScreenShotDir(), Views[Shot].Name + TEXT(".png"));
            if (FPaths::FileExists(Screenshot))
            {
                Test.AddError(FString::Printf(TEXT("Use a fresh screenshot directory. Existing file: %s"), *Screenshot));
                return Finish(Player);
            }
            FScreenshotRequest::RequestScreenshot(Screenshot, false, false);
            return false;
        }

    private:
        bool Prepare(UWorld& World, APlayerController& Player)
        {
            const URanwarVehicleVisualProfile* Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/Activa6GProfile.Activa6GProfile"));
            if (!Test.TestNotNull(TEXT("The cooked Activa profile is available"), Profile))
            {
                return false;
            }
            const FVector StPeters(48810.0, 5360.0, 0.0);
            double Closest = TNumericLimits<double>::Max();
            ARanwarVehicle* Scooter = nullptr;
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                if (!It->GetVehicleMesh() || It->GetVehicleMesh()->GetStaticMesh() != Profile->Body || It->HasDriver())
                {
                    continue;
                }
                const double Distance = FVector::DistSquared2D(It->GetActorLocation(), StPeters);
                if (Distance < Closest)
                {
                    Closest = Distance;
                    Scooter = *It;
                }
            }
            if (!Test.TestNotNull(TEXT("Ranwar has a placed Activa with the cooked body"), Scooter))
            {
                return false;
            }
            OriginalPose = Scooter->GetActorTransform();
            Vehicle = Scooter;
            if (!MoveForPhotos(World, *Scooter, *Player.GetPawn()))
            {
                Test.AddError(TEXT("The parked Activa had no nearby ground position with clear review cameras."));
                return false;
            }
            Camera = World.SpawnActor<ACameraActor>(Scooter->GetActorLocation(), FRotator::ZeroRotator);
            if (!Test.TestTrue(TEXT("Spawned the Activa review camera"), Camera.IsValid()))
            {
                return false;
            }
            Frame = Scooter->GetVehicleMesh()->GetComponentTransform();
            Camera->GetCameraComponent()->bConstrainAspectRatio = false;
            Player.SetViewTarget(Camera.Get());
            UE_LOG(LogTemp, Display, TEXT("Activa review uses %s at %s"),
                *Profile->GetPathName(), *Frame.GetLocation().ToCompactString());
            SetView(FPlatformTime::Seconds() + 2.0);
            return true;
        }

        bool MoveForPhotos(UWorld& World, ARanwarVehicle& Scooter, APawn& Walker) const
        {
            FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarActivaReview), false);
            Query.AddIgnoredActor(&Scooter);
            Query.AddIgnoredActor(&Walker);
            const FVector Origin = OriginalPose.GetLocation();
            const FVector Forward = OriginalPose.GetUnitAxis(EAxis::X);
            const FVector Right = OriginalPose.GetUnitAxis(EAxis::Y);
            const FRotator Heading = OriginalPose.Rotator();
            // Reposition this live scooter within the street for clear views from both sides.
            for (const double Across : { 425.0, -425.0, 575.0, -575.0, 275.0, -275.0, 0.0 })
            {
                for (const double Along : { 0.0, 250.0, -250.0 })
                {
                    const FVector Point = Origin + Across * Right + Along * Forward;
                    FHitResult Ground;
                    if (!World.LineTraceSingleByChannel(Ground, Point + FVector(0.0, 0.0, 20.0),
                        Point - FVector(0.0, 0.0, 200.0), ECC_Visibility, Query) || Ground.ImpactNormal.Z < 0.9)
                    {
                        continue;
                    }
                    const FTransform Trial(Heading, Ground.ImpactPoint);
                    bool bClear = true;
                    for (const FActivaReviewView& View : Views)
                    {
                        if (World.LineTraceTestByChannel(Trial.TransformPosition(View.Aim),
                            Trial.TransformPosition(View.Eye), ECC_Visibility, Query))
                        {
                            bClear = false;
                            break;
                        }
                    }
                    if (bClear && Scooter.PlaceOnGround(Ground.ImpactPoint, Heading))
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        void SetView(double Now)
        {
            const FActivaReviewView& View = Views[Shot];
            const FVector Eye = Frame.TransformPosition(View.Eye);
            const FVector Aim = Frame.TransformPosition(View.Aim);
            Camera->SetActorLocationAndRotation(Eye, (Aim - Eye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(View.Fov);
            ReadyAt = Now + 1.25;
        }

        bool Finish(APlayerController* Player)
        {
            if (Vehicle.IsValid())
            {
                Vehicle->SetActorTransform(OriginalPose, false, nullptr, ETeleportType::TeleportPhysics);
            }
            if (Player && Player->GetPawn())
            {
                Player->SetViewTarget(Player->GetPawn());
            }
            if (Camera.IsValid())
            {
                Camera->Destroy();
            }
            return true;
        }

        FAutomationTestBase& Test;
        TArray<FActivaReviewView> Views;
        TWeakObjectPtr<ARanwarVehicle> Vehicle;
        TWeakObjectPtr<ACameraActor> Camera;
        FTransform OriginalPose;
        FTransform Frame;
        FString Screenshot;
        int32 Shot = 0;
        double ReadyAt = 0.0;
        const double Deadline;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarActivaGameplay, "AamchiMumbai.Ranwar.ActivaGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarActivaGameplay::RunTest(const FString&)
{
    if (!HasIsolatedRanwarProfile())
    {
        AddError(TEXT("Run the Activa road check on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FDriveRanwarActiva(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarDevelopmentRide, "AamchiMumbai.Ranwar.DevelopmentRide",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarDevelopmentRide::RunTest(const FString&)
{
    FString Model;
    if (!HasIsolatedRanwarProfile() || !FParse::Value(FCommandLine::Get(), TEXT("RanwarTakeVehicle="), Model)
        || Model.IsEmpty())
    {
        AddError(TEXT("Run the packaged take with an isolated -UserDir and -RanwarTakeVehicle."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FRecordRanwarRide(*this, Model));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVehicleBrakeLamps, "AamchiMumbai.Ranwar.VehicleBrakeLamps",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarVehicleBrakeLamps::RunTest(const FString&)
{
    if (!HasIsolatedRanwarProfile())
    {
        AddError(TEXT("Run the rear lamp check on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckVehicleBrakeLamps(*this));
    return true;
}


IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarActivaReviewPhotos, "AamchiMumbai.Ranwar.ActivaReviewPhotos",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarActivaReviewPhotos::RunTest(const FString&)
{
    if (!HasIsolatedRanwarProfile() || !FApp::CanEverRender() || !FApp::IsUnattended()
        || !FParse::Param(FCommandLine::Get(), TEXT("RanwarV1Smoke")))
    {
        AddError(TEXT("Use a rendered -unattended -RanwarV1Smoke launch with a fresh absolute -UserDir."));
        return false;
    }
    const bool bCockpitOrbit = FParse::Param(FCommandLine::Get(), TEXT("RanwarActivaCockpitOrbit"));
    ADD_LATENT_AUTOMATION_COMMAND(FCaptureActivaReview(*this, bCockpitOrbit));
    return true;
}

#endif

#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Misc/AutomationTest.h"
#include "RanwarGame.h"
#include "RanwarVehicle.h"

namespace
{
    class FWalkThroughK7 final : public IAutomationLatentCommand
    {
    public:
        explicit FWalkThroughK7(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 60.0)
        {
        }

        bool Update() override
        {
            if (FPlatformTime::Seconds() >= Deadline)
            {
                Test.AddError(FString::Printf(TEXT("K7 boarding timed out during %s."), StepName));
                RestorePlayer();
                return true;
            }

            if (!Coach.IsValid())
            {
                return Initialize();
            }
            ARanwarVehicle& Bus = *Coach.Get();
            ARanwarCharacter& Player = *Walker.Get();
            const FTransform Body = Bus.GetVehicleMesh()->GetComponentTransform();

            switch (Step)
            {
            case EStep::OpenFront:
                if (Bus.IsK7DoorOpen(0))
                {
                    Test.TestFalse(TEXT("Fully open front entry admits the player"), DoorBlocksPlayer(Bus, 0));
                    Step = EStep::Board;
                    StepName = TEXT("climbing the front steps");
                }
                return false;

            case EStep::Board:
                if (MoveTo(Player, Body, FVector(FrontX, AisleY, 0)))
                {
                    Test.TestTrue(TEXT("Front steps lead to the cabin floor"), BodyFootHeight(Player, Body) > 50.0);
                    if (!Test.TestTrue(TEXT("The front door can close from the cabin"),
                        Bus.FindK7Door(Player) == 0 && Bus.TryToggleK7Door(Player)))
                    {
                        RestorePlayer();
                        return true;
                    }
                    Step = EStep::CloseFront;
                    StepName = TEXT("closing the front door");
                }
                return false;

            case EStep::CloseFront:
                if (DoorBlocksPlayer(Bus, 0))
                {
                    Step = EStep::RearAisle;
                    StepName = TEXT("walking the aisle");
                }
                return false;

            case EStep::RearAisle:
                if (MoveTo(Player, Body, FVector(RearAisleX, AisleY, 0)))
                {
                    Test.TestTrue(TEXT("The cabin floor supports the player at the rear of the aisle"),
                        BodyFootHeight(Player, Body) > 50.0);
                    Test.AddInfo(FString::Printf(TEXT("Player walked %.2f m along the K7 cabin aisle."),
                        (FrontX - RearAisleX) / 100.0));
                    Step = EStep::CentreApproach;
                    StepName = TEXT("returning to the centre exit");
                }
                return false;

            case EStep::CentreApproach:
                if (MoveTo(Player, Body, FVector(CentreX, AisleY, 0)))
                {
                    Test.TestTrue(TEXT("The player stayed on the K7 cabin floor through the aisle"),
                        BodyFootHeight(Player, Body) > 50.0);
                    if (!Test.TestTrue(TEXT("The centre door opens from inside the bus"),
                        Bus.FindK7Door(Player) == 1 && Bus.TryToggleK7Door(Player)))
                    {
                        RestorePlayer();
                        return true;
                    }
                    Step = EStep::OpenCentre;
                    StepName = TEXT("opening the centre exit");
                }
                return false;

            case EStep::OpenCentre:
                if (Bus.IsK7DoorOpen(1))
                {
                    Test.TestFalse(TEXT("Fully open centre exit admits the player"), DoorBlocksPlayer(Bus, 1));
                    Step = EStep::Exit;
                    StepName = TEXT("descending the centre steps");
                }
                return false;

            case EStep::Exit:
                if (MoveTo(Player, Body, FVector(CentreX, OutsideY, 0)))
                {
                    Test.TestTrue(TEXT("Centre steps return the player to street level"), BodyFootHeight(Player, Body) < 40.0);
                    if (!Test.TestTrue(TEXT("The centre door can close from the street"),
                        Bus.FindK7Door(Player) == 1 && Bus.TryToggleK7Door(Player)))
                    {
                        RestorePlayer();
                        return true;
                    }
                    Step = EStep::CloseCentre;
                    StepName = TEXT("closing the centre exit");
                }
                return false;

            case EStep::CloseCentre:
                if (DoorBlocksPlayer(Bus, 1))
                {
                    Test.TestFalse(TEXT("Front door remains closed while the centre door operates"), Bus.IsK7DoorOpen(0));
                    RestorePlayer();
                    return true;
                }
                return false;
            }
            return true;
        }

    private:
        enum class EStep { OpenFront, Board, CloseFront, RearAisle, CentreApproach, OpenCentre, Exit, CloseCentre };
        static constexpr double AisleY = -4.0;
        static constexpr double OutsideY = -177.0;
        static constexpr double RearAisleX = -320.0;
        FAutomationTestBase& Test;
        TWeakObjectPtr<ARanwarVehicle> Coach;
        TWeakObjectPtr<ARanwarCharacter> Walker;
        FTransform SavedTransform;
        double Deadline;
        double FrontX = 0.0;
        double CentreX = 0.0;
        EStep Step = EStep::OpenFront;
        const TCHAR* StepName = TEXT("finding the placed Hill Road K7");

        bool Initialize()
        {
            for (const FWorldContext& Context : GEngine->GetWorldContexts())
            {
                UWorld* World = Context.World();
                APlayerController* Controller = World && World->IsGameWorld() ? World->GetFirstPlayerController() : nullptr;
                ARanwarCharacter* Player = Controller ? Cast<ARanwarCharacter>(Controller->GetPawn()) : nullptr;
                if (Player && World->GetMapName().EndsWith(TEXT("RanwarV1")))
                {
                    return SetUp(*World, *Player);
                }
            }
            return false;
        }

        bool SetUp(UWorld& World, ARanwarCharacter& Player)
        {
            const FVector HillRoadBay(43140.0, -90.0, 0.0);
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                if (It->HasWalkableK7Cabin() && FVector::Dist2D(It->GetActorLocation(), HillRoadBay) < 500.0)
                {
                    Coach = *It;
                    break;
                }
            }
            if (!Coach.IsValid())
            {
                return false;
            }
            ARanwarVehicle& Bus = *Coach.Get();
            const FTransform Body = Bus.GetVehicleMesh()->GetComponentTransform();
            FrontX = Body.InverseTransformPosition(Bus.GetK7DoorWorldPoint(0)).X;
            CentreX = Body.InverseTransformPosition(Bus.GetK7DoorWorldPoint(1)).X;
            const FVector Landing = Body.TransformPosition(FVector(FrontX, OutsideY, 0));
            FHitResult Floor;
            FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarK7Landing), false, &Player);
            Query.AddIgnoredActor(&Bus);
            if (!Test.TestTrue(TEXT("The Hill Road K7 entry has a walkable landing"),
                World.LineTraceSingleByChannel(Floor, Landing + FVector(0, 0, 75),
                    Landing - FVector(0, 0, 75), ECC_Pawn, Query) && Floor.ImpactNormal.Z >= 0.55))
            {
                return true;
            }
            Walker = &Player;
            SavedTransform = Player.GetActorTransform();
            Player.GetCharacterMovement()->StopMovementImmediately();
            Player.SetActorLocation(Floor.ImpactPoint + FVector(0, 0, Player.GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0),
                false, nullptr, ETeleportType::TeleportPhysics);
            Test.TestTrue(TEXT("The closed front door blocks the entrance"), DoorBlocksPlayer(Bus, 0));
            Test.TestTrue(TEXT("The closed centre door blocks the exit"), DoorBlocksPlayer(Bus, 1));
            if (Test.TestTrue(TEXT("A player at the front entry can open the front door"),
                Bus.FindK7Door(Player) == 0 && Bus.TryToggleK7Door(Player)))
            {
                StepName = TEXT("opening the front entry");
                return false;
            }
            RestorePlayer();
            return true;
        }

        bool DoorBlocksPlayer(const ARanwarVehicle& Bus, int32 Door) const
        {
            const FTransform Body = Bus.GetVehicleMesh()->GetComponentTransform();
            const double X = Door == 0 ? FrontX : CentreX;
            FHitResult Hit;
            const FVector Outside = Body.TransformPosition(FVector(X, -172.0, 128.0));
            const FVector Inside = Body.TransformPosition(FVector(X, -83.0, 128.0));
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarK7Door), false, Walker.Get());
            return Bus.GetWorld()->SweepSingleByChannel(Hit, Outside, Inside, FQuat::Identity,
                ECC_Pawn, FCollisionShape::MakeSphere(6.0f), Query)
                && Hit.GetActor() == &Bus;
        }

        static bool MoveTo(ARanwarCharacter& Player, const FTransform& Body, const FVector& Local)
        {
            const FVector Goal = Body.TransformPosition(Local);
            const FVector Delta = Goal - Player.GetActorLocation();
            if (Delta.SizeSquared2D() <= FMath::Square(9.0))
            {
                if (!Player.GetCharacterMovement()->IsMovingOnGround())
                {
                    return false;
                }
                Player.GetCharacterMovement()->StopMovementImmediately();
                return true;
            }
            Player.AddMovementInput(Delta.GetSafeNormal2D(), FMath::Clamp(Delta.Size2D() / 80.0, 0.25, 0.70));
            return false;
        }

        static double BodyFootHeight(const ARanwarCharacter& Player, const FTransform& Body)
        {
            return Body.InverseTransformPosition(Player.GetActorLocation()
                - FVector(0, 0, Player.GetCapsuleComponent()->GetScaledCapsuleHalfHeight())).Z;
        }

        void RestorePlayer()
        {
            if (ARanwarCharacter* Player = Walker.Get())
            {
                Player->GetCharacterMovement()->StopMovementImmediately();
                Player->SetActorTransform(SavedTransform, false, nullptr, ETeleportType::TeleportPhysics);
            }
        }
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarK7BoardingTest, "AamchiMumbai.Ranwar.K7Boarding",
    EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::ProductFilter)

bool FRanwarK7BoardingTest::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FWalkThroughK7(*this));
    return true;
}

#endif

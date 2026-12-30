#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/AutomationTest.h"
#include "RanwarGame.h"
#include "RanwarVestibuleDoor.h"

namespace
{
    class FWalkRanwarVestibules final : public IAutomationLatentCommand
    {
    public:
        explicit FWalkRanwarVestibules(FAutomationTestBase& InTest)
            : Test(InTest), WorldDeadline(FPlatformTime::Seconds() + 120.0) {}

        bool Update() override
        {
            if (!World.IsValid())
            {
                for (const FWorldContext& Context : GEngine->GetWorldContexts())
                {
                    UWorld* Candidate = Context.World();
                    if (Candidate && Candidate->HasBegunPlay()
                        && Candidate->GetOutermost()->GetFName() == FName(TEXT("/Game/Ranwar/RanwarV1")))
                    {
                        World = Candidate;
                        break;
                    }
                }
            }
            UWorld* CurrentWorld = World.Get();
            APlayerController* Player = CurrentWorld ? CurrentWorld->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!Walker)
            {
                if (FPlatformTime::Seconds() < WorldDeadline) { return false; }
                Test.AddError(TEXT("Ranwar did not start with the walking player."));
                return true;
            }
            if (!bReady)
            {
                OriginalPose = Walker->GetActorTransform();
                OriginalLook = Player->GetControlRotation();
                TSet<FString> Ids;
                for (TActorIterator<ARanwarVestibuleDoor> Door(CurrentWorld); Door; ++Door)
                {
                    Doors.Add(*Door);
                    Ids.Add(Door->GetDoorIdentifier());
                }
                if (!Test.TestEqual(TEXT("Authored interactive Ranwar entrances"), Doors.Num(), 16)
                    || !Test.TestEqual(TEXT("Unique interactive door identifiers"), Ids.Num(), 16)
                    || !Test.TestTrue(TEXT("The Chapel porch gate is present"), Ids.Contains(TEXT("chapel_access_cross_gate")))
                    || !Test.TestTrue(TEXT("The Chapel snack-counter door is present"), Ids.Contains(TEXT("chapel_access_chana_door")))
                    || !Test.TestTrue(TEXT("The Tony Stores shutter is present"), Ids.Contains(TEXT("chapel_access_tony_side_door")))
                    || !Test.TestFalse(TEXT("The Chapel grilled window has no door actor"), Ids.Contains(TEXT("ranwar_entry_913464144"))))
                {
                    return true;
                }
                Doors.Sort([](const TWeakObjectPtr<ARanwarVestibuleDoor>& A,
                    const TWeakObjectPtr<ARanwarVestibuleDoor>& B)
                {
                    return A->GetDoorIdentifier() < B->GetDoorIdentifier();
                });
                bReady = true;
            }
            if (Index == Doors.Num())
            {
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Walker->SetActorTransform(OriginalPose, false, nullptr, ETeleportType::TeleportPhysics);
                Player->SetControlRotation(OriginalLook);
                Test.AddInfo(FString::Printf(TEXT("VESTIBULE_WALK_SUMMARY tested=%d passed=%d"), Doors.Num(), Passed));
                return true;
            }

            ARanwarVestibuleDoor& Door = *Doors[Index];
            const bool bChapelEntrance = Door.GetDoorIdentifier().StartsWith(TEXT("chapel_access_"));
            const bool bTonyShutter = Door.GetDoorIdentifier() == TEXT("chapel_access_tony_side_door");
            // The shopkeeper passes the short counter return on the rear side of the shutter.
            const FVector Point = Door.GetInteractionPoint() + Door.GetActorForwardVector() * (bTonyShutter ? 12.0 : 0.0);
            const FVector Inward = Door.GetInwardDirection();
            const double Depth = FVector::DotProduct(Walker->GetActorLocation() - Point, Inward);
            const double Now = CurrentWorld->GetTimeSeconds();
            if (Stage != EStage::Place && Now > Deadline)
            {
                Fail(Door, FString::Printf(TEXT("timed out in stage %d (door depth %.0f cm, prompt '%s')"),
                    static_cast<int32>(Stage), Depth, *Walker->GetInteractionPrompt().ToString()));
                return false;
            }
            switch (Stage)
            {
            case EStage::Place:
            {
                if (!Door.IsFullyClosed() || !ThresholdHitsDoor(*CurrentWorld, *Walker, Door))
                {
                    Fail(Door, TEXT("did not start closed with blocking collision"));
                    break;
                }
                const FVector Outside = Point - Inward * 105.0;
                const FRotator Aim = Inward.Rotation();
                FHitResult Floor;
                const FCollisionQueryParams FloorQuery(SCENE_QUERY_STAT(RanwarVestibuleFooting), false, Walker);
                if (!CurrentWorld->LineTraceSingleByChannel(Floor, Outside + FVector(0, 0, 90),
                        Outside - FVector(0, 0, 190), ECC_Pawn, FloorQuery) || Floor.ImpactNormal.Z < 0.55)
                {
                    Fail(Door, TEXT("no walkable footing at the exterior approach"));
                    break;
                }
                const double Capsule = Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Walker->SetActorLocationAndRotation(Floor.ImpactPoint + FVector(0, 0, Capsule + 3.0), Aim,
                    false, nullptr, ETeleportType::TeleportPhysics);
                Player->SetControlRotation(Aim);
                Advance(EStage::OpenInput, Now);
                break;
            }
            case EStage::OpenInput:
                // A teleport crosses the normal periodic focus scan. Wait for
                // the production HUD to select this door before pressing E.
                if (!Door.CanInteractWith(*Walker)
                    || !Walker->GetInteractionPrompt().EqualTo(Door.GetPrompt())) { break; }
                Tap(*Player, EKeys::E);
                Advance(EStage::Opening, Now);
                break;
            case EStage::Opening:
            {
                if (!Door.IsFullyOpen()) { break; }
                if (ThresholdHitsDoor(*CurrentWorld, *Walker, Door))
                {
                    Fail(Door, TEXT("blocked the walking threshold while fully open"));
                    break;
                }
                FHitResult InteriorHit;
                const FVector Eye = Point + FVector(0, 0, 25.0);
                const FCollisionQueryParams SightQuery(SCENE_QUERY_STAT(RanwarVestibuleInterior), false, Walker);
                if (!bChapelEntrance && CurrentWorld->LineTraceSingleByChannel(InteriorHit, Eye + Inward * 55.0,
                        Eye + Inward * 225.0, ECC_Pawn, SightQuery))
                {
                    Fail(Door, TEXT("blocked the eye-height sightline into the room"));
                    break;
                }
                Advance(EStage::WalkIn, Now);
                break;
            }
            case EStage::WalkIn:
                if (Depth < (bTonyShutter ? 78.0 : (bChapelEntrance ? 58.0 : 146.0)))
                {
                    Walker->AddMovementInput(Inward, 0.8f);
                    break;
                }
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Advance(EStage::WalkOut, Now);
                break;
            case EStage::WalkOut:
                if (Depth > -96.0)
                {
                    Walker->AddMovementInput(-Inward, 0.8f);
                    break;
                }
                Walker->GetCharacterMovement()->StopMovementImmediately();
                Player->SetControlRotation(Inward.Rotation());
                Advance(EStage::CloseInput, Now);
                break;
            case EStage::CloseInput:
                if (!Door.CanInteractWith(*Walker)
                    || !Walker->GetInteractionPrompt().EqualTo(Door.GetPrompt())) { break; }
                Tap(*Player, EKeys::Gamepad_FaceButton_Right);
                Advance(EStage::Closing, Now);
                break;
            case EStage::Closing:
                if (!Door.IsFullyClosed()) { break; }
                if (!ThresholdHitsDoor(*CurrentWorld, *Walker, Door))
                {
                    Fail(Door, TEXT("lost blocking collision after closing"));
                    break;
                }
                Test.AddInfo(FString::Printf(TEXT("VESTIBULE_WALK id=%s opened=E traversed=true closed=B"),
                    *Door.GetDoorIdentifier()));
                ++Passed;
                ++Index;
                Stage = EStage::Place;
                break;
            }
            return false;
        }

    private:
        enum class EStage { Place, OpenInput, Opening, WalkIn, WalkOut, CloseInput, Closing };

        static void Tap(APlayerController& Player, const FKey& Key)
        {
            const FInputDeviceId Device = FInputDeviceId::CreateFromInternalId(0);
            Player.InputKey(FInputKeyEventArgs(nullptr, Device, Key, IE_Pressed, 0));
            Player.InputKey(FInputKeyEventArgs(nullptr, Device, Key, IE_Released, 0));
        }

        static bool ThresholdHitsDoor(const UWorld& World, const ARanwarCharacter& Walker,
            const ARanwarVestibuleDoor& Door)
        {
            const FVector Point = Door.GetInteractionPoint();
            const FVector Delta = Door.GetInwardDirection() * 55.0;
            FHitResult Hit;
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVestibuleThreshold), false, &Walker);
            const FCollisionShape Radius = FCollisionShape::MakeSphere(Walker.GetCapsuleComponent()->GetScaledCapsuleRadius());
            return World.SweepSingleByChannel(Hit, Point - Delta, Point + Delta, FQuat::Identity, ECC_Pawn, Radius, Query)
                && Hit.GetActor() == &Door;
        }

        void Advance(EStage Next, double Now)
        {
            Stage = Next;
            Deadline = Now + 4.0;
        }

        void Fail(const ARanwarVestibuleDoor& Door, const FString& Reason)
        {
            Test.AddError(FString::Printf(TEXT("Vestibule %s %s."), *Door.GetDoorIdentifier(), *Reason));
            ++Index;
            Stage = EStage::Place;
        }

        FAutomationTestBase& Test;
        const double WorldDeadline;
        TWeakObjectPtr<UWorld> World;
        TArray<TWeakObjectPtr<ARanwarVestibuleDoor>> Doors;
        FTransform OriginalPose;
        FRotator OriginalLook;
        EStage Stage = EStage::Place;
        double Deadline = 0.0;
        int32 Index = 0;
        int32 Passed = 0;
        bool bReady = false;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVestibuleDoorTest,
    "AamchiMumbai.Ranwar.VestibuleDoors",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarVestibuleDoorTest::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FWalkRanwarVestibules(*this));
    return true;
}

#endif

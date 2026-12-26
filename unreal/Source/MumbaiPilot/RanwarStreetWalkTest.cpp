#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "RanwarGame.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    struct FStreetLeg
    {
        FString Name;
        TArray<FVector> Stops;
    };

    FVector StreetPoint(const TArray<TSharedPtr<FJsonValue>>& Point)
    {
        return 100.0 * FVector(-Point[1]->AsNumber(), Point[0]->AsNumber(), Point[2]->AsNumber());
    }

    bool ReadStreetLegs(const FString& Path, TArray<FStreetLeg>& Legs)
    {
        FString Data;
        TSharedPtr<FJsonObject> Root;
        const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
        if (!FFileHelper::LoadFileToString(Data, *Path)
            || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Data), Root)
            || !Root.IsValid() || !Root->TryGetArrayField(TEXT("legs"), Rows))
        {
            return false;
        }
        for (const auto& Row : *Rows)
        {
            const TSharedPtr<FJsonObject>* Object = nullptr;
            const TArray<TSharedPtr<FJsonValue>>* Stops = nullptr;
            FStreetLeg Leg;
            if (!Row->TryGetObject(Object) || !(*Object)->TryGetStringField(TEXT("name"), Leg.Name)
                || !(*Object)->TryGetArrayField(TEXT("stops"), Stops) || Stops->Num() < 2)
            {
                return false;
            }
            for (const auto& Value : *Stops)
            {
                const TSharedPtr<FJsonObject>* StopObject = nullptr;
                const TArray<TSharedPtr<FJsonValue>>* Point = nullptr;
                if (!Value->TryGetObject(StopObject) || !(*StopObject)->TryGetArrayField(TEXT("point"), Point)
                    || Point->Num() != 3)
                {
                    return false;
                }
                Leg.Stops.Add(StreetPoint(*Point));
            }
            Legs.Add(MoveTemp(Leg));
        }
        return !Legs.IsEmpty();
    }

    UWorld* FindStreetWorld()
    {
        if (!GEngine) { return nullptr; }
        for (const FWorldContext& Context : GEngine->GetWorldContexts())
        {
            UWorld* World = Context.World();
            if (World && World->HasBegunPlay()
                && (Context.WorldType == EWorldType::Game || Context.WorldType == EWorldType::PIE)
                && World->GetOutermost()->GetFName() == FName(TEXT("/Game/Ranwar/RanwarV1")))
            {
                return World;
            }
        }
        return nullptr;
    }

    FString BlockingComponents(UWorld& World, ARanwarCharacter& Walker,
        const FVector& Start, const FVector& End, const FCollisionQueryParams& Query)
    {
        const UCapsuleComponent* Capsule = Walker.GetCapsuleComponent();
        const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),
            Capsule->GetScaledCapsuleHalfHeight());
        TArray<FString> Components;
        const auto RecordComponent = [&](const UPrimitiveComponent* Component, bool bBlocking)
        {
            if (!Component || !bBlocking) { return; }
            const UStaticMeshComponent* StaticComponent = Cast<UStaticMeshComponent>(Component);
            const UStaticMesh* Mesh = StaticComponent ? StaticComponent->GetStaticMesh() : nullptr;
            Components.AddUnique(Mesh ? Mesh->GetName() : Component->GetFullName());
        };
        if (Start.Equals(End))
        {
            TArray<FOverlapResult> Hits;
            World.OverlapMultiByChannel(Hits, Start, FQuat::Identity, ECC_Pawn, Shape, Query);
            for (const FOverlapResult& Hit : Hits)
            {
                RecordComponent(Hit.GetComponent(), Hit.bBlockingHit);
            }
        }
        else
        {
            TArray<FHitResult> Hits;
            World.SweepMultiByChannel(Hits, Start, End, FQuat::Identity, ECC_Pawn, Shape, Query);
            for (const FHitResult& Hit : Hits)
            {
                RecordComponent(Hit.GetComponent(), Hit.bBlockingHit);
            }
        }
        return Components.IsEmpty() ? TEXT("no blocking component in probe") : FString::Join(Components, TEXT(", "));
    }

    class FWalkStreetLegs final : public IAutomationLatentCommand
    {
    public:
        FWalkStreetLegs(FAutomationTestBase& InTest, TArray<FStreetLeg> InLegs, bool bInContinuePastObstructions)
            : Test(InTest), Legs(MoveTemp(InLegs)),
              bContinuePastObstructions(bInContinuePastObstructions),
              StartDeadline(FPlatformTime::Seconds() + 120.0)
        {
        }

        bool Update() override;

    private:
        void Advance(ARanwarCharacter& Walker, const UWorld& World, bool bBlocked);
        void Obstruction(UWorld& World, ARanwarCharacter& Walker, const FString& Reason);

        FAutomationTestBase& Test;
        const TArray<FStreetLeg> Legs;
        const bool bContinuePastObstructions;
        const double StartDeadline;
        FTransform StartTransform;
        double StopDeadline = 0.0;
        double WalkedCm = 0.0;
        int32 LegIndex = 0;
        int32 StopIndex = 0;
        int32 Obstructions = 0;
        bool bInitialized = false;
        bool bNeedsStart = true;
    };

    void FWalkStreetLegs::Advance(ARanwarCharacter& Walker, const UWorld& World, bool bBlocked)
    {
        bNeedsStart = bBlocked;
        if (++StopIndex == Legs[LegIndex].Stops.Num())
        {
            Test.AddInfo(FString::Printf(TEXT("STREET_WALK leg=%s length_m=%.2f"),
                *Legs[LegIndex].Name, WalkedCm / 100.0));
            WalkedCm = 0.0;
            bNeedsStart = true;
            ++LegIndex;
            StopIndex = 0;
        }
        if (LegIndex < Legs.Num())
        {
            const FVector& Goal = Legs[LegIndex].Stops[StopIndex];
            StopDeadline = World.GetTimeSeconds() + 3.0 + FVector::Dist2D(Walker.GetActorLocation(), Goal) / 75.0;
        }
    }

    void FWalkStreetLegs::Obstruction(UWorld& World, ARanwarCharacter& Walker, const FString& Reason)
    {
        ++Obstructions;
        const FVector& Ground = Legs[LegIndex].Stops[StopIndex];
        const FString Message = FString::Printf(TEXT("STREET_OBSTRUCTION leg=%s stop=%d x=%.2f z=%.2f %s"),
            *Legs[LegIndex].Name, StopIndex, Ground.Y / 100.0, -Ground.X / 100.0, *Reason);
        if (bContinuePastObstructions) { Test.AddWarning(Message); }
        else { Test.AddError(Message); }
        Walker.GetCharacterMovement()->StopMovementImmediately();
        Advance(Walker, World, true);
    }

    bool FWalkStreetLegs::Update()
    {
        UWorld* World = FindStreetWorld();
        APlayerController* Controller = World ? World->GetFirstPlayerController() : nullptr;
        ARanwarCharacter* Walker = Controller ? Cast<ARanwarCharacter>(Controller->GetPawn()) : nullptr;
        if (!Walker)
        {
            if (FPlatformTime::Seconds() < StartDeadline) { return false; }
            Test.AddError(TEXT("RanwarV1 did not start with a walking player."));
            return true;
        }
        if (!bInitialized)
        {
            StartTransform = Walker->GetActorTransform();
            bInitialized = true;
        }
        if (LegIndex == Legs.Num())
        {
            Test.AddInfo(FString::Printf(TEXT("STREET_WALK_SUMMARY legs=%d obstructions=%d"), Legs.Num(), Obstructions));
            Walker->SetActorTransform(StartTransform, false, nullptr, ETeleportType::TeleportPhysics);
            Walker->GetCharacterMovement()->StopMovementImmediately();
            return true;
        }

        const FStreetLeg& Leg = Legs[LegIndex];
        const FVector& Ground = Leg.Stops[StopIndex];
        const double HalfHeight = Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarStreetWalk), false, Walker);
        if (bNeedsStart)
        {
            FHitResult Floor;
            if (!World->LineTraceSingleByChannel(Floor, Ground + FVector(0, 0, 80),
                Ground - FVector(0, 0, 60), ECC_Pawn, Query) || Floor.ImpactNormal.Z < 0.55)
            {
                Obstruction(*World, *Walker, TEXT("No walkable floor at start."));
                return false;
            }
            const FVector Start = Floor.ImpactPoint + FVector(0, 0, HalfHeight + 3);
            if (World->OverlapBlockingTestByChannel(Start, FQuat::Identity, ECC_Pawn,
                FCollisionShape::MakeCapsule(Walker->GetCapsuleComponent()->GetScaledCapsuleRadius(), HalfHeight), Query))
            {
                const FString Components = BlockingComponents(*World, *Walker, Start, Start, Query);
                Obstruction(*World, *Walker, FString::Printf(TEXT("Start is occupied by %s."), *Components));
                return false;
            }
            Walker->SetActorLocation(Start, false, nullptr, ETeleportType::TeleportPhysics);
            Walker->GetCharacterMovement()->StopMovementImmediately();
            bNeedsStart = false;
            StopDeadline = World->GetTimeSeconds() + 3.0;
        }

        const FVector Delta = Ground - Walker->GetActorLocation();
        if (Delta.Size2D() > 24.0)
        {
            if (World->GetTimeSeconds() > StopDeadline)
            {
                const FVector At = Walker->GetActorLocation();
                const FVector ProbeStart = At + FVector(0, 0, 8);
                const FString Components = BlockingComponents(*World, *Walker,
                    ProbeStart, ProbeStart + Delta.GetSafeNormal2D() * Delta.Size2D(), Query);
                Obstruction(*World, *Walker, FString::Printf(TEXT("Stopped at x=%.2f z=%.2f, %.2f m short. Probe: %s."),
                    At.Y / 100.0, -At.X / 100.0, Delta.Size2D() / 100.0, *Components));
                return false;
            }
            Walker->AddMovementInput(Delta.GetSafeNormal2D(), FMath::Clamp(Delta.Size2D() / 65.0, 0.35, 1.0), true);
            WalkedCm += Walker->GetVelocity().Size2D() * World->GetDeltaSeconds();
            return false;
        }
        Advance(*Walker, *World, false);
        return false;
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarStreetRouteAudit, "AamchiMumbai.Ranwar.StreetRouteAudit",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarStreetRouteAudit::RunTest(const FString&)
{
    FString Route;
    TArray<FStreetLeg> Legs;
    if (!FParse::Value(FCommandLine::Get(), TEXT("RanwarStreetRoute="), Route) || !ReadStreetLegs(Route, Legs))
    {
        AddError(TEXT("Pass -RanwarStreetRoute with a valid walking route JSON file."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FWalkStreetLegs(*this, MoveTemp(Legs),
        FParse::Param(FCommandLine::Get(), TEXT("RanwarStreetSurvey"))));
    return true;
}

#endif

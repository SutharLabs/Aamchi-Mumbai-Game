#include "RanwarTrafficSignal.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TimerManager.h"

namespace
{
    constexpr double MainGreenEnd = 28.0;
    constexpr double MainAmberEnd = 31.0;
    constexpr double CrossGreenStart = 33.0;
    constexpr double CrossGreenEnd = 51.0;
    constexpr double CrossAmberEnd = 54.0;
    constexpr double CycleSeconds = 56.0;
}

ARanwarTrafficSignal::ARanwarTrafficSignal()
{
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("SignalFoot"));
    PoleBlocker = CreateDefaultSubobject<UBoxComponent>(TEXT("SignalShaftCollision"));
    PoleBlocker->SetupAttachment(RootComponent);
    PoleBlocker->SetBoxExtent(FVector(13.0, 13.0, 145.0));
    PoleBlocker->SetRelativeLocation(FVector(0.0, 0.0, 145.0));
    PoleBlocker->SetCollisionProfileName(TEXT("BlockAll"));
    PoleBlocker->SetGenerateOverlapEvents(false);
    PoleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PoleMesh"));
    HeadMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HeadMesh"));
    RedLens = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RedLens"));
    AmberLens = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("AmberLens"));
    GreenLens = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GreenLens"));
    for (UStaticMeshComponent* Mesh : {PoleMesh.Get(), HeadMesh.Get(), RedLens.Get(), AmberLens.Get(), GreenLens.Get()})
    {
        Mesh->SetupAttachment(RootComponent);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetGenerateOverlapEvents(false);
    }
}

void ARanwarTrafficSignal::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    if (!LibraryPole || !LibraryHead || LibraryLenses.Num() != 3
        || LibraryOpticFinishes.Num() != 3 || LibraryLensMounts.Num() != 3)
    {
        return;
    }
    PoleMesh->SetStaticMesh(LibraryPole);
    HeadMesh->SetStaticMesh(LibraryHead);
    HeadMesh->SetRelativeLocation(LibraryHeadMount);
    UStaticMeshComponent* Lenses[] = {RedLens.Get(), AmberLens.Get(), GreenLens.Get()};
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Lenses); ++Index)
    {
        Lenses[Index]->SetStaticMesh(LibraryLenses[Index]);
        Lenses[Index]->SetMaterial(0, LibraryOpticFinishes[Index]);
        Lenses[Index]->SetRelativeLocation(LibraryHeadMount + LibraryLensMounts[Index]);
    }
}

ERanwarSignalAspect ARanwarTrafficSignal::AspectAt(double Seconds, bool bInCrossStreet)
{
    const double Time = FMath::Fmod(FMath::Fmod(Seconds, CycleSeconds) + CycleSeconds, CycleSeconds);
    if (bInCrossStreet)
    {
        if (Time < CrossGreenStart || Time >= CrossAmberEnd) { return ERanwarSignalAspect::Red; }
        return Time < CrossGreenEnd ? ERanwarSignalAspect::Green : ERanwarSignalAspect::Amber;
    }
    if (Time < MainGreenEnd) { return ERanwarSignalAspect::Green; }
    return Time < MainAmberEnd ? ERanwarSignalAspect::Amber : ERanwarSignalAspect::Red;
}

void ARanwarTrafficSignal::BeginPlay()
{
    Super::BeginPlay();
    for (UStaticMeshComponent* Lens : {RedLens.Get(), AmberLens.Get(), GreenLens.Get()})
    {
        Finishes.Add(Lens->CreateDynamicMaterialInstance(0));
    }
    UpdateAspect();
    GetWorldTimerManager().SetTimer(AspectTimer, this, &ARanwarTrafficSignal::UpdateAspect, 0.125f, true);
}

void ARanwarTrafficSignal::UpdateAspect()
{
    const ERanwarSignalAspect Next = AspectAt(GetWorld()->GetTimeSeconds() + PhaseOffsetSeconds, bCrossStreet);
    if (bAspectApplied && Next == CurrentAspect) { return; }
    CurrentAspect = Next;
    bAspectApplied = true;
    for (int32 Index = 0; Index < Finishes.Num(); ++Index)
    {
        if (UMaterialInstanceDynamic* Finish = Finishes[Index])
        {
            Finish->SetScalarParameterValue(TEXT("SignalIntensity"), Index == static_cast<int32>(Next) ? 140.0f : 0.0f);
        }
    }
}

double ARanwarTrafficSignal::GetStopDistance(const FVector& Position, const FVector& Direction, double LookAhead) const
{
    if (CurrentAspect == ERanwarSignalAspect::Green || TravelDirection.IsNearlyZero()
        || FVector::DotProduct(TravelDirection, Direction) < 0.88)
    {
        return LookAhead;
    }
    const FVector Delta = StopPoint - Position;
    const double Along = FVector::DotProduct(Delta, TravelDirection);
    const double Across = FMath::Abs(Delta.X * TravelDirection.Y - Delta.Y * TravelDirection.X);
    return Along >= 0.0 && Across <= 185.0 ? FMath::Min(Along, LookAhead) : LookAhead;
}

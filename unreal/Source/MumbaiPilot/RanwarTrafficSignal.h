#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarTrafficSignal.generated.h"

class UBoxComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UStaticMeshComponent;

UENUM()
enum class ERanwarSignalAspect : uint8
{
    Red,
    Amber,
    Green
};

UCLASS()
class MUMBAIPILOT_API ARanwarTrafficSignal : public AActor
{
    GENERATED_BODY()

public:
    ARanwarTrafficSignal();
    void OnConstruction(const FTransform& Transform) override;
    static ERanwarSignalAspect AspectAt(double Seconds, bool bCrossStreet);
    ERanwarSignalAspect GetAspect() const { return CurrentAspect; }
    double GetStopDistance(const FVector& Position, const FVector& Direction, double LookAhead) const;

protected:
    void BeginPlay() override;

private:
    void UpdateAspect();

    UPROPERTY(VisibleAnywhere, Category = "Signal")
    TObjectPtr<UBoxComponent> PoleBlocker;

    UPROPERTY(VisibleAnywhere, Category = "Signal")
    TObjectPtr<UStaticMeshComponent> PoleMesh;

    UPROPERTY(VisibleAnywhere, Category = "Signal")
    TObjectPtr<UStaticMeshComponent> HeadMesh;

    UPROPERTY(VisibleAnywhere, Category = "Signal")
    TObjectPtr<UStaticMeshComponent> RedLens;

    UPROPERTY(VisibleAnywhere, Category = "Signal")
    TObjectPtr<UStaticMeshComponent> AmberLens;

    UPROPERTY(VisibleAnywhere, Category = "Signal")
    TObjectPtr<UStaticMeshComponent> GreenLens;

    UPROPERTY(EditAnywhere, Category = "Signal")
    bool bCrossStreet = false;

    UPROPERTY(EditAnywhere, Category = "Signal")
    double PhaseOffsetSeconds = 0.0;

    UPROPERTY(EditAnywhere, Category = "Signal")
    FVector StopPoint = FVector::ZeroVector;

    // Zero leaves the head visual-only. Otherwise this is the direction toward its junction.
    UPROPERTY(EditAnywhere, Category = "Signal")
    FVector TravelDirection = FVector::ZeroVector;

    UPROPERTY(EditDefaultsOnly, Category = "Signal | Model Library")
    TObjectPtr<UStaticMesh> LibraryPole;

    UPROPERTY(EditDefaultsOnly, Category = "Signal | Model Library")
    TObjectPtr<UStaticMesh> LibraryHead;

    UPROPERTY(EditDefaultsOnly, Category = "Signal | Model Library")
    FVector LibraryHeadMount = FVector::ZeroVector;

    UPROPERTY(EditDefaultsOnly, Category = "Signal | Model Library")
    TArray<TObjectPtr<UStaticMesh>> LibraryLenses;

    UPROPERTY(EditDefaultsOnly, Category = "Signal | Model Library")
    TArray<TObjectPtr<UMaterialInterface>> LibraryOpticFinishes;

    UPROPERTY(EditDefaultsOnly, Category = "Signal | Model Library")
    TArray<FVector> LibraryLensMounts;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInstanceDynamic>> Finishes;

    FTimerHandle AspectTimer;
    ERanwarSignalAspect CurrentAspect = ERanwarSignalAspect::Red;
    bool bAspectApplied = false;
};

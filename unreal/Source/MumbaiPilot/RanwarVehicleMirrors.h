#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RanwarVehicleMirrors.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneCaptureComponent2D;
class UStaticMeshComponent;

USTRUCT(BlueprintType)
struct FRanwarVehicleMirrorLens
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Mirror")
    FName MaterialSlot;

    // Position in centimetres and outward normal in the articulated mesh's space.
    UPROPERTY(EditAnywhere, Category = "Mirror")
    FVector Center = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Mirror")
    FVector Normal = -FVector::ForwardVector;
};

UCLASS()
class URanwarVehicleMirrors : public UActorComponent
{
    GENERATED_BODY()

public:
    void Configure(UStaticMeshComponent& Mesh, UMaterialInterface* Material,
        const TArray<FRanwarVehicleMirrorLens>& AuthoredLenses);
    void Update(float DeltaSeconds, const FVector& RiderEye, const FVector& ViewOrigin, const FVector& ViewForward);
    void Stop();

private:
    void PrepareCapture(int32 Index);

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> LensMesh;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> MirrorMaterial;

    UPROPERTY(Transient)
    TArray<TObjectPtr<USceneCaptureComponent2D>> Captures;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInstanceDynamic>> Mirrors;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInterface>> IdleFinishes;

    TArray<FRanwarVehicleMirrorLens> Lenses;
    TArray<int32> SlotIndices;
    int32 NextLens = 0;
    float RefreshRemaining = 0.0f;
};

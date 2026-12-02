#pragma once

#include "Components/ActorComponent.h"
#include "Engine/DataAsset.h"
#include "RanwarVehicleWipers.generated.h"

class UStaticMesh;
class UStaticMeshComponent;

USTRUCT(BlueprintType)
struct MUMBAIPILOT_API FRanwarWiperPart
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Wipers")
    TObjectPtr<UStaticMesh> Mesh;

    UPROPERTY(EditAnywhere, Category = "Wipers")
    FVector Pivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Wipers")
    FVector Axis = FVector::ForwardVector;

    UPROPERTY(EditAnywhere, Category = "Wipers")
    double SweepDegrees = 0.0;
};

UCLASS()
class MUMBAIPILOT_API URanwarVehicleWiperProfile : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, Category = "Wipers")
    TObjectPtr<UStaticMesh> Body;

    UPROPERTY(EditAnywhere, Category = "Wipers")
    TArray<FRanwarWiperPart> Parts;
};

UCLASS()
class MUMBAIPILOT_API URanwarVehicleWipersComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    URanwarVehicleWipersComponent();
    void Configure(UStaticMeshComponent& Body, URanwarVehicleWiperProfile* AuthoredProfile = nullptr);
    bool HasWipers() const { return !Blades.IsEmpty(); }
    bool IsRunning() const { return bRunning; }
    void SetRunning(bool bInRunning);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<URanwarVehicleWiperProfile> Profile;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> Blades;

    double Cycle = 0.0;
    bool bRunning = false;
};

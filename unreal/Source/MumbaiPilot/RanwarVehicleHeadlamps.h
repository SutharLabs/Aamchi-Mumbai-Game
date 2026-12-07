#pragma once

#include "Components/ActorComponent.h"
#include "RanwarVehicleHeadlamps.generated.h"

class ARanwarEnvironment;
class UMaterialInstanceDynamic;
class USpotLightComponent;
class UStaticMeshComponent;
enum class ERanwarVehicleKind : uint8;

UCLASS()
class URanwarVehicleHeadlamps : public UActorComponent
{
    GENERATED_BODY()

public:
    URanwarVehicleHeadlamps();
    void Configure(UStaticMeshComponent& Frame, ERanwarVehicleKind Kind, const FVector& ChassisExtent,
        bool bTraffic = false);
    void SetPowered(bool bNewPowered);
    void SetBrakePressed(bool bNewBrakePressed);

    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

private:
    void ConfigureRearLamps(UStaticMeshComponent& Frame, ERanwarVehicleKind Kind);
    void UpdateBeams();

    UPROPERTY(Transient)
    TArray<TObjectPtr<USpotLightComponent>> Beams;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> TailStopFinish;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> HighStopFinish;

    TWeakObjectPtr<UStaticMeshComponent> RearLampFrame;
    int32 TailStopSlot = INDEX_NONE;
    int32 HighStopSlot = INDEX_NONE;
    TWeakObjectPtr<ARanwarEnvironment> Environment;
    float BeamIntensity = 0.0f;
    bool bPowered = false;
    bool bBrakePressed = false;
};

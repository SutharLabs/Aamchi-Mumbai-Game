#pragma once

#include "Components/ActorComponent.h"
#include "RanwarVehicleHeadlamps.generated.h"

class ARanwarEnvironment;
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

    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

private:
    void UpdateBeams();

    UPROPERTY(Transient)
    TArray<TObjectPtr<USpotLightComponent>> Beams;

    TWeakObjectPtr<ARanwarEnvironment> Environment;
    float BeamIntensity = 0.0f;
    bool bPowered = false;
};

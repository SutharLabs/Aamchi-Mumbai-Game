#pragma once

#include "Components/ActorComponent.h"
#include "RanwarFareMeterDisplay.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

enum class ERanwarFareDisplayMode : uint8
{
    Available,
    Running,
    Stopped,
};

UCLASS()
class MUMBAIPILOT_API URanwarFareMeterDisplayComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    URanwarFareMeterDisplayComponent();
    void Configure(UStaticMeshComponent& Body, bool bRickshaw, bool bStockTaxiBody = false);
    void SetReading(ERanwarFareDisplayMode Mode, int64 FarePaise, const FString& Distance,
        double WaitingSeconds, bool bNightTariff);
    bool HasDisplay() const;
    int32 GetLitSegmentCount() const;
    const FString& GetDisplayedFare() const { return DisplayedFare; }
    const FString& GetDisplayedDistance() const { return bRickshawLayout ? DisplayedThird : DisplayedAuxiliary; }

protected:
    virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;

private:
    void ClearDisplay();

    UPROPERTY()
    TObjectPtr<UStaticMesh> SegmentMesh;

    UPROPERTY(Transient)
    TObjectPtr<UInstancedStaticMeshComponent> Segments;

    FString DisplayedFare;
    FString DisplayedAuxiliary;
    FString DisplayedThird;
    bool bRickshawLayout = false;
};

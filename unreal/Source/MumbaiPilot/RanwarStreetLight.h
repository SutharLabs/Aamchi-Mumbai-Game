#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarStreetLight.generated.h"

class ARanwarEnvironment;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextureLightProfile;

UCLASS(Blueprintable)
class MUMBAIPILOT_API ARanwarStreetLight : public AActor
{
    GENERATED_BODY()

public:
    ARanwarStreetLight();
    void OnConstruction(const FTransform& Transform) override;

protected:
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;

private:
    void ApplyLighting();

    UPROPERTY(VisibleAnywhere, Category = "Streetlight")
    TObjectPtr<UStaticMeshComponent> Housing;

    UPROPERTY(VisibleAnywhere, Category = "Streetlight")
    TObjectPtr<UStaticMeshComponent> Optics;

    UPROPERTY(VisibleAnywhere, Category = "Streetlight")
    TArray<TObjectPtr<USpotLightComponent>> Beams;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Model")
    TObjectPtr<UStaticMesh> HousingModel;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Model")
    TObjectPtr<UStaticMesh> OpticsModel;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Model")
    TObjectPtr<UMaterialInterface> OpticsMaterial;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Model")
    TArray<FVector> EmittersCm;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Lighting", meta = (ClampMin = "0.0"))
    float IntensityCandelas = 1400.0f;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Lighting")
    TObjectPtr<UTextureLightProfile> RoadwayProfile;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Lighting", meta = (ClampMin = "0.0"))
    float AttenuationRadiusCm = 1500.0f;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Lighting")
    bool bFollowRanwarClock = true;

    UPROPERTY(EditAnywhere, Category = "Streetlight | Lighting")
    bool bLitWithoutClock = true;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> OpticsInstance;

    TWeakObjectPtr<ARanwarEnvironment> Clock;
    float LastWeight = -1.0f;
};

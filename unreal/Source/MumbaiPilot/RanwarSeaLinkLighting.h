#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarSeaLinkLighting.generated.h"

class ARanwarEnvironment;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UProceduralMeshComponent;

UCLASS()
class ARanwarSeaLinkLighting : public AActor
{
    GENERATED_BODY()

public:
    ARanwarSeaLinkLighting();

protected:
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;

private:
    void BuildLightingMesh();
    void UpdateNightWeight();

    UPROPERTY()
    TObjectPtr<UProceduralMeshComponent> LightingMesh;

    UPROPERTY()
    TObjectPtr<UMaterialInterface> LightingMaterial;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> LightingFinish;

    TWeakObjectPtr<ARanwarEnvironment> Environment;
    float PreviousNightWeight = -1.0f;
};

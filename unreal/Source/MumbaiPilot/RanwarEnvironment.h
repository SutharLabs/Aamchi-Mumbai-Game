#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarEnvironment.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class ALight;
class APostProcessVolume;
class ASkyLight;
class AStaticMeshActor;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMaterialParameterCollection;
class UProceduralMeshComponent;
class UStaticMeshComponent;

UCLASS()
class MUMBAIPILOT_API ARanwarEnvironment : public AActor
{
    GENERATED_BODY()

public:
    ARanwarEnvironment();
    static APostProcessVolume* CreateExposure(UWorld& World);
    double GetTimeMinutes() const { return Minutes; }
    FDateTime GetCalendarDate() const { return StartDate + FTimespan::FromDays(DaysPassed); }
    float GetNightLightWeight() const { return NightLightWeight; }
    void SetTimeMinutes(double Value);
    void SetCalendarDate(FDateTime Value);

protected:
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;

private:
    void ApplyEnvironment();
    void BuildCoastalWater();

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ADirectionalLight> Sun;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ADirectionalLight> MoonFill;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ASkyLight> Sky;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<AExponentialHeightFog> Haze;

    UPROPERTY(Transient)
    TObjectPtr<APostProcessVolume> Exposure;

    UPROPERTY(EditAnywhere, Category = "Ranwar surfaces")
    TObjectPtr<UMaterialParameterCollection> SurfaceWeather;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TArray<TObjectPtr<ALight>> Streets;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TArray<TObjectPtr<ALight>> Interiors;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TArray<TObjectPtr<AStaticMeshActor>> LampLenses;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar sky")
    TObjectPtr<UStaticMeshComponent> ClearSky;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar sky")
    TObjectPtr<UStaticMeshComponent> CloudLayer;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar sky")
    TObjectPtr<UInstancedStaticMeshComponent> DistantBuildings;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> CloudFinish;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> ClearSkyFinish;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> LampLensFinish;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar coast")
    TObjectPtr<UProceduralMeshComponent> CoastalWater;

    UPROPERTY(EditAnywhere, Category = "Ranwar coast")
    TArray<FVector> CoastShoreline;

    UPROPERTY(EditAnywhere, Category = "Ranwar coast")
    TObjectPtr<UMaterialInterface> CoastMaterial;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> CoastFinish;

    TArray<float> StreetPeak;
    TArray<float> InnerPeak;
    UPROPERTY(EditAnywhere, Category = "Ranwar calendar")
    FDateTime StartDate = FDateTime(2026, 12, 4);

    int32 DaysPassed = 0;
    double Minutes = 630.0;
    float NightLightWeight = 0.0f;
    bool bAdvanceClock = true;
#if WITH_DEV_AUTOMATION_TESTS
    TOptional<float> PreviewRoadWetness;
#endif
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarEnvironment.generated.h"

class ADirectionalLight;
class AExponentialHeightFog;
class ALight;
class APostProcessVolume;
class ASkyAtmosphere;
class ASkyLight;
class AStaticMeshActor;
class AVolumetricCloud;
class UInstancedStaticMeshComponent;
class ULightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMaterialParameterCollection;
class UProceduralMeshComponent;
class URanwarRoadDustComponent;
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
    const TArray<FVector>& GetCoastShoreline() const { return CoastShoreline; }
    UProceduralMeshComponent* GetCoastalWaterComponent() const { return CoastalWater; }
    UProceduralMeshComponent* GetSeawallBarrierComponent() const { return SeawallBarrier; }
    double GetSeaLevelZ() const { return CoastShoreline.Num() > 0 ? CoastShoreline[0].Z : -95.0; }
    double GetSignedShorelineDistance(const FVector& WorldPos) const;
    void SetTimeMinutes(double Value);
    void SetCalendarDate(FDateTime Value);
    void PauseClock() { bAdvanceClock = false; }
    void RecaptureSkyNow();

protected:
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;

private:
    void ApplyEnvironment();
    void RegisterPracticalLights(const TArray<TObjectPtr<ALight>>& Lights, bool bStreet);
    void UpdatePracticalLights();
    void BuildCoastalWater();
    void BuildSeawallBarrier();

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ADirectionalLight> Sun;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ADirectionalLight> MoonFill;

    UPROPERTY(EditAnywhere, Category = "Ranwar coast")
    TObjectPtr<ALight> CoastalNightFill;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ASkyLight> Sky;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<AExponentialHeightFog> Haze;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<ASkyAtmosphere> Atmosphere;

    UPROPERTY(EditAnywhere, Category = "Ranwar sky")
    TObjectPtr<AVolumetricCloud> VolumetricCloud;

    UPROPERTY(Transient)
    TObjectPtr<APostProcessVolume> Exposure;

    UPROPERTY(EditAnywhere, Category = "Ranwar surfaces")
    TObjectPtr<UMaterialParameterCollection> SurfaceWeather;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar surfaces")
    TObjectPtr<URanwarRoadDustComponent> RoadDust;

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

    UPROPERTY(VisibleAnywhere, Category = "Ranwar coast")
    TObjectPtr<UProceduralMeshComponent> SeawallBarrier;

    UPROPERTY(EditAnywhere, Category = "Ranwar coast")
    TArray<FVector> CoastShoreline;

    UPROPERTY(EditAnywhere, Category = "Ranwar coast")
    TObjectPtr<UMaterialInterface> CoastMaterial;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> CoastFinish;

    struct FPracticalLight
    {
        TWeakObjectPtr<ULightComponent> Component;
        float PeakIntensity;
        float FadeStart;
        float FadeEnd;
        bool bStreet;
    };
    TArray<FPracticalLight> PracticalLights;
    UPROPERTY(EditAnywhere, Category = "Ranwar calendar")
    FDateTime StartDate = FDateTime(2026, 12, 4);

    int32 DaysPassed = 0;
    double Minutes = 630.0;
    float NightLightWeight = 0.0f;
    float InteriorLightWeight = 1.0f;
    float CoastalNightPeak = 0.0f;
    float LastSkyCaptureDay = -1.0f;
    float ClockElapsed = 0.0f;
    bool bAdvanceClock = true;
#if WITH_DEV_AUTOMATION_TESTS
    TOptional<float> PreviewRoadWetness;
#endif
};

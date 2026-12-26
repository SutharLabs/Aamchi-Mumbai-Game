#pragma once

#include "Components/ActorComponent.h"
#include "RanwarVehicleHeadlamps.generated.h"

class ARanwarEnvironment;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
enum class ERanwarVehicleKind : uint8;

USTRUCT()
struct FRanwarClassicLampProfile
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere)
    FVector BeamOffset = FVector::ZeroVector;

    UPROPERTY(EditAnywhere)
    FName ReflectorSlot;

    UPROPERTY(EditAnywhere)
    TObjectPtr<UMaterialInterface> ReflectorMaterial;

    UPROPERTY(EditAnywhere)
    FName TailSlot;

    UPROPERTY(EditAnywhere)
    TObjectPtr<UMaterialInterface> TailMaterial;

    UPROPERTY(EditAnywhere)
    float DippedCandelas = 6200.0f;

    UPROPERTY(EditAnywhere)
    float MainCandelas = 10400.0f;
};

USTRUCT()
struct FRanwarRearLampBinding
{
    GENERATED_BODY()

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> LensFinish;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> EmissiveFinish;

    int32 Slot = INDEX_NONE;
    bool bHighStop = false;
    bool bClassic = false;
    bool bSwitchFinish = false;
};

UCLASS()
class URanwarVehicleHeadlamps : public UActorComponent
{
    GENERATED_BODY()

public:
    URanwarVehicleHeadlamps();
    void Configure(UStaticMeshComponent& Frame, ERanwarVehicleKind Kind, const FVector& ChassisExtent,
        bool bTraffic = false, UStaticMeshComponent* LensFrame = nullptr,
        const FVector& LensOffset = FVector::ZeroVector, const FRanwarClassicLampProfile* Classic = nullptr,
        UStaticMeshComponent* ClassicTailFrame = nullptr);
    void SetPowered(bool bNewPowered);
    void SetBrakePressed(bool bNewBrakePressed);
    void SetDeformedBody(UStaticMeshComponent& Source, UProceduralMeshComponent& Display, int32 SourceLOD);
    void ToggleMainBeam();

    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

private:
    void ConfigureRearLamps(UStaticMeshComponent& Frame, UStaticMeshComponent* ClassicTailFrame,
        const FRanwarClassicLampProfile* Classic);
    void ConfigureAtlasRearLamps(UStaticMeshComponent& Frame, const FString& MeshPath);
    void ConfigureReflector(UStaticMeshComponent& Frame, const FRanwarClassicLampProfile* Classic);
    void SetDeformedLensMaterial(int32 Slot, UMaterialInterface* Finish);
    void UpdateBeams();

    UPROPERTY(Transient)
    TArray<TObjectPtr<USpotLightComponent>> Beams;

    UPROPERTY(Transient)
    TArray<FRanwarRearLampBinding> RearLamps;

    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> AtlasRearLenses;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> AtlasRearLensFinish;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> ReflectorFinish;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> DippedOptics;

    TWeakObjectPtr<UStaticMeshComponent> RearLampFrame;
    TWeakObjectPtr<UStaticMesh> RearLampMesh;
    TWeakObjectPtr<UProceduralMeshComponent> DeformedBody;
    TWeakObjectPtr<UStaticMeshComponent> ReflectorFrame;
    int32 ReflectorSlot = INDEX_NONE;
    int32 DeformedBodyLOD = INDEX_NONE;
    TWeakObjectPtr<ARanwarEnvironment> Environment;
    float BeamIntensity = 0.0f;
    float MainBeamIntensity = 0.0f;
    bool bClassicOptics = false;
    bool bMainBeam = false;
    bool bPowered = false;
    bool bBrakePressed = false;
};

#pragma once

#include "CoreMinimal.h"
#include "ProceduralMeshComponent.h"
#include "RanwarRoadDust.generated.h"

class APawn;
class UMaterialInstanceDynamic;

UCLASS()
class URanwarRoadDustComponent : public UProceduralMeshComponent
{
    GENERATED_BODY()

public:
    explicit URanwarRoadDustComponent(const FObjectInitializer& ObjectInitializer);
    void SetConditions(float RoadWetness, float Daylight, float Monsoon);

protected:
    void BeginPlay() override;
    void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
    enum class ESource : uint8 { Gust, Footstep, Tire };

    struct FParticle
    {
        FVector Position;
        FVector Velocity;
        float Age;
        float Life;
        float HalfWidth;
        float HalfHeight;
        float Strength;
        float Angle;
    };

    void EmitNearby(APawn& Pawn, const FVector& Eye, const FRotator& ViewRotation, float Elapsed);
    void EmitTires(const AActor& Vehicle, bool bAmbient);
    void EmitAtGround(const FVector& GroundEstimate, const FVector& Gust, ESource Source, float Strength);
    void UpdateSprites(const FVector& Eye, const FRotator& ViewRotation, float DeltaSeconds);

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> Finish;

    FRandomStream Random;
    TArray<FParticle> Particles;
    TArray<FVector> Vertices;
    TArray<FVector2D> UVs;
    TArray<FLinearColor> Colors;
    TWeakObjectPtr<APawn> PreviousPawn;
    FVector Wind = FVector::ZeroVector;
    float Dryness = 0.0f;
    float SpawnElapsed = 0.0f;
    double FootTravel = 0.0;
    bool bRightFoot = false;
    bool bRightTire = false;
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Templates/SubclassOf.h"
#include "RanwarTraffic.generated.h"

class ARanwarTrafficSignal;

class APlayerController;
class UAudioComponent;
class UBoxComponent;
class UPoseableMeshComponent;
class URanwarVehicleHeadlamps;
class URanwarVehicleWipersComponent;
class USkeletalMesh;
class UStaticMesh;
class UStaticMeshComponent;
enum class ERanwarVehicleKind : uint8;
enum class ERanwarVehicleVoice : uint8;
namespace RanwarDriverPose { struct FAmbientCab; }

USTRUCT(BlueprintType)
struct MUMBAIPILOT_API FRanwarTrafficRoad
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Map")
    FString Name;

    UPROPERTY(EditAnywhere, Category = "Traffic")
    TArray<FVector> Points;

    UPROPERTY(EditAnywhere, Category = "Traffic", meta = (ClampMin = "0.0", Units = "cm"))
    double Width = 800.0;

    // Bit 1 permits the input direction, bit 2 permits its reverse.
    UPROPERTY(EditAnywhere, Category = "Traffic", meta = (ClampMin = "1", ClampMax = "3"))
    int32 Directions = 3;
};

USTRUCT(BlueprintType)
struct MUMBAIPILOT_API FRanwarMapLandmark
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Map")
    FString Name;

    UPROPERTY(EditAnywhere, Category = "Map")
    FVector Position = FVector::ZeroVector;
};

UCLASS()
class MUMBAIPILOT_API ARanwarTrafficCar : public AActor
{
    GENERATED_BODY()

public:
    ARanwarTrafficCar();
    void Configure(UStaticMesh* Vehicle, TSubclassOf<AActor> NativeDriverClass, USkeletalMesh* FallbackDriver,
        ERanwarVehicleKind Kind, const FVector& Extent, const RanwarDriverPose::FAmbientCab* Cab);
    void InstallMintTealWheels(UStaticMesh& Wheel);
    void SetAudioVoice(ERanwarVehicleVoice Voice) { AudioVoice = Voice; }
    void UpdateAmbientAudio(const FVector* ListenerLocation, float Load);
    void UpdateWheelMotion(double TravelCm, double LaneCurvature);
    bool HasRollingWheels() const { return RollingWheels.Num() == 4; }
    const UStaticMeshComponent* GetBodyMesh() const;
    double GetRideHeight() const;
    virtual FVector GetVelocity() const override { return LaneVelocity; }
    void SetLaneVelocity(const FVector& Velocity) { LaneVelocity = Velocity; }
    void SetBraking(bool bBraking);
    const AActor* GetNativeDriverVisual() const { return NativeDriverVisual.Get(); }

protected:
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    FVector LaneVelocity = FVector::ZeroVector;
    double WheelRotationRadians = 0.0;
    double NextEngineAudioAttempt = 0.0;
    ERanwarVehicleVoice AudioVoice{};

    bool InstallNativeDriver(TSubclassOf<AActor> DriverClass, ERanwarVehicleKind Kind,
        const RanwarDriverPose::FAmbientCab* Cab);

    UPROPERTY()
    TObjectPtr<UBoxComponent> Chassis;

    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> Body;
    UPROPERTY()
    TObjectPtr<URanwarVehicleWipersComponent> GlassWipers;
    UPROPERTY()
    TObjectPtr<URanwarVehicleHeadlamps> Headlamps;

    UPROPERTY()
    TObjectPtr<UPoseableMeshComponent> SeatedDriver;

    UPROPERTY(Transient)
    TObjectPtr<AActor> NativeDriverVisual;

    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> EngineAudio;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> RollingWheels;
};

UCLASS()
class MUMBAIPILOT_API ARanwarTraffic : public AActor
{
    GENERATED_BODY()

public:
    ARanwarTraffic();
    const TArray<FRanwarTrafficRoad>& GetRoads() const { return Roads; }
    const FRanwarTrafficRoad& GetHillRoadEastbound() const { return HillRoadEastbound; }
    const TArray<FVector>& GetHillRoadEastboundDriveLane() const { return EastboundRoute.Points; }
    const FRanwarTrafficRoad& GetHillRoadWestExit() const { return HillRoadWestExit; }
    const TArray<FVector>& GetMapFootway() const { return MapFootway; }
    const TArray<FRanwarTrafficRoad>& GetBandraJunctionRoads() const { return BandraJunctionRoads; }
    const FRanwarMapLandmark& GetBandraIsland() const { return BandraIsland; }
    const TArray<FVector>& GetBandraExtensionFootway() const { return BandraExtensionFootway; }
    const TArray<FRanwarMapLandmark>& GetBandraExtensionLandmarks() const { return BandraExtensionLandmarks; }
    const TArray<FVector>& GetBandstandSurvey(bool bDrive) const { return bDrive ? BandstandDriveRoute : BandstandWalkRoute; }
    const TArray<FVector>& GetMehboobSurvey(bool bDrive) const { return bDrive ? MehboobDriveRoute : MehboobWalkRoute; }
    const TArray<FRanwarTrafficRoad>& GetVaidyaRoads() const { return VaidyaRoads; }
    const TArray<FRanwarTrafficRoad>& GetVaidyaFootways() const { return VaidyaFootways; }
    const TArray<FRanwarMapLandmark>& GetVaidyaLandmarks() const { return VaidyaLandmarks; }
    const TArray<FVector>& GetVaidyaBoundary() const { return VaidyaBoundary; }
    const TArray<FVector>& GetVaidyaWalkRoute() const { return VaidyaWalkRoute; }
    const TArray<FVector>& GetVaidyaDriveRoute() const { return VaidyaDriveRoute; }

protected:
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    struct FTrafficPath
    {
        TArray<FVector> Points;
        TArray<double> Distances;
        bool bClosed = false;

        bool SetPoints(TArray<FVector> InPoints, bool bInClosed);
        double ResolveDistance(double Distance) const;
        FVector PositionAt(double Distance) const;
        FVector DirectionAt(double Distance) const;
        double ClosestDistance(const FVector& Position) const;
    };

    struct FTrafficState
    {
        TWeakObjectPtr<ARanwarTrafficCar> Car;
        double Distance = 0.0;
        double Speed = 0.0;
        double StoppedSeconds = 0.0;
        bool bEastbound = false;
    };

    bool BuildRoute();
    void RefreshPopulation(const APlayerController& Player);
    bool TrySpawnTraffic(const FVector& PawnPosition, TFunctionRef<bool(const FVector&)> Visible, bool bEastbound);
    void Advance(FTrafficState& State, double DeltaSeconds);

    // These points are already registered to the imported Ranwar mesh in world centimetres.
    UPROPERTY(EditAnywhere, Category = "Traffic")
    TArray<FRanwarTrafficRoad> Roads;

    UPROPERTY(EditAnywhere, Category = "Traffic")
    FRanwarTrafficRoad HillRoadEastbound;

    UPROPERTY(EditAnywhere, Category = "Map")
    FRanwarTrafficRoad HillRoadWestExit;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> MapFootway;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FRanwarTrafficRoad> BandraJunctionRoads;

    UPROPERTY(EditAnywhere, Category = "Map")
    FRanwarMapLandmark BandraIsland;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> BandraExtensionFootway;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FRanwarMapLandmark> BandraExtensionLandmarks;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> BandstandWalkRoute;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> BandstandDriveRoute;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> MehboobWalkRoute;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> MehboobDriveRoute;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FRanwarTrafficRoad> VaidyaRoads;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FRanwarTrafficRoad> VaidyaFootways;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FRanwarMapLandmark> VaidyaLandmarks;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> VaidyaBoundary;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> VaidyaWalkRoute;

    UPROPERTY(EditAnywhere, Category = "Map")
    TArray<FVector> VaidyaDriveRoute;

    UPROPERTY(EditAnywhere, Category = "Traffic", meta = (ClampMin = "0", ClampMax = "4"))
    int32 CivilianLimit = 4;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> HatchbackMesh;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> MintTealBody;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> MintTealWheel;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> RickshawMesh;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> TataAceGoldMesh;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> ErtigaTourMMesh;

    UPROPERTY(Transient)
    TSubclassOf<AActor> NativeDriverClass;

    UPROPERTY(Transient)
    TObjectPtr<USkeletalMesh> FallbackDriverMesh;

    FTrafficPath LoopRoute;
    FTrafficPath EastboundRoute;
    TArray<FTrafficState> ActiveCars;
    TArray<TWeakObjectPtr<ARanwarTrafficSignal>> Signals;
    double RefreshTime = 0.0;
    int32 SpawnCount = 0;
    int32 LoopSpawnCount = 0;
    int32 EastboundSpawnCount = 0;
};

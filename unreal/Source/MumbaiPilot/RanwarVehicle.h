#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Pawn.h"
#include "RanwarFareMeter.h"
#include "RanwarVehicle.generated.h"

class ARanwarBus;
class ARanwarCharacter;
class ARanwarEnvironment;
class UAudioComponent;
class UBoxComponent;
class UPoseableMeshComponent;
class URanwarFareMeterDisplayComponent;
class URanwarVehicleWipersComponent;
class URanwarVehicleWiperProfile;
class USpringArmComponent;
class USkeletalMesh;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ERanwarVehicleKind : uint8
{
    Hatchback,
    Rickshaw,
    Motorcycle,
    Scooter,
    BestBus,
    CargoRickshaw
};

namespace RanwarDriverPose
{
    struct FAmbientCab
    {
        FVector Hip;
        FVector SteeringCenter;
        FVector RightAnkle;
        double SteeringRadius;
        double SteeringTiltDegrees;
        double DriverScale;
    };

    bool FitAmbient(UPoseableMeshComponent& Rider, USkeletalMesh& Mesh, ERanwarVehicleKind Kind,
        const FAmbientCab* Cab = nullptr);
}

UCLASS()
class MUMBAIPILOT_API URanwarVehicleVisualProfile : public UDataAsset
{
    GENERATED_BODY()

public:
    bool HasValidGeometry() const;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> Body;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> Fork;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> FrontWheel;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> RearWheel;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector ForkPivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector SteeringAxis = FVector::UpVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector FrontWheelPivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector RearWheelPivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector DriverHip = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    double FrontWheelRadius = 0.0;

    UPROPERTY(EditAnywhere, Category = "Visual")
    double RearWheelRadius = 0.0;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<URanwarVehicleWiperProfile> WiperProfile;

    UPROPERTY(EditAnywhere, Category = "Cargo")
    TObjectPtr<UStaticMesh> CargoTailgate;

    UPROPERTY(EditAnywhere, Category = "Cargo")
    TObjectPtr<UStaticMesh> CargoLoad;

    UPROPERTY(EditAnywhere, Category = "Cargo")
    FVector CargoTailgatePivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Cargo")
    FVector CargoLoadPivot = FVector::ZeroVector;
};

namespace RanwarDriverPose
{
    bool FitAmbient(UPoseableMeshComponent& Rider, USkeletalMesh& Mesh, ERanwarVehicleKind Kind);
}

UCLASS()
class MUMBAIPILOT_API URanwarVehicleVisualProfile : public UDataAsset
{
    GENERATED_BODY()

public:
    bool HasValidGeometry() const;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> Body;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> Fork;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> FrontWheel;

    UPROPERTY(EditAnywhere, Category = "Visual")
    TObjectPtr<UStaticMesh> RearWheel;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector ForkPivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector SteeringAxis = FVector::UpVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector FrontWheelPivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector RearWheelPivot = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    FVector DriverHip = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Visual")
    double FrontWheelRadius = 0.0;

    UPROPERTY(EditAnywhere, Category = "Visual")
    double RearWheelRadius = 0.0;
};

UCLASS()
class MUMBAIPILOT_API ARanwarVehicle : public APawn
{
    GENERATED_BODY()

public:
    ARanwarVehicle();

    void SetVehicleKind(ERanwarVehicleKind Kind, URanwarVehicleVisualProfile* AuthoredProfile = nullptr);
    bool AttachBus(ARanwarBus& Bus);
    bool PlaceOnGround(const FVector& GroundPoint, const FRotator& Heading);
    bool CanEnter(const ARanwarCharacter* Character) const;
    bool TryEnter(ARanwarCharacter* Character);
    bool IsBus() const { return VehicleKind == ERanwarVehicleKind::BestBus; }
    bool IsCargoRickshaw() const { return VehicleKind == ERanwarVehicleKind::CargoRickshaw; }
    bool CanUseCargoRear(const ARanwarCharacter& Character) const;
    FText GetCargoRearPrompt() const;
    bool TryToggleCargoTailgate(const ARanwarCharacter& Character);
    bool TryTransferCargo(const ARanwarCharacter& Character);
    bool IsCargoTailgateOpen() const;
    bool IsCargoTailgateClosed() const { return CargoTailgateMesh && CargoTailgateAngle == 0.0 && CargoTailgateTarget == 0.0; }
    bool IsCargoLoaded() const { return CargoLoadMesh && bCargoLoaded; }
    bool HasWindshieldWipers() const;
    bool HasFareMeter() const;
    const FRanwarFareMeter& GetFareMeter() const { return FareMeter; }
    bool HasDriver() const;
    bool ExitDriver();
    FText GetVehicleName() const;
    double GetSpeedKph() const;
    float GetCondition() const { return Condition; }
    const ARanwarCharacter* GetDriver() const;
    UStaticMeshComponent* GetVehicleMesh() const;
    virtual FVector GetVelocity() const override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
    virtual void UnPossessed() override;

private:
    void Advance(double Step);
    void SetThrottle(float Value);
    void SetSteering(float Value);
    void Turn(float Value);
    void LookUp(float Value);
    void TurnWithStick(float Value);
    void LookUpWithStick(float Value);
    void PressBrake();
    void ReleaseBrake();
    void RequestExit();
    void UseHorn();
    void ToggleWindshieldWipers();
    void CycleFareMeter();
    void RefreshFareDisplay();
    double CurrentFareMultiplier() const;
    void StopEngineAudio();
    void UpdateVehicleLook(double DeltaSeconds);
    void SetDetailedVisual(URanwarVehicleVisualProfile* Profile);
    void ConfigureCargoRear(const URanwarVehicleVisualProfile* Profile);
    bool IsCargoTailgateClear(double Angle) const;
    void UpdateCargoTailgate(float DeltaSeconds);
    void UpdateDetailedVisual(double Travel, double DeltaSeconds);
    bool ShowDriver(ARanwarCharacter& Character);
    bool IsDoubleDecker() const;
    void RestoreDriver(ARanwarCharacter& Character, const FVector* ExitLocation);
    bool FindExitLocation(const ARanwarCharacter& Character, FVector& ExitLocation) const;
    bool SampleGround(const FVector& Position, double Up, double Down, double& GroundZ) const;
    bool SampleBusGround(const FVector& RoadPlane, const FRotator& Heading, double& GroundZ) const;
    bool HasChassisClearance(const FVector& Location, const FQuat& Rotation,
        const ARanwarCharacter* IgnoredCharacter = nullptr) const;
    double RideHeight() const;

    UPROPERTY(VisibleAnywhere, Category = "Vehicle")
    TObjectPtr<UBoxComponent> Chassis;

    UPROPERTY(VisibleAnywhere, Category = "Vehicle")
    TObjectPtr<UStaticMeshComponent> VehicleMesh;

    UPROPERTY()
    TObjectPtr<URanwarVehicleWipersComponent> GlassWipers;

    UPROPERTY()
    TObjectPtr<URanwarFareMeterDisplayComponent> FareDisplay;

    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> VisualFork;

    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> VisualFrontWheel;

    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> VisualRearWheel;

    UPROPERTY(Transient)
    TObjectPtr<URanwarVehicleVisualProfile> VisualProfile;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> CargoTailgateMesh;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> CargoLoadMesh;

    UPROPERTY(Transient)
    TObjectPtr<UBoxComponent> CargoTailgateCollision;

    UPROPERTY()
    TObjectPtr<UStaticMeshComponent> StandInBody;

    UPROPERTY()
    TArray<TObjectPtr<UStaticMeshComponent>> StandInWheels;

    UPROPERTY()
    TObjectPtr<UPoseableMeshComponent> SeatedDriver;

    UPROPERTY()
    TObjectPtr<USpringArmComponent> Arm;

    UPROPERTY()
    TObjectPtr<UAudioComponent> EngineAudio;

    UPROPERTY(EditAnywhere, Category = "Vehicle")
    ERanwarVehicleKind VehicleKind = ERanwarVehicleKind::Hatchback;

    TWeakObjectPtr<ARanwarCharacter> Driver;
    TWeakObjectPtr<ARanwarBus> DrivenBus;
    TWeakObjectPtr<ARanwarEnvironment> FareClock;
    FRanwarFareMeter FareMeter;
    double ForwardSpeed = 0.0;
    double Throttle = 0.0;
    double Steering = 0.0;
    double VisualSteerAngle = 0.0;
    double FrontWheelRoll = 0.0;
    double RearWheelRoll = 0.0;
    double CameraYaw = 0.0;
    double CameraPitch = -12.0;
    double CameraLookTime = 0.0;
    double LastImpactAt = -1.0;
    double LastHornAt = -1.0;
    float Condition = 100.0f;
    bool bBrakePressed = false;
    bool bCargoLoaded = true;
    double CargoTailgateAngle = 0.0;
    double CargoTailgateTarget = 0.0;
};

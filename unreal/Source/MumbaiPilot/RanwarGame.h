#pragma once

#include "CoreMinimal.h"
#include "Engine/TimerHandle.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "RanwarGame.generated.h"

class UCameraComponent;
class USceneComponent;
class USkeletalMeshComponent;
class USkinnedMeshComponent;
class USpringArmComponent;
class UAnimSequence;
class ARanwarRoute;
class ARanwarVehicle;
class ARanwarBus;
class ARanwarVestibuleDoor;

UCLASS()
class MUMBAIPILOT_API ARanwarLandmark : public AActor
{
    GENERATED_BODY()

public:
    ARanwarLandmark();
    const FText& GetDisplayName() const { return DisplayName; }
    const FText& GetDetails() const { return Details; }

private:
    UPROPERTY(EditAnywhere, Category = "Ranwar")
    FText DisplayName;

    UPROPERTY(EditAnywhere, Category = "Ranwar", meta = (MultiLine = "true"))
    FText Details;

};

UCLASS()
class MUMBAIPILOT_API ARanwarCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    ARanwarCharacter();
    FText GetInteractionPrompt() const;
    FText GetInteractionDetails() const;
    float GetHealth() const { return Health; }
    USkeletalMeshComponent* GetAvatarBody() const;
    AActor* GetMetaHumanVisual() const { return MetaHumanVisual.Get(); }
    FQuat GetAvatarFacing() const;
    bool AttachMetaHumanRider(USceneComponent& VehicleParent, USkinnedMeshComponent& DriverPose);
    void RefreshMetaHumanRiderPose(const USkinnedMeshComponent& DriverPose);
    void RestoreMetaHumanVisual();
    float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator,
        AActor* DamageCauser) override;

protected:
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;
    void Landed(const FHitResult& Hit) override;
    void FellOutOfWorld(const UDamageType& DamageType) override;
    void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    void SetupPlayerInputComponent(UInputComponent* Input) override;
    void UnPossessed() override;

private:
    void MoveForward(float Value);
    void MoveRight(float Value);
    void TurnWithStick(float Value);
    void LookUpWithStick(float Value);
    void StartRunning();
    void StopRunning();
    void LoadOmkarAppearance();
    bool LoadMetaHumanAppearance();
    bool TryLoadMetaHumanAppearance(const TCHAR* Folder);
    void ResetLocomotion();
    double UpdateLocomotion(float DeltaSeconds);
    void UpdateWalkingCamera(float DeltaSeconds);
    void UpdateLandmarkFocus();
    void Interact();
    void CycleParkedVehicle();
    void TransferCargo();
    void RecoverAtStop();

    UPROPERTY()
    TObjectPtr<USceneComponent> WalkTestMarker;

    UPROPERTY()
    TObjectPtr<USpringArmComponent> FollowArm;

    UPROPERTY()
    TObjectPtr<UCameraComponent> FollowCamera;

    UPROPERTY()
    TObjectPtr<UAnimSequence> IdleLoop;

    UPROPERTY()
    TObjectPtr<UAnimSequence> WalkLoop;

    UPROPERTY()
    TObjectPtr<UAnimSequence> RunLoop;

    UPROPERTY()
    TObjectPtr<UAnimSequence> ActiveLoop;

    UPROPERTY(Transient)
    TObjectPtr<AActor> MetaHumanVisual;

    UPROPERTY(Transient)
    TObjectPtr<USkeletalMeshComponent> MetaHumanBody;

    FTransform BodyRelativeToVisual = FTransform::Identity;
    FTransform MetaHumanOnFootTransform = FTransform::Identity;
    FQuat MetaHumanFacing = FQuat::Identity;
    bool bMetaHumanSeated = false;
    bool bMetaHumanBodyTickEnabledOnFoot = false;

    TWeakObjectPtr<ARanwarLandmark> NearbyLandmark;
    TWeakObjectPtr<ARanwarVehicle> NearbyVehicle;
    TWeakObjectPtr<ARanwarVehicle> NearbyK7Door;
    TWeakObjectPtr<ARanwarVestibuleDoor> NearbyVestibuleDoor;
    FTimerHandle LandmarkScanTimer;
    FTimerHandle RecoveryTimer;
    FText InteractionDetails;
    double DetailsUntil = 0.0;
    double LastDamageTime = 0.0;
    double DistanceSinceStep = 0.0;
    double LastRunStepPosition = -1.0;
    double LocomotionPosition = 0.0;
    FVector2D FootGroundLift = FVector2D::ZeroVector;
    FVector PreviousLocomotionLocation = FVector::ZeroVector;
    FVector2D NativeStanceSpeeds = FVector2D::ZeroVector;
    bool bNativeLocomotion = false;
    bool bFootContactsInitialized = false;
    bool bLeftFootPlanted = false;
    bool bRightFootPlanted = false;
    float Health = 100.0f;
    bool bRightFootNext = false;
    FTransform StartTransform;
    FTransform SafeGroundTransform;
    TArray<FTransform> SafeGroundHistory;
    double LastSafeSampleTime = -1.0;
    int32 OceanGuardRescueCount = 0;
    TWeakObjectPtr<class ARanwarEnvironment> CachedEnvironment;

public:
    int32 GetOceanGuardRescueCount() const { return OceanGuardRescueCount; }
};

UCLASS()
class MUMBAIPILOT_API ARanwarHUD : public AHUD
{
    GENERATED_BODY()

protected:
    void DrawHUD() override;
};

UCLASS()
class MUMBAIPILOT_API ARanwarGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    ARanwarGameMode();
    UClass* GetDefaultPawnClassForController_Implementation(AController* InController) override;
    ARanwarRoute* GetRoute() const { return Route.Get(); }
    ARanwarBus* GetDoubleDecker() const { return DoubleDecker.Get(); }

protected:
    void BeginPlay() override;

private:
    TWeakObjectPtr<ARanwarRoute> Route;
    TWeakObjectPtr<ARanwarBus> DoubleDecker;
};

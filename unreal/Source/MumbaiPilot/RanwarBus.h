#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMeshActor.h"
#include "RanwarBus.generated.h"

class ARanwarCharacter;
class ARanwarVehicle;

struct FRanwarCoachAxles
{
    double Front;
    double Rear;
    double HalfTrack;
};

UCLASS()
class MUMBAIPILOT_API ARanwarBus : public AStaticMeshActor
{
    GENERATED_BODY()

public:
    ARanwarBus(const FObjectInitializer& ObjectInitializer);

    FVector GetBoardingPoint() const;
    FVector GetDriverStandingPoint() const;
    FRanwarCoachAxles GetAxles() const;
    bool IsDoubleDecker() const { return bDoubleDecker; }
    bool IsPassenger(const ARanwarCharacter& Character) const;
    bool CanTakeDriverSeat(const ARanwarCharacter& Character) const;
    bool FindDriverExitLocation(const ARanwarCharacter& Character, FVector& Location) const;
    bool RebasePassenger(ARanwarCharacter& Character) const;
    void UpdateWheelMotion(double TravelCm, double SteeringAngleDegrees);
    void SetDrivingVisuals(bool bDriving);
    bool HasWindshieldWipers() const;
    void ToggleWindshieldWipers();
    FText GetPrompt(const ARanwarCharacter& Character) const;
    bool Interact(ARanwarCharacter& Character);

protected:
    ARanwarBus(const FObjectInitializer& ObjectInitializer, bool bInDoubleDecker);
    void BeginPlay() override;
    void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    void Tick(float DeltaSeconds) override;

private:
    void BuildSingleDeckCabin();
    void BuildDoubleDeckCabin();
    void AddCabinLight(FName Name, const FVector& Location);
    void AddCabinCollision(FName Name, const FVector& Minimum, const FVector& Maximum, bool bStep);
    bool CanBoard(const ARanwarCharacter& Character) const;
    bool IsNearDoorInside(const ARanwarCharacter& Character) const;
    bool FindExitLocation(const ARanwarCharacter& Character, FVector& Location) const;
    bool MoveThroughDoor(ARanwarCharacter& Character, const FVector& Destination, bool bFromCabin) const;
    bool StartDriving(ARanwarCharacter& Character);
    void LoadMovingParts();
    UStaticMeshComponent* CreateMovingPart(const TCHAR* Name, const FVector& Pivot);

    UPROPERTY(Transient)
    TObjectPtr<ARanwarVehicle> DrivePawn;

    UPROPERTY()
    TArray<TObjectPtr<UStaticMeshComponent>> MovingParts;

    UPROPERTY()
    TArray<TObjectPtr<UStaticMeshComponent>> WindshieldWipers;

    double WheelRollDegrees = 0.0;
    double WiperCycle = 0.0;
    bool bWipersOn = false;
    const bool bDoubleDecker = false;
};

UCLASS()
class MUMBAIPILOT_API ARanwarDoubleDecker : public ARanwarBus
{
    GENERATED_BODY()

public:
    ARanwarDoubleDecker(const FObjectInitializer& ObjectInitializer);
};

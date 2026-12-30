#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarVestibuleDoor.generated.h"

class ARanwarCharacter;
class UBoxComponent;
class UMaterialInterface;
class UProceduralMeshComponent;
class USceneComponent;

UCLASS()
class MUMBAIPILOT_API ARanwarVestibuleDoor : public AActor
{
    GENERATED_BODY()

public:
    ARanwarVestibuleDoor();

    bool CanInteractWith(const ARanwarCharacter& Character) const;
    bool TryToggle(ARanwarCharacter& Character);
    FText GetPrompt() const;
    FVector GetInteractionPoint() const;
    FVector GetInwardDirection() const;
    const FString& GetDoorIdentifier() const { return DoorIdentifier; }
    bool IsFullyOpen() const;
    bool IsFullyClosed() const;

    UFUNCTION(BlueprintCallable, CallInEditor, Category = "Ranwar")
    void RebuildDoor();

protected:
    void OnConstruction(const FTransform& Transform) override;
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;

private:
    UPROPERTY(EditInstanceOnly, Category = "Ranwar", meta = (MultiLine = "true"))
    FString DoorDataJson;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar")
    TObjectPtr<USceneComponent> LeafPivot;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar")
    TObjectPtr<UProceduralMeshComponent> LeafMesh;

    UPROPERTY(VisibleAnywhere, Category = "Ranwar")
    TObjectPtr<UBoxComponent> LeafCollider;

    // Editor construction retains the resolved materials as hard cook references.
    UPROPERTY(EditInstanceOnly, Category = "Ranwar")
    TMap<FString, TObjectPtr<UMaterialInterface>> SurfaceMaterials;

    FString DoorIdentifier;
    double LeafWidth = 0.0;
    double LeafHeight = 0.0;
    double SwingDegrees = 85.0;
    double CurrentYaw = 0.0;
    double ShutterLift = 0.0;
    bool bConfigured = false;
    bool bWantsOpen = false;
    bool bGate = false;
    bool bShutter = false;

    UMaterialInterface* ResolveMaterial(const FString& Name);
    bool IsSwingClear(double Yaw) const;
    void MoveShutter(float DeltaSeconds);
};

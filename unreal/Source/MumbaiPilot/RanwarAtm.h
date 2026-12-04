#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarAtm.generated.h"

class UBoxComponent;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;

UCLASS()
class MUMBAIPILOT_API ARanwarAtm : public AActor
{
    GENERATED_BODY()

public:
    ARanwarAtm();
    void OnConstruction(const FTransform& Transform) override;

    UFUNCTION(BlueprintCallable, Category = "ATM")
    void RefreshAppearance();

    const FText& GetBankLabel() const { return BankLabel; }
    bool HasVisibleCabinet() const;

protected:
    void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere, Category = "ATM")
    TObjectPtr<UStaticMeshComponent> Cabinet;

    UPROPERTY(VisibleAnywhere, Category = "ATM")
    TObjectPtr<UTextRenderComponent> DisplayBrand;

    UPROPERTY(VisibleAnywhere, Category = "ATM")
    TObjectPtr<UBoxComponent> CabinetCollision;

    UPROPERTY(EditAnywhere, Category = "ATM")
    FText BankLabel;

    UPROPERTY(EditAnywhere, Category = "ATM")
    FColor LabelColor = FColor::White;

    UPROPERTY(EditAnywhere, Category = "ATM")
    TObjectPtr<UMaterialInterface> HeaderFinish;

    UPROPERTY(EditAnywhere, Category = "ATM | Model")
    TObjectPtr<UStaticMesh> CabinetModel;
};

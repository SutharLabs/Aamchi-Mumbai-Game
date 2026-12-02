#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMeshActor.h"
#include "RanwarOutdoorElectricalFeederPillar.generated.h"

class UStaticMesh;
class UTextRenderComponent;

UCLASS(Blueprintable, ClassGroup=(Mumbai), meta=(DisplayName="Outdoor Electrical Feeder Pillar Box"))
class MUMBAIPILOT_API ARanwarOutdoorElectricalFeederPillar : public AStaticMeshActor
{
    GENERATED_BODY()

public:
    explicit ARanwarOutdoorElectricalFeederPillar(const FObjectInitializer& ObjectInitializer);

    UFUNCTION(BlueprintPure, Category="Electrical Feeder Pillar")
    FString GetSerialNumber() const;

    virtual void OnConstruction(const FTransform& Transform) override;

#if WITH_EDITOR
    virtual void PostDuplicate(EDuplicateMode::Type DuplicateMode) override;
    virtual void PostEditImport() override;
#endif

private:
    UPROPERTY(EditDefaultsOnly, Category="Electrical Feeder Pillar")
    TSoftObjectPtr<UStaticMesh> CabinetMesh;

    UPROPERTY(EditInstanceOnly, Category="Electrical Feeder Pillar", meta=(ClampMin="-1", ClampMax="99999999",
        ToolTip="Enter -1 to use the automatically assigned number. Other values are displayed with eight digits."))
    int32 SerialNumberOverride = INDEX_NONE;

    UPROPERTY(VisibleInstanceOnly, Category="Electrical Feeder Pillar")
    int32 GeneratedSerialNumber = INDEX_NONE;

    UPROPERTY(VisibleAnywhere, Category="Electrical Feeder Pillar")
    TObjectPtr<UTextRenderComponent> FrontSerial;

    UPROPERTY(VisibleAnywhere, Category="Electrical Feeder Pillar")
    TObjectPtr<UTextRenderComponent> SideSerial;

    void AssignRandomSerialNumber();
    void UpdateSerialText();

#if WITH_EDITOR
    void AssignSerialToCopy();
#endif
};

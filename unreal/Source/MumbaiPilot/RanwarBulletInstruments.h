#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RanwarBulletInstruments.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;

USTRUCT(BlueprintType)
struct FRanwarBulletInstrumentProfile
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    TObjectPtr<UStaticMesh> Needle;

    // Locations and directions are local to the instrument mount, in centimeters.
    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector NeedleCenter = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector NeedleAxis = FVector::UpVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    double NeedleSweepDegrees = 211.0;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector NeedleTipOffsetCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    double NeedleWidthCm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    TObjectPtr<UMaterialInterface> NeedleMaterial;

    // Linear scales move the pointer from minimum to maximum without rotating it.
    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector NeedleTravelCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    double MaxSpeedKph = 160.0;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector OdometerCenter = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector OdometerNormal = FVector::UpVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector OdometerUp = FVector::ForwardVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    double OdometerDigitSpacingCm = 0.478;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    double OdometerGlyphHeightCm = 0.46;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    int32 OdometerDigitCount = 6;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    int32 OdometerUnitsPerKilometre = 10;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FColor OdometerInkColor = FColor(13, 15, 17);

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector DigitalSpeedCenter = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector DigitalSpeedNormal = FVector::UpVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector DigitalSpeedUp = FVector::ForwardVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    double DigitalSpeedGlyphHeightCm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FColor DigitalSpeedInkColor = FColor(13, 15, 17);

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector DigitalFuelCenter = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector DigitalFuelNormal = FVector::UpVector;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector DigitalFuelUp = FVector::ForwardVector;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    double DigitalFuelGlyphHeightCm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FColor DigitalFuelInkColor = FColor(13, 15, 17);

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    TObjectPtr<UStaticMesh> FuelNeedle;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector FuelNeedleCenter = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FVector FuelNeedleAxis = FVector::UpVector;

    // The separate needle mesh is authored in the empty-tank pose.
    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    double FuelNeedleSweepDegrees = 0.0;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector FuelNeedleTipOffsetCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    double FuelNeedleWidthCm = 0.0;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    TObjectPtr<UMaterialInterface> FuelNeedleMaterial;

    UPROPERTY(EditAnywhere, Category = "Instruments")
    FVector FuelNeedleTravelCm = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    FName FuelLampSlot;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    TObjectPtr<UMaterialInterface> FuelLampMaterial;

    // Each segment has a unique slot on the instrument mount. Order the slots from E to F.
    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    TArray<FName> FuelBarSlots;

    // Optional float thresholds in the same order as the fuel bar slots.
    // Leave empty for equal intervals across the tank.
    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    TArray<float> FuelBarStartLitres;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Instruments")
    TObjectPtr<UMaterialInterface> FuelBarMaterial;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Fuel")
    double FuelCapacityLitres = 13.5;

    // Zero omits a low-fuel warning when the real cluster has none.
    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Fuel")
    double LowFuelWarningLitres = 4.0;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Fuel")
    double EconomyKmPerLitre = 35.0;

    UPROPERTY(EditAnywhere, Category = "Two-Wheeler Fuel")
    double IdleLitresPerHour = 0.35;
};

struct FRanwarBulletInstrumentState
{
    static constexpr double CapacityLitres = 13.5;
    static constexpr double LowFuelLitres = 4.0;
    static constexpr double FuelDensityKgPerLitre = 0.745;

    double FuelLitres = CapacityLitres;
    double DistanceMetres = 0.0;
    double SpeedKph = 0.0;
    double TankCapacityLitres = CapacityLitres;
    double WarningLitres = LowFuelLitres;
    double EconomyKmPerLitre = 35.0;
    double IdleLitresPerHour = 0.35;

    void ConfigureFuel(const FRanwarBulletInstrumentProfile& Profile);
    void Advance(double DeltaSeconds, double MotionSeconds, double MeasuredTravelCm, bool bEngineRunning);
    int32 OdometerReading(int32 UnitsPerKm, int32 Digits) const;
    int32 OdometerTenths() const { return OdometerReading(10, 6); }
    bool HasFuel() const { return FuelLitres > 0.0; }
    bool IsLowFuel() const { return WarningLitres > 0.0 && FuelLitres <= WarningLitres; }
};

UCLASS()
class URanwarBulletInstruments : public UActorComponent
{
    GENERATED_BODY()

public:
    void Configure(UStaticMeshComponent& Mount, const FRanwarBulletInstrumentProfile* Profile,
        bool bTrackWithoutSpeedDisplay = false);
    void Advance(double DeltaSeconds, double MotionSeconds, double MeasuredTravelCm, bool bEngineRunning);
    void SetIgnition(bool bPowered);
    void Refill();

    bool IsEquipped() const { return ConfiguredMount != nullptr; }
    double GetDisplayedDistanceKm() const;
    int32 GetOdometerDecimalPlaces() const;
    const FRanwarBulletInstrumentState& GetState() const { return Readings; }

private:
    void ClearVisuals();
    void RefreshDisplay();

    UPROPERTY(Transient)
    TObjectPtr<UStaticMeshComponent> ConfiguredMount;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> ConfiguredMesh;

    UPROPERTY(Transient)
    TObjectPtr<UMeshComponent> NeedleMesh;

    UPROPERTY(Transient)
    TObjectPtr<UMeshComponent> FuelNeedleMesh;

    UPROPERTY(Transient)
    TObjectPtr<UTextRenderComponent> DigitalSpeedText;

    UPROPERTY(Transient)
    TObjectPtr<UTextRenderComponent> DigitalFuelText;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UTextRenderComponent>> DigitMeshes;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> FuelLamp;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> OriginalFuelLampOverride;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInstanceDynamic>> FuelBars;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UMaterialInterface>> OriginalFuelBarOverrides;

    const FRanwarBulletInstrumentProfile* ConfiguredProfile = nullptr;
    FRanwarBulletInstrumentState Readings;
    FVector NeedleCenter = FVector::ZeroVector;
    FVector NeedleTravel = FVector::ZeroVector;
    FVector NeedleAxis = FVector::UpVector;
    double NeedleSweepDegrees = 211.0;
    double MaxSpeedKph = 160.0;
    FVector FuelNeedleCenter = FVector::ZeroVector;
    FVector FuelNeedleTravel = FVector::ZeroVector;
    FVector FuelNeedleAxis = FVector::UpVector;
    double FuelNeedleSweepDegrees = 0.0;
    int32 OdometerUnitsPerKilometre = 10;
    int32 LastOdometerReading = INDEX_NONE;
    int32 LastDigitalSpeed = INDEX_NONE;
    int32 LastDigitalFuel = INDEX_NONE;
    int32 LastFuelBarCount = INDEX_NONE;
    int32 FuelLampIndex = INDEX_NONE;
    TArray<int32> FuelBarIndices;
    TArray<float> FuelBarStartLitres;
    bool bIgnition = false;
    bool bFuelLampOn = false;
};

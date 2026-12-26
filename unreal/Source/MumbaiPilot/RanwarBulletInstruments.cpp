#include "RanwarBulletInstruments.h"

#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/RotationMatrix.h"
#include "ProceduralMeshComponent.h"

namespace
{
    constexpr double IdleSpeedKph = 0.5;
    constexpr double InkClearanceCm = 0.015;
    const FName GlowParameter(TEXT("LampGlow"));

    bool ValidNeedle(const UStaticMesh* Mesh, const FVector& Center, const FVector& Axis, double Sweep,
        const FVector& Tip, double Width, UMaterialInterface* Material, const FVector& Travel)
    {
        const bool bProcedural = Material && !Tip.ContainsNaN() && !Axis.Cross(Tip).IsNearlyZero()
            && FMath::IsFinite(Width) && Width > 0.0;
        return (Mesh || bProcedural) && !Center.ContainsNaN() && Axis.IsNormalized() && !Travel.ContainsNaN()
            && FMath::IsFinite(Sweep) && FMath::Abs(Sweep) <= 360.0
            && (!Travel.IsNearlyZero() || !FMath::IsNearlyZero(Sweep));
    }

    bool ValidDisplay(const FVector& Center, const FVector& Normal, const FVector& Up, double Height)
    {
        return !Center.ContainsNaN() && !Normal.ContainsNaN() && !Up.ContainsNaN()
            && Normal.IsNormalized() && Up.IsNormalized() && FMath::Abs(Up | Normal) < 0.01
            && FMath::IsFinite(Height) && Height > 0.0;
    }

    UMeshComponent* MountInstrumentNeedle(AActor* Owner, UStaticMeshComponent& Mount,
        UStaticMesh* Mesh, const FVector& Center, const FVector& Axis, const FVector& Tip,
        double Width, UMaterialInterface* Material)
    {
        UMeshComponent* Pointer;
        if (Mesh)
        {
            UStaticMeshComponent* StaticPointer = NewObject<UStaticMeshComponent>(Owner);
            StaticPointer->SetStaticMesh(Mesh);
            Pointer = StaticPointer;
        }
        else
        {
            UProceduralMeshComponent* ProceduralPointer = NewObject<UProceduralMeshComponent>(Owner);
            const FVector Side = Axis.Cross(Tip).GetSafeNormal() * (Width * 0.5);
            const TArray<FVector> Vertices = {Side, -Side, Tip - Side * 0.16, Tip + Side * 0.16};
            const TArray<FVector> Normals = {Axis, Axis, Axis, Axis};
            const TArray<FVector2D> UV = {{0, 0}, {1, 0}, {1, 1}, {0, 1}};
            ProceduralPointer->CreateMeshSection_LinearColor(0, Vertices, {0, 1, 2, 0, 2, 3}, Normals,
                UV, {}, {}, false);
            ProceduralPointer->SetMaterial(0, Material);
            Pointer = ProceduralPointer;
        }
        Pointer->SetupAttachment(&Mount);
        Pointer->SetRelativeLocation(Center);
        Pointer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Pointer->SetCanEverAffectNavigation(false);
        Pointer->SetCastShadow(false);
        Pointer->RegisterComponent();
        return Pointer;
    }

    UTextRenderComponent* MountInstrumentText(AActor* Owner, UStaticMeshComponent& Mount,
        const FVector& Center, const FQuat& Orientation, double Height, const FColor& Color)
    {
        UTextRenderComponent* Ink = NewObject<UTextRenderComponent>(Owner);
        Ink->SetupAttachment(&Mount);
        Ink->SetRelativeLocationAndRotation(Center + Orientation.GetAxisX() * InkClearanceCm, Orientation);
        Ink->SetHorizontalAlignment(EHTA_Center);
        Ink->SetVerticalAlignment(EVRTA_TextCenter);
        Ink->SetText(FText::GetEmpty());
        Ink->SetTextRenderColor(Color);
        Ink->SetWorldSize(static_cast<float>(Height));
        Ink->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Ink->SetCanEverAffectNavigation(false);
        Ink->SetCastShadow(false);
        Ink->RegisterComponent();
        return Ink;
    }
}

void FRanwarBulletInstrumentState::ConfigureFuel(const FRanwarBulletInstrumentProfile& Profile)
{
    TankCapacityLitres = FMath::IsFinite(Profile.FuelCapacityLitres) && Profile.FuelCapacityLitres > 0.0
        ? Profile.FuelCapacityLitres : CapacityLitres;
    WarningLitres = FMath::IsFinite(Profile.LowFuelWarningLitres)
        ? FMath::Clamp(Profile.LowFuelWarningLitres, 0.0, TankCapacityLitres) : 0.0;
    EconomyKmPerLitre = FMath::IsFinite(Profile.EconomyKmPerLitre) && Profile.EconomyKmPerLitre > 0.0
        ? Profile.EconomyKmPerLitre : 35.0;
    IdleLitresPerHour = FMath::IsFinite(Profile.IdleLitresPerHour)
        ? FMath::Max(Profile.IdleLitresPerHour, 0.0) : 0.35;
    FuelLitres = TankCapacityLitres;
}

void FRanwarBulletInstrumentState::Advance(double DeltaSeconds, double MotionSeconds, double MeasuredTravelCm,
    bool bEngineRunning)
{
    const double RollingCm = FMath::Abs(MeasuredTravelCm);
    const double MeasuredKph = MotionSeconds > UE_SMALL_NUMBER ? RollingCm * 0.036 / MotionSeconds : 0.0;
    DistanceMetres += RollingCm * 0.01;
    SpeedKph = FMath::FInterpTo(SpeedKph, MeasuredKph, FMath::Min(DeltaSeconds, 0.1), 12.0);
    if (SpeedKph < 0.05 && MeasuredKph == 0.0)
    {
        SpeedKph = 0.0;
    }
    if (bEngineRunning)
    {
        const double UsedLitres = MeasuredKph > IdleSpeedKph
            ? RollingCm / (100000.0 * EconomyKmPerLitre) : IdleLitresPerHour * DeltaSeconds / 3600.0;
        const double RemainingLitres = FuelLitres - UsedLitres;
        FuelLitres = RemainingLitres <= UE_DOUBLE_SMALL_NUMBER ? 0.0 : RemainingLitres;
    }
}

int32 FRanwarBulletInstrumentState::OdometerReading(int32 UnitsPerKm, int32 Digits) const
{
    constexpr int32 CounterLimits[] = {1, 10, 100, 1000, 10000, 100000, 1000000, 10000000, 100000000};
    const int32 Limit = CounterLimits[FMath::Clamp(Digits, 0, 8)];
    const double Units = DistanceMetres * (0.001 * UnitsPerKm);
    return static_cast<int32>(FMath::FloorToInt64(Units) % Limit);
}

void URanwarBulletInstruments::Configure(UStaticMeshComponent& Mount, const FRanwarBulletInstrumentProfile* Profile,
    bool bTrackWithoutSpeedDisplay)
{
    UStaticMesh* MountAsset = Mount.GetStaticMesh();
    if (ConfiguredMount == &Mount && Profile == ConfiguredProfile && MountAsset == ConfiguredMesh)
    {
        return;
    }
    ClearVisuals();
    Readings = FRanwarBulletInstrumentState{};
    if (!MountAsset || !Profile || !FMath::IsFinite(Profile->MaxSpeedKph) || Profile->MaxSpeedKph <= 0.0)
    {
        return;
    }
    const bool bAnalogSpeed = ValidNeedle(Profile->Needle, Profile->NeedleCenter, Profile->NeedleAxis,
        Profile->NeedleSweepDegrees, Profile->NeedleTipOffsetCm, Profile->NeedleWidthCm,
        Profile->NeedleMaterial, Profile->NeedleTravelCm);
    const bool bDigitalSpeed = ValidDisplay(Profile->DigitalSpeedCenter, Profile->DigitalSpeedNormal,
        Profile->DigitalSpeedUp, Profile->DigitalSpeedGlyphHeightCm);
    if (!bAnalogSpeed && !bDigitalSpeed && !bTrackWithoutSpeedDisplay)
    {
        return;
    }

    AActor* Owner = GetOwner();
    ConfiguredMount = &Mount;
    ConfiguredMesh = MountAsset;
    ConfiguredProfile = Profile;
    Readings.ConfigureFuel(*Profile);
    MaxSpeedKph = Profile->MaxSpeedKph;
    if (bAnalogSpeed)
    {
        NeedleCenter = Profile->NeedleCenter;
        NeedleTravel = Profile->NeedleTravelCm;
        NeedleAxis = Profile->NeedleAxis;
        NeedleSweepDegrees = NeedleTravel.IsNearlyZero() ? Profile->NeedleSweepDegrees : 0.0;
        NeedleMesh = MountInstrumentNeedle(Owner, Mount, Profile->Needle, NeedleCenter,
            NeedleAxis, Profile->NeedleTipOffsetCm, Profile->NeedleWidthCm, Profile->NeedleMaterial);
        NeedleMesh->ComponentTags.Add(TEXT("RanwarSpeedNeedle"));
    }
    if (bDigitalSpeed)
    {
        const FQuat Rotation = FRotationMatrix::MakeFromXZ(Profile->DigitalSpeedNormal, Profile->DigitalSpeedUp).ToQuat();
        DigitalSpeedText = MountInstrumentText(Owner, Mount, Profile->DigitalSpeedCenter, Rotation,
            Profile->DigitalSpeedGlyphHeightCm, Profile->DigitalSpeedInkColor);
        DigitalSpeedText->ComponentTags.Add(TEXT("RanwarDigitalSpeed"));
    }
    if (ValidDisplay(Profile->DigitalFuelCenter, Profile->DigitalFuelNormal,
        Profile->DigitalFuelUp, Profile->DigitalFuelGlyphHeightCm))
    {
        const FQuat Rotation = FRotationMatrix::MakeFromXZ(Profile->DigitalFuelNormal, Profile->DigitalFuelUp).ToQuat();
        DigitalFuelText = MountInstrumentText(Owner, Mount, Profile->DigitalFuelCenter, Rotation,
            Profile->DigitalFuelGlyphHeightCm, Profile->DigitalFuelInkColor);
        DigitalFuelText->ComponentTags.Add(TEXT("RanwarDigitalFuel"));
    }
    if (ValidNeedle(Profile->FuelNeedle, Profile->FuelNeedleCenter, Profile->FuelNeedleAxis,
        Profile->FuelNeedleSweepDegrees, Profile->FuelNeedleTipOffsetCm, Profile->FuelNeedleWidthCm,
        Profile->FuelNeedleMaterial, Profile->FuelNeedleTravelCm))
    {
        FuelNeedleCenter = Profile->FuelNeedleCenter;
        FuelNeedleTravel = Profile->FuelNeedleTravelCm;
        FuelNeedleAxis = Profile->FuelNeedleAxis;
        FuelNeedleSweepDegrees = FuelNeedleTravel.IsNearlyZero() ? Profile->FuelNeedleSweepDegrees : 0.0;
        FuelNeedleMesh = MountInstrumentNeedle(Owner, Mount, Profile->FuelNeedle, FuelNeedleCenter,
            FuelNeedleAxis, Profile->FuelNeedleTipOffsetCm, Profile->FuelNeedleWidthCm, Profile->FuelNeedleMaterial);
        FuelNeedleMesh->ComponentTags.Add(TEXT("RanwarFuelNeedle"));
    }

    const int32 DigitCount = FMath::Clamp(Profile->OdometerDigitCount, 0, 8);
    OdometerUnitsPerKilometre = Profile->OdometerUnitsPerKilometre == 1 ? 1 : 10;
    if (DigitCount > 0 && Profile->OdometerDigitSpacingCm > 0.0
        && ValidDisplay(Profile->OdometerCenter, Profile->OdometerNormal, Profile->OdometerUp, Profile->OdometerGlyphHeightCm))
    {
        const FQuat Rotation = FRotationMatrix::MakeFromXZ(Profile->OdometerNormal, Profile->OdometerUp).ToQuat();
        // TextRender writes in negative local Y on a plane facing positive local X.
        const FVector Right = -Rotation.GetAxisY();
        for (int32 Digit = 0; Digit < DigitCount; ++Digit)
        {
            const double Offset = (Digit - (DigitCount - 1) * 0.5) * Profile->OdometerDigitSpacingCm;
            DigitMeshes.Add(MountInstrumentText(Owner, Mount, Profile->OdometerCenter + Right * Offset, Rotation,
                Profile->OdometerGlyphHeightCm, Profile->OdometerInkColor));
        }
    }

    FuelLampIndex = Mount.GetMaterialIndex(Profile->FuelLampSlot);
    if (FuelLampIndex != INDEX_NONE && Profile->FuelLampMaterial)
    {
        OriginalFuelLampOverride = Mount.OverrideMaterials.IsValidIndex(FuelLampIndex)
            ? Mount.OverrideMaterials[FuelLampIndex].Get() : nullptr;
        FuelLamp = Mount.CreateDynamicMaterialInstance(FuelLampIndex, Profile->FuelLampMaterial);
        if (FuelLamp)
        {
            FuelLamp->SetScalarParameterValue(GlowParameter, 0.0f);
        }
    }
    if (Profile->FuelBarMaterial && Profile->FuelBarSlots.Num() <= 12)
    {
        for (const FName Slot : Profile->FuelBarSlots)
        {
            const int32 Index = Mount.GetMaterialIndex(Slot);
            if (Index == INDEX_NONE || Index == FuelLampIndex || FuelBarIndices.Contains(Index))
            {
                continue;
            }
            UMaterialInterface* Previous = Mount.OverrideMaterials.IsValidIndex(Index)
                ? Mount.OverrideMaterials[Index].Get() : nullptr;
            if (UMaterialInstanceDynamic* Segment = Mount.CreateDynamicMaterialInstance(Index, Profile->FuelBarMaterial))
            {
                FuelBarIndices.Add(Index);
                OriginalFuelBarOverrides.Add(Previous);
                FuelBars.Add(Segment);
            }
        }
        if (FuelBars.Num() == Profile->FuelBarSlots.Num() && FuelBars.Num() == Profile->FuelBarStartLitres.Num())
        {
            double Previous = 0.0;
            for (float Threshold : Profile->FuelBarStartLitres)
            {
                if (!(Threshold > Previous && Threshold <= Readings.TankCapacityLitres))
                {
                    FuelBarStartLitres.Reset();
                    break;
                }
                FuelBarStartLitres.Add(Threshold);
                Previous = Threshold;
            }
        }
    }
    RefreshDisplay();
}

void URanwarBulletInstruments::ClearVisuals()
{
    for (UMeshComponent* Pointer : {NeedleMesh.Get(), FuelNeedleMesh.Get()})
    {
        if (Pointer)
        {
            Pointer->DestroyComponent();
        }
    }
    NeedleMesh = nullptr;
    FuelNeedleMesh = nullptr;
    if (DigitalSpeedText)
    {
        DigitalSpeedText->DestroyComponent();
        DigitalSpeedText = nullptr;
    }
    if (DigitalFuelText)
    {
        DigitalFuelText->DestroyComponent();
        DigitalFuelText = nullptr;
    }
    for (UTextRenderComponent* Digit : DigitMeshes)
    {
        Digit->DestroyComponent();
    }
    DigitMeshes.Reset();
    if (ConfiguredMount)
    {
        if (FuelLamp && ConfiguredMount->GetMaterial(FuelLampIndex) == FuelLamp)
        {
            ConfiguredMount->SetMaterial(FuelLampIndex, OriginalFuelLampOverride);
        }
        for (int32 Segment = 0; Segment < FuelBars.Num(); ++Segment)
        {
            const int32 Index = FuelBarIndices[Segment];
            if (ConfiguredMount->GetMaterial(Index) == FuelBars[Segment])
            {
                ConfiguredMount->SetMaterial(Index, OriginalFuelBarOverrides[Segment]);
            }
        }
    }
    FuelBars.Reset();
    FuelBarIndices.Reset();
    FuelBarStartLitres.Reset();
    OriginalFuelBarOverrides.Reset();
    FuelLamp = nullptr;
    OriginalFuelLampOverride = nullptr;
    FuelLampIndex = INDEX_NONE;
    LastOdometerReading = LastDigitalSpeed = LastDigitalFuel = LastFuelBarCount = INDEX_NONE;
    ConfiguredProfile = nullptr;
    ConfiguredMesh = nullptr;
    ConfiguredMount = nullptr;
    bIgnition = bFuelLampOn = false;
}

void URanwarBulletInstruments::Advance(double DeltaSeconds, double MotionSeconds, double MeasuredTravelCm,
    bool bEngineRunning)
{
    Readings.Advance(DeltaSeconds, MotionSeconds, MeasuredTravelCm, bEngineRunning);
    RefreshDisplay();
}

void URanwarBulletInstruments::SetIgnition(bool bPowered)
{
    bIgnition = bPowered;
    if (!bIgnition)
    {
        Readings.SpeedKph = 0.0;
    }
    RefreshDisplay();
}

void URanwarBulletInstruments::Refill()
{
    Readings.FuelLitres = Readings.TankCapacityLitres;
    RefreshDisplay();
}

double URanwarBulletInstruments::GetDisplayedDistanceKm() const
{
    return DigitMeshes.IsEmpty() ? FMath::FloorToDouble(Readings.DistanceMetres * 0.01) * 0.1
        : static_cast<double>(Readings.OdometerReading(OdometerUnitsPerKilometre, DigitMeshes.Num())) / OdometerUnitsPerKilometre;
}

int32 URanwarBulletInstruments::GetOdometerDecimalPlaces() const
{
    return !DigitMeshes.IsEmpty() && OdometerUnitsPerKilometre == 1 ? 0 : 1;
}

void URanwarBulletInstruments::RefreshDisplay()
{
    if (!IsEquipped())
    {
        return;
    }
    const double SpeedFraction = FMath::Clamp(Readings.SpeedKph / MaxSpeedKph, 0.0, 1.0);
    if (NeedleMesh)
    {
        NeedleMesh->SetRelativeLocationAndRotation(NeedleCenter + NeedleTravel * SpeedFraction,
            FQuat(NeedleAxis, FMath::DegreesToRadians(NeedleSweepDegrees * SpeedFraction)));
    }
    if (DigitalSpeedText)
    {
        const int32 Speed = bIgnition ? FMath::RoundToInt(FMath::Min(Readings.SpeedKph, MaxSpeedKph)) : INDEX_NONE;
        if (Speed != LastDigitalSpeed)
        {
            DigitalSpeedText->SetText(Speed == INDEX_NONE ? FText::GetEmpty() : FText::FromString(FString::FromInt(Speed)));
            LastDigitalSpeed = Speed;
        }
    }
    const int32 DigitCount = DigitMeshes.Num();
    if (DigitCount > 0)
    {
        const int32 Meter = Readings.OdometerReading(OdometerUnitsPerKilometre, DigitCount);
        if (Meter != LastOdometerReading)
        {
            FString Digits = FString::FromInt(Meter);
            Digits = FString::ChrN(DigitCount - Digits.Len(), TEXT('0')) + Digits;
            for (int32 Index = 0; Index < DigitCount; ++Index)
            {
                DigitMeshes[Index]->SetText(FText::FromString(Digits.Mid(Index, 1)));
            }
            LastOdometerReading = Meter;
        }
    }
    const double FuelFraction = bIgnition ? FMath::Clamp(Readings.FuelLitres / Readings.TankCapacityLitres, 0.0, 1.0) : 0.0;
    if (FuelNeedleMesh)
    {
        FuelNeedleMesh->SetRelativeLocationAndRotation(FuelNeedleCenter + FuelNeedleTravel * FuelFraction,
            FQuat(FuelNeedleAxis, FMath::DegreesToRadians(FuelNeedleSweepDegrees * FuelFraction)));
    }
    if (DigitalFuelText)
    {
        const int32 Percent = bIgnition ? FMath::RoundToInt(FuelFraction * 100.0) : INDEX_NONE;
        if (Percent != LastDigitalFuel)
        {
            DigitalFuelText->SetText(Percent == INDEX_NONE ? FText::GetEmpty()
                : FText::FromString(FString::Printf(TEXT("%d%%"), Percent)));
            LastDigitalFuel = Percent;
        }
    }
    int32 LitBars = FMath::CeilToInt(FuelFraction * FuelBars.Num());
    if (bIgnition && !FuelBarStartLitres.IsEmpty())
    {
        LitBars = 0;
        for (float Threshold : FuelBarStartLitres)
        {
            if (Readings.FuelLitres + UE_KINDA_SMALL_NUMBER < Threshold)
            {
                break;
            }
            ++LitBars;
        }
    }
    if (LitBars != LastFuelBarCount)
    {
        for (int32 Segment = 0; Segment < FuelBars.Num(); ++Segment)
        {
            FuelBars[Segment]->SetScalarParameterValue(GlowParameter, Segment < LitBars ? 1.0f : 0.0f);
        }
        LastFuelBarCount = LitBars;
    }
    const bool bWarning = bIgnition && Readings.IsLowFuel();
    if (FuelLamp && bWarning != bFuelLampOn)
    {
        FuelLamp->SetScalarParameterValue(GlowParameter, bWarning ? 1.0f : 0.0f);
        bFuelLampOn = bWarning;
    }
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBulletInstrumentStateTest, "AamchiMumbai.Ranwar.BulletInstruments",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarBulletInstrumentStateTest::RunTest(const FString&)
{
    FRanwarBulletInstrumentState State;
    TestEqual(TEXT("The Bullet starts with a full nominal tank"), State.FuelLitres, 13.5);
    State.Advance(1.0, 1.0, 1000.0, true);
    TestEqual(TEXT("Distance comes from actual front wheel travel in metres"), State.DistanceMetres, 10.0);
    TestEqual(TEXT("Ten metres per second reads 36 km/h"), State.SpeedKph, 36.0);
    TestEqual(TEXT("Distance below one tenth of a kilometre leaves the drum stationary"), State.OdometerTenths(), 0);
    State.Advance(9.0, 9.0, 9000.0, true);
    TestEqual(TEXT("The tenth advances after one hundred metres"), State.OdometerTenths(), 1);
    TestTrue(TEXT("A tenth of a kilometre consumes the tuned distance fuel"), FMath::IsNearlyEqual(
        State.FuelLitres, 13.5 - 0.1 / State.EconomyKmPerLitre));
    const double BeforeIdle = State.FuelLitres;
    State.Advance(60.0, 60.0, 0.0, true);
    TestTrue(TEXT("Running at a standstill consumes idle fuel"), State.FuelLitres < BeforeIdle);
    const double AfterIdle = State.FuelLitres;
    State.Advance(60.0, 60.0, 0.0, false);
    TestEqual(TEXT("Leaving the Bullet parked does not consume fuel"), State.FuelLitres, AfterIdle);
    TestEqual(TEXT("Engine-off parking leaves the odometer unchanged"), State.OdometerTenths(), 1);
    State.FuelLitres = 4.01;
    TestFalse(TEXT("Low fuel is off above the nominal trigger"), State.IsLowFuel());
    State.FuelLitres = 4.0;
    TestTrue(TEXT("Low fuel switches on at the nominal trigger"), State.IsLowFuel());
    State.FuelLitres = 0.01;
    State.Advance(60.0, 60.0, 35000.0, true);
    TestEqual(TEXT("Fuel stops at zero"), State.FuelLitres, 0.0);
    TestFalse(TEXT("An empty tank cannot power the engine"), State.HasFuel());
    State.DistanceMetres = 100000000.0;
    TestEqual(TEXT("Six odometer drums wrap after 99999.9 km"), State.OdometerTenths(), 0);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarTwoWheelerInstrumentStateTest, "AamchiMumbai.Ranwar.TwoWheelerInstruments",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarTwoWheelerInstrumentStateTest::RunTest(const FString&)
{
    FRanwarBulletInstrumentProfile Profile;
    Profile.FuelCapacityLitres = 5.3;
    Profile.LowFuelWarningLitres = 0.0;
    Profile.EconomyKmPerLitre = 48.0;
    Profile.IdleLitresPerHour = 0.24;
    FRanwarBulletInstrumentState State;
    State.ConfigureFuel(Profile);
    TestEqual(TEXT("The instrument profile sets the starting fuel capacity"), State.FuelLitres, 5.3);
    State.Advance(1.0, 1.0, 99900.0, true);
    TestEqual(TEXT("A whole-kilometre drum remains still until the first kilometre"), State.OdometerReading(1, 5), 0);
    TestEqual(TEXT("A tenths drum shows the same distance at its own resolution"), State.OdometerReading(10, 6), 9);
    State.Advance(1.0, 1.0, 100.0, true);
    TestEqual(TEXT("The whole-kilometre drum advances at exactly one kilometre"), State.OdometerReading(1, 5), 1);
    TestTrue(TEXT("Distance uses the model's economy"), FMath::IsNearlyEqual(State.FuelLitres, 5.3 - 1.0 / 48.0));
    State.Advance(600.0, 0.1, 0.0, true);
    TestTrue(TEXT("Stationary fuel consumption uses actual ignition time"),
        FMath::IsNearlyEqual(State.FuelLitres, 5.3 - 1.0 / 48.0 - 0.04));
    State.FuelLitres = 0.0;
    TestFalse(TEXT("A tank without a warning specification never shows a low-fuel lamp"), State.IsLowFuel());
    return true;
}
#endif

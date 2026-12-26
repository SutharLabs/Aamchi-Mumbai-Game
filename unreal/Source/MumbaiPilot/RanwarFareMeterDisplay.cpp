#include "RanwarFareMeterDisplay.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "Math/RotationMatrix.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
    constexpr double DigitAdvance = 0.68;
    constexpr double PunctuationAdvance = 0.23;
    constexpr double CubeSideCentimetres = 100.0;
    constexpr uint8 DigitMasks[] = {
        0b0111111, 0b0000110, 0b1011011, 0b1001111, 0b1100110,
        0b1101101, 0b1111101, 0b0000111, 0b1111111, 0b1101111,
    };

    const FVector2D SegmentOffsets[] = {
        {0.0, 0.46}, {0.245, 0.235}, {0.245, -0.235},
        {0.0, -0.46}, {-0.245, -0.235}, {-0.245, 0.235}, {0.0, 0.0},
    };

    struct FReadout
    {
        FVector2D Centre;
        double DigitHeight;
        double WindowWidth;
    };

    struct FDisplayLayout
    {
        FVector Origin;
        FQuat Rotation;
        double Outset;
        FReadout Fare;
        FReadout Auxiliary;
        FReadout Third;
    };

    FDisplayLayout LayoutForVehicle(bool bRickshaw)
    {
        if (!bRickshaw)
        {
            return {
                {66.0, -13.0, 111.7}, FQuat::Identity, 2.76,
                {{-3.8, 0.8}, 1.4, 6.3}, {{2.3, 0.8}, 1.2, 4.7}, {{5.7, 0.8}, 1.2, 1.3},
            };
        }

        // Match the authored case. Godot (right, up, into the cabin) is Unreal (+Y, +Z, -X).
        constexpr double Yaw = 0.105;
        constexpr double Pitch = -0.06;
        const FVector Right(FMath::Sin(Yaw), FMath::Cos(Yaw), 0.0);
        const FVector Up(-FMath::Cos(Yaw) * FMath::Sin(Pitch),
            FMath::Sin(Yaw) * FMath::Sin(Pitch), FMath::Cos(Pitch));
        return {
            {82.3, -35.9, 107.6}, FRotationMatrix::MakeFromYZ(Right, Up).ToQuat(), 3.79,
            {{0.0, 2.8}, 2.5, 9.9}, {{-2.7, 0.1}, 1.3, 4.9}, {{2.7, 0.1}, 1.3, 4.9},
        };
    }

    bool IsPunctuation(TCHAR Character)
    {
        return Character == TEXT('.') || Character == TEXT(':');
    }

    void AppendSegment(TArray<FTransform>& Instances, const FDisplayLayout& Layout, const FVector2D& Position,
        const FVector2D& Size)
    {
        const FVector LocalPosition(-Layout.Outset, Position.X, Position.Y);
        const FVector SizeCm(0.04, Size.X, Size.Y);
        Instances.Emplace(Layout.Rotation, Layout.Origin + Layout.Rotation.RotateVector(LocalPosition),
            SizeCm / CubeSideCentimetres);
    }

    void AppendReadout(TArray<FTransform>& Instances, const FDisplayLayout& Layout, const FReadout& Readout,
        const FString& Reading)
    {
        if (Reading.IsEmpty())
        {
            return;
        }

        double Width = 0.0;
        for (const TCHAR Character : Reading)
        {
            Width += IsPunctuation(Character) ? PunctuationAdvance : DigitAdvance;
        }
        const double Height = FMath::Min(Readout.DigitHeight, 0.94 * Readout.WindowWidth / Width);
        FVector2D Cursor = Readout.Centre - FVector2D(0.5 * Width * Height, 0.0);
        for (const TCHAR Character : Reading)
        {
            if (IsPunctuation(Character))
            {
                const bool bColon = Character == TEXT(':');
                const FVector2D DotSize(0.085 * Height, 0.085 * Height);
                const double DotHeight = bColon ? 0.21 : 0.46;
                AppendSegment(Instances, Layout, Cursor + FVector2D(0.08, -DotHeight) * Height, DotSize);
                if (bColon)
                {
                    AppendSegment(Instances, Layout, Cursor + FVector2D(0.08, DotHeight) * Height, DotSize);
                }
                Cursor.X += PunctuationAdvance * Height;
                continue;
            }

            const uint8 Mask = Character == TEXT('-') ? 0b1000000 : DigitMasks[Character - TEXT('0')];
            const FVector2D DigitCentre = Cursor + FVector2D(DigitAdvance * 0.5 * Height, 0.0);
            for (int32 Segment = 0; Segment < UE_ARRAY_COUNT(SegmentOffsets); ++Segment)
            {
                if (Mask & (1 << Segment))
                {
                    const FVector2D Size = Segment % 3 == 0 ? FVector2D(0.40, 0.07) : FVector2D(0.074, 0.35);
                    AppendSegment(Instances, Layout, DigitCentre + SegmentOffsets[Segment] * Height, Size * Height);
                }
            }
            Cursor.X += DigitAdvance * Height;
        }
    }

    FString DecimalReading(int64 Hundredths)
    {
        const int32 Value = static_cast<int32>(FMath::Clamp<int64>(Hundredths, 0, 999999));
        return FString::Printf(TEXT("%d.%02d"), Value / 100, Value % 100);
    }

    FString WaitingReading(double WaitingSeconds)
    {
        const int32 Seconds = FMath::IsFinite(WaitingSeconds)
            ? FMath::FloorToInt32(FMath::Clamp(WaitingSeconds, 0.0, 5999.0)) : 0;
        return FString::Printf(TEXT("%02d:%02d"), Seconds / 60, Seconds % 60);
    }
}

URanwarFareMeterDisplayComponent::URanwarFareMeterDisplayComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
    SegmentMesh = Cube.Object;
}

void URanwarFareMeterDisplayComponent::Configure(UStaticMeshComponent& Body, bool bRickshaw, bool bStockTaxiBody)
{
    const UStaticMesh* Mesh = Body.GetStaticMesh();
    const TCHAR* ExpectedBody = bRickshaw ? TEXT("/Game/Ranwar/Vehicles/Rickshaw.Rickshaw")
        : TEXT("/Game/Ranwar/Vehicles/Hatchback.Hatchback");
    if (!Mesh || (!bStockTaxiBody && Mesh->GetPathName() != ExpectedBody) || Body.GetOwner() != GetOwner())
    {
        ClearDisplay();
        return;
    }
    if (HasDisplay() && Segments->GetAttachParent() == &Body && bRickshawLayout == bRickshaw)
    {
        return;
    }

    ClearDisplay();
    UMaterialInterface* Led = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ranwar/Vehicles/M_FareMeterLed.M_FareMeterLed"), nullptr, LOAD_NoWarn);
    if (!SegmentMesh || !Led)
    {
        return;
    }

    bRickshawLayout = bRickshaw;
    Segments = NewObject<UInstancedStaticMeshComponent>(GetOwner());
    Segments->SetupAttachment(&Body);
    Segments->SetMobility(EComponentMobility::Movable);
    Segments->SetStaticMesh(SegmentMesh);
    Segments->SetMaterial(0, Led);
    Segments->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
    Segments->SetCanEverAffectNavigation(false);
    Segments->SetCastShadow(false);
    Segments->SetGenerateOverlapEvents(false);
    Segments->RegisterComponent();
    SetReading(ERanwarFareDisplayMode::Available, 0, TEXT("0.00"), 0.0, false);
}

void URanwarFareMeterDisplayComponent::SetReading(ERanwarFareDisplayMode Mode, int64 FarePaise,
    const FString& Distance, double WaitingSeconds, bool bNightTariff)
{
    if (!HasDisplay())
    {
        return;
    }

    FString Fare(TEXT("----"));
    FString Auxiliary = bRickshawLayout ? FString() : Distance;
    FString Third = bRickshawLayout ? Distance : FString();
    if (Mode != ERanwarFareDisplayMode::Available)
    {
        Fare = DecimalReading(FarePaise);
        if (bRickshawLayout)
        {
            Auxiliary = WaitingReading(WaitingSeconds);
        }
        else
        {
            Third = bNightTariff ? TEXT("2") : TEXT("1");
        }
    }

    if (Fare == DisplayedFare && Auxiliary == DisplayedAuxiliary && Third == DisplayedThird)
    {
        return;
    }
    DisplayedFare = MoveTemp(Fare);
    DisplayedAuxiliary = MoveTemp(Auxiliary);
    DisplayedThird = MoveTemp(Third);

    const FDisplayLayout Layout = LayoutForVehicle(bRickshawLayout);
    TArray<FTransform> Instances;
    Instances.Reserve(96);
    AppendReadout(Instances, Layout, Layout.Fare, DisplayedFare);
    AppendReadout(Instances, Layout, Layout.Auxiliary, DisplayedAuxiliary);
    AppendReadout(Instances, Layout, Layout.Third, DisplayedThird);
    Segments->ClearInstances();
    Segments->AddInstances(Instances, false, false, false);
}

bool URanwarFareMeterDisplayComponent::HasDisplay() const
{
    return IsValid(Segments);
}

int32 URanwarFareMeterDisplayComponent::GetLitSegmentCount() const
{
    return HasDisplay() ? Segments->GetInstanceCount() : 0;
}

void URanwarFareMeterDisplayComponent::OnComponentDestroyed(bool bDestroyingHierarchy)
{
    ClearDisplay();
    Super::OnComponentDestroyed(bDestroyingHierarchy);
}

void URanwarFareMeterDisplayComponent::ClearDisplay()
{
    if (HasDisplay())
    {
        Segments->DestroyComponent();
    }
    Segments = nullptr;
    DisplayedFare.Reset();
    DisplayedAuxiliary.Reset();
    DisplayedThird.Reset();
}

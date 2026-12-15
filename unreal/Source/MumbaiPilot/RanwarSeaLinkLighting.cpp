#include "RanwarSeaLinkLighting.h"

#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "RanwarEnvironment.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
    // Match append_sealink_silhouette in bandra_roads_and_shoreline_kit.py.
    // Its Blender coordinates (x, y, z) map to Unreal centimeters (100*y, 100*x, 100*z).
    constexpr double BridgeX = -115000.0;
    constexpr double BridgeY = -26000.0;
    constexpr double DeckHalfLength = 100000.0;
    constexpr double DeckHalfWidth = 500.0;
    constexpr double DeckHeight = 2280.0;
    constexpr double PylonOffset = 9800.0;

    constexpr float PeakDeckEmission = 2900.0f;
}

ARanwarSeaLinkLighting::ARanwarSeaLinkLighting()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = 0.125f;

    LightingMesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("SeaLinkFixtures"));
    SetRootComponent(LightingMesh);
    LightingMesh->SetCollisionProfileName(TEXT("NoCollision"));
    LightingMesh->SetGenerateOverlapEvents(false);
    LightingMesh->SetCastShadow(false);
    LightingMesh->SetReceivesDecals(false);
    LightingMesh->bAffectDynamicIndirectLighting = false;
    LightingMesh->bAffectDistanceFieldLighting = false;

    static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> Material(
        TEXT("/Game/ModelLibrary/RanwarNightLighting/M_RanwarSeaLinkNight.M_RanwarSeaLinkNight"));
    LightingMaterial = Material.Get();
}

void ARanwarSeaLinkLighting::BeginPlay()
{
    Super::BeginPlay();

    if (TActorIterator<ARanwarEnvironment> EnvIt(GetWorld()); EnvIt)
    {
        Environment = *EnvIt;
        AddTickPrerequisiteActor(*EnvIt);
    }
    if (!LightingMaterial || !Environment.IsValid())
    {
        SetActorTickEnabled(false);
        return;
    }

    BuildLightingMesh();
    LightingFinish = LightingMesh->CreateDynamicMaterialInstance(0, LightingMaterial);
    UpdateNightWeight();
}

void ARanwarSeaLinkLighting::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateNightWeight();
}

void ARanwarSeaLinkLighting::UpdateNightWeight()
{
    const float NightWeight = Environment.IsValid() ? Environment->GetNightLightWeight() : 0.0f;
    if (!LightingFinish || FMath::IsNearlyEqual(NightWeight, PreviousNightWeight, 0.001f))
    {
        return;
    }

    PreviousNightWeight = NightWeight;
    LightingFinish->SetScalarParameterValue(TEXT("NightWeight"), NightWeight * PeakDeckEmission);
    LightingMesh->SetVisibility(NightWeight > 0.001f);
}

void ARanwarSeaLinkLighting::BuildLightingMesh()
{
    TArray<FVector> Vertices;
    TArray<int32> Triangles;
    TArray<FLinearColor> Colors;

    const auto AddPanel = [&](const FVector& LowerLeft, const FVector& LowerRight, const FVector& UpperRight,
                              const FVector& UpperLeft, const FLinearColor& LowerColor, const FLinearColor& UpperColor)
    {
        const int32 Base = Vertices.Num();
        Vertices.Append({LowerLeft, LowerRight, UpperRight, UpperLeft});
        Triangles.Append({Base, Base + 1, Base + 2, Base, Base + 2, Base + 3});
        Colors.Append({LowerColor, LowerColor, UpperColor, UpperColor});
    };

    constexpr double LampSpacing = 2700.0;
    constexpr double LampHalfWidth = 90.0;
    const FLinearColor DeckColor(1.0f, 0.77f, 0.51f);
    for (const double Side : {-1.0, 1.0})
    {
        const double X = BridgeX + Side * (DeckHalfWidth + 20.0);
        for (double Y = BridgeY - DeckHalfLength + LampSpacing * 0.5; Y < BridgeY + DeckHalfLength; Y += LampSpacing)
        {
            AddPanel(FVector(X, Y - LampHalfWidth, DeckHeight + 5.0),
                     FVector(X, Y + LampHalfWidth, DeckHeight + 5.0),
                     FVector(X, Y + LampHalfWidth, DeckHeight + 120.0),
                     FVector(X, Y - LampHalfWidth, DeckHeight + 120.0), DeckColor, DeckColor);
        }
    }

    struct FPylonWashSample
    {
        double Height;
        float Intensity;
    };
    static constexpr FPylonWashSample LegWash[] = {
        {2260.0, 0.03f}, {3180.0, 0.22f}, {4650.0, 0.14f}, {5780.0, 0.08f}, {6900.0, 0.045f},
    };
    static constexpr FPylonWashSample TowerWash[] = {
        {6850.0, 0.045f}, {8100.0, 0.18f}, {10100.0, 0.11f}, {11700.0, 0.07f}, {12750.0, 0.02f},
    };
    const FLinearColor PylonColor(0.94f, 0.81f, 0.62f);

    // Keep the wash on the concrete faces. The taper follows the existing prism at every height.
    const auto AddPylonFace = [&](double Side, double Y, const FVector2D& Foot, const FVector2D& Head,
                                  double HalfDepth, double Bottom, double Top, TArrayView<const FPylonWashSample> Samples)
    {
        const auto Edge = [&](double Height, bool bRight)
        {
            const double Along = (Height - Bottom) / (Top - Bottom);
            const double Left = FMath::Lerp(Foot.X, Head.X, Along);
            const double Right = FMath::Lerp(Foot.Y, Head.Y, Along);
            const double Margin = (Right - Left) * 0.02;
            const double Depth = FMath::Lerp(HalfDepth, HalfDepth * 0.72, Along);
            return FVector(BridgeX + Side * (Depth + 5.0), Y + (bRight ? Right - Margin : Left + Margin), Height);
        };
        for (int32 Index = 1; Index < Samples.Num(); ++Index)
        {
            const FPylonWashSample& Lower = Samples[Index - 1];
            const FPylonWashSample& Upper = Samples[Index];
            AddPanel(Edge(Lower.Height, false), Edge(Lower.Height, true),
                     Edge(Upper.Height, true), Edge(Upper.Height, false),
                     PylonColor * Lower.Intensity, PylonColor * Upper.Intensity);
        }
    };
    for (const double Y : {BridgeY - PylonOffset, BridgeY + PylonOffset})
    {
        for (const double Side : {-1.0, 1.0})
        {
            AddPylonFace(Side, Y, FVector2D(-2000.0, -1350.0), FVector2D(-440.0, -20.0),
                         320.0, 0.0, 7000.0, LegWash);
            AddPylonFace(Side, Y, FVector2D(1350.0, 2000.0), FVector2D(20.0, 440.0),
                         320.0, 0.0, 7000.0, LegWash);
            AddPylonFace(Side, Y, FVector2D(-440.0, 440.0), FVector2D(-260.0, 260.0),
                         300.0, 6800.0, 12800.0, TowerWash);
        }
    }

    LightingMesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, {}, {}, Colors, {}, false);
}

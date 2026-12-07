#include "RanwarEnvironment.h"
#include "RanwarAstronomy.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Light.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"

namespace
{
    constexpr double MinutesPerDay = 1440.0;
    void PrepareBackdrop(UPrimitiveComponent& Component)
    {
        Component.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Component.SetGenerateOverlapEvents(false);
        Component.SetCastShadow(false);
    }

    void CaptureIntensities(const TArray<TObjectPtr<ALight>>& Lights, TArray<float>& Intensities)
    {
        for (ALight* Light : Lights)
        {
            ULightComponent* Component = IsValid(Light) ? Light->GetLightComponent() : nullptr;
            Intensities.Add(Component ? Component->Intensity : 0.0f);
            if (Component && (Light->ActorHasTag(TEXT("RanwarStreetLight"))
                || Light->ActorHasTag(TEXT("RanwarShopLight")) || Light->ActorHasTag(TEXT("RanwarWantonPractical"))))
            {
                FLinearColor Color = Component->GetLightColor();
                // Older Unreal Python imports serialized these warm lamps with red and blue exchanged.
                if (Color.B > Color.R)
                {
                    Swap(Color.R, Color.B);
                    Component->SetLightColor(Color);
                }
            }
        }
    }

    void ApplyLights(const TArray<TObjectPtr<ALight>>& Lights, const TArray<float>& Intensities, float Weight)
    {
        for (int32 Index = 0; Index < Lights.Num(); ++Index)
        {
            if (ALight* Light = Lights[Index]; IsValid(Light) && Light->GetLightComponent())
            {
                ULightComponent* Component = Light->GetLightComponent();
                const float Intensity = Intensities[Index] * Weight;
                Component->SetVisibility(Intensity > 3.0f);
                Component->SetIntensity(Intensity);
            }
        }
    }
}

ARanwarEnvironment::ARanwarEnvironment()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = 0.25f;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("EnvironmentOrigin"));
    ClearSky = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ClearSky"));
    ClearSky->SetupAttachment(RootComponent);
    PrepareBackdrop(*ClearSky);
    ClearSky->SetReceivesDecals(false);
    CloudLayer = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CloudLayer"));
    CloudLayer->SetupAttachment(RootComponent);
    PrepareBackdrop(*CloudLayer);
    DistantBuildings = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DistantBuildings"));
    DistantBuildings->SetupAttachment(RootComponent);
    PrepareBackdrop(*DistantBuildings);
    CoastalWater = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("CoastalWater"));
    CoastalWater->SetupAttachment(RootComponent);
    PrepareBackdrop(*CoastalWater);
    CoastalWater->SetReceivesDecals(false);
}

APostProcessVolume* ARanwarEnvironment::CreateExposure(UWorld& World)
{
    APostProcessVolume* Volume = World.SpawnActor<APostProcessVolume>();
    if (Volume)
    {
        Volume->bUnbound = true;
        FPostProcessSettings& Settings = Volume->Settings;
        Settings.bOverride_AutoExposureMethod = true;
        Settings.AutoExposureMethod = AEM_Manual;
        Settings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
        Settings.AutoExposureApplyPhysicalCameraExposure = true;
        Settings.bOverride_AutoExposureBias = true;
        Settings.AutoExposureBias = 0.9f;
        Settings.bOverride_CameraISO = true;
        Settings.CameraISO = 100.0f;
        Settings.bOverride_CameraShutterSpeed = true;
        Settings.CameraShutterSpeed = 125.0f;
        Settings.bOverride_DepthOfFieldFstop = true;
        Settings.DepthOfFieldFstop = 8.0f;
        Settings.bOverride_BloomIntensity = true;
        Settings.BloomIntensity = 0.22f;
        Settings.bOverride_AmbientOcclusionIntensity = true;
        Settings.AmbientOcclusionIntensity = 0.72f;
        Settings.bOverride_AmbientOcclusionRadius = true;
        Settings.AmbientOcclusionRadius = 72.0f;
        Settings.bOverride_AmbientOcclusionRadiusInWS = true;
        Settings.AmbientOcclusionRadiusInWS = true;
        Settings.bOverride_MotionBlurAmount = true;
        Settings.MotionBlurAmount = 0.0f;
    }
    return Volume;
}

void ARanwarEnvironment::BeginPlay()
{
    Super::BeginPlay();
    CaptureIntensities(Streets, StreetPeak);
    CaptureIntensities(Interiors, InnerPeak);
    if (MoonFill)
    {
        auto* Light = CastChecked<UDirectionalLightComponent>(MoonFill->GetLightComponent());
        Light->SetLightColor(FLinearColor::FromSRGBColor(FColor(181, 196, 222)));
        Light->SetDynamicShadowDistanceMovableLight(5200.0f);
        Light->SetDynamicShadowCascades(2);
    }
    if (Sky)
    {
        Sky->GetLightComponent()->SetLightColor(FLinearColor(1.0f, 0.93f, 0.81f));
    }
    Exposure = CreateExposure(*GetWorld());
    BuildCoastalWater();
    if (ClearSky->GetMaterial(0))
    {
        ClearSkyFinish = ClearSky->CreateDynamicMaterialInstance(0);
    }
    if (CloudLayer->GetMaterial(0))
    {
        CloudFinish = CloudLayer->CreateDynamicMaterialInstance(0);
    }
    if (!LampLenses.IsEmpty() && LampLenses[0])
    {
        LampLensFinish = LampLenses[0]->GetStaticMeshComponent()->CreateDynamicMaterialInstance(0);
        for (AStaticMeshActor* Lens : LampLenses)
        {
            if (Lens && LampLensFinish)
            {
                Lens->GetStaticMeshComponent()->SetMaterial(0, LampLensFinish);
            }
        }
    }
#if WITH_DEV_AUTOMATION_TESTS
    float WetnessArgument = 0.0f;
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarRoadWetness="), WetnessArgument)
        && FMath::IsFinite(WetnessArgument))
    {
        PreviewRoadWetness = FMath::Clamp(WetnessArgument, 0.0f, 1.0f);
    }
    FString DateArgument;
    FDateTime PreviewDate;
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarDate="), DateArgument)
        && FDateTime::ParseIso8601(*(DateArgument + TEXT("T00:00:00")), PreviewDate))
    {
        StartDate = PreviewDate.GetDate();
    }
    double Preview = 0.0;
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarTime="), Preview) && FMath::IsFinite(Preview))
    {
        bAdvanceClock = false;
        SetActorTickEnabled(false);
        SetTimeMinutes(Preview);
        return;
    }
#endif
    ApplyEnvironment();
}

void ARanwarEnvironment::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bAdvanceClock)
    {
        const double Next = Minutes + DeltaSeconds;
        DaysPassed += FMath::FloorToInt(Next / MinutesPerDay);
        SetTimeMinutes(Next);
    }
}

void ARanwarEnvironment::SetTimeMinutes(double Value)
{
    if (FMath::IsFinite(Value))
    {
        Minutes = FMath::Fmod(FMath::Fmod(Value, MinutesPerDay) + MinutesPerDay, MinutesPerDay);
        ApplyEnvironment();
    }
}

void ARanwarEnvironment::SetCalendarDate(FDateTime Value)
{
    StartDate = Value.GetDate();
    DaysPassed = 0;
    ApplyEnvironment();
}

void ARanwarEnvironment::BuildCoastalWater()
{
    if (CoastShoreline.Num() < 2 || !CoastMaterial)
    {
        return;
    }
    // Track the mapped land edge, with an ocean-only continuation past the viewable coast.
    TArray<FVector> Shore = CoastShoreline;
    Shore.Insert(Shore[0] + FVector(2400000.0, -20000.0, 0.0), 0);
    Shore.Add(Shore.Last() + FVector(-2400000.0, -20000.0, 0.0));
    constexpr double OffshoreDistance = 2500000.0;
    TArray<FVector> Vertices;
    TArray<FVector2D> UVs;
    TArray<FVector2D> WorldUVs;
    TArray<FVector> Normals;
    TArray<int32> Triangles;
    for (const FVector& Point : Shore)
    {
        const FVector Local = GetActorTransform().InverseTransformPosition(Point);
        Vertices.Add(Local);
        Vertices.Add(Local - FVector(0.0, OffshoreDistance, 0.0));
        UVs.Add(FVector2D(0.0, 0.0));
        UVs.Add(FVector2D(OffshoreDistance * 0.01, 0.0));
        WorldUVs.Add(FVector2D(Point.X, Point.Y) * 0.01);
        WorldUVs.Add(FVector2D(Point.X, Point.Y - OffshoreDistance) * 0.01);
        Normals.Add(FVector::UpVector);
        Normals.Add(FVector::UpVector);
        const int32 End = Vertices.Num() - 2;
        if (End > 0)
        {
            Triangles.Append({End - 2, End - 1, End, End - 1, End + 1, End});
        }
    }
    CoastalWater->CreateMeshSection(0, Vertices, Triangles, Normals, UVs, WorldUVs, {}, {}, {}, {}, false);
    CoastalWater->SetMaterial(0, CoastMaterial);
    CoastFinish = CoastalWater->CreateDynamicMaterialInstance(0);
}

void ARanwarEnvironment::ApplyEnvironment()
{
    const FDateTime Date = GetCalendarDate();
    const FRanwarWeather Weather = SampleRanwarWeather(Date, Minutes);
    const float Elevation = static_cast<float>(Weather.Sun.Z);
    const float Day = FMath::SmoothStep(-0.07f, 0.54f, Elevation);
    const float Twilight = FMath::SmoothStep(-0.19f, 0.03f, Elevation)
        * (1.0f - FMath::SmoothStep(0.06f, 0.45f, Elevation));
    const float Lamps = 1.0f - FMath::SmoothStep(-0.13f, 0.22f, Elevation);
    NightLightWeight = Lamps;
    const float ClearDay = FMath::SmoothStep(-0.06f, 0.38f, Elevation);
    const FVector& SunDirection = Weather.Sun;
    if (Sun)
    {
        Sun->SetActorRotation((-SunDirection).Rotation());
        ULightComponent* Light = Sun->GetLightComponent();
        Light->SetIntensity(45500.0f * Day * FMath::Lerp(1.0f, 0.42f, Weather.Monsoon));
        Light->SetTemperature(FMath::Lerp(5520.0f + 530.0f * Weather.Monsoon, 3350.0f, Twilight));
        Light->SetCastShadows(Day > 0.11f);
    }
    const FVector& MoonDirection = Weather.Moon;
    const float MoonAltitudeSine = static_cast<float>(MoonDirection.Z);
    const float Darkness = 1.0f - FMath::SmoothStep(-0.14f, 0.03f, Elevation);
    const float MoonFade = FMath::SmoothStep(0.0f, 0.15f, MoonAltitudeSine);
    const float MoonVisibility = MoonFade * Darkness;
    const float MoonPhase = FMath::Pow(FMath::Clamp(Weather.IlluminatedMoon, 0.0f, 1.0f), 1.85f)
        * FMath::Lerp(1.0f, 0.18f, Weather.Monsoon);
    const float MoonThroughAir = FMath::SmoothStep(0.02f, 0.62f, MoonAltitudeSine);
    const float MoonStrength = MoonVisibility * MoonPhase * FMath::Lerp(0.27f, 1.0f, MoonThroughAir);
    if (MoonFill)
    {
        MoonFill->SetActorRotation((-MoonDirection).Rotation());
        ULightComponent* Light = MoonFill->GetLightComponent();
        Light->SetIntensity(118.0f * MoonStrength);
        Light->SetCastShadows(MoonStrength > 0.32f);
    }
    if (Sky)
    {
        USkyLightComponent* Light = Sky->GetLightComponent();
        Light->SetIntensity(FMath::Lerp(0.10f + 0.07f * MoonStrength, FMath::Lerp(1.14f, 1.21f, Weather.Monsoon), Day));
    }
    if (Haze)
    {
        UExponentialHeightFogComponent* Fog = Haze->GetComponent();
        Fog->SetFogDensity(FMath::Lerp(0.005f, 0.006f + 0.019f * Weather.Monsoon + 0.005f * Weather.HotSeason, Day));
        Fog->SetFogMaxOpacity(FMath::Lerp(0.12f, 0.23f + 0.30f * Weather.Monsoon, Day));
        const FLinearColor DayHaze = FMath::Lerp(FLinearColor(0.49f, 0.55f, 0.60f),
            FLinearColor(0.35f, 0.40f, 0.44f), Weather.Monsoon);
        Fog->SetFogInscatteringColor(FMath::Lerp(FLinearColor(0.006f, 0.012f, 0.027f),
            DayHaze, Day));
    }
    if (Exposure)
    {
        FPostProcessSettings& Camera = Exposure->Settings;
        Camera.DepthOfFieldFstop = FMath::Lerp(3.5f, 8.0f, Day);
        Camera.CameraShutterSpeed = FMath::Lerp(72.0f, 125.0f, Day);
        Camera.CameraISO = 100.0f;
        Camera.AutoExposureBias = FMath::Lerp(4.65f, 1.30f, Day);
        Camera.BloomIntensity = FMath::Lerp(0.39f, 0.16f, Day);
    }
    if (ClearSkyFinish)
    {
        FLinearColor Horizon = FMath::Lerp(FLinearColor(1.10f, 2.0f, 4.4f),
            FLinearColor(3050.0f, 3970.0f, 5060.0f), ClearDay) + FLinearColor(560.0f, 245.0f, 110.0f) * Twilight;
        FLinearColor Zenith = FMath::Lerp(FLinearColor(0.18f, 0.50f, 1.65f),
            FLinearColor(740.0f, 1760.0f, 4130.0f), ClearDay);
        Horizon = FMath::Lerp(Horizon, FLinearColor(1910.0f, 2150.0f, 2380.0f), Weather.Monsoon * ClearDay);
        Zenith = FMath::Lerp(Zenith, FLinearColor(1370.0f, 1580.0f, 1790.0f), Weather.Monsoon * ClearDay);
        ClearSkyFinish->SetVectorParameterValue(TEXT("SkyHorizon"), Horizon);
        ClearSkyFinish->SetVectorParameterValue(TEXT("SkyZenith"), Zenith);
        // The sky's directional disc uses the same position as the active light.
        const bool bShowMoon = Elevation <= 0.0f;
        const FLinearColor MoonDisc = FMath::Lerp(FLinearColor(43.0f, 34.0f, 24.0f),
            FLinearColor(44.0f, 42.0f, 37.0f), MoonThroughAir) * MoonVisibility * MoonPhase;
        const FLinearColor SunDisc = FLinearColor(34800.0f, 27400.0f, 20400.0f)
            * FMath::SmoothStep(-0.005f, 0.10f, Elevation) * FMath::Lerp(1.0f, 0.19f, Weather.Monsoon);
        ClearSkyFinish->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(bShowMoon ? MoonDirection : SunDirection));
        ClearSkyFinish->SetVectorParameterValue(TEXT("SunDisc"), bShowMoon ? MoonDisc : SunDisc);
    }
    if (CloudFinish)
    {
        const FLinearColor BrightCloud = FMath::Lerp(FLinearColor(6500.0f, 7050.0f, 7700.0f),
            FLinearColor(1720.0f, 1980.0f, 2200.0f), Weather.Monsoon);
        const FLinearColor CloudLight = FMath::Lerp(FLinearColor(2.0f, 3.5f, 6.0f), BrightCloud, ClearDay)
            + FLinearColor(890.0f, 350.0f, 170.0f) * Twilight * (1.0f - Weather.Monsoon);
        CloudFinish->SetVectorParameterValue(TEXT("CloudTint"), CloudLight);
        CloudFinish->SetScalarParameterValue(TEXT("CloudOpacity"), 0.09f + Weather.CloudCover * (0.22f + 0.75f * ClearDay));
    }
    if (CoastFinish)
    {
        // Approximate local semidiurnal tide for the visual shelf. Keep it above the portable water fallback.
        const double TideCycle = (Date.GetTicks() / static_cast<double>(ETimespan::TicksPerMinute) + Minutes) / 760.0;
        const double Tide = 8.0 * FMath::Cos(UE_DOUBLE_TWO_PI * FMath::Frac(TideCycle));
        CoastalWater->SetRelativeLocation(FVector(0.0, 0.0, Tide));
        const FLinearColor DeepDay = FMath::Lerp(FLinearColor(108.0f, 264.0f, 294.0f),
            FLinearColor(112.0f, 174.0f, 177.0f), Weather.Monsoon);
        const FLinearColor WaterColor = FMath::Lerp(FLinearColor(0.31f, 0.63f, 0.97f), DeepDay, ClearDay);
        CoastFinish->SetVectorParameterValue(TEXT("WaterBase"), WaterColor);
        CoastFinish->SetVectorParameterValue(TEXT("LightDirection"), FLinearColor(Elevation > 0.0f ? SunDirection : MoonDirection));
        CoastFinish->SetVectorParameterValue(TEXT("WaterGlint"),
            FLinearColor(2700.0f, 2220.0f, 1770.0f) * Day * (1.0f - 0.81f * Weather.Monsoon)
            + FLinearColor(3.7f, 4.3f, 5.7f) * MoonStrength);
        CoastFinish->SetScalarParameterValue(TEXT("WaveStrength"), FMath::Lerp(0.7f, 1.55f, Weather.Monsoon));
    }
    if (LampLensFinish)
    {
        LampLensFinish->SetVectorParameterValue(TEXT("LensGlow"), FLinearColor(400.0f, 325.0f, 235.0f) * Lamps);
    }
    if (SurfaceWeather)
    {
        if (UMaterialParameterCollectionInstance* Parameters = GetWorld()->GetParameterCollectionInstance(SurfaceWeather))
        {
            float Wetness = Weather.RoadWetness;
#if WITH_DEV_AUTOMATION_TESTS
            Wetness = PreviewRoadWetness.Get(Wetness);
#endif
            Parameters->SetScalarParameterValue(TEXT("RoadWetness"), Wetness);
        }
    }
    ApplyLights(Streets, StreetPeak, Lamps * 5.0f);
    ApplyLights(Interiors, InnerPeak, FMath::Lerp(1.22f, 1.0f, Day * Day));
}

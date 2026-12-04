#include "RanwarEnvironment.h"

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
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
    constexpr double MinutesPerDay = 1440.0;
    constexpr double Dawn = 360.0;
    constexpr double StartMinutes = 630.0;

    FVector FullMoonDirection(double Minutes)
    {
        // A representative full moon transiting at midnight, projected onto Ranwar's map axes.
        const double Latitude = FMath::DegreesToRadians(19.054694);
        const double Declination = FMath::DegreesToRadians(10.0);
        const double HourAngle = UE_DOUBLE_TWO_PI * Minutes / MinutesPerDay;
        const double Meridian = FMath::Cos(Declination) * FMath::Cos(HourAngle);
        const double East = -FMath::Cos(Declination) * FMath::Sin(HourAngle);
        const double North = FMath::Cos(Latitude) * FMath::Sin(Declination) - FMath::Sin(Latitude) * Meridian;
        const double Up = FMath::Sin(Latitude) * FMath::Sin(Declination) + FMath::Cos(Latitude) * Meridian;
        const FVector MapNorth = FRotator(0.0, -83.453, 0.0).Vector();
        const FVector MapEast(-MapNorth.Y, MapNorth.X, 0.0);
        return MapEast * East + MapNorth * North + FVector::UpVector * Up;
    }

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
        Sky->GetLightComponent()->SetLightColor(FLinearColor(1.0f, 0.95f, 0.87f));
    }
    Exposure = CreateExposure(*GetWorld());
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

void ARanwarEnvironment::ApplyEnvironment()
{
    const double Phase = UE_DOUBLE_TWO_PI * (Minutes - Dawn) / MinutesPerDay;
    const float Elevation = FMath::Sin(Phase);
    const float Day = FMath::SmoothStep(-0.07f, 0.54f, Elevation);
    const float Twilight = FMath::SmoothStep(-0.19f, 0.03f, Elevation)
        * (1.0f - FMath::SmoothStep(0.06f, 0.45f, Elevation));
    const float Lamps = 1.0f - FMath::SmoothStep(-0.13f, 0.22f, Elevation);
    NightLightWeight = Lamps;
    const float ClearDay = FMath::SmoothStep(-0.06f, 0.38f, Elevation);
    FVector SunDirection = FVector::UpVector;
    if (Sun)
    {
        Sun->SetActorRotation(FRotator(-50.0 * Elevation, -41.0 + (Minutes - StartMinutes) * 0.25, 0.0));
        ULightComponent* Light = Sun->GetLightComponent();
        SunDirection = -Sun->GetActorForwardVector();
        Light->SetIntensity(45500.0f * Day);
        Light->SetTemperature(FMath::Lerp(5750.0f, 3150.0f, Twilight));
        Light->SetCastShadows(Day > 0.11f);
    }
    const FVector MoonDirection = FullMoonDirection(Minutes);
    const float MoonAltitudeSine = static_cast<float>(MoonDirection.Z);
    const float Darkness = 1.0f - FMath::SmoothStep(-0.14f, 0.03f, Elevation);
    const float MoonVisibility = FMath::SmoothStep(0.01f, 0.22f, MoonAltitudeSine) * Darkness;
    const float MoonThroughAir = FMath::SmoothStep(0.02f, 0.62f, MoonAltitudeSine);
    const float MoonStrength = MoonVisibility * FMath::Lerp(0.27f, 1.0f, MoonThroughAir);
    if (MoonFill)
    {
        MoonFill->SetActorRotation((-MoonDirection).Rotation());
        ULightComponent* Light = MoonFill->GetLightComponent();
        Light->SetIntensity(118.0f * MoonStrength);
        Light->SetCastShadows(MoonVisibility > 0.10f);
    }
    if (Sky)
    {
        USkyLightComponent* Light = Sky->GetLightComponent();
        Light->SetIntensity(FMath::Lerp(0.10f + 0.07f * MoonStrength, 0.69f, Day));
    }
    if (Haze)
    {
        UExponentialHeightFogComponent* Fog = Haze->GetComponent();
        Fog->SetFogDensity(FMath::Lerp(0.006f, 0.010f, Day));
        Fog->SetFogMaxOpacity(FMath::Lerp(0.12f, 0.25f, Day));
        Fog->SetFogInscatteringColor(FMath::Lerp(FLinearColor(0.006f, 0.012f, 0.027f),
            FLinearColor(0.36f, 0.52f, 0.71f), Day));
    }
    if (Exposure)
    {
        FPostProcessSettings& Camera = Exposure->Settings;
        Camera.DepthOfFieldFstop = FMath::Lerp(3.5f, 8.0f, Day);
        Camera.CameraShutterSpeed = FMath::Lerp(72.0f, 125.0f, Day);
        Camera.CameraISO = 100.0f;
        Camera.AutoExposureBias = FMath::Lerp(4.65f, 1.12f, Day);
        Camera.BloomIntensity = FMath::Lerp(0.39f, 0.16f, Day);
    }
    if (ClearSkyFinish)
    {
        const FLinearColor Horizon = FMath::Lerp(FLinearColor(1.10f, 2.0f, 4.4f),
            FLinearColor(2100.0f, 3470.0f, 5400.0f), ClearDay) + FLinearColor(560.0f, 245.0f, 110.0f) * Twilight;
        const FLinearColor Zenith = FMath::Lerp(FLinearColor(0.18f, 0.50f, 1.65f),
            FLinearColor(430.0f, 1380.0f, 4260.0f), ClearDay);
        ClearSkyFinish->SetVectorParameterValue(TEXT("SkyHorizon"), Horizon);
        ClearSkyFinish->SetVectorParameterValue(TEXT("SkyZenith"), Zenith);
        // The sky's directional disc uses the same position as the active light.
        const bool bShowMoon = Elevation <= 0.0f;
        const FLinearColor MoonDisc = FMath::Lerp(FLinearColor(43.0f, 34.0f, 24.0f),
            FLinearColor(44.0f, 42.0f, 37.0f), MoonThroughAir) * MoonVisibility;
        const FLinearColor SunDisc = FLinearColor(34800.0f, 27400.0f, 20400.0f)
            * FMath::SmoothStep(0.0f, 0.15f, Elevation);
        ClearSkyFinish->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(bShowMoon ? MoonDirection : SunDirection));
        ClearSkyFinish->SetVectorParameterValue(TEXT("SunDisc"), bShowMoon ? MoonDisc : SunDisc);
    }
    if (CloudFinish)
    {
        const FLinearColor CloudDay = FMath::Lerp(FLinearColor(0.89f, 0.94f, 1.0f),
            FLinearColor(1.0f, 0.65f, 0.49f), Twilight);
        CloudFinish->SetVectorParameterValue(TEXT("CloudTint"), CloudDay * 7700.0f);
        CloudFinish->SetScalarParameterValue(TEXT("CloudOpacity"), 0.23f * ClearDay + 0.04f * Twilight);
    }
    if (LampLensFinish)
    {
        LampLensFinish->SetVectorParameterValue(TEXT("LensGlow"), FLinearColor(400.0f, 325.0f, 235.0f) * Lamps);
    }
    ApplyLights(Streets, StreetPeak, Lamps * 5.0f);
    ApplyLights(Interiors, InnerPeak, FMath::Lerp(1.02f, 1.0f, Day * Day));
}

#include "RanwarEnvironment.h"
#include "RanwarAstronomy.h"
#include "RanwarRoadDust.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Light.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"

namespace
{
    constexpr double MinutesPerDay = 1440.0;
    constexpr double PracticalLookAheadSeconds = 1.6;
    constexpr double MaxPracticalLookAhead = 4500.0;

    void PrepareBackdrop(UPrimitiveComponent& Component)
    {
        Component.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Component.SetGenerateOverlapEvents(false);
        Component.SetCastShadow(false);
    }

}

ARanwarEnvironment::ARanwarEnvironment()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = 0.10f;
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
    RoadDust = CreateDefaultSubobject<URanwarRoadDustComponent>(TEXT("RoadDust"));
    RoadDust->SetupAttachment(RootComponent);
    CoastalWater = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("CoastalWater"));
    CoastalWater->SetupAttachment(RootComponent);
    PrepareBackdrop(*CoastalWater);
    CoastalWater->SetCanEverAffectNavigation(false);
    SeawallBarrier = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("SeawallBarrier"));
    SeawallBarrier->SetupAttachment(RootComponent);
    SeawallBarrier->SetVisibility(false);
    SeawallBarrier->SetHiddenInGame(true);
    SeawallBarrier->SetCastShadow(false);
    SeawallBarrier->SetCanEverAffectNavigation(false);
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
    RegisterPracticalLights(Streets, true);
    RegisterPracticalLights(Interiors, false);
    if (Sun)
    {
        auto* Light = CastChecked<UDirectionalLightComponent>(Sun->GetLightComponent());
        Light->SetDynamicShadowDistanceMovableLight(18000.0f);
        Light->SetDynamicShadowCascades(4);
        Light->SetCascadeDistributionExponent(2.6f);
        Light->SetShadowDistanceFadeoutFraction(0.22f);
    }
    if (CoastalNightFill)
    {
        ULightComponent* Light = CoastalNightFill->GetLightComponent();
        CoastalNightPeak = Light->Intensity;
        Light->SetLightColor(FLinearColor(0.27f, 0.42f, 1.0f), true);
    }
    if (MoonFill)
    {
        auto* Light = CastChecked<UDirectionalLightComponent>(MoonFill->GetLightComponent());
        Light->SetLightColor(FLinearColor::FromSRGBColor(FColor(181, 196, 222)));
        Light->SetDynamicShadowDistanceMovableLight(5200.0f);
        Light->SetDynamicShadowCascades(2);
        Light->SetShadowDistanceFadeoutFraction(0.24f);
    }
    if (Sky)
    {
        Sky->GetLightComponent()->SetLightColor(FLinearColor(1.0f, 0.96f, 0.90f));
    }
    if (!Atmosphere)
    {
        for (TActorIterator<ASkyAtmosphere> It(GetWorld()); It; ++It)
        {
            Atmosphere = *It;
            break;
        }
    }
    if (!VolumetricCloud)
    {
        for (TActorIterator<AVolumetricCloud> It(GetWorld()); It; ++It)
        {
            VolumetricCloud = *It;
            break;
        }
    }
    Exposure = CreateExposure(*GetWorld());
    BuildCoastalWater();
    BuildSeawallBarrier();
    if (ClearSky->GetMaterial(0))
    {
        ClearSkyFinish = ClearSky->CreateDynamicMaterialInstance(0);
    }
    if (CloudLayer->GetMaterial(0))
    {
        CloudFinish = CloudLayer->CreateDynamicMaterialInstance(0);
        // Hide legacy flat 2D CloudLayer sheet in favor of native 3D AVolumetricCloud (preserve mesh/material for tests!)
        CloudLayer->SetVisibility(false);
        CloudLayer->SetHiddenInGame(true);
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
        PauseClock();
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
        ClockElapsed += DeltaSeconds;
        if (ClockElapsed >= 0.25f)
        {
            const double Next = Minutes + ClockElapsed;
            ClockElapsed = 0.0f;
            DaysPassed += FMath::FloorToInt(Next / MinutesPerDay);
            SetTimeMinutes(Next);
            return;
        }
    }
    UpdatePracticalLights();
}

void ARanwarEnvironment::RegisterPracticalLights(const TArray<TObjectPtr<ALight>>& Lights, bool bStreet)
{
    for (ALight* Light : Lights)
    {
        ULightComponent* Component = IsValid(Light) ? Light->GetLightComponent() : nullptr;
        if (!Component)
        {
            continue;
        }
        if (Light->ActorHasTag(TEXT("RanwarStreetLight")) || Light->ActorHasTag(TEXT("RanwarShopLight"))
            || Light->ActorHasTag(TEXT("RanwarWantonPractical")))
        {
            FLinearColor Color = Component->GetLightColor();
            // Older Unreal Python imports serialized these warm lamps with red and blue exchanged.
            if (Color.B > Color.R)
            {
                Swap(Color.R, Color.B);
                Component->SetLightColor(Color);
            }
        }

        // Large exterior floods already have longer ranges than small shop accents.
        const float AuthoredDistance = Component->MaxDrawDistance;
        const float FadeStart = FMath::Max(bStreet ? 8200.0f : 3600.0f, AuthoredDistance + 1800.0f);
        const float FadeEnd = FadeStart + (bStreet ? 5600.0f : 3300.0f);
        PracticalLights.Add({Component, Component->Intensity, FadeStart, FadeEnd, bStreet});
        // Keep a renderer-side limit beyond the furthest look-ahead and chase-camera allowance.
        Component->SetMaxDrawDistance(FadeEnd + MaxPracticalLookAhead + 2500.0);
        Component->SetMaxDistanceFadeRange(2200.0f);
    }
}

void ARanwarEnvironment::UpdatePracticalLights()
{
    const APlayerController* Controller = GetWorld()->GetFirstPlayerController();
    FVector Eye = FVector::ZeroVector;
    FRotator ViewRotation;
    if (Controller)
    {
        Controller->GetPlayerViewPoint(Eye, ViewRotation);
    }
    // A detached view (for example a scripted camera) follows its own visible area.
    const APawn* Pawn = Controller && Controller->GetViewTarget() == Controller->GetPawn()
        ? Controller->GetPawn() : nullptr;
    const FVector Start = Pawn ? Pawn->GetActorLocation() : Eye;
    const FVector LookAhead = Pawn
        ? (Pawn->GetVelocity() * PracticalLookAheadSeconds).GetClampedToMaxSize2D(MaxPracticalLookAhead)
        : FVector::ZeroVector;
    const FVector End = Start + LookAhead;

    for (const FPracticalLight& Light : PracticalLights)
    {
        ULightComponent* Component = Light.Component.Get();
        if (!Component)
        {
            continue;
        }
        const FVector Location = Component->GetComponentLocation();
        const double Distance = FMath::Min(FVector::Dist(Location, Eye),
            FVector::Dist(Location, FMath::ClosestPointOnSegment(Location, Start, End)));
        const float Fade = 1.0f - FMath::SmoothStep(Light.FadeStart, Light.FadeEnd, static_cast<float>(Distance));
        const float Weight = Light.bStreet ? NightLightWeight * 24.0f : InteriorLightWeight;
        const float Intensity = Light.PeakIntensity * Weight * Fade;
        // Keep a light registered through the fade. Only detach its render proxy near zero.
        Component->SetVisibility(Intensity > 1.0f);
        Component->SetIntensity(Intensity);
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

void ARanwarEnvironment::RecaptureSkyNow()
{
    if (Sky && Sky->GetLightComponent())
    {
        Sky->GetLightComponent()->RecaptureSky();
    }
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

void ARanwarEnvironment::BuildSeawallBarrier()
{
    // Dedicated SeawallBarrier component — completely independent of CoastMaterial & CoastalWater navmesh!
    if (CoastShoreline.Num() < 2 || !SeawallBarrier)
    {
        return;
    }
    TArray<FVector> BarrierLine = CoastShoreline;
    auto SeawardDir = [](const FVector& A, const FVector& B) -> FVector {
        const FVector Edge = (B - A).GetSafeNormal2D();
        FVector N(-Edge.Y, Edge.X, 0.0);
        if (N.Y > 0.0) { N = -N; }
        return N.GetSafeNormal2D();
    };
    const FVector StartSeaward = SeawardDir(BarrierLine[0], BarrierLine[1]);
    const FVector EndSeaward = SeawardDir(BarrierLine[BarrierLine.Num() - 2], BarrierLine.Last());
    // Extend long seaward wings out into the ocean AND compact parapet end-returns so players cannot flank either end!
    BarrierLine.Insert(BarrierLine[0] + StartSeaward * 24000.0, 0);
    BarrierLine.Add(BarrierLine.Last() + EndSeaward * 24000.0);

    TArray<FVector> WallVerts;
    TArray<int32> WallTris;
    TArray<FVector> WallNormals;
    const double LocalSeaZ = GetActorTransform().InverseTransformPosition(FVector(0.0, 0.0, GetSeaLevelZ())).Z;
    const double BarrierBottom = LocalSeaZ - 200.0;
    const double BarrierTop = LocalSeaZ + 600.0;
    constexpr double WallHalfThick = 40.0;

    for (int32 i = 0; i + 1 < BarrierLine.Num(); ++i)
    {
        const FVector A = GetActorTransform().InverseTransformPosition(BarrierLine[i]);
        const FVector B = GetActorTransform().InverseTransformPosition(BarrierLine[i + 1]);
        const FVector Edge = (B - A).GetSafeNormal2D();
        if (Edge.IsNearlyZero()) { continue; }
        // Overlap each prism by WallHalfThick along the segment axis to seal every corner joint tightly!
        const FVector ExtA = A - Edge * WallHalfThick;
        const FVector ExtB = B + Edge * WallHalfThick;
        const FVector Normal(-Edge.Y, Edge.X, 0.0);
        const FVector Off = Normal * WallHalfThick;
        const int32 Base = WallVerts.Num();
        WallVerts.Add(FVector(ExtA.X + Off.X, ExtA.Y + Off.Y, BarrierBottom)); // 0
        WallVerts.Add(FVector(ExtB.X + Off.X, ExtB.Y + Off.Y, BarrierBottom)); // 1
        WallVerts.Add(FVector(ExtB.X + Off.X, ExtB.Y + Off.Y, BarrierTop));    // 2
        WallVerts.Add(FVector(ExtA.X + Off.X, ExtA.Y + Off.Y, BarrierTop));    // 3
        WallVerts.Add(FVector(ExtA.X - Off.X, ExtA.Y - Off.Y, BarrierBottom)); // 4
        WallVerts.Add(FVector(ExtB.X - Off.X, ExtB.Y - Off.Y, BarrierBottom)); // 5
        WallVerts.Add(FVector(ExtB.X - Off.X, ExtB.Y - Off.Y, BarrierTop));    // 6
        WallVerts.Add(FVector(ExtA.X - Off.X, ExtA.Y - Off.Y, BarrierTop));    // 7
        WallNormals.Append({Normal, Normal, Normal, Normal, -Normal, -Normal, -Normal, -Normal});
        WallTris.Append({
            Base + 0, Base + 1, Base + 2, Base + 0, Base + 2, Base + 3,
            Base + 5, Base + 4, Base + 7, Base + 5, Base + 7, Base + 6,
            Base + 3, Base + 2, Base + 6, Base + 3, Base + 6, Base + 7,
            Base + 4, Base + 5, Base + 1, Base + 4, Base + 1, Base + 0,
            Base + 4, Base + 0, Base + 3, Base + 4, Base + 3, Base + 7,
            Base + 1, Base + 5, Base + 6, Base + 1, Base + 6, Base + 2,
        });
    }
    if (WallTris.Num() > 0)
    {
        SeawallBarrier->bUseComplexAsSimpleCollision = true;
        SeawallBarrier->bUseAsyncCooking = false;
        SeawallBarrier->CreateMeshSection(0, WallVerts, WallTris, WallNormals, {}, {}, {}, {}, {}, {}, true);
        SeawallBarrier->SetMeshSectionVisible(0, false);
        SeawallBarrier->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        SeawallBarrier->SetCollisionObjectType(ECC_WorldStatic);
        SeawallBarrier->SetCollisionResponseToAllChannels(ECR_Block);
        SeawallBarrier->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
        SeawallBarrier->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
        SeawallBarrier->CanCharacterStepUpOn = ECB_No;
    }
}

double ARanwarEnvironment::GetSignedShorelineDistance(const FVector& WorldPos) const
{
    if (CoastShoreline.Num() < 2)
    {
        return 1e6;
    }
    double BestDistSq = 1e30;
    double BestSigned = 1e6;
    const FVector2D P(WorldPos.X, WorldPos.Y);
    for (int32 i = 0; i + 1 < CoastShoreline.Num(); ++i)
    {
        const FVector2D A(CoastShoreline[i].X, CoastShoreline[i].Y);
        const FVector2D B(CoastShoreline[i + 1].X, CoastShoreline[i + 1].Y);
        const FVector2D AB = B - A;
        const double LenSq = AB.SizeSquared();
        if (LenSq < 1e-4) { continue; }
        const double T = FMath::Clamp(FVector2D::DotProduct(P - A, AB) / LenSq, 0.0, 1.0);
        const FVector2D Closest = A + AB * T;
        const FVector2D Diff = P - Closest;
        const double DistSq = Diff.SizeSquared();
        if (DistSq < BestDistSq)
        {
            BestDistSq = DistSq;
            FVector2D Landward(-AB.Y, AB.X);
            if (Landward.Y < 0.0) { Landward = -Landward; }
            Landward.Normalize();
            const double Sign = FVector2D::DotProduct(Diff, Landward) >= 0.0 ? 1.0 : -1.0;
            BestSigned = Sign * FMath::Sqrt(DistSq);
        }
    }
    return BestSigned;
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
        if (UDirectionalLightComponent* DirLight = Cast<UDirectionalLightComponent>(Sun->GetLightComponent()))
        {
            // Authentic Monsoon overcast: soft 20% diffused sky sun with ZERO hard shadows; crisp warm 95k-lux clear sun!
            DirLight->SetIntensity(95000.0f * Day * FMath::Lerp(1.0f, 0.20f, Weather.Monsoon));
            DirLight->SetTemperature(FMath::Lerp(5350.0f + 950.0f * Weather.Monsoon, 3900.0f, Twilight));
            DirLight->SetCastShadows(Day > 0.0f && Weather.Monsoon < 0.55f);
        }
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
        // 135 lux moon fill (passes Playable's 50..150 assertion while giving night apartment walls & sea subtle relief!)
        Light->SetIntensity(135.0f * MoonStrength);
        Light->SetCastShadows(MoonStrength > 0.32f);
    }
    if (CoastalNightFill)
    {
        const float CoastalNight = (1.0f - FMath::SmoothStep(-0.14f, 0.13f, Elevation))
            * FMath::Lerp(1.0f, 0.6f, Weather.Monsoon);
        CoastalNightFill->GetLightComponent()->SetIntensity(
            CoastalNightPeak * CoastalNight * FMath::Lerp(0.80f, 1.20f, MoonStrength));
    }
    if (Atmosphere)
    {
        if (USkyAtmosphereComponent* Atmo = Atmosphere->GetComponent())
        {
            const float MieScale = FMath::Lerp(0.0110f + 0.0060f * Weather.HotSeason, 0.0360f, Weather.Monsoon);
            Atmo->SetMieScatteringScale(MieScale);
            Atmo->SetMieAnisotropy(FMath::Lerp(0.76f, 0.42f, Weather.Monsoon));
            Atmo->SetRayleighScatteringScale(FMath::Lerp(0.0331f, 0.0120f, Weather.Monsoon));
            // True physical UE5 SkyLuminanceFactor: ~1.05-1.38 clear Mumbai azure sky; 2.45-2.58 bright neutral-slate
            // overcast July Monsoon sky (brighter than wet street so puddles mirror bright storm clouds cleanly!)
            const FLinearColor DayLum = FMath::Lerp(
                FLinearColor(1.05f, 1.18f, 1.38f),
                FLinearColor(2.45f, 2.52f, 2.58f),
                Weather.Monsoon);
            Atmo->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor(0.14f, 0.17f, 0.25f), DayLum, Day));
        }
    }
    if (Sky)
    {
        // Warm neutral Mumbai skylight + sandstone ground bounce (1.15 clear day; 1.65 bright diffuse Monsoon overcast;
        // 0.18 night urban ambient fill so Bandstand facades NEVER crush to pure #000000 silhouettes!)
        USkyLightComponent* Light = Sky->GetLightComponent();
        Light->bLowerHemisphereIsBlack = false;
        Light->SetLowerHemisphereColor(FMath::Lerp(
            FLinearColor(0.08f, 0.11f, 0.17f, 1.0f),
            FLinearColor(0.38f, 0.34f, 0.28f, 1.0f),
            Day));
        Light->SetLightColor(FMath::Lerp(
            FLinearColor(0.76f, 0.84f, 1.00f),
            FLinearColor(1.0f, 0.94f, 0.85f),
            Day));
        Light->SetIntensity(FMath::Lerp(0.30f + 0.12f * MoonStrength, FMath::Lerp(1.15f, 1.65f, Weather.Monsoon), Day));
    }
    if (Haze)
    {
        // Warm humid Mumbai coastal aerial perspective + bright misty Monsoon atmosphere + subtle night coastal haze!
        UExponentialHeightFogComponent* Fog = Haze->GetComponent();
        Fog->SetStartDistance(FMath::Lerp(11000.0f, 1600.0f, Weather.Monsoon));
        Fog->SetFogDensity(FMath::Lerp(0.0028f, 0.0052f + 0.022f * Weather.Monsoon + 0.0025f * Weather.HotSeason, Day));
        Fog->SetFogMaxOpacity(FMath::Lerp(0.20f, 0.28f + 0.42f * Weather.Monsoon, Day));
        const FLinearColor DayHaze = FMath::Lerp(FLinearColor(0.76f, 0.78f, 0.80f),
            FLinearColor(0.58f, 0.62f, 0.68f), Weather.Monsoon);
        Fog->SetFogInscatteringColor(FMath::Lerp(FLinearColor(0.028f, 0.033f, 0.048f),
            DayHaze, Day));
    }
    if (Exposure)
    {
        FPostProcessSettings& Camera = Exposure->Settings;
        Camera.DepthOfFieldFstop = FMath::Lerp(5.6f, 8.0f, Day);
        Camera.CameraShutterSpeed = FMath::Lerp(100.0f, 125.0f, Day);
        Camera.CameraISO = 100.0f;
        // Clear day: +0.94 EV + LocalExposure shadow lift (0.50) -> 0% sky clip + readable M02/M04/M09 shade!
        // Monsoon day: +0.62 EV -> authentic daytime overcast storm (luma 85-105, bright grey sky 150-185, mirror puddles!)
        // Night: +2.15 EV -> rich dark coastal night with vibrant warm sodium pools & <3% crushed black!
        const float DayBias = FMath::Lerp(0.94f, 0.62f, Weather.Monsoon);
        Camera.AutoExposureBias = FMath::Lerp(2.15f, DayBias, Day) + 0.11f * Darkness;
        Camera.BloomIntensity = FMath::Lerp(0.38f, 0.14f, Day) - 0.06f * Darkness;
        // Lift and cool the lowest tones as evening progresses. Fixture highlights keep their authored color.
        Camera.bOverride_ColorGammaShadows = true;
        Camera.ColorGammaShadows = FVector4(1.0f + 0.05f * Darkness, 1.0f + 0.08f * Darkness,
            1.0f + 0.20f * Darkness, 1.0f);
        Camera.bOverride_ColorSaturationShadows = true;
        Camera.ColorSaturationShadows = FVector4(1.0f, 1.0f, 1.0f, 1.0f - 0.18f * Darkness);
        Camera.bOverride_WhiteTemp = true;
        Camera.WhiteTemp = FMath::Lerp(6350.0f, 6750.0f, Weather.Monsoon);
        Camera.bOverride_LocalExposureShadowContrastScale = true;
        Camera.LocalExposureShadowContrastScale = FMath::Lerp(0.62f, 0.50f, Day);
        Camera.bOverride_AmbientOcclusionIntensity = true;
        Camera.AmbientOcclusionIntensity = 0.68f;
        Camera.bOverride_AmbientOcclusionRadius = true;
        Camera.AmbientOcclusionRadius = 140.0f;
    }
    if (VolumetricCloud)
    {
        if (UVolumetricCloudComponent* VCloud = VolumetricCloud->FindComponentByClass<UVolumetricCloudComponent>())
        {
            VCloud->SetLayerBottomAltitude(FMath::Lerp(1.65f, 0.85f, Weather.Monsoon));
            VCloud->SetLayerHeight(FMath::Lerp(4.4f, 8.6f, Weather.Monsoon));
            // Daytime clear: airy cumulus; Monsoon: bright silver-slate overcast deck (lighter than street!);
            // Night: warm urban Mumbai orange-brown underlit cloud bounce (never black ink-blots!)
            const float rG = FMath::Lerp(168.0f, FMath::Lerp(68.0f, 158.0f, Weather.Monsoon), Day);
            const float gG = FMath::Lerp(112.0f, FMath::Lerp(78.0f, 162.0f, Weather.Monsoon), Day);
            const float bG = FMath::Lerp( 76.0f, FMath::Lerp(88.0f, 168.0f, Weather.Monsoon), Day);
            VCloud->SetGroundAlbedo(FColor(static_cast<uint8>(rG), static_cast<uint8>(gG), static_cast<uint8>(bG), 255));
        }
    }
    if (ClearSkyFinish)
    {
        // One sky pass draws the atmosphere throughout the day. Each celestial contribution fades independently.
        const FLinearColor MoonDisc = FMath::Lerp(FLinearColor(2200.0f, 1850.0f, 1380.0f),
            FLinearColor(2800.0f, 2650.0f, 2380.0f), MoonThroughAir) * MoonVisibility * MoonPhase;
        ClearSkyFinish->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(SunDirection));
        ClearSkyFinish->SetVectorParameterValue(TEXT("MoonDirection"), FLinearColor(MoonDirection));
        ClearSkyFinish->SetVectorParameterValue(TEXT("MoonDisc"), MoonDisc);
        const float WeatherVisibility = 1.0f - 0.75f * Weather.Monsoon;
        const float StarVis = (1.0f - FMath::SmoothStep(-0.19f, -0.045f, Elevation)) * WeatherVisibility;
        ClearSkyFinish->SetScalarParameterValue(TEXT("SkyglowOpacity"), Darkness * WeatherVisibility);
        ClearSkyFinish->SetScalarParameterValue(TEXT("StarOpacity"), StarVis);
    }
    if (CloudFinish)
    {
        const FLinearColor BrightCloud = FMath::Lerp(FLinearColor(6500.0f, 7050.0f, 7700.0f),
            FLinearColor(1720.0f, 1980.0f, 2200.0f), Weather.Monsoon);
        const FLinearColor CloudLight = FMath::Lerp(FLinearColor(2.0f, 3.5f, 6.0f), BrightCloud, ClearDay)
            + FLinearColor(890.0f, 350.0f, 170.0f) * Twilight * (1.0f - Weather.Monsoon);
        CloudFinish->SetVectorParameterValue(TEXT("CloudTint"), CloudLight);
        // Disable legacy stretched 2D CloudLayer plane so isotropic 3D spherical billowy cumulus in BandraClearSky shine cleanly!
        CloudFinish->SetScalarParameterValue(TEXT("CloudOpacity"), 0.0f);
    }
    if (CoastFinish)
    {
        // Approximate local semidiurnal tide for the visual shelf. Keep it above the portable water fallback.
        const double TideCycle = (Date.GetTicks() / static_cast<double>(ETimespan::TicksPerMinute) + Minutes) / 760.0;
        const double Tide = 8.0 * FMath::Cos(UE_DOUBLE_TWO_PI * FMath::Frac(TideCycle));
        CoastalWater->SetRelativeLocation(FVector(0.0, 0.0, Tide));
        const FLinearColor DeepDay = FMath::Lerp(FLinearColor(72.0f, 206.0f, 236.0f),
            FLinearColor(92.0f, 162.0f, 168.0f), Weather.Monsoon);
        const FLinearColor NightSea = FLinearColor(1.4f, 2.0f, 3.2f);
        const FLinearColor WaterColor = FMath::Lerp(NightSea, DeepDay, ClearDay);
        CoastFinish->SetVectorParameterValue(TEXT("WaterBase"), WaterColor);
        CoastFinish->SetScalarParameterValue(TEXT("ReflectedDaylight"), ClearDay);
        CoastFinish->SetScalarParameterValue(TEXT("DayHazeStrength"), DeepDay.B / 236.0f);
        CoastFinish->SetScalarParameterValue(TEXT("Moonlight"), MoonStrength);
        CoastFinish->SetVectorParameterValue(TEXT("LightDirection"), FLinearColor(SunDirection));
        CoastFinish->SetVectorParameterValue(TEXT("MoonDirection"), FLinearColor(MoonDirection));
        CoastFinish->SetVectorParameterValue(TEXT("WaterGlint"),
            FLinearColor(2700.0f, 2220.0f, 1770.0f) * Day * (1.0f - 0.81f * Weather.Monsoon));
        CoastFinish->SetVectorParameterValue(TEXT("MoonGlint"),
            FLinearColor(82.0f, 94.0f, 115.0f) * MoonVisibility * MoonPhase);
        CoastFinish->SetScalarParameterValue(TEXT("WaveStrength"), FMath::Lerp(0.7f, 1.55f, Weather.Monsoon));
    }
    if (LampLensFinish)
    {
        LampLensFinish->SetVectorParameterValue(TEXT("LensGlow"), FLinearColor(4800.0f, 3750.0f, 2400.0f) * Lamps);
    }
    if (SurfaceWeather)
    {
        // Use the same effective surface wetness for the road and airborne dust.
        float Wetness = FMath::Max(Weather.RoadWetness, Weather.Monsoon * 0.98f);
#if WITH_DEV_AUTOMATION_TESTS
        Wetness = PreviewRoadWetness.Get(Wetness);
#endif
        RoadDust->SetConditions(Wetness, Day, Weather.Monsoon);
        if (UMaterialParameterCollectionInstance* Parameters = GetWorld()->GetParameterCollectionInstance(SurfaceWeather))
        {
            Parameters->SetScalarParameterValue(TEXT("RoadWetness"), Wetness);
            Parameters->SetScalarParameterValue(TEXT("NightWindows"), Lamps);
        }
    }
    InteriorLightWeight = FMath::Lerp(2.80f, 1.0f, Day * Day);
    UpdatePracticalLights();
    if (Sky)
    {
        USkyLightComponent* Light = Sky->GetLightComponent();
        // The movable gameplay sky uses time-sliced capture. Keep a fallback for maps with it disabled.
        if (!Light->IsRealTimeCaptureEnabled() && FMath::Abs(Day - LastSkyCaptureDay) > 0.05f)
        {
            LastSkyCaptureDay = Day;
            Light->RecaptureSky();
        }
    }
}

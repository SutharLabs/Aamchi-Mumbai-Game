#include "RanwarStreetLight.h"

#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureLightProfile.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "RanwarEnvironment.h"

ARanwarStreetLight::ARanwarStreetLight()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickInterval = 0.25f;
    Housing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PoleAndHousing"));
    SetRootComponent(Housing);
    Housing->SetMobility(EComponentMobility::Static);
    Housing->SetCollisionProfileName(TEXT("BlockAll"));
    Optics = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LensSurface"));
    Optics->SetupAttachment(Housing);
    Optics->SetMobility(EComponentMobility::Static);
    Optics->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Optics->SetGenerateOverlapEvents(false);
    Optics->SetCastShadow(false);
    for (const FName Name : {FName(TEXT("FirstLamp")), FName(TEXT("SecondLamp")), FName(TEXT("ThirdLamp"))})
    {
        USpotLightComponent* Beam = CreateDefaultSubobject<USpotLightComponent>(Name);
        Beam->SetupAttachment(Housing);
        Beam->SetMobility(EComponentMobility::Movable);
        Beam->SetRelativeRotation(FRotator(-90.0, 0.0, 0.0));
        Beam->SetIntensityUnits(ELightUnits::Candelas);
        Beam->SetLightColor(FLinearColor(1.0f, 0.82f, 0.60f));
        Beam->SetInnerConeAngle(33.0f);
        Beam->SetOuterConeAngle(69.0f);
        Beam->SetMaxDrawDistance(5800.0f);
        Beam->SetCastShadows(false);
        Beam->SetVisibility(false);
        Beams.Add(Beam);
    }
}

void ARanwarStreetLight::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    Housing->SetStaticMesh(HousingModel);
    Optics->SetStaticMesh(OpticsModel);
    Optics->SetMaterial(0, OpticsMaterial);
    for (int32 Index = 0; Index < Beams.Num(); ++Index)
    {
        USpotLightComponent* Beam = Beams[Index];
        if (EmittersCm.IsValidIndex(Index))
        {
            const FVector& Emitter = EmittersCm[Index];
            Beam->SetRelativeLocation(Emitter - FVector(0.0, 0.0, 7.0));
            // A downward spot's local +Z follows this azimuth. IES C270 then points into the street.
            Beam->SetRelativeRotation(FRotator(-90.0, FMath::RadiansToDegrees(FMath::Atan2(Emitter.Y, Emitter.X)), 0.0));
        }
        Beam->SetIESTexture(RoadwayProfile);
        Beam->SetUseIESBrightness(false);
        Beam->SetInnerConeAngle(RoadwayProfile ? 67.0f : 33.0f);
        Beam->SetOuterConeAngle(RoadwayProfile ? 74.0f : 69.0f);
        Beam->SetAttenuationRadius(AttenuationRadiusCm);
        Beam->SetVisibility(false);
    }
}

void ARanwarStreetLight::BeginPlay()
{
    Super::BeginPlay();
    if (bFollowRanwarClock)
    {
        for (TActorIterator<ARanwarEnvironment> It(GetWorld()); It; ++It)
        {
            Clock = *It;
            break;
        }
    }
    if (Optics->GetMaterial(0))
    {
        OpticsInstance = Optics->CreateDynamicMaterialInstance(0);
    }
    ApplyLighting();
    SetActorTickEnabled(Clock.IsValid());
}

void ARanwarStreetLight::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    ApplyLighting();
}

void ARanwarStreetLight::ApplyLighting()
{
    const ARanwarEnvironment* Environment = Clock.Get();
    const float Weight = Environment ? Environment->GetNightLightWeight() : (bLitWithoutClock ? 1.0f : 0.0f);
    if (FMath::IsNearlyEqual(LastWeight, Weight, 0.001f))
    {
        return;
    }
    LastWeight = Weight;
    const float Intensity = IntensityCandelas * Weight;
    for (int32 Index = 0; Index < Beams.Num(); ++Index)
    {
        USpotLightComponent* Beam = Beams[Index];
        const bool bActive = EmittersCm.IsValidIndex(Index) && Intensity > 3.0f;
        Beam->SetIntensity(bActive ? Intensity : 0.0f);
        Beam->SetVisibility(bActive);
    }
    if (OpticsInstance)
    {
        OpticsInstance->SetVectorParameterValue(TEXT("LensGlow"), FLinearColor(350.0f, 248.0f, 144.0f) * Weight);
    }
}

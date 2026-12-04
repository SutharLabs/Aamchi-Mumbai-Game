#include "RanwarVehicleHeadlamps.h"

#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "RanwarEnvironment.h"
#include "RanwarVehicle.h"

namespace
{
    float LensHeight(ERanwarVehicleKind Kind)
    {
        switch (Kind)
        {
        case ERanwarVehicleKind::Motorcycle: return 93.0f;
        case ERanwarVehicleKind::Scooter: return 87.0f;
        case ERanwarVehicleKind::Rickshaw: return 72.0f;
        case ERanwarVehicleKind::CargoRickshaw: return 73.0f;
        case ERanwarVehicleKind::BestBus: return 83.0f;
        default: return 62.0f;
        }
    }
}

URanwarVehicleHeadlamps::URanwarVehicleHeadlamps()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickInterval = 0.2f;
}

void URanwarVehicleHeadlamps::Configure(UStaticMeshComponent& Frame, ERanwarVehicleKind Kind,
    const FVector& ChassisExtent, bool bTraffic)
{
    const bool bSingle = Kind == ERanwarVehicleKind::Motorcycle || Kind == ERanwarVehicleKind::Scooter;
    const int32 Count = bSingle ? 1 : 2;
    const UStaticMesh* Mesh = Frame.GetStaticMesh();
    const double Nose = Mesh ? Mesh->GetBoundingBox().Max.X : ChassisExtent.X;
    const double Lateral = ChassisExtent.Y * (Kind == ERanwarVehicleKind::Rickshaw ? 0.62 : 0.76);
    BeamIntensity = bTraffic ? 10800.0f : (bSingle ? 33000.0f : 22000.0f);
    constexpr TCHAR OpticsPackage[] = TEXT("/Game/ModelLibrary/RanwarNightLighting/M_RanwarDippedHeadlamp");
    UMaterialInterface* Optics = FPackageName::DoesPackageExist(OpticsPackage, nullptr, false)
        ? LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/ModelLibrary/RanwarNightLighting/M_RanwarDippedHeadlamp.M_RanwarDippedHeadlamp")) : nullptr;

    while (Beams.Num() > Count)
    {
        Beams.Pop()->DestroyComponent();
    }

    for (int32 Index = 0; Index < Count; ++Index)
    {
        const double Side = bSingle ? 0.0 : (Index == 0 ? -1.0 : 1.0);
        if (!Beams.IsValidIndex(Index))
        {
            USpotLightComponent* Beam = NewObject<USpotLightComponent>(GetOwner());
            Beam->SetupAttachment(&Frame);
            Beam->SetMobility(EComponentMobility::Movable);
            Beam->ComponentTags.Add(TEXT("RanwarHeadlamp"));
            Beam->SetIntensityUnits(ELightUnits::Candelas);
            Beam->SetVisibility(false);
            Beams.Add(Beam);
            Beam->RegisterComponent();
        }

        USpotLightComponent& Beam = *Beams[Index];
        Beam.SetRelativeLocation(FVector(Nose + 7.0, Lateral * Side, LensHeight(Kind)));
        Beam.SetRelativeRotation(FRotator(-4.4, Side * 1.4, 0.0));
        Beam.SetLightColor(Kind == ERanwarVehicleKind::BestBus
            ? FLinearColor(1.0f, 0.82f, 0.61f) : FLinearColor(1.0f, 0.91f, 0.81f));
        Beam.SetInnerConeAngle(Optics ? 23.0f : 10.0f);
        Beam.SetOuterConeAngle(Optics ? 33.0f : 27.0f);
        Beam.SetLightFunctionMaterial(Optics);
        Beam.SetAttenuationRadius(bTraffic ? 2500.0f : 4300.0f);
        Beam.SetCastShadows(!bTraffic && Index == 0);
    }
    UpdateBeams();
}

void URanwarVehicleHeadlamps::SetPowered(bool bNewPowered)
{
    bPowered = bNewPowered;
    SetComponentTickEnabled(bPowered);
    UpdateBeams();
}

void URanwarVehicleHeadlamps::TickComponent(float DeltaTime, ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    UpdateBeams();
}

void URanwarVehicleHeadlamps::UpdateBeams()
{
    if (bPowered && !Environment.IsValid() && GetWorld())
    {
        for (TActorIterator<ARanwarEnvironment> It(GetWorld()); It; ++It)
        {
            Environment = *It;
            break;
        }
    }
    const ARanwarEnvironment* Clock = Environment.Get();
    const float Weight = bPowered && Clock ? Clock->GetNightLightWeight() : 0.0f;
    const bool bLit = Weight > 0.02f;
    for (USpotLightComponent* Beam : Beams)
    {
        Beam->SetVisibility(bLit);
        if (bLit)
        {
            Beam->SetIntensity(Weight * BeamIntensity);
        }
    }
}

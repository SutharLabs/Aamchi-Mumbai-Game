#include "RanwarVehicleHeadlamps.h"

#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "ProceduralMeshComponent.h"
#include "RanwarEnvironment.h"
#include "RanwarVehicle.h"
#include "StaticMeshResources.h"

namespace
{
    const FName RearLampLevel(TEXT("WagonRRearLampLevel"));
    const FName ClassicLampLevel(TEXT("LampGlow"));

    FString NormalizeLampSlot(const FName Name)
    {
        FString Result;
        for (TCHAR Character : Name.ToString())
        {
            if (FChar::IsAlnum(Character))
            {
                Result.AppendChar(FChar::ToLower(Character));
            }
        }
        return Result;
    }

    bool IsStopLens(const FString& Slot, const FString& MeshPath)
    {
        return Slot.EndsWith(TEXT("activataillens")) || Slot.EndsWith(TEXT("activa6gtaillens"))
            || Slot.EndsWith(TEXT("lampsrubyrearlens")) || Slot.EndsWith(TEXT("minttealhatchbackrearlamp"))
            || Slot.EndsWith(TEXT("taillamprubypolycarbonate")) || Slot.EndsWith(TEXT("mouldedsolidrubytailoptics"))
            || Slot.EndsWith(TEXT("tallverticalrubyled"))
            || (Slot.EndsWith(TEXT("k7rubyrearoptics")) && MeshPath.Contains(TEXT("best_electric_ac_bus")))
            || (Slot.EndsWith(TEXT("aistandardsurface42sg")) && MeshPath.Contains(TEXT("Thar")))
            || (Slot.EndsWith(TEXT("courierred")) && MeshPath.Contains(TEXT("TevyDeliveryScooter")))
            || (Slot.EndsWith(TEXT("redlens")) && MeshPath.Contains(TEXT("Bullet")))
            || (Slot.EndsWith(TEXT("rubylens")) && (MeshPath.Contains(TEXT("Pulsar")) || MeshPath.Contains(TEXT("Classic350"))));
    }

    UMaterialInterface* LoadRearLensOptics()
    {
        // This exposure compensated red lens is already used by the WagonR's imported stops.
        constexpr TCHAR Package[] = TEXT("/Game/Ranwar/Vehicles/M_WagonRRearOptics");
        return FPackageName::DoesPackageExist(Package, nullptr, false)
            ? LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/M_WagonRRearOptics.M_WagonRRearOptics")) : nullptr;
    }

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
    const FVector& ChassisExtent, bool bTraffic, UStaticMeshComponent* LensFrame, const FVector& LensOffset,
    const FRanwarClassicLampProfile* Classic, UStaticMeshComponent* ClassicTailFrame)
{
    const bool bSingle = Kind == ERanwarVehicleKind::Motorcycle || Kind == ERanwarVehicleKind::Scooter;
    const int32 Count = bSingle ? 1 : 2;
    const UStaticMesh* Mesh = Frame.GetStaticMesh();
    const double Nose = Mesh ? Mesh->GetBoundingBox().Max.X : ChassisExtent.X;
    const double Lateral = ChassisExtent.Y * (Kind == ERanwarVehicleKind::Rickshaw ? 0.62 : 0.76);
    UStaticMeshComponent& BeamFrame = LensFrame ? *LensFrame : Frame;
    BeamIntensity = bTraffic ? 10800.0f : (bSingle ? 33000.0f : 22000.0f);
    bClassicOptics = Classic != nullptr;
    bMainBeam = false;
    if (Classic)
    {
        BeamIntensity = Classic->DippedCandelas;
        MainBeamIntensity = Classic->MainCandelas;
    }
    constexpr TCHAR OpticsPackage[] = TEXT("/Game/ModelLibrary/RanwarNightLighting/M_RanwarDippedHeadlamp");
    UMaterialInterface* Optics = FPackageName::DoesPackageExist(OpticsPackage, nullptr, false)
        ? LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/ModelLibrary/RanwarNightLighting/M_RanwarDippedHeadlamp.M_RanwarDippedHeadlamp")) : nullptr;
    DippedOptics = Optics;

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
            Beam->SetupAttachment(&BeamFrame);
            Beam->SetMobility(EComponentMobility::Movable);
            Beam->ComponentTags.Add(TEXT("RanwarHeadlamp"));
            Beam->SetIntensityUnits(ELightUnits::Candelas);
            Beam->SetVisibility(false);
            Beams.Add(Beam);
            Beam->RegisterComponent();
        }

        USpotLightComponent& Beam = *Beams[Index];
        if (Beam.GetAttachParent() != &BeamFrame)
        {
            Beam.AttachToComponent(&BeamFrame, FAttachmentTransformRules::KeepRelativeTransform);
        }
        Beam.SetRelativeLocation(LensFrame ? LensOffset : FVector(Nose + 7.0, Lateral * Side, LensHeight(Kind)));
        Beam.SetRelativeRotation(FRotator(bClassicOptics ? -2.6 : -4.4, Side * 1.4, 0.0));
        Beam.SetLightColor(bClassicOptics ? FLinearColor(1.0f, 0.81f, 0.58f)
            : (Kind == ERanwarVehicleKind::BestBus
                ? FLinearColor(1.0f, 0.82f, 0.61f) : FLinearColor(1.0f, 0.91f, 0.81f)));
        Beam.SetInnerConeAngle(Optics ? 23.0f : 10.0f);
        Beam.SetOuterConeAngle(Optics ? 33.0f : 27.0f);
        Beam.SetLightFunctionMaterial(Optics);
        Beam.SetAttenuationRadius(bClassicOptics ? 4400.0f : (bTraffic ? 2500.0f : 4300.0f));
        Beam.SetCastShadows(!bTraffic && Index == 0);
    }
    ConfigureReflector(BeamFrame, Classic);
    ConfigureRearLamps(Frame, ClassicTailFrame, Classic);
    UpdateBeams();
}

void URanwarVehicleHeadlamps::ConfigureReflector(UStaticMeshComponent& Frame, const FRanwarClassicLampProfile* Classic)
{
    if (UStaticMeshComponent* Previous = ReflectorFrame.Get();
        Previous && ReflectorFinish && Previous->GetMaterial(ReflectorSlot) == ReflectorFinish.Get())
    {
        Previous->SetMaterial(ReflectorSlot, nullptr);
    }
    ReflectorFrame.Reset();
    ReflectorFinish = nullptr;
    ReflectorSlot = INDEX_NONE;
    if (Classic && Classic->ReflectorMaterial)
    {
        ReflectorSlot = Frame.GetMaterialIndex(Classic->ReflectorSlot);
        if (ReflectorSlot != INDEX_NONE)
        {
            ReflectorFrame = &Frame;
            ReflectorFinish = Frame.CreateDynamicMaterialInstance(ReflectorSlot, Classic->ReflectorMaterial.Get());
        }
    }
}

void URanwarVehicleHeadlamps::ConfigureRearLamps(UStaticMeshComponent& Frame,
    UStaticMeshComponent* ClassicTailFrame, const FRanwarClassicLampProfile* Classic)
{
    if (UStaticMeshComponent* Previous = RearLampFrame.Get())
    {
        for (const FRanwarRearLampBinding& Lamp : RearLamps)
        {
            if (Previous->GetMaterial(Lamp.Slot) == Lamp.EmissiveFinish.Get())
            {
                Previous->SetMaterial(Lamp.Slot,
                    Previous->GetStaticMesh() == RearLampMesh.Get() ? Lamp.LensFinish.Get() : nullptr);
            }
        }
    }
    RearLampFrame.Reset();
    RearLampMesh.Reset();
    DeformedBody.Reset();
    DeformedBodyLOD = INDEX_NONE;
    RearLamps.Reset();
    if (AtlasRearLenses)
    {
        AtlasRearLenses->DestroyComponent();
        AtlasRearLenses = nullptr;
        AtlasRearLensFinish = nullptr;
    }
    if (Classic && ClassicTailFrame && Classic->TailMaterial)
    {
        const int32 Slot = ClassicTailFrame->GetMaterialIndex(Classic->TailSlot);
        if (Slot != INDEX_NONE)
        {
            RearLampFrame = ClassicTailFrame;
            RearLampMesh = ClassicTailFrame->GetStaticMesh();
            FRanwarRearLampBinding& Lamp = RearLamps.AddDefaulted_GetRef();
            Lamp.Slot = Slot;
            Lamp.LensFinish = ClassicTailFrame->GetMaterial(Slot);
            Lamp.EmissiveFinish = ClassicTailFrame->CreateDynamicMaterialInstance(Slot, Classic->TailMaterial.Get());
            Lamp.bClassic = true;
            return;
        }
    }
    const UStaticMesh* Mesh = Frame.GetStaticMesh();
    if (!Mesh)
    {
        return;
    }

    const FString MeshPath = Mesh->GetPathName();
    const TArray<FStaticMaterial>& Materials = Mesh->GetStaticMaterials();
    for (int32 Index = 0; Index < Materials.Num(); ++Index)
    {
        UMaterialInterface* Finish = Frame.GetMaterial(Index);
        if (!Finish)
        {
            continue;
        }

        const FString Slot = NormalizeLampSlot(Materials[Index].MaterialSlotName);
        const FString FinishName = NormalizeLampSlot(Finish->GetFName());
        const bool bHighStop = Slot == TEXT("hatchbackhighstop") || FinishName == TEXT("hatchbackhighstop");
        const bool bWagonR = bHighStop || Slot == TEXT("hatchbacktailstop") || FinishName == TEXT("hatchbacktailstop");
        if (!bWagonR && !IsStopLens(Slot, MeshPath) && !IsStopLens(FinishName, MeshPath))
        {
            continue;
        }

        UMaterialInterface* Optics = bWagonR ? Finish : LoadRearLensOptics();
        if (!Optics)
        {
            continue;
        }
        FRanwarRearLampBinding& Lamp = RearLamps.AddDefaulted_GetRef();
        Lamp.Slot = Index;
        Lamp.LensFinish = Finish;
        Lamp.EmissiveFinish = UMaterialInstanceDynamic::Create(Optics, this);
        Lamp.bHighStop = bHighStop;
        Lamp.bSwitchFinish = !bWagonR;
    }
    RearLampFrame = &Frame;
    RearLampMesh = Frame.GetStaticMesh();
    if (RearLamps.IsEmpty())
    {
        ConfigureAtlasRearLamps(Frame, MeshPath);
    }
}

void URanwarVehicleHeadlamps::ConfigureAtlasRearLamps(UStaticMeshComponent& Frame, const FString& MeshPath)
{
    // Boundaries measured on each red stop region of the imported body, in local Unreal centimeters.
    // The Nano's bumper reflector and front amber lens both belong to other regions.
    const bool bAmbassador = MeshPath.Contains(TEXT("Ambassador"));
    const bool bNano = MeshPath.Contains(TEXT("Nano"));
    if (!bAmbassador && !bNano)
    {
        return;
    }
    UMaterialInterface* Optics = LoadRearLensOptics();
    if (!Optics)
    {
        return;
    }

    const TArray<FVector> LensOutline = bAmbassador
        ? TArray<FVector>{{-224.5, 66.5, 88.0}, {-224.5, 77.5, 88.0},
            {-224.5, 76.5, 93.0}, {-224.5, 75.0, 95.0}, {-224.5, 68.0, 95.0}, {-224.5, 66.5, 93.0}}
        : TArray<FVector>{{-132.0, 62.3, 111.5}, {-132.0, 66.8, 111.5},
            {-125.0, 66.7, 125.0}, {-122.0, 65.5, 129.0}, {-122.0, 60.8, 129.0}, {-125.0, 60.7, 125.0}};
    TArray<FVector> Vertices;
    TArray<int32> Triangles;
    TArray<FVector> Normals;
    for (double Side : {-1.0, 1.0})
    {
        const int32 Start = Vertices.Num();
        for (FVector Point : LensOutline)
        {
            Point.Y *= Side;
            Vertices.Add(Point);
            Normals.Add(FVector(-1.0, 0.0, 0.0));
        }
        for (int32 Index = 1; Index < LensOutline.Num() - 1; ++Index)
        {
            Triangles.Append({Start, Start + Index + (Side < 0.0 ? 1 : 0), Start + Index + (Side > 0.0 ? 1 : 0)});
        }
    }

    AtlasRearLenses = NewObject<UProceduralMeshComponent>(GetOwner());
    AtlasRearLenses->SetupAttachment(&Frame);
    AtlasRearLenses->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    AtlasRearLenses->SetCastShadow(false);
    AtlasRearLenses->SetVisibility(false);
    AtlasRearLenses->ComponentTags.Add(TEXT("RanwarRearStopLens"));
    AtlasRearLensFinish = UMaterialInstanceDynamic::Create(Optics, this);
    AtlasRearLenses->CreateMeshSection(0, Vertices, Triangles, Normals, {}, {}, {}, false);
    AtlasRearLenses->SetMaterial(0, AtlasRearLensFinish);
    AtlasRearLenses->RegisterComponent();
}

void URanwarVehicleHeadlamps::SetPowered(bool bNewPowered)
{
    bPowered = bNewPowered;
    if (!bPowered)
    {
        bBrakePressed = false;
        bMainBeam = false;
    }
    SetComponentTickEnabled(bPowered);
    UpdateBeams();
}

void URanwarVehicleHeadlamps::ToggleMainBeam()
{
    if (bClassicOptics && bPowered)
    {
        bMainBeam = !bMainBeam;
        UpdateBeams();
    }
}

void URanwarVehicleHeadlamps::SetBrakePressed(bool bNewBrakePressed)
{
    if (bBrakePressed != bNewBrakePressed)
    {
        bBrakePressed = bNewBrakePressed;
        UpdateBeams();
    }
}

void URanwarVehicleHeadlamps::SetDeformedBody(UStaticMeshComponent& Source, UProceduralMeshComponent& Display, int32 SourceLOD)
{
    if (RearLampFrame.Get() == &Source)
    {
        DeformedBody = &Display;
        DeformedBodyLOD = SourceLOD;
    }
}

void URanwarVehicleHeadlamps::SetDeformedLensMaterial(int32 Slot, UMaterialInterface* Finish)
{
    UProceduralMeshComponent* Display = DeformedBody.Get();
    const UStaticMesh* Mesh = RearLampMesh.Get();
    const FStaticMeshRenderData* RenderData = Mesh ? Mesh->GetRenderData() : nullptr;
    if (!Display || !RenderData || !RenderData->LODResources.IsValidIndex(DeformedBodyLOD))
    {
        return;
    }

    const auto& Sections = RenderData->LODResources[DeformedBodyLOD].Sections;
    for (int32 Section = 0; Section < Sections.Num(); ++Section)
    {
        if (Sections[Section].MaterialIndex == Slot && Display->GetProcMeshSection(Section))
        {
            Display->SetMaterial(Section, Finish);
        }
    }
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
    const bool bHigh = bClassicOptics && bPowered && bMainBeam;
    const float Weight = bHigh ? 1.0f : (bPowered && Clock ? Clock->GetNightLightWeight() : 0.0f);
    const bool bLit = Weight > 0.02f;
    for (USpotLightComponent* Beam : Beams)
    {
        if (bClassicOptics)
        {
            Beam->SetRelativeRotation(FRotator(bHigh ? -0.8 : -2.6, 0.0, 0.0));
            Beam->SetInnerConeAngle(bHigh ? 8.0f : (DippedOptics ? 23.0f : 10.0f));
            Beam->SetOuterConeAngle(bHigh ? 18.0f : (DippedOptics ? 33.0f : 27.0f));
            Beam->SetAttenuationRadius(bHigh ? 6500.0f : 4400.0f);
            Beam->SetLightFunctionMaterial(bHigh ? nullptr : DippedOptics.Get());
        }
        Beam->SetVisibility(bLit);
        if (bLit)
        {
            Beam->SetIntensity(Weight * (bHigh ? MainBeamIntensity : BeamIntensity));
        }
    }

    if (ReflectorFinish)
    {
        ReflectorFinish->SetScalarParameterValue(ClassicLampLevel, bLit ? Weight * (bHigh ? 1.2f : 0.78f) : 0.0f);
    }
    const bool bStop = bPowered && bBrakePressed;
    if (AtlasRearLenses && AtlasRearLensFinish)
    {
        const float Level = bStop ? 2.5f : (bLit ? Weight * 0.22f : 0.0f);
        AtlasRearLensFinish->SetScalarParameterValue(RearLampLevel, Level);
        AtlasRearLenses->SetVisibility(Level > 0.0f);
    }
    if (UStaticMeshComponent* Frame = RearLampFrame.Get())
    {
        for (const FRanwarRearLampBinding& Lamp : RearLamps)
        {
            if (!Lamp.EmissiveFinish)
            {
                continue;
            }
            const float StopLevel = Lamp.bClassic ? 1.0f : (Lamp.bHighStop ? 2.0f : 2.5f);
            const float Level = bStop ? StopLevel : (bLit && !Lamp.bHighStop ? Weight * 0.22f : 0.0f);
            Lamp.EmissiveFinish->SetScalarParameterValue(Lamp.bClassic ? ClassicLampLevel : RearLampLevel, Level);
            UMaterialInterface* Finish = Lamp.bSwitchFinish && Level == 0.0f
                ? Lamp.LensFinish.Get() : Lamp.EmissiveFinish.Get();
            if (Frame->GetMaterial(Lamp.Slot) != Finish)
            {
                Frame->SetMaterial(Lamp.Slot, Finish);
                SetDeformedLensMaterial(Lamp.Slot, Finish);
            }
        }
    }
}

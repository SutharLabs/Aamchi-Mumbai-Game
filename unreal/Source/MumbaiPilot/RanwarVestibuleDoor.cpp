#include "RanwarVestibuleDoor.h"

#include "CollisionQueryParams.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "KismetProceduralMeshLibrary.h"
#include "Materials/Material.h"
#include "ProceduralMeshComponent.h"
#include "RanwarGame.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    constexpr double ReachCm = 145.0;
    constexpr double SwingRate = 150.0;
    constexpr double MaxSwingProbeDegrees = 3.0;
    constexpr double ShutterSpeedCm = 160.0;
    constexpr double LeafHalfThicknessCm = 2.1;

    DEFINE_LOG_CATEGORY_STATIC(LogRanwarVestibuleDoor, Log, All);

    struct FDoorSurface
    {
        FString Material;
        FLinearColor Color = FLinearColor::White;
        TArray<FVector> Vertices;
        TArray<FVector> Normals;
        TArray<FVector2D> UVs;
        TArray<int32> Triangles;
    };

    bool ReadComponents(const TSharedPtr<FJsonValue>& Value, TArrayView<double> Components)
    {
        const TArray<TSharedPtr<FJsonValue>>* Array = nullptr;
        if (!Value.IsValid() || !Value->TryGetArray(Array) || Array->Num() != Components.Num())
        {
            return false;
        }
        for (int32 Index = 0; Index < Components.Num(); ++Index)
        {
            if (!(*Array)[Index]->TryGetNumber(Components[Index]) || !FMath::IsFinite(Components[Index]))
            {
                return false;
            }
        }
        return true;
    }

    // The exchange uses along, up, outward. Door actors face along the leaf, with local +Y inward.
    FVector ToDoorVector(const double (&Components)[3], double Scale)
    {
        return FVector(Components[0], -Components[2], Components[1]) * Scale;
    }

    bool ReadDoorSurface(const TSharedPtr<FJsonValue>& Value, FDoorSurface& Surface)
    {
        const TSharedPtr<FJsonObject>* Object = nullptr;
        const TArray<TSharedPtr<FJsonValue>>* Vertices = nullptr;
        const TArray<TSharedPtr<FJsonValue>>* Normals = nullptr;
        const TArray<TSharedPtr<FJsonValue>>* UVs = nullptr;
        const TArray<TSharedPtr<FJsonValue>>* Triangles = nullptr;
        if (!Value->TryGetObject(Object)
            || !(*Object)->TryGetStringField(TEXT("material"), Surface.Material)
            || !(*Object)->TryGetArrayField(TEXT("vertices"), Vertices)
            || !(*Object)->TryGetArrayField(TEXT("normals"), Normals)
            || !(*Object)->TryGetArrayField(TEXT("uvs"), UVs)
            || !(*Object)->TryGetArrayField(TEXT("triangles"), Triangles)
            || Vertices->Num() < 3 || Normals->Num() != Vertices->Num()
            || (!UVs->IsEmpty() && UVs->Num() != Vertices->Num())
            || Triangles->IsEmpty() || Triangles->Num() % 3 != 0)
        {
            return false;
        }
        const TSharedPtr<FJsonValue> ColorValue = (*Object)->TryGetField(TEXT("color"));
        double RGBA[4];
        if (!ReadComponents(ColorValue, MakeArrayView(RGBA)))
        {
            return false;
        }
        Surface.Color = FLinearColor(static_cast<float>(RGBA[0]), static_cast<float>(RGBA[1]),
            static_cast<float>(RGBA[2]), static_cast<float>(RGBA[3]));
        Surface.Vertices.Reserve(Vertices->Num());
        Surface.Normals.Reserve(Vertices->Num());
        Surface.UVs.Reserve(Vertices->Num());
        for (int32 Index = 0; Index < Vertices->Num(); ++Index)
        {
            double Position[3];
            double Normal[3];
            double UV[2] = {0.0, 0.0};
            if (!ReadComponents((*Vertices)[Index], MakeArrayView(Position))
                || !ReadComponents((*Normals)[Index], MakeArrayView(Normal))
                || (!UVs->IsEmpty() && !ReadComponents((*UVs)[Index], MakeArrayView(UV))))
            {
                return false;
            }
            Surface.Vertices.Add(ToDoorVector(Position, 100.0));
            Surface.Normals.Add(ToDoorVector(Normal, 1.0).GetSafeNormal());
            Surface.UVs.Emplace(UV[0], UV[1]);
        }
        Surface.Triangles.Reserve(Triangles->Num());
        for (const TSharedPtr<FJsonValue>& IndexValue : *Triangles)
        {
            double Index = 0.0;
            if (!IndexValue->TryGetNumber(Index) || Index < 0.0 || Index >= Vertices->Num()
                || Index != FMath::FloorToDouble(Index))
            {
                return false;
            }
            Surface.Triangles.Add(static_cast<int32>(Index));
        }
        for (int32 Index = 0; Index < Surface.Triangles.Num(); Index += 3)
        {
            const int32 A = Surface.Triangles[Index];
            const int32 B = Surface.Triangles[Index + 1];
            const int32 C = Surface.Triangles[Index + 2];
            const FVector GeometricNormal = FVector::CrossProduct(Surface.Vertices[B] - Surface.Vertices[A],
                Surface.Vertices[C] - Surface.Vertices[A]);
            const FVector SurfaceNormal = Surface.Normals[A] + Surface.Normals[B] + Surface.Normals[C];
            // ProceduralMeshComponent uses Unreal's clockwise front winding.
            if (FVector::DotProduct(GeometricNormal, SurfaceNormal) > 0.0)
            {
                Swap(Surface.Triangles[Index + 1], Surface.Triangles[Index + 2]);
            }
        }
        return true;
    }
}

ARanwarVestibuleDoor::ARanwarVestibuleDoor()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("VestibuleHinge"));
    LeafPivot = CreateDefaultSubobject<USceneComponent>(TEXT("LeafPivot"));
    LeafPivot->SetupAttachment(RootComponent);
    LeafMesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("LeafMesh"));
    LeafMesh->SetupAttachment(LeafPivot);
    LeafMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    LeafMesh->SetGenerateOverlapEvents(false);
    LeafCollider = CreateDefaultSubobject<UBoxComponent>(TEXT("LeafCollider"));
    LeafCollider->SetupAttachment(LeafPivot);
    LeafCollider->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    LeafCollider->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    LeafCollider->SetGenerateOverlapEvents(false);
    LeafCollider->CanCharacterStepUpOn = ECB_No;
}

void ARanwarVestibuleDoor::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    RebuildDoor();
}

void ARanwarVestibuleDoor::BeginPlay()
{
    Super::BeginPlay();
    // Procedural sections are runtime geometry and must be rebuilt for cooked levels.
    RebuildDoor();
}

UMaterialInterface* ARanwarVestibuleDoor::ResolveMaterial(const FString& Name)
{
    if (const TObjectPtr<UMaterialInterface>* Cached = SurfaceMaterials.Find(Name); Cached && Cached->Get())
    {
        return Cached->Get();
    }
    if (!Name.StartsWith(TEXT("mat_L2_entry_")) || Name.Contains(TEXT("/")) || Name.Contains(TEXT(".")))
    {
        return nullptr;
    }
    const FString Path = FString::Printf(TEXT("/Game/Ranwar/V1/Tiles/ranwar-v1/Materials/%s.%s"), *Name, *Name);
    if (UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn))
    {
        SurfaceMaterials.Add(Name, Material);
        return Material;
    }
    return nullptr;
}

void ARanwarVestibuleDoor::RebuildDoor()
{
    bConfigured = false;
    bWantsOpen = false;
    CurrentYaw = 0.0;
    ShutterLift = 0.0;
    SetActorTickEnabled(false);
    LeafPivot->SetRelativeRotation(FRotator::ZeroRotator);
    LeafMesh->SetRelativeLocation(FVector::ZeroVector);
    LeafMesh->SetRelativeScale3D(FVector::OneVector);
    LeafMesh->SetVisibility(true);
    LeafCollider->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    LeafMesh->ClearAllMeshSections();
    if (DoorDataJson.IsEmpty())
    {
        return;
    }

    TSharedPtr<FJsonObject> Data;
    double WidthM = 0.0;
    double HeightM = 0.0;
    const TArray<TSharedPtr<FJsonValue>>* Sections = nullptr;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(DoorDataJson), Data) || !Data.IsValid())
    {
        UE_LOG(LogRanwarVestibuleDoor, Warning, TEXT("Invalid door data on %s."), *GetPathName());
        return;
    }
    FString Kind;
    Data->TryGetStringField(TEXT("kind"), Kind);
    bGate = Kind == TEXT("gate");
    bShutter = Kind == TEXT("shutter");
    const bool bValidMotion = bShutter
        || (Data->TryGetNumberField(TEXT("swing_degrees"), SwingDegrees)
            && FMath::IsWithinInclusive(FMath::Abs(SwingDegrees), 60.0, 92.0));
    if (!Data->TryGetStringField(TEXT("id"), DoorIdentifier) || DoorIdentifier.IsEmpty()
        || !Data->TryGetNumberField(TEXT("width_m"), WidthM) || !FMath::IsWithinInclusive(WidthM, 0.65, 1.20)
        || !Data->TryGetNumberField(TEXT("height_m"), HeightM)
        || !FMath::IsWithinInclusive(HeightM, bGate ? 0.70 : 1.80, 2.50)
        || !bValidMotion
        || !Data->TryGetArrayField(TEXT("sections"), Sections) || Sections->IsEmpty())
    {
        UE_LOG(LogRanwarVestibuleDoor, Warning, TEXT("Invalid door geometry on %s."), *GetPathName());
        return;
    }
    TArray<FDoorSurface> Surfaces;
    Surfaces.Reserve(Sections->Num());
    for (const TSharedPtr<FJsonValue>& Section : *Sections)
    {
        if (!ReadDoorSurface(Section, Surfaces.AddDefaulted_GetRef()))
        {
            UE_LOG(LogRanwarVestibuleDoor, Warning, TEXT("Invalid door surface on %s."), *GetPathName());
            return;
        }
    }
    for (int32 Index = 0; Index < Surfaces.Num(); ++Index)
    {
        const FDoorSurface& Surface = Surfaces[Index];
        UMaterialInterface* Material = ResolveMaterial(Surface.Material);
        TArray<FLinearColor> VertexColors;
        VertexColors.Init(Material ? FLinearColor::White : Surface.Color, Surface.Vertices.Num());
        TArray<FVector> DerivedNormals;
        TArray<FProcMeshTangent> Tangents;
        UKismetProceduralMeshLibrary::CalculateTangentsForMesh(Surface.Vertices, Surface.Triangles,
            Surface.UVs, DerivedNormals, Tangents);
        LeafMesh->CreateMeshSection_LinearColor(Index, Surface.Vertices, Surface.Triangles,
            Surface.Normals, Surface.UVs, VertexColors, Tangents, false);
        if (!Material)
        {
            Material = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Engine/EngineDebugMaterials/VertexColorMaterial.VertexColorMaterial"), nullptr, LOAD_NoWarn);
        }
        LeafMesh->SetMaterial(Index, Material ? Material : UMaterial::GetDefaultMaterial(MD_Surface));
    }
    LeafWidth = WidthM * 100.0;
    LeafHeight = HeightM * 100.0;
    LeafCollider->SetBoxExtent({LeafWidth * 0.5, LeafHalfThicknessCm, LeafHeight * 0.5}, false);
    LeafCollider->SetRelativeLocation({LeafWidth * 0.5, bShutter ? 0.0 : -0.9, LeafHeight * 0.5});
    LeafCollider->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    bConfigured = true;
}

FVector ARanwarVestibuleDoor::GetInteractionPoint() const
{
    return GetActorTransform().TransformPosition({LeafWidth * 0.5, 0.0, LeafHeight * 0.55});
}

FVector ARanwarVestibuleDoor::GetInwardDirection() const
{
    return GetActorRightVector() * (bShutter ? 1.0 : FMath::Sign(SwingDegrees));
}

bool ARanwarVestibuleDoor::CanInteractWith(const ARanwarCharacter& Character) const
{
    UWorld* World = GetWorld();
    if (!bConfigured || !World || Character.GetWorld() != World || !Character.IsPlayerControlled()
        || Character.GetHealth() <= 0.0f)
    {
        return false;
    }
    const FVector Point = GetInteractionPoint();
    const FVector Player = Character.GetActorLocation();
    const FVector Feet = Player - FVector(0.0, 0.0, Character.GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
    const FVector LocalFeet = GetActorTransform().InverseTransformPosition(Feet);
    const FVector Horizontal(Point.X - Player.X, Point.Y - Player.Y, 0.0);
    if (LocalFeet.Z < -36.0 || LocalFeet.Z > 34.0
        || LocalFeet.X < -42.0 || LocalFeet.X > LeafWidth + 42.0
        || Horizontal.SizeSquared() > FMath::Square(ReachCm))
    {
        return false;
    }
    const FVector Heading = FRotator(0.0, Character.GetControlRotation().Yaw, 0.0).Vector();
    if (Horizontal.SizeSquared() > FMath::Square(24.0)
        && FVector::DotProduct(Horizontal.GetSafeNormal(), Heading) < 0.35)
    {
        return false;
    }
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVestibuleReach), true, &Character);
    Query.AddIgnoredActor(this);
    return !World->LineTraceTestByChannel(Character.GetPawnViewLocation(), Point, ECC_Visibility, Query);
}

bool ARanwarVestibuleDoor::TryToggle(ARanwarCharacter& Character)
{
    if (!CanInteractWith(Character))
    {
        return false;
    }
    bWantsOpen = !bWantsOpen;
    SetActorTickEnabled(true);
    return true;
}

FText ARanwarVestibuleDoor::GetPrompt() const
{
    if (bShutter)
    {
        return bWantsOpen ? NSLOCTEXT("Ranwar", "CloseShopShutter", "Lower shutter (E / B)")
            : NSLOCTEXT("Ranwar", "OpenShopShutter", "Raise shutter (E / B)");
    }
    if (bGate)
    {
        return bWantsOpen ? NSLOCTEXT("Ranwar", "CloseCompoundGate", "Close gate (E / B)")
            : NSLOCTEXT("Ranwar", "OpenCompoundGate", "Open gate (E / B)");
    }
    return bWantsOpen ? NSLOCTEXT("Ranwar", "CloseVestibuleDoor", "Close front door (E / B)")
        : NSLOCTEXT("Ranwar", "OpenVestibuleDoor", "Open front door (E / B)");
}

bool ARanwarVestibuleDoor::IsFullyOpen() const
{
    return bConfigured && (bShutter ? FMath::IsNearlyEqual(ShutterLift, LeafHeight)
        : FMath::IsNearlyEqual(CurrentYaw, SwingDegrees));
}

bool ARanwarVestibuleDoor::IsFullyClosed() const
{
    return bConfigured && FMath::IsNearlyZero(bShutter ? ShutterLift : CurrentYaw);
}

bool ARanwarVestibuleDoor::IsSwingClear(double Yaw) const
{
    const FQuat SwingRotation(FVector::UpVector, FMath::DegreesToRadians(Yaw));
    const FTransform Frame = GetActorTransform();
    const FVector Center = Frame.TransformPosition(SwingRotation.RotateVector(LeafCollider->GetRelativeLocation()));
    const FQuat Orientation = Frame.GetRotation() * SwingRotation;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVestibuleSwing), false, this);
    const FCollisionObjectQueryParams Pawns(ECC_Pawn);
    return !GetWorld()->OverlapAnyTestByObjectType(Center, Orientation, Pawns,
        FCollisionShape::MakeBox(LeafCollider->GetScaledBoxExtent()), Query);
}

void ARanwarVestibuleDoor::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bShutter)
    {
        MoveShutter(DeltaSeconds);
        return;
    }
    const double TargetYaw = bWantsOpen ? SwingDegrees : 0.0;
    double RemainingTravel = SwingRate * FMath::Min(static_cast<double>(DeltaSeconds), 0.08);
    while (RemainingTravel > UE_SMALL_NUMBER && !FMath::IsNearlyEqual(CurrentYaw, TargetYaw))
    {
        const double StepLimit = FMath::Min(RemainingTravel, MaxSwingProbeDegrees);
        const double Step = FMath::Clamp(TargetYaw - CurrentYaw, -StepLimit, StepLimit);
        const double NextYaw = CurrentYaw + Step;
        if (!IsSwingClear(NextYaw))
        {
            // A closing door reverses toward its open stop when a person is in the swing.
            bWantsOpen = true;
            return;
        }
        CurrentYaw = NextYaw;
        LeafPivot->SetRelativeRotation(FRotator(0.0, CurrentYaw, 0.0));
        RemainingTravel -= FMath::Abs(Step);
    }
    if (FMath::IsNearlyEqual(CurrentYaw, TargetYaw))
    {
        SetActorTickEnabled(false);
    }
}

void ARanwarVestibuleDoor::MoveShutter(float DeltaSeconds)
{
    const double Target = bWantsOpen ? LeafHeight : 0.0;
    const double Step = ShutterSpeedCm * FMath::Min(static_cast<double>(DeltaSeconds), 0.08);
    const double Next = ShutterLift + FMath::Clamp(Target - ShutterLift, -Step, Step);
    const double Exposed = LeafHeight - Next;
    const FVector Extent(LeafWidth * 0.5, LeafHalfThicknessCm, Exposed * 0.5);
    const FVector Center(LeafWidth * 0.5, 0.0, Next + Extent.Z);
    if (!bWantsOpen)
    {
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarShopShutter), false, this);
        const FCollisionObjectQueryParams Pawns(ECC_Pawn);
        if (GetWorld()->OverlapAnyTestByObjectType(GetActorTransform().TransformPosition(Center),
                GetActorQuat(), Pawns, FCollisionShape::MakeBox(Extent), Query))
        {
            bWantsOpen = true;
            return;
        }
    }
    ShutterLift = Next;
    const bool bExposed = Exposed > UE_KINDA_SMALL_NUMBER;
    if (bExposed)
    {
        LeafMesh->SetRelativeLocation(FVector(0.0, 0.0, Next));
        LeafMesh->SetRelativeScale3D(FVector(1.0, 1.0, Exposed / LeafHeight));
        LeafCollider->SetBoxExtent(Extent, false);
        LeafCollider->SetRelativeLocation(Center);
    }
    LeafMesh->SetVisibility(bExposed);
    LeafCollider->SetCollisionEnabled(bExposed ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
    if (FMath::IsNearlyEqual(ShutterLift, Target))
    {
        SetActorTickEnabled(false);
    }
}

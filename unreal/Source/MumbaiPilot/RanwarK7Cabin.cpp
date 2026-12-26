#include "RanwarVehicle.h"

#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "RanwarGame.h"

#define LOCTEXT_NAMESPACE "RanwarK7Cabin"

namespace
{
    constexpr int32 DoorCount = 2;
    constexpr int32 LeavesPerDoor = 2;
    constexpr double FloorHeight = 65.0;
    constexpr double RearOfCabin = -399.0;
    constexpr double FrontOfCabin = 408.0;
    constexpr double CurbSide = -123.6;
    constexpr double RoofUnderside = 259.75;
    constexpr double DoorHeader = 248.0;
    constexpr double DoorReach = 126.0;
    constexpr double DoorOperatingSpeed = 6.0;
    constexpr double DoorTravelPerSecond = 1.55;

    struct FDoorway
    {
        double Rear;
        double Front;

        double Center() const { return (Rear + Front) * 0.5; }
    };

    // The leaf hinges, door cutouts and step sections share the body GLB's local axes and origin.
    constexpr FDoorway Doorways[DoorCount] = {{295.0, 391.157}, {19.740, 109.247}};

    UBoxComponent* AddCabinBox(ARanwarVehicle& Vehicle, USceneComponent& Parent,
        const FVector& Min, const FVector& Max, bool bStep)
    {
        UBoxComponent* Box = NewObject<UBoxComponent>(&Vehicle);
        Box->SetMobility(EComponentMobility::Movable);
        Box->SetupAttachment(&Parent);
        Box->SetBoxExtent((Max - Min) * 0.5, false);
        Box->SetRelativeLocation((Min + Max) * 0.5);
        Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Box->SetCollisionObjectType(ECC_WorldDynamic);
        Box->SetCollisionResponseToAllChannels(ECR_Ignore);
        Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
        Box->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
        Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        Box->CanCharacterStepUpOn = bStep ? ECB_Yes : ECB_No;
        Box->SetGenerateOverlapEvents(false);
        Box->SetCanEverAffectNavigation(false);
        Box->RegisterComponent();
        return Box;
    }

    FVector GetFeet(const ARanwarCharacter& Character)
    {
        return Character.GetActorLocation() - FVector::UpVector * Character.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    }
}

void ARanwarVehicle::ConfigureK7Cabin(const URanwarVehicleVisualProfile* Profile)
{
    if (HasWalkableK7Cabin())
    {
        Chassis->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
        Chassis->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
        Chassis->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    }
    for (UBoxComponent* Box : K7CabinColliders) { Box->DestroyComponent(); }
    for (UBoxComponent* Box : K7DoorColliders) { Box->DestroyComponent(); }
    for (UStaticMeshComponent* Leaf : K7DoorMeshes) { Leaf->DestroyComponent(); }
    K7CabinColliders.Reset();
    K7DoorColliders.Reset();
    K7DoorMeshes.Reset();
    for (FK7DoorState& Door : K7Doors) { Door = {}; }

    if (!IsBus() || !Profile || Profile->K7DoorLeaves.Num() != DoorCount * LeavesPerDoor)
    {
        return;
    }

    for (const FRanwarK7DoorLeaf& Entry : Profile->K7DoorLeaves)
    {
        UStaticMeshComponent* Leaf = NewObject<UStaticMeshComponent>(this);
        Leaf->SetMobility(EComponentMobility::Movable);
        Leaf->SetupAttachment(VehicleMesh);
        Leaf->SetRelativeLocation(Entry.Pivot);
        Leaf->SetStaticMesh(Entry.Mesh.Get());
        Leaf->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Leaf->SetGenerateOverlapEvents(false);
        Leaf->SetCanEverAffectNavigation(false);
        Leaf->ComponentTags.Add(TEXT("K7DoorLeaf"));
        Leaf->RegisterComponent();
        K7DoorMeshes.Add(Leaf);

        const FBox Bounds = Entry.Mesh->GetBoundingBox();
        K7DoorColliders.Add(AddCabinBox(*this, *Leaf, Bounds.Min, Bounds.Max, false));
    }

    const auto Add = [this](const FVector& Min, const FVector& Max, bool bStep = false)
    {
        K7CabinColliders.Add(AddCabinBox(*this, *VehicleMesh, Min, Max, bStep));
    };

    Add({RearOfCabin, -103.0, 58.0}, {FrontOfCabin, 116.0, FloorHeight}, true);
    Add({RearOfCabin, 116.0, 42.0}, {FrontOfCabin, 123.0, RoofUnderside});
    Add({RearOfCabin - 12.0, -116.0, 42.0}, {RearOfCabin, 116.0, RoofUnderside});
    Add({FrontOfCabin, -116.0, 42.0}, {FrontOfCabin + 12.0, 116.0, RoofUnderside});
    Add({RearOfCabin, -116.0, RoofUnderside}, {FrontOfCabin, 116.0, RoofUnderside + 10.0});

    // Keep the fixed curb wall and deck continuous everywhere outside the two door openings.
    const FDoorway FixedCurb[] = {
        {RearOfCabin, Doorways[1].Rear}, {Doorways[1].Front, Doorways[0].Rear}, {Doorways[0].Front, FrontOfCabin}
    };
    for (const FDoorway& Wall : FixedCurb)
    {
        Add({Wall.Rear, CurbSide, 44.0}, {Wall.Front, -116.0, RoofUnderside});
        Add({Wall.Rear, -116.0, 58.0}, {Wall.Front, -103.0, FloorHeight}, true);
    }
    for (const FDoorway& Door : Doorways)
    {
        Add({Door.Rear, CurbSide, DoorHeader}, {Door.Front, -115.0, RoofUnderside});
        Add({Door.Rear + 5.0, -137.0, 17.8}, {Door.Front - 5.0, -121.0, 25.0}, true);
        Add({Door.Rear, -124.0, 41.0}, {Door.Front, -111.0, 47.5}, true);
        Add({Door.Rear, -111.0, 51.0}, {Door.Front, -103.0, 59.0}, true);
    }
    // Both seat banks leave a measured 94.6 cm clear aisle. The driver seat is on the road side.
    const FDoorway SeatRows[] = {
        {-330.41, -268.50}, {-217.88, -173.50}, {-135.72, -99.99},
        {-68.98, -33.26}, {127.31, 165.50}, {206.12, 250.50}
    };
    for (const FDoorway& Row : SeatRows)
    {
        Add({Row.Rear, -111.215, FloorHeight}, {Row.Front, -47.3183, 171.5});
        Add({Row.Rear, 47.3183, FloorHeight}, {Row.Front, 111.215, 171.5});
    }
    Add({298.43, 41.08, FloorHeight}, {338.60, 86.52, 114.0});

    Chassis->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    Chassis->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    Chassis->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
}

bool ARanwarVehicle::HasWalkableK7Cabin() const
{
    return K7DoorMeshes.Num() == DoorCount * LeavesPerDoor && !K7CabinColliders.IsEmpty();
}

FVector ARanwarVehicle::GetK7DoorWorldPoint(int32 DoorIndex) const
{
    return DoorIndex >= 0 && DoorIndex < DoorCount
        ? VehicleMesh->GetComponentTransform().TransformPosition({Doorways[DoorIndex].Center(), CurbSide, 47.5})
        : GetActorLocation();
}

int32 ARanwarVehicle::FindK7Door(const ARanwarCharacter& Character) const
{
    if (!HasWalkableK7Cabin() || HasDriver() || GetController() || Character.GetWorld() != GetWorld()
        || !Character.IsPlayerControlled() || Character.GetHealth() <= 0.0f
        || GetVelocity().SizeSquared() > FMath::Square(DoorOperatingSpeed))
    {
        return INDEX_NONE;
    }
    const FTransform Frame = VehicleMesh->GetComponentTransform();
    const FVector Local = Frame.InverseTransformPosition(GetFeet(Character));
    if (Local.Y > 26.0 || Local.Z < -35.0 || Local.Z > FloorHeight + 30.0)
    {
        return INDEX_NONE;
    }
    const bool bInside = Local.Y >= CurbSide && Local.Z >= FloorHeight - 6.0;
    int32 Closest = INDEX_NONE;
    double BestDistanceSquared = FMath::Square(DoorReach);
    for (int32 Index = 0; Index < DoorCount; ++Index)
    {
        const FDoorway& Door = Doorways[Index];
        const double EndReach = bInside ? 12.0 : 27.0;
        if (Local.X < Door.Rear - EndReach || Local.X > Door.Front + EndReach)
        {
            continue;
        }
        const double DistanceSquared = FMath::Square(Local.X - Door.Center())
            + (bInside ? 0.0 : FMath::Square(Local.Y - CurbSide));
        if (DistanceSquared < BestDistanceSquared)
        {
            Closest = Index;
            BestDistanceSquared = DistanceSquared;
        }
    }
    if (Closest == INDEX_NONE)
    {
        return INDEX_NONE;
    }
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarK7DoorVisibility), true, &Character);
    Query.AddIgnoredActor(this);
    const FVector Handle = Frame.TransformPosition({Doorways[Closest].Center(), CurbSide, 132.0});
    return GetWorld()->LineTraceTestByChannel(Character.GetPawnViewLocation(), Handle, ECC_Visibility, Query)
        ? INDEX_NONE : Closest;
}

FText ARanwarVehicle::GetK7DoorPrompt(const ARanwarCharacter& Character) const
{
    const int32 Index = FindK7Door(Character);
    if (Index == INDEX_NONE)
    {
        return FText::GetEmpty();
    }
    if (Index == 0)
    {
        return K7Doors[Index].bRequestedOpen ? LOCTEXT("CloseFront", "Close front bus door (E / B)")
            : LOCTEXT("OpenFront", "Open front bus door (E / B)");
    }
    return K7Doors[Index].bRequestedOpen ? LOCTEXT("CloseCentre", "Close centre bus door (E / B)")
        : LOCTEXT("OpenCentre", "Open centre bus door (E / B)");
}

bool ARanwarVehicle::TryToggleK7Door(ARanwarCharacter& Character)
{
    const int32 Index = FindK7Door(Character);
    if (Index == INDEX_NONE)
    {
        return false;
    }
    K7Doors[Index].bRequestedOpen = !K7Doors[Index].bRequestedOpen;
    SetActorTickEnabled(true);
    return true;
}

bool ARanwarVehicle::IsK7DoorOpen(int32 DoorIndex) const
{
    return HasWalkableK7Cabin() && DoorIndex >= 0 && DoorIndex < DoorCount && K7Doors[DoorIndex].OpenFraction == 1.0;
}

bool ARanwarVehicle::AreK7DoorsClosed() const
{
    for (const FK7DoorState& Door : K7Doors)
    {
        if (Door.OpenFraction != 0.0 || Door.bRequestedOpen)
        {
            return false;
        }
    }
    return true;
}

bool ARanwarVehicle::UpdateK7Doors(float DeltaSeconds)
{
    if (!HasWalkableK7Cabin())
    {
        return false;
    }
    const FTransform Frame = VehicleMesh->GetComponentTransform();
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarK7DoorSwing), false, this);
    const FCollisionObjectQueryParams Pawns(ECC_Pawn);
    bool bMoving = false;
    for (int32 DoorIndex = 0; DoorIndex < DoorCount; ++DoorIndex)
    {
        FK7DoorState& Door = K7Doors[DoorIndex];
        const double Target = Door.bRequestedOpen ? 1.0 : 0.0;
        if (Door.OpenFraction == Target)
        {
            continue;
        }
        const double Next = FMath::FInterpConstantTo(Door.OpenFraction, Target,
            FMath::Min(static_cast<double>(DeltaSeconds), 0.08), DoorTravelPerSecond);
        const int32 First = DoorIndex * LeavesPerDoor;
        bool bClear = true;
        for (int32 LeafIndex = First; LeafIndex < First + LeavesPerDoor; ++LeafIndex)
        {
            const FRanwarK7DoorLeaf& Entry = VisualProfile->K7DoorLeaves[LeafIndex];
            const UBoxComponent* Box = K7DoorColliders[LeafIndex];
            const FQuat Swing(FVector::UpVector, FMath::DegreesToRadians(Next * Entry.OpenYawDegrees));
            const FVector Center = Frame.TransformPosition(Entry.Pivot + Swing.RotateVector(Box->GetRelativeLocation()));
            const FQuat Rotation = Frame.GetRotation() * Swing;
            if (GetWorld()->OverlapAnyTestByObjectType(Center, Rotation, Pawns,
                FCollisionShape::MakeBox(Box->GetScaledBoxExtent()), Query))
            {
                bClear = false;
                break;
            }
        }
        if (bClear)
        {
            Door.OpenFraction = Next;
            for (int32 LeafIndex = First; LeafIndex < First + LeavesPerDoor; ++LeafIndex)
            {
                K7DoorMeshes[LeafIndex]->SetRelativeRotation(
                    FRotator(0.0, Next * VisualProfile->K7DoorLeaves[LeafIndex].OpenYawDegrees, 0.0));
            }
        }
        bMoving |= Door.OpenFraction != Target;
    }
    return bMoving;
}

bool ARanwarVehicle::CanReachK7DriverSeat(const ARanwarCharacter& Character) const
{
    const FVector Local = VehicleMesh->GetComponentTransform().InverseTransformPosition(GetFeet(Character));
    return GetVelocity().SizeSquared() <= FMath::Square(DoorOperatingSpeed)
        && FMath::Abs(Local.X - VisualProfile->DriverHip.X) <= 64.0
        && Local.Y >= -54.0 && Local.Y <= 40.0
        && Local.Z >= FloorHeight - 3.5 && Local.Z <= FloorHeight + 12.0;
}

bool ARanwarVehicle::FindK7DriverExit(const ARanwarCharacter& Character, FVector& ExitLocation) const
{
    const UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
    const ECollisionChannel Channel = Capsule->GetCollisionObjectType();
    const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    const FTransform Frame = VehicleMesh->GetComponentTransform();
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarK7DriverExit), false, &Character);
    Query.AddIgnoredComponent(Chassis.Get());
    for (const double X : {280.0, 315.0, 255.0})
    {
        const FVector Deck = Frame.TransformPosition(FVector(X, -10.0, FloorHeight));
        FHitResult Ground;
        if (!GetWorld()->LineTraceSingleByChannel(Ground, Deck + FVector::UpVector * 6.0,
            Deck - FVector::UpVector * 6.0, Channel, Query, Responses) || Ground.GetActor() != this)
        {
            continue;
        }
        const FVector Feet = Ground.ImpactPoint + FVector::UpVector * 2.0;
        const FVector Candidate = Feet + FVector::UpVector * Capsule->GetScaledCapsuleHalfHeight();
        if (!GetWorld()->OverlapBlockingTestByChannel(Candidate, FQuat::Identity, Channel,
            Capsule->GetCollisionShape(), Query, Responses))
        {
            ExitLocation = Candidate;
            return true;
        }
    }
    return false;
}

#undef LOCTEXT_NAMESPACE

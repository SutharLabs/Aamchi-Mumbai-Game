#include "RanwarBus.h"

#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Containers/ArrayView.h"
#include "Engine/ScopedMovementUpdate.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Misc/PackageName.h"
#include "Engine/CollisionProfile.h"
#include "RanwarGame.h"
#include "RanwarVehicle.h"

#define LOCTEXT_NAMESPACE "RanwarBus"

namespace
{
    // Coach-space centimetres match arrival_bus.gd after import. +X is forward and -Y is the curb.
    constexpr double DoorAft = 292.0;
    constexpr double DoorFront = 408.0;
    constexpr double DoorCenter = (DoorAft + DoorFront) * 0.5;
    constexpr double CabinFloor = 90.0;
    constexpr double AisleFloor = 91.4;
    constexpr double CabinRear = -414.0;
    constexpr double CabinFront = 425.0;
    constexpr double CabinSide = 116.0;
    constexpr double BoardingRange = 145.0;
    constexpr double WheelRadius = 47.0;
    const FVector DoorCurbPoint(DoorCenter, -250.0, 0.0);
    const FVector DriverStandingPoint(365.0, 14.0, CabinFloor);

    constexpr double DoubleDeckEntryRear = -434.0;
    constexpr double DoubleDeckEntryFront = -291.0;
    constexpr double DoubleDeckEntryCenter = -362.5;
    constexpr double DoubleDeckLowerFloor = 78.0;
    constexpr double DoubleDeckUpperFloor = 277.0;
    constexpr double DoubleDeckRear = -443.0;
    constexpr double DoubleDeckFront = 431.0;
    constexpr double DoubleDeckSide = 120.0;
    constexpr double DoubleDeckWheelRadius = 46.0;
    const FVector DoubleDeckCurbPoint(DoubleDeckEntryCenter, -250.0, 0.0);
    const FVector DoubleDeckDriverStandingPoint(328.0, 5.0, DoubleDeckLowerFloor);
    constexpr FRanwarCoachAxles SingleDeckAxles{225.0, -296.0, 111.0};
    constexpr FRanwarCoachAxles DoubleDeckAxles{224.0, -237.0, 110.0};

    struct FCoachPart
    {
        const TCHAR* AssetName;
        FVector Pivot;
    };

    const FCoachPart CoachParts[] = {
        {TEXT("BestBusWheelFrontLeft"), {SingleDeckAxles.Front, -116.0, WheelRadius}},
        {TEXT("BestBusWheelFrontRight"), {SingleDeckAxles.Front, 116.0, WheelRadius}},
        {TEXT("BestBusWheelRearLeft"), {SingleDeckAxles.Rear, -116.0, WheelRadius}},
        {TEXT("BestBusWheelRearRight"), {SingleDeckAxles.Rear, 116.0, WheelRadius}},
        {TEXT("BestBusDoorFront"), {DoorFront - 2.5, -125.8, 0.0}},
        {TEXT("BestBusDoorRear"), {DoorAft + 2.5, -125.8, 0.0}},
    };

    const FCoachPart WiperParts[] = {
        {TEXT("BestBusWiperLeft"), {452.3, -92.9, 265.4}},
        {TEXT("BestBusWiperRight"), {452.3, 92.9, 265.4}},
    };

    const FCoachPart DoubleDeckParts[] = {
        {TEXT("BestDoubleDeckerWheelFrontLeft"), {DoubleDeckAxles.Front, -DoubleDeckAxles.HalfTrack, DoubleDeckWheelRadius}},
        {TEXT("BestDoubleDeckerWheelFrontRight"), {DoubleDeckAxles.Front, DoubleDeckAxles.HalfTrack, DoubleDeckWheelRadius}},
        {TEXT("BestDoubleDeckerWheelRearLeft"), {DoubleDeckAxles.Rear, -DoubleDeckAxles.HalfTrack, DoubleDeckWheelRadius}},
        {TEXT("BestDoubleDeckerWheelRearRight"), {DoubleDeckAxles.Rear, DoubleDeckAxles.HalfTrack, DoubleDeckWheelRadius}},
    };

    const FCoachPart DoubleDeckWiperParts[] = {
        {TEXT("BestDoubleDeckerWiperLeft"), {453.3, -92.9, 255.0}},
        {TEXT("BestDoubleDeckerWiperRight"), {453.3, 92.9, 255.0}},
    };

    TArrayView<const FCoachPart> GetCoachParts(bool bDoubleDecker)
    {
        return bDoubleDecker ? MakeArrayView(DoubleDeckParts) : MakeArrayView(CoachParts);
    }

    TArrayView<const FCoachPart> GetWiperParts(bool bDoubleDecker)
    {
        return bDoubleDecker ? MakeArrayView(DoubleDeckWiperParts) : MakeArrayView(WiperParts);
    }

    constexpr double WiperCycleSeconds = 1.4;
    constexpr double WiperOuterDegrees = -26.0;
    constexpr double WiperInnerDegrees = 40.0;

    double WiperAngle(double Cycle)
    {
        if (Cycle < 0.25)
        {
            return WiperOuterDegrees * FMath::SmoothStep(0.0, 0.25, Cycle);
        }
        if (Cycle < 0.75)
        {
            return FMath::Lerp(WiperOuterDegrees, WiperInnerDegrees, FMath::SmoothStep(0.25, 0.75, Cycle));
        }
        return WiperInnerDegrees * (1.0 - FMath::SmoothStep(0.75, 1.0, Cycle));
    }

    UStaticMesh* LoadCoachMesh(const TCHAR* Name, bool bDoubleDecker)
    {
        const FString Package = FString(bDoubleDecker ? TEXT("/Game/ModelLibrary/BestDoubleDecker/")
            : TEXT("/Game/Ranwar/Arrival/")) + Name;
        return FPackageName::DoesPackageExist(Package, nullptr, false)
            ? LoadObject<UStaticMesh>(nullptr, *(Package + TEXT(".") + Name)) : nullptr;
    }
}

ARanwarBus::ARanwarBus(const FObjectInitializer& ObjectInitializer)
    : ARanwarBus(ObjectInitializer, false)
{
}

ARanwarDoubleDecker::ARanwarDoubleDecker(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer, true)
{
}

ARanwarBus::ARanwarBus(const FObjectInitializer& ObjectInitializer, bool bInDoubleDecker)
    : Super(ObjectInitializer), bDoubleDecker(bInDoubleDecker)
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
    GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetStaticMeshComponent()->SetLightingChannels(true, true, false);

    // Keep the component template used by previously cooked levels. Normal boarding keeps the pawn camera.
    UCameraComponent* LegacyCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("PassengerCamera"));
    LegacyCamera->SetupAttachment(GetStaticMeshComponent());
    LegacyCamera->SetAutoActivate(false);

    for (const FCoachPart& Part : GetCoachParts(bDoubleDecker))
    {
        MovingParts.Add(CreateMovingPart(Part.AssetName, Part.Pivot));
    }
    for (const FCoachPart& Part : GetWiperParts(bDoubleDecker))
    {
        WindshieldWipers.Add(CreateMovingPart(Part.AssetName, Part.Pivot));
    }

    // Local fill keeps the cabin readable with global illumination disabled on the Windows profile.
    int32 LampIndex = 0;
    for (const double X : {-267.0, 0.0, 264.0})
    {
        AddCabinLight(FName(*FString::Printf(TEXT("CabinLamp%d"), LampIndex)),
            FVector(X, 0.0, 245.0));
        if (bDoubleDecker)
        {
            AddCabinLight(FName(*FString::Printf(TEXT("UpperCabinLamp%d"), LampIndex)),
                FVector(X, 0.0, 444.0));
        }
        ++LampIndex;
    }

    if (bDoubleDecker)
    {
        BuildDoubleDeckCabin();
    }
    else
    {
        BuildSingleDeckCabin();
    }
}

void ARanwarBus::BuildSingleDeckCabin()
{
    // The cabin deck and side wall leave the curb-side stepwell open.
    AddCabinCollision(TEXT("Deck"), {CabinRear, -59.0, 76.0}, {CabinFront, CabinSide, CabinFloor}, true);
    AddCabinCollision(TEXT("DeckCurbAft"), {CabinRear, -CabinSide, 76.0}, {DoorAft, -59.0, CabinFloor}, true);
    AddCabinCollision(TEXT("DeckCurbFront"), {DoorFront, -CabinSide, 76.0}, {CabinFront, -59.0, CabinFloor}, true);
    AddCabinCollision(TEXT("AisleMat"), {-375.0, -48.0, CabinFloor}, {305.0, 48.0, AisleFloor}, true);
    AddCabinCollision(TEXT("DoorStepLower"), {DoorAft, -126.0, 22.0}, {DoorFront, -94.0, 30.0}, true);
    AddCabinCollision(TEXT("DoorStepMiddle"), {DoorAft, -94.0, 52.0}, {DoorFront, -61.0, 60.0}, true);
    // The last support is flush with the deck, forming the cabin threshold above the two recessed treads.
    AddCabinCollision(TEXT("DoorStepUpper"), {DoorAft, -61.0, 82.0}, {DoorFront, -59.0, CabinFloor}, true);

    AddCabinCollision(TEXT("CurbWallAft"), {CabinRear, -126.0, 44.0}, {DoorAft, -CabinSide, 302.0}, false);
    AddCabinCollision(TEXT("CurbWallFront"), {DoorFront, -126.0, 44.0}, {CabinFront, -CabinSide, 302.0}, false);
    AddCabinCollision(TEXT("DoorHeader"), {DoorAft, -126.0, 267.0}, {DoorFront, -CabinSide, 302.0}, false);
    AddCabinCollision(TEXT("DoorRailOutsideAft"), {DoorAft + 0.6, -119.9, 50.5}, {DoorAft + 4.4, -116.1, 239.5}, false);
    AddCabinCollision(TEXT("DoorRailOutsideFront"), {DoorFront - 4.4, -119.9, 50.5}, {DoorFront - 0.6, -116.1, 239.5}, false);
    AddCabinCollision(TEXT("DoorRailInsideAft"), {DoorAft + 0.55, -66.95, 90.0}, {DoorAft + 4.45, -63.05, 258.0}, false);
    AddCabinCollision(TEXT("DoorRailInsideFront"), {DoorFront - 4.45, -66.95, 90.0}, {DoorFront - 0.55, -63.05, 258.0}, false);
    AddCabinCollision(TEXT("RoadWall"), {CabinRear, CabinSide, 44.0}, {CabinFront, 126.0, 302.0}, false);
    AddCabinCollision(TEXT("RearWall"), {-425.0, -CabinSide, 44.0}, {CabinRear, CabinSide, 302.0}, false);
    AddCabinCollision(TEXT("FrontWall"), {CabinFront, -CabinSide, 44.0}, {441.0, CabinSide, 302.0}, false);
    AddCabinCollision(TEXT("Ceiling"), {CabinRear, -CabinSide, 302.0}, {CabinFront, CabinSide, 312.0}, false);

    const double SeatCenters[] = {153.0, 64.0, -25.0, -114.0, -203.0, -292.0, -379.0};
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(SeatCenters); ++Index)
    {
        const double X = SeatCenters[Index];
        AddCabinCollision(FName(*FString::Printf(TEXT("CurbSeat%d"), Index)),
            {X - 24.1, -113.5, CabinFloor}, {X + 21.5, -54.5, 175.0}, false);
        AddCabinCollision(FName(*FString::Printf(TEXT("RoadSeats%d"), Index)),
            {X - 24.1, 49.3, CabinFloor}, {X + 21.5, 114.5, 175.0}, false);
    }
    AddCabinCollision(TEXT("DriverSeat"), {351.9, 59.0, CabinFloor}, {397.5, 105.0, 185.0}, false);
}

void ARanwarBus::BuildDoubleDeckCabin()
{
    // The open rear platform boards sideways. The stair rises forward on the road side.
    AddCabinCollision(TEXT("LowerDeck"), {DoubleDeckRear, -87.0, 65.0},
        {DoubleDeckFront, DoubleDeckSide, DoubleDeckLowerFloor}, true);
    AddCabinCollision(TEXT("LowerDeckCurbFront"), {DoubleDeckEntryFront, -DoubleDeckSide, 65.0},
        {DoubleDeckFront, -87.0, DoubleDeckLowerFloor}, true);
    AddCabinCollision(TEXT("LowerDeckCurbRear"), {DoubleDeckRear, -DoubleDeckSide, 65.0},
        {DoubleDeckEntryRear, -87.0, DoubleDeckLowerFloor}, true);
    AddCabinCollision(TEXT("PlatformFirstTread"), {DoubleDeckEntryRear, -130.0, 21.0},
        {DoubleDeckEntryFront, -110.0, 26.0}, true);
    AddCabinCollision(TEXT("PlatformSecondTread"), {DoubleDeckEntryRear, -110.0, 47.0},
        {DoubleDeckEntryFront, -87.0, 52.0}, true);

    constexpr double StairRear = -355.0;
    constexpr double StairLength = 25.0;
    constexpr int32 StairRisers = 10;
    constexpr double StairRise = (DoubleDeckUpperFloor - DoubleDeckLowerFloor) / StairRisers;
    constexpr double StairFront = StairRear + StairLength * StairRisers;
    constexpr double StairCurbSide = 12.0;
    constexpr double HatchRear = -399.0;
    for (int32 Index = 0; Index < StairRisers; ++Index)
    {
        const double X = StairRear + Index * StairLength;
        const double Top = DoubleDeckLowerFloor + (Index + 1) * StairRise;
        AddCabinCollision(FName(*FString::Printf(TEXT("StairTread%d"), Index)),
            {X, StairCurbSide, Top - StairRise - 1.0}, {X + StairLength, DoubleDeckSide, Top}, true);
    }

    AddCabinCollision(TEXT("UpperDeckCurb"), {DoubleDeckRear, -DoubleDeckSide, 266.0},
        {DoubleDeckFront, StairCurbSide, DoubleDeckUpperFloor}, true);
    AddCabinCollision(TEXT("UpperDeckFront"), {StairFront, StairCurbSide, 266.0},
        {DoubleDeckFront, DoubleDeckSide, DoubleDeckUpperFloor}, true);
    AddCabinCollision(TEXT("UpperDeckRear"), {DoubleDeckRear, StairCurbSide, 266.0},
        {HatchRear, DoubleDeckSide, DoubleDeckUpperFloor}, true);
    AddCabinCollision(TEXT("UpperStairGuard"), {HatchRear, StairCurbSide - 4.0, 277.0},
        {StairFront, StairCurbSide + 4.0, 366.0}, false);

    AddCabinCollision(TEXT("CurbWallFront"), {DoubleDeckEntryFront, -125.0, 50.0},
        {DoubleDeckFront, -DoubleDeckSide, 464.0}, false);
    AddCabinCollision(TEXT("CurbWallRear"), {DoubleDeckRear, -125.0, 50.0},
        {DoubleDeckEntryRear, -DoubleDeckSide, 464.0}, false);
    AddCabinCollision(TEXT("CurbWallAboveEntry"), {DoubleDeckEntryRear, -125.0, 266.0},
        {DoubleDeckEntryFront, -DoubleDeckSide, 464.0}, false);
    AddCabinCollision(TEXT("RoadWall"), {DoubleDeckRear, DoubleDeckSide, 50.0},
        {DoubleDeckFront, 125.0, 464.0}, false);
    AddCabinCollision(TEXT("RearWall"), {-455.0, -DoubleDeckSide, 45.0},
        {DoubleDeckRear, DoubleDeckSide, 464.0}, false);
    AddCabinCollision(TEXT("FrontWall"), {DoubleDeckFront, -DoubleDeckSide, 45.0},
        {455.0, DoubleDeckSide, 464.0}, false);
    AddCabinCollision(TEXT("Roof"), {DoubleDeckRear, -DoubleDeckSide, 464.0},
        {DoubleDeckFront, DoubleDeckSide, 470.0}, false);

    const auto AddBench = [this](const TCHAR* Row, int32 Index, double X, double Deck, double MinY, double MaxY)
    {
        AddCabinCollision(FName(*FString::Printf(TEXT("%s%d"), Row, Index)),
            {X - 21.0, MinY, Deck}, {X + 24.0, MaxY, Deck + 93.0}, false);
    };
    constexpr double LowerSeats[] = {219.0, 128.0, 37.0, -54.0, -145.0, -236.0};
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(LowerSeats); ++Index)
    {
        AddBench(TEXT("LowerCurbSeat"), Index, LowerSeats[Index], DoubleDeckLowerFloor, -118.0, -59.0);
        if (Index < 4)
        {
            AddBench(TEXT("LowerRoadSeat"), Index, LowerSeats[Index], DoubleDeckLowerFloor, 51.0, 117.0);
        }
    }
    constexpr double UpperSeats[] = {378.0, 291.0, 205.0, 118.0, 31.0, -56.0, -143.0, -230.0, -317.0};
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(UpperSeats); ++Index)
    {
        AddBench(TEXT("UpperCurbSeat"), Index, UpperSeats[Index], DoubleDeckUpperFloor, -118.0, -59.0);
        if (Index < 5)
        {
            AddBench(TEXT("UpperRoadSeat"), Index, UpperSeats[Index], DoubleDeckUpperFloor, 54.0, 118.0);
        }
    }
    AddCabinCollision(TEXT("DoubleDeckDriverSeat"), {309.0, 38.0, DoubleDeckLowerFloor},
        {363.0, 84.0, 155.0}, false);
    AddCabinCollision(TEXT("DoubleDeckCabPartition"), {306.5, 51.0, DoubleDeckLowerFloor},
        {310.0, DoubleDeckSide, 263.0}, false);
}

void ARanwarBus::AddCabinLight(FName Name, const FVector& Location)
{
    UPointLightComponent* Lamp = CreateDefaultSubobject<UPointLightComponent>(Name);
    Lamp->SetupAttachment(GetStaticMeshComponent());
    Lamp->SetRelativeLocation(Location);
    Lamp->SetMobility(EComponentMobility::Movable);
    Lamp->SetLightingChannels(false, true, false);
    Lamp->SetIntensityUnits(ELightUnits::Lumens);
    Lamp->SetIntensity(190.0f);
    Lamp->SetAttenuationRadius(235.0f);
    Lamp->SetSourceRadius(9.0f);
    Lamp->SetCastShadows(false);
}

UStaticMeshComponent* ARanwarBus::CreateMovingPart(const TCHAR* Name, const FVector& Pivot)
{
    UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(FName(Name));
    Mesh->SetupAttachment(GetStaticMeshComponent());
    Mesh->SetRelativeLocation(Pivot);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCanEverAffectNavigation(false);
    return Mesh;
}

void ARanwarBus::AddCabinCollision(FName Name, const FVector& Minimum, const FVector& Maximum, bool bStep)
{
    UBoxComponent* Shape = CreateDefaultSubobject<UBoxComponent>(Name);
    Shape->SetupAttachment(GetStaticMeshComponent());
    Shape->SetRelativeLocation((Minimum + Maximum) * 0.5);
    Shape->SetBoxExtent((Maximum - Minimum) * 0.5);
    Shape->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Shape->SetCollisionObjectType(ECC_WorldDynamic);
    Shape->SetCollisionResponseToAllChannels(ECR_Ignore);
    Shape->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Shape->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    Shape->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
    Shape->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Shape->CanCharacterStepUpOn = bStep ? ECB_Yes : ECB_No;
    Shape->SetGenerateOverlapEvents(false);
    Shape->SetCanEverAffectNavigation(false);
}

void ARanwarBus::BeginPlay()
{
    // Old levels saved BlockAll on the visual mesh, which seals the doorway with the import hull.
    GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
    Super::BeginPlay();
    LoadMovingParts();
}

void ARanwarBus::LoadMovingParts()
{
    const TArrayView<const FCoachPart> Parts = GetCoachParts(bDoubleDecker);
    const TArrayView<const FCoachPart> Wipers = GetWiperParts(bDoubleDecker);
    UStaticMesh* Body = LoadCoachMesh(bDoubleDecker ? TEXT("BestDoubleDeckerBody") : TEXT("BestBusBody"), bDoubleDecker);
    if (!Body || !ensure(MovingParts.Num() == Parts.Num() && WindshieldWipers.Num() == Wipers.Num()))
    {
        return;
    }
    TArray<UStaticMesh*, TInlineAllocator<UE_ARRAY_COUNT(CoachParts)>> Meshes;
    for (const FCoachPart& Part : Parts)
    {
        UStaticMesh* Mesh = LoadCoachMesh(Part.AssetName, bDoubleDecker);
        if (!Mesh)
        {
            return;
        }
        Meshes.Add(Mesh);
    }
    UStaticMeshComponent* BodyVisual = GetStaticMeshComponent();
    BodyVisual->SetStaticMesh(Body);
    // Mesh assignment can restore the importer's solid hull. The authored deck and steps own collision.
    BodyVisual->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
    for (int32 Index = 0; Index < MovingParts.Num(); ++Index)
    {
        MovingParts[Index]->SetStaticMesh(Meshes[Index]);
        MovingParts[Index]->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
    }
    for (int32 Index = 0; Index < WindshieldWipers.Num(); ++Index)
    {
        WindshieldWipers[Index]->SetStaticMesh(LoadCoachMesh(Wipers[Index].AssetName, bDoubleDecker));
        WindshieldWipers[Index]->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
    }
    SetDrivingVisuals(false);
}

void ARanwarBus::UpdateWheelMotion(double TravelCm, double SteeringAngleDegrees)
{
    const double Radius = bDoubleDecker ? DoubleDeckWheelRadius : WheelRadius;
    WheelRollDegrees = FMath::UnwindDegrees(WheelRollDegrees + FMath::RadiansToDegrees(TravelCm / Radius));
    const FQuat Roll(FVector::RightVector, FMath::DegreesToRadians(WheelRollDegrees));
    const FQuat Steer(FVector::UpVector, FMath::DegreesToRadians(SteeringAngleDegrees));
    for (int32 Index = 0; Index < 4; ++Index)
    {
        MovingParts[Index]->SetRelativeRotation(Index < 2 ? Steer * Roll : Roll);
    }
}

void ARanwarBus::SetDrivingVisuals(bool bDriving)
{
    if (!bDoubleDecker)
    {
        MovingParts[4]->SetRelativeRotation(FRotator(0.0, bDriving ? 0.0 : -90.0, 0.0));
        MovingParts[5]->SetRelativeRotation(FRotator(0.0, bDriving ? 0.0 : 90.0, 0.0));
    }
    if (!bDriving)
    {
        bWipersOn = false;
        SetActorTickEnabled(WiperCycle > 0.0);
    }
}

bool ARanwarBus::HasWindshieldWipers() const
{
    return WindshieldWipers.Num() == UE_ARRAY_COUNT(WiperParts)
        && WindshieldWipers[0]->GetStaticMesh() && WindshieldWipers[1]->GetStaticMesh();
}

void ARanwarBus::ToggleWindshieldWipers()
{
    if (HasWindshieldWipers() && IsValid(DrivePawn) && DrivePawn->HasDriver())
    {
        bWipersOn = !bWipersOn;
        SetActorTickEnabled(bWipersOn || WiperCycle > 0.0);
    }
}

void ARanwarBus::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const double NextCycle = WiperCycle + DeltaSeconds / WiperCycleSeconds;
    if (bWipersOn)
    {
        WiperCycle = FMath::Fmod(NextCycle, 1.0);
    }
    else if (NextCycle >= 1.0)
    {
        WiperCycle = 0.0;
        SetActorTickEnabled(false);
    }
    else
    {
        WiperCycle = NextCycle;
    }

    const double Angle = FMath::DegreesToRadians(WiperAngle(WiperCycle));
    for (int32 Index = 0; Index < WindshieldWipers.Num(); ++Index)
    {
        WindshieldWipers[Index]->SetRelativeRotation(FQuat(FVector::ForwardVector, Index == 0 ? Angle : -Angle));
    }
}

void ARanwarBus::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (EndPlayReason == EEndPlayReason::Destroyed && IsValid(DrivePawn))
    {
        DrivePawn->Destroy();
    }
    Super::EndPlay(EndPlayReason);
}

FVector ARanwarBus::GetBoardingPoint() const
{
    return GetActorTransform().TransformPosition(bDoubleDecker ? DoubleDeckCurbPoint : DoorCurbPoint);
}

FVector ARanwarBus::GetDriverStandingPoint() const
{
    return GetActorTransform().TransformPosition(bDoubleDecker ? DoubleDeckDriverStandingPoint : DriverStandingPoint);
}

FRanwarCoachAxles ARanwarBus::GetAxles() const
{
    return bDoubleDecker ? DoubleDeckAxles : SingleDeckAxles;
}

bool ARanwarBus::IsPassenger(const ARanwarCharacter& Character) const
{
    if (Character.GetWorld() != GetWorld())
    {
        return false;
    }
    const FVector Feet = Character.GetActorLocation()
        - FVector::UpVector * Character.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const FVector Local = GetActorTransform().InverseTransformPosition(Feet);
    if (bDoubleDecker)
    {
        return Local.X > DoubleDeckRear && Local.X < DoubleDeckFront && FMath::Abs(Local.Y) < 130.0
            && Local.Z >= 23.0 && Local.Z < DoubleDeckUpperFloor + 82.0;
    }
    return Local.X > CabinRear && Local.X < CabinFront && FMath::Abs(Local.Y) < CabinSide
        && Local.Z >= 23.0 && Local.Z < 172.0;
}

bool ARanwarBus::CanBoard(const ARanwarCharacter& Character) const
{
    if ((IsValid(DrivePawn) && DrivePawn->HasDriver()) || Character.GetWorld() != GetWorld()
        || !Character.IsPlayerControlled() || Character.GetHealth() <= 0.0f
        || Character.IsHidden() || !Character.GetActorEnableCollision() || Character.GetCharacterMovement()->IsFalling())
    {
        return false;
    }
    const FVector Location = Character.GetActorLocation();
    const FVector Point = GetBoardingPoint();
    if (FVector::DistSquared2D(Location, Point) > FMath::Square(BoardingRange)
        || FMath::Abs(Location.Z - Point.Z) > 155.0
        || GetActorTransform().InverseTransformPosition(Location).Y > -155.0)
    {
        return false;
    }

    FCollisionQueryParams Trace(SCENE_QUERY_STAT(RanwarBusBoarding), true, &Character);
    Trace.AddIgnoredActor(this);
    return !GetWorld()->LineTraceTestByChannel(Character.GetPawnViewLocation(),
        Point + FVector::UpVector * 100.0, ECC_Visibility, Trace);
}

bool ARanwarBus::IsNearDoorInside(const ARanwarCharacter& Character) const
{
    const FVector Local = GetActorTransform().InverseTransformPosition(Character.GetActorLocation());
    if (bDoubleDecker)
    {
        const double FeetZ = Local.Z - Character.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        return FMath::Abs(Local.X - DoubleDeckEntryCenter) <= 62.0 && Local.Y < 16.0
            && FeetZ <= DoubleDeckLowerFloor + 3.0;
    }
    return FMath::Abs(Local.X - DoorCenter) <= 84.0 && Local.Y < 26.0;
}

bool ARanwarBus::CanTakeDriverSeat(const ARanwarCharacter& Character) const
{
    const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(Character.GetMovementBaseObject());
    if ((IsValid(DrivePawn) && DrivePawn->HasDriver()) || !Character.IsPlayerControlled()
        || Character.GetHealth() <= 0.0f || !Base || Base->GetOwner() != this || !IsPassenger(Character))
    {
        return false;
    }
    const FVector Local = GetActorTransform().InverseTransformPosition(Character.GetActorLocation());
    if (bDoubleDecker)
    {
        const double FeetZ = Local.Z - Character.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        return Local.Y >= -35.0 && Local.Y <= 43.0 && FMath::Abs(Local.X - DoubleDeckDriverStandingPoint.X) <= 38.0
            && FMath::Abs(FeetZ - DoubleDeckLowerFloor) < 8.0;
    }
    return Local.Y >= 5.0 && Local.Y <= 55.0 && FMath::Abs(Local.X - DriverStandingPoint.X) <= 38.0;
}

FText ARanwarBus::GetPrompt(const ARanwarCharacter& Character) const
{
    if (CanTakeDriverSeat(Character))
    {
        return bDoubleDecker ? LOCTEXT("DriveDoubleDecker", "Drive the BEST double-decker (E / B)")
            : LOCTEXT("Drive", "Drive the BEST bus (E / B)");
    }
    if (IsPassenger(Character))
    {
        if (!IsNearDoorInside(Character))
        {
            return FText::GetEmpty();
        }
        return bDoubleDecker ? LOCTEXT("AlightDoubleDecker", "Step off the BEST double-decker (E / B)")
            : LOCTEXT("Alight", "Step off the BEST bus (E / B)");
    }
    if (!CanBoard(Character))
    {
        return FText::GetEmpty();
    }
    return bDoubleDecker ? LOCTEXT("BoardDoubleDecker", "Board the BEST double-decker (E / B)")
        : LOCTEXT("Board", "Board the BEST bus (E / B)");
}

bool ARanwarBus::FindDriverExitLocation(const ARanwarCharacter& Character, FVector& Location) const
{
    const UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
    const FVector Stand = GetDriverStandingPoint();
    const FVector Candidate = Stand + FVector::UpVector * (Capsule->GetScaledCapsuleHalfHeight() + 2.0);
    const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarBusDriverExit), true, &Character);
    Query.AddIgnoredActor(DrivePawn.Get());
    if (GetWorld()->OverlapBlockingTestByChannel(Candidate, FQuat::Identity, Capsule->GetCollisionObjectType(),
        Capsule->GetCollisionShape(), Query, Responses))
    {
        return false;
    }
    Location = Candidate;
    return true;
}

bool ARanwarBus::RebasePassenger(ARanwarCharacter& Character) const
{
    UCharacterMovementComponent* Movement = Character.GetCharacterMovement();
    FFindFloorResult Floor;
    Movement->FindFloor(Character.GetActorLocation(), Floor, false);
    if (!Floor.IsWalkableFloor() || Floor.HitResult.GetActor() != this)
    {
        return false;
    }
    Movement->StopMovementImmediately();
    Movement->CurrentFloor = Floor;
    Movement->SetBaseFromFloor(Floor);
    Movement->bForceNextFloorCheck = true;
    return true;
}

bool ARanwarBus::FindExitLocation(const ARanwarCharacter& Character, FVector& Location) const
{
    const UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
    const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
    const FCollisionQueryParams Clearance(SCENE_QUERY_STAT(RanwarBusExit), true, &Character);
    FCollisionQueryParams Ground = Clearance;
    Ground.AddIgnoredActor(this);
    const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    const FVector Curb = GetBoardingPoint();

    for (const double Offset : {0.0, -32.0, 32.0})
    {
        const FVector Point = Curb + GetActorForwardVector() * Offset;
        FHitResult Hit;
        if (!GetWorld()->LineTraceSingleByObjectType(Hit, Point + FVector::UpVector * 85.0,
            Point - FVector::UpVector * 125.0, FCollisionObjectQueryParams(ECC_WorldStatic), Ground)
            || Hit.ImpactNormal.Z < 0.7)
        {
            continue;
        }
        const FVector Candidate = Hit.ImpactPoint + FVector::UpVector * (HalfHeight + 2.0f);
        if (!GetWorld()->OverlapBlockingTestByChannel(Candidate, FQuat::Identity, Capsule->GetCollisionObjectType(),
            Capsule->GetCollisionShape(), Clearance, Responses))
        {
            Location = Candidate;
            return true;
        }
    }
    return false;
}

bool ARanwarBus::MoveThroughDoor(ARanwarCharacter& Character, const FVector& Destination, bool bFromCabin) const
{
    UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
    FScopedMovementUpdate ScopedMove(Capsule, EScopedUpdate::DeferredUpdates);
    const FTransform Frame = GetActorTransform();
    const FVector StartLocal = Frame.InverseTransformPosition(Character.GetActorLocation());
    const FVector TargetLocal = Frame.InverseTransformPosition(Destination);
    // Sweep above the aisle mat and below the door header. A failed leg restores the original position.
    const double TraverseHeight = (bDoubleDecker ? DoubleDeckLowerFloor : AisleFloor) + Capsule->GetScaledCapsuleHalfHeight() + 2.0;
    const double EntryCenter = bDoubleDecker ? DoubleDeckEntryCenter : DoorCenter;
    const FVector Aligned = Frame.TransformPosition(FVector(EntryCenter, StartLocal.Y,
        bFromCabin ? FMath::Max(TraverseHeight, StartLocal.Z) : StartLocal.Z));
    const FVector DoorEntry = Frame.TransformPosition(FVector(EntryCenter, StartLocal.Y, TraverseHeight));
    const FVector DoorExit = Frame.TransformPosition(FVector(EntryCenter, TargetLocal.Y, TraverseHeight));
    for (const FVector& Point : {Aligned, DoorEntry, DoorExit, Destination})
    {
        if (Character.GetActorLocation().Equals(Point, 0.01))
        {
            continue;
        }
        FHitResult Hit;
        Character.SetActorLocation(Point, true, &Hit);
        if (Hit.bBlockingHit || !Character.GetActorLocation().Equals(Point, 0.5))
        {
            ScopedMove.RevertMove();
            return false;
        }
    }

    UCharacterMovementComponent* Movement = Character.GetCharacterMovement();
    FFindFloorResult Floor;
    Movement->FindFloor(Character.GetActorLocation(), Floor, false);
    const bool bOnCoach = Floor.HitResult.GetActor() == this;
    if (!Floor.IsWalkableFloor() || bOnCoach == bFromCabin)
    {
        ScopedMove.RevertMove();
        return false;
    }
    Movement->StopMovementImmediately();
    Movement->CurrentFloor = Floor;
    Movement->SetBaseFromFloor(Floor);
    Movement->bForceNextFloorCheck = true;
    return true;
}

bool ARanwarBus::Interact(ARanwarCharacter& Character)
{
    if (CanTakeDriverSeat(Character))
    {
        return StartDriving(Character);
    }
    if (IsPassenger(Character))
    {
        FVector Exit;
        return IsNearDoorInside(Character) && FindExitLocation(Character, Exit) && MoveThroughDoor(Character, Exit, true);
    }
    if (!CanBoard(Character))
    {
        return false;
    }
    const FVector LocalLanding = bDoubleDecker ? FVector(DoubleDeckEntryCenter, -25.0, DoubleDeckLowerFloor)
        : FVector(DoorCenter, -25.0, AisleFloor);
    const FVector Landing = GetActorTransform().TransformPosition(LocalLanding)
        + FVector::UpVector * (Character.GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0);
    return MoveThroughDoor(Character, Landing, false);
}

bool ARanwarBus::StartDriving(ARanwarCharacter& Character)
{
    if (!IsValid(DrivePawn))
    {
        FActorSpawnParameters Parameters;
        Parameters.ObjectFlags |= RF_Transient;
        Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        DrivePawn = GetWorld()->SpawnActor<ARanwarVehicle>(GetActorLocation(), GetActorRotation(), Parameters);
        if (!IsValid(DrivePawn))
        {
            return false;
        }
        if (!DrivePawn->AttachBus(*this))
        {
            DrivePawn->Destroy();
            DrivePawn = nullptr;
            return false;
        }
    }
    return DrivePawn->TryEnter(&Character);
}

#undef LOCTEXT_NAMESPACE


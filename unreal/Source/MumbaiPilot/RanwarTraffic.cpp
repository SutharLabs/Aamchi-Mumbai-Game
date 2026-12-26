#include "RanwarTraffic.h"

#include "Algo/Reverse.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/LODSyncComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GroomComponent.h"
#include "Misc/PackageName.h"
#include "RanwarAudio.h"
#include "RanwarRoute.h"
#include "RanwarTrafficSignal.h"
#include "RanwarVehicle.h"
#include "RanwarVehicleHeadlamps.h"
#include "RanwarVehicleWipers.h"

namespace
{
    constexpr double GroundClearance = 26.0;
    constexpr double FollowGap = 150.0;
    constexpr double BrakeRate = 820.0;
    constexpr double CruiseSpeed = 550.0;
    constexpr double CornerSpeed = 260.0;
    constexpr double JunctionTolerance = 2.0;
    constexpr double SpawnGap = 2400.0;
    constexpr double ActiveRadius = 19500.0;
    const FVector TataAceExtent(190.5, 76.0, 79.0);
    const FVector ErtigaExtent(222.0, 88.0, 72.0);
    const FVector MintTealExtent(190.0, 85.0, 74.0);
    constexpr double MintTealRadiusCm = 30.7;
    constexpr double MintTealWheelbaseCm = 236.9;
    const FVector MintTealHubs[] = {{108.4, -64.7, MintTealRadiusCm}, {108.4, 64.7, MintTealRadiusCm},
        {-128.5, -64.7, MintTealRadiusCm}, {-128.5, 64.7, MintTealRadiusCm}};
    const FName MintTealWheelNames[] = {
        TEXT("MintTealFrontLeft"), TEXT("MintTealFrontRight"), TEXT("MintTealRearLeft"), TEXT("MintTealRearRight")};
    const RanwarDriverPose::FAmbientCab TataAceCab{{92.0, 35.0, 80.0}, {137.0, 35.0, 110.0},
        {161.0, 47.0, 55.0}, 19.0, 37.0, 0.80};
    const RanwarDriverPose::FAmbientCab ErtigaCab{{10.0, 37.0, 72.0}, {65.0, 37.0, 105.0},
        {83.0, 49.0, 41.0}, 17.5, 20.0, 0.78};

    FVector TrafficExtent(bool bRickshaw)
    {
        return bRickshaw ? FVector(134.0, 64.0, 76.0) : FVector(187.0, 82.0, 62.0);
    }

    struct FLane
    {
        int32 Road = INDEX_NONE;
        FVector From = FVector::ZeroVector;
        FVector To = FVector::ZeroVector;
        TArray<FVector> Points;
    };

    FVector DriveLeft(const FVector& Direction)
    {
        // Unreal uses +Y for the right side of a vehicle facing +X.
        return FVector::CrossProduct(Direction, FVector::UpVector);
    }

    FLane BuildLane(int32 RoadIndex, TArray<FVector> Centerline, double Width, bool bReverse)
    {
        if (bReverse)
        {
            Algo::Reverse(Centerline);
        }
        FLane Lane;
        Lane.Road = RoadIndex;
        Lane.From = Centerline[0];
        Lane.To = Centerline.Last();
        const double Offset = Width * 0.25;
        const FVector First = Centerline[1] - Lane.From;
        const FVector Last = Lane.To - Centerline[Centerline.Num() - 2];
        const double FirstInset = FMath::Min(Width * 0.4, First.Size2D() * 0.25);
        const double LastInset = FMath::Min(Width * 0.4, Last.Size2D() * 0.25);
        Lane.Points.Add(Lane.From + First.GetSafeNormal2D() * FirstInset
            + DriveLeft(First.GetSafeNormal2D()) * Offset);
        for (int32 Index = 1; Index + 1 < Centerline.Num(); ++Index)
        {
            const FVector Incoming = (Centerline[Index] - Centerline[Index - 1]).GetSafeNormal2D();
            const FVector Outgoing = (Centerline[Index + 1] - Centerline[Index]).GetSafeNormal2D();
            const FVector Bisector = (DriveLeft(Incoming) + DriveLeft(Outgoing)).GetSafeNormal2D();
            const double Miter = Offset / FMath::Max(0.7, FVector::DotProduct(Bisector, DriveLeft(Incoming)));
            Lane.Points.Add(Centerline[Index] + Bisector * Miter);
        }
        Lane.Points.Add(Lane.To - Last.GetSafeNormal2D() * LastInset + DriveLeft(Last.GetSafeNormal2D()) * Offset);
        return Lane;
    }

    void AddWantonLoadingBayPass(TArray<FVector>& Lane, const FVector& Bay)
    {
        for (int32 Index = 1; Index < Lane.Num(); ++Index)
        {
            const FVector Start = Lane[Index - 1];
            const FVector End = Lane[Index];
            const FVector Along = (End - Start).GetSafeNormal2D();
            const double BayStation = FVector::DotProduct(Bay - Start, Along);
            if (BayStation <= 1800.0 || BayStation + 1250.0 >= FVector::Dist2D(Start, End))
            {
                continue;
            }
            const FVector Right = FVector::CrossProduct(FVector::UpVector, Along);
            const double BaySide = FVector::DotProduct(Bay - Start, Right);
            if (BaySide < -140.0 || BaySide > 0.0)
            {
                continue;
            }
            // Pass the photographed curbside cargo bay through the middle of this
            // carriageway. Ease both bends so the longer van stays clear of the curb.
            constexpr double Centerward = 190.0;
            const FVector Pass[] = {
                Start + Along * (BayStation - 1800.0),
                Start + Along * (BayStation - 1400.0) + Right * 40.0,
                Start + Along * (BayStation - 1000.0) + Right * 142.0,
                Start + Along * (BayStation - 700.0) + Right * Centerward,
                Start + Along * (BayStation + 420.0) + Right * Centerward,
                Start + Along * (BayStation + 680.0) + Right * 154.0,
                Start + Along * (BayStation + 960.0) + Right * 52.0,
                Start + Along * (BayStation + 1250.0),
            };
            Lane.Insert(Pass, UE_ARRAY_COUNT(Pass), Index);
            return;
        }
    }

    TArray<int32> FindCycle(const TArray<FLane>& Lanes, int32 Start)
    {
        TArray<int32> Parents;
        Parents.Init(INDEX_NONE, Lanes.Num());
        Parents[Start] = Start;
        TArray<int32> Queue{Start};
        for (int32 Head = 0; Head < Queue.Num(); ++Head)
        {
            const int32 Current = Queue[Head];
            for (int32 Next = 0; Next < Lanes.Num(); ++Next)
            {
                if (Lanes[Next].Road == Lanes[Current].Road
                    || !Lanes[Current].To.Equals(Lanes[Next].From, JunctionTolerance))
                {
                    continue;
                }
                if (Next == Start)
                {
                    TArray<int32> Cycle{Current};
                    for (int32 Parent = Parents[Current]; Parent != Start; Parent = Parents[Parent])
                    {
                        Cycle.Add(Parent);
                    }
                    Cycle.Add(Start);
                    Algo::Reverse(Cycle);
                    return Cycle;
                }
                if (Parents[Next] == INDEX_NONE)
                {
                    Parents[Next] = Current;
                    Queue.Add(Next);
                }
            }
        }
        return {};
    }

    void AppendTurn(TArray<FVector>& Route, const FLane& Incoming, const FLane& Outgoing)
    {
        const FVector Start = Incoming.Points.Last();
        const FVector End = Outgoing.Points[0];
        const double Span = FVector::Dist2D(Start, End) * 0.4;
        const FVector ControlA = Start + (Start - Incoming.Points[Incoming.Points.Num() - 2]).GetSafeNormal2D() * Span;
        const FVector ControlB = End - (Outgoing.Points[1] - End).GetSafeNormal2D() * Span;
        for (int32 Index = 1; Index < 8; ++Index)
        {
            const double T = Index / 8.0;
            const double U = 1.0 - T;
            Route.Add(Start * U * U * U + ControlA * 3.0 * U * U * T
                + ControlB * 3.0 * U * T * T + End * T * T * T);
        }
    }

    template <typename AssetType>
    AssetType* LoadTrafficAsset(const TCHAR* Package, const TCHAR* Name)
    {
        return FPackageName::DoesPackageExist(Package, nullptr, false)
            ? LoadObject<AssetType>(nullptr, *FString::Printf(TEXT("%s.%s"), Package, Name)) : nullptr;
    }

    TSubclassOf<AActor> LoadTrafficDriverClass()
    {
        for (const TCHAR* Package : {
            TEXT("/Game/OmkarAssembled/r006/Omkar/BP_Omkar"),
            TEXT("/Game/OmkarAssembled/r005/Omkar/BP_Omkar"),
            TEXT("/Game/OmkarAssembled/r004/Omkar/BP_Omkar") })
        {
            if (FPackageName::DoesPackageExist(Package, nullptr, false))
            {
                UClass* Driver = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("%s.BP_Omkar_C"), Package));
                if (IsValid(Driver) && !Driver->HasAnyClassFlags(CLASS_Abstract))
                {
                    return Driver;
                }
            }
        }
        return nullptr;
    }
}

ARanwarTrafficCar::ARanwarTrafficCar()
{
    Chassis = CreateDefaultSubobject<UBoxComponent>(TEXT("Chassis"));
    SetRootComponent(Chassis);
    Chassis->InitBoxExtent(TrafficExtent(false));
    Chassis->SetCollisionProfileName(UCollisionProfile::BlockAllDynamic_ProfileName);
    Chassis->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Chassis->SetGenerateOverlapEvents(false);

    Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VehicleBody"));
    Body->SetupAttachment(Chassis);
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GlassWipers = CreateDefaultSubobject<URanwarVehicleWipersComponent>(TEXT("GlassWipers"));
    Headlamps = CreateDefaultSubobject<URanwarVehicleHeadlamps>(TEXT("Headlamps"));
    SeatedDriver = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("SeatedDriver"));
    SeatedDriver->SetupAttachment(Body);
    SeatedDriver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SeatedDriver->SetVisibility(false);
}

void ARanwarTrafficCar::Configure(UStaticMesh* Vehicle, TSubclassOf<AActor> NativeDriverClass,
    USkeletalMesh* FallbackDriver, ERanwarVehicleKind Kind, const FVector& Extent,
    const RanwarDriverPose::FAmbientCab* Cab)
{
    Chassis->SetBoxExtent(Extent);
    Body->SetStaticMesh(Vehicle);
    // The Bajaj shell's reduced detail changes the finish of its painted panels and lamps.
    // A component value of 1 selects LOD 0, while 0 keeps automatic selection.
    Body->SetForcedLodModel(Kind == ERanwarVehicleKind::Rickshaw ? 1 : 0);
    Body->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
    Body->SetRelativeLocation(FVector(0.0, 0.0, -GetRideHeight()));
    GlassWipers->Configure(*Body);
    Headlamps->Configure(*Body, Kind, Extent, true);
    Headlamps->SetPowered(true);
    if (NativeDriverClass)
    {
        if (!InstallNativeDriver(NativeDriverClass, Kind, Cab))
        {
            UE_LOG(LogTemp, Warning, TEXT("Ranwar traffic could not fit %s to the driver seat."), *GetNameSafe(NativeDriverClass.Get()));
        }
    }
    else if (FallbackDriver)
    {
        RanwarDriverPose::FitAmbient(*SeatedDriver, *FallbackDriver, Kind, Cab);
    }
}

const UStaticMeshComponent* ARanwarTrafficCar::GetBodyMesh() const
{
    return Body.Get();
}

void ARanwarTrafficCar::InstallMintTealWheels(UStaticMesh& Wheel)
{
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(MintTealHubs); ++Index)
    {
        UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this, MintTealWheelNames[Index]);
        AddInstanceComponent(Part);
        Part->SetupAttachment(Body);
        Part->SetStaticMesh(&Wheel);
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetRelativeLocation(MintTealHubs[Index]);
        Part->RegisterComponent();
        RollingWheels.Add(Part);
    }
    UpdateWheelMotion(0.0, 0.0);
}

void ARanwarTrafficCar::UpdateWheelMotion(double TravelCm, double LaneCurvature)
{
    if (!HasRollingWheels())
    {
        return;
    }
    WheelRotationRadians = FMath::Fmod(WheelRotationRadians + TravelCm / MintTealRadiusCm, 2.0 * UE_DOUBLE_PI);
    const FQuat Roll(FVector::RightVector, WheelRotationRadians);
    constexpr double SteeringLimit = UE_DOUBLE_PI / 6.0;
    for (int32 Index = 0; Index < RollingWheels.Num(); ++Index)
    {
        const double Lateral = MintTealHubs[Index].Y;
        // Ackermann front hubs take different steering angles about the lane's instantaneous turn centre.
        const double Steer = Index < 2
            ? FMath::Clamp(FMath::Atan2(MintTealWheelbaseCm * LaneCurvature, 1.0 - Lateral * LaneCurvature),
                -SteeringLimit, SteeringLimit) : 0.0;
        const FQuat SteerRotation(FVector::UpVector, Steer);
        // The exported wheel's outside face is on negative Unreal Y.
        const FQuat FaceOut(FVector::UpVector, Lateral > 0.0 ? UE_DOUBLE_PI : 0.0);
        RollingWheels[Index]->SetRelativeRotation(SteerRotation * Roll * FaceOut);
    }
}

bool ARanwarTrafficCar::InstallNativeDriver(TSubclassOf<AActor> DriverClass, ERanwarVehicleKind Kind,
    const RanwarDriverPose::FAmbientCab* Cab)
{
    FActorSpawnParameters Parameters;
    Parameters.Owner = this;
    Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AActor* Driver = GetWorld()->SpawnActor<AActor>(DriverClass, GetActorTransform(), Parameters);
    if (!Driver)
    {
        return false;
    }

    Driver->SetActorEnableCollision(false);
    USkeletalMeshComponent* DriverBody = nullptr;
    const TInlineComponentArray<USkeletalMeshComponent*> Meshes(Driver);
    for (USkeletalMeshComponent* Mesh : Meshes)
    {
        Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Mesh->bEnableUpdateRateOptimizations = true;
        if (Mesh->GetFName() == TEXT("Body"))
        {
            DriverBody = Mesh;
        }
    }
    USkeletalMesh* Rig = DriverBody ? DriverBody->GetSkeletalMeshAsset() : nullptr;
    if (!Rig || !RanwarDriverPose::FitAmbient(*SeatedDriver, *Rig, Kind, Cab))
    {
        Driver->Destroy();
        return false;
    }

    SeatedDriver->SetVisibility(false);
    const FTransform BodyLocal = DriverBody->GetComponentTransform().GetRelativeTransform(Driver->GetActorTransform());
    const TArray<FTransform>& Pose = SeatedDriver->GetComponentSpaceTransforms();
    if (BodyLocal.ContainsNaN() || !BodyLocal.GetScale3D().Equals(FVector::OneVector, 0.01)
        || Pose.IsEmpty() || Pose.Num() != DriverBody->GetNumBones()
        || !Driver->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform))
    {
        Driver->Destroy();
        return false;
    }

    Driver->SetActorRelativeTransform(BodyLocal.Inverse() * SeatedDriver->GetRelativeTransform());
    DriverBody->SetComponentTickEnabled(false);
    DriverBody->HandleExistingParallelEvaluationTask(true, true);
    DriverBody->SetAnimationMode(EAnimationMode::AnimationCustomMode);
    DriverBody->SetComponentSpaceTransformsDoubleBuffering(false);
    DriverBody->GetEditableComponentSpaceTransforms() = Pose;
    DriverBody->FinalizeBoneTransform();
    DriverBody->UpdateChildTransforms();
    DriverBody->UpdateBounds();
    DriverBody->MarkRenderTransformDirty();
    DriverBody->MarkRenderDynamicDataDirty();
    DriverBody->RefreshFollowerComponents();

    if (ULODSyncComponent* LODs = Driver->FindComponentByClass<ULODSyncComponent>())
    {
        LODs->MinLOD = FMath::Max(LODs->MinLOD, 1);
    }
    const TInlineComponentArray<UGroomComponent*> Grooms(Driver);
    for (UGroomComponent* Groom : Grooms)
    {
        Groom->SimulationSettings.bOverrideSettings = true;
        Groom->SimulationSettings.SolverSettings.bEnableSimulation = false;
        Groom->SetUseCards(true);
        Groom->UpdateHairSimulation();
    }
    NativeDriverVisual = Driver;
    return true;
}

void ARanwarTrafficCar::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (IsValid(EngineAudio.Get()))
    {
        EngineAudio->Stop();
    }
    if (IsValid(NativeDriverVisual)
        && (EndPlayReason == EEndPlayReason::Destroyed || EndPlayReason == EEndPlayReason::RemovedFromWorld))
    {
        NativeDriverVisual->Destroy();
    }
    Super::EndPlay(EndPlayReason);
}

void ARanwarTrafficCar::UpdateAmbientAudio(const FVector* ListenerLocation, float Load)
{
    // Start inside the voice's audible radius and leave a margin before releasing it.
    constexpr double StartDistance = 1750.0;
    constexpr double StopDistance = 2250.0;
    const double DistanceSquared = ListenerLocation ? FVector::DistSquared(GetActorLocation(), *ListenerLocation)
        : TNumericLimits<double>::Max();
    if (IsValid(EngineAudio.Get()))
    {
        if (DistanceSquared > FMath::Square(StopDistance))
        {
            EngineAudio->Stop();
            EngineAudio = nullptr;
        }
    }
    else if (DistanceSquared <= FMath::Square(StartDistance) && GetWorld()->GetTimeSeconds() >= NextEngineAudioAttempt)
    {
        EngineAudio = RanwarAudio::StartVehicleEngine(*this, AudioVoice, true);
        if (!EngineAudio)
        {
            NextEngineAudioAttempt = GetWorld()->GetTimeSeconds() + 0.5;
        }
    }
    const float Kph = static_cast<float>(GetVelocity().Size2D() * 0.036);
    RanwarAudio::UpdateVehicleEngine(EngineAudio, Kph, Load);
}

double ARanwarTrafficCar::GetRideHeight() const
{
    return Chassis->GetScaledBoxExtent().Z + GroundClearance;
}

ARanwarTraffic::ARanwarTraffic()
{
    PrimaryActorTick.bCanEverTick = true;
}

void ARanwarTraffic::BeginPlay()
{
    Super::BeginPlay();
    HatchbackMesh = LoadTrafficAsset<UStaticMesh>(TEXT("/Game/Ranwar/Vehicles/Hatchback"), TEXT("Hatchback"));
    MintTealBody = LoadTrafficAsset<UStaticMesh>(TEXT("/Game/ModelLibrary/MintTealHatchback/MintTealHatchbackBody"),
        TEXT("MintTealHatchbackBody"));
    MintTealWheel = LoadTrafficAsset<UStaticMesh>(TEXT("/Game/ModelLibrary/MintTealHatchback/MintTealHatchbackWheel"),
        TEXT("MintTealHatchbackWheel"));
    RickshawMesh = LoadTrafficAsset<UStaticMesh>(TEXT("/Game/Ranwar/Vehicles/Rickshaw"), TEXT("Rickshaw"));
    if (CivilianLimit <= 0 || !(HatchbackMesh || RickshawMesh || (MintTealBody && MintTealWheel)) || !BuildRoute())
    {
        SetActorTickEnabled(false);
        return;
    }
    if (!EastboundRoute.Points.IsEmpty())
    {
        TataAceGoldMesh = LoadTrafficAsset<UStaticMesh>(TEXT("/Game/ModelLibrary/TataAceGold/TataAceGold"), TEXT("TataAceGold"));
        ErtigaTourMMesh = LoadTrafficAsset<UStaticMesh>(TEXT("/Game/ModelLibrary/ErtigaTourM/ErtigaTourM"), TEXT("ErtigaTourM"));
    }
    for (TActorIterator<ARanwarTrafficSignal> Signal(GetWorld()); Signal; ++Signal)
    {
        Signals.Add(*Signal);
    }
    NativeDriverClass = LoadTrafficDriverClass();
    if (!NativeDriverClass)
    {
        FallbackDriverMesh = LoadTrafficAsset<USkeletalMesh>(TEXT("/Game/Ranwar/Characters/Omkar/Omkar"), TEXT("Omkar"));
    }
}

bool ARanwarTraffic::BuildRoute()
{
    TArray<FLane> Lanes;
    if (Roads.Num() > 24)
    {
        return false;
    }
    for (int32 Index = 0; Index < Roads.Num(); ++Index)
    {
        const FRanwarTrafficRoad& Road = Roads[Index];
        if (!FMath::IsFinite(Road.Width) || Road.Width < 340.0 || Road.Width > 2400.0
            || Road.Points.Num() < 2 || Road.Points.Num() > 64)
        {
            return false;
        }
        TArray<FVector> Centerline;
        for (const FVector& Point : Road.Points)
        {
            if (Point.ContainsNaN())
            {
                return false;
            }
            if (Centerline.IsEmpty() || FVector::DistSquared2D(Point, Centerline.Last()) > 1.0)
            {
                Centerline.Add(Point);
            }
        }
        if (Centerline.Num() < 2)
        {
            return false;
        }
        if ((Road.Directions & 1) != 0)
        {
            Lanes.Add(BuildLane(Index, Centerline, Road.Width, false));
        }
        if ((Road.Directions & 2) != 0)
        {
            Lanes.Add(BuildLane(Index, Centerline, Road.Width, true));
        }
    }
    TArray<int32> Cycle;
    // This prefers the recorded West Waroda departure, then finds any valid directed circuit.
    for (int32 Start = Lanes.Num() - 1; Start >= 0 && Cycle.IsEmpty(); --Start)
    {
        Cycle = FindCycle(Lanes, Start);
    }
    if (Cycle.IsEmpty())
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar traffic could not connect the registered roads into a directed loop."));
        return false;
    }
    TArray<FVector> Route;
    for (int32 Index = 0; Index < Cycle.Num(); ++Index)
    {
        const FLane& Lane = Lanes[Cycle[Index]];
        Route.Append(Lane.Points);
        AppendTurn(Route, Lane, Lanes[Cycle[(Index + 1) % Cycle.Num()]]);
    }
    if (!LoopRoute.SetPoints(MoveTemp(Route), true))
    {
        return false;
    }
    UE_LOG(LogTemp, Display, TEXT("Ranwar traffic registered a %.0f m directed left-hand circuit."), LoopRoute.Distances.Last() * 0.01);
    if (HillRoadEastbound.Points.Num() >= 2 && HillRoadEastbound.Points.Num() <= 64 && HillRoadEastbound.Directions == 1
        && FMath::IsNearlyEqual(HillRoadEastbound.Width, 650.0)
        && !HillRoadEastbound.Points.ContainsByPredicate([](const FVector& Point) { return Point.ContainsNaN(); }))
    {
        TArray<FVector> Lane = BuildLane(INDEX_NONE, HillRoadEastbound.Points, HillRoadEastbound.Width, false).Points;
        if (const TActorIterator<ARanwarRoute> DistrictRoute(GetWorld()); DistrictRoute && DistrictRoute->HasCargoRickshawBay())
        {
            AddWantonLoadingBayPass(Lane, DistrictRoute->GetCargoRickshawBayLocation());
        }
        if (EastboundRoute.SetPoints(MoveTemp(Lane), false))
        {
            UE_LOG(LogTemp, Display, TEXT("Ranwar traffic registered %.0f m of one-way Hill Road eastbound."), EastboundRoute.Distances.Last() * 0.01);
        }
    }
    return true;
}

void ARanwarTraffic::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const APlayerController* Player = GetWorld()->GetFirstPlayerController();
    const bool bHasLocalPlayer = Player && Player->IsLocalController() && Player->GetPawn();
    RefreshTime -= DeltaSeconds;
    if (RefreshTime <= 0.0)
    {
        RefreshTime = 0.7;
        if (bHasLocalPlayer)
        {
            RefreshPopulation(*Player);
        }
    }
    FVector ListenerLocation = FVector::ZeroVector;
    if (bHasLocalPlayer && !ActiveCars.IsEmpty())
    {
        FVector ListenerFront;
        FVector ListenerRight;
        Player->GetAudioListenerPosition(ListenerLocation, ListenerFront, ListenerRight);
    }
    const double Step = FMath::Min(static_cast<double>(DeltaSeconds), 0.05);
    for (FTrafficState& State : ActiveCars)
    {
        if (ARanwarTrafficCar* Car = State.Car.Get())
        {
            const double PreviousSpeed = State.Speed;
            Advance(State, Step);
            const double CruisingLoad = State.Speed > 3.0 ? .12 : 0.0;
            const double Acceleration = (State.Speed - PreviousSpeed) / FMath::Max(Step, UE_SMALL_NUMBER);
            const float Load = static_cast<float>(FMath::Clamp(CruisingLoad + Acceleration / 460.0, 0.0, 1.0));
            Car->UpdateAmbientAudio(bHasLocalPlayer ? &ListenerLocation : nullptr, Load);
        }
    }
}

void ARanwarTraffic::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (EndPlayReason == EEndPlayReason::Destroyed || EndPlayReason == EEndPlayReason::RemovedFromWorld)
    {
        for (FTrafficState& State : ActiveCars)
        {
            if (ARanwarTrafficCar* Car = State.Car.Get())
            {
                Car->Destroy();
            }
        }
    }
    Super::EndPlay(EndPlayReason);
}

void ARanwarTraffic::RefreshPopulation(const APlayerController& Player)
{
    const FVector PawnPosition = Player.GetPawn()->GetActorLocation();
    FVector CameraLocation;
    FRotator CameraRotation;
    Player.GetPlayerViewPoint(CameraLocation, CameraRotation);
    const FVector CameraDirection = CameraRotation.Vector();
    const auto Visible = [&CameraLocation, &CameraDirection](const FVector& Point)
    {
        return FVector::DotProduct((Point - CameraLocation).GetSafeNormal(), CameraDirection) > 0.60;
    };
    for (int32 Index = ActiveCars.Num() - 1; Index >= 0; --Index)
    {
        FTrafficState& State = ActiveCars[Index];
        ARanwarTrafficCar* Car = State.Car.Get();
        if (Car)
        {
            const FVector Position = Car->GetActorLocation();
            const double Range = FVector::DistSquared2D(PawnPosition, Position);
            const bool bStalled = State.StoppedSeconds > 10.0 && Range > FMath::Square(5200.0);
            const bool bPastEastbound = State.bEastbound && State.Distance >= EastboundRoute.Distances.Last() - 1.0;
            // This route ends at the map boundary. A visible car has nowhere to continue.
            if (bPastEastbound || ((Range > FMath::Square(ActiveRadius) || bStalled) && !Visible(Position)))
            {
                Car->Destroy();
                Car = nullptr;
            }
        }
        if (!Car)
        {
            ActiveCars.RemoveAtSwap(Index);
        }
    }
    if (ActiveCars.Num() >= FMath::Clamp(CivilianLimit, 0, 4))
    {
        return;
    }
    const bool bEastboundAvailable = !EastboundRoute.Points.IsEmpty()
        && !ActiveCars.ContainsByPredicate([](const FTrafficState& State) { return State.bEastbound; });
    if (bEastboundAvailable && SpawnCount > 0 && TrySpawnTraffic(PawnPosition, Visible, true))
    {
        return;
    }
    TrySpawnTraffic(PawnPosition, Visible, false);
}

bool ARanwarTraffic::TrySpawnTraffic(const FVector& PawnPosition, TFunctionRef<bool(const FVector&)> Visible, bool bEastbound)
{
    const FTrafficPath& Path = bEastbound ? EastboundRoute : LoopRoute;
    const bool bRickshaw = RickshawMesh && (SpawnCount % 3 == 1 || !HatchbackMesh);
    UStaticMesh* Mesh = bRickshaw ? RickshawMesh.Get() : HatchbackMesh.Get();
    FVector Extent = TrafficExtent(bRickshaw);
    ERanwarVehicleKind Kind = bRickshaw ? ERanwarVehicleKind::Rickshaw : ERanwarVehicleKind::Hatchback;
    const RanwarDriverPose::FAmbientCab* Cab = nullptr;
    const bool bMintTeal = !bEastbound && MintTealBody && MintTealWheel && (LoopSpawnCount % 3 == 0 || !Mesh);
    if (bMintTeal)
    {
        Mesh = MintTealBody.Get();
        Extent = MintTealExtent;
        Kind = ERanwarVehicleKind::Hatchback;
    }
    if (bEastbound)
    {
        // The passenger van and cargo truck stay on the wider Hill Road carriageway.
        const int32 Model = EastboundSpawnCount % 3;
        if (Model == 0 && TataAceGoldMesh)
        {
            Mesh = TataAceGoldMesh.Get();
            Extent = TataAceExtent;
            Cab = &TataAceCab;
        }
        else if (Model == 1 && ErtigaTourMMesh)
        {
            Mesh = ErtigaTourMMesh.Get();
            Extent = ErtigaExtent;
            Cab = &ErtigaCab;
        }
        if (Cab)
        {
            Kind = ERanwarVehicleKind::Hatchback;
        }
    }
    if (!Mesh)
    {
        return false;
    }
    const double NearDistance = Path.ClosestDistance(PawnPosition);
    constexpr double SpawnOffsets[] = {4400.0, -4800.0, -7100.0, 7300.0, -9800.0, 10400.0, 13000.0, -13400.0};
    for (const double Offset : SpawnOffsets)
    {
        const double Distance = Path.ResolveDistance(NearDistance + Offset);
        if (bEastbound && (Distance < 900.0 || Distance > Path.Distances.Last() - 1800.0))
        {
            continue;
        }
        const FVector Location = Path.PositionAt(Distance) + FVector(0.0, 0.0, Extent.Z + GroundClearance);
        const double Range = FVector::DistSquared2D(PawnPosition, Location);
        if (Range < FMath::Square(2600.0) || Range > FMath::Square(14800.0)
            || (Visible(Location) && (SpawnCount > 0 || Range < FMath::Square(6000.0))))
        {
            continue;
        }
        const bool bSpacing = !ActiveCars.ContainsByPredicate([&Location](const FTrafficState& Traffic)
        {
            const ARanwarTrafficCar* Other = Traffic.Car.Get();
            return Other && FVector::DistSquared2D(Other->GetActorLocation(), Location) < FMath::Square(SpawnGap);
        });
        const FRotator Heading = Path.DirectionAt(Distance).Rotation();
        const FCollisionQueryParams SpawnQuery(SCENE_QUERY_STAT(RanwarTrafficSpawn), false);
        if (!bSpacing || GetWorld()->OverlapBlockingTestByProfile(
            Location, Heading.Quaternion(), UCollisionProfile::BlockAllDynamic_ProfileName,
            FCollisionShape::MakeBox(Extent), SpawnQuery))
        {
            continue;
        }
        FActorSpawnParameters Parameters;
        Parameters.Owner = this;
        Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (ARanwarTrafficCar* Car = GetWorld()->SpawnActor<ARanwarTrafficCar>(Location, Heading, Parameters))
        {
            ERanwarVehicleVoice Voice = RanwarAudio::ResolveVehicleVoice(Kind, nullptr);
            if (bMintTeal)
            {
                Voice = ERanwarVehicleVoice::MintTeal;
            }
            else if (Mesh == TataAceGoldMesh.Get())
            {
                Voice = ERanwarVehicleVoice::Ace;
            }
            else if (Mesh == ErtigaTourMMesh.Get())
            {
                Voice = ERanwarVehicleVoice::Ertiga;
            }
            else if (Mesh == HatchbackMesh.Get())
            {
                Voice = ERanwarVehicleVoice::WagonR;
            }
            else if (Mesh == RickshawMesh.Get())
            {
                Voice = ERanwarVehicleVoice::Bajaj;
            }
            Car->SetAudioVoice(Voice);
            // The compact uses a closed tinted cabin, with no separately rendered driver.
            Car->Configure(Mesh, bMintTeal ? TSubclassOf<AActor>() : NativeDriverClass,
                bMintTeal ? nullptr : FallbackDriverMesh.Get(), Kind, Extent, Cab);
            if (bMintTeal)
            {
                Car->Tags.Add(TEXT("MintTealTraffic"));
                Car->InstallMintTealWheels(*MintTealWheel.Get());
            }
            ActiveCars.Add({Car, Distance, 0.0, 0.0, bEastbound});
            ++SpawnCount;
            int32& RouteSpawnCount = bEastbound ? EastboundSpawnCount : LoopSpawnCount;
            ++RouteSpawnCount;
            return true;
        }
    }
    return false;
}

void ARanwarTrafficCar::SetBraking(bool bBraking)
{
    Headlamps->SetBrakePressed(bBraking);
}

void ARanwarTraffic::Advance(FTrafficState& State, double DeltaSeconds)
{
    ARanwarTrafficCar* Car = State.Car.Get();
    Car->SetLaneVelocity(FVector::ZeroVector);
    const FTrafficPath& Path = State.bEastbound ? EastboundRoute : LoopRoute;
    const FVector Origin = Car->GetActorLocation();
    const FVector Rise(0.0, 0.0, Car->GetRideHeight());
    const FVector Direction = Path.DirectionAt(State.Distance);
    const FVector NextDirection = Path.DirectionAt(State.Distance + 500.0);
    const double Dot = FVector::DotProduct(Direction, NextDirection);
    double Target = FMath::GetMappedRangeValueClamped(FVector2D(0.84, 0.985), FVector2D(CornerSpeed, CruiseSpeed), Dot);
    if (State.bEastbound)
    {
        const double Remaining = Path.Distances.Last() - State.Distance;
        Target = FMath::Min(Target, FMath::Sqrt(2.0 * BrakeRate * FMath::Max(0.0, Remaining)));
    }
    const UBoxComponent* Chassis = CastChecked<UBoxComponent>(Car->GetRootComponent());
    const FVector Size = Chassis->GetScaledBoxExtent();
    const ECollisionChannel Channel = Chassis->GetCollisionObjectType();
    const FCollisionResponseParams Responses(Chassis->GetCollisionResponseToChannels());
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarTrafficAhead), false, Car);
    const double LookAhead = FollowGap + FMath::Square(State.Speed) / (2.0 * BrakeRate) + 75.0;
    const FCollisionShape Sensor = FCollisionShape::MakeBox(FVector(Size.X, Size.Y + 14.0, Size.Z * 0.80));
    FHitResult Ahead;
    if (GetWorld()->SweepSingleByChannel(Ahead, Origin, Path.PositionAt(State.Distance + LookAhead) + Rise,
        Car->GetActorQuat(), Channel, Sensor, Query, Responses))
    {
        const double Remaining = FMath::Max(0.0, Ahead.Distance - FollowGap);
        Target = FMath::Min(Target, FMath::Sqrt(2.0 * BrakeRate * Remaining));
    }
    double SignalRoom = TNumericLimits<double>::Max();
    for (const TWeakObjectPtr<ARanwarTrafficSignal>& Signal : Signals)
    {
        if (const ARanwarTrafficSignal* Controller = Signal.Get())
        {
            const double Stop = Controller->GetStopDistance(Origin, Direction, LookAhead + Size.X);
            if (Stop < LookAhead + Size.X)
            {
                SignalRoom = FMath::Min(SignalRoom, FMath::Max(0.0, Stop - Size.X - 35.0));
            }
        }
    }
    if (SignalRoom < TNumericLimits<double>::Max())
    {
        Target = FMath::Min(Target, FMath::Sqrt(2.0 * BrakeRate * SignalRoom));
    }
    const double PreviousSpeed = State.Speed;
    State.Speed = FMath::FInterpConstantTo(State.Speed, Target, DeltaSeconds, Target < State.Speed ? BrakeRate : 380.0);
    const bool bDecelerating = State.Speed + 0.1 < PreviousSpeed;
    if (State.Speed < 3.0)
    {
        Car->SetBraking(bDecelerating || Target < 3.0);
        State.StoppedSeconds += DeltaSeconds;
        return;
    }
    const double Travel = FMath::Min(State.Speed * DeltaSeconds, SignalRoom);
    const double NextDistance = Path.ResolveDistance(State.Distance + Travel);
    const FRotator Heading = Path.DirectionAt(NextDistance).Rotation();
    const FCollisionShape Footprint = FCollisionShape::MakeBox(Size - FVector(1.0));
    if (GetWorld()->OverlapBlockingTestByChannel(Origin, Heading.Quaternion(), Channel, Footprint, Query, Responses))
    {
        State.Speed = 0.0;
        Car->SetBraking(true);
        State.StoppedSeconds += DeltaSeconds;
        return;
    }
    FHitResult Hit;
    const FVector TargetLocation = Path.PositionAt(NextDistance) + Rise;
    const double StepSeconds = FMath::Max(DeltaSeconds, UE_SMALL_NUMBER);
    Car->SetActorLocationAndRotation(TargetLocation, Heading, true, &Hit);
    const FVector Displacement = Car->GetActorLocation() - Origin;
    Car->SetLaneVelocity(Displacement / StepSeconds);
    if (Car->HasRollingWheels())
    {
        constexpr double CurveSampleCm = 180.0;
        const FVector From = Path.DirectionAt(NextDistance - 0.5 * CurveSampleCm);
        const FVector To = Path.DirectionAt(NextDistance + 0.5 * CurveSampleCm);
        const double Curve = FMath::Atan2(FVector::CrossProduct(From, To).Z, FVector::DotProduct(From, To)) / CurveSampleCm;
        Car->UpdateWheelMotion(Displacement.Size2D(), Curve);
    }
    if (Hit.bBlockingHit)
    {
        if (ARanwarVehicle* Vehicle = Cast<ARanwarVehicle>(Hit.GetActor()); Vehicle && !Hit.bStartPenetrating)
        {
            Vehicle->ReceiveTrafficContact(*Car, (TargetLocation - Origin) / StepSeconds, Hit.ImpactPoint, -Hit.ImpactNormal);
        }
        State.Distance = Path.ResolveDistance(State.Distance + Travel * Hit.Time);
        State.Speed = 0.0;
        Car->SetBraking(true);
        State.StoppedSeconds += DeltaSeconds;
        return;
    }
    State.Distance = NextDistance;
    State.StoppedSeconds = 0.0;
    Car->SetBraking(bDecelerating);
}

bool ARanwarTraffic::FTrafficPath::SetPoints(TArray<FVector> InPoints, bool bInClosed)
{
    if (InPoints.Num() < 2)
    {
        return false;
    }
    const FVector First = InPoints[0];
    if (bInClosed)
    {
        InPoints.Add(First);
    }
    TArray<double> NewDistances;
    NewDistances.Add(0.0);
    for (int32 Index = 1; Index < InPoints.Num(); ++Index)
    {
        const double Length = NewDistances.Last() + FVector::Dist2D(InPoints[Index - 1], InPoints[Index]);
        NewDistances.Add(Length);
    }
    if (NewDistances.Last() < SpawnGap * 2.0)
    {
        return false;
    }
    Points = MoveTemp(InPoints);
    Distances = MoveTemp(NewDistances);
    bClosed = bInClosed;
    return true;
}

double ARanwarTraffic::FTrafficPath::ResolveDistance(double Distance) const
{
    const double Length = Distances.Last();
    if (!bClosed)
    {
        return FMath::Clamp(Distance, 0.0, Length);
    }
    const double Wrapped = FMath::Fmod(Distance, Length);
    return Wrapped < 0.0 ? Wrapped + Length : Wrapped;
}

FVector ARanwarTraffic::FTrafficPath::PositionAt(double Distance) const
{
    const double Wrapped = ResolveDistance(Distance);
    for (int32 Index = 1; Index < Distances.Num(); ++Index)
    {
        if (Wrapped < Distances[Index])
        {
            const double Span = Distances[Index] - Distances[Index - 1];
            const double Alpha = (Wrapped - Distances[Index - 1]) / Span;
            return FMath::Lerp(Points[Index - 1], Points[Index], Alpha);
        }
    }
    return Points.Last();
}

FVector ARanwarTraffic::FTrafficPath::DirectionAt(double Distance) const
{
    return (PositionAt(Distance + 150.0) - PositionAt(Distance - 150.0)).GetSafeNormal2D();
}

double ARanwarTraffic::FTrafficPath::ClosestDistance(const FVector& Position) const
{
    double Closest = 0.0;
    double Best = TNumericLimits<double>::Max();
    for (int32 Index = 1; Index < Points.Num(); ++Index)
    {
        const FVector& Start = Points[Index - 1];
        const FVector2D Delta(Points[Index] - Start);
        const double Span = Delta.SizeSquared();
        if (Span <= UE_SMALL_NUMBER)
        {
            continue;
        }
        const double T = FMath::Clamp(FVector2D::DotProduct(FVector2D(Position - Start), Delta) / Span, 0.0, 1.0);
        const double Range = FVector::DistSquared2D(Position, FMath::Lerp(Start, Points[Index], T));
        if (Range < Best)
        {
            Best = Range;
            Closest = FMath::Lerp(Distances[Index - 1], Distances[Index], T);
        }
    }
    return Closest;
}

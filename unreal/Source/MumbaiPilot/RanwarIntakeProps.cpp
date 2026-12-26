#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/PackageName.h"
#include "RanwarTraffic.h"

namespace
{
    const FName MintBoxyParked(TEXT("MintBoxyParked"));

    bool SampleVanGround(UWorld& World, const FVector& Site, const FVector& Forward, const FVector& Side, double& GroundZ)
    {
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarMintVanGround), true);
        const FCollisionObjectQueryParams GroundObjects(ECC_WorldStatic);
        double Low = TNumericLimits<double>::Max();
        double High = -Low;
        for (const double Axle : {-100.0, 110.0})
        {
            for (const double Wheel : {-52.0, 52.0})
            {
                const FVector Tire = Site + Forward * Axle + Side * Wheel;
                FHitResult Hit;
                if (!World.LineTraceSingleByObjectType(Hit, Tire + FVector(0, 0, 105), Tire - FVector(0, 0, 75),
                    GroundObjects, Query) || Hit.ImpactNormal.Z < 0.8 || FMath::Abs(Hit.ImpactPoint.Z - Site.Z) > 38.0)
                {
                    return false;
                }
                Low = FMath::Min(Low, Hit.ImpactPoint.Z);
                High = FMath::Max(High, Hit.ImpactPoint.Z);
            }
        }
        GroundZ = (High + Low) * 0.5;
        return High - Low <= 12.0;
    }

    bool FindVanBay(UWorld& World, const FRanwarTrafficRoad& Road, const FBoxSphereBounds& Bounds,
        FTransform& Placement)
    {
        // Start at the reviewed x=245 m frontage and search a short span along the same curb.
        constexpr double Stations[] = {24500, 24200, 24800, 23850, 25150, 23500, 25500, 23000, 26000, 26700, 28300, 29100};
        constexpr double Insets[] = {58, 85, 113, 147, 183, 220};
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarMintVanClearance), false);
        const FVector ClearanceExtent(Bounds.BoxExtent.X + 5.0, Bounds.BoxExtent.Y + 5.0, Bounds.BoxExtent.Z - 6.0);
        const FCollisionShape Clearance = FCollisionShape::MakeBox(ClearanceExtent);
        for (const double Station : Stations)
        {
            for (int32 Index = 1; Index < Road.Points.Num(); ++Index)
            {
                const FVector& A = Road.Points[Index - 1];
                const FVector& B = Road.Points[Index];
                if (Station < A.X || Station > B.X || B.X - A.X < UE_SMALL_NUMBER)
                {
                    continue;
                }
                const FVector OnLane = FMath::Lerp(A, B, (Station - A.X) / (B.X - A.X));
                const FVector Forward = (B - A).GetSafeNormal2D();
                const FVector Side(-Forward.Y, Forward.X, 0.0);
                const FRotator Heading = Forward.Rotation();
                for (const double Inset : Insets)
                {
                    // The outer curb is on +Y here. Keep the entire van beyond the carriageway.
                    FVector Site = OnLane + Side * (0.5 * Road.Width + Bounds.BoxExtent.Y + Inset);
                    double GroundZ = 0.0;
                    if (!SampleVanGround(World, Site, Forward, Side, GroundZ))
                    {
                        continue;
                    }
                    Site.Z = GroundZ - (Bounds.Origin.Z - Bounds.BoxExtent.Z) + 1.0;
                    const FVector Center = Site + Heading.RotateVector(Bounds.Origin) + FVector(0, 0, 6);
                    if (!World.OverlapBlockingTestByProfile(Center, Heading.Quaternion(),
                        UCollisionProfile::BlockAll_ProfileName, Clearance, Query))
                    {
                        Placement = FTransform(Heading, Site);
                        return true;
                    }
                }
            }
        }
        return false;
    }
}

void SpawnRanwarMintMinivan(UWorld& World)
{
    constexpr TCHAR Package[] = TEXT("/Game/Ranwar/Vehicles/IndianIntake/MintBoxyMinivan");
    if (!FPackageName::DoesPackageExist(Package, nullptr, false))
    {
        return;
    }
    for (TActorIterator<AStaticMeshActor> Actor(&World); Actor; ++Actor)
    {
        if (Actor->ActorHasTag(MintBoxyParked))
        {
            return;
        }
    }
    UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr,
        TEXT("/Game/Ranwar/Vehicles/IndianIntake/MintBoxyMinivan.MintBoxyMinivan"));
    const TActorIterator<ARanwarTraffic> Traffic(&World);
    FTransform Placement;
    if (!Mesh || !Traffic || Traffic->GetRoads().IsEmpty()
        || !FindVanBay(World, Traffic->GetRoads()[0], Mesh->GetBounds(), Placement))
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar shop minivan could not find a supported bay outside the Hill Road carriageway."));
        return;
    }

    FActorSpawnParameters Parameters;
    Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (AStaticMeshActor* Actor = World.SpawnActor<AStaticMeshActor>(
        Placement.GetLocation(), Placement.Rotator(), Parameters))
    {
        UStaticMeshComponent* Body = Actor->GetStaticMeshComponent();
        Body->SetMobility(EComponentMobility::Movable);
        Body->SetStaticMesh(Mesh);
        Body->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
        Body->SetMobility(EComponentMobility::Static);
        Actor->Tags.Add(MintBoxyParked);
        UE_LOG(LogTemp, Display, TEXT("Ranwar parked Mint minivan at %s."), *Placement.GetLocation().ToCompactString());
    }
}

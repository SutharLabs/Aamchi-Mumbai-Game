#include "RanwarVehicleWipers.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Misc/PackageName.h"
#include "UObject/Package.h"

namespace
{
    constexpr double VehicleWiperCycleSeconds = 1.45;
}

URanwarVehicleWipersComponent::URanwarVehicleWipersComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
}

void URanwarVehicleWipersComponent::Configure(UStaticMeshComponent& Body, URanwarVehicleWiperProfile* AuthoredProfile)
{
    UStaticMesh* Mesh = Body.GetStaticMesh();
    if (Profile && Profile->Body == Mesh && (!AuthoredProfile || Profile == AuthoredProfile)
        && !Blades.IsEmpty() && Blades[0]->GetAttachParent() == &Body)
    {
        return;
    }

    bRunning = false;
    Cycle = 0.0;
    SetComponentTickEnabled(false);
    for (UStaticMeshComponent* Blade : Blades)
    {
        Blade->DestroyComponent();
    }
    Blades.Reset();
    Profile = nullptr;
    if (!Mesh)
    {
        return;
    }

    URanwarVehicleWiperProfile* Loaded = AuthoredProfile;
    if (!Loaded)
    {
        const FString Name = Mesh->GetName() + TEXT("WiperProfile");
        const FString Package = FPackageName::GetLongPackagePath(Mesh->GetOutermost()->GetName()) / Name;
        if (FPackageName::DoesPackageExist(Package, nullptr, false))
        {
            Loaded = LoadObject<URanwarVehicleWiperProfile>(nullptr, *(Package + TEXT(".") + Name));
        }
    }
    if (!Loaded || Loaded->Body != Mesh || Loaded->Parts.IsEmpty()
        || Loaded->Parts.ContainsByPredicate([](const FRanwarWiperPart& Part)
        {
            return !Part.Mesh || Part.Axis.IsNearlyZero() || Part.Axis.ContainsNaN()
                || Part.Pivot.ContainsNaN() || !FMath::IsFinite(Part.SweepDegrees);
        }))
    {
        return;
    }

    Profile = Loaded;
    for (const FRanwarWiperPart& Part : Profile->Parts)
    {
        UStaticMeshComponent* Blade = NewObject<UStaticMeshComponent>(GetOwner());
        Blade->SetupAttachment(&Body);
        Blade->SetMobility(EComponentMobility::Movable);
        Blade->SetStaticMesh(Part.Mesh);
        Blade->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
        Blade->SetRelativeLocation(Part.Pivot);
        Blade->RegisterComponent();
        Blades.Add(Blade);
    }
}

void URanwarVehicleWipersComponent::SetRunning(bool bInRunning)
{
    bRunning = bInRunning && HasWipers();
    SetComponentTickEnabled(bRunning || Cycle > 0.0);
}

void URanwarVehicleWipersComponent::TickComponent(float DeltaTime, ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!HasWipers())
    {
        return;
    }

    const double NextCycle = Cycle + DeltaTime / VehicleWiperCycleSeconds;
    if (bRunning)
    {
        Cycle = FMath::Fmod(NextCycle, 1.0);
    }
    else if (NextCycle >= 1.0)
    {
        Cycle = 0.0;
        SetComponentTickEnabled(false);
    }
    else
    {
        Cycle = NextCycle;
    }

    const double Sweep = 0.5 * (1.0 - FMath::Cos(2.0 * UE_DOUBLE_PI * Cycle));
    for (int32 Index = 0; Index < Blades.Num(); ++Index)
    {
        const FRanwarWiperPart& Part = Profile->Parts[Index];
        const double Angle = FMath::DegreesToRadians(Sweep * Part.SweepDegrees);
        Blades[Index]->SetRelativeRotation(FQuat(Part.Axis.GetSafeNormal(), Angle));
    }
}

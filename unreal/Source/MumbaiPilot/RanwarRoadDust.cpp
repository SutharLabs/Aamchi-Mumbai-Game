#include "RanwarRoadDust.h"

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "RanwarTraffic.h"
#include "RanwarVehicle.h"
#include "UObject/ConstructorHelpers.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Engine/Texture2D.h"
#include "Misc/AutomationTest.h"
#endif

namespace
{
    constexpr int32 ParticleLimit = 60;
    constexpr int32 AmbientReserve = 18;
    constexpr float SpawnInterval = 0.12f;
    constexpr double FadeStartDistance = 1150.0;
    constexpr double CullDistance = 2050.0;

    const FVector Up(0.0, 0.0, 1.0);
    const FLinearColor DustTint(0.79f, 0.63f, 0.44f);

    float DryAir(float RoadWetness)
    {
        return 1.0f - FMath::SmoothStep(0.10f, 0.68f, RoadWetness);
    }
}

URanwarRoadDustComponent::URanwarRoadDustComponent(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
    SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SetGenerateOverlapEvents(false);
    SetCastShadow(false);
    SetReceivesDecals(false);
    SetCanEverAffectNavigation(false);
    bAffectDynamicIndirectLighting = false;
    bAffectDistanceFieldLighting = false;
    SetVisibility(false);

    static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> Material(
        TEXT("/Game/Effects/RanwarRoadDust/M_RanwarRoadDust.M_RanwarRoadDust"));
    SetMaterial(0, Material.Get());
}

void URanwarRoadDustComponent::BeginPlay()
{
    Super::BeginPlay();
    if (!GetMaterial(0) || GetWorld()->GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }

    Finish = CreateDynamicMaterialInstance(0, GetMaterial(0));
    Random.GenerateNewSeed();
    Particles.Reserve(ParticleLimit);
    Vertices.Init(FVector::ZeroVector, ParticleLimit * 4);
    Colors.Init(FLinearColor::Transparent, ParticleLimit * 4);
    UVs.Reserve(ParticleLimit * 4);
    TArray<int32> Indices;
    Indices.Reserve(ParticleLimit * 6);
    for (int32 Index = 0; Index < ParticleLimit; ++Index)
    {
        const int32 Base = Index * 4;
        Indices.Append({Base, Base + 1, Base + 2, Base, Base + 2, Base + 3});
        UVs.Append({FVector2D(0, 1), FVector2D(1, 1), FVector2D(1, 0), FVector2D(0, 0)});
    }
    CreateMeshSection_LinearColor(0, Vertices, Indices, {}, UVs, Colors, {}, false, false);
}

void URanwarRoadDustComponent::SetConditions(float RoadWetness, float Daylight, float Monsoon)
{
    Dryness = DryAir(RoadWetness);
    Wind = FVector(15.0, -9.0, 0.0) * FMath::Lerp(1.0f, 1.7f, Monsoon);
    if (Finish)
    {
        // Manual exposure in Ranwar expects scene luminance, including this unlit, translucent layer.
        Finish->SetScalarParameterValue(TEXT("DustRadiance"), FMath::Lerp(27.0f, 2450.0f, Daylight));
    }
}

void URanwarRoadDustComponent::TickComponent(float DeltaSeconds, ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaSeconds, TickType, ThisTickFunction);
    if (Dryness < 0.02f && Particles.IsEmpty())
    {
        return;
    }
    const APlayerController* Controller = GetWorld()->GetFirstPlayerController();
    APawn* Pawn = Controller ? Controller->GetPawn() : nullptr;
    if (!Pawn)
    {
        Particles.Reset();
        SetVisibility(false);
        return;
    }

    FVector Eye;
    FRotator ViewRotation;
    Controller->GetPlayerViewPoint(Eye, ViewRotation);
    if (Pawn != PreviousPawn.Get())
    {
        FootTravel = 0.0;
        PreviousPawn = Pawn;
    }
    SpawnElapsed += DeltaSeconds;
    if (SpawnElapsed >= SpawnInterval)
    {
        if (Dryness >= 0.02f)
        {
            EmitNearby(*Pawn, Eye, ViewRotation, FMath::Min(SpawnElapsed, 0.24f));
        }
        SpawnElapsed = 0.0f;
    }
    UpdateSprites(Eye, ViewRotation, DeltaSeconds);
}

void URanwarRoadDustComponent::EmitNearby(APawn& Pawn, const FVector& Eye, const FRotator& ViewRotation,
    float Elapsed)
{
    FVector Ground = Pawn.GetActorLocation();
    if (const ACharacter* Walker = Cast<ACharacter>(&Pawn))
    {
        Ground.Z -= Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const FVector Velocity = Walker->GetVelocity();
        const double Speed = Velocity.Size2D();
        if (Walker->GetCharacterMovement()->IsMovingOnGround() && Speed > 50.0)
        {
            FootTravel += Speed * Elapsed;
            const float Running = static_cast<float>(FMath::SmoothStep(190.0, 455.0, Speed));
            const double Stride = FMath::Lerp(53.0, 92.0, Running);
            if (FootTravel >= Stride)
            {
                FootTravel = FMath::Fmod(FootTravel, Stride);
                bRightFoot = !bRightFoot;
                const FVector Side = FVector::CrossProduct(Up, Velocity.GetSafeNormal2D());
                const FVector Contact = Ground + Side * (bRightFoot ? 12.0 : -12.0);
                EmitAtGround(Contact, Velocity * 0.065, ESource::Footstep, FMath::Lerp(0.11f, 0.26f, Running));
            }
        }
        else
        {
            FootTravel = 0.0;
        }
    }
    else if (const ARanwarVehicle* Vehicle = Cast<ARanwarVehicle>(&Pawn))
    {
        Ground.Z -= CastChecked<UBoxComponent>(Vehicle->GetRootComponent())->GetScaledBoxExtent().Z;
        EmitTires(*Vehicle, false);
    }

    if (FVector::DistSquared2D(Ground, Eye) < FMath::Square(CullDistance) && Random.FRand() < Dryness)
    {
        const FVector Ahead = ViewRotation.Vector().GetSafeNormal2D();
        const FVector Side = FVector::CrossProduct(Up, Ahead);
        const FVector Source = Ground + Random.FRandRange(200.0f, 1350.0f) * Ahead
            + Random.FRandRange(-420.0f, 420.0f) * Side;
        EmitAtGround(Source, Wind * Random.FRandRange(0.7f, 2.2f), ESource::Gust, 0.17f);
    }

    const ARanwarTrafficCar* Nearest = nullptr;
    double NearestDistance = FMath::Square(1350.0);
    for (TActorIterator<ARanwarTrafficCar> It(GetWorld()); It; ++It)
    {
        const double Distance = FVector::DistSquared2D(It->GetActorLocation(), Eye);
        if (Distance < NearestDistance && It->GetVelocity().SizeSquared2D() > FMath::Square(145.0))
        {
            NearestDistance = Distance;
            Nearest = *It;
        }
    }
    if (Nearest && Random.FRand() < Dryness * 0.54f)
    {
        EmitTires(*Nearest, true);
    }
}

void URanwarRoadDustComponent::EmitTires(const AActor& Vehicle, bool bAmbient)
{
    const UBoxComponent* Chassis = Cast<UBoxComponent>(Vehicle.GetRootComponent());
    const FVector Velocity = Vehicle.GetVelocity();
    const double Speed = Velocity.Size2D();
    if (!Chassis || Speed < 110.0)
    {
        return;
    }
    const float Lift = static_cast<float>(FMath::SmoothStep(110.0, 1050.0, Speed));
    if (Random.FRand() > Dryness * FMath::Lerp(0.26f, 1.0f, Lift))
    {
        return;
    }

    const FVector Extent = Chassis->GetScaledBoxExtent();
    const FVector Forward = Vehicle.GetActorForwardVector().GetSafeNormal2D();
    const FVector Right = FVector::CrossProduct(Up, Forward);
    const double TravelSide = FVector::DotProduct(Forward, Velocity) >= 0.0 ? 1.0 : -1.0;
    bRightTire = !bRightTire;
    const bool bNarrow = Extent.Y < 46.0;
    const double WheelX = FMath::Clamp(Extent.X * 0.72, 29.0, 418.0);
    const double WheelY = bNarrow ? 0.0 : Extent.Y * (bRightTire ? 0.77 : -0.77);
    const FVector Ground = Vehicle.GetActorLocation() - Up * Extent.Z;
    const FVector Contact = Ground - Forward * (WheelX * TravelSide) + Right * WheelY;
    const FVector Gust = Velocity * FMath::Lerp(0.035f, 0.10f, Lift)
        + Right * Random.FRandRange(-22.0f, 22.0f) + Wind;
    const float Weight = bAmbient ? 0.72f : 1.0f;
    const float Strength = FMath::Lerp(0.13f, bNarrow ? 0.30f : 0.37f, Lift) * Weight;
    EmitAtGround(Contact, Gust, ESource::Tire, Strength);
    if (!bAmbient && Lift > 0.54f)
    {
        EmitAtGround(Contact + Forward * (WheelX * 0.28 * TravelSide), Gust, ESource::Tire, Strength * 0.56f);
    }
}

void URanwarRoadDustComponent::EmitAtGround(const FVector& GroundEstimate, const FVector& Gust, ESource Source,
    float Strength)
{
    const bool bAmbient = Source == ESource::Gust;
    if (Particles.Num() >= ParticleLimit - (bAmbient ? AmbientReserve : 0))
    {
        return;
    }
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarDustSurface), true);
    FHitResult Hit;
    if (!GetWorld()->LineTraceSingleByObjectType(Hit, GroundEstimate + Up * 65.0, GroundEstimate - Up * 115.0,
        FCollisionObjectQueryParams(ECC_WorldStatic), Query) || Hit.ImpactNormal.Z < 0.65)
    {
        return;
    }
    const bool bTire = Source == ESource::Tire;
    const bool bFleck = Random.FRand() < (bAmbient ? 0.72f : 0.30f);
    const float Width = bFleck ? Random.FRandRange(2.0f, 5.5f)
        : Random.FRandRange(bTire ? 19.0f : 9.0f, bTire ? 34.0f : 20.0f);
    const float Height = Width * Random.FRandRange(0.44f, 0.79f);
    const float Life = bAmbient ? Random.FRandRange(1.1f, 2.4f) : Random.FRandRange(0.46f, 1.12f);
    const FVector Position = Hit.ImpactPoint + Up * (bAmbient ? Random.FRandRange(9.0f, 47.0f) : Height + 2.0f);
    const FVector Velocity = Gust + Up * Random.FRandRange(8.0f, bTire ? 36.0f : 17.0f);
    Particles.Add({Position, Velocity, 0.0f, Life, Width, Height, Strength * (bFleck ? 1.35f : 1.0f),
        static_cast<float>(Random.FRandRange(-0.42f, 0.42f))});
}

void URanwarRoadDustComponent::UpdateSprites(const FVector& Eye, const FRotator& ViewRotation, float DeltaSeconds)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(RanwarRoadDust);
    for (int32 Index = Particles.Num() - 1; Index >= 0; --Index)
    {
        FParticle& Particle = Particles[Index];
        Particle.Age += DeltaSeconds;
        if (Particle.Age >= Particle.Life || FVector::DistSquared(Particle.Position, Eye) >= FMath::Square(CullDistance))
        {
            Particles.RemoveAtSwap(Index, 1, EAllowShrinking::No);
            continue;
        }
        Particle.Position += Particle.Velocity * DeltaSeconds;
        Particle.Velocity = FMath::VInterpTo(Particle.Velocity, Wind, DeltaSeconds, 1.9f);
    }
    if (Particles.IsEmpty())
    {
        SetVisibility(false);
        return;
    }

    const FTransform Transform = GetComponentTransform();
    const FVector CameraRight = FRotationMatrix(ViewRotation).GetUnitAxis(EAxis::Y);
    const FVector CameraUp = FRotationMatrix(ViewRotation).GetUnitAxis(EAxis::Z);
    for (int32 Index = 0; Index < Particles.Num(); ++Index)
    {
        const FParticle& Particle = Particles[Index];
        const float Age = Particle.Age / Particle.Life;
        const float Growth = 1.0f + Age * 0.79f;
        const double Angle = Particle.Angle + Age * 0.15;
        const FVector Right = (CameraRight * FMath::Cos(Angle) + CameraUp * FMath::Sin(Angle)) * (Particle.HalfWidth * Growth);
        const FVector Upwards = (CameraUp * FMath::Cos(Angle) - CameraRight * FMath::Sin(Angle)) * (Particle.HalfHeight * Growth);
        const FVector Local = Transform.InverseTransformPosition(Particle.Position);
        const FVector Horizontal = Transform.InverseTransformVector(Right);
        const FVector Vertical = Transform.InverseTransformVector(Upwards);
        const float Distance = static_cast<float>(FVector::Dist(Particle.Position, Eye));
        const float Fade = 1.0f - FMath::SmoothStep(static_cast<float>(FadeStartDistance),
            static_cast<float>(CullDistance), Distance);
        FLinearColor Color = DustTint;
        Color.A = Particle.Strength * Dryness * Fade * FMath::SmoothStep(0.0f, 0.16f, Age)
            * (1.0f - FMath::SmoothStep(0.16f, 1.0f, Age));
        const int32 Base = Index * 4;
        Vertices[Base] = Local - Horizontal - Vertical;
        Vertices[Base + 1] = Local + Horizontal - Vertical;
        Vertices[Base + 2] = Local + Horizontal + Vertical;
        Vertices[Base + 3] = Local - Horizontal + Vertical;
        for (int32 Corner = 0; Corner < 4; ++Corner)
        {
            Colors[Base + Corner] = Color;
        }
    }
    // Keep the section topology fixed and collapse unused quads inside its current bounds.
    for (int32 Vertex = Particles.Num() * 4; Vertex < Vertices.Num(); ++Vertex)
    {
        Vertices[Vertex] = Vertices[0];
        Colors[Vertex] = FLinearColor::Transparent;
    }
    UpdateMeshSection_LinearColor(0, Vertices, {}, UVs, Colors, {}, false);
    SetVisibility(true);
}

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarRoadDustTest, "AamchiMumbai.Ranwar.RoadDust",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarRoadDustTest::RunTest(const FString& Parameters)
{
    const URanwarRoadDustComponent* Dust = NewObject<URanwarRoadDustComponent>();
    const UMaterialInterface* Material = Dust->GetMaterial(0);
    if (TestNotNull(TEXT("The native dust component loads its cooked material"), Material))
    {
        TestTrue(TEXT("Dust keeps the road visible through its soft particles"),
            Material->GetBlendMode() == BLEND_Translucent);
    }
    TestFalse(TEXT("Road dust doesn't add collision to gameplay"), Dust->IsCollisionEnabled());
    TestFalse(TEXT("Dust starts hidden before the first emission"), Dust->IsVisible());

    const UTexture2D* Coverage = LoadObject<UTexture2D>(nullptr,
        TEXT("/Game/Effects/RanwarRoadDust/T_RanwarRoadDustCoverage.T_RanwarRoadDustCoverage"));
    if (TestNotNull(TEXT("The registered road coverage is available in the installed game"), Coverage))
    {
        TestTrue(TEXT("Coverage resolves narrow alleys within its texture budget"),
            Coverage->GetSizeX() >= 512 && Coverage->GetSizeX() <= 2048
            && Coverage->GetSizeY() >= 512 && Coverage->GetSizeY() <= 2048);
    }
    TestEqual(TEXT("Dry asphalt can lift dust"), DryAir(0.0f), 1.0f);
    TestTrue(TEXT("Damp pavement suppresses dust gradually"), DryAir(0.42f) > 0.0f && DryAir(0.42f) < 0.6f);
    TestEqual(TEXT("Rain-soaked roads stop lifting dust"), DryAir(0.75f), 0.0f);
    return true;
}

#endif

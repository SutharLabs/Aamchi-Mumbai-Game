#include "RanwarVehicleMirrors.h"

#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/RotationMatrix.h"
#include "Misc/App.h"

namespace
{
    constexpr int32 MirrorResolution = 192;
    constexpr float MirrorFieldOfView = 26.0f;
    constexpr float CaptureInterval = 1.0f / 24.0f;
    constexpr float MirrorFarDistance = 12500.0f;
    const FName ReflectionTexture(TEXT("RearViewTexture"));
    TAutoConsoleVariable<int32> CVarVehicleMirrors(
        TEXT("r.Ranwar.VehicleMirrors"), 1, TEXT("Render the controlled vehicle's side mirrors (0 = off, 1 = on)."));

    FVector ReflectedDirection(const FVector& Center, const FVector& Normal, const FVector& Eye)
    {
        return (Center - Eye).GetSafeNormal().MirrorByVector(Normal);
    }
}

void URanwarVehicleMirrors::Configure(UStaticMeshComponent& Mesh, UMaterialInterface* Material,
    const TArray<FRanwarVehicleMirrorLens>& AuthoredLenses)
{
    Stop();
    for (USceneCaptureComponent2D* Capture : Captures)
    {
        if (Capture)
        {
            Capture->DestroyComponent();
        }
    }
    Captures.Reset();
    Mirrors.Reset();
    IdleFinishes.Reset();
    SlotIndices.Reset();
    Lenses.Reset();
    LensMesh = &Mesh;
    MirrorMaterial = Material;
    if (!Material)
    {
        return;
    }
    for (const FRanwarVehicleMirrorLens& Lens : AuthoredLenses)
    {
        const int32 Index = Mesh.GetMaterialIndex(Lens.MaterialSlot);
        if (Index != INDEX_NONE && !SlotIndices.Contains(Index) && Lens.Normal.IsNormalized() && !Lens.Center.ContainsNaN())
        {
            Lenses.Add(Lens);
            SlotIndices.Add(Index);
            IdleFinishes.Add(Mesh.OverrideMaterials.IsValidIndex(Index) ? Mesh.OverrideMaterials[Index].Get() : nullptr);
        }
    }
    Captures.SetNum(Lenses.Num());
    Mirrors.SetNum(Lenses.Num());
}

void URanwarVehicleMirrors::PrepareCapture(int32 Index)
{
    // One capture at a time. Retain each allocated target when the rider parks.
    AActor* Owner = GetOwner();
    USceneCaptureComponent2D* Capture = NewObject<USceneCaptureComponent2D>(Owner);
    UTextureRenderTarget2D* Target = NewObject<UTextureRenderTarget2D>(Capture);
    Target->ClearColor = FLinearColor::Black;
    Target->InitCustomFormat(MirrorResolution, MirrorResolution, PF_FloatRGBA, true);
    Capture->TextureTarget = Target;
    Capture->CaptureSource = SCS_SceneColorHDRNoAlpha;
    Capture->bCaptureEveryFrame = false;
    Capture->bCaptureOnMovement = false;
    Capture->PrimaryComponentTick.bStartWithTickEnabled = false;
    Capture->FOVAngle = MirrorFieldOfView;
    Capture->MaxViewDistanceOverride = MirrorFarDistance;
    Capture->LODDistanceFactor = 2.0f;
    Capture->ShowFlags.SetPostProcessing(false);
    Capture->ShowFlags.SetScreenSpaceReflections(false);
    Capture->ShowFlags.SetVolumetricFog(false);
    Capture->HiddenActors.Add(Owner);
    Capture->RegisterComponentWithWorld(GetWorld());
    Captures[Index] = Capture;
    Mirrors[Index] = UMaterialInstanceDynamic::Create(MirrorMaterial, this);
    Mirrors[Index]->SetTextureParameterValue(ReflectionTexture, Target);
}

void URanwarVehicleMirrors::Update(float DeltaSeconds, const FVector& RiderEye, const FVector& ViewOrigin,
    const FVector& ViewForward)
{
    if (Lenses.IsEmpty() || !FApp::CanEverRender() || GetWorld()->GetFeatureLevel() < ERHIFeatureLevel::SM5
        || CVarVehicleMirrors.GetValueOnGameThread() == 0)
    {
        Stop();
        return;
    }
    RefreshRemaining -= DeltaSeconds;
    if (RefreshRemaining > 0.0f)
    {
        return;
    }
    RefreshRemaining = FMath::Max(0.0f, RefreshRemaining + CaptureInterval);
    const FTransform& Fork = LensMesh->GetComponentTransform();
    for (int32 Attempt = 0; Attempt < Lenses.Num(); ++Attempt)
    {
        const int32 Index = NextLens;
        NextLens = (NextLens + 1) % Lenses.Num();
        const FRanwarVehicleMirrorLens& Lens = Lenses[Index];
        const FVector Center = Fork.TransformPosition(Lens.Center);
        const FVector Normal = Fork.TransformVectorNoScale(Lens.Normal);
        const FVector ToLens = (Center - ViewOrigin).GetSafeNormal();
        if (FVector::DotProduct(ViewForward, ToLens) < 0.60 || FVector::DotProduct(Normal, ToLens) > -0.05
            || FVector::DotProduct(Normal, RiderEye - Center) < 1.0)
        {
            continue;
        }
        if (!Captures[Index])
        {
            PrepareCapture(Index);
        }
        const FVector Direction = ReflectedDirection(Center, Normal, RiderEye);
        const FRotator Aim = FRotationMatrix::MakeFromXZ(Direction, Fork.GetUnitAxis(EAxis::Z)).Rotator();
        USceneCaptureComponent2D* Capture = Captures[Index];
        Capture->SetWorldLocationAndRotation(Center + Normal, Aim);
        Capture->CaptureSceneDeferred();
        if (LensMesh->GetMaterial(SlotIndices[Index]) != Mirrors[Index])
        {
            LensMesh->SetMaterial(SlotIndices[Index], Mirrors[Index]);
        }
        return;
    }
}

void URanwarVehicleMirrors::Stop()
{
    for (int32 Index = 0; Index < Mirrors.Num(); ++Index)
    {
        if (Mirrors[Index] && LensMesh->GetMaterial(SlotIndices[Index]) == Mirrors[Index])
        {
            LensMesh->SetMaterial(SlotIndices[Index], IdleFinishes[Index]);
        }
    }
    NextLens = 0;
    RefreshRemaining = 0.0f;
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVehicleMirrorOptics, "AamchiMumbai.Ranwar.VehicleMirrorOptics",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarVehicleMirrorOptics::RunTest(const FString& Parameters)
{
    const FVector Eye(-26.0, 0.0, 151.0);
    const FVector LensPosition(33.8, 34.4, 124.9);
    const FVector Normal = FVector(-1.0, -0.176327, 0.19438).GetSafeNormal();
    const FVector Right = ReflectedDirection(LensPosition, Normal, Eye);
    const FVector Left = ReflectedDirection(LensPosition * FVector(1.0, -1.0, 1.0),
        Normal * FVector(1.0, -1.0, 1.0), Eye);
    TestTrue(TEXT("Mirrors look rearward and cover their own sides"), Right.X < -0.95 && Right.Y > 0.10 && Left.Y < -0.10);
    TestTrue(TEXT("Mirrors resolve the road instead of pointing at the ground"), FMath::Abs(Right.Z) < 0.15);
    TestTrue(TEXT("Both mirrors share the same elevation"), FMath::IsNearlyEqual(Right.Z, Left.Z));
    const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(15.0));
    const FVector Origin(125.0, -400.0, 230.0);
    const FVector Rotated = ReflectedDirection(Origin + Turn.RotateVector(LensPosition),
        Turn.RotateVector(Normal), Origin + Turn.RotateVector(Eye));
    TestTrue(TEXT("Reflection follows a translated and steered lens"), Rotated.Equals(Turn.RotateVector(Right)));
    return true;
}
#endif

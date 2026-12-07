#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RanwarGame.h"
#include "UnrealClient.h"

namespace
{
    class FCheckOmkarAppearance final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckOmkarAppearance(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 20.0)
        {
        }

        bool Update() override
        {
            const double Now = FPlatformTime::Seconds();
            if (Camera.IsValid())
            {
                return PresentCapture(Now);
            }
            UWorld* World = GEngine ? GEngine->GetCurrentPlayWorld() : nullptr;
            APlayerController* Controller = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Controller ? Cast<ARanwarCharacter>(Controller->GetPawn()) : nullptr;
            if (!Walker || !Walker->GetMetaHumanVisual())
            {
                if (Now < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("Ranwar did not spawn the native playable Omkar."));
                return true;
            }

            const USkeletalMeshComponent* Body = Walker->GetAvatarBody();
            const USkeletalMesh* BodyMesh = Body->GetSkeletalMeshAsset();
            const bool bOriginal = FParse::Param(FCommandLine::Get(), TEXT("RanwarOmkarAppearanceOriginal"));
            Test.TestTrue(TEXT("The current r005 Omkar body is active"),
                BodyMesh && BodyMesh->GetPathName().StartsWith(TEXT("/Game/OmkarAssembled/r005/")));
            const FVector BodyScale = Body->GetComponentTransform().GetScale3D();
            Test.TestTrue(TEXT("The standing height adjustment preserves the width and stride axes"),
                BodyScale.Equals(FVector(1.0, 1.0, bOriginal ? 1.0 : 0.965), 0.001));
            const UCapsuleComponent* Capsule = Walker->GetCapsuleComponent();
            const double FootPlane = Capsule->GetComponentLocation().Z - Capsule->GetScaledCapsuleHalfHeight();
            if (BodyMesh)
            {
                const FBox BodyBounds = BodyMesh->GetBounds().GetBox().TransformBy(Body->GetComponentTransform());
                Test.TestTrue(TEXT("The registered body meets the same capsule foot plane"),
                    FMath::IsNearlyEqual(BodyBounds.Min.Z, FootPlane, 0.25));
            }

            const FHashedMaterialParameterInfo Color(TEXT("Basecolor Global Multiply Post-Bake"));
            const float ExpectedGain = bOriginal ? 1.0f : 1.08f;
            const FLinearColor ExpectedColor(ExpectedGain, ExpectedGain, ExpectedGain, 1.0f);
            TInlineComponentArray<USkeletalMeshComponent*> Meshes(Walker->GetMetaHumanVisual());
            for (const USkeletalMeshComponent* Mesh : Meshes)
            {
                if (Mesh->GetFName() == TEXT("Body") || Mesh->GetFName() == TEXT("Face"))
                {
                    int32 MatchedSlots = 0;
                    for (int32 Slot = 0; Slot < Mesh->GetNumMaterials(); ++Slot)
                    {
                        const UMaterialInterface* Material = Mesh->GetMaterial(Slot);
                        FLinearColor Value;
                        if (Material && Material->GetVectorParameterValue(Color, Value))
                        {
                            ++MatchedSlots;
                            Test.TestTrue(Mesh->GetName() + TEXT(" uses the expected skin gain"),
                                Value.Equals(ExpectedColor, 0.001f));
                        }
                    }
                    Test.TestEqual(Mesh->GetName() + TEXT(" has one matching native skin slot"), MatchedSlots, 1);
                }
            }
            if (!FApp::CanEverRender() || !FParse::Param(FCommandLine::Get(), TEXT("RanwarOmkarAppearancePhotos")))
            {
                return true;
            }

            const FVector Ground = Capsule->GetComponentLocation() - FVector::UpVector * Capsule->GetScaledCapsuleHalfHeight();
            const FVector Forward = Walker->GetActorForwardVector();
            CameraGround = Ground;
            const FVector Target = Ground + FVector::UpVector * 99.0;
            FCollisionQueryParams Query(SCENE_QUERY_STAT(OmkarAppearanceCamera), false, Walker);
            Query.AddIgnoredActor(Walker->GetMetaHumanVisual());
            for (const double Angle : {-17.0, 17.0, -35.0, 35.0, -55.0, 55.0})
            {
                CameraDirection = Forward.RotateAngleAxis(Angle, FVector::UpVector);
                if (!World->LineTraceTestByObjectType(Target + CameraDirection * 460.0 + FVector::UpVector * 11.0,
                    Target, FCollisionObjectQueryParams(ECC_WorldStatic), Query))
                {
                    break;
                }
            }
            ACameraActor* FixedView = World->SpawnActor<ACameraActor>();
            if (!Test.TestNotNull(TEXT("The Omkar appearance review camera spawns"), FixedView))
            {
                return true;
            }
            Camera = FixedView;
            Player = Controller;
            OriginalTarget = Controller->GetViewTarget();
            SetupView(99.0, 460.0, 48.0);
            Controller->SetViewTargetWithBlend(FixedView, 0.0f);
            Deadline = Now + 1.0;
            return false;
        }

    private:
        void SetupView(double FocusHeight, double Distance, float Fov) const
        {
            const FVector Target = CameraGround + FVector::UpVector * FocusHeight;
            const FVector Eye = Target + CameraDirection * Distance + FVector::UpVector * 11.0;
            Camera->SetActorLocationAndRotation(Eye, (Target - Eye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(Fov);
        }

        bool PresentCapture(double Now)
        {
            if (!bRequested && Now < Deadline)
            {
                return false;
            }
            if (!bRequested)
            {
                FScreenshotRequest::RequestScreenshot(false);
                bRequested = true;
                Deadline = Now + 5.0;
                return false;
            }
            if (FScreenshotRequest::IsScreenshotRequested())
            {
                if (Now < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("The Omkar comparison screenshot did not render."));
                RestoreView();
                return true;
            }
            if (!bCloseUp)
            {
                SetupView(162.0, 130.0, 42.0);
                bCloseUp = true;
                bRequested = false;
                Deadline = Now + 0.65;
                return false;
            }
            RestoreView();
            return true;
        }

        void RestoreView() const
        {
            if (Player.IsValid() && OriginalTarget.IsValid())
            {
                Player->SetViewTargetWithBlend(OriginalTarget.Get(), 0.0f);
            }
            Camera->Destroy();
        }

        FAutomationTestBase& Test;
        TWeakObjectPtr<ACameraActor> Camera;
        TWeakObjectPtr<APlayerController> Player;
        TWeakObjectPtr<AActor> OriginalTarget;
        FVector CameraGround = FVector::ZeroVector;
        FVector CameraDirection = FVector::ForwardVector;
        double Deadline;
        bool bRequested = false;
        bool bCloseUp = false;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarOmkarAppearance, "AamchiMumbai.Ranwar.OmkarAppearance",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarOmkarAppearance::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckOmkarAppearance(*this));
    return true;
}

#endif

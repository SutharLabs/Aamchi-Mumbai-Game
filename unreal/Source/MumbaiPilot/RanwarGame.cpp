#include "RanwarGame.h"
#include "RanwarStrideAnimation.h"

#include "Animation/AnimSequence.h"
#include "ReferenceSkeleton.h"
#include "AnimationRuntime.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "GroomComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "RanwarAudio.h"
#include "RanwarBus.h"
#include "RanwarEnvironment.h"
#include "RanwarSeaLinkLighting.h"
#include "RanwarMap.h"
#include "RanwarPlayerController.h"
#include "RanwarRoute.h"
#include "RanwarTraffic.h"
#include "RanwarVehicle.h"
#include "RanwarVestibuleDoor.h"
#include "SeaLinkGame.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/UObjectGlobals.h"

namespace
{
    constexpr float WalkingFieldOfView = 78.0f;
    constexpr float CloseWallWalkingFieldOfView = 86.0f;

    constexpr TCHAR MetaHumanFolder[] = TEXT("/Game/OmkarAssembled/r005/Omkar/");
    constexpr TCHAR PreviousMetaHumanFolder[] = TEXT("/Game/OmkarAssembled/r004/Omkar/");

    constexpr double OmkarStandingHeightScale = 0.965;
    constexpr float OmkarSkinBasecolorGain = 1.08f;
    constexpr TCHAR OmkarSkinGainParameter[] = TEXT("Basecolor Global Multiply Post-Bake");

    bool FindOmkarSkin(USkeletalMeshComponent& Mesh, FName MaterialName, int32& Slot,
        FLinearColor& BasecolorMultiplier)
    {
        static const FHashedMaterialParameterInfo GainParameter(OmkarSkinGainParameter);
        for (int32 Index = 0; Index < Mesh.GetNumMaterials(); ++Index)
        {
            const UMaterialInterface* Material = Mesh.GetMaterial(Index);
            if (Material && Material->GetFName() == MaterialName)
            {
                Slot = Index;
                return Material->GetVectorParameterValue(GainParameter, BasecolorMultiplier);
            }
        }
        return false;
    }

    bool ApplyOmkarSkinTone(USkeletalMeshComponent& Body, USkeletalMeshComponent& Face)
    {
        int32 BodySlot = INDEX_NONE;
        int32 FaceSlot = INDEX_NONE;
        FLinearColor BodyMultiplier;
        FLinearColor FaceMultiplier;
        if (!FindOmkarSkin(Body, TEXT("MI_Body_Baked"), BodySlot, BodyMultiplier)
            || !FindOmkarSkin(Face, TEXT("MI_Face_Skin_Baked_LOD5to7"), FaceSlot, FaceMultiplier))
        {
            return false;
        }
        UMaterialInstanceDynamic* BodySkin = UMaterialInstanceDynamic::Create(Body.GetMaterial(BodySlot), &Body);
        UMaterialInstanceDynamic* FaceSkin = UMaterialInstanceDynamic::Create(Face.GetMaterial(FaceSlot), &Face);
        if (!BodySkin || !FaceSkin)
        {
            return false;
        }
        static const FName GainParameter(OmkarSkinGainParameter);
        const FLinearColor Gain(OmkarSkinBasecolorGain, OmkarSkinBasecolorGain, OmkarSkinBasecolorGain, 1.0f);
        const FLinearColor BodyGain = BodyMultiplier * Gain;
        const FLinearColor FaceGain = FaceMultiplier * Gain;
        BodySkin->SetVectorParameterValue(GainParameter, BodyGain);
        FaceSkin->SetVectorParameterValue(GainParameter, FaceGain);
        const FHashedMaterialParameterInfo ParameterInfo(GainParameter);
        if (!BodySkin->GetVectorParameterValue(ParameterInfo, BodyMultiplier) || !BodyMultiplier.Equals(BodyGain)
            || !FaceSkin->GetVectorParameterValue(ParameterInfo, FaceMultiplier) || !FaceMultiplier.Equals(FaceGain))
        {
            return false;
        }
        Body.SetMaterial(BodySlot, BodySkin);
        Face.SetMaterial(FaceSlot, FaceSkin);
        return true;
    }

    constexpr float WalkSpeed = 154.0f;
    constexpr float RunSpeed = 360.0f;
    constexpr double WalkClipSpeed = 89.3;
    constexpr double RunClipSpeed = 293.7;
    constexpr double NativeWalkStrideScale = 0.76;
    constexpr double NativeRunStrideScale = 0.72;
    // Each animation loop contains two footfalls at the retargeted clip speed.
    constexpr double WalkStepDistance = 59.5;
    constexpr double RunRightContact = 5.0 / 30.0;
    constexpr double RunLeftContact = 16.0 / 30.0;
    constexpr float StickLookDegreesPerSecond = 120.0f;
    constexpr float LandmarkRange = 265.0f;
    constexpr float LandmarkScanInterval = 0.15f;
    constexpr double LandmarkReadTime = 6.0;

    ARanwarRoute* FindRoute(const UWorld* World)
    {
        const ARanwarGameMode* Mode = World ? World->GetAuthGameMode<ARanwarGameMode>() : nullptr;
        return Mode ? Mode->GetRoute() : nullptr;
    }

    ARanwarBus* FindDoubleDecker(const UWorld* World)
    {
        const ARanwarGameMode* Mode = World ? World->GetAuthGameMode<ARanwarGameMode>() : nullptr;
        return Mode ? Mode->GetDoubleDecker() : nullptr;
    }

    template <typename AssetType>
    AssetType* LoadOmkarAsset(const TCHAR* AssetName)
    {
        const FString Package = FString(TEXT("/Game/Ranwar/Characters/Omkar/")) + AssetName;
        if (!FPackageName::DoesPackageExist(Package, nullptr, false))
        {
            return nullptr;
        }
        return LoadObject<AssetType>(nullptr, *(Package + TEXT(".") + AssetName));
    }

    UAnimSequence* LoadMetaHumanClip(const TCHAR* Folder, const TCHAR* Name)
    {
        const FString Package = FString(Folder) + TEXT("Animations/") + Name;
        return FPackageName::DoesPackageExist(Package, nullptr, false)
            ? LoadObject<UAnimSequence>(nullptr, *(Package + TEXT(".") + Name))
            : nullptr;
    }
}

ARanwarLandmark::ARanwarLandmark()
{
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("LandmarkOrigin"));
    DisplayName = NSLOCTEXT("Ranwar", "LandmarkName", "Landmark");
}

ARanwarCharacter::ARanwarCharacter()
{
    PrimaryActorTick.bCanEverTick = true;
    GetCapsuleComponent()->InitCapsuleSize(31.0f, 84.0f);
    bUseControllerRotationYaw = false;
    BaseEyeHeight = 56.0f;

    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->bOrientRotationToMovement = true;
    Movement->RotationRate = FRotator(0.0, 420.0, 0.0);
    Movement->MaxWalkSpeed = WalkSpeed;
    Movement->MaxAcceleration = 960.0f;
    Movement->BrakingDecelerationWalking = 1200.0f;
    Movement->JumpZVelocity = 325.0f;
    Movement->MaxStepHeight = 35.0f;
    Movement->SetWalkableFloorAngle(46.0f);
    Movement->bUseFlatBaseForFloorChecks = true;
    Movement->LedgeCheckThreshold = 4.0f;

    GetMesh()->SetRelativeLocation(FVector(0.0, 0.0, -84.0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    FollowArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("FollowArm"));
    FollowArm->SetupAttachment(GetCapsuleComponent());
    // A high pivot keeps a retracted boom near eye level. The offset lowers the normal view.
    FollowArm->SetRelativeLocation(FVector(0.0, 0.0, 74.0));
    FollowArm->TargetArmLength = 370.0f;
    FollowArm->SocketOffset = FVector(0.0, -22.0, -7.0);
    FollowArm->bUsePawnControlRotation = true;
    FollowArm->bDoCollisionTest = true;
    FollowArm->ProbeSize = 12.0f;

    FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
    FollowCamera->SetupAttachment(FollowArm, USpringArmComponent::SocketName);
    FollowCamera->bUsePawnControlRotation = false;
    FollowCamera->SetFieldOfView(WalkingFieldOfView);

    WalkTestMarker = CreateDefaultSubobject<USceneComponent>(TEXT("WalkTestMarker"));
    WalkTestMarker->SetupAttachment(GetCapsuleComponent());
    UStaticMeshComponent* Marker = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MarkerVisual"));
    Marker->SetupAttachment(WalkTestMarker);
    Marker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Marker->SetGenerateOverlapEvents(false);
    Marker->SetRelativeLocation(FVector(0.0, 0.0, -4.0));
    Marker->SetRelativeScale3D(FVector(0.48, 0.48, 1.58));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> MarkerMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    if (MarkerMesh.Succeeded())
    {
        Marker->SetStaticMesh(MarkerMesh.Object);
    }
}

void ARanwarCharacter::BeginPlay()
{
    Super::BeginPlay();
    StartTransform = GetActorTransform();
    SafeGroundTransform = StartTransform;
    SafeGroundHistory.Reset();
    SafeGroundHistory.Add(StartTransform);
    for (TActorIterator<ARanwarEnvironment> EnvIt(GetWorld()); EnvIt; ++EnvIt)
    {
        CachedEnvironment = *EnvIt;
        break;
    }
    LoadOmkarAppearance();
    WalkTestMarker->SetVisibility(GetAvatarBody()->GetSkeletalMeshAsset() == nullptr, true);
    GetWorldTimerManager().SetTimer(
        LandmarkScanTimer, this, &ARanwarCharacter::UpdateLandmarkFocus, LandmarkScanInterval, true);
}

void ARanwarCharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (IsLocallyControlled())
    {
        UpdateWalkingCamera(DeltaSeconds);
    }
    if (Health > 0.0f && IsPlayerControlled())
    {
        const double CapsuleHalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 84.0;
        const double FootZ = GetActorLocation().Z - CapsuleHalfH;
        const ARanwarEnvironment* Env = CachedEnvironment.Get();
        const double SeaLevelZ = Env ? Env->GetSeaLevelZ() : -95.0;
        const double SignedShoreDist = Env ? Env->GetSignedShorelineDistance(GetActorLocation()) : 1e6;

        // Cached shoreline-relative foot-height ocean guard: SeaLevelZ is ~ -26 cm while dry Bandra pavement is ~ +1..+15 cm.
        // Only rescue when feet genuinely drop to/below waterline near coast (< SeaLevelZ + 8 cm) or fall deep below world.
        const bool bFeetInWater = (SignedShoreDist < 140.0 && FootZ < SeaLevelZ + 8.0) || (FootZ < SeaLevelZ - 140.0);
        if (bFeetInWater)
        {
            bool bRecovered = false;
            for (int32 i = SafeGroundHistory.Num() - 1; i >= 0; --i)
            {
                const FVector CandLoc = SafeGroundHistory[i].GetLocation() + FVector(0.0, 0.0, 14.0);
                if (TeleportTo(CandLoc, SafeGroundHistory[i].Rotator(), false, false))
                {
                    bRecovered = true;
                    break;
                }
            }
            if (!bRecovered)
            {
                bRecovered = TeleportTo(StartTransform.GetLocation() + FVector(0.0, 0.0, 14.0), StartTransform.Rotator(), false, false);
            }
            ++OceanGuardRescueCount;
            GetCharacterMovement()->StopMovementImmediately();
            // Real camera cut snap after ocean recovery so camera lag never drags across the seawall!
            if (APlayerController* PC = Cast<APlayerController>(GetController()))
            {
                if (PC->PlayerCameraManager)
                {
                    PC->PlayerCameraManager->SetGameCameraCutThisFrame();
                }
            }
        }
        else if (GetCharacterMovement()->IsMovingOnGround() && FootZ >= SeaLevelZ + 22.0 && SignedShoreDist >= 300.0)
        {
            const double Now = GetWorld()->GetTimeSeconds();
            if (Now - LastSafeSampleTime >= 0.5)
            {
                const UPrimitiveComponent* FloorComp = GetCharacterMovement()->CurrentFloor.HitResult.GetComponent();
                const AActor* FloorActor = FloorComp ? FloorComp->GetOwner() : nullptr;
                const bool bSafeFloor = !FloorComp
                    || (!FloorComp->IsSimulatingPhysics() && !Cast<APawn>(FloorActor)
                        && (FloorComp->Mobility == EComponentMobility::Static || FloorComp->GetComponentVelocity().IsNearlyZero(1.0)));
                if (bSafeFloor)
                {
                    SafeGroundTransform = GetActorTransform();
                    SafeGroundHistory.Add(SafeGroundTransform);
                    if (SafeGroundHistory.Num() > 4)
                    {
                        SafeGroundHistory.RemoveAt(0);
                    }
                    LastSafeSampleTime = Now;
                }
            }
        }
        if (GetCharacterMovement()->IsMovingOnGround() && Health < 50.0f && GetWorld()->GetTimeSeconds() - LastDamageTime > 7.0)
        {
            Health = FMath::Min(Health + DeltaSeconds * 4.0f, 50.0f);
        }
    }
    const double Traveled = ActiveLoop && !bMetaHumanSeated ? UpdateLocomotion(DeltaSeconds) : 0.0;
    const double Speed = GetVelocity().Size2D();
    if (Health > 0.0f && IsLocallyControlled() && GetCharacterMovement()->IsMovingOnGround() && Speed > 20.0)
    {
        if (bNativeLocomotion)
        {
            const USkeletalMeshComponent* Avatar = GetAvatarBody();
            const bool bLeftPlanted = Avatar->GetBoneLocation(TEXT("ball_l"), EBoneSpaces::ComponentSpace).Z - FootGroundLift.X < 4.5;
            const bool bRightPlanted = Avatar->GetBoneLocation(TEXT("ball_r"), EBoneSpaces::ComponentSpace).Z - FootGroundLift.Y < 4.5;
            if (bFootContactsInitialized && Traveled > 0.0)
            {
                if (bLeftPlanted && !bLeftFootPlanted)
                {
                    RanwarAudio::PlayFootstep(*this, ActiveLoop == RunLoop, false);
                }
                if (bRightPlanted && !bRightFootPlanted)
                {
                    RanwarAudio::PlayFootstep(*this, ActiveLoop == RunLoop, true);
                }
            }
            bFootContactsInitialized = true;
            bLeftFootPlanted = bLeftPlanted;
            bRightFootPlanted = bRightPlanted;
            return;
        }
        if (RunLoop && ActiveLoop == RunLoop)
        {
            DistanceSinceStep = 0.0;
            const double Current = LocomotionPosition;
            double Previous = LastRunStepPosition;
            LastRunStepPosition = Current;
            if (Previous < 0.0 || Previous == Current)
            {
                return;
            }
            if (Current < Previous)
            {
                Previous -= RunLoop->GetPlayLength();
            }
            if (Previous < RunLeftContact && Current >= RunLeftContact)
            {
                RanwarAudio::PlayFootstep(*this, true, false);
            }
            else if (Previous < RunRightContact && Current >= RunRightContact)
            {
                RanwarAudio::PlayFootstep(*this, true, true);
            }
            return;
        }
        LastRunStepPosition = -1.0;
        DistanceSinceStep += Traveled;
        if (DistanceSinceStep >= WalkStepDistance)
        {
            RanwarAudio::PlayFootstep(*this, false, bRightFootNext);
            bRightFootNext = !bRightFootNext;
            DistanceSinceStep = FMath::Fmod(DistanceSinceStep, WalkStepDistance);
        }
    }
    else
    {
        DistanceSinceStep = 0.0;
        LastRunStepPosition = -1.0;
        bFootContactsInitialized = false;
    }
}

void ARanwarCharacter::UpdateWalkingCamera(float DeltaSeconds)
{
    float TargetFieldOfView = WalkingFieldOfView;
    if (FollowArm->IsCollisionFixApplied())
    {
        const double ClearDistance = FVector::Dist(FollowArm->GetComponentLocation(), FollowCamera->GetComponentLocation());
        TargetFieldOfView = static_cast<float>(FMath::GetMappedRangeValueClamped(FVector2D(145.0, 275.0),
            FVector2D(CloseWallWalkingFieldOfView, WalkingFieldOfView), ClearDistance));
    }
    FollowCamera->SetFieldOfView(FMath::FInterpTo(FollowCamera->FieldOfView, TargetFieldOfView, DeltaSeconds, 7.0f));
}

float ARanwarCharacter::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent,
    AController* EventInstigator, AActor* DamageCauser)
{
    if (Health <= 0.0f || !FMath::IsFinite(DamageAmount) || DamageAmount <= 0.0f)
    {
        return 0.0f;
    }
    const float Applied = FMath::Clamp(Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser), 0.0f, Health);
    if (Applied <= 0.0f)
    {
        return 0.0f;
    }
    Health -= Applied;
    LastDamageTime = GetWorld()->GetTimeSeconds();
    if (Health <= 0.0f)
    {
        GetCharacterMovement()->DisableMovement();
        InteractionDetails = NSLOCTEXT("Ranwar", "Injured", "Omkar is injured and will recover at the BEST stop.");
        DetailsUntil = LastDamageTime + 2.0;
        GetWorldTimerManager().SetTimer(RecoveryTimer, this, &ARanwarCharacter::RecoverAtStop, 2.0f, false);
    }
    return Applied;
}

void ARanwarCharacter::Landed(const FHitResult& Hit)
{
    const float ImpactSpeed = static_cast<float>(-GetVelocity().Z);
    Super::Landed(Hit);
    if (ImpactSpeed > 840.0f)
    {
        TakeDamage((ImpactSpeed - 840.0f) * 0.11f, FDamageEvent(), nullptr, nullptr);
    }
}

void ARanwarCharacter::FellOutOfWorld(const UDamageType& DamageType)
{
    if (TeleportTo(SafeGroundTransform.GetLocation() + FVector(0.0, 0.0, 8.0), SafeGroundTransform.Rotator()))
    {
        GetCharacterMovement()->StopMovementImmediately();
        GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        InteractionDetails = NSLOCTEXT("Ranwar", "ReturnToStreet", "Returned to the last safe spot on the street.");
        DetailsUntil = GetWorld()->GetTimeSeconds() + LandmarkReadTime;
        return;
    }
    RecoverAtStop();
}

void ARanwarCharacter::RecoverAtStop()
{
    if (!TeleportTo(StartTransform.GetLocation(), StartTransform.Rotator())
        && !TeleportTo(SafeGroundTransform.GetLocation(), SafeGroundTransform.Rotator()))
    {
        GetWorldTimerManager().SetTimer(RecoveryTimer, this, &ARanwarCharacter::RecoverAtStop, 1.0f, false);
        return;
    }
    GetCharacterMovement()->StopMovementImmediately();
    GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    Health = 100.0f;
    InteractionDetails = NSLOCTEXT("Ranwar", "RecoverAtStop", "Recovered at St Peter's BEST stop.");
    DetailsUntil = GetWorld()->GetTimeSeconds() + LandmarkReadTime;
}

USkeletalMeshComponent* ARanwarCharacter::GetAvatarBody() const
{
    return IsValid(MetaHumanBody) ? MetaHumanBody.Get() : GetMesh();
}

FQuat ARanwarCharacter::GetAvatarFacing() const
{
    return IsValid(MetaHumanBody) ? MetaHumanFacing : GetMesh()->GetRelativeRotation().Quaternion();
}

bool ARanwarCharacter::LoadMetaHumanAppearance()
{
    return TryLoadMetaHumanAppearance(MetaHumanFolder) || TryLoadMetaHumanAppearance(PreviousMetaHumanFolder);
}

bool ARanwarCharacter::TryLoadMetaHumanAppearance(const TCHAR* Folder)
{
    const FString Package = FString(Folder) + TEXT("BP_Omkar");
    if (!FPackageName::DoesPackageExist(Package, nullptr, false))
    {
        return false;
    }

    UClass* VisualClass = LoadClass<AActor>(nullptr, *(Package + TEXT(".BP_Omkar_C")));
    UAnimSequence* Idle = LoadMetaHumanClip(Folder, TEXT("OmkarIdle_MH"));
    UAnimSequence* Walk = LoadMetaHumanClip(Folder, TEXT("OmkarWalk_MH"));
    UAnimSequence* Run = LoadMetaHumanClip(Folder, TEXT("OmkarRun_MH"));
    if (!VisualClass || !Idle || !Walk || !Run)
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: the Omkar assembly and all three baked locomotion clips are required."));
        return false;
    }

    FActorSpawnParameters Spawn;
    Spawn.Owner = this;
    Spawn.Instigator = this;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AActor* Visual = GetWorld()->SpawnActor<AActor>(VisualClass, GetActorTransform(), Spawn);
    if (!Visual)
    {
        return false;
    }
    Visual->SetActorEnableCollision(false);

    USkeletalMeshComponent* Body = nullptr;
    USkeletalMeshComponent* Face = nullptr;
    TInlineComponentArray<USkeletalMeshComponent*> Meshes(Visual);
    for (USkeletalMeshComponent* Component : Meshes)
    {
        if (Component->GetFName() == TEXT("Body"))
        {
            Body = Component;
        }
        else if (Component->GetFName() == TEXT("Face"))
        {
            Face = Component;
        }
    }

    const USkeletalMesh* SkeletonMesh = Body ? Body->GetSkeletalMeshAsset() : nullptr;
    const USkeleton* Skeleton = SkeletonMesh ? SkeletonMesh->GetSkeleton() : nullptr;
    if (!Visual->GetRootComponent() || !Skeleton || !Face || !Face->GetSkeletalMeshAsset()
        || Idle->GetSkeleton() != Skeleton || Walk->GetSkeleton() != Skeleton || Run->GetSkeleton() != Skeleton)
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: Omkar's assembled Body, Face or locomotion skeleton did not validate."));
        Visual->Destroy();
        return false;
    }

    const FReferenceSkeleton& Reference = SkeletonMesh->GetRefSkeleton();
    const int32 Foot = Reference.FindBoneIndex(TEXT("foot_l"));
    const int32 Toes = Reference.FindBoneIndex(TEXT("ball_l"));
    if (Foot == INDEX_NONE || Toes == INDEX_NONE || Reference.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE)
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: Omkar's MetaHuman body is missing its floor and seat anchors."));
        Visual->Destroy();
        return false;
    }
    const FVector Forward = FAnimationRuntime::GetComponentSpaceTransformRefPose(Reference, Toes).GetLocation()
        - FAnimationRuntime::GetComponentSpaceTransformRefPose(Reference, Foot).GetLocation();
    const FBox Bounds = SkeletonMesh->GetBounds().GetBox();
    const FTransform RelativeBody = Body->GetComponentTransform().GetRelativeTransform(Visual->GetActorTransform());
    if (Forward.SizeSquared2D() < 1.0 || !Bounds.IsValid || RelativeBody.ContainsNaN()
        || !RelativeBody.GetScale3D().Equals(FVector::OneVector, 0.01))
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: Omkar's MetaHuman body transform cannot be registered to the capsule."));
        Visual->Destroy();
        return false;
    }
    const FQuat Facing = FRotator(0.0, -Forward.Rotation().Yaw, 0.0).Quaternion();
    const FTransform OriginalStandingBody(Facing,
        FVector(0.0, 0.0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - Bounds.Min.Z));
#if WITH_DEV_AUTOMATION_TESTS
    const bool bUseOriginalAppearance = FParse::Param(FCommandLine::Get(), TEXT("RanwarOmkarAppearanceOriginal"));
#else
    constexpr bool bUseOriginalAppearance = false;
#endif
    const bool bRefineAppearance = FCString::Strcmp(Folder, MetaHumanFolder) == 0 && !bUseOriginalAppearance;
    const bool bCanScaleHeight = RelativeBody.GetRotation().GetUpVector().Equals(FVector::UpVector, 0.001);
    const double StandingHeightScale = bRefineAppearance && bCanScaleHeight ? OmkarStandingHeightScale : 1.0;
    const FTransform NormalizedBody(Facing,
        FVector(0.0, 0.0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - Bounds.Min.Z * StandingHeightScale),
        FVector(1.0, 1.0, StandingHeightScale));
    const FTransform OnFoot = RelativeBody.Inverse() * NormalizedBody;
    if (!Visual->AttachToComponent(GetCapsuleComponent(), FAttachmentTransformRules::KeepRelativeTransform))
    {
        Visual->Destroy();
        return false;
    }
    Visual->SetActorRelativeTransform(OnFoot);
    if (bRefineAppearance)
    {
        const bool bToneApplied = ApplyOmkarSkinTone(*Body, *Face);
        const FTransform FaceRelativeToBody = Face->GetComponentTransform().GetRelativeTransform(Body->GetComponentTransform());
        const FBox StandingBounds = Bounds + Face->GetSkeletalMeshAsset()->GetBounds().GetBox().TransformBy(FaceRelativeToBody);
        const double OriginalHeight = StandingBounds.GetSize().Z;
        const int32 Pelvis = Reference.FindBoneIndex(TEXT("pelvis"));
        const FVector Hips = FAnimationRuntime::GetComponentSpaceTransformRefPose(Reference, Pelvis).GetLocation();
        UE_LOG(LogTemp, Display,
            TEXT("Ranwar: Omkar appearance Skin=%s Height=%.2f->%.2f cm PelvisShift=%.2f cm FootPlane=%.2f->%.2f cm."),
            bToneApplied ? TEXT("applied") : TEXT("unavailable"), OriginalHeight, OriginalHeight * StandingHeightScale,
            NormalizedBody.TransformPosition(Hips).Z - OriginalStandingBody.TransformPosition(Hips).Z,
            OriginalStandingBody.TransformPosition(FVector(0.0, 0.0, Bounds.Min.Z)).Z,
            NormalizedBody.TransformPosition(FVector(0.0, 0.0, Bounds.Min.Z)).Z);
    }
    TInlineComponentArray<UGroomComponent*> Grooms(Visual);
    for (UGroomComponent* Groom : Grooms)
    {
        Groom->SimulationSettings.bOverrideSettings = true;
        Groom->SimulationSettings.SolverSettings.bEnableSimulation = false;
        Groom->SetUseCards(true);
        Groom->UpdateHairSimulation();
    }

    MetaHumanVisual = Visual;
    MetaHumanBody = Body;
    BodyRelativeToVisual = RelativeBody;
    MetaHumanOnFootTransform = OnFoot;
    MetaHumanFacing = Facing;
    IdleLoop = Idle;
    WalkLoop = Walk;
    RunLoop = Run;
    bNativeLocomotion = true;
    // Average supported-foot speed measured on each assembled body, in cm/s.
    NativeStanceSpeeds = FCString::Strcmp(Folder, MetaHumanFolder) == 0
        ? FVector2D(214.24, 539.71) : FVector2D(224.8, 569.1);
    Body->AddTickPrerequisiteActor(this);
    ResetLocomotion();
    UE_LOG(LogTemp, Display, TEXT("Ranwar: using the assembled MetaHuman Omkar visual. %s"), *Package);
    return true;
}

bool ARanwarCharacter::AttachMetaHumanRider(USceneComponent& VehicleParent, USkinnedMeshComponent& DriverPose)
{
    const TArray<FTransform>& SeatedPose = DriverPose.GetComponentSpaceTransforms();
    if (!IsValid(MetaHumanVisual) || !IsValid(MetaHumanBody) || bMetaHumanSeated
        || DriverPose.GetSkinnedAsset() != MetaHumanBody->GetSkinnedAsset()
        || SeatedPose.IsEmpty() || SeatedPose.Num() != MetaHumanBody->GetNumBones()
        || !MetaHumanVisual->AttachToComponent(&VehicleParent, FAttachmentTransformRules::KeepRelativeTransform))
    {
        return false;
    }
    bMetaHumanSeated = true;
    bMetaHumanBodyTickEnabledOnFoot = MetaHumanBody->IsComponentTickEnabled();
    MetaHumanVisual->SetActorRelativeTransform(BodyRelativeToVisual.Inverse() * DriverPose.GetRelativeTransform());
    // Keep the skeletal Body as the pose source for the face and clothes while seated.
    MetaHumanBody->SetComponentTickEnabled(false);
    MetaHumanBody->HandleExistingParallelEvaluationTask(true, true);
    MetaHumanBody->SetAnimationMode(EAnimationMode::AnimationCustomMode);
    MetaHumanBody->SetComponentSpaceTransformsDoubleBuffering(false);
    RefreshMetaHumanRiderPose(DriverPose);
    MetaHumanVisual->SetActorHiddenInGame(false);
    return true;
}

void ARanwarCharacter::RefreshMetaHumanRiderPose(const USkinnedMeshComponent& DriverPose)
{
    const TArray<FTransform>& SeatedPose = DriverPose.GetComponentSpaceTransforms();
    if (!bMetaHumanSeated || !IsValid(MetaHumanBody) || DriverPose.GetSkinnedAsset() != MetaHumanBody->GetSkinnedAsset()
        || SeatedPose.IsEmpty() || SeatedPose.Num() != MetaHumanBody->GetNumBones())
    {
        return;
    }
    const FTransform VisualRelative = BodyRelativeToVisual.Inverse() * DriverPose.GetRelativeTransform();
    if (IsValid(MetaHumanVisual) && MetaHumanVisual->GetRootComponent()
        && !MetaHumanVisual->GetRootComponent()->GetRelativeTransform().Equals(VisualRelative, 0.0001))
    {
        MetaHumanVisual->SetActorRelativeTransform(VisualRelative);
    }
    MetaHumanBody->GetEditableComponentSpaceTransforms() = SeatedPose;
    MetaHumanBody->FinalizeBoneTransform();
    MetaHumanBody->UpdateChildTransforms();
    MetaHumanBody->UpdateBounds();
    MetaHumanBody->MarkRenderTransformDirty();
    MetaHumanBody->MarkRenderDynamicDataDirty();
    MetaHumanBody->RefreshFollowerComponents();
}

void ARanwarCharacter::RestoreMetaHumanVisual()
{
    if (IsValid(MetaHumanVisual) && IsValid(MetaHumanBody))
    {
        if (MetaHumanVisual->AttachToComponent(GetCapsuleComponent(), FAttachmentTransformRules::KeepRelativeTransform))
        {
            MetaHumanVisual->SetActorRelativeTransform(MetaHumanOnFootTransform);
        }
        else
        {
            UE_LOG(LogTemp, Warning, TEXT("Ranwar: could not return Omkar's MetaHuman to the walking capsule."));
        }
        MetaHumanVisual->SetActorHiddenInGame(false);
        if (bMetaHumanSeated)
        {
            bMetaHumanSeated = false;
            MetaHumanBody->SetComponentSpaceTransformsDoubleBuffering(true);
            MetaHumanBody->SetComponentTickEnabled(bMetaHumanBodyTickEnabledOnFoot);
            ResetLocomotion();
        }
    }
}

void ARanwarCharacter::LoadOmkarAppearance()
{
    if (LoadMetaHumanAppearance())
    {
        return;
    }
    USkeletalMesh* Rig = LoadOmkarAsset<USkeletalMesh>(TEXT("Omkar"));
    if (!Rig)
    {
        return;
    }
    IdleLoop = LoadOmkarAsset<UAnimSequence>(TEXT("OmkarIdle"));
    WalkLoop = LoadOmkarAsset<UAnimSequence>(TEXT("OmkarWalk"));
    RunLoop = LoadOmkarAsset<UAnimSequence>(TEXT("OmkarRun"));
    if (!IdleLoop || !WalkLoop || !RunLoop || IdleLoop->GetSkeleton() != Rig->GetSkeleton()
        || WalkLoop->GetSkeleton() != Rig->GetSkeleton() || RunLoop->GetSkeleton() != Rig->GetSkeleton())
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: Omkar needs idle, walk, and run on the imported skeleton."));
        return;
    }

    const FBox Bounds = Rig->GetBounds().GetBox();
    const double Height = Bounds.GetSize().Z;
    const FReferenceSkeleton& Skeleton = Rig->GetRefSkeleton();
    const int32 AnkleIndex = Skeleton.FindBoneIndex(TEXT("LeftFoot"));
    const int32 ToesIndex = Skeleton.FindBoneIndex(TEXT("LeftToes"));
    if (Height < 145.0 || Height > 190.0 || AnkleIndex == INDEX_NONE || ToesIndex == INDEX_NONE)
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: Omkar import did not retain the expected scale and foot bones."));
        return;
    }

    // The reference ankle-to-toe vector defines the model's forward axis after import.
    const FVector Forward = FAnimationRuntime::GetComponentSpaceTransformRefPose(Skeleton, ToesIndex).GetLocation()
        - FAnimationRuntime::GetComponentSpaceTransformRefPose(Skeleton, AnkleIndex).GetLocation();
    if (Forward.SizeSquared2D() < 1.0)
    {
        UE_LOG(LogTemp, Warning, TEXT("Ranwar: Omkar import does not have a horizontal foot direction."));
        return;
    }

    GetMesh()->SetSkeletalMeshAsset(Rig);
    GetMesh()->SetRelativeRotation(FRotator(0.0, -Forward.Rotation().Yaw, 0.0));
    GetMesh()->SetRelativeLocation(FVector(0.0, 0.0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - Bounds.Min.Z));
    ResetLocomotion();
}

void ARanwarCharacter::ResetLocomotion()
{
    USkeletalMeshComponent* Avatar = GetAvatarBody();
    Avatar->SetAnimInstanceClass(URanwarStrideAnimation::StaticClass());
    ActiveLoop = IdleLoop;
    LocomotionPosition = 0.0;
    FootGroundLift = FVector2D::ZeroVector;
    PreviousLocomotionLocation = GetActorLocation();
    LastRunStepPosition = -1.0;
    DistanceSinceStep = 0.0;
    bFootContactsInitialized = false;
    if (URanwarStrideAnimation* Stride = Cast<URanwarStrideAnimation>(Avatar->GetAnimInstance()))
    {
        Stride->Present(IdleLoop, 0.0, 0.0f);
        // Evaluate the first frame before the startup or pause overlay can freeze the world.
        Avatar->TickAnimation(0.0f, false);
        Avatar->RefreshBoneTransforms();
    }
}

double ARanwarCharacter::UpdateLocomotion(float DeltaSeconds)
{
    const FVector Location = GetActorLocation();
    double Traveled = FVector::Dist2D(Location, PreviousLocomotionLocation);
    PreviousLocomotionLocation = Location;
    if (Traveled > FMath::Max(75.0, 1.5 * RunSpeed * DeltaSeconds))
    {
        Traveled = 0.0;
    }
    URanwarStrideAnimation* Stride = Cast<URanwarStrideAnimation>(GetAvatarBody()->GetAnimInstance());
    if (!Stride)
    {
        return Traveled;
    }

    const double Speed = GetVelocity().Size2D();
    const bool bFalling = GetCharacterMovement()->IsFalling();
    UAnimSequence* Next = IdleLoop.Get();
    double Advance = DeltaSeconds;
    if (bFalling)
    {
        Next = ActiveLoop.Get();
        Advance = 0.0;
    }
    else if (Speed >= (ActiveLoop == RunLoop ? 176.0 : 194.0))
    {
        Next = RunLoop.Get();
    }
    else if (Speed > (ActiveLoop == WalkLoop ? 8.0 : 15.0))
    {
        Next = WalkLoop.Get();
    }
    FRanwarFootMotion FootMotion;
    if (Next != IdleLoop)
    {
        const bool bRunning = Next == RunLoop;
        if (bNativeLocomotion)
        {
            FootMotion.Forward = MetaHumanFacing.UnrotateVector(FVector::ForwardVector).GetSafeNormal2D();
            FootMotion.StrideScale = bRunning ? NativeRunStrideScale : NativeWalkStrideScale;
            FootMotion.StrideScale *= FMath::GetMappedRangeValueClamped(FVector2D(13.0, 100.0),
                FVector2D(0.60, 1.0), Speed);
        }
        const double NativeSpeed = bRunning ? NativeStanceSpeeds.Y : NativeStanceSpeeds.X;
        const double LegacySpeed = bRunning ? RunClipSpeed : WalkClipSpeed;
        if (!bFalling)
        {
            Advance = Traveled / (bNativeLocomotion ? NativeSpeed * FootMotion.StrideScale : LegacySpeed);
        }
    }
    const auto* Movement = GetCharacterMovement();
    if (bNativeLocomotion && Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor())
    {
        static const FName FootBones[] = {TEXT("ball_l"), TEXT("ball_r")};
        const USkeletalMeshComponent* Avatar = GetAvatarBody();
        const double AvatarHeightScale = Avatar->GetComponentTransform().GetScale3D().Z;
        const double FloorHeight = Movement->CurrentFloor.HitResult.ImpactPoint.Z;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(RanwarFootGround), false, this);
        Params.AddIgnoredActor(MetaHumanVisual.Get());
        for (int32 Side = 0; Side < UE_ARRAY_COUNT(FootBones); ++Side)
        {
            const FVector Foot = Avatar->GetBoneLocation(FootBones[Side]);
            const double SwingHeight = Avatar->GetBoneLocation(FootBones[Side], EBoneSpaces::ComponentSpace).Z - FootGroundLift[Side];
            const double Contact = 1.0 - FMath::SmoothStep(3.0, 12.0, SwingHeight);
            constexpr double FootTraceHeight = 22.0;
            const FVector GroundProbe(Foot.X, Foot.Y, FloorHeight);
            FHitResult Hit;
            const bool bGroundAhead = Contact > 0.0 && GetWorld()->LineTraceSingleByObjectType(Hit,
                GroundProbe + FVector::UpVector * FootTraceHeight, GroundProbe - FVector::UpVector * FootTraceHeight,
                FCollisionObjectQueryParams(ECC_WorldStatic), Params);
            const double Lift = bGroundAhead && Hit.ImpactNormal.Z > 0.8
                ? FMath::Clamp(Hit.ImpactPoint.Z - FloorHeight, -8.0, 8.0) * Contact / AvatarHeightScale : 0.0;
            FootGroundLift[Side] = FMath::Lerp(FootGroundLift[Side], Lift, 1.0 - FMath::Exp(-12.0 * DeltaSeconds));
        }
        FootMotion.Lift = FootGroundLift;
    }
    else
    {
        FootGroundLift = FVector2D::ZeroVector;
    }
    if (ActiveLoop != Next)
    {
        const double Cycles = bNativeLocomotion ? 4.0 : 1.0;
        if (ActiveLoop != IdleLoop && Next != IdleLoop)
        {
            const double PreviousCycle = ActiveLoop->GetPlayLength() / Cycles;
            LocomotionPosition = FMath::Fmod(LocomotionPosition, PreviousCycle) / PreviousCycle
                * (Next->GetPlayLength() / Cycles);
        }
        else
        {
            LocomotionPosition = 0.0;
        }
        ActiveLoop = Next;
        LastRunStepPosition = -1.0;
        bFootContactsInitialized = false;
    }
    LocomotionPosition = FMath::Fmod(LocomotionPosition + Advance, static_cast<double>(Next->GetPlayLength()));
    Stride->Present(Next, LocomotionPosition, DeltaSeconds, false, FootMotion);
    return bFalling ? 0.0 : Traveled;
}

void ARanwarCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (IsValid(MetaHumanVisual))
    {
        MetaHumanVisual->Destroy();
    }
    GetWorldTimerManager().ClearTimer(LandmarkScanTimer);
    GetWorldTimerManager().ClearTimer(RecoveryTimer);
    Super::EndPlay(EndPlayReason);
}

void ARanwarCharacter::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis(TEXT("MoveForward"), this, &ARanwarCharacter::MoveForward);
    Input->BindAxis(TEXT("MoveRight"), this, &ARanwarCharacter::MoveRight);
    Input->BindAxis(TEXT("Turn"), this, &ARanwarCharacter::AddControllerYawInput);
    Input->BindAxis(TEXT("LookUp"), this, &ARanwarCharacter::AddControllerPitchInput);
    Input->BindAxis(TEXT("TurnWithStick"), this, &ARanwarCharacter::TurnWithStick);
    Input->BindAxis(TEXT("LookUpWithStick"), this, &ARanwarCharacter::LookUpWithStick);
    Input->BindAction(TEXT("Jump"), IE_Pressed, this, &ARanwarCharacter::Jump);
    Input->BindAction(TEXT("Jump"), IE_Released, this, &ARanwarCharacter::StopJumping);
    Input->BindAction(TEXT("Run"), IE_Pressed, this, &ARanwarCharacter::StartRunning);
    Input->BindAction(TEXT("Run"), IE_Released, this, &ARanwarCharacter::StopRunning);
    Input->BindAction(TEXT("Interact"), IE_Pressed, this, &ARanwarCharacter::Interact);
    Input->BindAction(TEXT("CycleParkedVehicle"), IE_Pressed, this, &ARanwarCharacter::CycleParkedVehicle);
    Input->BindAction(TEXT("CargoTransfer"), IE_Pressed, this, &ARanwarCharacter::TransferCargo);
}

void ARanwarCharacter::UnPossessed()
{
    StopRunning();
    NearbyLandmark.Reset();
    NearbyVehicle.Reset();
    NearbyK7Door.Reset();
    NearbyVestibuleDoor.Reset();
    Super::UnPossessed();
}

void ARanwarCharacter::MoveForward(float Value)
{
    const FRotator Heading(0.0, GetControlRotation().Yaw, 0.0);
    AddMovementInput(Heading.Vector(), Value);
}

void ARanwarCharacter::MoveRight(float Value)
{
    const FRotator Heading(0.0, GetControlRotation().Yaw + 90.0, 0.0);
    AddMovementInput(Heading.Vector(), Value);
}

void ARanwarCharacter::TurnWithStick(float Value)
{
    AddControllerYawInput(Value * StickLookDegreesPerSecond * GetWorld()->GetDeltaSeconds());
}

void ARanwarCharacter::LookUpWithStick(float Value)
{
    AddControllerPitchInput(Value * StickLookDegreesPerSecond * GetWorld()->GetDeltaSeconds());
}

void ARanwarCharacter::StartRunning()
{
    GetCharacterMovement()->MaxWalkSpeed = RunSpeed;
}

void ARanwarCharacter::StopRunning()
{
    GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
}

void ARanwarCharacter::UpdateLandmarkFocus()
{
    NearbyLandmark.Reset();
    NearbyVehicle.Reset();
    NearbyK7Door.Reset();
    NearbyVestibuleDoor.Reset();
    if (!IsLocallyControlled())
    {
        return;
    }

    UWorld* World = GetWorld();
    double ClosestVehicleSquared = TNumericLimits<double>::Max();
    double ClosestDoorSquared = TNumericLimits<double>::Max();
    for (TActorIterator<ARanwarVehicle> Vehicle(World); Vehicle; ++Vehicle)
    {
        const double DistanceSquared = FVector::DistSquared(GetActorLocation(), Vehicle->GetActorLocation());
        if (DistanceSquared < ClosestVehicleSquared && (Vehicle->CanEnter(this) || Vehicle->CanUseCargoRear(*this)))
        {
            NearbyVehicle = *Vehicle;
            ClosestVehicleSquared = DistanceSquared;
        }
        const int32 Door = Vehicle->FindK7Door(*this);
        if (Door != INDEX_NONE)
        {
            const double DoorSquared = FVector::DistSquared2D(GetActorLocation(), Vehicle->GetK7DoorWorldPoint(Door));
            if (DoorSquared < ClosestDoorSquared)
            {
                NearbyK7Door = *Vehicle;
                ClosestDoorSquared = DoorSquared;
            }
        }
    }
    double ClosestVestibuleSquared = TNumericLimits<double>::Max();
    for (TActorIterator<ARanwarVestibuleDoor> Door(World); Door; ++Door)
    {
        const double DistanceSquared = FVector::DistSquared2D(GetActorLocation(), Door->GetInteractionPoint());
        if (DistanceSquared < ClosestVestibuleSquared && Door->CanInteractWith(*this))
        {
            NearbyVestibuleDoor = *Door;
            ClosestVestibuleSquared = DistanceSquared;
        }
    }
    const FVector Eyes = GetPawnViewLocation();
    double ClosestDistanceSquared = FMath::Square(static_cast<double>(LandmarkRange));
    for (TActorIterator<ARanwarLandmark> Landmark(World); Landmark; ++Landmark)
    {
        const FVector SignLocation = Landmark->GetActorLocation() + FVector(0.0, 0.0, 110.0);
        const double DistanceSquared = FVector::DistSquared(Eyes, SignLocation);
        if (DistanceSquared > ClosestDistanceSquared)
        {
            continue;
        }

        FCollisionQueryParams Params(SCENE_QUERY_STAT(RanwarLandmarkVisibility), false, this);
        Params.AddIgnoredActor(*Landmark);
        if (!World->LineTraceTestByChannel(Eyes, SignLocation, ECC_Visibility, Params))
        {
            NearbyLandmark = *Landmark;
            ClosestDistanceSquared = DistanceSquared;
        }
    }
}

void ARanwarCharacter::Interact()
{
    if (Health <= 0.0f)
    {
        return;
    }
    UpdateLandmarkFocus();
    if (ARanwarVehicle* Vehicle = NearbyK7Door.Get(); Vehicle && Vehicle->TryToggleK7Door(*this))
    {
        return;
    }
    ARanwarRoute* Route = FindRoute(GetWorld());
    ARanwarBus* DoubleDecker = FindDoubleDecker(GetWorld());
    if (DoubleDecker && DoubleDecker->IsPassenger(*this) && DoubleDecker->Interact(*this))
    {
        return;
    }
    if (Route && Route->Interact(*this))
    {
        return;
    }
    if (DoubleDecker && DoubleDecker->Interact(*this))
    {
        return;
    }
    if (ARanwarVestibuleDoor* Door = NearbyVestibuleDoor.Get(); Door && Door->TryToggle(*this))
    {
        return;
    }
    if (ARanwarVehicle* Vehicle = NearbyVehicle.Get())
    {
        if (Vehicle->CanUseCargoRear(*this))
        {
            if (!Vehicle->TryToggleCargoTailgate(*this))
            {
                InteractionDetails = NSLOCTEXT("Ranwar", "CargoTailgateClearance", "Keep the space behind the tailgate clear");
                DetailsUntil = GetWorld()->GetTimeSeconds() + 2.0;
            }
            return;
        }
        if (Vehicle->TryEnter(this))
        {
            if (Route)
            {
                Route->OnVehicleEntry(*Vehicle);
            }
            return;
        }
    }
    if (const ARanwarLandmark* Landmark = NearbyLandmark.Get())
    {
        InteractionDetails = Landmark->GetDetails();
        DetailsUntil = GetWorld()->GetTimeSeconds() + LandmarkReadTime;
    }
}

void ARanwarCharacter::TransferCargo()
{
    if (Health > 0.0f)
    {
        UpdateLandmarkFocus();
        if (ARanwarVehicle* Vehicle = NearbyVehicle.Get())
        {
            Vehicle->TryTransferCargo(*this);
        }
    }
}

void ARanwarCharacter::CycleParkedVehicle()
{
    ARanwarVehicle* Vehicle = NearbyVehicle.Get();
    ARanwarRoute* Route = FindRoute(GetWorld());
    if (Health > 0.0f && Vehicle && Route && Route->CycleParkedVehicle(*this, *Vehicle))
    {
        UpdateLandmarkFocus();
    }
}

FText ARanwarCharacter::GetInteractionPrompt() const
{
    if (Health <= 0.0f)
    {
        return FText::GetEmpty();
    }
    if (const ARanwarVehicle* Vehicle = NearbyK7Door.Get())
    {
        const FText Prompt = Vehicle->GetK7DoorPrompt(*this);
        if (!Prompt.IsEmpty())
        {
            return Prompt;
        }
    }
    const ARanwarBus* DoubleDecker = FindDoubleDecker(GetWorld());
    if (DoubleDecker && DoubleDecker->IsPassenger(*this))
    {
        return DoubleDecker->GetPrompt(*this);
    }
    if (const ARanwarRoute* Route = FindRoute(GetWorld()))
    {
        FText Prompt = Route->GetPrompt(*this);
        if (!Prompt.IsEmpty())
        {
            return Prompt;
        }
    }
    if (DoubleDecker)
    {
        const FText Prompt = DoubleDecker->GetPrompt(*this);
        if (!Prompt.IsEmpty())
        {
            return Prompt;
        }
    }
    if (const ARanwarVestibuleDoor* Door = NearbyVestibuleDoor.Get(); Door && Door->CanInteractWith(*this))
    {
        return Door->GetPrompt();
    }
    if (const ARanwarVehicle* Vehicle = NearbyVehicle.Get())
    {
        if (Vehicle->CanUseCargoRear(*this))
        {
            return Vehicle->GetCargoRearPrompt();
        }
        const ARanwarRoute* Route = FindRoute(GetWorld());
        if (Route && Route->CanCycleParkedVehicle(*Vehicle))
        {
            return FText::Format(NSLOCTEXT("Ranwar", "FleetVehiclePrompt",
                "Drive {0} (E / B)   Change parked model (Y / D-pad Right)"), Vehicle->GetVehicleName());
        }
        return FText::Format(NSLOCTEXT("Ranwar", "VehiclePrompt", "Drive {0} (E / B)"), Vehicle->GetVehicleName());
    }
    if (const ARanwarLandmark* Landmark = NearbyLandmark.Get())
    {
        return FText::Format(
            NSLOCTEXT("Ranwar", "InteractPrompt", "Interact (E / B): {0}"),
            Landmark->GetDisplayName()
        );
    }
    return FText::GetEmpty();
}

FText ARanwarCharacter::GetInteractionDetails() const
{
    return GetWorld()->GetTimeSeconds() < DetailsUntil ? InteractionDetails : FText::GetEmpty();
}

void ARanwarHUD::DrawHUD()
{
    Super::DrawHUD();
    const APawn* Pawn = PlayerOwner ? PlayerOwner->GetPawn() : nullptr;
    const ARanwarPlayerController* Controller = Cast<ARanwarPlayerController>(PlayerOwner);
    if (!Canvas || !Pawn || !Controller || Controller->IsMenuOpen())
    {
        return;
    }

    const ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Pawn);
    const ARanwarVehicle* Vehicle = Cast<ARanwarVehicle>(Pawn);
    const ARanwarRoute* Route = FindRoute(GetWorld());
    const ARanwarTraffic* Traffic = Controller->GetMapTraffic();
    const bool bLiveMap = Traffic && Controller->IsLiveMapEnabled();
    const float Scale = FMath::Clamp(Canvas->ClipY / 720.0f, 0.85f, 1.5f);
    const float Margin = 19.0f * Scale;
    const FLinearColor Panel(0.018f, 0.035f, 0.062f, 0.90f);
    const FLinearColor Ink(0.95f, 0.94f, 0.90f);
    const FLinearColor Muted(0.70f, 0.76f, 0.84f);
    const FLinearColor Gold(0.98f, 0.78f, 0.43f);
    const FLinearColor Coral(1.0f, 0.53f, 0.39f);
    const FLinearColor Green(0.30f, 0.82f, 0.64f);
    const float Padding = 12.0f * Scale;
    const float DockWidth = FMath::Min(202.0f * Scale, Canvas->ClipX * 0.30f);
    const auto Label = [&](const FString& Text, const FLinearColor& Color, float X, float Y, float Size = 1.0f)
    {
        DrawText(Text, Color, X, Y, nullptr, Scale * Size, false);
    };
    const auto FitLabel = [&](const FString& Text, const FLinearColor& Color, float X, float Y, float Width, float Size)
    {
        float LineWidth = 0.0f;
        float LineHeight = 0.0f;
        GetTextSize(Text, LineWidth, LineHeight, nullptr, Scale * Size);
        Label(Text, Color, X, Y, Size * FMath::Min(1.0f, Width / FMath::Max(1.0f, LineWidth)));
    };
    const auto Wrap = [&](const FString& Text, float MaxWidth, float FontScale)
    {
        TArray<FString> Words;
        Text.ParseIntoArrayWS(Words);
        TArray<FString> Lines;
        FString Line;
        for (const FString& Word : Words)
        {
            const FString Combined = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word;
            float Width = 0.0f;
            float Height = 0.0f;
            GetTextSize(Combined, Width, Height, nullptr, Scale * FontScale);
            if (!Line.IsEmpty() && Width > MaxWidth)
            {
                Lines.Add(MoveTemp(Line));
                Line = Word;
            }
            else
            {
                Line = Combined;
            }
        }
        if (!Line.IsEmpty())
        {
            Lines.Add(MoveTemp(Line));
        }
        return Lines;
    };
    const auto DrawCenteredCard = [&](const FText& Text, const FText& Heading, float Bottom, float MaximumWidth, float FontScale)
    {
        const float MaxTextWidth = FMath::Max(54.0f, MaximumWidth - Padding * 2.0f);
        const TArray<FString> Lines = Wrap(Text.ToString(), MaxTextWidth, FontScale);
        float BoxWidth = 0.0f;
        float TextHeight = 0.0f;
        for (const FString& Line : Lines)
        {
            float Width = 0.0f;
            float Height = 0.0f;
            GetTextSize(Line, Width, Height, nullptr, Scale * FontScale);
            BoxWidth = FMath::Max(BoxWidth, Width);
            TextHeight = FMath::Max(TextHeight, Height);
        }
        const FString Name = Heading.ToString();
        float HeadingWidth = 0.0f;
        float HeadingHeight = 0.0f;
        GetTextSize(Name, HeadingWidth, HeadingHeight, nullptr, Scale);
        BoxWidth = FMath::Min(MaxTextWidth, FMath::Max(BoxWidth, HeadingWidth)) + Padding * 2.0f;
        const float HeadingSpace = Name.IsEmpty() ? 0.0f : HeadingHeight + 4.0f * Scale;
        const float LineStep = TextHeight + 4.0f * Scale;
        const float BoxHeight = LineStep * Lines.Num() + HeadingSpace + Padding * 2.0f - 4.0f * Scale;
        const float Left = (Canvas->ClipX - BoxWidth) * 0.5f;
        const float Top = Bottom - BoxHeight;
        const float TextLeft = Left + Padding;
        DrawRect(Panel, Left, Top, BoxWidth, BoxHeight);
        if (!Name.IsEmpty())
        {
            FitLabel(Name, Gold, TextLeft, Top + Padding, MaxTextWidth, 1.0f);
        }
        for (int32 Index = 0; Index < Lines.Num(); ++Index)
        {
            FitLabel(Lines[Index], Ink, TextLeft, Top + Padding + HeadingSpace + Index * LineStep, MaxTextWidth, FontScale);
        }
        return Top;
    };

    TOptional<FVector> Waypoint;
    if (Route)
    {
        FVector Destination;
        if (Route->GetWaypoint(Destination))
        {
            Waypoint = Destination;
        }
        const float CardWidth = FMath::Min(356.0f * Scale, Canvas->ClipX * 0.50f);
        const TArray<FString> Objective = Wrap(Route->GetObjective(Pawn->GetActorLocation()).ToString(),
            CardWidth - Padding * 2.0f - 3.0f * Scale, 1.17f);
        const float CardHeight = (37.0f + Objective.Num() * 18.0f) * Scale;
        DrawRect(Panel, Margin, Margin, CardWidth, CardHeight);
        DrawRect(Gold, Margin, Margin, 3.0f * Scale, CardHeight);
        const float ObjectiveX = Margin + Padding + 3.0f * Scale;
        Label(TEXT("RANWAR / BANDRA WEST"), Gold, ObjectiveX, Margin + 11.0f * Scale);
        for (int32 Index = 0; Index < Objective.Num(); ++Index)
        {
            FitLabel(Objective[Index], Ink, ObjectiveX, Margin + (32.0f + 18.0f * Index) * Scale,
                CardWidth - Padding * 2.0f, 1.17f);
        }

        const float Right = Canvas->ClipX - DockWidth - Margin;
        DrawRect(Panel, Right, Margin, DockWidth, 90.0f * Scale);
        Label(FString::Printf(TEXT("INR %d"), Route->GetCash()), Ink, Right + Padding, Margin + 10.0f * Scale, 1.28f);
        const int32 Alert = Route->GetPoliceAlert();
        Label(Alert ? TEXT("Police alert") : TEXT("Police clear"), Alert ? Coral : Muted, Right + Padding, Margin + 34.0f * Scale);
        const ARanwarCharacter* HealthOwner = Vehicle ? Vehicle->GetDriver() : Walker;
        if (HealthOwner)
        {
            const float Vitality = FMath::Clamp(HealthOwner->GetHealth() / 100.0f, 0.0f, 1.0f);
            Label(FString::Printf(TEXT("Health   %d%%"), FMath::RoundToInt(Vitality * 100.0f)), Ink,
                Right + Padding, Margin + 53.0f * Scale);
            const float BarWidth = DockWidth - Padding * 2.0f;
            DrawRect(FLinearColor(0.16f, 0.21f, 0.28f), Right + Padding, Margin + 74.0f * Scale, BarWidth, 5.0f * Scale);
            DrawRect(Vitality <= 0.30f ? Coral : Green, Right + Padding, Margin + 74.0f * Scale,
                BarWidth * Vitality, 5.0f * Scale);
        }

        FVector2D Screen;
        const double DistanceSquared = Waypoint.IsSet()
            ? FVector::DistSquared2D(Pawn->GetActorLocation(), Waypoint.GetValue()) : 0.0;
        if (Route->UsesParcelGroundHint() && Waypoint.IsSet() && DistanceSquared > FMath::Square(210.0)
            && DistanceSquared < FMath::Square(2000.0))
        {
            const FVector Point = Waypoint.GetValue();
            FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarGroundHint), true, Pawn);
            FHitResult Ground;
            const FCollisionObjectQueryParams Surfaces(ECC_WorldStatic);
            FVector ViewLocation;
            FRotator ViewRotation;
            PlayerOwner->GetPlayerViewPoint(ViewLocation, ViewRotation);
            if (GetWorld()->LineTraceSingleByObjectType(Ground, Point + FVector(0.0, 0.0, 65.0),
                    Point - FVector(0.0, 0.0, 140.0), Surfaces, Query)
                && Ground.ImpactNormal.Z > 0.70
                && !GetWorld()->LineTraceTestByChannel(ViewLocation, Ground.ImpactPoint + FVector(0.0, 0.0, 9.0),
                    ECC_Visibility, Query))
            {
                const FVector Centre = Ground.ImpactPoint + Ground.ImpactNormal * 3.0;
                FLinearColor MarkColor = Gold;
                MarkColor.A = 0.54f;
                constexpr int32 DashCount = 8;
                constexpr double Step = UE_TWO_PI / DashCount;
                for (int32 Segment = 0; Segment < DashCount; ++Segment)
                {
                    const double Angle = Segment * Step;
                    const double EndAngle = Angle + Step * 0.60;
                    const FVector StartOffset(FMath::Cos(Angle) * 31.0, FMath::Sin(Angle) * 31.0, 0.0);
                    const FVector EndOffset(FMath::Cos(EndAngle) * 31.0, FMath::Sin(EndAngle) * 31.0, 0.0);
                    FVector2D StartScreen;
                    FVector2D EndScreen;
                    if (PlayerOwner->ProjectWorldLocationToScreen(Centre + FVector::VectorPlaneProject(StartOffset, Ground.ImpactNormal), StartScreen)
                        && PlayerOwner->ProjectWorldLocationToScreen(Centre + FVector::VectorPlaneProject(EndOffset, Ground.ImpactNormal), EndScreen)
                        && StartScreen.X > Margin && StartScreen.X < Canvas->ClipX - Margin
                        && StartScreen.Y > Margin + CardHeight && StartScreen.Y < Canvas->ClipY - Margin)
                    {
                        DrawLine(static_cast<float>(StartScreen.X), static_cast<float>(StartScreen.Y),
                            static_cast<float>(EndScreen.X), static_cast<float>(EndScreen.Y), MarkColor, 2.0f * Scale);
                    }
                }
            }
        }
        else if (!Route->UsesParcelGroundHint() && Waypoint.IsSet() && DistanceSquared > FMath::Square(160.0)
            && PlayerOwner->ProjectWorldLocationToScreen(Waypoint.GetValue() + FVector(0.0, 0.0, 150.0), Screen)
            && Screen.X > Margin && Screen.X < Canvas->ClipX - Margin
            && Screen.Y > Margin + FMath::Max(CardHeight, 95.0f * Scale) && Screen.Y < Canvas->ClipY * 0.76f)
        {
            const float X = static_cast<float>(Screen.X);
            const float Y = static_cast<float>(Screen.Y);
            const float Radius = 7.0f * Scale;
            DrawLine(X, Y - Radius, X + Radius, Y, Gold, 2.0f);
            DrawLine(X + Radius, Y, X, Y + Radius, Gold, 2.0f);
            DrawLine(X, Y + Radius, X - Radius, Y, Gold, 2.0f);
            DrawLine(X - Radius, Y, X, Y - Radius, Gold, 2.0f);
        }
    }

    const float DockLeft = Canvas->ClipX - DockWidth - Margin;
    const double MapRadius = FMath::Min(92.0 * Scale, static_cast<double>(DockWidth) * 0.47);
    const float MapHeight = static_cast<float>(MapRadius * 2.0 + 25.0 * Scale);
    float DockTop = Canvas->ClipY - Margin;
    if (bLiveMap)
    {
        DockTop -= MapHeight;
        const FVector2D MapCenter(DockLeft + DockWidth * 0.5f, DockTop + MapRadius + 24.0 * Scale);
        constexpr int32 RimSides = 48;
        constexpr double RimStep = UE_TWO_PI / RimSides;
        FVector2D Rim[RimSides];
        for (int32 Index = 0; Index < RimSides; ++Index)
        {
            const double Angle = Index * RimStep;
            Rim[Index] = MapCenter + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * MapRadius;
        }
        TArray<FCanvasUVTri> Background;
        Background.Reserve(RimSides);
        for (int32 Index = 0; Index < RimSides; ++Index)
        {
            FCanvasUVTri& Triangle = Background.AddDefaulted_GetRef();
            Triangle.V0_Pos = MapCenter;
            Triangle.V1_Pos = Rim[Index];
            Triangle.V2_Pos = Rim[(Index + 1) % RimSides];
            Triangle.V0_Color = Triangle.V1_Color = Triangle.V2_Color = Panel;
        }
        Canvas->K2_DrawTriangle(nullptr, MoveTemp(Background));
        for (int32 Index = 0; Index < RimSides; ++Index)
        {
            const FVector2D& Start = Rim[Index];
            const FVector2D& End = Rim[(Index + 1) % RimSides];
            DrawLine(static_cast<float>(Start.X), static_cast<float>(Start.Y),
                static_cast<float>(End.X), static_cast<float>(End.Y),
                FLinearColor(0.32f, 0.43f, 0.52f), Scale);
        }
        const float MapHintWidth = 56.0f * Scale;
        const float MapHintLeft = static_cast<float>(MapCenter.X - MapHintWidth * 0.5f);
        DrawRect(Panel, MapHintLeft, DockTop, MapHintWidth, 19.0f * Scale);
        FitLabel(TEXT("M  MAP"), Muted, MapHintLeft + 8.0f * Scale, DockTop + 2.0f * Scale, 42.0f * Scale, 0.86f);
        const TOptional<FVector> ActiveWaypoint = Route && Route->CanAbandonJob() ? Waypoint : TOptional<FVector>();
        constexpr float MapLabelScale = 0.93f;
        RanwarMap::DrawMinimap(*Traffic, MapCenter, MapRadius, Pawn->GetActorLocation(), Pawn->GetActorForwardVector(),
            ActiveWaypoint, [this, Scale](const FVector2D& Start, const FVector2D& End, const FLinearColor& Color, float Thickness)
            {
                DrawLine(static_cast<float>(Start.X), static_cast<float>(Start.Y),
                    static_cast<float>(End.X), static_cast<float>(End.Y), Color, Thickness * Scale);
            }, [&](const TCHAR* Text)
            {
                float Width = 0.0f;
                float Height = 0.0f;
                GetTextSize(FString(Text), Width, Height, nullptr, Scale * MapLabelScale);
                return FVector2D(Width, Height);
            }, [&](const TCHAR* Text, const FVector2D& Position, bool bLandmark)
            {
                const float X = static_cast<float>(Position.X);
                const float Y = static_cast<float>(Position.Y);
                Label(Text, FLinearColor::Black, X + Scale, Y + Scale, MapLabelScale);
                Label(Text, bLandmark ? FLinearColor(0.69f, 0.85f, 0.78f) : Ink, X, Y, MapLabelScale);
            });
        DockTop -= 7.0f * Scale;
    }

    FText Prompt;
    FText Notice = Route ? Route->GetNotice() : FText::GetEmpty();
    if (Vehicle)
    {
        const bool bHasMeter = Vehicle->HasFareMeter();
        const bool bHasDrivingInstruments = Vehicle->HasDrivingInstruments();
        const float InstrumentTop = bHasMeter ? 124.0f : 57.0f;
        const float VehiclePanelHeight = (InstrumentTop + (bHasDrivingInstruments ? 52.0f : 0.0f)) * Scale;
        DockTop -= VehiclePanelHeight;
        DrawRect(Panel, DockLeft, DockTop, DockWidth, VehiclePanelHeight);
        const double DisplaySpeed = bHasDrivingInstruments ? Vehicle->GetInstrumentSpeedKph() : Vehicle->GetSpeedKph();
        Label(FString::Printf(TEXT("%d km/h"), FMath::RoundToInt(DisplaySpeed)), Gold,
            DockLeft + Padding, DockTop + 8.0f * Scale, 1.43f);
        Label(FString::Printf(TEXT("Condition   %d%%"), FMath::RoundToInt(Vehicle->GetCondition())), Ink,
            DockLeft + Padding, DockTop + 34.0f * Scale);
        if (bHasMeter)
        {
            const FRanwarFareMeter& Meter = Vehicle->GetFareMeter();
            const bool bAvailable = Meter.GetState() == ERanwarFareMeterState::Available;
            const bool bHired = Meter.GetState() == ERanwarFareMeterState::Engaged;
            const TCHAR* Action = bAvailable ? TEXT("Start meter") : bHired ? TEXT("Stop meter") : TEXT("Reset meter");
            const TCHAR* Status = bHired ? (Meter.GetRateMultiplier() > 1.0 ? TEXT("NIGHT") : TEXT("HIRED")) : TEXT("STOPPED");
            const FString Fare = bAvailable ? TEXT("Meter  /  FOR HIRE")
                : FString::Printf(TEXT("INR %lld  /  %s"), static_cast<long long>(Meter.GetFarePaise() / 100), Status);
            const int32 Wait = FMath::FloorToInt(FMath::Min(Meter.GetWaitingSeconds(), 359999.0));
            const float TextWidth = DockWidth - 2.0f * Padding;
            FitLabel(Fare, Gold, DockLeft + Padding, DockTop + 57.0f * Scale, TextWidth, 1.08f);
            FitLabel(FString::Printf(TEXT("%s km   Wait %d:%02d"), *Meter.GetDistanceText(), Wait / 60, Wait % 60),
                Ink, DockLeft + Padding, DockTop + 80.0f * Scale, TextWidth, 0.98f);
            FitLabel(FString::Printf(TEXT("F / D-pad Up   %s"), Action),
                Muted, DockLeft + Padding, DockTop + 101.0f * Scale, TextWidth, 0.95f);
        }
        if (bHasDrivingInstruments)
        {
            const double Fuel = Vehicle->GetFuelLitres();
            const double OdometerKm = Vehicle->GetOdometerKm();
            const FString Distance = Vehicle->GetOdometerDecimalPlaces() == 0
                ? FString::Printf(TEXT("%.0f"), OdometerKm) : FString::Printf(TEXT("%.1f"), OdometerKm);
            const float TextWidth = DockWidth - 2.0f * Padding;
            FitLabel(FString::Printf(TEXT("Fuel  %.2f / %.1f L"), Fuel, Vehicle->GetFuelCapacityLitres()),
                Vehicle->IsFuelLow() ? Gold : Ink, DockLeft + Padding, DockTop + (InstrumentTop + 1.0f) * Scale,
                TextWidth, 0.98f);
            const bool bRefill = Vehicle->CanRefuel();
            FitLabel(bRefill ? FString::Printf(TEXT("%s km  |  G / D-pad Left  Refuel"), *Distance)
                : FString::Printf(TEXT("Odometer  %s km"), *Distance),
                Muted, DockLeft + Padding, DockTop + (InstrumentTop + 23.0f) * Scale, TextWidth, 0.93f);
        }
        if (Vehicle->HasWindshieldWipers())
        {
            Prompt = NSLOCTEXT("Ranwar", "BusWiperControls", "V / D-pad Down  Wipers    Space / A  Brake    E / B  Leave seat");
        }
        else
        {
            Prompt = Vehicle->IsBus()
                ? NSLOCTEXT("Ranwar", "BusDriveExit", "Space / A  Brake     E / B  Leave seat when stopped")
                : NSLOCTEXT("Ranwar", "DriveExit", "E / B  Exit     Space / A  Brake");
        }
    }
    else if (Walker)
    {
        Prompt = Walker->GetInteractionPrompt();
        if (Notice.IsEmpty())
        {
            Notice = Walker->GetInteractionDetails();
        }
    }

    float Bottom = Canvas->ClipY - Margin - 10.0f * Scale;
    float CardWidth = FMath::Min(660.0f * Scale, Canvas->ClipX - Margin * 2.0f);
    if (bLiveMap || Vehicle)
    {
        const float WidthBetweenDocks = Canvas->ClipX - 2.0f * (DockWidth + Margin * 2.0f);
        if (WidthBetweenDocks >= 300.0f * Scale)
        {
            CardWidth = FMath::Min(CardWidth, WidthBetweenDocks);
        }
        else
        {
            Bottom = FMath::Min(Bottom, DockTop - 8.0f * Scale);
        }
    }
    if (Route && Controller->IsSubtitleEnabled())
    {
        const FText Dialogue = Route->GetDialogueText();
        if (!Dialogue.IsEmpty())
        {
            const FText Speaker = Controller->ShouldShowSubtitleSpeaker() ? Route->GetDialogueSpeaker() : FText::GetEmpty();
            Bottom = DrawCenteredCard(Dialogue, Speaker, Bottom, CardWidth,
                Controller->IsSubtitleLarge() ? 1.85f : 1.48f) - 10.0f * Scale;
        }
    }
    if (!Prompt.IsEmpty())
    {
        Bottom = DrawCenteredCard(Prompt, FText::GetEmpty(), Bottom, CardWidth, 1.08f) - 10.0f * Scale;
    }
    if (!Notice.IsEmpty())
    {
        DrawCenteredCard(Notice, FText::GetEmpty(), Bottom, CardWidth, 1.08f);
    }
}

ARanwarGameMode::ARanwarGameMode()
{
    DefaultPawnClass = ARanwarCharacter::StaticClass();
    PlayerControllerClass = ARanwarPlayerController::StaticClass();
    HUDClass = ARanwarHUD::StaticClass();
}

void ARanwarGameMode::BeginPlay()
{
    Super::BeginPlay();
    const TActorIterator<ARanwarRoute> RouteActor(GetWorld());
    if (RouteActor)
    {
        Route = *RouteActor;
        if (!TActorIterator<ARanwarEnvironment>(GetWorld()))
        {
            ARanwarEnvironment::CreateExposure(*GetWorld());
        }
        if (UGameplayStatics::GetCurrentLevelName(this, true) != TEXT("RanwarV1"))
        {
            return;
        }
        GetWorld()->SpawnActor<ARanwarSeaLinkLighting>();
        if (FPackageName::DoesPackageExist(TEXT("/Game/ModelLibrary/BestDoubleDecker/BestDoubleDeckerBody")))
        {
            const TActorIterator<ARanwarBus> StopBus(GetWorld());
            if (StopBus)
            {
                // Align cleanly inside the straight westbound lane so the rear platform has clear curb access.
                const FVector Berth = StopBus->GetActorTransform().TransformPosition(FVector(1600.0, 35.0, 0.0));
                DoubleDecker = GetWorld()->SpawnActor<ARanwarDoubleDecker>(Berth, StopBus->GetActorRotation());
            }
        }
    }
}

UClass* ARanwarGameMode::GetDefaultPawnClassForController_Implementation(AController* InController)
{
    // Earlier generated Sea Link levels may already exist without a per-map override.
    if (UGameplayStatics::GetCurrentLevelName(this, true) == TEXT("SeaLinkWalk"))
    {
        return ASeaLinkWalker::StaticClass();
    }
    return Super::GetDefaultPawnClassForController_Implementation(InController);
}

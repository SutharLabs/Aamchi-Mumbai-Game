#include "RanwarBusStop.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

ARanwarBusStop::ARanwarBusStop()
{
    PrimaryActorTick.bCanEverTick = false;

    // Keep visual mesh non-colliding so its convex hull never seals the walk-in shelter bay.
    ShelterMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShelterMesh"));
    RootComponent = ShelterMesh;
    ShelterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    // Walkable 14 cm concrete footpath plinth so Omkar's feet stand cleanly ON the bus stop footpath!
    PlinthCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("PlinthCollision"));
    PlinthCollision->SetupAttachment(RootComponent);
    PlinthCollision->SetRelativeLocation(FVector(-10.0, -2.0, 7.0));
    PlinthCollision->SetBoxExtent(FVector(330.0, 108.0, 7.0));
    PlinthCollision->SetCollisionProfileName(TEXT("BlockAll"));
    PlinthCollision->CanCharacterStepUpOn = ECB_Yes;

    BackWallCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("BackWallCollision"));
    BackWallCollision->SetupAttachment(RootComponent);
    BackWallCollision->SetRelativeLocation(FVector(-75.0, 62.0, 130.0));
    BackWallCollision->SetBoxExtent(FVector(155.0, 8.0, 130.0));
    BackWallCollision->SetCollisionProfileName(TEXT("BlockAll"));
    BackWallCollision->CanCharacterStepUpOn = ECB_No;

    SeatCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("SeatCollision"));
    SeatCollision->SetupAttachment(RootComponent);
    SeatCollision->SetRelativeLocation(FVector(-75.0, 24.0, 23.0));
    SeatCollision->SetBoxExtent(FVector(130.0, 22.0, 23.0));
    SeatCollision->SetCollisionProfileName(TEXT("BlockAll"));
    SeatCollision->CanCharacterStepUpOn = ECB_No;

    BackrestCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("BackrestCollision"));
    BackrestCollision->SetupAttachment(RootComponent);
    BackrestCollision->SetRelativeLocation(FVector(-75.0, 47.0, 72.0));
    BackrestCollision->SetBoxExtent(FVector(130.0, 4.0, 24.0));
    BackrestCollision->SetCollisionProfileName(TEXT("BlockAll"));
    BackrestCollision->CanCharacterStepUpOn = ECB_No;

    LightboxCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("LightboxCollision"));
    LightboxCollision->SetupAttachment(RootComponent);
    LightboxCollision->SetRelativeLocation(FVector(152.0, 56.0, 124.0));
    LightboxCollision->SetBoxExtent(FVector(70.0, 14.0, 102.0));
    LightboxCollision->SetCollisionProfileName(TEXT("BlockAll"));
    LightboxCollision->CanCharacterStepUpOn = ECB_No;

    RoutePoleCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("RoutePoleCollision"));
    RoutePoleCollision->SetupAttachment(RootComponent);
    RoutePoleCollision->SetRelativeLocation(FVector(-257.0, 43.0, 120.0));
    RoutePoleCollision->SetBoxExtent(FVector(26.0, 10.0, 120.0));
    RoutePoleCollision->SetCollisionProfileName(TEXT("BlockAll"));
    RoutePoleCollision->CanCharacterStepUpOn = ECB_No;

    // Optional live override text (hidden by default when baked header/route textures are active,
    // preventing double-rendered text!).
    HeaderTitleText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("HeaderTitleText"));
    HeaderTitleText->SetupAttachment(RootComponent);
    HeaderTitleText->SetRelativeLocation(FVector(0.0, -101.0, 270.0));
    HeaderTitleText->SetRelativeRotation(FRotator(0.0, -90.0, 0.0));
    HeaderTitleText->SetHorizontalAlignment(EHTA_Center);
    HeaderTitleText->SetVerticalAlignment(EVRTA_TextCenter);
    HeaderTitleText->SetWorldSize(20.0f);
    HeaderTitleText->SetTextRenderColor(FColor(250, 248, 242));

    RouteListText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("RouteListText"));
    RouteListText->SetupAttachment(RootComponent);
    RouteListText->SetRelativeLocation(FVector(-257.0, 32.0, 145.0));
    RouteListText->SetRelativeRotation(FRotator(0.0, -90.0, 0.0));
    RouteListText->SetHorizontalAlignment(EHTA_Center);
    RouteListText->SetVerticalAlignment(EVRTA_TextCenter);
    RouteListText->SetWorldSize(13.0f);
    RouteListText->SetTextRenderColor(FColor(34, 30, 30));
}

void ARanwarBusStop::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    ApplyStopConfiguration();
}

void ARanwarBusStop::BeginPlay()
{
    Super::BeginPlay();
    ApplyStopConfiguration();
}

#define LOCTEXT_NAMESPACE "RanwarBusStop"

void ARanwarBusStop::ApplyStopConfiguration()
{
    if (ShelterMesh)
    {
        UStaticMesh* TargetMesh = nullptr;
        switch (ShelterVariant)
        {
        case ERanwarBusStopVariant::HeritageRedRoof:
            TargetMesh = HeritageRedMesh;
            break;
        case ERanwarBusStopVariant::CompactPoleOnly:
            TargetMesh = CompactPoleMesh;
            break;
        case ERanwarBusStopVariant::ModernSteelCanopy:
        default:
            TargetMesh = ModernCanopyMesh;
            break;
        }
        if (TargetMesh && ShelterMesh->GetStaticMesh() != TargetMesh)
        {
            ShelterMesh->SetStaticMesh(TargetMesh);
        }
        const bool bCompact = (ShelterVariant == ERanwarBusStopVariant::CompactPoleOnly);
        if (BackWallCollision) { BackWallCollision->SetCollisionEnabled(bCompact ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics); }
        if (SeatCollision)     { SeatCollision->SetCollisionEnabled(bCompact ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics); }
        if (BackrestCollision) { BackrestCollision->SetCollisionEnabled(bCompact ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics); }
        if (LightboxCollision) { LightboxCollision->SetCollisionEnabled(bCompact ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics); }
    }

    // Never double-render 3D text over baked Marathi+English fascia textures!
    if (HeaderTitleText)
    {
        HeaderTitleText->SetVisibility(!bUseBakedSignageTextures);
        HeaderTitleText->SetText(FText::Format(
            LOCTEXT("HeaderFormat", "BEST [{0}]  {1}\n{2}  |  {3}"),
            FText::FromString(StopCode), StopNameEnglish, StopNameMarathi, TowardsDestination));
    }
    if (RouteListText)
    {
        RouteListText->SetVisibility(!bUseBakedSignageTextures);
        RouteListText->SetText(FText::Format(
            LOCTEXT("RouteFormat", "ROUTES\n{0}"),
            FText::FromString(FString::Join(RouteNumbers, TEXT("\n")))));
    }
    // Apply configurable runtime Header, Routes & Advert textures via DMI whenever assigned
    if (ShelterMesh)
    {
        auto BindTextureSlot = [this](FName SlotName, UTexture2D* Tex, TObjectPtr<UMaterialInstanceDynamic>& OutDmi,
            UMaterialInterface* OverrideMat = nullptr)
        {
            const int32 Idx = ShelterMesh->GetMaterialIndex(SlotName);
            if (Idx == INDEX_NONE) { return; }
            if (OverrideMat) { ShelterMesh->SetMaterial(Idx, OverrideMat); }
            if (Tex)
            {
                OutDmi = ShelterMesh->CreateAndSetMaterialInstanceDynamic(Idx);
                if (OutDmi) { OutDmi->SetTextureParameterValue(TEXT("BaseColorTexture"), Tex); }
            }
        };
        BindTextureSlot(TEXT("HeaderSlot"), HeaderTexture, HeaderDynamicMaterial);
        BindTextureSlot(TEXT("RoutesSlot"), RoutesTexture, RoutesDynamicMaterial);
        BindTextureSlot(TEXT("AdvertSlot"), AdvertTexture, AdvertDynamicMaterial, AdvertMaterial);
    }
}

void ARanwarBusStop::SetStopIdentity(const FText& NewEnglishName, const FText& NewMarathiName,
    const TArray<FString>& NewRoutes, UTexture2D* NewHeaderTex,
    UTexture2D* NewRoutesTex, UTexture2D* NewAdvertTex)
{
    StopNameEnglish = NewEnglishName;
    StopNameMarathi = NewMarathiName;
    RouteNumbers = NewRoutes;
    if (NewHeaderTex) { HeaderTexture = NewHeaderTex; }
    if (NewRoutesTex) { RoutesTexture = NewRoutesTex; }
    if (NewAdvertTex) { AdvertTexture = NewAdvertTex; }
    // When live text is overridden without custom baked textures, display the live override text cleanly.
    bUseBakedSignageTextures = (HeaderTexture != nullptr);
    ApplyStopConfiguration();
}

#undef LOCTEXT_NAMESPACE

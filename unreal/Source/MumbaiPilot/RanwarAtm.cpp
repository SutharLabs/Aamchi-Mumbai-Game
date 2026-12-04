#include "RanwarAtm.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"

ARanwarAtm::ARanwarAtm()
{
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("ATMFoot"));
    Cabinet = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cabinet"));
    Cabinet->SetupAttachment(RootComponent);
    Cabinet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CabinetCollision = CreateDefaultSubobject<UBoxComponent>(TEXT("CabinetCollision"));
    CabinetCollision->SetupAttachment(RootComponent);
    CabinetCollision->SetRelativeLocation(FVector(0.0, 0.0, 84.0));
    CabinetCollision->SetBoxExtent(FVector(33.0, 36.5, 84.0));
    CabinetCollision->SetCollisionProfileName(TEXT("BlockAll"));
    CabinetCollision->SetGenerateOverlapEvents(false);

    DisplayBrand = CreateDefaultSubobject<UTextRenderComponent>(TEXT("InterchangeableBankLabel"));
    DisplayBrand->SetupAttachment(RootComponent);
    DisplayBrand->SetRelativeLocation(FVector(34.3, 0.0, 158.0));
    DisplayBrand->SetHorizontalAlignment(EHTA_Center);
    DisplayBrand->SetVerticalAlignment(EVRTA_TextCenter);
    DisplayBrand->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DisplayBrand->SetCastShadow(false);
    BankLabel = NSLOCTEXT("BankFixture", "DefaultATMLabel", "ATM");
}

void ARanwarAtm::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    RefreshAppearance();
}

void ARanwarAtm::BeginPlay()
{
    Super::BeginPlay();
    RefreshAppearance();
}

bool ARanwarAtm::HasVisibleCabinet() const
{
    return Cabinet->IsVisible() && Cabinet->GetStaticMesh()
        && Cabinet->GetMaterialIndex(TEXT("atm_header")) != INDEX_NONE;
}

void ARanwarAtm::RefreshAppearance()
{
    const ARanwarAtm* Defaults = GetClass()->GetDefaultObject<ARanwarAtm>();
    if (UStaticMesh* Mesh = CabinetModel ? CabinetModel.Get() : Defaults->CabinetModel.Get())
    {
        Cabinet->SetStaticMesh(Mesh);
    }
    const int32 Header = Cabinet->GetMaterialIndex(TEXT("atm_header"));
    if (Header != INDEX_NONE)
    {
        Cabinet->SetMaterial(Header, HeaderFinish);
    }
    DisplayBrand->SetText(BankLabel);
    DisplayBrand->SetTextRenderColor(LabelColor);
    DisplayBrand->SetWorldSize(FMath::Min(13.0f, 91.0f / FMath::Max(1, BankLabel.ToString().Len())));
}

#include "RanwarOutdoorElectricalFeederPillar.h"

#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"

namespace
{
    constexpr int32 SerialNumberCount = 100000000;
    constexpr float FrontNumberWidth = 30.6f;
    constexpr float SideNumberWidth = 27.0f;

    void PlaceNumber(UTextRenderComponent& Label, USceneComponent& Cabinet, const FVector& Position,
        double Yaw, float Height)
    {
        Label.SetupAttachment(&Cabinet);
        Label.SetRelativeLocationAndRotation(Position, FRotator(0.0, Yaw, 0.0));
        Label.SetMobility(EComponentMobility::Static);
        Label.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Label.SetCastShadow(false);
        Label.SetHorizontalAlignment(EHTA_Center);
        Label.SetVerticalAlignment(EVRTA_TextCenter);
        Label.SetTextRenderColor(FColor(229, 221, 205));
        Label.SetWorldSize(Height);
        Label.SetText(FText::GetEmpty());
    }

    void SetNumber(UTextRenderComponent& Label, const FText& Serial, float Width)
    {
        Label.SetXScale(1.0f);
        Label.SetText(Serial);
        const double TextWidth = Label.GetTextLocalSize().Y;
        if (TextWidth > UE_SMALL_NUMBER)
        {
            Label.SetXScale(static_cast<float>(Width / TextWidth));
        }
    }
}

ARanwarOutdoorElectricalFeederPillar::ARanwarOutdoorElectricalFeederPillar(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
    , CabinetMesh(FSoftObjectPath(TEXT("/Game/ModelLibrary/MumbaiOutdoorElectricalFeederPillar/"
        "MumbaiOutdoorElectricalFeederPillarBlank.MumbaiOutdoorElectricalFeederPillarBlank")))
{
    FrontSerial = CreateDefaultSubobject<UTextRenderComponent>(TEXT("FrontSerial"));
    SideSerial = CreateDefaultSubobject<UTextRenderComponent>(TEXT("SideSerial"));

    // Interchange maps glTF (X, Y, Z) metres to Unreal (X, Z, Y) centimetres.
    // Text faces local +X. Offset both numbers 1.2 mm to clear the painted surface.
    UStaticMeshComponent& Cabinet = *GetStaticMeshComponent();
    PlaceNumber(*FrontSerial, Cabinet, FVector(25.3, 24.02, 188.1), 90.0, 4.3f);
    PlaceNumber(*SideSerial, Cabinet, FVector(-49.72, 5.2, 188.2), 180.0, 4.1f);
}

void ARanwarOutdoorElectricalFeederPillar::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    UStaticMeshComponent& Cabinet = *GetStaticMeshComponent();
    UStaticMesh* Mesh = CabinetMesh.LoadSynchronous();
    if (Cabinet.GetStaticMesh() != Mesh)
    {
        Cabinet.SetStaticMesh(Mesh);
    }
    FrontSerial->SetVisibility(Mesh != nullptr);
    SideSerial->SetVisibility(Mesh != nullptr);
    if (GeneratedSerialNumber == INDEX_NONE)
    {
        AssignRandomSerialNumber();
    }
    UpdateSerialText();
}

FString ARanwarOutdoorElectricalFeederPillar::GetSerialNumber() const
{
    const int32 Number = SerialNumberOverride >= 0 ? SerialNumberOverride : GeneratedSerialNumber;
    return Number >= 0 ? FString::Printf(TEXT("%08d"), FMath::Min(Number, SerialNumberCount - 1)) : FString();
}

void ARanwarOutdoorElectricalFeederPillar::AssignRandomSerialNumber()
{
    const int32 NextNumber = static_cast<int32>(GetTypeHash(FGuid::NewGuid()) % SerialNumberCount);
    const int32 CurrentNumber = SerialNumberOverride >= 0 ? SerialNumberOverride : GeneratedSerialNumber;
    GeneratedSerialNumber = NextNumber == CurrentNumber ? (NextNumber + 1) % SerialNumberCount : NextNumber;
}

void ARanwarOutdoorElectricalFeederPillar::UpdateSerialText()
{
    const FText Serial = FText::FromString(GetSerialNumber());
    SetNumber(*FrontSerial, Serial, FrontNumberWidth);
    SetNumber(*SideSerial, Serial, SideNumberWidth);
}

#if WITH_EDITOR
void ARanwarOutdoorElectricalFeederPillar::PostDuplicate(EDuplicateMode::Type DuplicateMode)
{
    Super::PostDuplicate(DuplicateMode);
    if (DuplicateMode == EDuplicateMode::Normal && !IsTemplate())
    {
        AssignSerialToCopy();
    }
}

void ARanwarOutdoorElectricalFeederPillar::PostEditImport()
{
    Super::PostEditImport();
    if (!IsTemplate())
    {
        AssignSerialToCopy();
    }
}

void ARanwarOutdoorElectricalFeederPillar::AssignSerialToCopy()
{
    AssignRandomSerialNumber();
    SerialNumberOverride = INDEX_NONE;
    UpdateSerialText();
}
#endif

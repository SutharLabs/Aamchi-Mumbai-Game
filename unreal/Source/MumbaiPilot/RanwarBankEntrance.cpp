#include "RanwarBankEntrance.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "RanwarEnvironment.h"
#include "TimerManager.h"

namespace
{
    constexpr float ShutterSpeed = 1.25f;
    constexpr float ModelWidth = 180.0f;
    constexpr float ModelHeight = 240.0f;
}

ARanwarBankEntrance::ARanwarBankEntrance()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("BankThreshold"));
    Shutter = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RollerShutter"));
    Shutter->SetupAttachment(RootComponent);
    Shutter->SetMobility(EComponentMobility::Movable);
    Shutter->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Blocker = CreateDefaultSubobject<UBoxComponent>(TEXT("DoorwayCollision"));
    Blocker->SetupAttachment(RootComponent);
    Blocker->SetMobility(EComponentMobility::Movable);
    Blocker->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Blocker->SetGenerateOverlapEvents(false);
}

void ARanwarBankEntrance::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    Shutter->SetStaticMesh(ShutterModel);
    ApplyShutter();
}

bool ARanwarBankEntrance::IsCounterOpen(FDateTime Date, double Minutes, int32 Opening, int32 Closing)
{
    if (Opening < 0 || Closing > 1440 || Opening >= Closing || !FMath::IsFinite(Minutes)
        || Minutes < Opening || Minutes >= Closing)
    {
        return false;
    }
    const EDayOfWeek Day = Date.GetDayOfWeek();
    const int32 WeekOfMonth = (Date.GetDay() - 1) / 7 + 1;
    return Day != EDayOfWeek::Sunday
        && (Day != EDayOfWeek::Saturday || (WeekOfMonth != 2 && WeekOfMonth != 4));
}

void ARanwarBankEntrance::BeginPlay()
{
    Super::BeginPlay();
    Shutter->SetStaticMesh(ShutterModel);
    RefreshSchedule();
    GetWorldTimerManager().SetTimer(ScheduleTimer, this, &ARanwarBankEntrance::RefreshSchedule, 0.20f, true);
}

void ARanwarBankEntrance::RefreshSchedule()
{
    if (!Environment)
    {
        for (TActorIterator<ARanwarEnvironment> Clock(GetWorld()); Clock; ++Clock)
        {
            Environment = *Clock;
            break;
        }
    }
    const FDateTime Date = Environment ? Environment->GetCalendarDate().GetDate() : FDateTime();
    const bool bScheduled = Environment && IsCounterOpen(Date, Environment->GetTimeMinutes(), OpenMinute, CloseMinute)
        && !AdditionalClosedDates.Contains(Date);
    bOpenTarget = bScheduled || (OpenFraction > 0.01f && IsCustomerInDoorArea());
    if (!bInitialized)
    {
        OpenFraction = bOpenTarget ? 1.0f : 0.0f;
        bInitialized = true;
        ApplyShutter();
    }
    SetActorTickEnabled(!FMath::IsNearlyEqual(OpenFraction, bOpenTarget ? 1.0f : 0.0f));
}

bool ARanwarBankEntrance::IsCustomerInDoorArea() const
{
    const FVector Center = GetActorTransform().TransformPosition(
        FVector(-PublicLobbyDepth * 0.5f, 0.0f, OpeningHeight * 0.5f));
    const FCollisionShape Zone = FCollisionShape::MakeBox(
        FVector(PublicLobbyDepth * 0.5f + 52.0f, OpeningWidth * 0.5f, OpeningHeight * 0.5f));
    return GetWorld()->OverlapAnyTestByObjectType(Center, GetActorQuat(),
        FCollisionObjectQueryParams(ECC_Pawn), Zone);
}

void ARanwarBankEntrance::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bOpenTarget && IsCustomerInDoorArea())
    {
        bOpenTarget = true;
    }
    const float Target = bOpenTarget ? 1.0f : 0.0f;
    OpenFraction = FMath::FInterpConstantTo(OpenFraction, Target, DeltaSeconds, ShutterSpeed);
    ApplyShutter();
    SetActorTickEnabled(!FMath::IsNearlyEqual(OpenFraction, Target));
}

bool ARanwarBankEntrance::IsPassageOpen() const
{
    return OpenFraction >= 0.998f;
}

void ARanwarBankEntrance::ApplyShutter()
{
    const float Remaining = 1.0f - OpenFraction;
    const float Height = FMath::Max(0.5f, OpeningHeight * Remaining);
    const float Center = OpeningHeight - Height * 0.5f;
    Shutter->SetRelativeLocation(FVector(0.0, 0.0, Center));
    Shutter->SetRelativeScale3D(FVector(1.0, OpeningWidth / ModelWidth, Height / ModelHeight));
    Shutter->SetVisibility(!IsPassageOpen(), true);
    Blocker->SetRelativeLocation(FVector(0.0, 0.0, Center));
    Blocker->SetBoxExtent(FVector(7.0, OpeningWidth * 0.5f, Height * 0.5f));
    Blocker->SetCollisionEnabled(IsPassageOpen() ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
}

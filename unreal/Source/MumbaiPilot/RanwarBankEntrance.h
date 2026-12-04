#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarBankEntrance.generated.h"

class ARanwarEnvironment;
class UBoxComponent;
class UStaticMesh;
class UStaticMeshComponent;

UCLASS()
class MUMBAIPILOT_API ARanwarBankEntrance : public AActor
{
    GENERATED_BODY()

public:
    ARanwarBankEntrance();
    void OnConstruction(const FTransform& Transform) override;
    static bool IsCounterOpen(FDateTime Date, double Minutes, int32 OpenMinute, int32 CloseMinute);
    bool IsPassageOpen() const;

    UFUNCTION(BlueprintCallable, Category = "Bank")
    void RefreshSchedule();

protected:
    void BeginPlay() override;
    void Tick(float DeltaSeconds) override;

private:
    bool IsCustomerInDoorArea() const;
    void ApplyShutter();

    UPROPERTY(VisibleAnywhere, Category = "Bank")
    TObjectPtr<UStaticMeshComponent> Shutter;

    UPROPERTY(VisibleAnywhere, Category = "Bank")
    TObjectPtr<UBoxComponent> Blocker;

    UPROPERTY(EditAnywhere, Category = "Bank")
    FText BranchName;

    UPROPERTY(EditAnywhere, Category = "Bank", meta = (ClampMin = "0", ClampMax = "1439"))
    int32 OpenMinute = 600;

    UPROPERTY(EditAnywhere, Category = "Bank", meta = (ClampMin = "1", ClampMax = "1440"))
    int32 CloseMinute = 960;

    UPROPERTY(EditAnywhere, Category = "Bank")
    TArray<FDateTime> AdditionalClosedDates;

    UPROPERTY(EditAnywhere, Category = "Bank", meta = (ClampMin = "100"))
    float OpeningWidth = 180.0f;

    UPROPERTY(EditAnywhere, Category = "Bank", meta = (ClampMin = "200"))
    float OpeningHeight = 240.0f;

    UPROPERTY(EditAnywhere, Category = "Bank", meta = (ClampMin = "60"))
    float PublicLobbyDepth = 290.0f;

    UPROPERTY(EditAnywhere, Category = "Bank | Model")
    TObjectPtr<UStaticMesh> ShutterModel;

    UPROPERTY(Transient)
    TObjectPtr<ARanwarEnvironment> Environment;

    FTimerHandle ScheduleTimer;
    float OpenFraction = 0.0f;
    bool bOpenTarget = false;
    bool bInitialized = false;
};


#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RanwarBusStop.generated.h"

class UBoxComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;
class UTextRenderComponent;
class UTexture2D;

UENUM(BlueprintType)
enum class ERanwarBusStopVariant : uint8
{
    ModernSteelCanopy UMETA(DisplayName = "Modern BEST Steel Canopy"),
    HeritageRedRoof   UMETA(DisplayName = "Heritage BEST Red Canopy"),
    CompactPoleOnly   UMETA(DisplayName = "Compact BEST Pole & Totem")
};

/**
 * Reusable, configurable 3D Mumbai BEST Bus Shelter actor.
 * Supports per-instance Stop Name (English & Marathi), Towards Destination, Stop Code,
 * Route Numbers, Shelter Variant, Bay Count, and Dynamic Advert Lightbox Texture.
 */
UCLASS(BlueprintType, Blueprintable)
class MUMBAIPILOT_API ARanwarBusStop : public AActor
{
    GENERATED_BODY()

public:
    ARanwarBusStop();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    FText StopNameEnglish = NSLOCTEXT("RanwarBusStop", "DefaultName", "ST. PETER'S CHURCH");

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    FText StopNameMarathi = FText::FromString(TEXT("\u0938\u0947\u0902\u091F \u092A\u0940\u091F\u0930\u094D\u0938 \u091A\u0930\u094D\u091A"));

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    bool bUseBakedSignageTextures = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Variants")
    TObjectPtr<UStaticMesh> ModernCanopyMesh;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Variants")
    TObjectPtr<UStaticMesh> HeritageRedMesh;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Variants")
    TObjectPtr<UStaticMesh> CompactPoleMesh;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    FText TowardsDestination = NSLOCTEXT("RanwarBusStop", "DefaultDir", "TOWARDS BANDRA STATION (W)");

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    FString StopCode = TEXT("BW-211-04");

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    ERanwarBusStopVariant ShelterVariant = ERanwarBusStopVariant::ModernSteelCanopy;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop", meta = (ClampMin = "1", ClampMax = "4"))
    int32 NumBays = 2;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop")
    TArray<FString> RouteNumbers = {TEXT("211"), TEXT("214"), TEXT("222"), TEXT("A-211")};

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Signage")
    TObjectPtr<UTexture2D> HeaderTexture;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Signage")
    TObjectPtr<UTexture2D> RoutesTexture;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Advert")
    TObjectPtr<UTexture2D> AdvertTexture;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "BEST Bus Stop|Advert")
    TObjectPtr<UMaterialInterface> AdvertMaterial;

    UFUNCTION(BlueprintCallable, Category = "BEST Bus Stop")
    void ApplyStopConfiguration();

    UFUNCTION(BlueprintCallable, Category = "BEST Bus Stop")
    void SetStopIdentity(const FText& NewEnglishName, const FText& NewMarathiName,
        const TArray<FString>& NewRoutes, UTexture2D* NewHeaderTex = nullptr,
        UTexture2D* NewRoutesTex = nullptr, UTexture2D* NewAdvertTex = nullptr);

protected:
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop")
    TObjectPtr<UStaticMeshComponent> ShelterMesh;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop|Collision")
    TObjectPtr<UBoxComponent> PlinthCollision;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop|Collision")
    TObjectPtr<UBoxComponent> BackWallCollision;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop|Collision")
    TObjectPtr<UBoxComponent> SeatCollision;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop|Collision")
    TObjectPtr<UBoxComponent> BackrestCollision;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop|Collision")
    TObjectPtr<UBoxComponent> LightboxCollision;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop|Collision")
    TObjectPtr<UBoxComponent> RoutePoleCollision;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop")
    TObjectPtr<UTextRenderComponent> HeaderTitleText;

    UPROPERTY(VisibleAnywhere, Category = "BEST Bus Stop")
    TObjectPtr<UTextRenderComponent> RouteListText;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> HeaderDynamicMaterial;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> RoutesDynamicMaterial;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> AdvertDynamicMaterial;
};

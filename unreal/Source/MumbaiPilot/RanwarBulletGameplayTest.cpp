#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RanwarAmbientPedestrian.h"
#include "RanwarGame.h"
#include "RanwarTraffic.h"
#include "RanwarVehicle.h"
#include "UnrealClient.h"

namespace
{
    UWorld* BulletGameWorld()
    {
        for (const FWorldContext& Context : GEngine->GetWorldContexts())
        {
            UWorld* World = Context.World();
            if (World && World->HasBegunPlay() && Context.WorldType == EWorldType::Game
                && World->GetMapName().EndsWith(TEXT("RanwarV1")))
            {
                return World;
            }
        }
        return nullptr;
    }

    bool PutWalkerBesideBike(UWorld& World, ARanwarCharacter& Walker, ARanwarVehicle& Bike,
        const UBoxComponent& Chassis)
    {
        const UCapsuleComponent* Capsule = Walker.GetCapsuleComponent();
        const double Radius = Capsule->GetScaledCapsuleRadius();
        const double HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
        const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, HalfHeight);
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(BulletGameplayEntry), true, &Walker);
        const FCollisionObjectQueryParams StaticSurfaces(ECC_WorldStatic);
        const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
        const double Clearance = Chassis.GetScaledBoxExtent().Y + Radius + 40.0;
        for (const double Side : {-1.0, 1.0})
        {
            const FVector At = Bike.GetActorLocation() + Bike.GetActorRightVector() * Side * Clearance;
            FHitResult Ground;
            if (!World.LineTraceSingleByObjectType(Ground, At + FVector(0.0, 0.0, 90.0),
                At - FVector(0.0, 0.0, 180.0), StaticSurfaces, Query) || Ground.ImpactNormal.Z < 0.7)
            {
                continue;
            }
            const FVector Stand = Ground.ImpactPoint + FVector(0.0, 0.0, HalfHeight + 5.0);
            if (!World.OverlapBlockingTestByChannel(Stand, FQuat::Identity, Capsule->GetCollisionObjectType(),
                Shape, Query, Responses))
            {
                Walker.SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
                if (Bike.TryEnter(&Walker))
                {
                    return true;
                }
            }
        }
        return false;
    }

    bool FindClearDeparture(UWorld& World, ARanwarCharacter& Walker, ARanwarVehicle& Bike,
        const UBoxComponent& Chassis)
    {
        const FTransform OriginalBike = Bike.GetActorTransform();
        const FVector Across = Bike.GetActorRightVector();
        const FCollisionShape Shape = FCollisionShape::MakeBox(Chassis.GetScaledBoxExtent() * 0.90);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(BulletGameplayRoad), false, &Bike);
        Query.AddIgnoredActor(&Walker);
        for (const double Offset : {0.0, 175.0, -175.0, 325.0, -325.0, 475.0, -475.0})
        {
            for (const double HeadingOffset : {0.0, 180.0})
            {
                // Use the actual arrival area's pavement and collision, including
                // alternate directions when a random starter bay faces an obstruction.
                const FRotator Heading(0.0, OriginalBike.Rotator().Yaw + HeadingOffset, 0.0);
                if (!Bike.PlaceOnGround(OriginalBike.GetLocation() + Across * Offset, Heading))
                {
                    continue;
                }
                const FVector Start = Bike.GetActorLocation();
                if (!World.SweepTestByChannel(Start, Start + Heading.Vector() * 700.0, Heading.Quaternion(),
                    Chassis.GetCollisionObjectType(), Shape, Query) && PutWalkerBesideBike(World, Walker, Bike, Chassis))
                {
                    return true;
                }
            }
        }
        Bike.SetActorTransform(OriginalBike, false, nullptr, ETeleportType::TeleportPhysics);
        return false;
    }

    bool FindRoadsideDeparture(UWorld& World, ARanwarCharacter& Walker, ARanwarVehicle& Bike,
        const UBoxComponent& Chassis)
    {
        if (FindClearDeparture(World, Walker, Bike, Chassis))
        {
            return true;
        }

        // The Bandstand display bay is next to a bus and shelter. Use the existing
        // Ranwar road around the stock taxi or starter motorcycle for the turn and stop.
        const FTransform Parked = Bike.GetActorTransform();
        for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
        {
            const UStaticMesh* Mesh = It->GetVehicleMesh() ? It->GetVehicleMesh()->GetStaticMesh() : nullptr;
            const bool bStockTaxi = It->HasFareMeter() && Mesh
                && Mesh->GetOutermost()->GetName().Contains(TEXT("/wagonr_taxi/"));
            if (!bStockTaxi && !It->ActorHasTag(TEXT("RanwarArrivalLoanMotorcycle")))
            {
                continue;
            }

            const FTransform Bay = It->GetActorTransform();
            for (const double Along : {250.0, -250.0, 500.0, -500.0})
            {
                const FVector Site = Bay.GetLocation() + Bay.GetRotation().GetForwardVector() * Along;
                Bike.SetActorLocationAndRotation(Site, Bay.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
                if (FindClearDeparture(World, Walker, Bike, Chassis))
                {
                    return true;
                }
            }
        }
        Bike.SetActorTransform(Parked, false, nullptr, ETeleportType::TeleportPhysics);
        return false;
    }

    float FuelLampGlow(UStaticMeshComponent& Fork)
    {
        for (int32 Slot = 0; Slot < Fork.GetNumMaterials(); ++Slot)
        {
            float Glow = 0.0f;
            if (UMaterialInstanceDynamic* Lamp = Cast<UMaterialInstanceDynamic>(Fork.GetMaterial(Slot));
                Lamp && Lamp->GetScalarParameterValue(FMaterialParameterInfo(TEXT("LampGlow")), Glow))
            {
                return Glow;
            }
        }
        return -1.0f;
    }

    const FInputActionBinding* FindAction(const UInputComponent& Input, FName ActionName,
        EInputEvent Event = IE_Pressed)
    {
        for (int32 Index = 0; Index < Input.GetNumActionBindings(); ++Index)
        {
            const FInputActionBinding& Binding = Input.GetActionBinding(Index);
            if (Binding.GetActionName() == ActionName && Binding.KeyEvent == Event)
            {
                return &Binding;
            }
        }
        return nullptr;
    }

    void CheckMountedBullet(FAutomationTestBase& Test, ARanwarVehicle& Bike)
    {
        URanwarBulletInstruments* Instruments = Bike.FindComponentByClass<URanwarBulletInstruments>();
        UStaticMeshComponent* Fork = nullptr;
        UStaticMeshComponent* Needle = nullptr;
        UStaticMeshComponent* FrontWheel = nullptr;
        TInlineComponentArray<UStaticMeshComponent*> Meshes(&Bike);
        for (UStaticMeshComponent* Mesh : Meshes)
        {
            if (Mesh->GetFName() == TEXT("VisualFork"))
            {
                Fork = Mesh;
            }
            else if (Mesh->GetFName() == TEXT("VisualFrontWheel"))
            {
                FrontWheel = Mesh;
            }
            else if (Mesh->GetStaticMesh() && Mesh->GetStaticMesh()->GetName() == TEXT("SpeedometerNeedle"))
            {
                Needle = Mesh;
            }
        }
        TInlineComponentArray<UTextRenderComponent*> Digits(&Bike);
        Test.TestEqual(TEXT("The imported mechanical odometer has six physical digit faces"), Digits.Num(), 6);
        if (!Test.TestTrue(TEXT("The mapped starter Bullet has its runtime fork, instrument, and front wheel"),
            Instruments && Bike.HasDrivingInstruments() && Fork && Needle && FrontWheel
                && Needle->GetAttachParent() == Fork && FrontWheel->GetAttachParent() == Fork))
        {
            return;
        }
        const UInputComponent* Input = Bike.InputComponent;
        if (!Test.TestNotNull(TEXT("The mounted Bullet has gameplay inputs"), Input))
        {
            return;
        }
        const FInputAxisBinding* Throttle = Input->AxisBindings.FindByPredicate(
            [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveForward"); });
        const FInputActionBinding* Brake = FindAction(*Input, TEXT("Jump"));
        const FInputActionBinding* ReleaseBrake = FindAction(*Input, TEXT("Jump"), IE_Released);
        const FInputActionBinding* Refill = FindAction(*Input, TEXT("RefuelMotorcycle"));
        if (!Test.TestTrue(TEXT("Throttle, brake, and refill are available through normal gameplay bindings"),
            Throttle && Brake && ReleaseBrake && Refill))
        {
            return;
        }

        Test.TestEqual(TEXT("The parked marker shows zero speed"), Bike.GetInstrumentSpeedKph(), 0.0);
        Test.TestEqual(TEXT("The nominally full tank has no illuminated warning"), FuelLampGlow(*Fork), 0.0f);
        const FQuat RestNeedle = Needle->GetRelativeRotation().Quaternion();
        const FQuat RestWheel = FrontWheel->GetRelativeRotation().Quaternion();
        const FVector StartingPoint = Bike.GetActorLocation();
        const double BeforeDriveFuel = Bike.GetFuelLitres();
        // Seed the meter just shy of 100 m. The live wheel rotation on the real
        // road must advance it into the next digit, without needing a 100 m runway.
        Instruments->Advance(0.0, 1.0, 9900.0, false);
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 80 && FVector::Dist2D(StartingPoint, Bike.GetActorLocation()) < 165.0; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
        const double Sweep = FMath::RadiansToDegrees(RestNeedle.AngularDistance(Needle->GetRelativeRotation().Quaternion()));
        Test.TestTrue(TEXT("Driving rotates the front wheel and the needle follows measured wheel speed"),
            FVector::Dist2D(StartingPoint, Bike.GetActorLocation()) >= 165.0
                && RestWheel.AngularDistance(FrontWheel->GetRelativeRotation().Quaternion()) > 0.1
                && Bike.GetInstrumentSpeedKph() > 2.0
                && FMath::IsNearlyEqual(Sweep, Bike.GetInstrumentSpeedKph() * 211.0 / 160.0, 0.1));
        Test.TestEqual(TEXT("The mounted odometer advances after the first measured 0.1 km"), Bike.GetOdometerKm(), 0.1);
        Test.TestEqual(TEXT("The live model shows a matching last digit"), Digits.FilterByPredicate(
            [Fork](const UTextRenderComponent* Digit)
                { return Digit->GetAttachParent() == Fork && Digit->Text.ToString() == TEXT("1"); }).Num(), 1);
        Test.TestTrue(TEXT("Actual riding consumes fuel and the moving bike cannot refill"),
            Bike.GetFuelLitres() < BeforeDriveFuel && !Bike.CanRefuel());

        Throttle->AxisDelegate.Execute(0.0f);
        Brake->ActionDelegate.Execute(EKeys::SpaceBar);
        for (int32 Step = 0; Step < 60 && Bike.GetSpeedKph() >= 0.1; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
        Test.TestTrue(TEXT("The rider can refill after braking to a stop"), Bike.CanRefuel());
        const double ReadoutAfterStop = Bike.GetOdometerKm();
        // Advance only the tank's idle clock to exercise warning and empty
        // behavior without simulating hours of running in the playable world.
        Instruments->Advance(3600.0 / 0.35 * (Bike.GetFuelLitres() - 3.8), 0.0, 0.0, true);
        Test.TestTrue(TEXT("The real warning material lights below four litres"),
            Bike.IsFuelLow() && FuelLampGlow(*Fork) == 1.0f);
        Instruments->Advance(24.0 * 3600.0, 0.0, 0.0, true);
        Test.TestEqual(TEXT("The fuel simulation can reach an exactly empty tank"), Bike.GetFuelLitres(), 0.0);

        ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
        const FVector DryStop = Bike.GetActorLocation();
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 20; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
        Test.TestTrue(TEXT("The same throttle cannot move the empty Bullet"),
            FVector::Dist2D(DryStop, Bike.GetActorLocation()) < 2.0 && Bike.GetInstrumentSpeedKph() < 0.1);
        Throttle->AxisDelegate.Execute(0.0f);
        Refill->ActionDelegate.Execute(EKeys::G);
        Test.TestTrue(TEXT("The real refill action restores the full tank, warning, and retained odometer reading"),
            Bike.GetFuelLitres() == FRanwarBulletInstrumentState::CapacityLitres
                && FuelLampGlow(*Fork) == 0.0f && Bike.GetOdometerKm() == ReadoutAfterStop);
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 20; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
        Test.TestTrue(TEXT("Refilling restores propulsion through the original throttle binding"),
            FVector::Dist2D(DryStop, Bike.GetActorLocation()) > 30.0 && Bike.GetInstrumentSpeedKph() > 2.0);
        Throttle->AxisDelegate.Execute(0.0f);
        Brake->ActionDelegate.Execute(EKeys::SpaceBar);
        for (int32 Step = 0; Step < 60 && Bike.GetSpeedKph() >= 0.1; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
    }

    struct FTwoWheelerLayout
    {
        const TCHAR* Model;
        const TCHAR* ProfilePath;
        bool bDigital;
        bool bFuelNeedle;
    };

    const FTwoWheelerLayout RoadsideLayouts[] = {
        {TEXT("Honda Activa 6G"), TEXT("/Game/Ranwar/Vehicles/Activa6GProfile.Activa6GProfile"), false, true},
        {TEXT("Yamaha RX100"), TEXT("/Game/Ranwar/Vehicles/Licensed/yamaha_rx100/Profile.Profile"), false, false},
        {TEXT("Bajaj Pulsar 135 LS"), TEXT("/Game/Ranwar/Vehicles/Licensed/pulsar_135_ls_2/Profile.Profile"), true, false},
        {TEXT("Royal Enfield Classic 350"), TEXT("/Game/Ranwar/Vehicles/Licensed/royal_enfield_classic_350/Profile.Profile"), false, false},
    };
    const FTwoWheelerLayout ChetakLayout = {TEXT("Bajaj Chetak"),
        TEXT("/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001/Profile.Profile"), false, false};

    int32 CountLitFuelBars(UStaticMeshComponent& Fork, const FRanwarBulletInstrumentProfile& Profile)
    {
        int32 LitBars = 0;
        for (const FName& Slot : Profile.FuelBarSlots)
        {
            float Glow = 0.0f;
            if (UMaterialInstanceDynamic* Bar = Cast<UMaterialInstanceDynamic>(Fork.GetMaterial(Fork.GetMaterialIndex(Slot)));
                Bar && Bar->GetScalarParameterValue(FMaterialParameterInfo(TEXT("LampGlow")), Glow) && Glow > 0.5f)
            {
                ++LitBars;
            }
        }
        return LitBars;
    }

    void CheckMountedTwoWheeler(FAutomationTestBase& Test, ARanwarVehicle& Bike, const FTwoWheelerLayout& Layout,
        const URanwarVehicleVisualProfile& Profile)
    {
        URanwarBulletInstruments* Instruments = Bike.FindComponentByClass<URanwarBulletInstruments>();
        UStaticMeshComponent* Fork = nullptr;
        UStaticMeshComponent* Front = nullptr;
        UStaticMeshComponent* Rear = nullptr;
        UStaticMeshComponent* SpeedNeedle = nullptr;
        UStaticMeshComponent* FuelNeedle = nullptr;
        const FRanwarBulletInstrumentProfile& Art = Profile.BulletInstruments;
        TInlineComponentArray<UStaticMeshComponent*> Meshes(&Bike);
        for (UStaticMeshComponent* Mesh : Meshes)
        {
            if (Mesh->GetFName() == TEXT("VisualFork"))
            {
                Fork = Mesh;
            }
            else if (Mesh->GetFName() == TEXT("VisualFrontWheel"))
            {
                Front = Mesh;
            }
            else if (Mesh->GetFName() == TEXT("VisualRearWheel"))
            {
                Rear = Mesh;
            }
            else if (Art.Needle && Mesh->GetStaticMesh() == Art.Needle)
            {
                SpeedNeedle = Mesh;
            }
            else if (Art.FuelNeedle && Mesh->GetStaticMesh() == Art.FuelNeedle)
            {
                FuelNeedle = Mesh;
            }
        }
        Test.AddInfo(FString::Printf(TEXT("Riding %s on the Ranwar map."), Layout.Model));
        if (!Test.TestTrue(TEXT("The curbside vehicle has valid authored load and a live instrument profile"),
            Profile.BulletPhysics.IsValid() && Instruments && Bike.HasDrivingInstruments() && Fork
            && Front && Rear && Front->GetAttachParent() == Fork
            && Profile.FrontWheel && Front->GetStaticMesh() == Profile.FrontWheel
            && Profile.RearWheel && Rear->GetStaticMesh() == Profile.RearWheel))
        {
            return;
        }
        const bool bForkMountedSpeedNeedle = SpeedNeedle && SpeedNeedle->GetAttachParent() == Fork;
        const bool bForkMountedFuelNeedle = FuelNeedle && FuelNeedle->GetAttachParent() == Fork;
        Test.TestEqual(TEXT("Only analogue speedometers have a fork-mounted speed needle"), bForkMountedSpeedNeedle, !Layout.bDigital);
        Test.TestEqual(TEXT("Only the scooter has a fork-mounted analogue fuel needle"), bForkMountedFuelNeedle, Layout.bFuelNeedle);
        Test.TestEqual(TEXT("The mounted capacity equals both authored fuel and load profiles"),
            Bike.GetFuelCapacityLitres(), Profile.BulletPhysics.FuelCapacityLitres);
        const FQuat FullFuelNeedle = FuelNeedle ? FuelNeedle->GetRelativeRotation().Quaternion() : FQuat::Identity;
        const FQuat IdleSpeedNeedle = SpeedNeedle ? SpeedNeedle->GetRelativeRotation().Quaternion() : FQuat::Identity;
        if (Layout.bDigital)
        {
            Test.TestTrue(TEXT("The full LCD lights the distinct fuel segments"),
                Art.FuelBarSlots.Num() >= 3 && CountLitFuelBars(*Fork, Art) == Art.FuelBarSlots.Num());
        }
        const UInputComponent* Input = Bike.InputComponent;
        if (!Test.TestNotNull(TEXT("The rider has a vehicle input component"), Input))
        {
            return;
        }
        const FInputAxisBinding* Throttle = Input->AxisBindings.FindByPredicate(
            [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveForward"); });
        const FInputActionBinding* Brake = FindAction(*Input, TEXT("Jump"));
        const FInputActionBinding* ReleaseBrake = FindAction(*Input, TEXT("Jump"), IE_Released);
        const FInputActionBinding* Refill = FindAction(*Input, TEXT("RefuelMotorcycle"));
        if (!Test.TestTrue(TEXT("The factory layout uses the normal throttle, brake, and refill controls"),
            Throttle && Brake && ReleaseBrake && Refill))
        {
            return;
        }

        // Leave one metre before a full kilometre so the ride verifies a real
        // drum advance on whichever odometer resolution the trim actually has.
        Instruments->Advance(0.0, 1.0, 99900.0, false);
        const FVector Start = Bike.GetActorLocation();
        const FQuat FrontRest = Front->GetRelativeRotation().Quaternion();
        const FQuat RearRest = Rear->GetRelativeRotation().Quaternion();
        FQuat PreviousFront = FrontRest;
        FQuat PreviousRear = RearRest;
        double FrontRoll = 0.0;
        double RearRoll = 0.0;
        double LongestStepCm = 0.0;
        constexpr float RideStepSeconds = 0.05f;
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 120 && FVector::Dist2D(Start, Bike.GetActorLocation()) < 165.0; ++Step)
        {
            const FVector StepStart = Bike.GetActorLocation();
            static_cast<AActor&>(Bike).Tick(RideStepSeconds);
            LongestStepCm = FMath::Max(LongestStepCm, FVector::Dist2D(StepStart, Bike.GetActorLocation()));
            const FQuat CurrentFront = Front->GetRelativeRotation().Quaternion();
            const FQuat CurrentRear = Rear->GetRelativeRotation().Quaternion();
            // A wheel can complete one turn during the short run and finish near its starting orientation.
            FrontRoll += PreviousFront.AngularDistance(CurrentFront);
            RearRoll += PreviousRear.AngularDistance(CurrentRear);
            PreviousFront = CurrentFront;
            PreviousRear = CurrentRear;
        }
        const double TravelCm = FVector::Dist2D(Start, Bike.GetActorLocation());
        const double SpeedKph = Bike.GetInstrumentSpeedKph();
        const double StepSpeedKph = LongestStepCm * 0.036 / RideStepSeconds;
        Test.AddInfo(FString::Printf(TEXT("%s travelled %.2f cm. Gauge %.2f km/h, chassis %.2f km/h, longest step %.2f cm. "
            "Front and rear roll total %.3f and %.3f rad. The endpoint angles are %.3f and %.3f rad."),
            Layout.Model, TravelCm, SpeedKph, Bike.GetSpeedKph(), LongestStepCm, FrontRoll, RearRoll,
            FrontRest.AngularDistance(PreviousFront), RearRest.AngularDistance(PreviousRear)));
        Test.TestTrue(TEXT("The original throttle input moves the vehicle at least 165 cm"), TravelCm >= 165.0);
        Test.TestTrue(TEXT("Acceleration from a stop advances continuously without a position jump"), LongestStepCm <= 40.0);
        Test.TestTrue(TEXT("Instrument speed follows this ride's measured wheel travel"),
            SpeedKph > 2.0 && SpeedKph <= StepSpeedKph + 1.5);
        Test.TestTrue(TEXT("The front wheel rolls under throttle"), FrontRoll > 0.1);
        Test.TestTrue(TEXT("The rear wheel rolls under throttle"), RearRoll > 0.1);
        Test.TestEqual(TEXT("HUD distance crosses the same kilometre as the physical meter"), Bike.GetOdometerKm(), 1.0);
        Test.TestTrue(TEXT("Driving uses calibrated fuel while refill is unavailable"),
            Bike.GetFuelLitres() < Bike.GetFuelCapacityLitres() && !Bike.CanRefuel());
        if (SpeedNeedle)
        {
            Test.TestTrue(TEXT("An analogue needle on the original fork responds to road speed"),
                IdleSpeedNeedle.AngularDistance(SpeedNeedle->GetRelativeRotation().Quaternion()) > 0.01);
        }
        else if (Layout.bDigital)
        {
            const FString Speed = FString::FromInt(FMath::RoundToInt(FMath::Min(Bike.GetInstrumentSpeedKph(), Art.MaxSpeedKph)));
            const TInlineComponentArray<UTextRenderComponent*> Faces(&Bike);
            Test.TestTrue(TEXT("The LCD speed field matches the HUD wheel-speed source"),
                Faces.ContainsByPredicate([Fork, &Speed](const UTextRenderComponent* Face)
                {
                    return Face->GetAttachParent() == Fork && Face->Text.ToString() == Speed;
                }));
        }

        Throttle->AxisDelegate.Execute(0.0f);
        Brake->ActionDelegate.Execute(EKeys::SpaceBar);
        for (int32 Step = 0; Step < 80 && Bike.GetSpeedKph() >= 0.1; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
        Test.TestTrue(TEXT("A stopped rider can refill"), Bike.CanRefuel());
        const double Distance = Bike.GetOdometerKm();
        if (Art.IdleLitresPerHour <= 0.0)
        {
            Test.AddError(TEXT("An authored idle consumption is needed to exercise fuel exhaustion."));
            return;
        }
        if (Layout.bDigital && Art.FuelBarStartLitres.Num() == 6)
        {
            Instruments->Advance(3600.0 * (Bike.GetFuelLitres() - 4.1) / Art.IdleLitresPerHour, 0.0, 0.0, true);
            Test.TestEqual(TEXT("The authored Pulsar threshold lights four bars at 4.1 litres"), CountLitFuelBars(*Fork, Art), 4);
        }
        Instruments->Advance(3600.0 * (Bike.GetFuelLitres() / Art.IdleLitresPerHour + 1.0), 0.0, 0.0, true);
        Test.TestEqual(TEXT("Model-specific fuel depletion reaches zero"), Bike.GetFuelLitres(), 0.0);
        if (FuelNeedle)
        {
            Test.TestTrue(TEXT("The fuel needle rotates from full to empty"),
                FullFuelNeedle.AngularDistance(FuelNeedle->GetRelativeRotation().Quaternion()) > 0.4);
        }
        if (Layout.bDigital)
        {
            Test.TestEqual(TEXT("The empty LCD extinguishes each fuel segment"), CountLitFuelBars(*Fork, Art), 0);
        }
        ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
        const FVector EmptyStop = Bike.GetActorLocation();
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 20; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(0.05f);
        }
        Test.TestTrue(TEXT("An empty tank cannot move the same vehicle through its throttle"),
            FVector::Dist2D(EmptyStop, Bike.GetActorLocation()) < 2.0);
        Throttle->AxisDelegate.Execute(0.0f);
        Refill->ActionDelegate.Execute(EKeys::G);
        Test.TestEqual(TEXT("Refill returns to the current model's full capacity"), Bike.GetFuelLitres(), Bike.GetFuelCapacityLitres());
        Test.TestEqual(TEXT("Refill preserves the mounted odometer"), Bike.GetOdometerKm(), Distance);
    }

    void CheckMountedChetak(FAutomationTestBase& Test, ARanwarVehicle& Bike, const URanwarVehicleVisualProfile& Profile)
    {
        if (!Test.TestTrue(TEXT("The Chetak uses its four-speed two-stroke powertrain and non-ABS drums"),
            Profile.ChetakDrive.IsValid() && Profile.BulletPhysics.IsValid()
            && !Profile.BulletPhysics.bHasFrontAbs && !Profile.BulletPhysics.bHasRearAbs))
        {
            return;
        }
        const auto& Load = Profile.BulletPhysics;
        const double FullMass = Load.DryMassKg + Load.RiderMassKg + Load.FuelCapacityLitres * Load.FuelDensityKgPerLitre;
        Test.TestTrue(TEXT("Mounted mass uses the real fuel and the added rider"),
            FMath::IsNearlyEqual(Bike.GetCurrentMassKg(), FullMass, 0.03));
        Test.TestTrue(TEXT("The loaded center of gravity remains behind the axle midpoint"),
            Bike.GetActorTransform().InverseTransformPosition(Bike.GetWorldCenterOfGravity()).X < -5.0);

        const UInputComponent* Input = Bike.InputComponent;
        if (!Test.TestNotNull(TEXT("The Chetak uses the normal rider input component"), Input))
        {
            return;
        }
        const FInputAxisBinding* Steer = Input->AxisBindings.FindByPredicate(
            [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveRight"); });
        const FInputAxisBinding* Throttle = Input->AxisBindings.FindByPredicate(
            [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveForward"); });
        const FInputActionBinding* Brake = FindAction(*Input, TEXT("Jump"));
        const FInputActionBinding* ReleaseBrake = FindAction(*Input, TEXT("Jump"), IE_Released);
        UStaticMeshComponent* Fork = nullptr;
        UStaticMeshComponent* Front = nullptr;
        UStaticMeshComponent* Rear = nullptr;
        TInlineComponentArray<UStaticMeshComponent*> Meshes(&Bike);
        for (UStaticMeshComponent* Mesh : Meshes)
        {
            if (Mesh->GetFName() == TEXT("VisualFork")) Fork = Mesh;
            else if (Mesh->GetFName() == TEXT("VisualFrontWheel")) Front = Mesh;
            else if (Mesh->GetFName() == TEXT("VisualRearWheel")) Rear = Mesh;
        }
        if (!Test.TestTrue(TEXT("Fork and independent wheel meshes are reachable through normal steering and braking"),
            Steer && Throttle && Brake && ReleaseBrake && Fork && Front && Rear && Front->GetAttachParent() == Fork))
        {
            return;
        }
        constexpr float StepSeconds = 0.05f;
        Brake->ActionDelegate.Execute(EKeys::SpaceBar);
        for (float Lock : {-1.0f, 1.0f})
        {
            Steer->AxisDelegate.Execute(Lock);
            for (int32 Step = 0; Step < 12; ++Step)
            {
                static_cast<AActor&>(Bike).Tick(StepSeconds);
            }
            const FQuat Expected(Profile.SteeringAxis, FMath::DegreesToRadians(26.0 * Lock));
            Test.TestTrue(TEXT("The parked Chetak reaches its approved shaft lock at this input"),
                Fork->GetRelativeRotation().Quaternion().AngularDistance(Expected) < FMath::DegreesToRadians(0.2));
        }

        ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
        Throttle->AxisDelegate.Execute(0.85f);
        FQuat EarlierFront = Front->GetRelativeRotation().Quaternion();
        FQuat EarlierRear = Rear->GetRelativeRotation().Quaternion();
        double FrontRoll = 0.0;
        double RearRoll = 0.0;
        double PeakLean = 0.0;
        const double StartHeading = Bike.GetActorRotation().Yaw;
        for (int32 Step = 0; Step < 29; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(StepSeconds);
            const FQuat CurrentFront = Front->GetRelativeRotation().Quaternion();
            const FQuat CurrentRear = Rear->GetRelativeRotation().Quaternion();
            FrontRoll += EarlierFront.AngularDistance(CurrentFront);
            RearRoll += EarlierRear.AngularDistance(CurrentRear);
            EarlierFront = CurrentFront;
            EarlierRear = CurrentRear;
            PeakLean = FMath::Max(PeakLean, FMath::Abs(Bike.GetVehicleMesh()->GetRelativeRotation().Roll));
        }
        Test.AddInfo(FString::Printf(TEXT("Chetak turn rolled %.3f rad front and %.3f rad rear, with %.2f degrees of lean."),
            FrontRoll, RearRoll, PeakLean));
        Test.TestTrue(TEXT("The Chetak turns, banks and rolls each wheel by its own contact distance"),
            FMath::Abs(FMath::FindDeltaAngleDegrees(StartHeading, Bike.GetActorRotation().Yaw)) > 3.0
            && PeakLean > 0.2 && FrontRoll > 0.1 && RearRoll > 0.1 && FMath::Abs(FrontRoll - RearRoll) > 0.04);
        Steer->AxisDelegate.Execute(0.0f);
        Throttle->AxisDelegate.Execute(0.0f);
        Brake->ActionDelegate.Execute(EKeys::SpaceBar);
        for (int32 Step = 0; Step < 35; ++Step)
        {
            static_cast<AActor&>(Bike).Tick(StepSeconds);
        }
        Test.TestTrue(TEXT("Drum braking stops the Chetak and its balance settles upright"),
            Bike.GetSpeedKph() < 0.3 && FMath::Abs(Bike.GetVehicleMesh()->GetRelativeRotation().Roll) < 0.5);
        ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
    }

    class FCheckTwoWheelerGameplay final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckTwoWheelerGameplay(FAutomationTestBase& InTest, bool bInChetakOnly = false)
            : Test(InTest), bChetakOnly(bInChetakOnly) {}

        bool Update() override
        {
            UWorld* World = BulletGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!Walker || Walker->GetCharacterMovement()->IsFalling())
            {
                if (FPlatformTime::Seconds() < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("RanwarV1 did not produce a local walker for the roadside instrument test."));
                return true;
            }

            const FTwoWheelerLayout& Layout = bChetakOnly ? ChetakLayout : RoadsideLayouts[NextModel];
            if (const URanwarVehicleVisualProfile* Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr, Layout.ProfilePath))
            {
                for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
                {
                    ARanwarVehicle& Bike = **It;
                    const bool bProfileMatch = bChetakOnly ? Profile->Body && Bike.GetVehicleMesh()
                        && Bike.GetVehicleMesh()->GetStaticMesh() == Profile->Body
                        : Bike.GetVehicleName().ToString() == Layout.Model;
                    if (!bProfileMatch)
                    {
                        continue;
                    }
                    const FTransform Parked = Bike.GetActorTransform();
                    const FTransform WalkerStart = Walker->GetActorTransform();
                    const UBoxComponent* Chassis = Cast<UBoxComponent>(Bike.GetRootComponent());
                    const bool bEntered = Chassis && (bChetakOnly ? FindRoadsideDeparture(*World, *Walker, Bike, *Chassis)
                        : FindClearDeparture(*World, *Walker, Bike, *Chassis));
                    if (bEntered)
                    {
                        CheckMountedTwoWheeler(Test, Bike, Layout, *Profile);
                        if (bChetakOnly)
                        {
                            CheckMountedChetak(Test, Bike, *Profile);
                        }
                        bool bExited = Bike.ExitDriver();
                        if (bChetakOnly)
                        {
                            Bike.SetActorTransform(Parked, false, nullptr, ETeleportType::TeleportPhysics);
                            bExited = bExited || Bike.ExitDriver();
                            if (bExited)
                            {
                                Walker->SetActorTransform(WalkerStart, false, nullptr, ETeleportType::TeleportPhysics);
                            }
                        }
                        Test.TestTrue(TEXT("The rider can leave the stopped test vehicle"), bExited);
                        return bChetakOnly || ++NextModel >= UE_ARRAY_COUNT(RoadsideLayouts);
                    }
                    if (bChetakOnly)
                    {
                        Walker->SetActorTransform(WalkerStart, false, nullptr, ETeleportType::TeleportPhysics);
                        Test.AddError(TEXT("The cooked Chetak spawned, but the nearby curb, taxi and starter-bike approaches had no clear test road."));
                        return true;
                    }
                }
            }
            if (FPlatformTime::Seconds() < Deadline)
            {
                return false;
            }
            Test.AddError(FString::Printf(TEXT("No clear curbside departure was found for the authored %s."), Layout.Model));
            return bChetakOnly || ++NextModel >= UE_ARRAY_COUNT(RoadsideLayouts);
        }

    private:
        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 90.0;
        uint32 NextModel = 0;
        const bool bChetakOnly;
    };

    class FCheckBicycleGameplay final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckBicycleGameplay(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = BulletGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            if (FPlatformTime::Seconds() > Deadline)
            {
                Test.AddError(TEXT("Timed out waiting for the mounted bicycle or its capture."));
                return Finish(Player);
            }
            if (!Bike.IsValid())
            {
                ARanwarCharacter* Character = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
                if (!Character || Character->GetCharacterMovement()->IsFalling())
                {
                    return false;
                }
                return !Prepare(*World, *Player, *Character) && Finish(Player);
            }
            if (!PendingImage.IsEmpty())
            {
                if (IFileManager::Get().FileSize(*PendingImage) <= 0)
                {
                    return false;
                }
                Test.AddInfo(FString::Printf(TEXT("Recorded mounted bicycle phase at %s."), *PendingImage));
                PendingImage.Reset();
            }

            const double NextPhase = CaptureIndex == 0 ? 1.0 : 1.0 + UE_PI;
            if (bCapture && CaptureIndex < 2)
            {
                if (!AdvanceTo(NextPhase))
                {
                    return Finish(Player);
                }
                if (!FrameCapture(*World, *Player))
                {
                    return Finish(Player);
                }
                return false;
            }
            if (AdvanceTo(2.0 * UE_PI + 0.03))
            {
                CheckFreewheel();
                CheckRoadShock(*World);
            }
            return Finish(Player);
        }

    private:
        bool Prepare(UWorld& World, APlayerController& Player, ARanwarCharacter& Character)
        {
            Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/Licensed/indian_bicycle/Profile.Profile"));
            if (!Test.TestTrue(TEXT("The cooked bicycle has the authored pedal ratio and articulated fork"),
                Profile && Profile->BicycleGearRatio > 0.0 && Profile->Fork
                && Profile->BicycleDynamics.IsValid() && Profile->HasValidGeometry()))
            {
                return false;
            }
            Walker = &Character;
            WalkerStart = Character.GetActorTransform();
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                ARanwarVehicle& Candidate = **It;
                const UBoxComponent* Chassis = Cast<UBoxComponent>(Candidate.GetRootComponent());
                if (Chassis && Candidate.GetVehicleMesh()
                    && Candidate.GetVehicleMesh()->GetStaticMesh() == Profile->Body)
                {
                    Test.TestTrue(TEXT("The unoccupied bicycle uses the calibrated ride mass"),
                        FMath::IsNearlyEqual(Candidate.GetCurrentMassKg(), Profile->BicycleDynamics.DryMassKg, 0.001));
                    Parked = Candidate.GetActorTransform();
                    if (FindRoadsideDeparture(World, Character, Candidate, *Chassis))
                    {
                        Bike = &Candidate;
                        break;
                    }
                }
            }
            if (!Test.TestTrue(TEXT("The actual Ranwar bicycle mounts using the player interaction"), Bike.IsValid()))
            {
                return false;
            }
            Bike->SetActorTickEnabled(false);
            const RanwarBulletPhysics::FLoad ExpectedLoad = RanwarBicycleDynamics::Load(Profile->BicycleDynamics, true, 0.0);
            const FVector LocalCenter = Bike->GetVehicleMesh()->GetComponentTransform().InverseTransformPosition(
                Bike->GetWorldCenterOfGravity());
            Test.TestTrue(TEXT("The actual mounted bicycle uses the weighted bike and rider center for impacts"),
                FMath::IsNearlyEqual(Bike->GetCurrentMassKg(), ExpectedLoad.MassKg, 0.001)
                && LocalCenter.Equals(ExpectedLoad.CenterCm, 0.01));
            Crank = Bike->FindServicePart(TEXT("Crank"));
            Pedals[0] = Bike->FindServicePart(TEXT("PedalLeft"));
            Pedals[1] = Bike->FindServicePart(TEXT("PedalRight"));
            Fork = Cast<UStaticMeshComponent>(Bike->GetDefaultSubobjectByName(TEXT("VisualFork")));
            Front = Cast<UStaticMeshComponent>(Bike->GetDefaultSubobjectByName(TEXT("VisualFrontWheel")));
            Rear = Cast<UStaticMeshComponent>(Bike->GetDefaultSubobjectByName(TEXT("VisualRearWheel")));
            if (!Test.TestTrue(TEXT("Crank, pedals, and steering have separate cooked pivots"),
                Crank && Pedals[0] && Pedals[1] && Fork && Front && Rear
                && Pedals[0]->GetAttachParent() == Crank && Pedals[1]->GetAttachParent() == Crank
                && Front->GetAttachParent() == Fork))
            {
                return false;
            }
            const bool bMetaHuman = IsValid(Character.GetMetaHumanVisual());
            Rider = bMetaHuman ? static_cast<USkinnedMeshComponent*>(Character.GetAvatarBody())
                : Bike->FindComponentByClass<UPoseableMeshComponent>();
            FootBones[0] = bMetaHuman ? TEXT("ball_l") : TEXT("LeftToes");
            FootBones[1] = bMetaHuman ? TEXT("ball_r") : TEXT("RightToes");
            UInputComponent* Input = Bike->InputComponent;
            if (!Test.TestTrue(TEXT("The mounted rider exposes both animated shoe bones and gameplay input"),
                Rider && Rider->GetBoneIndex(FootBones[0]) != INDEX_NONE && Rider->GetBoneIndex(FootBones[1]) != INDEX_NONE
                && Input))
            {
                return false;
            }
            Throttle = Input->AxisBindings.FindByPredicate([](const FInputAxisBinding& Binding)
                { return Binding.AxisName == TEXT("MoveForward"); });
            const FInputAxisBinding* Steer = Input->AxisBindings.FindByPredicate([](const FInputAxisBinding& Binding)
                { return Binding.AxisName == TEXT("MoveRight"); });
            Brake = FindAction(*Input, TEXT("Jump"));
            ReleaseBrake = FindAction(*Input, TEXT("Jump"), IE_Released);
            if (!Test.TestTrue(TEXT("Pedaling, steering, and braking use the standard bindings"),
                Throttle && Steer && Brake && ReleaseBrake))
            {
                return false;
            }
            const FQuat Straight = Fork->GetRelativeRotation().Quaternion();
            Steer->AxisDelegate.Execute(0.7f);
            Step(0.10f);
            Test.TestTrue(TEXT("The fork and handlebars visibly steer with the front wheel"),
                Straight.AngularDistance(Fork->GetRelativeRotation().Quaternion()) > 0.1);
            Steer->AxisDelegate.Execute(0.0f);
            Step(0.10f);
            Throttle->AxisDelegate.Execute(1.0f);

            bCapture = FParse::Param(FCommandLine::Get(), TEXT("BicycleCapture")) && FApp::CanEverRender()
                && !FParse::Param(FCommandLine::Get(), TEXT("nullrhi"));
            if (bCapture)
            {
                Camera = World.SpawnActor<ACameraActor>();
                if (!Test.TestTrue(TEXT("The mounted bicycle review camera spawned"), Camera.IsValid()))
                {
                    return false;
                }
                Camera->GetCameraComponent()->SetFieldOfView(46.0f);
                Camera->GetCameraComponent()->SetConstraintAspectRatio(false);
                SavedDirectory = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("BicycleRig"));
                IFileManager::Get().MakeDirectory(*SavedDirectory, true);
                if (AHUD* HUD = Player.GetHUD())
                {
                    bShowHUD = HUD->bShowHUD;
                    HUD->bShowHUD = false;
                }
            }
            return true;
        }

        void Step(float Seconds = 1.0f / 30.0f) const
        {
            static_cast<AActor&>(*Bike).Tick(Seconds);
        }

        bool AdvanceTo(double Target)
        {
            Throttle->AxisDelegate.Execute(1.0f);
            for (int32 Index = 0; Index < 175 && CrankSweep < Target; ++Index)
            {
                const FQuat PriorCrank = Crank->GetRelativeRotation().Quaternion();
                const FQuat PriorRear = Rear->GetRelativeRotation().Quaternion();
                Step();
                CrankSweep += PriorCrank.AngularDistance(Crank->GetRelativeRotation().Quaternion());
                RearSweep += PriorRear.AngularDistance(Rear->GetRelativeRotation().Quaternion());
                ReadFootContacts(FootError);
                SpindleMidpointError = FMath::Max(SpindleMidpointError, FVector::Distance(
                    (Pedals[0]->GetComponentLocation() + Pedals[1]->GetComponentLocation()) * 0.5,
                    Crank->GetComponentLocation()));
            }
            return Test.TestTrue(TEXT("Forward propulsion advances the requested crank phase"),
                CrankSweep >= Target);
        }

        void ReadFootContacts(double (&Errors)[2])
        {
            const USceneComponent* Frame = Bike->GetVehicleMesh();
            for (int32 Side = 0; Side < 2; ++Side)
            {
                const FVector BallTarget = Pedals[Side]->GetComponentTransform().TransformPosition(
                    Profile->BicyclePedalContact) + Frame->GetUpVector() * 2.2;
                Errors[Side] = FMath::Max(Errors[Side],
                    FVector::Distance(Rider->GetBoneLocation(FootBones[Side]), BallTarget));
                PlatformTilt = FMath::Max(PlatformTilt,
                    Frame->GetComponentQuat().AngularDistance(Pedals[Side]->GetComponentQuat()));
            }
        }

        bool FrameCapture(UWorld& World, APlayerController& Player)
        {
            const FTransform Frame = Bike->GetVehicleMesh()->GetComponentTransform();
            const FVector Aim = Frame.TransformPosition(FVector(-6.0, 0.0, 84.0));
            const FVector PedalAim = Crank->GetComponentLocation();
            const AActor* RiderVisual = Walker.IsValid() ? Walker->GetMetaHumanVisual() : nullptr;
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(BicycleReview), false, Bike.Get());
            const FCollisionObjectQueryParams StaticWorld(ECC_WorldStatic);
            FVector Eye = Frame.TransformPosition(FVector(-70.0, CameraSide * 385.0, 118.0));
            for (const double Side : {CameraSide, -CameraSide})
            {
                const FVector Candidate = Frame.TransformPosition(FVector(-70.0, Side * 385.0, 118.0));
                FHitResult Hit;
                if (!World.LineTraceSingleByObjectType(Hit, Candidate, Aim, StaticWorld, Query)
                    && !World.LineTraceSingleByObjectType(Hit, Candidate, PedalAim, StaticWorld, Query))
                {
                    Eye = Candidate;
                    CameraSide = Side;
                    break;
                }
            }
            const auto IsStreetActor = [](const AActor* Actor)
            {
                return Actor && (Actor->IsA<ARanwarVehicle>() || Actor->IsA<ARanwarTrafficCar>()
                    || Actor->IsA<ARanwarAmbientPedestrian>() || Actor->IsA<ARanwarCharacter>());
            };
            for (TActorIterator<AActor> It(&World); It; ++It)
            {
                AActor* Actor = *It;
                if (Actor != Bike.Get() && Actor != Walker.Get() && Actor != RiderVisual && !Actor->IsHidden()
                    && FVector::DistSquared(Aim, Actor->GetActorLocation()) < FMath::Square(650.0)
                    && (IsStreetActor(Actor) || IsStreetActor(Actor->GetOwner())))
                {
                    // Set aside nearby foreground traffic and walkers for the inspection image only.
                    HiddenForCapture.Add(Actor);
                    Actor->SetActorHiddenInGame(true);
                }
            }
            Camera->SetActorLocationAndRotation(Eye, (Aim - Eye).Rotation());
            Player.SetViewTarget(Camera.Get());
            PendingImage = FPaths::Combine(SavedDirectory, FString::Printf(TEXT("%02d-pedal-cycle.png"), ++CaptureIndex));
            if (!Test.TestTrue(TEXT("The bicycle screenshot uses a fresh directory"),
                IFileManager::Get().FileSize(*PendingImage) < 0))
            {
                return false;
            }
            FScreenshotRequest::RequestScreenshot(PendingImage, false, false);
            return true;
        }

        void CheckFreewheel()
        {
            Test.AddInfo(FString::Printf(
                TEXT("Bicycle mount: crank %.3f rad, rear %.3f rad, left/right ball error %.2f/%.2f cm, platform tilt %.3f deg, spindle midpoint error %.2f cm."),
                CrankSweep, RearSweep, FootError[0], FootError[1], FMath::RadiansToDegrees(PlatformTilt), SpindleMidpointError));
            Test.TestTrue(TEXT("Crank cadence matches rear-wheel speed through the imported gear ratio"),
                FMath::IsNearlyEqual(RearSweep, CrankSweep * Profile->BicycleGearRatio, 0.01));
            Test.TestTrue(TEXT("Both rider feet stay on the correct pedal over a full revolution"),
                FootError[0] < 2.5 && FootError[1] < 2.5);
            Test.TestTrue(TEXT("The cranks stay opposed and the platforms stay level"),
                SpindleMidpointError < 0.5 && PlatformTilt < 0.001);
            const FQuat CrankAtCoast = Crank->GetRelativeRotation().Quaternion();
            const FQuat RearAtCoast = Rear->GetRelativeRotation().Quaternion();
            Throttle->AxisDelegate.Execute(0.0f);
            Step(0.10f);
            Test.TestTrue(TEXT("Coasting spins the wheel without moving the crank"),
                RearAtCoast.AngularDistance(Rear->GetRelativeRotation().Quaternion()) > 0.08
                && CrankAtCoast.AngularDistance(Crank->GetRelativeRotation().Quaternion()) < 0.001);
            Brake->ActionDelegate.Execute(EKeys::SpaceBar);
            for (int32 Index = 0; Index < 24 && FMath::Abs(Bike->GetSpeedKph()) > 0.05; ++Index)
            {
                Step(0.08f);
            }
            Test.TestTrue(TEXT("Braking to a stop leaves the pedals stationary"),
                FMath::Abs(Bike->GetSpeedKph()) < 0.05
                && CrankAtCoast.AngularDistance(Crank->GetRelativeRotation().Quaternion()) < 0.001);
            ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
            Throttle->AxisDelegate.Execute(-1.0f);
            Step(0.10f);
            Step(0.10f);
            Test.TestTrue(TEXT("Pushing the bicycle backward does not cycle the rider's pedals"),
                FVector::DotProduct(Bike->GetVelocity(), Bike->GetActorForwardVector()) < 0.0
                && CrankAtCoast.AngularDistance(Crank->GetRelativeRotation().Quaternion()) < 0.001);
        }

        static AActor* RoadBox(UWorld& World, const FVector& Center, const FRotator& Heading, const FVector& Extent)
        {
            AActor* Actor = World.SpawnActor<AActor>();
            if (Actor)
            {
                UBoxComponent* Box = NewObject<UBoxComponent>(Actor);
                Actor->SetRootComponent(Box);
                Box->SetBoxExtent(Extent);
                Box->SetCollisionProfileName(TEXT("BlockAll"));
                Box->SetWorldLocationAndRotation(Center, Heading);
                Box->RegisterComponent();
            }
            return Actor;
        }

        void CheckRoadShock(UWorld& World)
        {
            const FRotator Heading(0.0, Parked.Rotator().Yaw, 0.0);
            const FVector Forward = Heading.Vector();
            const FVector Deck = Parked.GetLocation() + FVector(0.0, 0.0, 6000.0);
            AActor* Track = RoadBox(World, Deck + Forward * 400.0 - FVector(0.0, 0.0, 15.0), Heading,
                FVector(600.0, 120.0, 15.0));
            if (!Test.TestNotNull(TEXT("The isolated road-shock collision surface spawned"), Track))
            {
                return;
            }
            const auto Stop = [this]()
            {
                Throttle->AxisDelegate.Execute(0.0f);
                Brake->ActionDelegate.Execute(EKeys::SpaceBar);
                for (int32 Index = 0; Index < 30 && FMath::Abs(Bike->GetSpeedKph()) > 0.02; ++Index)
                {
                    Step(0.08f);
                }
                ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
            };
            const double BumpEntry = Profile->FrontWheelPivot.X + 165.0;
            double FootDuringShock[2] = {0.0, 0.0};
            for (const double Height : {6.0, 11.0})
            {
                Stop();
                if (!Test.TestTrue(TEXT("The mounted bicycle resets to the flat collision test road"),
                    Bike->PlaceOnGround(Deck, Heading)))
                {
                    break;
                }
                Step();
                AActor* Bump = RoadBox(World, Deck + Forward * (BumpEntry + 17.0) + FVector::UpVector * (Height * 0.5),
                    Heading, FVector(17.0, 110.0, Height * 0.5));
                if (!Test.TestNotNull(TEXT("A solid measured bump is available to the wheel probes"), Bump))
                {
                    break;
                }
                const UPoseableMeshComponent* Pose = Bike->FindComponentByClass<UPoseableMeshComponent>();
                const double RestSeat = Pose->GetRelativeLocation().Z;
                const double RestFrame = Bike->GetVehicleMesh()->GetRelativeLocation().Z;
                double PeakSeat = 0.0;
                double PeakTire = 0.0;
                Throttle->AxisDelegate.Execute(1.0f);
                for (int32 Index = 0; Index < 115; ++Index)
                {
                    Step();
                    PeakSeat = FMath::Max(PeakSeat, RestSeat - Pose->GetRelativeLocation().Z);
                    PeakTire = FMath::Max(PeakTire, RestFrame - Bike->GetVehicleMesh()->GetRelativeLocation().Z);
                    ReadFootContacts(FootDuringShock);
                }
                const double Travel = FVector::DotProduct(Bike->GetActorLocation() - Deck, Forward);
                Test.AddInfo(FString::Printf(TEXT("Bicycle %.0f cm obstacle: %.1f cm travel, peak saddle %.3f cm, peak tire heave %.3f cm."),
                    Height, Travel, PeakSeat, PeakTire));
                if (Height <= Profile->BicycleDynamics.MaxCurbRiseCm)
                {
                    Test.TestTrue(TEXT("A 6 cm bump compresses the saddle and tires without stopping the bicycle"),
                        Travel > BumpEntry + 17.0 && PeakSeat > 0.1 && PeakTire > 0.1
                        && PeakSeat <= Profile->BicycleDynamics.SaddleTravelCm + 0.01
                        && PeakTire <= Profile->BicycleDynamics.TireDeflectionCm + 0.01);
                    Test.TestTrue(TEXT("The shoes track the pedals throughout the bump and saddle rebound"),
                        FootDuringShock[0] < 2.5 && FootDuringShock[1] < 2.5);
                }
                else
                {
                    Test.TestTrue(TEXT("A sharp 11 cm curb blocks the bicycle below the chassis clearance"),
                        Travel < BumpEntry - Profile->FrontWheelPivot.X + 2.0 && Bike->GetSpeedKph() < 0.15);
                }
                Bump->Destroy();
            }
            Stop();
            Bike->PlaceOnGround(Parked.GetLocation(), Parked.Rotator());
            Track->Destroy();
        }

        bool Finish(APlayerController* Player)
        {
            for (const TWeakObjectPtr<AActor>& Actor : HiddenForCapture)
            {
                if (Actor.IsValid())
                {
                    Actor->SetActorHiddenInGame(false);
                }
            }
            if (Camera.IsValid())
            {
                if (Player && Player->GetHUD())
                {
                    Player->GetHUD()->bShowHUD = bShowHUD;
                }
                Camera->Destroy();
            }
            if (Bike.IsValid())
            {
                if (Throttle)
                {
                    Throttle->AxisDelegate.Execute(0.0f);
                }
                if (Brake)
                {
                    Brake->ActionDelegate.Execute(EKeys::SpaceBar);
                    for (int32 Index = 0; Index < 26 && FMath::Abs(Bike->GetSpeedKph()) > 0.05; ++Index)
                    {
                        Step(0.08f);
                    }
                }
                Test.TestTrue(TEXT("The rider dismounts after braking"), Bike->ExitDriver());
                Bike->SetActorTransform(Parked, false, nullptr, ETeleportType::TeleportPhysics);
                Bike->SetActorTickEnabled(true);
            }
            if (Walker.IsValid())
            {
                Walker->SetActorTransform(WalkerStart, false, nullptr, ETeleportType::TeleportPhysics);
                if (Player)
                {
                    Player->SetViewTarget(Walker.Get());
                }
            }
            return true;
        }

        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 95.0;
        TWeakObjectPtr<ARanwarVehicle> Bike;
        TWeakObjectPtr<ARanwarCharacter> Walker;
        TWeakObjectPtr<ACameraActor> Camera;
        const URanwarVehicleVisualProfile* Profile = nullptr;
        UStaticMeshComponent* Crank = nullptr;
        UStaticMeshComponent* Pedals[2] = {nullptr, nullptr};
        UStaticMeshComponent* Fork = nullptr;
        UStaticMeshComponent* Front = nullptr;
        UStaticMeshComponent* Rear = nullptr;
        const USkinnedMeshComponent* Rider = nullptr;
        FName FootBones[2];
        const FInputAxisBinding* Throttle = nullptr;
        const FInputActionBinding* Brake = nullptr;
        const FInputActionBinding* ReleaseBrake = nullptr;
        FTransform Parked;
        FTransform WalkerStart;
        double CrankSweep = 0.0;
        double RearSweep = 0.0;
        double PlatformTilt = 0.0;
        double SpindleMidpointError = 0.0;
        double FootError[2] = {0.0, 0.0};
        bool bCapture = false;
        bool bShowHUD = true;
        TArray<TWeakObjectPtr<AActor>> HiddenForCapture;
        double CameraSide = -1.0;
        int32 CaptureIndex = 0;
        FString SavedDirectory;
        FString PendingImage;
    };

    class FCheckBulletGameplay final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckBulletGameplay(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = BulletGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!Walker || Walker->GetCharacterMovement()->IsFalling())
            {
                if (FPlatformTime::Seconds() < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("RanwarV1 did not produce a local walker for the startup Bullet test."));
                return true;
            }

            for (TActorIterator<ARanwarVehicle> It(World); It; ++It)
            {
                ARanwarVehicle& Bike = **It;
                if (!Bike.ActorHasTag(TEXT("RanwarArrivalLoanMotorcycle"))
                    || Bike.GetVehicleName().ToString() != TEXT("Royal Enfield Bullet 350"))
                {
                    continue;
                }
                const UBoxComponent* Chassis = Cast<UBoxComponent>(Bike.GetRootComponent());
                if (Test.TestTrue(TEXT("Omkar can board the actual startup Bullet on clear local pavement"),
                    Chassis && FindClearDeparture(*World, *Walker, Bike, *Chassis)))
                {
                    CheckMountedBullet(Test, Bike);
                    Test.TestTrue(TEXT("Omkar can leave the test ride after stopping"), Bike.ExitDriver());
                }
                return true;
            }
            if (FPlatformTime::Seconds() < Deadline)
            {
                return false;
            }
            Test.AddError(TEXT("The map did not spawn the authored Royal Enfield Bullet 350."));
            return true;
        }

    private:
        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 90.0;
    };

    void CheckMountedFourWheeler(FAutomationTestBase& Test, ARanwarVehicle& Car, const URanwarVehicleVisualProfile& Profile)
    {
        const FRanwarBulletPhysicsProfile& Load = Profile.RoadLoad;
        const FRanwarBulletInstrumentProfile& Art = Profile.RoadInstruments;
        URanwarBulletInstruments* Instruments = Car.FindComponentByClass<URanwarBulletInstruments>();
        const UInputComponent* Input = Car.InputComponent;
        UStaticMeshComponent* Body = Car.GetVehicleMesh();
        if (!Test.TestTrue(TEXT("The mounted four-wheeler has a working instrument cluster and verified load data"),
            Instruments && Input && Body && Car.HasDrivingInstruments() && Load.IsValid()
            && Body->GetStaticMesh() == Profile.Body))
        {
            return;
        }
        const FInputAxisBinding* Throttle = Input->AxisBindings.FindByPredicate(
            [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveForward"); });
        const FInputAxisBinding* Steering = Input->AxisBindings.FindByPredicate(
            [](const FInputAxisBinding& Binding) { return Binding.AxisName == TEXT("MoveRight"); });
        const FInputActionBinding* Brake = FindAction(*Input, TEXT("Jump"));
        const FInputActionBinding* ReleaseBrake = FindAction(*Input, TEXT("Jump"), IE_Released);
        const FInputActionBinding* Refill = FindAction(*Input, TEXT("RefuelMotorcycle"));
        if (!Test.TestTrue(TEXT("Normal driving inputs can steer, brake, and refuel the mounted car"),
            Throttle && Steering && Brake && ReleaseBrake && Refill))
        {
            return;
        }

        TInlineComponentArray<UStaticMeshComponent*> Meshes(&Car);
        const auto Wheels = Meshes.FilterByPredicate([Body, &Profile](const UStaticMeshComponent* Mesh)
        {
            return Mesh->GetAttachParent() == Body && Profile.RoadWheelMeshes.Contains(Mesh->GetStaticMesh());
        });
        TInlineComponentArray<USceneComponent*> Cluster(&Car);
        const auto FindInstrument = [&Cluster, Body](const TCHAR* Tag)
        {
            USceneComponent* const* Match = Cluster.FindByPredicate([Tag, Body](const USceneComponent* Part)
            {
                return Part->GetAttachParent() == Body && Part->ComponentHasTag(Tag);
            });
            return Match ? *Match : nullptr;
        };
        USceneComponent* SpeedNeedle = FindInstrument(TEXT("RanwarSpeedNeedle"));
        USceneComponent* FuelNeedle = FindInstrument(TEXT("RanwarFuelNeedle"));
        const UTextRenderComponent* SpeedText = Cast<UTextRenderComponent>(FindInstrument(TEXT("RanwarDigitalSpeed")));
        const UTextRenderComponent* FuelText = Cast<UTextRenderComponent>(FindInstrument(TEXT("RanwarDigitalFuel")));
        if (!Test.TestTrue(TEXT("Four authored wheels and the physical speed and fuel indicators are mounted"),
            Wheels.Num() == 4 && (SpeedNeedle || SpeedText) && (FuelNeedle || FuelText)))
        {
            return;
        }
        const FTransform FullFuel = FuelNeedle ? FuelNeedle->GetRelativeTransform() : FTransform::Identity;
        const double FullMass = Load.DryMassKg + Load.RiderMassKg + Load.FuelCapacityLitres * Load.FuelDensityKgPerLitre;
        const FVector FullCenter = (Load.DryCenterCm * Load.DryMassKg + Load.RiderCenterCm * Load.RiderMassKg
            + Load.FuelCenterFullCm * (Load.FuelCapacityLitres * Load.FuelDensityKgPerLitre)) / FullMass;
        Test.TestTrue(TEXT("The full tank shows the specified capacity and changes the vehicle mass and center of gravity"),
            FMath::IsNearlyEqual(Car.GetCurrentMassKg(), FullMass, 0.01)
            && Car.GetWorldCenterOfGravity().Equals(Body->GetComponentTransform().TransformPosition(FullCenter), 0.01)
            && Car.GetFuelLitres() == Load.FuelCapacityLitres && (!FuelText || FuelText->Text.ToString() == TEXT("100%")));

        const double OdometerUnits = Art.OdometerUnitsPerKilometre == 1 ? 1.0 : 10.0;
        Instruments->Advance(0.0, 1.0, 100000.0 / OdometerUnits - 100.0, false);
        const FVector Start = Car.GetActorLocation();
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 80 && FVector::Dist2D(Start, Car.GetActorLocation()) < 165.0; ++Step)
        {
            static_cast<AActor&>(Car).Tick(0.05f);
        }
        const double MetresDriven = FVector::Dist2D(Start, Car.GetActorLocation()) * 0.01;
        Test.TestTrue(TEXT("The measured road motion powers the speedometer and odometer and consumes fuel"),
            MetresDriven >= 1.65 && Car.GetInstrumentSpeedKph() > 2.0 && Car.GetFuelLitres() < Load.FuelCapacityLitres
            && FMath::IsNearlyEqual(Car.GetOdometerKm(), 1.0 / OdometerUnits) && !Car.CanRefuel());
        for (const UStaticMeshComponent* Wheel : Wheels)
        {
            const int32 Index = Profile.RoadWheelPivots.IndexOfByPredicate([Wheel](const FVector& Pivot)
            {
                return Pivot.Equals(Wheel->GetRelativeLocation(), 0.01);
            });
            Test.TestTrue(TEXT("Wheel spin matches physical travel divided by the corresponding loaded tyre radius"),
                Profile.RoadWheelRadii.IsValidIndex(Index)
                && FQuat(FVector::RightVector, MetresDriven * 100.0 / Profile.RoadWheelRadii[Index])
                    .AngularDistance(Wheel->GetRelativeRotation().Quaternion()) < 0.05);
        }
        if (SpeedNeedle)
        {
            const double SpeedFraction = FMath::Clamp(Car.GetInstrumentSpeedKph() / Art.MaxSpeedKph, 0.0, 1.0);
            Test.TestTrue(TEXT("The analogue speed needle follows the same value as the HUD"),
                Art.NeedleTravelCm.IsNearlyZero()
                ? FQuat(Art.NeedleAxis, FMath::DegreesToRadians(Art.NeedleSweepDegrees * SpeedFraction))
                    .AngularDistance(SpeedNeedle->GetRelativeRotation().Quaternion()) < 0.01
                : SpeedNeedle->GetRelativeLocation().Equals(Art.NeedleCenter + Art.NeedleTravelCm * SpeedFraction, 0.01));
        }
        if (SpeedText)
        {
            Test.TestEqual(TEXT("The digital speed matches the HUD"),
                SpeedText->Text.ToString(), FString::FromInt(FMath::RoundToInt(Car.GetInstrumentSpeedKph())));
        }

        Steering->AxisDelegate.Execute(0.22f);
        for (int32 Step = 0; Step < 7; ++Step)
        {
            static_cast<AActor&>(Car).Tick(0.05f);
        }
        for (const UStaticMeshComponent* Wheel : Wheels)
        {
            const bool bFront = Wheel->GetRelativeLocation().X > Load.DryCenterCm.X;
            const double SteeringTravel = FMath::Abs(Wheel->GetRelativeRotation().Quaternion().GetRightVector().X);
            Test.TestTrue(TEXT("The two front wheels steer while the rear pair keeps its alignment"),
                bFront ? SteeringTravel > 0.01 : SteeringTravel < 0.01);
        }
        Steering->AxisDelegate.Execute(0.0f);
        Throttle->AxisDelegate.Execute(0.0f);
        Brake->ActionDelegate.Execute(EKeys::SpaceBar);
        for (int32 Step = 0; Step < 60 && Car.GetSpeedKph() >= 0.1; ++Step)
        {
            static_cast<AActor&>(Car).Tick(0.05f);
        }

        const double SavedDistance = Car.GetOdometerKm();
        Instruments->Advance(3600.0 * (Load.FuelCapacityLitres / Art.IdleLitresPerHour + 1.0), 0.0, 0.0, true);
        const double EmptyMass = Load.DryMassKg + Load.RiderMassKg;
        const FVector EmptyCenter = (Load.DryCenterCm * Load.DryMassKg + Load.RiderCenterCm * Load.RiderMassKg) / EmptyMass;
        Test.TestTrue(TEXT("The empty gauge removes the fuel load and moves the center of gravity"),
            Car.GetFuelLitres() == 0.0 && FMath::IsNearlyEqual(Car.GetCurrentMassKg(), EmptyMass, 0.01)
            && Car.GetWorldCenterOfGravity().Equals(Body->GetComponentTransform().TransformPosition(EmptyCenter), 0.01)
            && (!FuelNeedle || !FuelNeedle->GetRelativeTransform().Equals(FullFuel, 0.01))
            && (!FuelText || FuelText->Text.ToString() == TEXT("0%")));
        ReleaseBrake->ActionDelegate.Execute(EKeys::SpaceBar);
        const FVector EmptyStop = Car.GetActorLocation();
        Throttle->AxisDelegate.Execute(1.0f);
        for (int32 Step = 0; Step < 20; ++Step)
        {
            static_cast<AActor&>(Car).Tick(0.05f);
        }
        Test.TestTrue(TEXT("The dry tank prevents propulsion"), Car.GetActorLocation().Equals(EmptyStop, 2.0));
        Throttle->AxisDelegate.Execute(0.0f);
        Refill->ActionDelegate.Execute(EKeys::G);
        Test.TestTrue(TEXT("The normal refill control restores the same full gauge, load and retained odometer"),
            Car.GetFuelLitres() == Load.FuelCapacityLitres && Car.GetOdometerKm() == SavedDistance
            && FMath::IsNearlyEqual(Car.GetCurrentMassKg(), FullMass, 0.01)
            && (!FuelNeedle || FuelNeedle->GetRelativeTransform().Equals(FullFuel, 0.01))
            && (!FuelText || FuelText->Text.ToString() == TEXT("100%")));
    }

    class FCheckFourWheelerGameplay final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckFourWheelerGameplay(FAutomationTestBase& InTest) : Test(InTest) {}

        bool Update() override
        {
            UWorld* World = BulletGameWorld();
            APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
            ARanwarCharacter* Walker = Player ? Cast<ARanwarCharacter>(Player->GetPawn()) : nullptr;
            if (!Walker || Walker->GetCharacterMovement()->IsFalling())
            {
                if (FPlatformTime::Seconds() < Deadline)
                {
                    return false;
                }
                Test.AddError(TEXT("RanwarV1 did not produce a local walker for the four-wheeler test."));
                return true;
            }

            constexpr const TCHAR* Ids[] = {TEXT("wagonr_taxi"), TEXT("mahindra_thar"), TEXT("hindustan_ambassador"),
                TEXT("tata_nano"), TEXT("premier_padmini_taxi"), TEXT("ertiga_tour_m"), TEXT("tata_ace_gold")};
            const TCHAR* Id = Ids[NextModel];
            const FString Path = FString::Printf(TEXT("/Game/Ranwar/Vehicles/Licensed/%s/Profile.Profile"), Id);
            URanwarVehicleVisualProfile* Profile = LoadObject<URanwarVehicleVisualProfile>(nullptr, *Path);
            if (Test.TestNotNull(FString::Printf(TEXT("%s has its cooked profile"), Id), Profile))
            {
                CheckVehicle(*World, *Walker, *Profile, NextModel == 0);
            }
            return ++NextModel >= UE_ARRAY_COUNT(Ids);
        }

    private:
        void CheckVehicle(UWorld& World, ARanwarCharacter& Walker, URanwarVehicleVisualProfile& Profile, bool bStock)
        {
            FActorSpawnParameters Params;
            Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            ARanwarVehicle* Taxi = nullptr;
            TArray<FTransform> Bays;
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                if (It->HasFareMeter() && It->GetVehicleMesh() && It->GetVehicleMesh()->GetStaticMesh()
                    && It->GetVehicleMesh()->GetStaticMesh()->GetOutermost()->GetName().Contains(TEXT("/wagonr_taxi/")))
                {
                    Taxi = *It;
                    Bays.Insert(It->GetActorTransform(), 0);
                }
                else if (It->ActorHasTag(TEXT("RanwarArrivalLoanMotorcycle")))
                {
                    Bays.Add(It->GetActorTransform());
                }
            }
            if (!Test.TestNotNull(TEXT("The playable map spawns the rigged stock WagonR with the existing fare meter"), Taxi))
            {
                return;
            }
            ARanwarVehicle* Car = bStock ? Taxi : World.SpawnActor<ARanwarVehicle>(
                ARanwarVehicle::StaticClass(), Bays[0], Params);
            if (!Test.TestNotNull(TEXT("The road vehicle spawns for the test"), Car))
            {
                return;
            }
            const FTransform Parked = Car->GetActorTransform();
            if (!bStock)
            {
                Car->SetVehicleKind(ERanwarVehicleKind::Hatchback, &Profile);
                Taxi->SetActorEnableCollision(false);
            }
            bool bEntered = false;
            if (const UBoxComponent* Chassis = Cast<UBoxComponent>(Car->GetRootComponent()))
            {
                for (const FTransform& Bay : Bays)
                {
                    Car->SetActorTransform(Bay, false, nullptr, ETeleportType::TeleportPhysics);
                    if (FindClearDeparture(World, Walker, *Car, *Chassis))
                    {
                        bEntered = true;
                        break;
                    }
                }
            }
            if (Test.TestTrue(TEXT("The car can be boarded from a clear road in the playable map"), bEntered))
            {
                if (bStock)
                {
                    Test.TestTrue(TEXT("The rigged WagonR keeps its native cabin fare meter and windshield wipers"),
                        Car->HasFareMeter() && Car->HasWindshieldWipers());
                }
                CheckMountedFourWheeler(Test, *Car, Profile);
                Test.TestTrue(TEXT("The driver can leave after the road test"), Car->ExitDriver());
            }
            if (bStock)
            {
                Car->SetActorTransform(Parked, false, nullptr, ETeleportType::TeleportPhysics);
            }
            else
            {
                Car->Destroy();
                Taxi->SetActorEnableCollision(true);
            }
        }

        FAutomationTestBase& Test;
        const double Deadline = FPlatformTime::Seconds() + 90.0;
        uint32 NextModel = 0;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBulletGameplay, "AamchiMumbai.Ranwar.BulletGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

static bool HasScratchRideProfile()
{
    FString UserDir;
    FParse::Value(FCommandLine::Get(), TEXT("UserDir="), UserDir);
    return GEngine && !UserDir.IsEmpty() && !FPaths::IsRelative(UserDir)
        && FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()), UserDir)
        && !UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress0"), 0)
        && !UGameplayStatics::DoesSaveGameExist(TEXT("RanwarProgress1"), 0);
}

bool FRanwarBulletGameplay::RunTest(const FString&)
{
    if (!HasScratchRideProfile())
    {
        AddError(TEXT("Run the Bullet ride on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckBulletGameplay(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarTwoWheelerGameplay, "AamchiMumbai.Ranwar.TwoWheelerGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarTwoWheelerGameplay::RunTest(const FString&)
{
    if (!HasScratchRideProfile())
    {
        AddError(TEXT("Run the roadside rides on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckTwoWheelerGameplay(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarChetakGameplay, "AamchiMumbai.Ranwar.ChetakGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarChetakGameplay::RunTest(const FString&)
{
    if (!HasScratchRideProfile())
    {
        AddError(TEXT("Run the Chetak ride on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckTwoWheelerGameplay(*this, true));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarBicycleGameplay, "AamchiMumbai.Ranwar.BicycleGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarBicycleGameplay::RunTest(const FString&)
{
    if (!HasScratchRideProfile())
    {
        AddError(TEXT("Run the bicycle ride on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckBicycleGameplay(*this));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarFourWheelerGameplay, "AamchiMumbai.Ranwar.FourWheelerGameplay",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarFourWheelerGameplay::RunTest(const FString&)
{
    if (!HasScratchRideProfile())
    {
        AddError(TEXT("Run the road tests on RanwarV1 with -UserDir pointing to a fresh absolute scratch directory."));
        return false;
    }
    ADD_LATENT_AUTOMATION_COMMAND(FCheckFourWheelerGameplay(*this));
    return true;
}

#endif

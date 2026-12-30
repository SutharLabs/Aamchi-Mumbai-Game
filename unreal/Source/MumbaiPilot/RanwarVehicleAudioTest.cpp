#if WITH_DEV_AUTOMATION_TESTS

#include "RanwarAudio.h"
#include "RanwarVehicle.h"
#include "Audio.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"

namespace
{
    using EVoice = ERanwarVehicleVoice;

    TArray<uint8> Render(URanwarEngineSoundWave& Wave, float Kph, float Load, int32 Blocks)
    {
        constexpr int32 SamplesPerBlock = 1024;
        uint8 Buffer[SamplesPerBlock * sizeof(int16)];
        TArray<uint8> Data;
        Data.Reserve(sizeof(Buffer) * Blocks);
        Wave.SetOperatingPoint(Kph, Load);
        for (int32 Index = 0; Index < Blocks; ++Index)
        {
            const int32 Written = Wave.GeneratePCMData(Buffer, SamplesPerBlock);
            if (Written > 0)
            {
                Data.Append(Buffer, Written);
            }
        }
        return Data;
    }

    TArray<uint8> RenderFromRest(EVoice Voice, float Kph, float Load, int32 Blocks)
    {
        URanwarEngineSoundWave* Wave = NewObject<URanwarEngineSoundWave>();
        Wave->Initialize(Voice);
        return Render(*Wave, Kph, Load, Blocks);
    }

    double PcmSample(const TArray<uint8>& Data, int32 Offset)
    {
        return static_cast<int16>(Data[Offset] | (static_cast<uint16>(Data[Offset + 1]) << 8)) / 32768.0;
    }

    double Energy(const TArray<uint8>& Data)
    {
        double Sum = 0.0;
        for (int32 Index = 0; Index + 1 < Data.Num(); Index += 2)
        {
            Sum += FMath::Square(PcmSample(Data, Index));
        }
        return FMath::Sqrt(2.0 * Sum / FMath::Max(1, Data.Num()));
    }

    double FiringCycleAgreement(const TArray<uint8>& Data, float Rpm)
    {
        const int32 CycleBytes = 2 * FMath::RoundToInt(24000.0f * 120.0f / Rpm);
        double Shared = 0.0;
        double FirstEnergy = 0.0;
        double SecondEnergy = 0.0;
        // Skip the throttle transient. At steady RPM successive exhaust pulses should agree.
        for (int32 Index = (Data.Num() / 4) * 2; Index + CycleBytes + 1 < Data.Num(); Index += 2)
        {
            const double First = PcmSample(Data, Index);
            const double Second = PcmSample(Data, Index + CycleBytes);
            Shared += First * Second;
            FirstEnergy += FMath::Square(First);
            SecondEnergy += FMath::Square(Second);
        }
        return Shared / FMath::Sqrt(FMath::Max(1e-12, FirstEnergy * SecondEnergy));
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarVehicleAudioTest, "AamchiMumbai.Ranwar.VehicleAudio",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarVehicleAudioTest::RunTest(const FString& Parameters)
{
    TSet<uint32> DrivenSignatures;
    for (int32 Index = 0; Index < static_cast<int32>(EVoice::Count); ++Index)
    {
        const EVoice Voice = static_cast<EVoice>(Index);
        // Starting each render at the same phase and noise seed isolates the input controls.
        const TArray<uint8> Idle = RenderFromRest(Voice, 0, 0, 9);
        const TArray<uint8> Rolling = RenderFromRest(Voice, 18, .23f, 11);
        const TArray<uint8> Fast = RenderFromRest(Voice, 55, .23f, 11);
        const TArray<uint8> Driven = RenderFromRest(Voice, 55, .8f, 11);
        const FString Name = FString::Printf(TEXT("Vehicle voice %d"), Index);
        TestTrue(Name + TEXT(" generates all requested samples"), Idle.Num() == 9 * 2048
            && Rolling.Num() == 11 * 2048 && Fast.Num() == 11 * 2048 && Driven.Num() == 11 * 2048);
        const bool bSilentAtRest = Voice == EVoice::Bicycle || Voice == EVoice::BestElectric;
        TestTrue(Name + TEXT(" has an appropriate idle"), bSilentAtRest ? Energy(Idle) < 0.00001 : Energy(Idle) > 0.003);
        TestTrue(Name + TEXT(" is audible under load"), Energy(Driven) > 0.004);
        TestTrue(Name + TEXT(" responds to speed at constant load"), Rolling != Fast);
        TestTrue(Name + TEXT(" responds to load at constant speed"), Fast != Driven);
        const uint32 Signature = FCrc::MemCrc32(Driven.GetData(), Driven.Num());
        TestFalse(Name + TEXT(" shares another model's driving PCM"), DrivenSignatures.Contains(Signature));
        DrivenSignatures.Add(Signature);
        AddInfo(FString::Printf(TEXT("%s idle/rolling/driving RMS %.4f / %.4f / %.4f, driving PCM %08x"),
            *Name, Energy(Idle), Energy(Rolling), Energy(Driven), Signature));
    }
    for (const EVoice Voice : { EVoice::BestElectric, EVoice::BestDiesel, EVoice::Thar,
        EVoice::Chetak, EVoice::Classic, EVoice::Bullet, EVoice::Rx100, EVoice::Activa, EVoice::Bajaj })
    {
        URanwarEngineSoundWave* Wave = NewObject<URanwarEngineSoundWave>();
        Wave->Initialize(Voice);
        TestTrue(FString::Printf(TEXT("Recorded engine layer staged for voice %d"), static_cast<int32>(Voice)),
            Wave->HasDriveRecordings());
    }

    struct FProfileCase
    {
        const TCHAR* Object;
        ERanwarVehicleKind Family;
        EVoice Voice;
        bool bLicensedFleet = false;
    };
    const FProfileCase Profiles[] = {
        { TEXT("/Game/Ranwar/Vehicles/Activa6GProfile.Activa6GProfile"), ERanwarVehicleKind::Scooter, EVoice::Activa },
        { TEXT("/Game/Ranwar/Vehicles/TevyDeliveryScooter/Profile.Profile"), ERanwarVehicleKind::Scooter, EVoice::Tevy },
        { TEXT("/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001/Profile.Profile"), ERanwarVehicleKind::Scooter, EVoice::Chetak },
        { TEXT("/Game/Ranwar/Vehicles/Licensed/royal_enfield_bullet_350/Profile.Profile"), ERanwarVehicleKind::Motorcycle, EVoice::Bullet, true },
        { TEXT("/Game/Ranwar/Vehicles/Licensed/yamaha_rx100/Profile.Profile"), ERanwarVehicleKind::Motorcycle, EVoice::Rx100, true },
        { TEXT("/Game/Ranwar/Vehicles/Licensed/premier_padmini_taxi/Profile.Profile"), ERanwarVehicleKind::Hatchback, EVoice::Padmini, true },
        { TEXT("/Game/Ranwar/Vehicles/Licensed/best_electric_ac_bus/Profile.Profile"), ERanwarVehicleKind::BestBus, EVoice::BestElectric, true },
        { TEXT("/Game/Ranwar/Vehicles/Licensed/mahindra_thar/Profile.Profile"), ERanwarVehicleKind::Hatchback, EVoice::Thar, true },
    };
    const bool bDistrictSmoke = FParse::Param(FCommandLine::Get(), TEXT("RanwarV1Smoke"));
    const bool bRequireFleet = bDistrictSmoke
        && FPackageName::DoesPackageExist(TEXT("/Game/Ranwar/Vehicles/Licensed/VehicleFleet"));
    for (const FProfileCase& Profile : Profiles)
    {
        const bool bRequired = (bDistrictSmoke && Profile.Voice == EVoice::Activa)
            || (bRequireFleet && Profile.bLicensedFleet);
        const bool bPresent = FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(Profile.Object)));
        if (bRequired && !bPresent)
        {
            AddError(FString::Printf(TEXT("Required cooked Ranwar audio profile is missing: %s"), Profile.Object));
        }
        if (bPresent)
        {
            const URanwarVehicleVisualProfile* Asset = LoadObject<URanwarVehicleVisualProfile>(nullptr, Profile.Object);
            TestTrue(Profile.Object, Asset && RanwarAudio::ResolveVehicleVoice(Profile.Family, Asset) == Profile.Voice);
        }
    }
    TestTrue(TEXT("Attached BEST double-decker uses the double-decker voice"),
        RanwarAudio::ResolveVehicleVoice(ERanwarVehicleKind::BestBus, nullptr, true) == EVoice::BestDoubleDecker);

    URanwarEngineSoundWave* Bullet = NewObject<URanwarEngineSoundWave>();
    Bullet->Initialize(EVoice::Bullet);
    TestTrue(TEXT("Bullet layers include a separate fast exhaust recording"), !Bullet->HighRecording.IsEmpty());
    Bullet->SetOperatingPoint(0, 0);
    TestEqual(TEXT("Bullet settled idle"), Bullet->RequestedRevs.Load(), 1000.0f);
    Bullet->SetOperatingPoint(34, .90f);
    const float FirstGearRpm = Bullet->RequestedRevs.Load();
    TestEqual(TEXT("Bullet pulls through first before its shift point"), Bullet->RequestedGear.Load(), 0);
    Bullet->SetOperatingPoint(35, .90f);
    TestEqual(TEXT("Bullet upshifts into second"), Bullet->RequestedGear.Load(), 1);
    TestTrue(TEXT("Bullet drops RPM when it shifts up under acceleration"),
        FirstGearRpm - Bullet->RequestedRevs.Load() > 1300.0f);
    Bullet->SetOperatingPoint(55, .90f);
    const int32 GearBeforeLift = Bullet->RequestedGear.Load();
    const float RevsBeforeLift = Bullet->RequestedRevs.Load();
    Bullet->SetOperatingPoint(55, 0);
    TestEqual(TEXT("Lifting the throttle in third does not trigger an upshift"),
        Bullet->RequestedGear.Load(), GearBeforeLift);
    TestEqual(TEXT("Bullet keeps its firing cadence when the rider first lifts off"),
        Bullet->RequestedRevs.Load(), RevsBeforeLift);
    Bullet->SetOperatingPoint(90, .90f);
    TestEqual(TEXT("Bullet reaches fifth in a high-speed pull"), Bullet->RequestedGear.Load(), 4);
    const float FifthGearRpm = Bullet->RequestedRevs.Load();
    TestTrue(TEXT("Bullet fifth gear RPM follows rear-wheel speed through the UCE reductions"),
        FMath::IsNearlyEqual(FifthGearRpm, 4127.0f, 12.0f));
    Bullet->SetOperatingPoint(90, 0);
    TestEqual(TEXT("Bullet stays coupled at speed with the throttle closed"), Bullet->RequestedRevs.Load(), FifthGearRpm);
    const TArray<uint8> FastCoastAudio = Render(*Bullet, 90, 0, 32);
    const double FastCoast = Energy(FastCoastAudio);
    const TArray<uint8> FastPullAudio = Render(*Bullet, 90, .86f, 24);
    const double FastPull = Energy(FastPullAudio);
    const double CoastAgreement = FiringCycleAgreement(FastCoastAudio, FifthGearRpm);
    const double PullAgreement = FiringCycleAgreement(FastPullAudio, FifthGearRpm);
    TestTrue(TEXT("Bullet fast exhaust is substantially quieter on overrun"), FastCoast * 1.35 < FastPull);
    TestTrue(TEXT("Bullet exhaust stays coherent at steady speed without a broadband hiss"),
        FMath::Min(CoastAgreement, PullAgreement) > .998);
    Bullet->SetOperatingPoint(20, 0);
    TestTrue(TEXT("Bullet downshifts as speed falls"), Bullet->RequestedGear.Load() < 4);
    AddInfo(FString::Printf(TEXT("Bullet fifth at 90 km/h: %.0f RPM, coast/pull RMS %.4f / %.4f, pulse agreement %.4f / %.4f"),
        FifthGearRpm, FastCoast, FastPull, CoastAgreement, PullAgreement));

    URanwarEngineSoundWave* WagonR = NewObject<URanwarEngineSoundWave>();
    WagonR->Initialize(EVoice::WagonR);
    WagonR->SetOperatingPoint(40, .8f);
    const float WagonRRevs = WagonR->RequestedRevs.Load();
    const int32 WagonRGear = WagonR->RequestedGear.Load();
    WagonR->SetOperatingPoint(40, .28f);
    TestEqual(TEXT("WagonR holds its selected gear on a small reduction in throttle"),
        WagonR->RequestedGear.Load(), WagonRGear);
    TestTrue(TEXT("Geared voices keep the same pitch when throttle changes in a locked gear"),
        FMath::IsNearlyEqual(WagonR->RequestedRevs.Load(), WagonRRevs, .05f));

    FString PreviewPath;
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarVehicleAudioPreview="), PreviewPath))
    {
        const EVoice ReviewOrder[] = { EVoice::Activa, EVoice::Chetak, EVoice::Bullet, EVoice::Rx100,
            EVoice::WagonR, EVoice::Padmini, EVoice::Thar, EVoice::BestElectric, EVoice::Bicycle };
        TArray<uint8> Preview;
        for (const EVoice Voice : ReviewOrder)
        {
            URanwarEngineSoundWave* Wave = NewObject<URanwarEngineSoundWave>();
            Wave->Initialize(Voice);
            Preview.Append(Render(*Wave, 0, 0, 10));
            Preview.Append(Render(*Wave, 16, .36f, 13));
            Preview.Append(Render(*Wave, 47, .77f, 13));
            Preview.AddZeroed(4800);
        }
        TArray<uint8> Wav;
        SerializeWaveFile(Wav, Preview.GetData(), Preview.Num(), 1, 24000);
        TestTrue(TEXT("Write the requested PCM preview"), FFileHelper::SaveArrayToFile(Wav, *PreviewPath));
    }
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarElectricBusAudioPreview="), PreviewPath))
    {
        URanwarEngineSoundWave* Bus = NewObject<URanwarEngineSoundWave>();
        Bus->Initialize(EVoice::BestElectric);
        TArray<uint8> Preview = Render(*Bus, 0, 0, 18);
        for (int32 Step = 1; Step <= 26; ++Step)
        {
            Preview.Append(Render(*Bus, Step * 1.65f, .80f, 4));
        }
        Preview.Append(Render(*Bus, 43, .20f, 32));
        for (int32 Step = 25; Step >= 0; --Step)
        {
            Preview.Append(Render(*Bus, Step * 1.65f, 0.0f, 4));
        }
        Preview.Append(Render(*Bus, 0, 0, 12));
        TArray<uint8> Wav;
        SerializeWaveFile(Wav, Preview.GetData(), Preview.Num(), 1, 24000);
        TestTrue(TEXT("Write the requested electric bus preview"), FFileHelper::SaveArrayToFile(Wav, *PreviewPath));
    }
    if (FParse::Value(FCommandLine::Get(), TEXT("RanwarBulletAudioPreview="), PreviewPath))
    {
        URanwarEngineSoundWave* Ride = NewObject<URanwarEngineSoundWave>();
        Ride->Initialize(EVoice::Bullet);
        TArray<uint8> Preview = Render(*Ride, 0, 0, 25);
        for (int32 Kph = 0; Kph <= 90; ++Kph)
        {
            Preview.Append(Render(*Ride, static_cast<float>(Kph), .91f, Kph < 55 ? 2 : 3));
        }
        Preview.Append(Render(*Ride, 90, .28f, 28));
        for (int32 Kph = 89; Kph >= 0; --Kph)
        {
            Preview.Append(Render(*Ride, static_cast<float>(Kph), 0.0f, 2));
        }
        Preview.Append(Render(*Ride, 0, 0, 23));
        TArray<uint8> Wav;
        SerializeWaveFile(Wav, Preview.GetData(), Preview.Num(), 1, 24000);
        TestTrue(TEXT("Write the requested Bullet acceleration and coast preview"),
            FFileHelper::SaveArrayToFile(Wav, *PreviewPath));
    }
    return true;
}

#endif

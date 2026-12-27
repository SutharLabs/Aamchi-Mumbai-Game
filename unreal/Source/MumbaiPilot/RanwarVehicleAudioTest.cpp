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

    double Energy(const TArray<uint8>& Data)
    {
        double Sum = 0.0;
        for (int32 Index = 0; Index + 1 < Data.Num(); Index += 2)
        {
            const int16 Sample = static_cast<int16>(Data[Index] | (static_cast<uint16>(Data[Index + 1]) << 8));
            Sum += FMath::Square(static_cast<double>(Sample) / 32768.0);
        }
        return FMath::Sqrt(2.0 * Sum / FMath::Max(1, Data.Num()));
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
    return true;
}

#endif

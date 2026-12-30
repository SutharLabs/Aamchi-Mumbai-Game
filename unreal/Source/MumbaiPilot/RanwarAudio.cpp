#include "RanwarAudio.h"

#include "RanwarVehicle.h"
#include "Audio.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"
#include "TimerManager.h"
#include "UObject/UObjectGlobals.h"

namespace
{
    constexpr int32 RanwarSampleRate = 24000;
    constexpr int32 EnfieldCycleSamples = 512;
    constexpr float TwoPi = 6.28318531f;

    struct FHornVoice
    {
        float HornLow;
        float HornHigh;
    };

    enum class EDriveSound : uint8 { Geared, Continuous, Electric, Bicycle };

    struct FEngineVoice
    {
        EDriveSound Drive;
        const TCHAR* Recording;
        float IdleHzOrRpm;
        float MaximumHzOrRpm;
        float FirstGearKph;
        float RoadReferenceKph;
        int32 Gears;
        int32 Cylinders;
        float CrankTurns;
        float ExhaustBody;
        float Attack;
        float Unevenness;
        float RecordedIdleRpm = 0;
        float RecordedLoadRpm = 0;
        float RecordedHighRpm = 0;
        float RecordingBlend = .46f;
    };

    using EVoice = ERanwarVehicleVoice;
    using EDrive = EDriveSound;

    // These are acoustic tuning values. The movement controllers retain ownership of the powertrain.
    constexpr FEngineVoice EngineVoices[] = {
        // Drive             Texture         Idle  Upper First  Road Gears Cyl Turns  Body  Attack Uneven
        { EDrive::Geared,     TEXT("hatchback"), 830,  6100, 24,   82,  5,    4,  2,    .53f, .31f, .04f }, // Generic hatchback
        { EDrive::Geared,     TEXT("rickshaw"), 1250,  5150, 18,   50,  4,    1,  2,    .44f, .58f, .17f }, // Passenger rickshaw
        { EDrive::Geared,     TEXT("rickshaw"), 1130,  4850, 14,   48,  4,    1,  2,    .58f, .50f, .21f }, // Cargo rickshaw
        { EDrive::Geared,   TEXT("motorcycle"), 1280,  7400, 28,   80,  5,    1,  2,    .56f, .50f, .10f }, // Generic motorcycle
        { EDrive::Continuous,  TEXT("scooter"), 1550,  7550,  0,   67,  1,    1,  2,    .43f, .35f, .07f }, // Generic scooter
        { EDrive::Geared,  TEXT("diesel-bus"),  670,  2450, 13,   60,  5,    6,  2,    .79f, .48f, .13f, 945, 1390, 0, .66f }, // BEST diesel coach
        { EDrive::Geared,  TEXT("diesel-bus"),  625,  2280, 11,   55,  5,    6,  2,    .91f, .62f, .24f, 945, 1390, 0, .53f }, // BEST double-decker
        { EDrive::Electric, TEXT("best-electric"), 36, 468, 0,   63,  1,    0,  1,    .65f, .33f, .01f }, // BEST electric AC
        { EDrive::Bicycle,            nullptr,    0,   129,  0,   43,  1,    0,  1,    .30f, .88f, .00f }, // Bicycle drivetrain
        { EDrive::Continuous,  TEXT("activa"), 1640,  7750,  0,   73,  1,    1,  2,    .39f, .28f, .04f, 1450, 2220, 3840, .82f }, // Activa 6G
        { EDrive::Geared,    TEXT("chetak"),   1090,  6300, 23,   73,  4,    1,  1,    .57f, .66f, .21f, 1360, 4210, 0, .74f }, // Classic Chetak
        { EDrive::Continuous,  TEXT("scooter"), 1720,  7050,  0,   60,  1,    1,  2,    .47f, .47f, .13f }, // Dabba delivery scooter
        { EDrive::Geared,     TEXT("enfield"), 1000,  5650,  0,   93,  5,    1,  2,    .99f, .28f, .15f, 925, 2220, 3780, .95f }, // Bullet 350 UCE
        { EDrive::Geared,     TEXT("enfield"), 1050,  5750,  0,   93,  5,    1,  2,    .81f, .37f, .06f, 925, 2220, 3780, .91f }, // Classic 350 UCE
        { EDrive::Geared,      TEXT("pulsar"), 1450,  9000, 27,   87,  5,    1,  2,    .38f, .64f, .08f, 1580, 7800, 0, .70f }, // Pulsar 135
        { EDrive::Geared,       TEXT("rx100"), 1350,  8050, 25,   84,  4,    1,  1,    .29f, .95f, .18f, 1600, 3640, 5890, .84f }, // Yamaha RX100
        { EDrive::Geared,       TEXT("bajaj"), 1320,  5550, 18,   53,  4,    1,  2,    .35f, .68f, .10f, 1220, 2780, 0, .78f }, // Bajaj RE
        { EDrive::Geared,     TEXT("rickshaw"), 1160,  4750, 15,   49,  4,    1,  2,    .63f, .60f, .24f }, // Bhushan auto
        { EDrive::Geared,     TEXT("hatchback"), 870,  6050, 25,   89,  5,    3,  2,    .44f, .36f, .13f }, // WagonR taxi
        { EDrive::Geared,     TEXT("hatchback"), 950,  5820, 22,   72,  4,    2,  2,    .48f, .67f, .20f }, // Tata Nano
        { EDrive::Geared,     TEXT("hatchback"), 780,  6200, 29,   94,  5,    4,  2,    .58f, .22f, .03f }, // Ertiga
        { EDrive::Geared,     TEXT("hatchback"), 710,  4950, 24,   77,  4,    4,  2,    .64f, .58f, .22f }, // Padmini taxi
        { EDrive::Geared,  TEXT("light-diesel"), 770,  3800, 20,   72,  4,    4,  2,    .77f, .54f, .32f, 850, 1110, 0, .62f }, // Ambassador diesel voice
        { EDrive::Geared,       TEXT("thar"),   810,  4200, 20,   82,  6,    4,  2,    .70f, .53f, .08f, 840, 1480, 2550, .82f }, // Thar diesel voice
        { EDrive::Geared,  TEXT("light-diesel"), 895,  3450, 16,   63,  5,    2,  2,    .80f, .74f, .30f, 850, 1110, 0, .42f }, // Ace Gold diesel voice
        { EDrive::Continuous, TEXT("hatchback"), 805,  5550,  0,   75,  1,    3,  2,    .38f, .27f, .06f }, // Mint Teal compact
    };
    static_assert(UE_ARRAY_COUNT(EngineVoices) == static_cast<int32>(EVoice::Count));

    const FEngineVoice& EngineVoice(EVoice Voice)
    {
        check(static_cast<int32>(Voice) < UE_ARRAY_COUNT(EngineVoices));
        return EngineVoices[static_cast<int32>(Voice)];
    }

    bool UsesEnfieldGearbox(EVoice Voice)
    {
        return Voice == EVoice::Bullet || Voice == EVoice::Classic;
    }

    // The UCE owners' manual lists primary, gearbox and sprocket reductions.
    // Neither district movement controller simulates the clutch or a selectable gear.
    constexpr float EnfieldGearRatios[] = { 3.06f, 2.01f, 1.52f, 1.21f, 1.0f };
    constexpr float EnfieldPrimaryAndFinal = 2.15f * 2.533f;
    constexpr float EnfieldRollingRadiusM = .315f;

    float EnfieldOperatingRpm(const FEngineVoice& Voice, float Kph, float Load, int32& Gear)
    {
        const float ShaftRpm = Kph * (1000.0f * EnfieldPrimaryAndFinal / (60.0f * TwoPi * EnfieldRollingRadiusM));
        const float UpshiftRpm = Load > .06f ? FMath::Lerp(3150.0f, 5000.0f, Load) : Voice.MaximumHzOrRpm;
        const float DownshiftRpm = FMath::Lerp(1580.0f, 2900.0f, Load);
        while (Gear < UE_ARRAY_COUNT(EnfieldGearRatios) - 1 && ShaftRpm * EnfieldGearRatios[Gear] > UpshiftRpm)
        {
            ++Gear;
        }
        while (Gear > 0 && ShaftRpm * EnfieldGearRatios[Gear] < DownshiftRpm)
        {
            --Gear;
        }

        const float CoupledRpm = ShaftRpm * EnfieldGearRatios[Gear];
        const float ClutchEngagement = FMath::SmoothStep(1.0f, 11.0f, Kph);
        const float FreeRpm = Voice.IdleHzOrRpm + 850.0f * Load;
        return FMath::Clamp(FMath::Lerp(FreeRpm, CoupledRpm, ClutchEngagement), Voice.IdleHzOrRpm, Voice.MaximumHzOrRpm);
    }

    FHornVoice GetHornVoice(ERanwarVehicleKind Kind)
    {
        switch (Kind)
        {
        case ERanwarVehicleKind::Rickshaw:
        case ERanwarVehicleKind::CargoRickshaw:
            return { 432.0f, 586.0f };
        case ERanwarVehicleKind::Motorcycle:
            return { 466.0f, 650.0f };
        case ERanwarVehicleKind::Scooter:
            return { 505.0f, 697.0f };
        case ERanwarVehicleKind::BestBus:
            return { 242.0f, 342.0f };
        case ERanwarVehicleKind::Hatchback:
        default:
            return { 349.0f, 440.0f };
        }
    }

    float Sine(float Frequency, float Time)
    {
        return FMath::Sin(TwoPi * Frequency * Time);
    }

    float Envelope(float Time, float Duration, float Attack, float Release)
    {
        return FMath::Clamp(Time / Attack, 0.0f, 1.0f) * FMath::Clamp((Duration - Time) / Release, 0.0f, 1.0f);
    }

    int16 Quantize(float Sample)
    {
        return static_cast<int16>(FMath::RoundToInt(FMath::Clamp(Sample, -1.0f, 1.0f) * 32767.0f));
    }

    bool ReadRecording(const FString& FileName, int32 MinimumSamples, TArray<int16>& Recording)
    {
        const FString Path = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Audio"), TEXT("Ranwar"), FileName);
        TArray<uint8> Bytes;
        FWaveModInfo Info;
        if (!FFileHelper::LoadFileToArray(Bytes, *Path) || Bytes.Num() < 44 || !Info.ReadWaveInfo(Bytes.GetData(), Bytes.Num())
            || !Info.SampleDataStart || !Info.pFormatTag || !Info.pChannels || !Info.pBitsPerSample || !Info.pSamplesPerSec
            || *Info.pFormatTag != FWaveModInfo::WAVE_INFO_FORMAT_PCM
            || *Info.pChannels != 1 || *Info.pBitsPerSample != 16 || *Info.pSamplesPerSec != RanwarSampleRate
            || Info.SampleDataSize < MinimumSamples * sizeof(int16)
            || Info.SampleDataSize % sizeof(int16) != 0)
        {
            UE_LOG(LogTemp, Warning, TEXT("Cannot open cooked Ranwar recording: %s"), *FileName);
            return false;
        }
        const int64 Offset = Info.SampleDataStart - Bytes.GetData();
        if (Offset < 0 || Offset > Bytes.Num() || Info.SampleDataSize > Bytes.Num() - Offset)
        {
            UE_LOG(LogTemp, Warning, TEXT("Invalid Ranwar recording length: %s"), *FileName);
            return false;
        }
        Recording.SetNumUninitialized(static_cast<int32>(Info.SampleDataSize / sizeof(int16)));
        FMemory::Memcpy(Recording.GetData(), Info.SampleDataStart, Info.SampleDataSize);
        return true;
    }

    bool LoadEngineRecording(const TCHAR* Family, const TCHAR* State, TArray<int16>& Recording,
        int32 ExpectedCycleSamples)
    {
        const FString FileName = FString::Printf(TEXT("%s-%s.wav"), Family, State);
        if (!ReadRecording(FileName, ExpectedCycleSamples > 0 ? ExpectedCycleSamples : RanwarSampleRate / 2, Recording))
        {
            return false;
        }
        if (ExpectedCycleSamples > 0 && Recording.Num() != ExpectedCycleSamples)
        {
            UE_LOG(LogTemp, Warning, TEXT("Unexpected Ranwar exhaust cycle size: %s"), *FileName);
            Recording.Reset();
            return false;
        }
        UE_LOG(LogTemp, Verbose, TEXT("Loaded recorded Ranwar engine audio: %s"), *FileName);
        return true;
    }

    float ReadLoop(const TArray<int16>& Recording, float& Cursor, float Pitch)
    {
        const int32 Index = static_cast<int32>(Cursor);
        const int32 Next = Index + 1 < Recording.Num() ? Index + 1 : 0;
        const float Value = FMath::Lerp(static_cast<float>(Recording[Index]), static_cast<float>(Recording[Next]),
            Cursor - static_cast<float>(Index));
        Cursor += Pitch;
        const float Length = static_cast<float>(Recording.Num());
        if (Cursor >= Length)
        {
            Cursor -= Length;
        }
        return Value / 32768.0f;
    }

    float ReadExhaustCycle(const TArray<int16>& Cycle, float Phase)
    {
        const float Position = Phase * Cycle.Num();
        const int32 Index = static_cast<int32>(Position);
        return FMath::Lerp(static_cast<float>(Cycle[Index]), static_cast<float>(Cycle[(Index + 1) % Cycle.Num()]),
            Position - Index) / 32768.0f;
    }

    TArray<float> BuildPulseCycle(const FEngineVoice& Voice)
    {
        constexpr int32 CycleSamples = 256;
        TArray<float> Cycle;
        Cycle.SetNumUninitialized(CycleSamples);
        float Mean = 0.0f;
        for (int32 Index = 0; Index < CycleSamples; ++Index)
        {
            const float Phase = static_cast<float>(Index) / CycleSamples;
            float Pressure = 0.0f;
            for (int32 Cylinder = 0; Cylinder < Voice.Cylinders; ++Cylinder)
            {
                const float Position = (Cylinder + (Cylinder % 2) * Voice.Unevenness * .17f) / Voice.Cylinders;
                const float Age = FMath::Frac(1.0f + Phase - Position) * Voice.Cylinders;
                const float Attack = FMath::Exp(-Age * (15.0f + 18.0f * Voice.Attack));
                const float Body = FMath::Exp(-Age * (8.0f - 4.0f * Voice.ExhaustBody));
                const float Ring = Sine(2.3f + 6.0f * Voice.Attack, Age);
                Pressure += (Attack * (.56f + .44f * Voice.Attack) + Body * Voice.ExhaustBody * .38f * Ring)
                    * (1.0f - (Cylinder % 2) * Voice.Unevenness * .55f);
            }
            Cycle[Index] = Pressure;
            Mean += Pressure;
        }
        Mean /= CycleSamples;
        for (float& Sample : Cycle)
        {
            Sample -= Mean;
        }
        return Cycle;
    }

    float ReadPulse(const TArray<float>& Cycle, float Phase)
    {
        const float Position = Phase * Cycle.Num();
        const int32 Index = static_cast<int32>(Position);
        return FMath::Lerp(Cycle[Index], Cycle[(Index + 1) % Cycle.Num()], Position - Index);
    }

    float NextNoise(uint32& State)
    {
        State ^= State << 13;
        State ^= State >> 17;
        State ^= State << 5;
        return static_cast<float>(State & 0x00ffffffu) * (2.0f / 16777215.0f) - 1.0f;
    }

    TArray<int16> BuildHorn(const FHornVoice& Voice)
    {
        constexpr float Duration = 0.34f;
        TArray<int16> Pcm;
        Pcm.SetNumUninitialized(FMath::RoundToInt(Duration * RanwarSampleRate));
        for (int32 Index = 0; Index < Pcm.Num(); ++Index)
        {
            const float Time = static_cast<float>(Index) / RanwarSampleRate;
            const float Movement = 1.0f + 0.009f * Sine(7.0f, Time);
            const float Low = Voice.HornLow * Movement;
            const float High = Voice.HornHigh * Movement;
            const float Tone = 0.40f * Sine(Low, Time) + 0.28f * Sine(High, Time)
                + 0.11f * Sine(2.0f * Low, Time) + 0.07f * Sine(3.0f * Low, Time);
            Pcm[Index] = Quantize(Tone * Envelope(Time, Duration, 0.012f, 0.060f));
        }
        return Pcm;
    }

    bool CanPlay(AActor& Owner)
    {
        UWorld* World = Owner.GetWorld();
        return GEngine && GEngine->UseSound() && World && World->IsGameWorld()
            && World->GetNetMode() != NM_DedicatedServer && World->AllowAudioPlayback() && World->GetAudioDeviceRaw();
    }

    void QueuePcm(USoundWaveProcedural& Wave, const TArray<int16>& Pcm)
    {
        static_assert(PLATFORM_LITTLE_ENDIAN, "Ranwar PCM expects little-endian samples.");
        Wave.QueueAudio(reinterpret_cast<const uint8*>(Pcm.GetData()), Pcm.Num() * static_cast<int32>(sizeof(int16)));
    }

    USoundWaveProcedural* CreateOneShot(AActor& Owner, FName Name, const TArray<int16>& Pcm)
    {
        const FName Unique = MakeUniqueObjectName(&Owner, USoundWaveProcedural::StaticClass(), Name);
        USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(&Owner, Unique, RF_Transient);
        Wave->SetSampleRate(RanwarSampleRate);
        Wave->NumChannels = 1;
        Wave->Duration = static_cast<float>(Pcm.Num()) / RanwarSampleRate;
        Wave->bLooping = false;
        QueuePcm(*Wave, Pcm);
        return Wave;
    }

    USoundAttenuation* CreateAttenuation(AActor& Owner, float NearDistance, float Falloff)
    {
        USoundAttenuation* Attenuation = NewObject<USoundAttenuation>(&Owner, NAME_None, RF_Transient);
        Attenuation->Attenuation.bAttenuate = true;
        Attenuation->Attenuation.bSpatialize = true;
        Attenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
        Attenuation->Attenuation.AttenuationShapeExtents = FVector(NearDistance, 0.0f, 0.0f);
        Attenuation->Attenuation.FalloffDistance = Falloff;
        return Attenuation;
    }

    void StopAfterPlayback(AActor& Owner, UAudioComponent* Component, float Duration, float Pitch)
    {
        if (Component)
        {
            FTimerHandle Timer;
            Owner.GetWorld()->GetTimerManager().SetTimer(Timer, FTimerDelegate::CreateWeakLambda(Component, [Component]()
            {
                Component->Stop();
            }), Duration / Pitch + 0.12f, false);
        }
    }
}

ERanwarVehicleVoice RanwarAudio::ResolveVehicleVoice(ERanwarVehicleKind Kind, const UObject* VisualProfile,
    bool bDoubleDecker)
{
    if (VisualProfile)
    {
        const FString Package = VisualProfile->GetOutermost()->GetName();
        const FName Folder(*FPackageName::GetShortName(FPackageName::GetLongPackagePath(Package)));
        static const TMap<FName, EVoice> Models = {
            { TEXT("Activa6GProfile"), EVoice::Activa },
            { TEXT("chetak_classic_v001"), EVoice::Chetak },
            { TEXT("TevyDeliveryScooter"), EVoice::Tevy },
            { TEXT("royal_enfield_bullet_350"), EVoice::Bullet },
            { TEXT("royal_enfield_classic_350"), EVoice::Classic },
            { TEXT("pulsar_135_ls_2"), EVoice::Pulsar },
            { TEXT("yamaha_rx100"), EVoice::Rx100 },
            { TEXT("bajaj_re_v2"), EVoice::Bajaj },
            { TEXT("bhushan_rickshaw"), EVoice::Bhushan },
            { TEXT("wagonr_taxi"), EVoice::WagonR },
            { TEXT("tata_nano"), EVoice::Nano },
            { TEXT("ertiga_tour_m"), EVoice::Ertiga },
            { TEXT("premier_padmini_taxi"), EVoice::Padmini },
            { TEXT("hindustan_ambassador"), EVoice::Ambassador },
            { TEXT("mahindra_thar"), EVoice::Thar },
            { TEXT("tata_ace_gold"), EVoice::Ace },
            { TEXT("best_electric_ac_bus"), EVoice::BestElectric },
        };
        if (const EVoice* Match = Models.Find(Folder))
        {
            return *Match;
        }
        if (const EVoice* Match = Models.Find(VisualProfile->GetFName()))
        {
            return *Match;
        }
    }
    switch (Kind)
    {
    case ERanwarVehicleKind::Rickshaw: return EVoice::Rickshaw;
    case ERanwarVehicleKind::CargoRickshaw: return EVoice::CargoRickshaw;
    case ERanwarVehicleKind::Motorcycle: return EVoice::Motorcycle;
    case ERanwarVehicleKind::Scooter: return EVoice::Scooter;
    case ERanwarVehicleKind::BestBus: return bDoubleDecker ? EVoice::BestDoubleDecker : EVoice::BestDiesel;
    case ERanwarVehicleKind::Bicycle: return EVoice::Bicycle;
    default: return EVoice::Hatchback;
    }
}

void URanwarEngineSoundWave::Initialize(ERanwarVehicleVoice Voice)
{
    VoiceId = Voice;
    const FEngineVoice& Profile = EngineVoice(Voice);
    if (Profile.Recording)
    {
        const int32 CycleSamples = UsesEnfieldGearbox(Voice) ? EnfieldCycleSamples : 0;
        LoadEngineRecording(Profile.Recording, TEXT("idle"), IdleRecording, CycleSamples);
        LoadEngineRecording(Profile.Recording, TEXT("loaded"), LoadedRecording, CycleSamples);
        if (Profile.RecordedHighRpm > 0)
        {
            LoadEngineRecording(Profile.Recording, TEXT("high"), HighRecording, CycleSamples);
        }
    }
    if (Profile.Cylinders > 0)
    {
        PulseCycle = BuildPulseCycle(Profile);
    }
    RequestedRevs.Store(Profile.IdleHzOrRpm);
    FilteredRevs = Profile.IdleHzOrRpm;
    SetSampleRate(RanwarSampleRate);
    NumChannels = 1;
    Duration = INDEFINITELY_LOOPING_DURATION;
    bLooping = false;
    VirtualizationMode = EVirtualizationMode::PlayWhenSilent;
}

void URanwarEngineSoundWave::SetOperatingPoint(float SpeedKph, float Throttle)
{
    const FEngineVoice& Voice = EngineVoice(VoiceId);
    const float Kph = FMath::IsFinite(SpeedKph) ? FMath::Abs(SpeedKph) : 0.0f;
    const float Speed = FMath::Clamp(Kph / Voice.RoadReferenceKph, 0.0f, 1.0f);
    const float Load = FMath::IsFinite(Throttle) ? FMath::Clamp(Throttle, 0.0f, 1.0f) : 0.0f;
    float Revs = 0.0f;
    switch (Voice.Drive)
    {
    case EDrive::Geared:
    {
        if (UsesEnfieldGearbox(VoiceId))
        {
            Revs = EnfieldOperatingRpm(Voice, Kph, Load, Gear);
            break;
        }
        // The gameplay drivelines don't expose a common gear signal. Track an audio gear
        // with hysteresis so that small speed changes around a shift don't chatter.
        const float GearSpread = 1.56f;
        float Limit = Voice.FirstGearKph * FMath::Pow(GearSpread, static_cast<float>(Gear));
        const float UpshiftFraction = Load > .06f ? .80f + .17f * Load : 1.0f;
        while (Gear < Voice.Gears - 1 && Kph > Limit * UpshiftFraction)
        {
            ++Gear;
            Limit *= GearSpread;
        }
        while (Gear > 0 && Kph < (Limit / GearSpread) * (.57f + .13f * Load))
        {
            --Gear;
            Limit /= GearSpread;
        }
        const float OffClutch = 1.0f - FMath::SmoothStep(0.0f, Voice.FirstGearKph * .38f, Kph);
        // Throttle affects tone and shift decisions. Once coupled, wheel speed sets the pitch in the selected gear.
        const float Demand = FMath::Clamp(Kph / Limit + .29f * Load * OffClutch, 0.0f, 1.0f);
        Revs = FMath::Lerp(Voice.IdleHzOrRpm, Voice.MaximumHzOrRpm, Demand);
        break;
    }
    case EDrive::Continuous:
        Revs = FMath::Lerp(Voice.IdleHzOrRpm, Voice.MaximumHzOrRpm,
            FMath::Clamp(FMath::Sqrt(Speed) * .48f + Load * (.33f + .18f * Speed), 0.0f, 1.0f));
        break;
    case EDrive::Electric:
        Revs = FMath::Lerp(Voice.IdleHzOrRpm, Voice.MaximumHzOrRpm, Speed);
        break;
    case EDrive::Bicycle:
        Revs = Speed * Voice.MaximumHzOrRpm;
        break;
    }
    RequestedSpeed.Store(Speed);
    RequestedLoad.Store(Load);
    RequestedRevs.Store(Revs);
    RequestedGear.Store(Gear);
}

int32 URanwarEngineSoundWave::OnGeneratePCMAudio(TArray<uint8>& OutAudio, int32 NumSamples)
{
    const FEngineVoice& Voice = EngineVoice(VoiceId);
    const float Speed = RequestedSpeed.Load();
    const float Load = RequestedLoad.Load();
    const float Revs = RequestedRevs.Load();
    const int32 NextGear = RequestedGear.Load();
    const bool bEnfield = UsesEnfieldGearbox(VoiceId);
    const bool bHasRecordings = HasDriveRecordings();
    const bool bRecordedExhaust = bEnfield && bHasRecordings;
    constexpr int32 ShiftLength = RanwarSampleRate / 9;
    if (NextGear > RenderedGear && FadeInGain >= 1.0f && Load > .18f)
    {
        ShiftSamples = ShiftLength;
    }
    RenderedGear = NextGear;
    constexpr float Response = 0.00062f;
    const float RevsResponse = Voice.Drive == EDrive::Electric ? .0014f : .00030f + .00058f * Voice.Attack;
    constexpr float FadePerSample = 1.0f / (0.04f * RanwarSampleRate);
    OutAudio.SetNumUninitialized(NumSamples * static_cast<int32>(sizeof(int16)));
    for (int32 Index = 0; Index < NumSamples; ++Index)
    {
        FilteredSpeed += Response * (Speed - FilteredSpeed);
        const float Shift = 1.0f - static_cast<float>(ShiftSamples) / ShiftLength;
        const float ThrottleWithShift = Load * (.12f + .88f * FMath::SmoothStep(.13f, .87f, Shift));
        FilteredLoad += Response * (ThrottleWithShift - FilteredLoad);
        ShiftSamples = FMath::Max(0, ShiftSamples - 1);
        FilteredRevs += RevsResponse * (Revs - FilteredRevs);
        FadeInGain = FMath::Min(1.0f, FadeInGain + FadePerSample);
        float Noise = 0.0f;
        float DriveTexture = 0.0f;
        // The recorded Enfield cycles already supply the exhaust texture.
        if (!bRecordedExhaust)
        {
            Noise = NextNoise(NoiseState);
            RoadNoise += (.08f + .19f * FilteredSpeed) * (Noise - RoadNoise);
            DriveTexture = RoadNoise;
        }
        float Sound = DriveTexture * (.045f * FilteredSpeed + .035f * FMath::Square(FilteredSpeed));
        if (Voice.Cylinders > 0)
        {
            const float CycleHz = FilteredRevs / (60.0f * Voice.CrankTurns);
            PulseCursor = FMath::Frac(PulseCursor + CycleHz * (1.0f + .028f * Voice.Unevenness * DriveTexture) / RanwarSampleRate);
            const float Pulse = ReadPulse(PulseCycle, PulseCursor);
            const float Edge = Pulse - ReadPulse(PulseCycle, FMath::Frac(1.0f + PulseCursor - .018f));
            const float Rev = FMath::Clamp((FilteredRevs - Voice.IdleHzOrRpm) / (Voice.MaximumHzOrRpm - Voice.IdleHzOrRpm), 0.0f, 1.0f);
            const float Combustion = Pulse * (.35f + .36f * FilteredLoad + .13f * Rev)
                + Edge * Voice.Attack * (.09f + .29f * FilteredLoad)
                + DriveTexture * Voice.Attack * FMath::Abs(Pulse) * (.12f + .26f * FilteredLoad);
            float Engine = Combustion;
            if (bHasRecordings)
            {
                if (bEnfield)
                {
                    // The recorded voicings each contain one firing cycle. A common crank phase
                    // keeps their exhaust harmonics in step through crossfades and gear changes.
                    const float Idle = ReadExhaustCycle(IdleRecording, PulseCursor);
                    const float Loaded = ReadExhaustCycle(LoadedRecording, PulseCursor);
                    const float LoadMix = FMath::SmoothStep(Voice.RecordedIdleRpm * 1.17f,
                        Voice.RecordedLoadRpm, FilteredRevs);
                    float Recording = FMath::Lerp(Idle, Loaded, LoadMix);
                    if (!HighRecording.IsEmpty())
                    {
                        const float High = ReadExhaustCycle(HighRecording, PulseCursor);
                        const float HighMix = FMath::SmoothStep(Voice.RecordedLoadRpm, Voice.RecordedHighRpm,
                            FilteredRevs + 340.0f * FilteredLoad);
                        Recording = FMath::Lerp(Recording, High, HighMix);
                    }
                    const float Level = .39f + .84f * FilteredLoad + .09f * Rev;
                    Engine = FMath::Lerp(Combustion, Recording * Level, Voice.RecordingBlend);
                }
                else if (Voice.RecordedIdleRpm > 0)
                {
                    // Match the recorded firing rate to the live operating RPM.
                    // Keep large pitch shifts quiet and let the engine-order model fill the ends.
                    auto Recorded = [this](const TArray<int16>& Loop, float& Cursor, float Reference, float& Confidence)
                    {
                        const float Ratio = FilteredRevs / Reference;
                        Confidence = FMath::SmoothStep(.43f, .70f, Ratio) * (1.0f - FMath::SmoothStep(1.40f, 2.10f, Ratio));
                        return ReadLoop(Loop, Cursor, FMath::Clamp(Ratio, .48f, 1.90f));
                    };
                    float IdleFit, LoadFit;
                    const float Idle = Recorded(IdleRecording, IdleCursor, Voice.RecordedIdleRpm, IdleFit);
                    const float Loaded = Recorded(LoadedRecording, LoadedCursor, Voice.RecordedLoadRpm, LoadFit);
                    const float LoadMix = FMath::SmoothStep(Voice.RecordedIdleRpm * 1.17f,
                        Voice.RecordedLoadRpm, FilteredRevs);
                    float Recording = FMath::Lerp(Idle, Loaded, LoadMix);
                    float Fit = FMath::Lerp(IdleFit, LoadFit, LoadMix);
                    if (!HighRecording.IsEmpty())
                    {
                        float HighFit;
                        const float High = Recorded(HighRecording, HighCursor, Voice.RecordedHighRpm, HighFit);
                        const float HighMix = FMath::SmoothStep(Voice.RecordedLoadRpm,
                            Voice.RecordedHighRpm, FilteredRevs);
                        Recording = FMath::Lerp(Recording, High, HighMix);
                        Fit = FMath::Lerp(Fit, HighFit, HighMix);
                    }
                    const float Level = .44f + .52f * FilteredLoad + .22f * Rev;
                    Engine = FMath::Lerp(Combustion, Recording * Level, Voice.RecordingBlend * Fit);
                }
                else
                {
                    const float Idle = ReadLoop(IdleRecording, IdleCursor, .82f + .47f * Rev + .12f * Voice.ExhaustBody);
                    const float Loaded = ReadLoop(LoadedRecording, LoadedCursor, .66f + .63f * Rev + .12f * Voice.Attack);
                    Engine += FMath::Lerp(Idle, Loaded,
                        FMath::SmoothStep(.10f, .82f, Rev * .55f + FilteredLoad * .7f)) * Voice.RecordingBlend;
                }
            }
            if (bEnfield)
            {
                // The muffled pressure pulses remain when the throttle closes. The sharper
                // exhaust edge returns under load instead of gaining treble with speed alone.
                ExhaustPressure += (.17f + .37f * FilteredLoad) * (Engine - ExhaustPressure);
                Engine = FMath::Lerp(ExhaustPressure, Engine, .18f + .64f * FilteredLoad);
            }
            Sound += Engine;
        }
        else
        {
            DrivePhase = FMath::Frac(DrivePhase + FilteredRevs / RanwarSampleRate);
            if (Voice.Drive == EDrive::Electric)
            {
                const float Rolling = FMath::SmoothStep(.003f, .20f, FilteredSpeed);
                const float Regen = FMath::Clamp((FilteredSpeed - Speed) * 8.0f, 0.0f, 1.0f) * (1.0f - FilteredLoad);
                const float MotorOrder = TwoPi * DrivePhase;
                SecondaryPhase = FMath::Frac(SecondaryPhase + FilteredRevs * 1.018f / RanwarSampleRate);
                const float Torque = .07f + .71f * FilteredLoad + .22f * Regen;
                const float Motors = .042f * (FMath::Sin(MotorOrder) + .69f * FMath::Sin(TwoPi * SecondaryPhase))
                    + (.011f + .014f * Regen) * FMath::Sin(3.0f * MotorOrder)
                    + .013f * FilteredLoad * FMath::Sin(5.0f * MotorOrder);
                Sound += Motors * Torque * Rolling;
                if (bHasRecordings)
                {
                    const float Low = ReadLoop(IdleRecording, IdleCursor, .93f + .12f * FilteredSpeed);
                    const float High = ReadLoop(LoadedRecording, LoadedCursor, .86f + .20f * FilteredSpeed);
                    Sound += FMath::Lerp(Low, High, FMath::SmoothStep(.16f, .72f, FilteredSpeed))
                        * (.42f + .41f * FilteredLoad + .17f * Regen) * Rolling;
                }
            }
            else
            {
                const float Click = FMath::Exp(-65.0f * DrivePhase) * (.32f * Noise + .25f * DriveTexture);
                Sound += Click * FMath::SmoothStep(.015f, .30f, FilteredSpeed) * (1.0f - .72f * FilteredLoad);
            }
        }
        const uint16 Sample = static_cast<uint16>(Quantize(Sound * FadeInGain));
        OutAudio[2 * Index] = static_cast<uint8>(Sample & 0xffu);
        OutAudio[2 * Index + 1] = static_cast<uint8>(Sample >> 8);
    }
    return NumSamples;
}

UAudioComponent* RanwarAudio::StartVehicleEngine(AActor& Owner, ERanwarVehicleVoice Voice, bool bAmbient)
{
    USceneComponent* Root = Owner.GetRootComponent();
    if (!Root || !CanPlay(Owner))
    {
        return nullptr;
    }
    const FName Name = MakeUniqueObjectName(&Owner, URanwarEngineSoundWave::StaticClass(), TEXT("RanwarEngine"));
    URanwarEngineSoundWave* Wave = NewObject<URanwarEngineSoundWave>(&Owner, Name, RF_Transient);
    Wave->Initialize(Voice);
    const float Volume = bAmbient ? .32f : .71f;
    const float NearDistance = bAmbient ? 200.0f : 440.0f;
    return UGameplayStatics::SpawnSoundAttached(Wave, Root, NAME_None, FVector::ZeroVector,
        EAttachLocation::KeepRelativeOffset, true, Volume, 1.0f, 0.0f,
        CreateAttenuation(Owner, NearDistance, 1700.0f), nullptr, true);
}

void RanwarAudio::UpdateVehicleEngine(UAudioComponent* Engine, float SpeedKph, float Throttle)
{
    if (!IsValid(Engine))
    {
        return;
    }
    if (URanwarEngineSoundWave* Wave = Cast<URanwarEngineSoundWave>(Engine->GetSound()))
    {
        Wave->SetOperatingPoint(SpeedKph, Throttle);
    }
}

void RanwarAudio::PlayHorn(AActor& Owner, ERanwarVehicleKind Kind)
{
    USceneComponent* Root = Owner.GetRootComponent();
    if (!Root || !CanPlay(Owner))
    {
        return;
    }
    USoundWaveProcedural* Wave = CreateOneShot(Owner, TEXT("RanwarHorn"), BuildHorn(GetHornVoice(Kind)));
    UAudioComponent* Component = UGameplayStatics::SpawnSoundAttached(Wave, Root, NAME_None, FVector(85.0f, 0.0f, 35.0f),
        EAttachLocation::KeepRelativeOffset, true, 0.50f, 1.0f, 0.0f, CreateAttenuation(Owner, 480.0f, 2600.0f), nullptr, true);
    StopAfterPlayback(Owner, Component, Wave->Duration, 1.0f);
}

void RanwarAudio::PlayParcelPickup(AActor& Owner, const FVector& Position)
{
    TArray<int16> Pcm;
    if (!CanPlay(Owner) || !ReadRecording(TEXT("parcel-pickup.wav"), 1, Pcm))
    {
        return;
    }
    UE_LOG(LogTemp, Verbose, TEXT("Loaded shared Ranwar pickup cue: parcel-pickup.wav"));
    USoundWaveProcedural* Wave = CreateOneShot(Owner, TEXT("RanwarParcelPickup"), Pcm);
    UAudioComponent* Component = UGameplayStatics::SpawnSoundAtLocation(&Owner, Wave, Position, FRotator::ZeroRotator,
        0.71f, 1.0f, 0.0f, CreateAttenuation(Owner, 300.0f, 1300.0f), nullptr, true);
    StopAfterPlayback(Owner, Component, Wave->Duration, 1.0f);
}

UAudioComponent* RanwarAudio::PlayDialogue(AActor& Owner, FName Id, float Volume)
{
    TArray<int16> Pcm;
    const FString FileName = FString::Printf(TEXT("Dialogue/%s.wav"), *Id.ToString());
    if (Volume <= 0.0f || !CanPlay(Owner) || !ReadRecording(FileName, RanwarSampleRate / 2, Pcm))
    {
        return nullptr;
    }
    USoundWaveProcedural* Wave = CreateOneShot(Owner, TEXT("RanwarDialogue"), Pcm);
    UAudioComponent* Component = UGameplayStatics::SpawnSound2D(&Owner, Wave, FMath::Clamp(Volume, 0.0f, 1.0f));
    StopAfterPlayback(Owner, Component, Wave->Duration, 1.0f);
    if (Component)
    {
        UE_LOG(LogTemp, Verbose, TEXT("Playing Ranwar dialogue: %s"), *Id.ToString());
    }
    return Component;
}

void RanwarAudio::PlayFootstep(AActor& Owner, bool bRunning, bool bRightFoot)
{
    if (!CanPlay(Owner))
    {
        return;
    }
    struct FStepSample
    {
        TArray<int16> PCM;
        bool bTriedLoad = false;
    };
    static FStepSample Samples[2][3];
    static int32 NextSample[2] = {};
    const int32 Gait = bRunning ? 1 : 0;
    const int32 Index = NextSample[Gait];
    NextSample[Gait] = (Index + 1) % UE_ARRAY_COUNT(Samples[0]);
    FStepSample& Sample = Samples[Gait][Index];
    if (!Sample.bTriedLoad)
    {
        Sample.bTriedLoad = true;
        const FString FileName = FString::Printf(TEXT("sandal-%s-%d.wav"), bRunning ? TEXT("run") : TEXT("walk"), Index + 1);
        if (ReadRecording(FileName, RanwarSampleRate / 20, Sample.PCM))
        {
            UE_LOG(LogTemp, Verbose, TEXT("Loaded recorded Ranwar footstep: %s"), *FileName);
        }
    }
    if (Sample.PCM.IsEmpty())
    {
        return;
    }
    FVector Position = Owner.GetActorLocation() + Owner.GetActorRightVector() * (bRightFoot ? 10.0f : -10.0f);
    if (const ACharacter* Walker = Cast<ACharacter>(&Owner))
    {
        const double FloorZ = Position.Z - Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const FName Toe = bRightFoot ? FName(TEXT("RightToes")) : FName(TEXT("LeftToes"));
        if (const USkeletalMeshComponent* Mesh = Walker->GetMesh(); Mesh && Mesh->DoesSocketExist(Toe))
        {
            Position = Mesh->GetSocketLocation(Toe);
        }
        Position.Z = FloorZ + 4.0f;
    }
    USoundWaveProcedural* Wave = CreateOneShot(Owner, TEXT("RanwarFootstep"), Sample.PCM);
    const float Pitch = bRightFoot ? 1.02f : 0.99f;
    UAudioComponent* Component = UGameplayStatics::SpawnSoundAtLocation(&Owner, Wave, Position, FRotator::ZeroRotator,
        bRunning ? 0.50f : 0.35f, Pitch, 0.0f, CreateAttenuation(Owner, 300.0f, 900.0f), nullptr, true);
    StopAfterPlayback(Owner, Component, Wave->Duration, Pitch);
}

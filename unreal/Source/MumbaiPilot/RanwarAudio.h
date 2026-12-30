#pragma once

#include "CoreMinimal.h"
#include "Sound/SoundWaveProcedural.h"
#include "Templates/Atomic.h"
#include "RanwarAudio.generated.h"

class AActor;
class UAudioComponent;
enum class ERanwarVehicleKind : uint8;

enum class ERanwarVehicleVoice : uint8
{
    Hatchback, Rickshaw, CargoRickshaw, Motorcycle, Scooter, BestDiesel, BestDoubleDecker,
    BestElectric, Bicycle, Activa, Chetak, Tevy, Bullet, Classic, Pulsar, Rx100, Bajaj, Bhushan,
    WagonR, Nano, Ertiga, Padmini, Ambassador, Thar, Ace, MintTeal, Count
};

UCLASS()
class URanwarEngineSoundWave final : public USoundWaveProcedural
{
    GENERATED_BODY()

public:
    void Initialize(ERanwarVehicleVoice Voice);
    void SetOperatingPoint(float SpeedKph, float Throttle);
    bool HasDriveRecordings() const { return !IdleRecording.IsEmpty() && !LoadedRecording.IsEmpty(); }

protected:
    int32 OnGeneratePCMAudio(TArray<uint8>& OutAudio, int32 NumSamples) override;

private:
    friend class FRanwarVehicleAudioTest;

    ERanwarVehicleVoice VoiceId = ERanwarVehicleVoice::Hatchback;
    TArray<int16> IdleRecording;
    TArray<int16> LoadedRecording;
    TArray<int16> HighRecording;
    TArray<float> PulseCycle;
    TAtomic<float> RequestedSpeed{0.0f};
    TAtomic<float> RequestedLoad{0.0f};
    TAtomic<float> RequestedRevs{0.0f};
    TAtomic<int32> RequestedGear{0};
    int32 Gear = 0;
    int32 RenderedGear = 0;
    int32 ShiftSamples = 0;
    float IdleCursor = 0.0f;
    float LoadedCursor = 0.0f;
    float HighCursor = 0.0f;
    float PulseCursor = 0.0f;
    float DrivePhase = 0.0f;
    float SecondaryPhase = 0.0f;
    float FilteredRevs = 0.0f;
    float FilteredSpeed = 0.0f;
    float FilteredLoad = 0.0f;
    float RoadNoise = 0.0f;
    float ExhaustPressure = 0.0f;
    uint32 NoiseState = 0x81F1A64Du;
    float FadeInGain = 0.0f;
};

namespace RanwarAudio
{
    ERanwarVehicleVoice ResolveVehicleVoice(ERanwarVehicleKind Kind, const UObject* VisualProfile,
        bool bDoubleDecker = false);
    // Loops are owned by the audio world. Retain the returned component to adjust or stop it.
    UAudioComponent* StartVehicleEngine(AActor& Owner, ERanwarVehicleVoice Voice, bool bAmbient = false);
    void UpdateVehicleEngine(UAudioComponent* Engine, float SpeedKph, float Throttle);
    void PlayHorn(AActor& Owner, ERanwarVehicleKind Kind);
    void PlayParcelPickup(AActor& Owner, const FVector& Position);
    UAudioComponent* PlayDialogue(AActor& Owner, FName Id, float Volume);
    void PlayFootstep(AActor& Owner, bool bRunning, bool bRightFoot);
}

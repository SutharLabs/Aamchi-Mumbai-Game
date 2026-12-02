#include "RanwarFareMeter.h"

namespace
{
    constexpr double MetresPerKilometre = 1000.0;
    constexpr double MetresPerFareStep = 100.0;
    constexpr double SecondsPerWaitingStep = 60.0;
    constexpr double StepToleranceMetres = 1.e-6;
    constexpr int32 PaisePerRupee = 100;
}

bool FRanwarFareMeter::Start(const FRanwarFareTariff& InTariff, double InRateMultiplier)
{
    if (State != ERanwarFareMeterState::Available || InTariff.PaisePerKilometre <= 0
        || !FMath::IsFinite(InTariff.MinimumDistanceMetres) || InTariff.MinimumDistanceMetres < 0.0
        || !FMath::IsFinite(InTariff.WaitingSpeedMetresPerSecond) || InTariff.WaitingSpeedMetresPerSecond <= 0.0
        || !FMath::IsFinite(InRateMultiplier) || InRateMultiplier <= 0.0)
    {
        return false;
    }

    State = ERanwarFareMeterState::Engaged;
    Tariff = InTariff;
    RateMultiplier = InRateMultiplier;
    UnroundedFarePaise = Tariff.MinimumDistanceMetres / MetresPerKilometre * Tariff.PaisePerKilometre * RateMultiplier;
    return true;
}

void FRanwarFareMeter::SetRateMultiplier(double InRateMultiplier)
{
    if (State == ERanwarFareMeterState::Engaged && FMath::IsFinite(InRateMultiplier) && InRateMultiplier > 0.0)
    {
        // Later charge steps use the new tariff while accrued fare stays fixed.
        RateMultiplier = InRateMultiplier;
    }
}

void FRanwarFareMeter::Advance(double DeltaSeconds, double TravelledMetres)
{
    if (State != ERanwarFareMeterState::Engaged || !FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0.0
        || !FMath::IsFinite(TravelledMetres) || TravelledMetres < 0.0)
    {
        return;
    }

    ElapsedSeconds += DeltaSeconds;
    DistanceMetres += TravelledMetres;
    if (TravelledMetres < Tariff.WaitingSpeedMetresPerSecond * DeltaSeconds)
    {
        WaitingSeconds += DeltaSeconds;
    }
    else
    {
        DistanceInDistanceModeMetres += TravelledMetres;
    }

    // The meter switches between time and distance below the changeover speed.
    // One minute of time mode advances the same meter interval as 100 metres of travel.
    const double EquivalentMetres = DistanceInDistanceModeMetres
        + WaitingSeconds * (MetresPerFareStep / SecondsPerWaitingStep);
    const double Steps = FMath::FloorToDouble((EquivalentMetres - Tariff.MinimumDistanceMetres
        + StepToleranceMetres) / MetresPerFareStep);
    if (Steps > ChargedSteps)
    {
        const double PaisePerStep = MetresPerFareStep / MetresPerKilometre * Tariff.PaisePerKilometre
            * RateMultiplier;
        UnroundedFarePaise += (Steps - ChargedSteps) * PaisePerStep;
        ChargedSteps = Steps;
    }
}

void FRanwarFareMeter::Stop()
{
    if (State == ERanwarFareMeterState::Engaged)
    {
        State = ERanwarFareMeterState::Stopped;
    }
}

void FRanwarFareMeter::Reset()
{
    *this = FRanwarFareMeter{};
}

int32 FRanwarFareMeter::GetFarePaise() const
{
    constexpr int32 MaxWholeRupees = TNumericLimits<int32>::Max() / PaisePerRupee;
    // The card rounds once to whole rupees, with 50 paise rounded upwards.
    constexpr double RupeeTolerance = 1.e-9;
    const double Rupees = FMath::Min(UnroundedFarePaise / PaisePerRupee + RupeeTolerance,
        static_cast<double>(MaxWholeRupees));
    return static_cast<int32>(FMath::FloorToDouble(Rupees + 0.5)) * PaisePerRupee;
}

FString FRanwarFareMeter::GetDistanceText() const
{
    constexpr double MetresPerHundredthKm = 10.0;
    const int32 Hundredths = FMath::FloorToInt32(FMath::Clamp(DistanceMetres / MetresPerHundredthKm, 0.0, 999999.0));
    return FString::Printf(TEXT("%d.%02d"), Hundredths / 100, Hundredths % 100);
}

#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarFareTariffs, "AamchiMumbai.Ranwar.FareTariffs",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarFareTariffs::RunTest(const FString&)
{
    constexpr FRanwarFareTariff Auto{1822};
    constexpr FRanwarFareTariff Taxi{2190};
    FRanwarFareMeter Meter;
    TestEqual(TEXT("The vacant meter has no fare"), Meter.GetFarePaise(), 0);
    TestEqual(TEXT("The available odometer displays zero"), Meter.GetDistanceText(), FString(TEXT("0.00")));
    TestTrue(TEXT("The auto can be hired"), Meter.Start(Auto));
    TestEqual(TEXT("The daytime auto minimum is INR 27"), Meter.GetFarePaise(), 2700);
    TestFalse(TEXT("An active hire cannot erase its total by starting again"), Meter.Start(Taxi));
    Meter.Advance(60.0, 99.0);
    TestEqual(TEXT("Below 6 km/h goes to the waiting clock"), Meter.GetWaitingSeconds(), 60.0);
    TestEqual(TEXT("Slow movement is still shown in the physical odometer"), Meter.GetDistanceMetres(), 99.0);
    TestEqual(TEXT("The meter display shows completed 10 metre intervals"), Meter.GetDistanceText(), FString(TEXT("0.09")));
    Meter.Advance(60.0, 100.0);
    TestEqual(TEXT("At 6 km/h movement increments the distance mode"), Meter.GetWaitingSeconds(), 60.0);
    Meter.Advance(240.0, 1300.0);
    TestEqual(TEXT("The equivalent 1.5 km is included in the minimum"), Meter.GetFarePaise(), 2700);
    Meter.Advance(59.0, 0.0);
    TestEqual(TEXT("An incomplete 100 m time increment does not increase the fare"), Meter.GetFarePaise(), 2700);
    Meter.Advance(1.0, 0.0);
    TestEqual(TEXT("One complete waiting minute adds a meter step"), Meter.GetFarePaise(), 2900);
    Meter.Stop();
    Meter.Advance(60.0, 1200.0);
    TestEqual(TEXT("Stopping freezes the fare"), Meter.GetFarePaise(), 2900);
    TestEqual(TEXT("Stopping freezes the odometer"), Meter.GetDistanceMetres(), 1499.0);
    Meter.Reset();
    TestTrue(TEXT("Reset makes the meter available"), Meter.GetState() == ERanwarFareMeterState::Available);
    TestEqual(TEXT("Reset clears waiting seconds"), Meter.GetWaitingSeconds(), 0.0);

    Meter.Start(Auto);
    Meter.Advance(1000.0, 5900.0);
    TestEqual(TEXT("The auto card rounds INR 107.498 once to INR 107"), Meter.GetFarePaise(), 10700);
    Meter.Reset();
    Meter.Start(Auto, 1.25);
    TestEqual(TEXT("The nighttime auto minimum is INR 34"), Meter.GetFarePaise(), 3400);
    Meter.Advance(600.0, 3000.0);
    TestEqual(TEXT("The nighttime auto card shows INR 68 at 3 km"), Meter.GetFarePaise(), 6800);
    Meter.Reset();
    Meter.Start(Taxi);
    TestEqual(TEXT("The daytime taxi minimum is INR 33"), Meter.GetFarePaise(), 3300);
    Meter.Advance(600.0, 3000.0);
    TestEqual(TEXT("The daytime taxi card shows INR 66 at 3 km"), Meter.GetFarePaise(), 6600);
    Meter.Advance(60.0, 0.0);
    TestEqual(TEXT("The same taxi trip with one waiting minute shows INR 68"), Meter.GetFarePaise(), 6800);
    Meter.Reset();
    Meter.Start(Taxi);
    Meter.Advance(900.0, 0.0);
    TestEqual(TEXT("The first 15 waiting minutes are equivalent to the 1.5 km minimum"), Meter.GetFarePaise(), 3300);
    Meter.Advance(60.0, 0.0);
    TestEqual(TEXT("The 16th waiting minute earns the first additional interval"), Meter.GetFarePaise(), 3500);

    Meter.Reset();
    Meter.Start(Taxi, 1.25);
    TestEqual(TEXT("The nighttime taxi minimum is INR 41"), Meter.GetFarePaise(), 4100);
    Meter.Advance(600.0, 3000.0);
    TestEqual(TEXT("The nighttime taxi card shows INR 82 at 3 km"), Meter.GetFarePaise(), 8200);
    Meter.SetRateMultiplier(1.0);
    TestEqual(TEXT("A tariff change leaves accrued fare intact"), Meter.GetFarePaise(), 8200);
    Meter.Advance(20.0, 100.0);
    TestEqual(TEXT("The next 100 m uses the daytime increment"), Meter.GetFarePaise(), 8400);
    return true;
}

#endif

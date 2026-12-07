#include "RanwarAstronomy.h"

namespace
{
    constexpr double BandraLatitude = 19.054694;
    constexpr double BandraLongitude = 72.8260536;
    constexpr double IndianOffsetMinutes = 330.0;

    double Rad(double Degrees)
    {
        return FMath::DegreesToRadians(FMath::Fmod(Degrees, 360.0));
    }

    FVector ToMapHorizon(const FVector& Equatorial, double LocalSiderealAngle)
    {
        const double Latitude = Rad(BandraLatitude);
        const double Meridian = Equatorial.X * FMath::Cos(LocalSiderealAngle) + Equatorial.Y * FMath::Sin(LocalSiderealAngle);
        const double East = Equatorial.Y * FMath::Cos(LocalSiderealAngle) - Equatorial.X * FMath::Sin(LocalSiderealAngle);
        const double North = Equatorial.Z * FMath::Cos(Latitude) - Meridian * FMath::Sin(Latitude);
        const double Up = Equatorial.Z * FMath::Sin(Latitude) + Meridian * FMath::Cos(Latitude);
        const FVector MapNorth = FRotator(0.0, -83.453, 0.0).Vector();
        const FVector MapEast(-MapNorth.Y, MapNorth.X, 0.0);
        return MapEast * East + MapNorth * North + FVector::UpVector * Up;
    }

    FVector InEquatorialFrame(FVector Ecliptic, double Obliquity)
    {
        return FVector(Ecliptic.X,
            Ecliptic.Y * FMath::Cos(Obliquity) - Ecliptic.Z * FMath::Sin(Obliquity),
            Ecliptic.Y * FMath::Sin(Obliquity) + Ecliptic.Z * FMath::Cos(Obliquity));
    }

    FVector Orbit(double MeanAnomaly, double Eccentricity, double SemiMajorAxis)
    {
        double EccentricAnomaly = MeanAnomaly;
        for (int32 Index = 0; Index < 4; ++Index)
        {
            EccentricAnomaly -= (EccentricAnomaly - Eccentricity * FMath::Sin(EccentricAnomaly) - MeanAnomaly)
                / (1.0 - Eccentricity * FMath::Cos(EccentricAnomaly));
        }
        return FVector(SemiMajorAxis * (FMath::Cos(EccentricAnomaly) - Eccentricity),
            SemiMajorAxis * FMath::Sqrt(1.0 - Eccentricity * Eccentricity) * FMath::Sin(EccentricAnomaly), 0.0);
    }
}

FRanwarWeather SampleRanwarWeather(FDateTime Date, double Minutes)
{
    // Low-precision orbital terms from Paul Schlyter, suitable for visible rise, transit, setting and phase.
    const double Days = (Date.GetDate() - FDateTime(1999, 12, 31)).GetTotalDays()
        + (Minutes - IndianOffsetMinutes) / 1440.0;
    const double Sidereal = Rad(280.46061837 + 360.98564736629 * (Days - 1.5) + BandraLongitude);
    const double Obliquity = Rad(23.4393 - 3.563e-7 * Days);
    const double SunAnomaly = Rad(356.0470 + 0.9856002585 * Days);
    const double SunPerihelion = Rad(282.9404 + 4.70935e-5 * Days);
    const FVector SunOrbit = Orbit(SunAnomaly, 0.016709 - 1.151e-9 * Days, 1.0);
    const double SunLongitude = FMath::Atan2(SunOrbit.Y, SunOrbit.X) + SunPerihelion;
    const FVector SolarEquator = InEquatorialFrame(FVector(FMath::Cos(SunLongitude), FMath::Sin(SunLongitude), 0.0), Obliquity);

    const double Node = Rad(125.1228 - 0.0529538083 * Days);
    const double Perigee = Rad(318.0634 + 0.1643573223 * Days);
    const double Inclination = Rad(5.1454);
    const double MoonAnomaly = Rad(115.3654 + 13.0649929509 * Days);
    const FVector MoonOrbit = Orbit(MoonAnomaly, 0.054900, 60.2666);
    const double Radius = MoonOrbit.Length();
    const double OrbitAngle = FMath::Atan2(MoonOrbit.Y, MoonOrbit.X) + Perigee;
    const double AcrossNode = FMath::Sin(OrbitAngle) * FMath::Cos(Inclination);
    const double AlongNode = FMath::Cos(OrbitAngle);
    const double MeanLongitude = Node + Perigee + MoonAnomaly;
    const double Elongation = MeanLongitude - (SunAnomaly + SunPerihelion);
    const double LatitudeArgument = MeanLongitude - Node;
    const double Longitude = Node + FMath::Atan2(AcrossNode, AlongNode)
        + Rad(-1.274 * FMath::Sin(MoonAnomaly - 2.0 * Elongation) + 0.658 * FMath::Sin(2.0 * Elongation)
            - 0.186 * FMath::Sin(SunAnomaly) - 0.059 * FMath::Sin(2.0 * MoonAnomaly - 2.0 * Elongation));
    const double Latitude = FMath::Asin(FMath::Sin(OrbitAngle) * FMath::Sin(Inclination))
        + Rad(-0.173 * FMath::Sin(LatitudeArgument - 2.0 * Elongation) - 0.055 * FMath::Sin(MoonAnomaly - LatitudeArgument - 2.0 * Elongation));
    const FVector LunarEquator = InEquatorialFrame(FVector(FMath::Cos(Latitude) * FMath::Cos(Longitude),
        FMath::Cos(Latitude) * FMath::Sin(Longitude), FMath::Sin(Latitude)), Obliquity);

    const float DayOfYear = static_cast<float>(Date.GetDayOfYear());
    const float Monsoon = FMath::SmoothStep(151.0f, 174.0f, DayOfYear) * (1.0f - FMath::SmoothStep(263.0f, 296.0f, DayOfYear));
    const float Hot = FMath::SmoothStep(55.0f, 103.0f, DayOfYear) * (1.0f - FMath::SmoothStep(146.0f, 189.0f, DayOfYear));
    const float CloudCover = FMath::Lerp(0.18f, 0.85f, Monsoon);
    // Short seasonal showers leave standing water that subsides over the next two hours.
    const float Shift = 150.0f * FMath::Frac(DayOfYear * 0.618034f);
    const float Morning = static_cast<float>(Minutes) - (490.0f + Shift);
    const float Afternoon = static_cast<float>(Minutes) - (925.0f - Shift);
    const float RoadWetness = Monsoon * FMath::Max(
        FMath::SmoothStep(0.0f, 22.0f, Morning) * (1.0f - FMath::SmoothStep(40.0f, 165.0f, Morning)),
        FMath::SmoothStep(0.0f, 25.0f, Afternoon) * (1.0f - FMath::SmoothStep(48.0f, 185.0f, Afternoon)));
    return {
        ToMapHorizon(SolarEquator, Sidereal),
        (ToMapHorizon(LunarEquator, Sidereal) * Radius - FVector::UpVector).GetSafeNormal(),
        static_cast<float>(0.5 * (1.0 - FVector::DotProduct(SolarEquator, LunarEquator))),
        Monsoon,
        Hot,
        CloudCover,
        RoadWetness
    };
}

#pragma once

#include <algorithm>
#include <cmath>

// SI units. Keep the road calibration paired with prototype/vehicle/activa_6g_dynamics.gd.
namespace RanwarActivaDynamics
{
    inline constexpr double KerbMassKg = 107.0;
    inline constexpr double DefaultRiderMassKg = 75.0;
    inline constexpr double WheelbaseM = 1.260;
    inline constexpr double FrontRadiusM = 0.2334;
    inline constexpr double RearRadiusM = 0.217;
    inline constexpr double PeakTorqueNm = 8.79;
    inline constexpr double PeakTorqueRpm = 5250.0;
    inline constexpr double PeakPowerW = 5730.0;
    inline constexpr double PeakPowerRpm = 8000.0;
    inline constexpr double PrimaryLowRatio = 2.551;
    inline constexpr double FinalReduction = 10.208;
    inline constexpr double MaxSpeedMps = 85.0 / 3.6;
    inline constexpr double PaddleSpeedMps = 1.25;

    namespace Detail
    {
        inline constexpr double Gravity = 9.80665;
        inline constexpr double ReferenceMassKg = KerbMassKg + DefaultRiderMassKg;
        inline constexpr double TransmissionEfficiency = 0.78;
        inline constexpr double RollingResistance = 0.014;
        inline constexpr double RoadGrip = 0.86;
        inline constexpr double WheelPowerW = PeakPowerW * TransmissionEfficiency;
        inline constexpr double LowGearForceN = PeakTorqueNm * PrimaryLowRatio * FinalReduction * TransmissionEfficiency / RearRadiusM;
        inline constexpr double AirDrag = (WheelPowerW / MaxSpeedMps - ReferenceMassKg * Gravity * RollingResistance) / (MaxSpeedMps * MaxSpeedMps);
        inline constexpr double BrakeForceN = ReferenceMassKg * 4.97;
        inline constexpr double CoastDragN = 14.0;
        inline constexpr double PaddleAccelerationMps2 = 1.15;

        inline double SmoothStep(double A, double B, double Value)
        {
            const double Fraction = std::clamp((Value - A) / (B - A), 0.0, 1.0);
            return Fraction * Fraction * (3.0 - 2.0 * Fraction);
        }

        inline double MoveToward(double Value, double Target, double MaxDelta)
        {
            return Value + std::clamp(Target - Value, -MaxDelta, MaxDelta);
        }
    }

    // Condition is 1 for undamaged, and grip is the available fraction of dry-road traction.
    inline double StepLongitudinalSpeed(double SpeedMps, double Throttle, bool bBraking, double MassKg,
        double Condition, double Grip, double DeltaSeconds)
    {
        const double Speed = std::abs(SpeedMps);
        const double State = std::clamp(Condition, 0.0, 1.0);
        const double Traction = std::clamp(Grip, 0.0, 1.0);
        const double Mass = std::max(MassKg, KerbMassKg);
        const double TyreForceLimit = Mass * Detail::Gravity * Detail::RoadGrip * Traction;
        const double RoadLoad = Mass * Detail::Gravity * Detail::RollingResistance + Detail::AirDrag * Speed * Speed;

        if (bBraking || SpeedMps * Throttle < 0.0)
        {
            const double BrakeForce = std::min(Detail::BrakeForceN * (0.75 + 0.25 * State), TyreForceLimit);
            return Detail::MoveToward(SpeedMps, 0.0, (BrakeForce + RoadLoad) / Mass * DeltaSeconds);
        }
        if (Throttle < 0.0)
        {
            return Detail::MoveToward(SpeedMps, PaddleSpeedMps * Throttle, Detail::PaddleAccelerationMps2 * Traction * DeltaSeconds);
        }
        if (std::abs(Throttle) < 0.00001)
        {
            const double EngineDrag = Detail::CoastDragN * Detail::SmoothStep(1.3, 3.5, Speed);
            return Detail::MoveToward(SpeedMps, 0.0, (RoadLoad + EngineDrag) / Mass * DeltaSeconds);
        }

        const double Coupling = 0.21 + 0.32 * Detail::SmoothStep(0.0, 3.0, Speed);
        const double AvailableForce = std::min(Detail::LowGearForceN * Coupling, Detail::WheelPowerW / std::max(Speed, 1.0));
        const double DriveForce = std::min(AvailableForce * Throttle * (0.42 + 0.58 * State), TyreForceLimit);
        const double NextSpeed = std::max(0.0, Speed + (DriveForce - RoadLoad) / Mass * DeltaSeconds);
        return std::min(NextSpeed, std::max(Speed, MaxSpeedMps));
    }
}

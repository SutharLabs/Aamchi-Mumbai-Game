#include "RanwarVehicle.h"

#include "Components/AudioComponent.h"
#include "RanwarAudio.h"

#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Math/RotationMatrix.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "Misc/PackageName.h"
#include "KismetProceduralMeshLibrary.h"
#include "ProceduralMeshComponent.h"
#include "StaticMeshResources.h"
#include "RanwarBus.h"
#include "RanwarActivaDynamics.h"
#include "RanwarEnvironment.h"
#include "RanwarFareMeterDisplay.h"
#include "RanwarGame.h"
#include "RanwarTraffic.h"
#include "RanwarVehicleHeadlamps.h"
#include "RanwarVehicleWipers.h"
#include "ReferenceSkeleton.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
    constexpr double ChassisGroundClearance = 26.0;
    constexpr double StepHeight = 24.0;
    constexpr double ExitSpeed = 75.0;
    constexpr double CameraRestPitch = -11.0;
    constexpr float SlowCameraArmScale = 0.90f;
    constexpr float SlowVehicleFieldOfView = 76.0f;
    constexpr float FastVehicleFieldOfView = 81.0f;
    constexpr double KilometresPerHourToCentimetresPerSecond = 100000.0 / 3600.0;
    constexpr double GravityCm = 980.665;
    // With the upright front contact point following Honda's 1.96 m turning radius.
    constexpr double ActivaSteeringLock = 44.939558 * UE_PI / 180.0;
    constexpr double ActivaCaster = 27.5 * UE_PI / 180.0;
    constexpr double ActivaTrailM = 0.072;
    constexpr double ActivaRoadGrip = 0.79;
    constexpr double ActivaLeanAccel = 5.8;
    constexpr double ActivaGravity = 9.81;
    constexpr double ActivaAxle = RanwarActivaDynamics::WheelbaseM * 50.0;
    constexpr double MetaHumanSoleAllowance = 1.4;
    constexpr double ShoeBallAboveSupport = 2.2;
    constexpr double BusSteeringLimit = 35.0;
    constexpr double BusExitSpeed = 12.0;
    constexpr double CargoTailgateOpenAngle = -90.0;
    constexpr double CargoTailgateSpeed = 245.0;
    // MMRTA CNG auto-rickshaw and non-AC black-and-yellow taxi cards, effective 1 September 2026.
    constexpr FRanwarFareTariff MumbaiAutoTariff{1822};
    constexpr FRanwarFareTariff MumbaiTaxiTariff{2190};

    struct FActivaSteeringGeometry
    {
        FVector2D FrontContactFromRearM;
        double RoadAngle;
        double Curvature;
    };

    FActivaSteeringGeometry ActivaSteeringGeometry(double Steering)
    {
        const double SinCaster = FMath::Sin(ActivaCaster);
        const double CosCaster = FMath::Cos(ActivaCaster);
        const double Radius = RanwarActivaDynamics::FrontRadiusM;
        const double AxleOffset = Radius * SinCaster - ActivaTrailM * CosCaster;
        const double SinSteer = FMath::Sin(Steering);
        const double CosSteer = FMath::Cos(Steering);
        const FVector Axle(-CosCaster * SinSteer, CosSteer, -SinCaster * SinSteer);
        const double AxleGroundLength = FVector2D(Axle.X, Axle.Y).Size();
        // The canted fork moves the wheel center. The lowest point of the tilted tyre shifts again.
        const FVector2D WheelCenter(RanwarActivaDynamics::WheelbaseM + AxleOffset * CosCaster * (CosSteer - 1.0),
            AxleOffset * SinSteer);
        const FVector2D FrontContact = WheelCenter + FVector2D(Axle.X, Axle.Y) * (Radius * Axle.Z / AxleGroundLength);
        // The wheel plane intersects the road perpendicular to the projected axle.
        const double Curvature = -Axle.X / (FrontContact.X * Axle.Y - FrontContact.Y * Axle.X);
        return {FrontContact, FMath::Atan2(-Axle.X, Axle.Y), Curvature};
    }

    double ActivaSteeringLimit(double SpeedMps)
    {
        const double CurvatureLimit = ActivaLeanAccel / FMath::Max(FMath::Square(SpeedMps), UE_SMALL_NUMBER);
        if (CurvatureLimit >= ActivaSteeringGeometry(ActivaSteeringLock).Curvature)
        {
            return ActivaSteeringLock;
        }
        double Min = 0.0;
        double Max = ActivaSteeringLock;
        for (int32 Iteration = 0; Iteration < 14; ++Iteration)
        {
            const double Mid = (Min + Max) * 0.5;
            if (ActivaSteeringGeometry(Mid).Curvature <= CurvatureLimit)
            {
                Min = Mid;
            }
            else
            {
                Max = Mid;
            }
        }
        return Min;
    }

    double BusSteeringAngle(double SteeringInput, double Speed)
    {
        const double Gain = FMath::GetMappedRangeValueClamped(FVector2D(350.0, 1250.0),
            FVector2D(1.0, 0.46), FMath::Abs(Speed));
        return SteeringInput * BusSteeringLimit * Gain;
    }

    struct FVehicleSetup
    {
        const TCHAR* AssetName;
        FText Name;
        FVector ChassisExtent;
        FVector DriverHip;
        double DriverScale;
        double MaxSpeed;
        double ReverseSpeed;
        double Acceleration;
        double CameraDistance;
        double WheelRadius;
        int32 WheelCount;
        double MassKg;
        double WheelbaseCm;
        double Braking;
        double SteeringDegrees;
        double TireFriction;
    };

    const FVehicleSetup& SetupFor(ERanwarVehicleKind Kind, bool bDoubleDecker = false)
    {
        static const FVehicleSetup Hatchback{
            TEXT("Hatchback"), NSLOCTEXT("RanwarVehicle", "Hatchback", "Hatchback"),
            FVector(187.0, 82.0, 62.0), FVector(5.0, 35.0, 99.0), 0.72,
            2200.0, 425.0, 345.0, 620.0, 32.0, 4, 880.0, 243.5, 710.0, 34.0, 0.85
        };
        static const FVehicleSetup Rickshaw{
            TEXT("Rickshaw"), NSLOCTEXT("RanwarVehicle", "Rickshaw", "Auto-rickshaw"),
            FVector(134.0, 64.0, 76.0), FVector(18.5, 0.0, 74.5), 0.84,
            1300.0, 350.0, 255.0, 570.0, 25.0, 3, 350.0, 200.0, 525.0, 39.0, 0.73
        };
        static const FVehicleSetup CargoRickshaw{
            TEXT("CargoRickshaw"), NSLOCTEXT("RanwarVehicle", "CargoRickshaw", "Cargo rickshaw"),
            FVector(168.0, 78.0, 131.0), FVector(42.5, 0.0, 88.8), 0.85,
            1320.0, 280.0, 205.0, 645.0, 24.6, 3, 485.0, 212.0, 505.0, 37.0, 0.70
        };
        static const FVehicleSetup Motorcycle{
            TEXT("Motorcycle"), NSLOCTEXT("RanwarVehicle", "Motorcycle", "Motorcycle"),
            FVector(98.0, 37.0, 74.0), FVector(-10.0, 0.0, 86.5), 0.94,
            2440.0, 145.0, 430.0, 530.0, 31.0, 2, 123.0, 131.0, 630.0, 34.0, 0.84
        };
        static const FVehicleSetup Scooter{
            TEXT("Scooter"), NSLOCTEXT("RanwarVehicle", "Activa6G", "Honda Activa 6G"),
            FVector(91.6, 34.85, 68.5), FVector(-23.0, 0.0, 84.0), 0.94,
            RanwarActivaDynamics::MaxSpeedMps * 100.0, RanwarActivaDynamics::PaddleSpeedMps * 100.0,
            300.0, 510.0, RanwarActivaDynamics::FrontRadiusM * 100.0, 2,
            RanwarActivaDynamics::KerbMassKg, RanwarActivaDynamics::WheelbaseM * 100.0, 497.0,
            ActivaSteeringLock * 180.0 / UE_PI, 0.79
        };
        static const FVehicleSetup BestBus{
            TEXT("BestBus"), NSLOCTEXT("RanwarVehicle", "BestBus", "BEST bus"),
            FVector(435.0, 126.0, 153.0), FVector(365.0, 82.0, 155.0), 0.95,
            1250.0, 250.0, 245.0, 1080.0, 47.0, 4, 10400.0, 505.0, 510.0, BusSteeringLimit, 0.72
        };
        static const FVehicleSetup BestDoubleDecker{
            TEXT("BestDoubleDecker"), NSLOCTEXT("RanwarVehicle", "BestDoubleDecker", "BEST double-decker"),
            FVector(450.0, 126.0, 222.0), FVector(325.0, 61.1, 142.5), 0.95,
            1120.0, 250.0, 205.0, 1240.0, 46.0, 4, 12300.0, 510.0, 470.0, BusSteeringLimit, 0.70
        };
        static const FVehicleSetup Bicycle{
            TEXT("Bicycle"), NSLOCTEXT("RanwarVehicle", "Bicycle", "Bicycle"),
            FVector(94.0, 31.0, 68.0), FVector(-22.0, 0.0, 96.0), 0.94,
            720.0, 90.0, 150.0, 470.0, 34.0, 2, 16.0, 106.0, 440.0, 42.0, 0.69
        };
        switch (Kind)
        {
        case ERanwarVehicleKind::Rickshaw: return Rickshaw;
        case ERanwarVehicleKind::CargoRickshaw: return CargoRickshaw;
        case ERanwarVehicleKind::Motorcycle: return Motorcycle;
        case ERanwarVehicleKind::Scooter: return Scooter;
        case ERanwarVehicleKind::BestBus: return bDoubleDecker ? BestDoubleDecker : BestBus;
        case ERanwarVehicleKind::Bicycle: return Bicycle;
        default: return Hatchback;
        }
    }

    bool IsLeaningVehicle(ERanwarVehicleKind Kind)
    {
        return Kind == ERanwarVehicleKind::Scooter || Kind == ERanwarVehicleKind::Motorcycle
            || Kind == ERanwarVehicleKind::Bicycle;
    }

    double ProfileValue(double Value, double Default)
    {
        return FMath::IsFinite(Value) && Value > 0.0 ? Value : Default;
    }

    double RoadWheelAngle(double CenterSteering, double Wheelbase, double LateralOffset)
    {
        const double Curvature = FMath::Tan(CenterSteering) / Wheelbase;
        return FMath::Atan2(Wheelbase * Curvature, FMath::Max(0.25, 1.0 - LateralOffset * Curvature));
    }

    bool HasArticulatedWheelPair(const URanwarVehicleVisualProfile& Profile)
    {
        return Profile.Fork && Profile.FrontWheel && Profile.RearWheel;
    }

    double WheelRotation(double Rotation, double Travel, double Radius)
    {
        return FMath::UnwindRadians(Rotation + Travel / Radius);
    }

    FVector ChetakFrontContact(const URanwarVehicleVisualProfile& Profile, double Steering)
    {
        const FQuat Fork(Profile.SteeringAxis, Steering);
        const FVector WheelCenter = Profile.ForkPivot + Fork.RotateVector(Profile.FrontWheelPivot - Profile.ForkPivot);
        const FVector WheelAxis = Fork.RotateVector(FVector::RightVector);
        const FVector Down = FVector::VectorPlaneProject(-FVector::UpVector, WheelAxis).GetSafeNormal();
        return (WheelCenter + Down * Profile.FrontWheelRadius) * FVector(1.0, 1.0, 0.0);
    }

    double RoadAcceleration(double Speed, double Throttle, double TopSpeed, double ReverseSpeed,
        double Launch, double Brake, double Condition, bool bBraking)
    {
        const double Magnitude = FMath::Abs(Speed);
        if (bBraking || Speed * Throttle < 0.0)
        {
            return -FMath::Sign(Speed) * Brake;
        }
        if (FMath::Abs(Throttle) <= 0.06)
        {
            return -FMath::Sign(Speed) * (18.0 + 0.000022 * FMath::Square(Magnitude));
        }
        if (Throttle < 0.0)
        {
            return Magnitude < ReverseSpeed * -Throttle ? -Launch * 0.58 : Launch * 0.26;
        }
        const double AvailableSpeed = TopSpeed * (0.55 + 0.45 * Condition);
        const double SpeedRatio = FMath::Min(Magnitude / AvailableSpeed, 1.5);
        const double Drive = Launch * Throttle * (0.37 + 0.63 * Condition) * (1.0 - 0.67 * SpeedRatio);
        const double Drag = Launch * (0.03 + 0.30 * FMath::Square(SpeedRatio));
        return Drive - Drag;
    }

    double GripLimitedYaw(double Speed, double Steering, double Wheelbase, double LateralGrip)
    {
        const double Target = Speed * FMath::Tan(Steering) / Wheelbase;
        const double Limit = LateralGrip / FMath::Max(25.0, FMath::Abs(Speed));
        return FMath::Clamp(Target, -Limit, Limit);
    }

    FRanwarVehicleImpact RoadImpact(const FVector& Incoming, const FVector& OtherVelocity,
        const FVector& Normal, const FVector& ContactOffset, double HalfWidth, double Mass, double OtherMass)
    {
        const double MassShare = OtherMass > 0.0 ? OtherMass / (Mass + OtherMass) : 1.0;
        FRanwarVehicleImpact Result = ResolveRanwarVehicleImpact(Incoming, OtherVelocity, Normal,
            ContactOffset, HalfWidth, MassShare);
        if (FMath::Abs(Normal.Z) > 0.65 || Result.ClosingSpeed < 1.0)
        {
            return Result;
        }
        const FVector Outward = Normal.GetSafeNormal2D();
        const double Restitution = FMath::GetMappedRangeValueClamped(FVector2D(280.0, 1350.0),
            FVector2D(0.02, 0.14), Result.ClosingSpeed);
        const double DeltaSpeed = (1.0 + Restitution) * MassShare * Result.ClosingSpeed;
        Result.Velocity = Incoming + Outward * DeltaSpeed;
        if (OtherMass <= 0.0)
        {
            Result.Velocity -= FVector::VectorPlaneProject(Incoming, Outward) * 0.10;
        }
        // The reduced mass sets the pair's dissipated energy. A light vehicle
        // receives more of that energy per kilogram when struck by a heavy one.
        const double SpecificEnergy = 0.5 * (1.0 - FMath::Square(Restitution))
            * FMath::Square(MassShare * Result.ClosingSpeed * 0.01);
        Result.ConditionLoss = static_cast<float>(FMath::Clamp((SpecificEnergy - 6.0) * 0.47, 0.0, 48.0));
        Result.DentDepth = static_cast<float>(FMath::Clamp((SpecificEnergy - 17.0) * 0.39, 0.0, 28.0));
        return Result;
    }

    bool CanReadDentLod(const FStaticMeshLODResources& Lod)
    {
        const FPositionVertexBuffer& Positions = Lod.VertexBuffers.PositionVertexBuffer;
        const FStaticMeshVertexBuffer& Attributes = Lod.VertexBuffers.StaticMeshVertexBuffer;
        if (!Positions.GetVertexData() || !Attributes.GetTangentData() || !Attributes.GetTexCoordData()
            || Positions.GetNumVertices() != Attributes.GetNumVertices() || Attributes.GetNumTexCoords() == 0)
        {
            return false;
        }
        const int32 IndexCount = Lod.IndexBuffer.GetArrayView().Num();
        if (IndexCount <= 0)
        {
            return false;
        }
        bool bHasTriangles = false;
        for (const FStaticMeshSection& Section : Lod.Sections)
        {
            if (Section.NumTriangles == 0)
            {
                continue;
            }
            const uint64 SectionEnd = uint64(Section.FirstIndex) + 3 * uint64(Section.NumTriangles);
            if (SectionEnd > uint64(IndexCount) || Section.MaxVertexIndex >= Positions.GetNumVertices())
            {
                return false;
            }
            bHasTriangles = true;
        }
        return bHasTriangles;
    }

    FTransform ToComponentSpace(const FReferenceSkeleton& Reference, const TArray<FTransform>& Pose, int32 Bone)
    {
        FTransform Result = FTransform::Identity;
        while (Bone != INDEX_NONE)
        {
            Result *= Pose[Bone];
            Bone = Reference.GetParentIndex(Bone);
        }
        return Result;
    }

    void AimJoint(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose,
        FName JointName, FName ChildName, const FVector& TargetDirection)
    {
        const int32 Joint = Reference.FindBoneIndex(JointName);
        const int32 Child = Reference.FindBoneIndex(ChildName);
        if (Joint == INDEX_NONE || Child == INDEX_NONE)
        {
            return;
        }
        int32 Parent = Reference.GetParentIndex(Child);
        while (Parent != INDEX_NONE && Parent != Joint)
        {
            Parent = Reference.GetParentIndex(Parent);
        }
        if (Parent == INDEX_NONE)
        {
            return;
        }
        const FTransform Component = ToComponentSpace(Reference, Pose, Joint);
        const FVector CurrentDirection =
            (ToComponentSpace(Reference, Pose, Child).GetLocation() - Component.GetLocation()).GetSafeNormal();
        const FQuat ParentRotation = ToComponentSpace(Reference, Pose, Reference.GetParentIndex(Joint)).GetRotation();
        const FQuat Aim = FQuat::FindBetweenNormals(CurrentDirection, TargetDirection.GetSafeNormal());
        Pose[Joint].SetRotation((ParentRotation.Inverse() * Aim * Component.GetRotation()).GetNormalized());
    }

    void TurnJoint(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose, FName Joint, const FQuat& Turn)
    {
        const int32 Index = Reference.FindBoneIndex(Joint);
        if (Index != INDEX_NONE)
        {
            const FQuat Parent = ToComponentSpace(Reference, Pose, Reference.GetParentIndex(Index)).GetRotation();
            Pose[Index].SetRotation((Parent.Inverse() * Turn * Parent * Pose[Index].GetRotation()).GetNormalized());
        }
    }

    void ReachContact(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose,
        FName Upper, FName Lower, FName Endpoint, const FVector& Target, const FVector& Pole,
        FName Shoulder = NAME_None)
    {
        const int32 UpperIndex = Reference.FindBoneIndex(Upper);
        const int32 LowerIndex = Reference.FindBoneIndex(Lower);
        const int32 EndpointIndex = Reference.FindBoneIndex(Endpoint);
        if (UpperIndex == INDEX_NONE || LowerIndex == INDEX_NONE || EndpointIndex == INDEX_NONE)
        {
            return;
        }
        FVector Start = ToComponentSpace(Reference, Pose, UpperIndex).GetLocation();
        const FVector Middle = ToComponentSpace(Reference, Pose, LowerIndex).GetLocation();
        const FVector End = ToComponentSpace(Reference, Pose, EndpointIndex).GetLocation();
        const double UpperLength = FVector::Distance(Start, Middle);
        const double LowerLength = FVector::Distance(Middle, End);
        // Let the shoulder follow a distant grip before the arm approaches straight extension.
        const double ExtraReach = FVector::Distance(Start, Target) - 0.92 * (UpperLength + LowerLength);
        if (!Shoulder.IsNone() && ExtraReach > 0.0)
        {
            const int32 ShoulderIndex = Reference.FindBoneIndex(Shoulder);
            if (ShoulderIndex != INDEX_NONE)
            {
                const FVector Base = ToComponentSpace(Reference, Pose, ShoulderIndex).GetLocation();
                const FVector ShoulderOffset = Start - Base;
                const FQuat Swing = FQuat::FindBetweenVectors(ShoulderOffset, Target - Base);
                const double Limit = FMath::Min(FMath::DegreesToRadians(33.0),
                    FMath::Atan2(ExtraReach, ShoulderOffset.Size()));
                const double Fraction = FMath::Min(1.0, Limit / FMath::Max(0.01, Swing.GetAngle()));
                TurnJoint(Reference, Pose, Shoulder, FQuat::Slerp(FQuat::Identity, Swing, Fraction));
                Start = ToComponentSpace(Reference, Pose, UpperIndex).GetLocation();
            }
        }
        const FVector Offset = Target - Start;
        const FVector Axis = Offset.GetSafeNormal();
        const FVector Bend = (Pole - Axis * FVector::DotProduct(Pole, Axis)).GetSafeNormal();
        if (Axis.IsNearlyZero() || Bend.IsNearlyZero() || UpperLength < 0.1 || LowerLength < 0.1)
        {
            return;
        }
        const double Reach = FMath::Clamp(Offset.Size(), FMath::Abs(UpperLength - LowerLength) + 0.05,
            UpperLength + LowerLength - 0.05);
        const double Along = (FMath::Square(UpperLength) - FMath::Square(LowerLength) + FMath::Square(Reach)) / (2.0 * Reach);
        const FVector JointOffset = Axis * Along + Bend * FMath::Sqrt(FMath::Max(0.0, FMath::Square(UpperLength) - FMath::Square(Along)));
        AimJoint(Reference, Pose, Upper, Lower, JointOffset);
        const FVector SolvedMiddle = ToComponentSpace(Reference, Pose, LowerIndex).GetLocation();
        AimJoint(Reference, Pose, Lower, Endpoint, Start + Axis * Reach - SolvedMiddle);
    }

    void SetJointOrientation(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose,
        int32 Joint, const FQuat& Orientation)
    {
        const FQuat Parent = ToComponentSpace(Reference, Pose, Reference.GetParentIndex(Joint)).GetRotation();
        Pose[Joint].SetRotation((Parent.Inverse() * Orientation).GetNormalized());
    }

    void WrapFinger(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose, const FName (&Finger)[3],
        const FVector& Center, const FVector& Axis, const FVector& CurlAxis, double Radius, int32 Side)
    {
        for (SIZE_T Segment = 0; Segment < UE_ARRAY_COUNT(Finger); ++Segment)
        {
            const int32 Joint = Reference.FindBoneIndex(Finger[Segment]);
            if (Joint == INDEX_NONE)
            {
                return;
            }
            const FTransform Current = ToComponentSpace(Reference, Pose, Joint);
            const FVector Offset = FVector::VectorPlaneProject(Current.GetLocation() - Center, Axis);
            const double Distance = Offset.Size();
            if (Distance < UE_SMALL_NUMBER)
            {
                return;
            }
            const FVector Radial = Offset / Distance;
            const FVector Tangent = FVector::CrossProduct(CurlAxis, Radial);
            // Aim each phalanx around the cylinder while leaving room for the finger pad.
            const double Near = FMath::Min(1.0, Radius / Distance);
            const FVector Direction = Near * Tangent - FMath::Sqrt(1.0 - Near * Near) * Radial;
            if (Segment + 1 < UE_ARRAY_COUNT(Finger))
            {
                AimJoint(Reference, Pose, Finger[Segment], Finger[Segment + 1], Direction);
            }
            else
            {
                const FVector CurrentTip = Current.TransformVectorNoScale(-Side * FVector::ForwardVector);
                const FQuat Aim = FQuat::FindBetweenNormals(CurrentTip, Direction.GetSafeNormal());
                SetJointOrientation(Reference, Pose, Joint, Aim * Current.GetRotation());
            }
        }
    }

    bool FitMetaHumanGrip(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose,
        const FName Arm, const FName Elbow, const FName Hand, const FName Shoulder, int32 Side,
        const FVector& Center, const FVector& KnuckleAxis, const FVector& Forward, const FVector& ElbowPole, double Radius)
    {
        static const FName Left[][3] = {
            {TEXT("index_01_l"), TEXT("index_02_l"), TEXT("index_03_l")},
            {TEXT("middle_01_l"), TEXT("middle_02_l"), TEXT("middle_03_l")},
            {TEXT("ring_01_l"), TEXT("ring_02_l"), TEXT("ring_03_l")},
            {TEXT("pinky_01_l"), TEXT("pinky_02_l"), TEXT("pinky_03_l")},
            {TEXT("thumb_01_l"), TEXT("thumb_02_l"), TEXT("thumb_03_l")},
        };
        static const FName Right[][3] = {
            {TEXT("index_01_r"), TEXT("index_02_r"), TEXT("index_03_r")},
            {TEXT("middle_01_r"), TEXT("middle_02_r"), TEXT("middle_03_r")},
            {TEXT("ring_01_r"), TEXT("ring_02_r"), TEXT("ring_03_r")},
            {TEXT("pinky_01_r"), TEXT("pinky_02_r"), TEXT("pinky_03_r")},
            {TEXT("thumb_01_r"), TEXT("thumb_02_r"), TEXT("thumb_03_r")},
        };
        const auto& Fingers = Side > 0 ? Right : Left;
        const int32 Wrist = Reference.FindBoneIndex(Hand);
        const int32 Middle = Reference.FindBoneIndex(Fingers[1][0]);
        const int32 Index = Reference.FindBoneIndex(Fingers[0][0]);
        const int32 Pinky = Reference.FindBoneIndex(Fingers[3][0]);
        if (Wrist == INDEX_NONE || Middle == INDEX_NONE || Index == INDEX_NONE || Pinky == INDEX_NONE)
        {
            return false;
        }
        const TArray<FTransform>& Rest = Reference.GetRefBonePose();
        const FTransform RestWrist = ToComponentSpace(Reference, Rest, Wrist);
        const FVector RestPalm = ToComponentSpace(Reference, Rest, Middle).GetLocation() - RestWrist.GetLocation();
        const FVector RestAcross = ToComponentSpace(Reference, Rest, Index).GetLocation()
            - ToComponentSpace(Reference, Rest, Pinky).GetLocation();
        const FVector PalmForward = FVector::VectorPlaneProject(Forward, KnuckleAxis).GetSafeNormal();
        const FVector PalmDown = Side * FVector::CrossProduct(PalmForward, KnuckleAxis);
        if (RestPalm.IsNearlyZero() || RestAcross.IsNearlyZero() || PalmDown.IsNearlyZero())
        {
            return false;
        }

        // Both axes come from the grip. A forward-only wrist aim leaves palm roll dependent on the elbow.
        const FQuat RestFrame = FRotationMatrix::MakeFromXY(RestPalm, RestAcross).ToQuat();
        const FQuat GripFrame = FRotationMatrix::MakeFromXY(PalmForward, KnuckleAxis).ToQuat();
        const FVector WristTarget = Center - PalmForward * (0.75 * RestPalm.Size()) - PalmDown * (Radius + 1.30);
        ReachContact(Reference, Pose, Arm, Elbow, Hand, WristTarget, ElbowPole, Shoulder);
        const FTransform CurrentWrist = ToComponentSpace(Reference, Pose, Wrist);
        if (const int32 ElbowIndex = Reference.FindBoneIndex(Elbow); ElbowIndex != INDEX_NONE)
        {
            const FVector ForearmAxis = (CurrentWrist.GetLocation()
                - ToComponentSpace(Reference, Pose, ElbowIndex).GetLocation()).GetSafeNormal();
            const FVector LocalPalmDown = RestWrist.GetRotation().UnrotateVector(RestFrame.RotateVector(Side * FVector::UpVector));
            const FVector ExistingDown = FVector::VectorPlaneProject(
                CurrentWrist.TransformVectorNoScale(LocalPalmDown), ForearmAxis).GetSafeNormal();
            const FVector DesiredDown = FVector::VectorPlaneProject(PalmDown, ForearmAxis).GetSafeNormal();
            if (!ForearmAxis.IsNearlyZero() && !ExistingDown.IsNearlyZero() && !DesiredDown.IsNearlyZero())
            {
                const double Twist = FMath::Atan2(FVector::DotProduct(ForearmAxis, FVector::CrossProduct(ExistingDown, DesiredDown)),
                    FVector::DotProduct(ExistingDown, DesiredDown));
                TurnJoint(Reference, Pose, Elbow, FQuat(ForearmAxis, FMath::Clamp(Twist, -1.35, 1.35)));
            }
        }
        SetJointOrientation(Reference, Pose, Wrist, GripFrame * RestFrame.Inverse() * RestWrist.GetRotation());

        const FVector CurlAxis = FVector::CrossProduct(PalmForward, PalmDown);
        for (int32 Finger = 0; Finger < 4; ++Finger)
        {
            WrapFinger(Reference, Pose, Fingers[Finger], Center, KnuckleAxis, CurlAxis, Radius + 0.65, Side);
        }
        WrapFinger(Reference, Pose, Fingers[4], Center, KnuckleAxis, -CurlAxis, Radius + 0.60, Side);
        return true;
    }

    void AlignFoot(const FReferenceSkeleton& Reference, TArray<FTransform>& Pose,
        const FName Foot, const FName Toe, const FVector& Direction)
    {
        const int32 Ankle = Reference.FindBoneIndex(Foot);
        const int32 Ball = Reference.FindBoneIndex(Toe);
        if (Ankle == INDEX_NONE || Ball == INDEX_NONE)
        {
            return;
        }
        const TArray<FTransform>& Rest = Reference.GetRefBonePose();
        const FTransform RestAnkle = ToComponentSpace(Reference, Rest, Ankle);
        const FVector RestDirection = ToComponentSpace(Reference, Rest, Ball).GetLocation() - RestAnkle.GetLocation();
        const FQuat Aim = FQuat::FindBetweenNormals(RestDirection.GetSafeNormal(), Direction.GetSafeNormal());
        SetJointOrientation(Reference, Pose, Ankle, Aim * RestAnkle.GetRotation());
    }

    struct FDriverContacts
    {
        // Right-side offsets in centimeters from the ground-centered vehicle mesh origin.
        FVector GripCenter;
        FVector GripInward;
        double GripRadius;
        FVector Ankle;
        double TorsoPitch;
        double KneeSpread;
        double ToeSlope;
        // Measured surface under the ball of the right shoe, and seat anchor for rigs without a profile hip.
        FVector FootSupport = FVector::ZeroVector;
        FVector SeatHip = FVector::ZeroVector;
    };

    FDriverContacts ContactsFor(ERanwarVehicleKind Kind, bool bDetailed, bool bDoubleDecker)
    {
        // Grip centerlines/radii come from the visible cylinder or steering wheel mesh.
        switch (Kind)
        {
        case ERanwarVehicleKind::Rickshaw:
            return { FVector(57.5, 21.5, 86.7), FVector(0.0, -1.0, 0.0), 2.4,
                FVector(34.0, 10.5, 55.5), 23.0, 0.25, 0.48 };
        case ERanwarVehicleKind::CargoRickshaw:
            return { FVector(103.7, 33.8, 101.7), FVector(0.0, -1.0, 0.0), 2.0,
                FVector(89.0, 26.0, 64.5), 24.0, 0.25, 0.38 };
        case ERanwarVehicleKind::Bicycle:
            return {FVector(45.0, 24.0, 101.0), FVector::ZeroVector, 1.5,
                FVector(-3.0, 11.0, 24.0), 22.0, 0.31, 0.08};
        case ERanwarVehicleKind::Motorcycle:
            return bDetailed
                ? FDriverContacts{ FVector(29.55, 32.5, 106.91), FVector(0.40, -1.0, 0.025), 1.8,
                    FVector(-27.0, 21.0, 39.5), 50.0, 0.90, 0.31 }
                : FDriverContacts{ FVector(51.1, 30.95, 101.4), FVector(0.0, -1.0, 0.0), 1.8,
                    FVector(-13.5, 23.0, 37.5), 41.0, 0.90, 0.31 };
        case ERanwarVehicleKind::Scooter:
            return bDetailed
                ? FDriverContacts{ FVector(20.88, 28.8, 97.55), FVector(0.31, -1.0, 0.01), 1.8,
                    FVector(-4.0, 14.8, 41.6), 44.0, 0.26, 0.50 }
                : FDriverContacts{ FVector(33.1, 30.85, 105.8), FVector(0.0, -1.0, 0.0), 1.8,
                    FVector(26.7, 14.1, 36.4), 33.0, 0.26, 0.50 };
        case ERanwarVehicleKind::BestBus:
            if (bDoubleDecker)
            {
                // The old coach's wheel tilts forward across the cab, above the exposed pedals.
                return {FVector(396.23, 15.84, 163.36), FVector(-0.595, -0.707, -0.382), 1.8,
                    FVector(405.0, 13.0, 92.5), 14.0, 0.25, 0.22};
            }
            // Contacts at ten and two on the 23 cm rim around the inclined coach steering column.
            return { FVector(411.08, 11.50, 173.54), FVector(0.436, -0.866, 0.244), 1.85,
                FVector(415.0, 15.0, 104.0), 12.0, 0.25, 0.17 };
        default:
            return { FVector(50.05, 13.2, 120.17), FVector(0.283, -0.442, 0.852), 1.8,
                FVector(47.5, 8.5, 65.0), 35.0, 0.18, 0.31 };
        }
    }

    FDriverContacts ModelDriverContacts(ERanwarVehicleKind Kind, const URanwarVehicleVisualProfile* Profile,
        bool bDoubleDecker)
    {
        FDriverContacts Contacts = ContactsFor(Kind, Profile != nullptr, bDoubleDecker);
        if (!Profile)
        {
            return Contacts;
        }
        static const FName Activa(TEXT("Activa6GProfile"));
        static const FName Chetak(TEXT("/Game/Ranwar/Vehicles/Licensed/chetak_classic_v001/Profile"));
        static const FName Tevy(TEXT("/Game/Ranwar/Vehicles/TevyDeliveryScooter/Profile"));
        static const FName Bullet(TEXT("/Game/Ranwar/Vehicles/Licensed/royal_enfield_bullet_350/Profile"));
        static const FName Classic(TEXT("/Game/Ranwar/Vehicles/Licensed/royal_enfield_classic_350/Profile"));
        static const FName Yamaha(TEXT("/Game/Ranwar/Vehicles/Licensed/yamaha_rx100/Profile"));
        static const FName Pulsar(TEXT("/Game/Ranwar/Vehicles/Licensed/pulsar_135_ls_2/Profile"));
        const FName Package = Profile->GetOutermost()->GetFName();
        if (Profile->GetFName() == Activa)
        {
            Contacts = {FVector(28.8, 27.9, 102.7), FVector(0.02, -0.119, 0.002), 1.7,
                FVector(7.5, 12.1, 33.4), 20.0, 0.26, 0.02, FVector(17.5, 12.1, 28.7)};
        }
        else if (Package == Chetak)
        {
            Contacts.TorsoPitch = 16.0;
            Contacts.ToeSlope = 0.02;
            Contacts.FootSupport = FVector(14.0, 13.0, 30.5);
        }
        else if (Package == Tevy)
        {
            Contacts.TorsoPitch = 21.0;
            Contacts.KneeSpread = 0.34;
            Contacts.ToeSlope = 0.02;
            Contacts.FootSupport = FVector(8.0, 12.0, 29.2);
        }
        else if (Package == Bullet)
        {
            Contacts = { FVector(33.0, 33.8, 109.5), FVector(0.253, -0.964, 0.084), 1.47,
                FVector(-12.4, 26.5, 34.4), 14.0, 0.83, 0.16, FVector(-12.4, 26.5, 28.7) };
        }
        else if (Package == Classic)
        {
            Contacts.TorsoPitch = 18.0;
            Contacts.KneeSpread = 0.72;
            Contacts.ToeSlope = 0.15;
            Contacts.FootSupport = FVector(-14.2, 22.0, 31.0);
        }
        else if (Package == Yamaha)
        {
            Contacts = { FVector(18.0, 24.5, 99.1), FVector(0.40, -0.91, 0.08), 1.65,
                FVector(-17.0, 21.0, 37.5), 24.0, 0.71, 0.18,
                FVector(-7.8, 21.5, 31.1), FVector(-33.0, 0.0, 89.5) };
        }
        else if (Package == Pulsar)
        {
            Contacts = { FVector(20.5, 33.5, 100.8), FVector(0.43, -0.90, -0.04), 1.65,
                FVector(-21.0, 21.0, 36.0), 35.0, 0.67, 0.20,
                FVector(-12.4, 20.3, 29.0), FVector(-36.0, 0.0, 88.0) };
        }
        else if (Kind == ERanwarVehicleKind::Bicycle)
        {
            Contacts.TorsoPitch = 28.0;
            Contacts.KneeSpread = 0.27;
        }
        return Contacts;
    }

    void FitSeatedPose(UPoseableMeshComponent& Rider, const USkeletalMesh& Rig, ERanwarVehicleKind Kind,
        bool bMetaHuman, const URanwarVehicleVisualProfile* Profile, const USceneComponent* Fork, double SteerAngle,
        bool bDoubleDecker = false, const RanwarDriverPose::FAmbientCab* Cab = nullptr,
        const FVector* PedalContacts = nullptr)
    {
        const FReferenceSkeleton& Reference = Rig.GetRefSkeleton();
        TArray<FTransform>& Pose = Rider.BoneSpaceTransforms;
        Pose = Reference.GetRefBonePose();
        FDriverContacts Contacts = ModelDriverContacts(Kind, Profile, bDoubleDecker);
        const bool bAuthoredGrip = Profile && Fork && !Cab && Profile->DriverRightGripInward.IsNormalized();
        if (bAuthoredGrip)
        {
            Contacts.GripCenter = Profile->DriverRightGrip;
            Contacts.GripInward = Profile->DriverRightGripInward;
        }
        const double CenterY = Cab ? Cab->Hip.Y
            : Profile && !Profile->DriverHip.IsNearlyZero() ? Profile->DriverHip.Y : SetupFor(Kind, bDoubleDecker).DriverHip.Y;
        if (Cab)
        {
            const double Tilt = FMath::DegreesToRadians(Cab->SteeringTiltDegrees);
            // Ten and two on the inclined steering rim, measured from the right-hand seat.
            Contacts.GripCenter = FVector(Cab->SteeringCenter.X + Cab->SteeringRadius * 0.5 * FMath::Sin(Tilt),
                Cab->SteeringRadius * 0.866, Cab->SteeringCenter.Z + Cab->SteeringRadius * 0.5 * FMath::Cos(Tilt));
            Contacts.Ankle = FVector(Cab->RightAnkle.X, Cab->RightAnkle.Y - CenterY, Cab->RightAnkle.Z);
        }
        const FTransform& RiderTransform = Rider.GetRelativeTransform();
        const FVector Right = RiderTransform.InverseTransformVectorNoScale(FVector::RightVector);
        const FVector Up = RiderTransform.InverseTransformVectorNoScale(FVector::UpVector);
        const FQuat Lean(Right, FMath::DegreesToRadians(Contacts.TorsoPitch + FMath::Abs(SteerAngle) * 0.28));
        const FQuat Twist(Up, FMath::DegreesToRadians(SteerAngle * 0.8));
        const FQuat Torso = Twist * Lean;
        const FQuat CounterTurn = Torso.Inverse();
        if (bMetaHuman)
        {
            // Spread the lean through the clothed spine and keep the gaze forward without a sharp bend at the collar.
            static const FName Spine[] = {TEXT("spine_01"), TEXT("spine_02"), TEXT("spine_03"), TEXT("spine_04"), TEXT("spine_05")};
            static constexpr double SpineWeights[] = {0.52, 0.25, 0.14, 0.07, 0.02};
            for (SIZE_T Index = 0; Index < UE_ARRAY_COUNT(Spine); ++Index)
            {
                TurnJoint(Reference, Pose, Spine[Index], FQuat::Slerp(FQuat::Identity, Torso, SpineWeights[Index]));
            }
            TurnJoint(Reference, Pose, TEXT("neck_01"), FQuat::Slerp(FQuat::Identity, CounterTurn, 0.28));
            TurnJoint(Reference, Pose, TEXT("neck_02"), FQuat::Slerp(FQuat::Identity, CounterTurn, 0.32));
            TurnJoint(Reference, Pose, TEXT("head"), FQuat::Slerp(FQuat::Identity, CounterTurn, 0.22));
        }
        else
        {
            TurnJoint(Reference, Pose, TEXT("Spine"), Torso);
            TurnJoint(Reference, Pose, TEXT("Neck"), CounterTurn);
        }

        // Use the seated hip offset to center the contacts on right-hand-drive controls as well.
        const double GripCenterY = bAuthoredGrip ? 0.0 : (Cab ? Cab->SteeringCenter.Y : CenterY);
        for (int32 Side = -1; Side <= 1; Side += 2)
        {
            const bool bRight = Side > 0;
            const auto Bone = [bMetaHuman, bRight](const TCHAR* LeftBone, const TCHAR* RightBone,
                const TCHAR* MetaHumanLeft, const TCHAR* MetaHumanRight)
            {
                return FName(bMetaHuman ? (bRight ? MetaHumanRight : MetaHumanLeft) : (bRight ? RightBone : LeftBone));
            };
            FVector GripCenter(Contacts.GripCenter.X, GripCenterY + Side * Contacts.GripCenter.Y, Contacts.GripCenter.Z);
            FVector GripInward(Contacts.GripInward.X, Side * Contacts.GripInward.Y, Contacts.GripInward.Z);
            FVector HandDirection = FVector::ForwardVector;
            FVector LegacyWrist = GripCenter - FVector(4.0, 0.0, -0.6);
            if (Profile && Fork)
            {
                const FTransform& ForkTransform = Fork->GetRelativeTransform();
                GripCenter = ForkTransform.TransformPosition(GripCenter - Profile->ForkPivot);
                LegacyWrist = ForkTransform.TransformPosition(LegacyWrist - Profile->ForkPivot);
                GripInward = ForkTransform.TransformVectorNoScale(GripInward);
                HandDirection = ForkTransform.TransformVectorNoScale(HandDirection);
            }
            const FName Arm = Bone(TEXT("LeftUpperArm"), TEXT("RightUpperArm"), TEXT("upperarm_l"), TEXT("upperarm_r"));
            const FName Shoulder = Bone(TEXT("LeftShoulder"), TEXT("RightShoulder"), TEXT("clavicle_l"), TEXT("clavicle_r"));
            const FName Elbow = Bone(TEXT("LeftLowerArm"), TEXT("RightLowerArm"), TEXT("lowerarm_l"), TEXT("lowerarm_r"));
            const FName Hand = Bone(TEXT("LeftHand"), TEXT("RightHand"), TEXT("hand_l"), TEXT("hand_r"));
            const FVector ElbowPole = RiderTransform.InverseTransformVectorNoScale(FVector(-0.20, Side * 0.65, -1.0));
            const FVector HandForward = RiderTransform.InverseTransformVectorNoScale(HandDirection);
            const bool bFitGrip = bMetaHuman && FitMetaHumanGrip(Reference, Pose, Arm, Elbow, Hand, Shoulder, Side,
                RiderTransform.InverseTransformPosition(GripCenter),
                RiderTransform.InverseTransformVectorNoScale(GripInward).GetSafeNormal(), HandForward, ElbowPole,
                Contacts.GripRadius / RiderTransform.GetScale3D().X);
            if (const int32 HandIndex = Reference.FindBoneIndex(Hand); !bFitGrip && HandIndex != INDEX_NONE)
            {
                ReachContact(Reference, Pose, Arm, Elbow, Hand, RiderTransform.InverseTransformPosition(LegacyWrist),
                    ElbowPole, Shoulder);
                const FQuat Facing = FQuat::FindBetweenNormals(Side * Right, HandForward);
                const FQuat Rest = ToComponentSpace(Reference, Reference.GetRefBonePose(), HandIndex).GetRotation();
                const FQuat Current = ToComponentSpace(Reference, Pose, HandIndex).GetRotation();
                TurnJoint(Reference, Pose, Hand, Facing * Rest * Current.Inverse());
            }

            const FName Leg = Bone(TEXT("LeftUpperLeg"), TEXT("RightUpperLeg"), TEXT("thigh_l"), TEXT("thigh_r"));
            const FName Knee = Bone(TEXT("LeftLowerLeg"), TEXT("RightLowerLeg"), TEXT("calf_l"), TEXT("calf_r"));
            const FName Foot = Bone(TEXT("LeftFoot"), TEXT("RightFoot"), TEXT("foot_l"), TEXT("foot_r"));
            const FName Toe = Bone(TEXT("LeftToes"), TEXT("RightToes"), TEXT("ball_l"), TEXT("ball_r"));
            FVector Ankle(Contacts.Ankle.X, CenterY + Side * Contacts.Ankle.Y,
                Contacts.Ankle.Z + (bMetaHuman ? MetaHumanSoleAllowance : 0.0));
            FVector ToeDirection(1.0, Side * 0.12, -Contacts.ToeSlope);
            if (PedalContacts || !Contacts.FootSupport.IsNearlyZero())
            {
                const int32 FootIndex = Reference.FindBoneIndex(Foot);
                const int32 ToeIndex = Reference.FindBoneIndex(Toe);
                if (FootIndex != INDEX_NONE && ToeIndex != INDEX_NONE)
                {
                    const TArray<FTransform>& Rest = Reference.GetRefBonePose();
                    const double FootLength = FVector::Distance(ToComponentSpace(Reference, Rest, FootIndex).GetLocation(),
                        ToComponentSpace(Reference, Rest, ToeIndex).GetLocation()) * RiderTransform.GetScale3D().X;
                    const FVector Support = PedalContacts ? PedalContacts[bRight ? 1 : 0]
                        : FVector(Contacts.FootSupport.X, CenterY + Side * Contacts.FootSupport.Y, Contacts.FootSupport.Z);
                    ToeDirection = (PedalContacts ? FVector(1.0, Side * 0.06, -0.28) : ToeDirection).GetSafeNormal();
                    // The ankle trails the shoe's contact on the pedal, peg or deck.
                    Ankle = Support + FVector::UpVector * ShoeBallAboveSupport - ToeDirection * FootLength;
                }
            }
            ReachContact(Reference, Pose, Leg, Knee, Foot, RiderTransform.InverseTransformPosition(Ankle),
                RiderTransform.InverseTransformVectorNoScale(FVector(1.0, Side * Contacts.KneeSpread, 0.28)));
            AlignFoot(Reference, Pose, Foot, Toe, RiderTransform.InverseTransformVectorNoScale(ToeDirection));
        }
        Rider.MarkRefreshTransformDirty();
        Rider.RefreshBoneTransforms();
    }
}

bool RanwarDriverPose::FitAmbient(UPoseableMeshComponent& Rider, USkeletalMesh& Mesh, ERanwarVehicleKind Kind,
    const FAmbientCab* Cab)
{
    const FReferenceSkeleton& Reference = Mesh.GetRefSkeleton();
    const TArray<FTransform>& Pose = Reference.GetRefBonePose();
    const bool bMetaHuman = Reference.FindBoneIndex(TEXT("pelvis")) != INDEX_NONE;
    const int32 Hip = Reference.FindBoneIndex(bMetaHuman ? TEXT("pelvis") : TEXT("Hips"));
    const int32 Foot = Reference.FindBoneIndex(bMetaHuman ? TEXT("foot_l") : TEXT("LeftFoot"));
    const int32 Toe = Reference.FindBoneIndex(bMetaHuman ? TEXT("ball_l") : TEXT("LeftToes"));
    if (Hip == INDEX_NONE || Foot == INDEX_NONE || Toe == INDEX_NONE)
    {
        return false;
    }
    const FVector Forward = (ToComponentSpace(Reference, Pose, Toe).GetLocation()
        - ToComponentSpace(Reference, Pose, Foot).GetLocation()).GetSafeNormal2D();
    if (Forward.IsNearlyZero())
    {
        return false;
    }
    const FVehicleSetup& Spec = SetupFor(Kind);
    const FVector HipPosition = Cab ? Cab->Hip : Spec.DriverHip;
    const double Scale = Cab ? Cab->DriverScale : Spec.DriverScale;
    const FQuat Facing(FVector::UpVector, -FMath::Atan2(Forward.Y, Forward.X));
    Rider.SetSkinnedAssetAndUpdate(&Mesh, true);
    Rider.SetRelativeScale3D(FVector(Scale));
    Rider.SetRelativeRotation(Facing);
    Rider.SetRelativeLocation(HipPosition
        - Facing.RotateVector(ToComponentSpace(Reference, Pose, Hip).GetLocation() * Scale));
    FitSeatedPose(Rider, Mesh, Kind, bMetaHuman, nullptr, nullptr, 0.0, false, Cab);
    Rider.SetVisibility(true);
    return true;
}

bool URanwarVehicleVisualProfile::HasValidGeometry() const
{
    if (!Body || DriverHip.ContainsNaN() || HeadlampForkOffset.ContainsNaN()
        || (!HeadlampForkOffset.IsNearlyZero() && !Fork)
        || (Fork && (ForkPivot.ContainsNaN() || !SteeringAxis.IsNormalized())))
    {
        return false;
    }
    if ((!DriverRightGrip.IsNearlyZero() || !DriverRightGripInward.IsNearlyZero())
        && (!Fork || DriverRightGrip.ContainsNaN() || DriverRightGrip.Y <= 0.0
            || !DriverRightGripInward.IsNormalized() || DriverRightGripInward.Y >= 0.0))
    {
        return false;
    }
    if (BicycleGearRatio != 0.0 && (Family != ERanwarVehicleKind::Bicycle || !HasArticulatedWheelPair(*this)
        || !(BicycleGearRatio >= 0.5 && BicycleGearRatio <= 8.13) || BicyclePedalContact.ContainsNaN()))
    {
        return false;
    }
    if (BicycleDynamics.DryMassKg != 0.0 && (BicycleGearRatio <= 0.0 || !BicycleDynamics.IsValid()
        || BicycleDynamics.DryCenterCm.X <= RearWheelPivot.X || BicycleDynamics.DryCenterCm.X >= FrontWheelPivot.X
        || BicycleDynamics.RiderCenterCm.X <= RearWheelPivot.X || BicycleDynamics.RiderCenterCm.X >= FrontWheelPivot.X))
    {
        return false;
    }
    if (!K7DoorLeaves.IsEmpty())
    {
        if (Family != ERanwarVehicleKind::BestBus || K7DoorLeaves.Num() != 4)
        {
            return false;
        }
        for (const FRanwarK7DoorLeaf& Leaf : K7DoorLeaves)
        {
            if (!Leaf.Mesh || Leaf.Pivot.ContainsNaN() || !FMath::IsFinite(Leaf.OpenYawDegrees)
                || FMath::Abs(Leaf.OpenYawDegrees) < 60.0 || FMath::Abs(Leaf.OpenYawDegrees) > 110.0)
            {
                return false;
            }
        }
    }
    if (HasArticulatedWheelPair(*this))
    {
        return !FrontWheelPivot.ContainsNaN() && !RearWheelPivot.ContainsNaN()
            && FrontWheelRadius >= 10.0 && FrontWheelRadius <= 60.0
            && RearWheelRadius >= 10.0 && RearWheelRadius <= 60.0;
    }
    const int32 Count = RoadWheelMeshes.Num();
    if (Count < 2 || Count > 8 || RoadWheelPivots.Num() != Count || RoadWheelRadii.Num() != Count
        || SteeredWheelCount < 1 || SteeredWheelCount >= Count || (Fork && SteeredWheelCount != 1))
    {
        return false;
    }
    for (int32 Index = 0; Index < Count; ++Index)
    {
        if (!RoadWheelMeshes[Index] || RoadWheelPivots[Index].ContainsNaN()
            || !(RoadWheelRadii[Index] >= 8.0 && RoadWheelRadii[Index] <= 70.0))
        {
            return false;
        }
    }
    return true;
}

ARanwarVehicle::ARanwarVehicle()
    : CameraPitch(CameraRestPitch)
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;

    Chassis = CreateDefaultSubobject<UBoxComponent>(TEXT("Chassis"));
    SetRootComponent(Chassis);
    Chassis->InitBoxExtent(SetupFor(VehicleKind).ChassisExtent);
    Chassis->SetCollisionProfileName(UCollisionProfile::BlockAllDynamic_ProfileName);
    Chassis->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Chassis->SetGenerateOverlapEvents(false);

    VehicleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VehicleMesh"));
    VehicleMesh->SetupAttachment(Chassis);
    VehicleMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GlassWipers = CreateDefaultSubobject<URanwarVehicleWipersComponent>(TEXT("GlassWipers"));
    FareDisplay = CreateDefaultSubobject<URanwarFareMeterDisplayComponent>(TEXT("FareDisplay"));
    Headlamps = CreateDefaultSubobject<URanwarVehicleHeadlamps>(TEXT("Headlamps"));

    RearViewMirrors = CreateDefaultSubobject<URanwarVehicleMirrors>(TEXT("RearViewMirrors"));
    BulletInstruments = CreateDefaultSubobject<URanwarBulletInstruments>(TEXT("BulletInstruments"));
    VisualFork = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VisualFork"));
    VisualFork->SetupAttachment(VehicleMesh);
    VisualFrontWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VisualFrontWheel"));
    VisualFrontWheel->SetupAttachment(VisualFork);
    VisualRearWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VisualRearWheel"));
    VisualRearWheel->SetupAttachment(VehicleMesh);
    for (UStaticMeshComponent* Visual : {VisualFork.Get(), VisualFrontWheel.Get(), VisualRearWheel.Get()})
    {
        Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Visual->SetGenerateOverlapEvents(false);
        Visual->SetCanEverAffectNavigation(false);
    }

    StandInBody = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StandInBody"));
    StandInBody->SetupAttachment(VehicleMesh);
    StandInBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Body(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Wheel(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    StandInBody->SetStaticMesh(Body.Object);
    for (int32 Index = 0; Index < 4; ++Index)
    {
        const FName ComponentName(*FString::Printf(TEXT("StandInWheel%d"), Index));
        UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(ComponentName);
        Part->SetupAttachment(VehicleMesh);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetStaticMesh(Wheel.Object);
        Part->SetRelativeRotation(FRotator(0.0, 0.0, 90.0));
        StandInWheels.Add(Part);
    }

    SeatedDriver = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("SeatedDriver"));
    SeatedDriver->SetupAttachment(VehicleMesh);
    SeatedDriver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SeatedDriver->SetVisibility(false);

    Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("VehicleFollowArm"));
    Arm->SetupAttachment(Chassis);
    Arm->SetRelativeLocation(FVector(0.0, 0.0, 51.0));
    Arm->SetRelativeRotation(FRotator(CameraRestPitch, 0.0, 0.0));
    Arm->ProbeSize = 16.0f;
    Arm->bUsePawnControlRotation = false;
    Arm->bDoCollisionTest = true;
    Arm->bEnableCameraLag = true;
    Arm->CameraLagSpeed = 8.0f;
    Arm->CameraLagMaxDistance = 65.0f;
    DriverCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("VehicleCamera"));
    DriverCamera->SetupAttachment(Arm, USpringArmComponent::SocketName);
    DriverCamera->SetFieldOfView(SlowVehicleFieldOfView);
}

void ARanwarVehicle::BeginPlay()
{
    Super::BeginPlay();
    SetVehicleKind(VehicleKind);
}

void ARanwarVehicle::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    RearViewMirrors->Stop();
    StopEngineAudio();
    if (EndPlayReason == EEndPlayReason::Destroyed)
    {
        if (ARanwarCharacter* Character = Driver.Get())
        {
            AController* Player = GetController();
            FVector ExitLocation;
            const bool bClear = FindExitLocation(*Character, ExitLocation);
            Driver.Reset();
            RestoreDriver(*Character, bClear ? &ExitLocation : nullptr);
            if (IsValid(Player))
            {
                Player->Possess(Character);
            }
        }
    }
    if (ARanwarBus* Bus = DrivenBus.Get(); Bus && Bus->GetAttachParentActor() == this)
    {
        Bus->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
    }
    Super::EndPlay(EndPlayReason);
}

void ARanwarVehicle::SetVehicleKind(ERanwarVehicleKind Kind, URanwarVehicleVisualProfile* AuthoredProfile)
{
    if (HasDriver() || (DrivenBus.IsValid() && Kind != ERanwarVehicleKind::BestBus))
    {
        return;
    }
    const bool bDoubleDecker = IsDoubleDecker();
    const FVehicleSetup& Spec = SetupFor(Kind, bDoubleDecker);
    const bool bActiva = Kind == ERanwarVehicleKind::Scooter;
    const bool bKeepAssignedMesh = VehicleKind == Kind && VehicleMesh->GetStaticMesh() != nullptr;
    URanwarVehicleVisualProfile* Detailed = AuthoredProfile;
    const bool bDefaultTaxi = Kind == ERanwarVehicleKind::Hatchback && !AuthoredProfile;
    if (bDefaultTaxi)
    {
        constexpr TCHAR Package[] = TEXT("/Game/Ranwar/Vehicles/Licensed/wagonr_taxi/Profile");
        if (FPackageName::DoesPackageExist(Package, nullptr, false))
        {
            Detailed = LoadObject<URanwarVehicleVisualProfile>(nullptr,
                TEXT("/Game/Ranwar/Vehicles/Licensed/wagonr_taxi/Profile.Profile"));
        }
    }
    else if (!Detailed && Spec.WheelCount == 2)
    {
        const FString ProfileName = bActiva ? TEXT("Activa6GProfile") : FString(Spec.AssetName) + TEXT("VinishProfile");
        const FString ProfilePackage = FString(TEXT("/Game/Ranwar/Vehicles/")) + ProfileName;
        if (FPackageName::DoesPackageExist(ProfilePackage, nullptr, false))
        {
            Detailed = LoadObject<URanwarVehicleVisualProfile>(nullptr, *(ProfilePackage + TEXT(".") + ProfileName));
        }
    }
    if (Detailed && !Detailed->HasValidGeometry())
    {
        Detailed = nullptr;
    }
    if (VehicleKind != Kind || Detailed != VisualProfile.Get())
    {
        FareMeter.Reset();
        FareClock.Reset();
        if (DamagedBody)
        {
            DamagedBody->DestroyComponent();
            DamagedBody = nullptr;
        }
        PanelDents.Reset();
        VehicleMesh->SetVisibility(true);
        LateralImpactVelocity = FVector::ZeroVector;
        ImpactTurnRate = 0.0;
        LastImpactActor.Reset();
        LastImpactAt = -1.0;
        Condition = 100.0f;
        ForwardSpeed = RoadSteering = RoadSideSpeed = RoadLean = RoadPitch = 0.0;
        ActivaSteering = ActivaSideSpeed = ActivaYawRate = ActivaLean = ActivaBump = ActivaRollKick = 0.0;
        ActivaRoadPitch = ActivaViewPitch = 0.0;
        ActivaFallHold = 0.0;
        bActivaDown = false;
        VehicleMesh->SetRelativeRotation(FRotator::ZeroRotator);
    }
    VehicleKind = Kind;
    Chassis->SetBoxExtent(Spec.ChassisExtent);
    VehicleMesh->SetRelativeLocation(FVector(0.0, 0.0, -RideHeight()));
    Arm->TargetArmLength = static_cast<float>(Spec.CameraDistance) * SlowCameraArmScale;

    const bool bAttachedBus = IsBus() && !AuthoredProfile;
    if (bAttachedBus)
    {
        Chassis->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        VehicleMesh->SetStaticMesh(nullptr);
        GlassWipers->Configure(*VehicleMesh);
        FareDisplay->Configure(*VehicleMesh, false);
        SetDetailedVisual(nullptr);
        ConfigureDriving(nullptr);
        Headlamps->Configure(*VehicleMesh, Kind, Spec.ChassisExtent);
        StandInBody->SetVisibility(false);
        for (UStaticMeshComponent* Wheel : StandInWheels)
        {
            Wheel->SetVisibility(false);
        }
        // The spring arm follows the driving pawn above the attached coach roof.
        const double CameraPivotHeight = bDoubleDecker ? 530.0 : 385.0;
        Arm->SetRelativeLocation(FVector(0.0, 0.0, CameraPivotHeight - RideHeight()));
        return;
    }

    Chassis->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Arm->SetRelativeLocation(FVector(0.0, 0.0, IsBus() ? (385.0 - RideHeight()) : (IsCargoRickshaw() ? 120.0 : 58.0)));
    if (!bKeepAssignedMesh || Detailed != VisualProfile.Get())
    {
        SetDetailedVisual(Detailed);
        if (!VisualProfile)
        {
            const FString Package = FString(TEXT("/Game/Ranwar/Vehicles/")) + Spec.AssetName;
            UStaticMesh* Asset = FPackageName::DoesPackageExist(Package, nullptr, false)
                ? LoadObject<UStaticMesh>(nullptr, *(Package + TEXT(".") + Spec.AssetName)) : nullptr;
            VehicleMesh->SetStaticMesh(Asset);
            VehicleMesh->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
        }
    }
    static const FName BajajDeluxeProfilePackage(TEXT("/Game/Ranwar/Vehicles/Licensed/bajaj_re_v2/Profile"));
    const bool bBajajBody = Kind == ERanwarVehicleKind::Rickshaw && VehicleMesh->GetStaticMesh()
        && (!VisualProfile || VisualProfile->GetOutermost()->GetFName() == BajajDeluxeProfilePackage);
    // Keep the Bajaj's approved paint and lens finishes at every distance.
    // Reapply on every model change so other bodies can use their automatic LODs.
    VehicleMesh->SetForcedLodModel(bBajajBody ? 1 : 0);
    ConfigureDriving(VisualProfile.Get());
    if (VisualProfile)
    {
        const FVector Extent = VisualProfile->CollisionHalfExtents;
        if (!Extent.ContainsNaN() && Extent.GetMin() >= 10.0 && Extent.GetMax() <= 600.0)
        {
            Chassis->SetBoxExtent(Extent);
        }
    }
    VehicleMesh->SetRelativeLocation(FVector(0.0, 0.0, -RideHeight()));
    GlassWipers->Configure(*VehicleMesh, VisualProfile ? VisualProfile->WiperProfile.Get() : nullptr);
    FareDisplay->Configure(*VehicleMesh, Kind == ERanwarVehicleKind::Rickshaw, bDefaultTaxi && VisualProfile != nullptr);
    const FVector HeadlampForkOffset = VisualProfile ? VisualProfile->HeadlampForkOffset : FVector::ZeroVector;
    UStaticMeshComponent* ServiceHeadlamp = FindServicePart(TEXT("Headlamp"));
    const FRanwarClassicLampProfile* ClassicLamps = ServiceHeadlamp && VisualProfile
        && VisualProfile->ClassicLamps.ReflectorMaterial ? &VisualProfile->ClassicLamps : nullptr;
    Headlamps->Configure(*VehicleMesh, Kind, Chassis->GetUnscaledBoxExtent(), false,
        ClassicLamps ? ServiceHeadlamp : (HeadlampForkOffset.IsNearlyZero() ? nullptr : VisualFork.Get()),
        ClassicLamps ? ClassicLamps->BeamOffset : HeadlampForkOffset, ClassicLamps, FindServicePart(TEXT("TailLamp")));
    RefreshFareDisplay();
    const bool bShowStandIn = VehicleMesh->GetStaticMesh() == nullptr;
    StandInBody->SetVisibility(bShowStandIn);
    StandInBody->SetRelativeLocation(FVector(0.0, 0.0, Spec.WheelRadius + Spec.ChassisExtent.Z * 0.55));
    StandInBody->SetRelativeScale3D(FVector(
        Spec.ChassisExtent.X * 0.019, Spec.ChassisExtent.Y * 0.017, Spec.ChassisExtent.Z * 0.017));
    const double AxleOffset = Spec.ChassisExtent.X * 0.65;
    const double Track = Spec.ChassisExtent.Y * 0.84;
    for (int32 Index = 0; Index < StandInWheels.Num(); ++Index)
    {
        UStaticMeshComponent* Part = StandInWheels[Index];
        const bool bFront = Index < (Spec.WheelCount == 4 ? 2 : 1);
        const bool bCentered = Spec.WheelCount == 2 || (Spec.WheelCount == 3 && bFront);
        const double Lateral = bCentered ? 0.0 : (Index % 2 == 0 ? -Track : Track);
        Part->SetRelativeLocation(FVector(bFront ? AxleOffset : -AxleOffset, Lateral, Spec.WheelRadius));
        const double DiameterScale = Spec.WheelRadius * 0.02;
        Part->SetRelativeScale3D(FVector(DiameterScale, DiameterScale, bCentered ? 0.12 : 0.18));
        Part->SetVisibility(bShowStandIn && Index < Spec.WheelCount);
    }
}

bool ARanwarVehicle::AttachBus(ARanwarBus& Bus)
{
    if (Bus.GetWorld() != GetWorld() || GetController() || HasDriver() || DrivenBus.IsValid()
        || Bus.GetAttachParentActor())
    {
        return false;
    }
    DrivenBus = &Bus;
    SetVehicleKind(ERanwarVehicleKind::BestBus);
    const FVector Location = Bus.GetActorLocation() + FVector(0.0, 0.0, RideHeight());
    const FRotator Heading(0.0, Bus.GetActorRotation().Yaw, 0.0);
    if (!SetActorLocationAndRotation(Location, Heading, false, nullptr, ETeleportType::TeleportPhysics)
        || !Bus.AttachToActor(this, FAttachmentTransformRules::KeepWorldTransform))
    {
        DrivenBus.Reset();
        return false;
    }
    Chassis->IgnoreActorWhenMoving(&Bus, true);
    return true;
}

bool ARanwarVehicle::IsDoubleDecker() const
{
    const ARanwarBus* Bus = DrivenBus.Get();
    return Bus && Bus->IsDoubleDecker();
}

void ARanwarVehicle::SetDetailedVisual(URanwarVehicleVisualProfile* Profile)
{
    for (UStaticMeshComponent* Wheel : VisualRoadWheels)
    {
        Wheel->DestroyComponent();
    }
    VisualRoadWheels.Reset();
    RoadWheelRoll.Reset();
    RearViewMirrors->Stop();
    if (VisualRearWheel->GetAttachParent() != VehicleMesh.Get())
    {
        VisualRearWheel->AttachToComponent(VehicleMesh, FAttachmentTransformRules::KeepWorldTransform);
    }
    for (const auto& Part : VisualServiceParts)
    {
        Part.Value->DestroyComponent();
    }
    VisualServiceParts.Reset();
    if (Profile != VisualProfile.Get())
    {
        BulletInstruments->Configure(*VisualFork, nullptr);
    }
    VisualProfile = Profile;
    VisualFork->SetStaticMesh(Profile ? Profile->Fork.Get() : nullptr);
    // Imported profiles can retain generic wheel arrays after an articulated rig replaces them.
    const bool bRoadWheels = Profile && !HasArticulatedWheelPair(*Profile) && !Profile->RoadWheelMeshes.IsEmpty();
    VisualFrontWheel->SetStaticMesh(Profile && !bRoadWheels ? Profile->FrontWheel.Get() : nullptr);
    VisualRearWheel->SetStaticMesh(Profile && !bRoadWheels ? Profile->RearWheel.Get() : nullptr);
    if (Profile)
    {
        VehicleMesh->SetStaticMesh(Profile->Body.Get());
        if (Profile->Fork)
        {
            VisualFork->SetRelativeLocationAndRotation(Profile->ForkPivot, FRotator::ZeroRotator);
        }
        if (!bRoadWheels)
        {
            VisualFrontWheel->SetRelativeLocationAndRotation(
                Profile->FrontWheelPivot - Profile->ForkPivot, FRotator::ZeroRotator);
            VisualRearWheel->SetRelativeLocationAndRotation(Profile->RearWheelPivot, FRotator::ZeroRotator);
        }
        const int32 RoadWheelCount = bRoadWheels ? Profile->RoadWheelMeshes.Num() : 0;
        for (int32 Index = 0; Index < RoadWheelCount; ++Index)
        {
            const bool bOnFork = Profile->Fork && Index < Profile->SteeredWheelCount;
            UStaticMeshComponent* Wheel = NewObject<UStaticMeshComponent>(this);
            Wheel->SetupAttachment(bOnFork ? VisualFork.Get() : VehicleMesh.Get());
            Wheel->SetRelativeLocation(Profile->RoadWheelPivots[Index] - (bOnFork ? Profile->ForkPivot : FVector::ZeroVector));
            Wheel->SetStaticMesh(Profile->RoadWheelMeshes[Index].Get());
            Wheel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Wheel->SetGenerateOverlapEvents(false);
            Wheel->SetCanEverAffectNavigation(false);
            Wheel->RegisterComponent();
            VisualRoadWheels.Add(Wheel);
        }
        RoadWheelRoll.Init(0.0, RoadWheelCount);
        for (const FRanwarVehicleServicePart& Part : Profile->ServiceParts)
        {
            UStaticMeshComponent* Parent = Part.ParentPartId.IsNone()
                ? (Part.bFollowsFork ? VisualFork.Get() : VehicleMesh.Get())
                : FindServicePart(Part.ParentPartId);
            if (!Parent || !Part.Mesh)
            {
                continue;
            }
            UStaticMeshComponent* Component = NewObject<UStaticMeshComponent>(this);
            Component->SetupAttachment(Parent);
            Component->SetRelativeLocation(Part.RelativePivot);
            Component->SetStaticMesh(Part.Mesh.Get());
            Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Component->SetGenerateOverlapEvents(false);
            Component->SetCanEverAffectNavigation(false);
            Component->ComponentTags.Add(TEXT("RanwarServicePart"));
            Component->ComponentTags.Add(Part.PartId);
            Component->RegisterComponent();
            VisualServiceParts.Add(Part.PartId, Component);
        }
        if (UStaticMeshComponent* Engine = FindServicePart(TEXT("Engine")); Engine && !bRoadWheels)
        {
            // The hub is carried by the engine swingarm. Only the wheel rolls.
            VisualRearWheel->AttachToComponent(Engine, FAttachmentTransformRules::KeepWorldTransform);
        }
    }
    const TArray<FRanwarVehicleMirrorLens> NoMirrors;
    UStaticMeshComponent* ServiceMirror = FindServicePart(TEXT("Mirror"));
    RearViewMirrors->Configure(ServiceMirror ? *ServiceMirror : *VisualFork, Profile ? Profile->MirrorMaterial.Get() : nullptr,
        Profile ? Profile->MirrorLenses : NoMirrors);
    if (GetRoadLoadProfile())
    {
        BulletInstruments->Configure(*VehicleMesh, &Profile->RoadInstruments);
    }
    else
    {
        BulletInstruments->Configure(*VisualFork, Profile ? &Profile->BulletInstruments : nullptr,
            GetChetakDrive() != nullptr);
    }
    ConfigureCargoRear(Profile);
    ConfigureK7Cabin(Profile);
    VisualSteerAngle = 0.0;
    FrontWheelRoll = 0.0;
    RearWheelRoll = 0.0;
    BicycleCrankAngle = 0.0;
    BicycleDrivenTravel = 0.0;
    BicycleRoadContact = {};
}

void ARanwarVehicle::ConfigureDriving(const URanwarVehicleVisualProfile* Profile)
{
    const FVehicleSetup& Spec = SetupFor(VehicleKind, IsDoubleDecker());
    MotorcycleFrontTravel = MotorcycleRearTravel = 0.0;
    RoadInstrumentTravel = 0.0;
    ChetakLateralAcceleration = ChetakImpactLean = 0.0;
    DriveMassKg = Spec.MassKg;
    DriveWheelbaseCm = Spec.WheelbaseCm;
    DriveFrontAxleCm = Spec.WheelbaseCm * 0.5;
    DriveRearAxleCm = -DriveFrontAxleCm;
    DriveMaxSpeed = Spec.MaxSpeed;
    DriveReverseSpeed = Spec.ReverseSpeed;
    DriveAcceleration = Spec.Acceleration;
    DriveBraking = Spec.Braking;
    DriveSteeringLimit = FMath::DegreesToRadians(Spec.SteeringDegrees);
    DriveTireFriction = Spec.TireFriction;
    if (!Profile)
    {
        return;
    }
    DriveMassKg = FMath::Clamp(ProfileValue(Profile->MassKg, DriveMassKg), 8.0, 28000.0);
    DriveWheelbaseCm = FMath::Clamp(ProfileValue(Profile->WheelbaseCm, DriveWheelbaseCm), 55.0, 850.0);
    // Ground probes follow the authored axle centers, including models whose
    // body pivot sits ahead of or behind the wheelbase midpoint.
    const bool bRoadWheels = !HasArticulatedWheelPair(*Profile) && !Profile->RoadWheelPivots.IsEmpty();
    const double Front = bRoadWheels ? Profile->RoadWheelPivots[0].X : Profile->FrontWheelPivot.X;
    const double Rear = bRoadWheels ? Profile->RoadWheelPivots.Last().X : Profile->RearWheelPivot.X;
    if (FMath::IsFinite(Front) && FMath::IsFinite(Rear) && Front - Rear >= 55.0 && Front - Rear <= 850.0
        && FMath::Abs(Front) <= 500.0 && FMath::Abs(Rear) <= 500.0)
    {
        DriveFrontAxleCm = Front;
        DriveRearAxleCm = Rear;
    }
    else
    {
        DriveFrontAxleCm = DriveWheelbaseCm * 0.5;
        DriveRearAxleCm = -DriveFrontAxleCm;
    }
    DriveMaxSpeed = FMath::Clamp(ProfileValue(Profile->TopSpeedKmh * KilometresPerHourToCentimetresPerSecond,
        DriveMaxSpeed), 150.0, 6700.0);
    DriveReverseSpeed = FMath::Clamp(ProfileValue(Profile->MaxReverseSpeedKmh * KilometresPerHourToCentimetresPerSecond,
        DriveReverseSpeed), 25.0, 650.0);
    const double Acceleration = ProfileValue(Profile->ZeroToSixtySeconds, 0.0) > 0.0
        ? 60.0 * KilometresPerHourToCentimetresPerSecond / Profile->ZeroToSixtySeconds : DriveAcceleration;
    DriveAcceleration = FMath::Clamp(ProfileValue(Profile->LaunchAccelerationMps2 * 100.0, Acceleration), 45.0, 1100.0);
    DriveBraking = FMath::Clamp(ProfileValue(Profile->BrakeDecelerationMps2 * 100.0, DriveBraking), 100.0, 1100.0);
    DriveSteeringLimit = FMath::DegreesToRadians(FMath::Clamp(ProfileValue(Profile->MaxSteeringDegrees,
        Spec.SteeringDegrees), 15.0, 58.0));
    DriveTireFriction = FMath::Clamp(ProfileValue(Profile->DryTireFriction, DriveTireFriction), 0.22, 1.25);
    if (const FRanwarBicycleDynamicsProfile* Bicycle = GetBicycleDynamics())
    {
        DriveMassKg = Bicycle->DryMassKg;
        DriveWheelbaseCm = DriveFrontAxleCm - DriveRearAxleCm;
        DriveMaxSpeed = Bicycle->SpeedLimitKph * KilometresPerHourToCentimetresPerSecond;
        DriveReverseSpeed = Bicycle->ReverseLimitKph * KilometresPerHourToCentimetresPerSecond;
        DriveAcceleration = Bicycle->LaunchAccelerationMps2 * 100.0;
        DriveBraking = Bicycle->BrakeDecelerationMps2 * 100.0;
        DriveTireFriction = Bicycle->DryGrip;
    }
}

bool ARanwarVehicle::UsesActivaDynamics() const
{
    return VehicleKind == ERanwarVehicleKind::Scooter
        && (!VisualProfile || VisualProfile->GetFName() == FName(TEXT("Activa6GProfile")));
}

bool ARanwarVehicle::UsesTwoWheelerLoad() const
{
    return (VehicleKind == ERanwarVehicleKind::Motorcycle || VehicleKind == ERanwarVehicleKind::Scooter)
        && VisualProfile && HasArticulatedWheelPair(*VisualProfile)
        && VisualProfile->BulletPhysics.IsValid();
}

bool ARanwarVehicle::HasBicycleDrivetrain() const
{
    return VehicleKind == ERanwarVehicleKind::Bicycle && VisualProfile && VisualProfile->BicycleGearRatio > 0.0;
}

const FRanwarBicycleDynamicsProfile* ARanwarVehicle::GetBicycleDynamics() const
{
    return HasBicycleDrivetrain() && VisualProfile->BicycleDynamics.IsValid() ? &VisualProfile->BicycleDynamics : nullptr;
}

const FRanwarChetakDriveProfile* ARanwarVehicle::GetChetakDrive() const
{
    return VehicleKind == ERanwarVehicleKind::Scooter && UsesTwoWheelerLoad() && VisualProfile->ChetakDrive.IsValid()
        ? &VisualProfile->ChetakDrive : nullptr;
}

const FRanwarBulletPhysicsProfile* ARanwarVehicle::GetRoadLoadProfile() const
{
    return VehicleKind == ERanwarVehicleKind::Hatchback && VisualProfile
        && VisualRoadWheels.Num() == 4 && VisualProfile->RoadLoad.IsValid()
        ? &VisualProfile->RoadLoad : nullptr;
}

RanwarBulletPhysics::FLoad ARanwarVehicle::CalculateVehicleLoad(const FRanwarBulletPhysicsProfile& Profile) const
{
    const double FuelLitres = HasDrivingInstruments() ? GetFuelLitres()
        : Profile.FuelCapacityLitres * Profile.KerbFuelFraction;
    return RanwarBulletPhysics::CalculateLoad(Profile, FuelLitres, HasDriver());
}

void ARanwarVehicle::ConfigureCargoRear(const URanwarVehicleVisualProfile* Profile)
{
    if (CargoTailgateCollision)
    {
        CargoTailgateCollision->DestroyComponent();
        CargoTailgateCollision = nullptr;
    }
    for (TObjectPtr<UStaticMeshComponent>* Part : {&CargoTailgateMesh, &CargoLoadMesh})
    {
        if (*Part)
        {
            (*Part)->DestroyComponent();
            *Part = nullptr;
        }
    }
    CargoTailgateAngle = 0.0;
    CargoTailgateTarget = 0.0;
    bCargoLoaded = true;
    if (!IsCargoRickshaw() || !Profile || !Profile->CargoTailgate || !Profile->CargoLoad)
    {
        return;
    }
    const auto AttachPart = [this](UStaticMesh* Mesh, const FVector& Pivot)
    {
        UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
        Part->SetupAttachment(VehicleMesh);
        Part->SetRelativeLocation(Pivot);
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetStaticMesh(Mesh);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetCanEverAffectNavigation(false);
        Part->RegisterComponent();
        return Part;
    };
    CargoTailgateMesh = AttachPart(Profile->CargoTailgate.Get(), Profile->CargoTailgatePivot);
    CargoLoadMesh = AttachPart(Profile->CargoLoad.Get(), Profile->CargoLoadPivot);
    const FBox Bounds = Profile->CargoTailgate->GetBoundingBox();
    CargoTailgateCollision = NewObject<UBoxComponent>(this);
    CargoTailgateCollision->SetupAttachment(CargoTailgateMesh);
    CargoTailgateCollision->SetRelativeLocation(Bounds.GetCenter());
    CargoTailgateCollision->InitBoxExtent(Bounds.GetExtent().ComponentMax(FVector(1.0)));
    CargoTailgateCollision->SetCollisionProfileName(UCollisionProfile::BlockAllDynamic_ProfileName);
    CargoTailgateCollision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CargoTailgateCollision->SetGenerateOverlapEvents(false);
    CargoTailgateCollision->SetCanEverAffectNavigation(false);
    CargoTailgateCollision->RegisterComponent();
}

bool ARanwarVehicle::CanUseCargoRear(const ARanwarCharacter& Character) const
{
    if (!CargoTailgateMesh || HasDriver() || GetController() || FMath::Abs(ForwardSpeed) > 1.0
        || Character.GetWorld() != GetWorld() || !Character.IsPlayerControlled()
        || Character.GetCharacterMovement()->IsFalling())
    {
        return false;
    }
    const FTransform& Frame = VehicleMesh->GetComponentTransform();
    const FVector Hinge = CargoTailgateMesh->GetRelativeLocation();
    const FVector Offset = Frame.InverseTransformPosition(Character.GetActorLocation()) - Hinge;
    if (Offset.X < -145.0 || Offset.X > -70.0 || FMath::Abs(Offset.Y) > 92.0 || FMath::Abs(Offset.Z) > 85.0)
    {
        return false;
    }
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarCargoReach), true, this);
    Query.AddIgnoredActor(&Character);
    return !GetWorld()->LineTraceTestByChannel(Character.GetPawnViewLocation(),
        Frame.TransformPosition(Hinge + FVector(0.0, 0.0, 28.0)), ECC_Visibility, Query);
}

bool ARanwarVehicle::IsCargoTailgateOpen() const
{
    return CargoTailgateMesh && CargoTailgateAngle == CargoTailgateOpenAngle
        && CargoTailgateAngle == CargoTailgateTarget;
}

FText ARanwarVehicle::GetCargoRearPrompt() const
{
    if (!CargoTailgateMesh)
    {
        return FText::GetEmpty();
    }
    if (CargoTailgateAngle != CargoTailgateTarget)
    {
        return NSLOCTEXT("RanwarVehicle", "CargoTailgateMoving", "Keep the tailgate clear");
    }
    if (!IsCargoTailgateOpen())
    {
        return NSLOCTEXT("RanwarVehicle", "CargoOpenTailgate", "Open cargo tailgate (E / B)");
    }
    return bCargoLoaded
        ? NSLOCTEXT("RanwarVehicle", "CargoUnload", "Unload (F / D-pad Up)   Close tailgate (E / B)")
        : NSLOCTEXT("RanwarVehicle", "CargoLoad", "Load crates (F / D-pad Up)   Close tailgate (E / B)");
}

bool ARanwarVehicle::IsCargoTailgateClear(double Angle) const
{
    const FTransform& Frame = VehicleMesh->GetComponentTransform();
    const FQuat Rotation(FVector::RightVector, FMath::DegreesToRadians(Angle));
    const FVector Center = CargoTailgateMesh->GetRelativeLocation()
        + Rotation.RotateVector(CargoTailgateCollision->GetRelativeLocation());
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarCargoTailgate), true, this);
    const FCollisionResponseParams Responses(CargoTailgateCollision->GetCollisionResponseToChannels());
    return !GetWorld()->OverlapBlockingTestByChannel(Frame.TransformPosition(Center),
        Frame.GetRotation() * Rotation, CargoTailgateCollision->GetCollisionObjectType(),
        FCollisionShape::MakeBox(CargoTailgateCollision->GetScaledBoxExtent()), Query, Responses);
}

bool ARanwarVehicle::TryToggleCargoTailgate(const ARanwarCharacter& Character)
{
    if (!CanUseCargoRear(Character) || CargoTailgateAngle != CargoTailgateTarget)
    {
        return false;
    }
    const double Target = IsCargoTailgateOpen() ? 0.0 : CargoTailgateOpenAngle;
    for (int32 Sample = 1; Sample <= 6; ++Sample)
    {
        if (!IsCargoTailgateClear(FMath::Lerp(CargoTailgateAngle, Target, static_cast<double>(Sample) / 6.0)))
        {
            return false;
        }
    }
    CargoTailgateTarget = Target;
    SetActorTickEnabled(true);
    return true;
}

void ARanwarVehicle::UpdateCargoTailgate(float DeltaSeconds)
{
    if (CargoTailgateAngle == CargoTailgateTarget)
    {
        return;
    }
    const double Angle = FMath::FInterpConstantTo(CargoTailgateAngle, CargoTailgateTarget,
        FMath::Min(DeltaSeconds, 0.045f), CargoTailgateSpeed);
    if (!IsCargoTailgateClear(Angle))
    {
        return;
    }
    CargoTailgateAngle = Angle;
    CargoTailgateMesh->SetRelativeRotation(FQuat(FVector::RightVector, FMath::DegreesToRadians(Angle)));
    CargoTailgateCollision->SetCollisionEnabled(Angle == 0.0
        ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
}

bool ARanwarVehicle::TryTransferCargo(const ARanwarCharacter& Character)
{
    if (!IsCargoTailgateOpen() || !CanUseCargoRear(Character))
    {
        return false;
    }
    bCargoLoaded = !bCargoLoaded;
    CargoLoadMesh->SetVisibility(bCargoLoaded);
    return true;
}

void ARanwarVehicle::UpdateDetailedVisual(double Travel)
{
    if (!VisualProfile)
    {
        return;
    }
    const bool bActiva = UsesActivaDynamics();
    const double Angle = FMath::RadiansToDegrees(bActiva ? ActivaSteering : RoadSteering);
    const bool bSteerChanged = !FMath::IsNearlyEqual(VisualSteerAngle, Angle);
    if (bSteerChanged)
    {
        VisualSteerAngle = Angle;
        if (VisualProfile->Fork)
        {
            VisualFork->SetRelativeRotation(FQuat(VisualProfile->SteeringAxis, FMath::DegreesToRadians(Angle)));
        }
    }
    const bool bPedaled = UpdateBicyclePedals();
    const FVector Seat = BicycleRiderBaseLocation - FVector::UpVector * BicycleRoadContact.Saddle.CompressionCm;
    const bool bSaddleMoved = GetBicycleDynamics() && HasDriver()
        && !SeatedDriver->GetRelativeLocation().Equals(Seat, 0.0001);
    if (bSaddleMoved)
    {
        SeatedDriver->SetRelativeLocation(Seat);
    }
    if (bSteerChanged || bPedaled || bSaddleMoved)
    {
        if (ARanwarCharacter* Character = Driver.Get())
        {
            if (const USkeletalMesh* Rig = Cast<USkeletalMesh>(SeatedDriver->GetSkinnedAsset()))
            {
                FitDriverPose(*Character, *Rig);
                if (IsValid(Character->GetMetaHumanVisual()))
                {
                    Character->RefreshMetaHumanRiderPose(*SeatedDriver);
                }
            }
        }
    }
    if (!VisualRoadWheels.IsEmpty())
    {
        return;
    }
    const bool bArticulated = UsesTwoWheelerLoad() || HasBicycleDrivetrain();
    const double FrontTravel = bActiva ? ActivaFrontTravel : bArticulated ? MotorcycleFrontTravel : Travel;
    const double RearTravel = bActiva ? ActivaRearTravel : bArticulated ? MotorcycleRearTravel : Travel;
    if (!FMath::IsNearlyZero(FrontTravel) || !FMath::IsNearlyZero(RearTravel))
    {
        FrontWheelRoll = WheelRotation(FrontWheelRoll, FrontTravel, VisualProfile->FrontWheelRadius);
        RearWheelRoll = WheelRotation(RearWheelRoll, RearTravel, VisualProfile->RearWheelRadius);
        VisualFrontWheel->SetRelativeRotation(FQuat(FVector::RightVector, FrontWheelRoll));
        VisualRearWheel->SetRelativeRotation(FQuat(FVector::RightVector, RearWheelRoll));
    }
}

bool ARanwarVehicle::UpdateBicyclePedals()
{
    if (!HasBicycleDrivetrain() || BicycleDrivenTravel <= UE_SMALL_NUMBER)
    {
        return false;
    }
    UStaticMeshComponent* Crank = FindServicePart(TEXT("Crank"));
    UStaticMeshComponent* Left = FindServicePart(TEXT("PedalLeft"));
    UStaticMeshComponent* Right = FindServicePart(TEXT("PedalRight"));
    if (!Crank || !Left || !Right)
    {
        return false;
    }
    BicycleCrankAngle = WheelRotation(BicycleCrankAngle,
        BicycleDrivenTravel / VisualProfile->BicycleGearRatio, VisualProfile->RearWheelRadius);
    BicycleDrivenTravel = 0.0;
    const FQuat Phase(FVector::RightVector, BicycleCrankAngle);
    Crank->SetRelativeRotation(Phase);
    // The spindles orbit with the crank while the platforms remain level relative to the frame.
    Left->SetRelativeRotation(Phase.Inverse());
    Right->SetRelativeRotation(Phase.Inverse());
    return true;
}

void ARanwarVehicle::UpdateRoadWheels(const FVector& Travel, double StartYaw, double EndYaw, bool bLocked,
    bool bFrontLocked, bool bRearLocked)
{
    if (VisualRoadWheels.IsEmpty())
    {
        return;
    }
    const FQuat StartRotation(FVector::UpVector, FMath::DegreesToRadians(StartYaw));
    const FQuat EndRotation(FVector::UpVector, FMath::DegreesToRadians(EndYaw));
    const FQuat MidRotation = FQuat::Slerp(StartRotation, EndRotation, 0.5);
    for (int32 Index = 0; Index < VisualRoadWheels.Num(); ++Index)
    {
        const FVector Pivot = VisualProfile->RoadWheelPivots[Index];
        const bool bSteers = Index < VisualProfile->SteeredWheelCount;
        const bool bOnFork = bSteers && VisualProfile->Fork;
        const double SteerAngle = bSteers ? RoadWheelAngle(RoadSteering, DriveWheelbaseCm, Pivot.Y) : 0.0;
        const FQuat SteeringRotation(bOnFork ? VisualProfile->SteeringAxis : FVector::UpVector, SteerAngle);
        const FVector WheelTravel = Travel + EndRotation.RotateVector(Pivot) - StartRotation.RotateVector(Pivot);
        const FVector WheelForward = MidRotation.RotateVector(SteeringRotation.GetForwardVector());
        const bool bAxleLocked = Index < 2 ? bFrontLocked : bRearLocked;
        const double RollingTravel = bAxleLocked ? 0.0
            : FVector::DotProduct(WheelTravel, WheelForward) * (bLocked ? 0.22 : 1.0);
        double& Roll = RoadWheelRoll[Index];
        Roll = WheelRotation(Roll, RollingTravel, VisualProfile->RoadWheelRadii[Index]);
        const FQuat Spin(FVector::RightVector, Roll);
        VisualRoadWheels[Index]->SetRelativeRotation(bOnFork ? Spin : SteeringRotation * Spin);
    }
}

bool ARanwarVehicle::PlaceOnGround(const FVector& GroundPoint, const FRotator& Heading)
{
    double GroundZ = 0.0;
    if (!SampleGround(GroundPoint, 50.0, 90.0, GroundZ))
    {
        return false;
    }
    const FVector Location(GroundPoint.X, GroundPoint.Y, GroundZ + RideHeight());
    const FRotator Rotation(0.0, Heading.Yaw, 0.0);
    const bool bPlaced = HasChassisClearance(Location, Rotation.Quaternion())
        && SetActorLocationAndRotation(Location, Rotation, false, nullptr, ETeleportType::TeleportPhysics);
    if (bPlaced && GetBicycleDynamics())
    {
        BicycleRoadContact = {};
    }
    return bPlaced;
}

bool ARanwarVehicle::CanEnter(const ARanwarCharacter* Character) const
{
    if (!IsValid(Character) || Character->GetWorld() != GetWorld() || HasDriver()
        || GetController() || !Character->IsPlayerControlled() || Character->GetCharacterMovement()->IsFalling())
    {
        return false;
    }
    if (CargoTailgateMesh && (CargoTailgateAngle != 0.0 || CargoTailgateTarget != 0.0 || CanUseCargoRear(*Character)))
    {
        return false;
    }
    if (IsBus() && DrivenBus.IsValid())
    {
        const ARanwarBus* Bus = DrivenBus.Get();
        return Bus && Bus->CanTakeDriverSeat(*Character)
            && HasChassisClearance(GetActorLocation(), GetActorQuat(), Character);
    }
    if (HasWalkableK7Cabin())
    {
        return CanReachK7DriverSeat(*Character)
            && HasChassisClearance(GetActorLocation(), GetActorQuat(), Character);
    }
    const FVector PlayerPosition = Character->GetActorLocation();
    const FVector Offset = GetActorTransform().InverseTransformPosition(PlayerPosition);
    const FVector Extent = Chassis->GetScaledBoxExtent();
    const FVector Outer(
        FMath::Max(0.0, FMath::Abs(Offset.X) - Extent.X),
        FMath::Max(0.0, FMath::Abs(Offset.Y) - Extent.Y), FMath::Abs(Offset.Z));
    if (Outer.SizeSquared() > FMath::Square(135.0))
    {
        return false;
    }
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVehicleEntry), true, this);
    Query.AddIgnoredActor(Character);
    return !GetWorld()->LineTraceTestByChannel(PlayerPosition, GetActorLocation(), ECC_Visibility, Query);
}

bool ARanwarVehicle::TryEnter(ARanwarCharacter* Character)
{
    if (!CanEnter(Character))
    {
        return false;
    }
    APlayerController* Player = Cast<APlayerController>(Character->GetController());
    if (!Player)
    {
        return false;
    }

    Player->Possess(this);
    if (Player->GetPawn() != this)
    {
        if (Player->GetPawn() != Character)
        {
            Player->Possess(Character);
        }
        return false;
    }
    Driver = Character;
    Character->GetCharacterMovement()->StopMovementImmediately();
    Character->GetCharacterMovement()->DisableMovement();
    Character->SetActorEnableCollision(false);
    Character->SetActorHiddenInGame(true);
    if (IsBus() && DrivenBus.IsValid())
    {
        Character->SetBase(static_cast<FMovementBaseInterfaceData*>(nullptr));
        Chassis->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    }
    else if (HasWalkableK7Cabin())
    {
        Character->SetBase(static_cast<FMovementBaseInterfaceData*>(nullptr));
        Chassis->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    }
    CameraYaw = 0.0;
    CameraPitch = CameraRestPitch;
    CameraLookTime = 0.0;
    CameraSpeedBlend = 0.0f;
    UpdateVehicleLook(0.0);
    if (!ShowDriver(*Character))
    {
        Driver.Reset();
        RestoreDriver(*Character, nullptr);
        Player->Possess(Character);
        return false;
    }
    BulletInstruments->SetIgnition(true);
    if (!HasDrivingInstruments() || GetFuelLitres() > 0.0)
    {
        StartPowertrainAudio();
    }
    Headlamps->SetPowered(VehicleKind != ERanwarVehicleKind::Bicycle);
    if (ARanwarBus* Bus = DrivenBus.Get())
    {
        Bus->SetDrivingVisuals(true);
    }
    for (FK7DoorState& Door : K7Doors)
    {
        Door.bRequestedOpen = false;
    }
    SetActorTickEnabled(true);
    return true;
}

bool ARanwarVehicle::HasDriver() const
{
    return Driver.IsValid();
}

bool ARanwarVehicle::ExitDriver()
{
    ARanwarCharacter* Character = Driver.Get();
    AController* Player = GetController();
    FVector ExitLocation;
    const double TravelSpeed = GetVelocity().Size2D();
    if (!Character || !Player || TravelSpeed > (IsBus() ? BusExitSpeed : ExitSpeed)
        || !FindExitLocation(*Character, ExitLocation))
    {
        return false;
    }
    Driver.Reset();
    RestoreDriver(*Character, &ExitLocation);
    Player->Possess(Character);
    Player->SetControlRotation(FRotator(0.0, GetActorRotation().Yaw, 0.0));
    return Player->GetPawn() == Character;
}

void ARanwarVehicle::UnPossessed()
{
    RearViewMirrors->Stop();
    BulletInstruments->SetIgnition(false);
    GlassWipers->SetRunning(false);
    Headlamps->SetPowered(false);
    if (FareMeter.GetState() == ERanwarFareMeterState::Engaged)
    {
        FareMeter.Stop();
        RefreshFareDisplay();
    }
    StopEngineAudio();
    if (ARanwarCharacter* Character = Driver.Get())
    {
        FVector ExitLocation;
        const bool bClear = FindExitLocation(*Character, ExitLocation);
        RestoreDriver(*Character, bClear ? &ExitLocation : nullptr);
    }
    Driver.Reset();
    if (IsBus() && DrivenBus.IsValid())
    {
        Chassis->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    SeatedDriver->SetVisibility(false);
    ForwardSpeed = 0.0;
    Throttle = 0.0;
    Steering = 0.0;
    bBrakePressed = false;
    RoadSteering = RoadSideSpeed = ActivaSideSpeed = 0.0;
    LateralImpactVelocity = FVector::ZeroVector;
    ActivaSteering = ActivaYawRate = ImpactTurnRate = 0.0;
    ActivaFrontTravel = ActivaRearTravel = 0.0;
    BicycleDrivenTravel = 0.0;
    UpdateDetailedVisual(0.0);
    UpdateRoadWheels(FVector::ZeroVector, GetActorRotation().Yaw, GetActorRotation().Yaw, false);
    SetActorTickEnabled(IsLeaningVehicle(VehicleKind) || CargoTailgateAngle != CargoTailgateTarget
        || (HasWalkableK7Cabin() && !AreK7DoorsClosed()));
    Super::UnPossessed();
}

FText ARanwarVehicle::GetVehicleName() const
{
    return VisualProfile && !VisualProfile->DisplayName.IsEmpty()
        ? VisualProfile->DisplayName : SetupFor(VehicleKind, IsDoubleDecker()).Name;
}

double ARanwarVehicle::GetSpeedKph() const
{
    return GetVelocity().Size2D() * 0.036;
}

bool ARanwarVehicle::HasDrivingInstruments() const
{
    return BulletInstruments->IsEquipped();
}

double ARanwarVehicle::GetInstrumentSpeedKph() const
{
    return BulletInstruments->GetState().SpeedKph;
}

double ARanwarVehicle::GetFuelLitres() const
{
    return BulletInstruments->GetState().FuelLitres;
}

double ARanwarVehicle::GetFuelCapacityLitres() const
{
    return BulletInstruments->GetState().TankCapacityLitres;
}

double ARanwarVehicle::GetOdometerKm() const
{
    return BulletInstruments->GetDisplayedDistanceKm();
}

int32 ARanwarVehicle::GetOdometerDecimalPlaces() const
{
    return BulletInstruments->GetOdometerDecimalPlaces();
}

bool ARanwarVehicle::IsFuelLow() const
{
    return BulletInstruments->GetState().IsLowFuel();
}

bool ARanwarVehicle::CanRefuel() const
{
    return HasDriver() && HasDrivingInstruments() && GetSpeedKph() < 0.5
        && GetFuelLitres() < GetFuelCapacityLitres() - UE_SMALL_NUMBER;
}

void ARanwarVehicle::Refuel()
{
    if (!CanRefuel())
    {
        return;
    }
    BulletInstruments->Refill();
    if (!EngineAudio && Condition > 0.0f)
    {
        StartPowertrainAudio();
    }
}

const ARanwarCharacter* ARanwarVehicle::GetDriver() const
{
    return Driver.Get();
}

UStaticMeshComponent* ARanwarVehicle::GetVehicleMesh() const
{
    return VehicleMesh;
}

UStaticMeshComponent* ARanwarVehicle::FindServicePart(FName PartId) const
{
    const TObjectPtr<UStaticMeshComponent>* Component = VisualServiceParts.Find(PartId);
    return Component ? Component->Get() : nullptr;
}

void ARanwarVehicle::ToggleChetakHighBeam()
{
    Headlamps->ToggleMainBeam();
}

FVector ARanwarVehicle::GetVelocity() const
{
    const double Lateral = UsesActivaDynamics() ? ActivaSideSpeed : RoadSideSpeed;
    return GetActorForwardVector() * ForwardSpeed + GetActorRightVector() * Lateral + LateralImpactVelocity;
}

void ARanwarVehicle::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis(TEXT("MoveForward"), this, &ARanwarVehicle::SetThrottle);
    Input->BindAxis(TEXT("MoveRight"), this, &ARanwarVehicle::SetSteering);
    Input->BindAxis(TEXT("Turn"), this, &ARanwarVehicle::Turn);
    Input->BindAxis(TEXT("LookUp"), this, &ARanwarVehicle::LookUp);
    Input->BindAxis(TEXT("TurnWithStick"), this, &ARanwarVehicle::TurnWithStick);
    Input->BindAxis(TEXT("LookUpWithStick"), this, &ARanwarVehicle::LookUpWithStick);
    Input->BindAction(TEXT("Jump"), IE_Pressed, this, &ARanwarVehicle::PressBrake);
    Input->BindAction(TEXT("Jump"), IE_Released, this, &ARanwarVehicle::ReleaseBrake);
    Input->BindAction(TEXT("Interact"), IE_Pressed, this, &ARanwarVehicle::RequestExit);
    Input->BindAction(TEXT("Horn"), IE_Pressed, this, &ARanwarVehicle::UseHorn);
    Input->BindAction(TEXT("ChetakMainBeam"), IE_Pressed, this, &ARanwarVehicle::ToggleChetakHighBeam);
    if (HasDrivingInstruments())
    {
        Input->BindAction(TEXT("RefuelMotorcycle"), IE_Pressed, this, &ARanwarVehicle::Refuel);
    }
    if (HasWindshieldWipers())
    {
        Input->BindAction(TEXT("WindshieldWipers"), IE_Pressed, this, &ARanwarVehicle::ToggleWindshieldWipers);
    }
    if (HasFareMeter())
    {
        Input->BindAction(TEXT("FareMeter"), IE_Pressed, this, &ARanwarVehicle::CycleFareMeter);
    }
}

bool ARanwarVehicle::HasFareMeter() const
{
    return FareDisplay && FareDisplay->HasDisplay();
}

bool ARanwarVehicle::HasWindshieldWipers() const
{
    const ARanwarBus* Bus = DrivenBus.Get();
    return Bus ? Bus->HasWindshieldWipers() : GlassWipers->HasWipers();
}

void ARanwarVehicle::ToggleWindshieldWipers()
{
    if (ARanwarBus* Bus = DrivenBus.Get())
    {
        Bus->ToggleWindshieldWipers();
    }
    else if (HasDriver())
    {
        GlassWipers->SetRunning(!GlassWipers->IsRunning());
    }
}

double ARanwarVehicle::CurrentFareMultiplier() const
{
    const ARanwarEnvironment* Clock = FareClock.Get();
    return Clock && Clock->GetTimeMinutes() < 300.0 ? 1.25 : 1.0;
}

void ARanwarVehicle::CycleFareMeter()
{
    if (!HasDriver() || !HasFareMeter())
    {
        return;
    }
    switch (FareMeter.GetState())
    {
    case ERanwarFareMeterState::Available:
        FareClock = Cast<ARanwarEnvironment>(UGameplayStatics::GetActorOfClass(GetWorld(), ARanwarEnvironment::StaticClass()));
        FareMeter.Start(VehicleKind == ERanwarVehicleKind::Rickshaw ? MumbaiAutoTariff : MumbaiTaxiTariff,
            CurrentFareMultiplier());
        break;
    case ERanwarFareMeterState::Engaged:
        FareMeter.Stop();
        break;
    case ERanwarFareMeterState::Stopped:
        FareMeter.Reset();
        break;
    }
    RefreshFareDisplay();
}

void ARanwarVehicle::RefreshFareDisplay()
{
    if (!HasFareMeter())
    {
        return;
    }
    ERanwarFareDisplayMode Mode = ERanwarFareDisplayMode::Available;
    if (FareMeter.GetState() == ERanwarFareMeterState::Engaged)
    {
        Mode = ERanwarFareDisplayMode::Running;
    }
    else if (FareMeter.GetState() == ERanwarFareMeterState::Stopped)
    {
        Mode = ERanwarFareDisplayMode::Stopped;
    }
    FareDisplay->SetReading(Mode, FareMeter.GetFarePaise(), FareMeter.GetDistanceText(), FareMeter.GetWaitingSeconds(),
        FareMeter.GetRateMultiplier() > 1.0);
}

void ARanwarVehicle::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const bool bUpdatingK7Doors = UpdateK7Doors(DeltaSeconds);
    const bool bActiva = UsesActivaDynamics();
    const bool bDriven = HasDriver();
    const FRanwarBicycleDynamicsProfile* Bicycle = GetBicycleDynamics();
    const bool bSettling = !GetVelocity().IsNearlyZero(1.0) || FMath::Abs(ImpactTurnRate) > 1.0
        || bActivaDown || FMath::Abs(bActiva ? ActivaLean : RoadLean) > 0.004
        || (Bicycle && BicycleRoadContact.IsMoving());
    if (!bDriven)
    {
        UpdateCargoTailgate(DeltaSeconds);
        if (!bSettling)
        {
            SetActorTickEnabled(CargoTailgateAngle != CargoTailgateTarget || bUpdatingK7Doors);
            return;
        }
    }
    const FVector Start = GetActorLocation();
    ActivaFrontTravel = ActivaRearTravel = 0.0;
    MotorcycleFrontTravel = MotorcycleRearTravel = 0.0;
    BicycleDrivenTravel = 0.0;
    RoadInstrumentTravel = 0.0;
    const bool bMeterRunning = FareMeter.GetState() == ERanwarFareMeterState::Engaged;
    if (bMeterRunning)
    {
        FareMeter.SetRateMultiplier(CurrentFareMultiplier());
    }
    const double MotionSeconds = FMath::Min(static_cast<double>(DeltaSeconds), 0.10);
    double Remaining = MotionSeconds;
    while (Remaining > UE_SMALL_NUMBER)
    {
        const double Step = FMath::Min(Remaining, 1.0 / 60.0);
        const FVector StepStart = bMeterRunning ? GetActorLocation() : FVector::ZeroVector;
        Advance(Step);
        if (bMeterRunning)
        {
            FareMeter.Advance(Step, FVector::Dist2D(StepStart, GetActorLocation()) * 0.01);
        }
        Remaining -= Step;
    }
    if (bMeterRunning)
    {
        // The chassis caps the movement it simulates after a long frame. The waiting clock still
        // advances for elapsed gameplay time if the vehicle remained stationary.
        if (DeltaSeconds > MotionSeconds && FVector::DistSquared2D(Start, GetActorLocation()) <= UE_SMALL_NUMBER)
        {
            FareMeter.Advance(DeltaSeconds - MotionSeconds, 0.0);
        }
        RefreshFareDisplay();
    }
    const double Travel = FVector::DotProduct(GetActorLocation() - Start, GetActorForwardVector());
    if (HasDrivingInstruments())
    {
        const double InstrumentTravel = bActiva ? ActivaFrontTravel
            : UsesTwoWheelerLoad() ? MotorcycleFrontTravel : GetRoadLoadProfile() ? RoadInstrumentTravel : Travel;
        BulletInstruments->Advance(DeltaSeconds, MotionSeconds, InstrumentTravel, bDriven && Condition > 0.0f);
        if (!BulletInstruments->GetState().HasFuel())
        {
            StopEngineAudio();
        }
    }
    UpdateDetailedVisual(Travel);
    if (bActiva)
    {
        UpdateActivaBalance(DeltaSeconds);
    }
    else if (IsLeaningVehicle(VehicleKind))
    {
        const double RoadAngle = UsesTwoWheelerLoad() || HasBicycleDrivetrain()
            ? RanwarBulletPhysics::SteeredRoadAngle(VisualProfile->SteeringAxis, RoadSteering) : RoadSteering;
        const bool bChetak = GetChetakDrive() != nullptr;
        const double SideAcceleration = bChetak ? ChetakLateralAcceleration
            : FMath::Clamp(FMath::Square(ForwardSpeed) * FMath::Tan(RoadAngle)
            / DriveWheelbaseCm, -DriveTireFriction * GravityCm, DriveTireFriction * GravityCm);
        const double Support = bDriven ? FMath::SmoothStep(30.0, 240.0, FMath::Abs(ForwardSpeed)) : 0.0;
        const double LeanLimit = FMath::DegreesToRadians(bChetak ? 30.0 : VehicleKind == ERanwarVehicleKind::Bicycle ? 24.0 : 34.0);
        ChetakImpactLean = FMath::FInterpConstantTo(ChetakImpactLean, 0.0, static_cast<double>(DeltaSeconds), 0.9);
        const double TargetLean = FMath::Clamp(-FMath::Atan2(SideAcceleration, GravityCm), -LeanLimit, LeanLimit)
            * Support + ChetakImpactLean;
        RoadLean = FMath::FInterpTo(RoadLean, TargetLean, static_cast<double>(DeltaSeconds), bChetak ? 6.5 : 8.0);
        double VisualPitch = RoadPitch;
        if (Bicycle)
        {
            const double FrontCompression = BicycleRoadContact.FrontTire.CompressionCm;
            const double RearCompression = BicycleRoadContact.RearTire.CompressionCm;
            const double OriginShare = FMath::Clamp(-DriveRearAxleCm / DriveWheelbaseCm, 0.0, 1.0);
            const double Heave = FMath::Lerp(RearCompression, FrontCompression, OriginShare);
            VehicleMesh->SetRelativeLocation(FVector(0.0, 0.0, -RideHeight() - Heave));
            VisualPitch += FMath::Atan2(RearCompression - FrontCompression, DriveWheelbaseCm);
        }
        VehicleMesh->SetRelativeRotation(FQuat(FVector::ForwardVector, RoadLean) * FQuat(FVector::RightVector, -VisualPitch));
    }
    if (!bDriven)
    {
        return;
    }
    if (ARanwarBus* Bus = DrivenBus.Get())
    {
        Bus->UpdateWheelMotion(Travel, FMath::RadiansToDegrees(RoadSteering));
    }
    UpdateVehicleLook(DeltaSeconds);
    if (const APlayerController* Player = Cast<APlayerController>(GetController());
        VisualProfile && VisualProfile->MirrorMaterial && Player && Player->IsLocalController())
    {
        const FVector RiderEye = VehicleMesh->GetComponentTransform().TransformPosition(
            VisualProfile->DriverHip + FVector(6.0, 0.0, 63.5));
        FVector ViewOrigin;
        FRotator ViewRotation;
        Player->GetPlayerViewPoint(ViewOrigin, ViewRotation);
        RearViewMirrors->Update(DeltaSeconds, RiderEye, ViewOrigin, ViewRotation.Vector());
    }
    // Two-wheelers are paddled backward. Opposing input and the brake close the
    // throttle while wheel speed still drives the sound during engine braking.
    const bool bPaddlesBackward = VehicleKind == ERanwarVehicleKind::Scooter
        || VehicleKind == ERanwarVehicleKind::Motorcycle || VehicleKind == ERanwarVehicleKind::Bicycle;
    const bool bDriving = !bBrakePressed && ForwardSpeed * Throttle >= 0.0;
    const double MotorThrottle = bDriving ? (bPaddlesBackward ? FMath::Max(0.0, Throttle) : FMath::Abs(Throttle)) : 0.0;
    const double DrivenSpeed = bPaddlesBackward ? FMath::Max(0.0, ForwardSpeed) : ForwardSpeed;
    RanwarAudio::UpdateVehicleEngine(EngineAudio, static_cast<float>(DrivenSpeed * 0.036),
        static_cast<float>(MotorThrottle));
}

void ARanwarVehicle::UpdateActivaBalance(double DeltaSeconds)
{
    const double Support = HasDriver() ? FMath::SmoothStep(25.0, 200.0, FMath::Abs(ForwardSpeed)) : 0.0;
    const double Corner = (ForwardSpeed * 0.01) * ActivaYawRate;
    double Target = FMath::Clamp(-FMath::Atan2(Corner, ActivaGravity),
        -FMath::DegreesToRadians(31.0), FMath::DegreesToRadians(31.0)) * Support + ActivaRollKick;
    ActivaRollKick = FMath::FInterpConstantTo(ActivaRollKick, 0.0, DeltaSeconds, 0.72);
    if (bActivaDown)
    {
        Target = FMath::DegreesToRadians(66.0) * ActivaFallSide;
        ActivaFallHold -= DeltaSeconds;
        if (ActivaFallHold <= 0.0 && GetVelocity().SizeSquared2D() < FMath::Square(32.0)
            && (!HasDriver() || FMath::Abs(Throttle) < 0.05))
        {
            bActivaDown = false;
        }
    }
    const double Blend = 1.0 - FMath::Exp(-8.0 * DeltaSeconds);
    ActivaLean = FMath::Lerp(ActivaLean, Target, Blend);
    ActivaBump = FMath::FInterpConstantTo(ActivaBump, 0.0, DeltaSeconds, 0.26);
    ActivaViewPitch = FMath::Lerp(ActivaViewPitch, ActivaRoadPitch + ActivaBump, Blend);
    VehicleMesh->SetRelativeRotation(FQuat(FVector::ForwardVector, ActivaLean)
        * FQuat(FVector::RightVector, -ActivaViewPitch));
}

void ARanwarVehicle::UseHorn()
{
    const double Now = GetWorld()->GetTimeSeconds();
    if (HasDriver() && VehicleKind != ERanwarVehicleKind::Bicycle && Now - LastHornAt >= 0.5)
    {
        RanwarAudio::PlayHorn(*this, VehicleKind);
        LastHornAt = Now;
    }
}

void ARanwarVehicle::StartPowertrainAudio()
{
    const ERanwarVehicleVoice Voice = RanwarAudio::ResolveVehicleVoice(VehicleKind, VisualProfile.Get(), IsDoubleDecker());
    EngineAudio = RanwarAudio::StartVehicleEngine(*this, Voice);
}

void ARanwarVehicle::StopEngineAudio()
{
    if (IsValid(EngineAudio.Get()))
    {
        EngineAudio->Stop();
    }
    EngineAudio = nullptr;
}

void ARanwarVehicle::Advance(double Step)
{
    const ARanwarBus* Bus = DrivenBus.Get();
    const bool bBus = IsBus() && Bus != nullptr;
    const bool bActiva = UsesActivaDynamics();
    const bool bBicycle = HasBicycleDrivetrain();
    const FRanwarBicycleDynamicsProfile* Bicycle = GetBicycleDynamics();
    if (Bicycle)
    {
        BicycleRoadContact.Step(*Bicycle, Step);
    }
    const FRanwarChetakDriveProfile* ChetakDrive = GetChetakDrive();
    const FRanwarBulletPhysicsProfile* BikeLoad = UsesTwoWheelerLoad() ? &VisualProfile->BulletPhysics : nullptr;
    const FRanwarBulletPhysicsProfile* CarLoad = GetRoadLoadProfile();
    const FRanwarBulletPhysicsProfile* LoadProfile = BikeLoad ? BikeLoad : CarLoad;
    const bool bLoadTransfer = LoadProfile || Bicycle;
    const bool bK7DoorBrake = HasWalkableK7Cabin() && !AreK7DoorsClosed();
    const bool bHasPropulsion = HasDriver() && Condition > 0.0f && !bK7DoorBrake
        && (!HasDrivingInstruments() || BulletInstruments->GetState().HasFuel());
    if (IsBus() && !Bus && !VisualProfile)
    {
        ForwardSpeed = 0.0;
        return;
    }
    const FVehicleSetup& Spec = SetupFor(VehicleKind, Bus && Bus->IsDoubleDecker());
    const FRanwarCoachAxles Axles = bBus ? Bus->GetAxles() : FRanwarCoachAxles{};
    const double PreviousSpeed = ForwardSpeed;
    const FVector PreviousPath = GetActorForwardVector() * PreviousSpeed
        + GetActorRightVector() * (bActiva ? ActivaSideSpeed : RoadSideSpeed);
    double ActivaGrip = ActivaRoadGrip * ActivaGravity * FMath::Clamp(ActivaTireGrip, 0.18, 1.20);
    FActivaSteeringGeometry ActivaSteeringContact{};
    double ActivaRollingWeight = 0.0;
    FVector ActivaSlide = FVector::ZeroVector;
    double RoadYawRate = 0.0;
    double RoadGrip = GravityCm * DriveTireFriction;
    const double PreviousSteering = RoadSteering;
    FVector ChetakContact = FVector::ZeroVector;
    ChetakLateralAcceleration = 0.0;
    bool bWheelLock = false;
    bool bFrontWheelLocked = false;
    bool bRearWheelLocked = false;
    if (bActiva)
    {
        const double SpeedMps = PreviousSpeed * 0.01;
        const bool bCanSteer = HasDriver() && !bActivaDown;
        const bool bStop = bBrakePressed || !bCanSteer || SpeedMps * Throttle < 0.0;
        const bool bCanThrottle = bCanSteer && (bHasPropulsion || !HasDrivingInstruments());
        const double EffectiveThrottle = bCanThrottle ? Throttle : 0.0;
        const double Mass = MovingMassKg();
        const double NextSpeedMps = RanwarActivaDynamics::StepLongitudinalSpeed(SpeedMps,
            EffectiveThrottle, bStop, Mass, static_cast<double>(Condition) * 0.01, 1.0, Step);
        const double TurnLimit = ActivaSteeringLimit(SpeedMps);
        ActivaSteering = FMath::FInterpConstantTo(ActivaSteering, bCanSteer ? Steering * TurnLimit : 0.0,
            Step, FMath::DegreesToRadians(125.0));
        ActivaSteeringContact = ActivaSteeringGeometry(ActivaSteering);
        if (bActivaDown)
        {
            ActivaGrip *= 0.49;
            ActivaSlide = FMath::VInterpConstantTo(PreviousPath, FVector::ZeroVector, Step, ActivaGrip * 100.0);
        }
        const double RequestedAccel = (NextSpeedMps - SpeedMps) / Step;
        double AppliedAccel = FMath::Clamp(RequestedAccel, -ActivaGrip, ActivaGrip);
        if (LoadProfile && !bActivaDown)
        {
            const RanwarBulletPhysics::FTireContact Contact = RanwarBulletPhysics::CalculateTireContact(
                CalculateVehicleLoad(*LoadProfile), DriveFrontAxleCm, DriveRearAxleCm, ActivaGrip * 100.0 / GravityCm,
                LoadProfile->FrontBrakeShare, RequestedAccel * 100.0, bStop,
                LoadProfile->bHasFrontAbs, LoadProfile->bHasRearAbs);
            AppliedAccel = Contact.AppliedAcceleration * 0.01;
            ActivaGrip = Contact.LateralAcceleration * 0.01;
            bFrontWheelLocked = FMath::Abs(SpeedMps) > 0.8 && Contact.bFrontLocked;
            bRearWheelLocked = FMath::Abs(SpeedMps) > 0.8 && Contact.bRearLocked;
        }
        else
        {
            bWheelLock = bActivaDown || (bStop && FMath::Abs(RequestedAccel) > ActivaGrip + 0.2 && FMath::Abs(SpeedMps) > 0.8);
            ActivaGrip = FMath::Sqrt(FMath::Max(0.0, FMath::Square(ActivaGrip) - FMath::Square(AppliedAccel)));
        }
        ForwardSpeed += 100.0 * AppliedAccel * Step;
        const double DriveSpeedMps = ForwardSpeed * 0.01;
        ActivaYawRate = bCanSteer ? DriveSpeedMps * ActivaSteeringContact.Curvature : 0.0;
        const double CornerAccel = FMath::Abs(ActivaYawRate * DriveSpeedMps);
        if (CornerAccel > ActivaGrip && FMath::Abs(DriveSpeedMps) > 0.25)
        {
            ActivaYawRate = FMath::Lerp(ActivaYawRate, FMath::Sign(ActivaYawRate) * ActivaGrip / FMath::Abs(DriveSpeedMps), 0.82);
        }
        const double RollingGrip = FMath::Clamp(ActivaGrip / FMath::Max(CornerAccel, UE_SMALL_NUMBER), 0.0, 1.0);
        ActivaRollingWeight = (1.0 - FMath::SmoothStep(1.7, 3.0, FMath::Abs(DriveSpeedMps))) * RollingGrip;
    }
    else
    {
        const bool bPaddling = ChetakDrive && HasDriver() && Throttle < 0.0;
        const double EffectiveThrottle = bHasPropulsion || bPaddling ? Throttle : 0.0;
        const bool bOpposing = FMath::Abs(Throttle) > 0.06 && PreviousSpeed * Throttle < 0.0;
        const bool bStop = bBrakePressed || bK7DoorBrake || bOpposing || !HasDriver();
        double LaunchAcceleration = DriveAcceleration;
        double ReferenceMass = DriveMassKg;
        RanwarBulletPhysics::FLoad Load{};
        if (LoadProfile)
        {
            Load = CalculateVehicleLoad(*LoadProfile);
            ReferenceMass = LoadProfile->DryMassKg + LoadProfile->RiderMassKg
                + LoadProfile->FuelCapacityLitres * LoadProfile->FuelDensityKgPerLitre * LoadProfile->KerbFuelFraction;
            LaunchAcceleration *= ReferenceMass / Load.MassKg;
        }
        else if (Bicycle)
        {
            Load = RanwarBicycleDynamics::Load(*Bicycle, HasDriver(), BicycleRoadContact.Saddle.CompressionCm);
        }
        const double DriveCondition = static_cast<double>(Condition) * 0.01;
        const double Requested = ChetakDrive
            ? 100.0 * RanwarChetakDynamics::LongitudinalAcceleration(*ChetakDrive, PreviousSpeed * 0.01,
                EffectiveThrottle, bStop, Load.MassKg, ReferenceMass, VisualProfile->RearWheelRadius * 0.01,
                DriveMaxSpeed * 0.01, DriveReverseSpeed * 0.01, DriveBraking * 0.01, DriveCondition)
            : Bicycle ? RanwarBicycleDynamics::RequestedAccelerationCm(*Bicycle, PreviousSpeed, EffectiveThrottle,
                bStop, Load.MassKg, DriveCondition)
            : RoadAcceleration(PreviousSpeed, EffectiveThrottle, DriveMaxSpeed, DriveReverseSpeed,
                LaunchAcceleration, DriveBraking, DriveCondition, bStop);
        const RanwarBulletPhysics::FTireContact Contact = bLoadTransfer
            ? RanwarBulletPhysics::CalculateTireContact(Load, DriveFrontAxleCm, DriveRearAxleCm, DriveTireFriction,
                Bicycle ? Bicycle->FrontBrakeShare : LoadProfile->FrontBrakeShare, Requested, bStop,
                !Bicycle && LoadProfile->bHasFrontAbs, !Bicycle && LoadProfile->bHasRearAbs,
                Bicycle ? 0.0 : LoadProfile->FrontDriveShare)
            : RanwarBulletPhysics::FTireContact{};
        const double Applied = bLoadTransfer ? Contact.AppliedAcceleration : FMath::Clamp(Requested, -RoadGrip, RoadGrip);
        const double NextSpeed = PreviousSpeed + Applied * Step;
        if (bStop || FMath::Abs(EffectiveThrottle) <= 0.06)
        {
            ForwardSpeed = PreviousSpeed * NextSpeed > 0.0 ? NextSpeed : 0.0;
        }
        else
        {
            ForwardSpeed = EffectiveThrottle > 0.0 ? FMath::Clamp(NextSpeed, 0.0, DriveMaxSpeed)
                : FMath::Clamp(NextSpeed, -DriveReverseSpeed, 0.0);
        }
        const double Wheelbase = bBus ? FMath::Max(50.0, Axles.Front - Axles.Rear) : DriveWheelbaseCm;
        const double Speed = FMath::Abs(ForwardSpeed);
        const double SteeringLimit = bBus ? FMath::Abs(FMath::DegreesToRadians(BusSteeringAngle(1.0, Speed)))
            : FMath::Min(DriveSteeringLimit, FMath::Atan2(Wheelbase * RoadGrip * 1.32, FMath::Square(Speed)));
        RoadSteering = FMath::FInterpConstantTo(RoadSteering, HasDriver() ? Steering * SteeringLimit : 0.0,
            Step, FMath::DegreesToRadians(bBus ? 78.0 : 128.0));
        bFrontWheelLocked = Speed > 80.0 && Contact.bFrontLocked;
        bRearWheelLocked = Speed > 80.0 && Contact.bRearLocked;
        bWheelLock = Speed > 80.0 && !bLoadTransfer && !bBus && bStop && FMath::Abs(Requested) > RoadGrip + 20.0;
        RoadGrip = bLoadTransfer ? Contact.LateralAcceleration
            : FMath::Sqrt(FMath::Max(0.0, FMath::Square(RoadGrip) - FMath::Square(Applied)));
        const double RoadAngle = BikeLoad || bBicycle
            ? RanwarBulletPhysics::SteeredRoadAngle(VisualProfile->SteeringAxis, RoadSteering) : RoadSteering;
        double ContactWheelbase = Wheelbase;
        if (ChetakDrive)
        {
            ChetakContact = ChetakFrontContact(*VisualProfile, RoadSteering);
            ContactWheelbase = ChetakContact.X - DriveRearAxleCm + FMath::Tan(RoadAngle) * ChetakContact.Y;
        }
        RoadYawRate = GripLimitedYaw(ForwardSpeed, RoadAngle, ContactWheelbase, RoadGrip);
    }
    LateralImpactVelocity = FMath::VInterpConstantTo(LateralImpactVelocity, FVector::ZeroVector, Step, 720.0);
    ImpactTurnRate = FMath::FInterpConstantTo(ImpactTurnRate, 0.0, Step, 140.0);
    if (FMath::IsNearlyZero(ForwardSpeed, 1.0) && LateralImpactVelocity.IsNearlyZero(1.0)
        && FMath::IsNearlyZero(ImpactTurnRate, 1.0)
        && FMath::IsNearlyZero(bActiva ? ActivaSideSpeed : RoadSideSpeed, 1.0))
    {
        const double Yaw = GetActorRotation().Yaw;
        UpdateRoadWheels(FVector::ZeroVector, Yaw, Yaw, false);
        return;
    }
    const FVector Start = GetActorLocation();
    const double StartYaw = GetActorRotation().Yaw;
    const double Travel = ForwardSpeed * Step;
    const double Yaw = FMath::RadiansToDegrees((bActiva ? ActivaYawRate : RoadYawRate) * Step);
    const double TotalYaw = Yaw + ImpactTurnRate * Step;
    FRotator Rotation(0.0, StartYaw + TotalYaw, 0.0);
    if (!FMath::IsNearlyZero(TotalYaw) && !HasChassisClearance(Start, Rotation.Quaternion()))
    {
        Rotation.Yaw = StartYaw;
        ActivaYawRate = 0.0;
        RoadYawRate = 0.0;
    }
    if (ChetakDrive)
    {
        ChetakLateralAcceleration = ForwardSpeed * RoadYawRate;
    }
    const FVector StartDirection = FRotator(0.0, StartYaw, 0.0).Vector();
    const FVector Direction = Rotation.Vector();
    FVector TargetLocation = Start + Direction * Travel + LateralImpactVelocity * Step;
    const FVector Right = FVector::CrossProduct(FVector::UpVector, Direction);
    if (bActiva)
    {
        if (bActivaDown)
        {
            ForwardSpeed = FVector::DotProduct(ActivaSlide, Direction);
            ActivaSideSpeed = FVector::DotProduct(ActivaSlide, Right);
            TargetLocation = Start + (ActivaSlide + LateralImpactVelocity) * Step;
        }
        else
        {
            const double LaidBack = FVector::DotProduct(PreviousPath, Right);
            const double Neutral = ActivaYawRate * ActivaAxle;
            const double Metered = FMath::Min(ActivaGrip * 100.0, 8.5 * FMath::Abs(LaidBack - Neutral));
            ActivaSideSpeed = FMath::FInterpConstantTo(LaidBack, Neutral, Step, Metered);
            if ((bBrakePressed || !HasDriver()) && FMath::Abs(PreviousSpeed) < 15.0)
            {
                ActivaSideSpeed = FMath::FInterpConstantTo(ActivaSideSpeed, 0.0, Step, ActivaRoadGrip * ActivaGravity * 100.0);
            }
            TargetLocation += Right * ActivaSideSpeed * Step;
            if (ActivaRollingWeight > 0.0 && FMath::IsNearlyZero(ImpactTurnRate)
                && LateralImpactVelocity.IsNearlyZero())
            {
                const double HalfTurn = FMath::DegreesToRadians(Rotation.Yaw - StartYaw) * 0.5;
                const double ChordScale = FMath::IsNearlyZero(HalfTurn) ? 1.0 : FMath::Sin(HalfTurn) / HalfTurn;
                const FVector MidDirection = FRotator(0.0, (StartYaw + Rotation.Yaw) * 0.5, 0.0).Vector();
                // At walking speed, roll the rear contact along its arc and let the chassis turn about it.
                const FVector RollingLocation = Start + MidDirection * (Travel * ChordScale)
                    + (Direction - StartDirection) * ActivaAxle;
                TargetLocation = FMath::Lerp(TargetLocation, RollingLocation, ActivaRollingWeight);
                ActivaSideSpeed = FMath::Lerp(ActivaSideSpeed, Neutral, ActivaRollingWeight);
            }
        }
    }
    if (bBus)
    {
        // Keep the rear tyres on the driven arc and let the nose swing around them.
        const FVector MidDirection = FRotator(0.0, (StartYaw + Rotation.Yaw) * 0.5, 0.0).Vector();
        TargetLocation = Start + (StartDirection - Direction) * Axles.Rear + MidDirection * Travel
            + LateralImpactVelocity * Step;
    }
    else if (!bActiva)
    {
        // Conserve sideways movement when the available lateral grip drops under braking.
        const double InertialSideSpeed = FVector::DotProduct(PreviousPath, Right);
        const double RollingSideSpeed = RoadYawRate * (bLoadTransfer ? -DriveRearAxleCm : DriveWheelbaseCm * 0.45);
        const double SideGrip = FMath::Max(0.18 * DriveTireFriction * GravityCm, RoadGrip);
        const double Correction = FMath::Min(SideGrip, 11.0 * FMath::Abs(InertialSideSpeed - RollingSideSpeed));
        RoadSideSpeed = FMath::FInterpConstantTo(InertialSideSpeed, RollingSideSpeed, Step, Correction);
        TargetLocation += Right * RoadSideSpeed * Step;
    }
    const FVector RoadPlane = TargetLocation - FVector(0.0, 0.0, RideHeight());
    double GroundZ = 0.0;
    FVector BicycleFrontGround = FVector::ZeroVector;
    FVector BicycleRearGround = FVector::ZeroVector;
    FVector2D BicycleStepRise = FVector2D::ZeroVector;
    if (bBus)
    {
        if (!SampleBusGround(RoadPlane, Rotation, GroundZ))
        {
            ForwardSpeed = 0.0;
            return;
        }
    }
    else
    {
        const double RearAxle = bActiva ? -ActivaAxle : DriveRearAxleCm;
        const double FrontAxle = bActiva ? RearAxle + ActivaSteeringContact.FrontContactFromRearM.X * 100.0
            : ChetakDrive ? ChetakContact.X : DriveFrontAxleCm;
        const double FrontSide = bActiva ? ActivaSteeringContact.FrontContactFromRearM.Y * 100.0
            : ChetakDrive ? ChetakContact.Y : 0.0;
        const double ProbeUp = bActiva ? 20.5 : StepHeight + 3.0;
        double FrontZ = 0.0;
        double RearZ = 0.0;
        FVector FrontSite = RoadPlane + Direction * FrontAxle + Right * FrontSide;
        FVector RearSite = RoadPlane + Direction * RearAxle;
        FVector FrontNormal = FVector::UpVector;
        FVector RearNormal = FVector::UpVector;
        if (!SampleGround(FrontSite, ProbeUp, 82.0, FrontZ, Bicycle ? &FrontNormal : nullptr)
            || !SampleGround(RearSite, ProbeUp, 82.0, RearZ, Bicycle ? &RearNormal : nullptr))
        {
            ForwardSpeed = 0.0;
            RoadSideSpeed = ActivaSideSpeed = 0.0;
            LateralImpactVelocity = FVector::ZeroVector;
            return;
        }
        if (Bicycle)
        {
            FrontSite.Z = FrontZ;
            RearSite.Z = RearZ;
            BicycleFrontGround = FrontSite;
            BicycleRearGround = RearSite;
            BicycleStepRise = BicycleRoadContact.GroundRise(FrontSite, RearSite, FrontNormal, RearNormal);
            if (FMath::Max(BicycleStepRise.X, BicycleStepRise.Y) > Bicycle->MaxCurbRiseCm)
            {
                ForwardSpeed = 0.0;
                RoadSideSpeed = 0.0;
                LateralImpactVelocity = FVector::ZeroVector;
                return;
            }
        }
        const double AxleDistance = FrontAxle - RearAxle;
        GroundZ = FMath::Lerp(RearZ, FrontZ, FMath::Clamp(-RearAxle / AxleDistance, 0.0, 1.0));
        if (bActiva)
        {
            const double Grade = (FrontZ - RearZ) / AxleDistance;
            ActivaRoadPitch = FMath::Atan(Grade);
            const double Rise = GroundZ + RideHeight() - Start.Z;
            if (FMath::Abs(Rise) > 1.8)
            {
                ActivaBump = FMath::Clamp(Rise * 0.0035, -0.065, 0.085);
            }
            if (FMath::Abs(PreviousSpeed) > 15.0)
            {
                ForwardSpeed = FMath::Clamp(ForwardSpeed - 100.0 * ActivaGravity * Grade * Step,
                    -Spec.ReverseSpeed, Spec.MaxSpeed);
                if ((bBrakePressed || !HasDriver() || bActivaDown) && PreviousSpeed * ForwardSpeed <= 0.0)
                {
                    ForwardSpeed = 0.0;
                }
            }
        }
        else if (IsLeaningVehicle(VehicleKind))
        {
            const double Grade = (FrontZ - RearZ) / AxleDistance;
            RoadPitch = FMath::FInterpTo(RoadPitch, FMath::Atan(Grade), Step, 8.0);
            if ((ChetakDrive || Bicycle) && FMath::Abs(ForwardSpeed) > 15.0)
            {
                const double GradedSpeed = ForwardSpeed - GravityCm * FMath::Sin(FMath::Atan(Grade)) * Step;
                ForwardSpeed = GradedSpeed * ForwardSpeed > 0.0
                    ? FMath::Clamp(GradedSpeed, -DriveReverseSpeed, DriveMaxSpeed) : 0.0;
            }
        }
    }
    TargetLocation.Z = FMath::FInterpConstantTo(Start.Z, GroundZ + RideHeight(), Step, bBus ? 130.0 : 320.0);
    FHitResult Hit;
    SetActorLocationAndRotation(TargetLocation, Rotation, true, &Hit);
    if (Hit.bBlockingHit)
    {
        const FVector Incoming = (TargetLocation - Start) / FMath::Max(Step, UE_SMALL_NUMBER);
        ResolveChassisHit(Hit, FVector(Incoming.X, Incoming.Y, 0.0), Direction, bBus,
            Chassis->GetScaledBoxExtent().Y);
        if (Hit.bStartPenetrating && (bActiva || bLoadTransfer))
        {
            return;
        }
    }
    else if (Bicycle)
    {
        BicycleRoadContact.Observe(*Bicycle, BicycleFrontGround, BicycleRearGround, BicycleStepRise,
            PreviousSpeed, HasDriver());
    }
    if (bActiva)
    {
        const FVector Ran = GetActorLocation() - Start;
        const FVector MidDirection = FRotator(0.0, (StartYaw + Rotation.Yaw) * 0.5, 0.0).Vector();
        const FVector RoadForward = MidDirection * FMath::Cos(ActivaRoadPitch) + FVector::UpVector * FMath::Sin(ActivaRoadPitch);
        const FVector MidRight = FVector::CrossProduct(FVector::UpVector, MidDirection);
        const FVector FrontDirection = RoadForward * FMath::Cos(ActivaSteeringContact.RoadAngle)
            + MidRight * FMath::Sin(ActivaSteeringContact.RoadAngle);
        const FVector StartRight = FVector::CrossProduct(FVector::UpVector, StartDirection);
        const FVector FrontRan = Ran + (Direction - StartDirection) * (ActivaSteeringContact.FrontContactFromRearM.X * 100.0 - ActivaAxle)
            + (Right - StartRight) * (ActivaSteeringContact.FrontContactFromRearM.Y * 100.0);
        const FVector RearRan = Ran - (Direction - StartDirection) * ActivaAxle;
        ActivaFrontTravel += FVector::DotProduct(FrontRan, FrontDirection)
            * (bFrontWheelLocked ? 0.0 : bWheelLock ? 0.25 : 1.0);
        ActivaRearTravel += FVector::DotProduct(RearRan, RoadForward) * (bRearWheelLocked ? 0.0 : bWheelLock ? 0.12 : 1.0);
    }
    else if (BikeLoad || bBicycle)
    {
        const FVector TravelAfterSweep = GetActorLocation() - Start;
        const double EndYaw = GetActorRotation().Yaw;
        const double MidSteer = RanwarBulletPhysics::SteeredRoadAngle(VisualProfile->SteeringAxis,
            (PreviousSteering + RoadSteering) * 0.5);
        if (!bFrontWheelLocked && !bWheelLock)
        {
            FVector FrontTravel = TravelAfterSweep;
            double FrontAxleOffset = DriveFrontAxleCm;
            if (ChetakDrive)
            {
                const FVector PreviousContact = ChetakFrontContact(*VisualProfile, PreviousSteering);
                FrontTravel += FRotator(0.0, EndYaw, 0.0).RotateVector(ChetakContact)
                    - FRotator(0.0, StartYaw, 0.0).RotateVector(PreviousContact);
                FrontAxleOffset = 0.0;
            }
            MotorcycleFrontTravel += RanwarBulletPhysics::RollingTravel(
                FrontTravel, StartYaw, EndYaw, RoadPitch, FrontAxleOffset, MidSteer);
        }
        if (!bRearWheelLocked && !bWheelLock)
        {
            const double RearTravel = RanwarBulletPhysics::RollingTravel(
                TravelAfterSweep, StartYaw, EndYaw, RoadPitch, DriveRearAxleCm, 0.0);
            MotorcycleRearTravel += RearTravel;
            if (bBicycle && bHasPropulsion && Throttle > 0.06 && !bBrakePressed
                && PreviousSpeed >= 0.0 && ForwardSpeed > 0.0)
            {
                BicycleDrivenTravel += FMath::Max(0.0, RearTravel);
            }
        }
    }
    else
    {
        const FVector SweptTravel = GetActorLocation() - Start;
        const double EndYaw = GetActorRotation().Yaw;
        UpdateRoadWheels(SweptTravel, StartYaw, EndYaw, bWheelLock, bFrontWheelLocked, bRearWheelLocked);
        if (CarLoad)
        {
            RoadInstrumentTravel += RanwarBulletPhysics::RollingTravel(
                SweptTravel, StartYaw, EndYaw, 0.0, DriveRearAxleCm, 0.0);
        }
    }
}

void ARanwarVehicle::ResolveChassisHit(const FHitResult& Hit, const FVector& Incoming, const FVector& Direction,
    bool bBus, double HalfWidth)
{
    AActor* Other = Hit.GetActor();
    const FVector OtherVelocity = Other ? Other->GetVelocity() : FVector::ZeroVector;
    ARanwarVehicle* Struck = Cast<ARanwarVehicle>(Other);
    if (Struck && !Hit.bStartPenetrating)
    {
        Struck->ResolveExternalImpact(*this, Incoming, Hit.ImpactPoint, -Hit.ImpactNormal);
    }
    if (UsesActivaDynamics())
    {
        ResolveActivaHit(Other, Incoming - OtherVelocity, Hit.ImpactNormal, Hit.ImpactPoint, false);
        if (Hit.bStartPenetrating)
        {
            ForwardSpeed = 0.0;
            ActivaSideSpeed = 0.0;
        }
        return;
    }
    ARanwarCharacter* Pedestrian = Cast<ARanwarCharacter>(Other);
    const double OtherMass = Struck ? Struck->MovingMassKg()
        : Pedestrian ? RanwarActivaDynamics::DefaultRiderMassKg : Other && Other->IsA<ARanwarTrafficCar>() ? 1050.0 : 0.0;
    const auto Result = RoadImpact(Incoming, OtherVelocity, Hit.ImpactNormal, Hit.ImpactPoint - ImpactCenter(),
        HalfWidth, MovingMassKg(), OtherMass);
    if (!Hit.bStartPenetrating)
    {
        ApplyChetakImpactLean(Hit.ImpactNormal, Result.ClosingSpeed);
    }
    RoadSideSpeed = 0.0;
    if (Hit.bStartPenetrating || FVector::DotProduct(Result.Velocity, Hit.ImpactNormal) < -10.0)
    {
        ForwardSpeed *= 0.22;
        LateralImpactVelocity = FVector::ZeroVector;
    }
    else
    {
        ForwardSpeed = FVector::DotProduct(Result.Velocity, Direction);
        LateralImpactVelocity = bBus ? FVector::ZeroVector
            : FVector::VectorPlaneProject(Result.Velocity, Direction).GetClampedToMaxSize(335.0);
        ImpactTurnRate = bBus ? 0.0 : Result.TurnRate;
    }

    const bool bPedestrianHit = Pedestrian && Pedestrian != Driver.Get() && Result.ClosingSpeed > 260.0;
    const double Now = GetWorld()->GetTimeSeconds();
    if (!Hit.bStartPenetrating && (Result.ConditionLoss > 0.01f || bPedestrianHit)
        && (LastImpactActor.Get() != Other || Now - LastImpactAt >= 0.50))
    {
        LastImpactAt = Now;
        LastImpactActor = Other;
        Condition = FMath::Max(0.0f, Condition - Result.ConditionLoss);
        if (bPedestrianHit)
        {
            UGameplayStatics::ApplyDamage(Pedestrian, FMath::Clamp(Result.ClosingSpeed * 0.018, 0.0, 40.0),
                GetController(), this, nullptr);
        }
        else if (Result.DentDepth > 1.0f && !bBus && (!IsLeaningVehicle(VehicleKind) || GetChetakDrive()))
        {
            ApplyBodyDent(Hit, Result.DentDepth);
        }
    }
}

void ARanwarVehicle::ReceiveTrafficContact(AActor& Traffic, const FVector& IncomingVelocity,
    const FVector& Point, const FVector& Away)
{
    ResolveExternalImpact(Traffic, IncomingVelocity, Point, Away);
}

double ARanwarVehicle::MovingMassKg() const
{
    if (const FRanwarBicycleDynamicsProfile* Bicycle = GetBicycleDynamics())
    {
        return RanwarBicycleDynamics::Load(*Bicycle, HasDriver(), BicycleRoadContact.Saddle.CompressionCm).MassKg;
    }
    if (UsesTwoWheelerLoad())
    {
        return CalculateVehicleLoad(VisualProfile->BulletPhysics).MassKg;
    }
    if (const FRanwarBulletPhysicsProfile* RoadLoad = GetRoadLoadProfile())
    {
        return CalculateVehicleLoad(*RoadLoad).MassKg;
    }
    return DriveMassKg + (HasDriver() ? RanwarActivaDynamics::DefaultRiderMassKg : 0.0)
        + (IsCargoLoaded() ? 95.0 : 0.0);
}

FVector ARanwarVehicle::ImpactCenter() const
{
    if (const FRanwarBicycleDynamicsProfile* Bicycle = GetBicycleDynamics())
    {
        return VehicleMesh->GetComponentTransform().TransformPosition(
            RanwarBicycleDynamics::Load(*Bicycle, HasDriver(), BicycleRoadContact.Saddle.CompressionCm).CenterCm);
    }
    const FRanwarBulletPhysicsProfile* Load = UsesTwoWheelerLoad() ? &VisualProfile->BulletPhysics : GetRoadLoadProfile();
    return Load ? VehicleMesh->GetComponentTransform().TransformPosition(CalculateVehicleLoad(*Load).CenterCm)
        : GetActorLocation();
}

void ARanwarVehicle::ResolveExternalImpact(AActor& Other, const FVector& OtherVelocity,
    const FVector& Point, const FVector& Away)
{
    if (UsesActivaDynamics())
    {
        ResolveActivaHit(&Other, GetVelocity() - OtherVelocity, Away, Point, true);
        return;
    }
    if ((IsBus() && !HasDriver()) || FMath::Abs(Away.Z) > 0.65)
    {
        return;
    }
    const double Now = GetWorld()->GetTimeSeconds();
    if (LastImpactActor.Get() == &Other && Now - LastImpactAt < 0.30)
    {
        return;
    }
    const ARanwarVehicle* OtherVehicle = Cast<ARanwarVehicle>(&Other);
    const FVector Offset = Point - ImpactCenter();
    const auto Result = RoadImpact(GetVelocity(), OtherVelocity, Away, Offset, Chassis->GetScaledBoxExtent().Y,
        MovingMassKg(), OtherVehicle ? OtherVehicle->MovingMassKg() : 1050.0);
    if (Result.ClosingSpeed < 45.0)
    {
        return;
    }
    LastImpactActor = &Other;
    LastImpactAt = Now;
    Condition = FMath::Max(0.0f, Condition - Result.ConditionLoss);
    ApplyChetakImpactLean(Away, Result.ClosingSpeed);
    const FVector Forward = GetActorForwardVector();
    ForwardSpeed = FMath::Clamp(FVector::DotProduct(Result.Velocity, Forward), -DriveMaxSpeed, DriveMaxSpeed);
    LateralImpactVelocity = FVector::VectorPlaneProject(Result.Velocity, Forward).GetClampedToMaxSize(335.0);
    RoadSideSpeed = 0.0;
    ImpactTurnRate = IsBus() ? 0.0 : Result.TurnRate;
    if (Result.DentDepth > 1.0f && !IsBus() && (!IsLeaningVehicle(VehicleKind) || GetChetakDrive()))
    {
        FHitResult PanelHit;
        PanelHit.ImpactPoint = Point;
        PanelHit.ImpactNormal = Away;
        ApplyBodyDent(PanelHit, Result.DentDepth);
    }
    SetActorTickEnabled(true);
}

void ARanwarVehicle::ApplyChetakImpactLean(const FVector& Normal, double ClosingSpeed)
{
    if (!GetChetakDrive() || FMath::Abs(Normal.Z) > 0.65 || ClosingSpeed <= 120.0)
    {
        return;
    }
    const double Side = FVector::DotProduct(Normal.GetSafeNormal2D(), GetActorRightVector());
    const double Kick = FMath::Min(0.28, (ClosingSpeed - 120.0) * 0.0005);
    ChetakImpactLean = FMath::Clamp(ChetakImpactLean - Side * Kick, -0.35, 0.35);
}

void ARanwarVehicle::ResolveActivaHit(AActor* Other, const FVector& Relative, const FVector& Normal,
    const FVector& Point, bool bStruck)
{
    if (FMath::Abs(Normal.Z) >= 0.60)
    {
        return;
    }
    const FVector Away = Normal.GetSafeNormal2D();
    const double Closing = -FVector::DotProduct(Relative, Away) * 0.01;
    if (Closing <= 0.22)
    {
        return;
    }
    const double Mass = MovingMassKg();
    ARanwarCharacter* Pedestrian = Cast<ARanwarCharacter>(Other);
    double OtherMass = Pedestrian ? 75.0 : 0.0;
    if (const ARanwarVehicle* Vehicle = Cast<ARanwarVehicle>(Other))
    {
        OtherMass = Vehicle->MovingMassKg();
    }
    else if (Other && Other->IsA<ARanwarTrafficCar>())
    {
        OtherMass = 1050.0;
    }
    const double DeltaV = Closing * (OtherMass > 0.0 ? OtherMass / (Mass + OtherMass) : 1.0);
    const FVector Forward = GetActorForwardVector();
    const FVector Right = GetActorRightVector();
    const FVector LocalPoint = GetActorTransform().InverseTransformPosition(Point);
    const double Along = FVector::DotProduct(Away, Forward);
    const double Side = FVector::DotProduct(Away, Right);
    const int32 Zone = FMath::Abs(Side) > 0.64 ? (Side > 0.0 ? 2 : 3)
        : (FMath::Abs(Along) > 0.45 ? (Along < 0.0 ? 0 : 1) : (LocalPoint.X > 0.0 ? 0 : 1));
    if (!bStruck)
    {
        const FVector Before = Forward * ForwardSpeed + Right * ActivaSideSpeed;
        const FVector After = Before - Away * FMath::Min(0.0, FVector::DotProduct(Before, Away));
        ForwardSpeed = FVector::DotProduct(After, Forward);
        ActivaSideSpeed = FVector::DotProduct(After, Right);
    }
    const double Now = GetWorld()->GetTimeSeconds();
    if (LastImpactActor.Get() == Other && LastActivaImpactZone == Zone && Now - LastImpactAt < 0.18)
    {
        return;
    }
    const double Bounce = bStruck ? FMath::Min(DeltaV * 48.0, 320.0)
        : FMath::Clamp((DeltaV - 1.0) * 13.0, 0.0, 155.0);
    LateralImpactVelocity = (LateralImpactVelocity + Away * Bounce).GetClampedToMaxSize(320.0);
    const FVector ImpactOffset = UsesTwoWheelerLoad()
        ? GetActorTransform().InverseTransformVectorNoScale(Point - ImpactCenter()) : LocalPoint;
    ImpactTurnRate = FMath::Clamp(ImpactTurnRate + (ImpactOffset.X * Side - ImpactOffset.Y * Along) * Bounce * 0.006,
        -72.0, 72.0);
    const double SideDelta = FMath::Abs(Side) * DeltaV;
    const double AheadDelta = FMath::Abs(Along) * DeltaV;
    const double KickSign = SideDelta > 0.35 ? -FMath::Sign(Side) : FMath::Sign(LocalPoint.Y);
    ActivaRollKick = FMath::Clamp(ActivaRollKick + KickSign * FMath::DegreesToRadians(FMath::Min(34.0,
        SideDelta * 5.2 + FMath::Min(FMath::Abs(LocalPoint.Y) * AheadDelta * 0.075, 9.0))), -0.33, 0.33);
    const bool bFalls = SideDelta >= 3.1 || AheadDelta >= (Zone == 0 ? 7.4 : 8.5);
    if (bFalls && !bActivaDown)
    {
        bActivaDown = true;
        ActivaFallHold = 0.9;
        ActivaFallSide = KickSign == 0.0 ? (ActivaSteering <= 0.0 ? 1.0 : -1.0) : KickSign;
    }
    const double Severity = FMath::Clamp((FMath::Square(DeltaV) - 6.25) / 120.0, 0.0, 0.9);
    if (Severity >= 0.01 || bFalls)
    {
        LastImpactActor = Other;
        LastImpactAt = Now;
        LastActivaImpactZone = Zone;
        if (Pedestrian && Pedestrian != Driver.Get())
        {
            UGameplayStatics::ApplyDamage(Pedestrian, FMath::Min(40.0, Closing * 1.8), GetController(), this, nullptr);
        }
        else
        {
            Condition = FMath::Max(8.0f, Condition - static_cast<float>(70.0 * Severity));
            if (Zone >= 2 && Severity > 0.12)
            {
                FHitResult PanelHit;
                PanelHit.ImpactPoint = Point;
                PanelHit.ImpactNormal = Normal;
                ApplyBodyDent(PanelHit, static_cast<float>(Severity * 5.0));
            }
        }
    }
    if (!HasDriver() && (bActivaDown || Bounce > 1.0))
    {
        SetActorTickEnabled(true);
    }
}

void ARanwarVehicle::ApplyBodyDent(const FHitResult& Hit, float Depth)
{
    UStaticMesh* Body = VehicleMesh->GetStaticMesh();
    const FStaticMeshRenderData* RenderData = Body && Body->bAllowCPUAccess ? Body->GetRenderData() : nullptr;
    if (!RenderData)
    {
        return;
    }
    // Use a resident CPU-readable LOD. Cooked headless runs have no render data,
    // and a streamed or platform-stripped LOD may still have section metadata.
    const auto& Lods = RenderData->LODResources;
    const int32 FirstResident = RenderData->GetCurrentFirstLODIdx(Body->GetMinLODIdx());
    if (!Lods.IsValidIndex(FirstResident))
    {
        return;
    }
    int32 LOD = INDEX_NONE;
    for (int32 Index = FMath::Max(1, FirstResident); Index < Lods.Num(); ++Index)
    {
        if (CanReadDentLod(Lods[Index]))
        {
            LOD = Index;
            break;
        }
    }
    if (LOD == INDEX_NONE && FirstResident == 0 && CanReadDentLod(Lods[0]))
    {
        LOD = 0;
    }
    if (LOD == INDEX_NONE)
    {
        return;
    }
    const FTransform Frame = VehicleMesh->GetComponentTransform();
    FVector Point = Frame.InverseTransformPosition(Hit.ImpactPoint);
    const FBox Bounds = Body->GetBoundingBox();
    const bool bActiva = UsesActivaDynamics();
    Point.Z = FMath::Clamp(Point.Z, Bounds.Min.Z + (bActiva ? 15.0 : 34.0), Bounds.Max.Z - (bActiva ? 12.0 : 48.0));
    const FVector Inward = Frame.InverseTransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal2D();
    if (Inward.IsNearlyZero())
    {
        return;
    }
    FRanwarPanelDent* Match = PanelDents.FindByPredicate([&](const FRanwarPanelDent& Dent)
        { return FVector::DistSquared(Dent.Position, Point) < 1600.0 && FVector::DotProduct(Dent.Inward, Inward) > 0.65; });
    if (Match)
    {
        Match->Depth = FMath::Min(bActiva ? 5.0 : 28.0, Match->Depth + Depth * 0.70);
    }
    else if (PanelDents.Num() < 4)
    {
        PanelDents.Add({Point, Inward, Depth});
    }
    else
    {
        int32 Smallest = 0;
        for (int32 Index = 1; Index < PanelDents.Num(); ++Index)
        {
            if (PanelDents[Index].Depth < PanelDents[Smallest].Depth)
            {
                Smallest = Index;
            }
        }
        if (PanelDents[Smallest].Depth >= Depth)
        {
            return;
        }
        PanelDents[Smallest] = {Point, Inward, Depth};
    }

    if (!DamagedBody)
    {
        DamagedBody = NewObject<UProceduralMeshComponent>(this, TEXT("DeformedVehicleBody"));
        DamagedBody->SetupAttachment(VehicleMesh);
        DamagedBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        DamagedBody->SetGenerateOverlapEvents(false);
        DamagedBody->SetCanEverAffectNavigation(false);
        DamagedBody->RegisterComponent();
    }

    const auto& Sections = Lods[LOD].Sections;
    DamagedBody->ClearAllMeshSections();
    for (int32 Index = 0; Index < Sections.Num(); ++Index)
    {
        if (Sections[Index].NumTriangles == 0)
        {
            continue;
        }
        TArray<FVector> Positions;
        TArray<int32> Triangles;
        TArray<FVector> Normals;
        TArray<FVector2D> UVs;
        TArray<FProcMeshTangent> Tangents;
        UKismetProceduralMeshLibrary::GetSectionFromStaticMesh(Body, LOD, Index, Positions, Triangles, Normals, UVs, Tangents);
        if (Positions.IsEmpty() || Triangles.IsEmpty())
        {
            continue;
        }
        for (FVector& Vertex : Positions)
        {
            const double LowerBody = FMath::SmoothStep(Bounds.Min.Z + (bActiva ? 7.0 : 13.0),
                Bounds.Min.Z + (bActiva ? 15.0 : 34.0), Vertex.Z);
            const double UpperBody = 1.0 - FMath::SmoothStep(Bounds.Max.Z - (bActiva ? 19.0 : 49.0),
                Bounds.Max.Z - (bActiva ? 6.0 : 20.0), Vertex.Z);
            Vertex = FMath::Lerp(Vertex, DentRanwarVehiclePanel(Vertex, MakeArrayView(PanelDents)), LowerBody * UpperBody);
        }
        DamagedBody->CreateMeshSection(Index, Positions, Triangles, Normals, UVs, {}, Tangents, false);
        DamagedBody->SetMaterial(Index, VehicleMesh->GetMaterial(Sections[Index].MaterialIndex));
    }
    Headlamps->SetDeformedBody(*VehicleMesh, *DamagedBody, LOD);
    VehicleMesh->SetVisibility(DamagedBody->GetNumSections() == 0, false);
}

void ARanwarVehicle::SetThrottle(float Value)
{
    Throttle = FMath::IsFinite(Value) ? FMath::Clamp(Value, -1.0f, 1.0f) : 0.0;
}

void ARanwarVehicle::SetSteering(float Value)
{
    Steering = FMath::IsFinite(Value) ? FMath::Clamp(Value, -1.0f, 1.0f) : 0.0;
}

void ARanwarVehicle::Turn(float Value)
{
    if (!FMath::IsNearlyZero(Value))
    {
        CameraYaw = FRotator::NormalizeAxis(CameraYaw + Value);
        CameraLookTime = 1.3;
    }
}

void ARanwarVehicle::LookUp(float Value)
{
    CameraPitch = FMath::Clamp(CameraPitch + Value, -55.0, 15.0);
}

void ARanwarVehicle::TurnWithStick(float Value)
{
    Turn(Value * 115.0f * GetWorld()->GetDeltaSeconds());
}

void ARanwarVehicle::LookUpWithStick(float Value)
{
    LookUp(Value * 95.0f * GetWorld()->GetDeltaSeconds());
}

void ARanwarVehicle::PressBrake()
{
    bBrakePressed = true;
    Headlamps->SetBrakePressed(true);
}

void ARanwarVehicle::ReleaseBrake()
{
    bBrakePressed = false;
    Headlamps->SetBrakePressed(false);
}

void ARanwarVehicle::RequestExit()
{
    ExitDriver();
}

void ARanwarVehicle::UpdateVehicleLook(double DeltaSeconds)
{
    CameraLookTime = FMath::Max(0.0, CameraLookTime - DeltaSeconds);
    if (CameraLookTime == 0.0 && FMath::Abs(ForwardSpeed) > 170.0)
    {
        CameraYaw = FMath::FInterpTo(CameraYaw, 0.0, DeltaSeconds, 2.1);
    }
    Arm->SetRelativeRotation(FRotator(CameraPitch, CameraYaw, 0.0));

    const FVehicleSetup& Spec = SetupFor(VehicleKind, IsDoubleDecker());
    const double SpeedRatio = FMath::Abs(ForwardSpeed) / DriveMaxSpeed;
    const float TargetBlend = static_cast<float>(FMath::SmoothStep(0.12, 0.85, SpeedRatio));
    CameraSpeedBlend = FMath::FInterpTo(CameraSpeedBlend, TargetBlend, static_cast<float>(DeltaSeconds), 3.0f);
    Arm->TargetArmLength = static_cast<float>(Spec.CameraDistance) * FMath::Lerp(SlowCameraArmScale, 1.0f, CameraSpeedBlend);
    DriverCamera->SetFieldOfView(FMath::Lerp(SlowVehicleFieldOfView, FastVehicleFieldOfView, CameraSpeedBlend));
}

bool ARanwarVehicle::ShowDriver(ARanwarCharacter& Character)
{
    const bool bMetaHuman = IsValid(Character.GetMetaHumanVisual());
    const USkeletalMeshComponent* OnFoot = Character.GetAvatarBody();
    USkeletalMesh* Rig = OnFoot->GetSkeletalMeshAsset();
    if (!Rig)
    {
        return !bMetaHuman;
    }
    const FReferenceSkeleton& Reference = Rig->GetRefSkeleton();
    const int32 HipIndex = Reference.FindBoneIndex(bMetaHuman ? TEXT("pelvis") : TEXT("Hips"));
    if (HipIndex == INDEX_NONE)
    {
        return !bMetaHuman;
    }
    SeatedDriver->SetSkinnedAssetAndUpdate(Rig, true);
    const bool bDoubleDecker = IsDoubleDecker();
    const FVehicleSetup& Spec = SetupFor(VehicleKind, bDoubleDecker);
    const FQuat Orientation = Character.GetAvatarFacing();
    const FVector Hip = ToComponentSpace(Reference, Reference.GetRefBonePose(), HipIndex).GetLocation();
    SeatedDriver->SetRelativeScale3D(FVector(Spec.DriverScale));
    SeatedDriver->SetRelativeRotation(Orientation);
    const FDriverContacts Contacts = ModelDriverContacts(VehicleKind, VisualProfile.Get(), bDoubleDecker);
    FVector DriverHip = Spec.DriverHip;
    if (VisualProfile && !VisualProfile->DriverHip.IsNearlyZero())
    {
        DriverHip = VisualProfile->DriverHip;
    }
    else if (!Contacts.SeatHip.IsNearlyZero())
    {
        DriverHip = Contacts.SeatHip;
    }
    if (VisualProfile && VehicleKind == ERanwarVehicleKind::Motorcycle
        && VisualProfile->GetFName() == FName(TEXT("MotorcycleVinishProfile")))
    {
        // Sit on the front half of the detailed saddle so the outer grip stays within reach at full steering lock.
        DriverHip.X += 5.0;
    }
    SeatedDriver->SetRelativeLocation(DriverHip - Orientation.RotateVector(Hip * Spec.DriverScale));
    BicycleRiderBaseLocation = SeatedDriver->GetRelativeLocation();

    FitDriverPose(Character, *Rig);
    SeatedDriver->SetVisibility(!bMetaHuman);
    return !bMetaHuman || Character.AttachMetaHumanRider(*VehicleMesh, *SeatedDriver);
}

void ARanwarVehicle::FitDriverPose(ARanwarCharacter& Character, const USkeletalMesh& Rig)
{
    FVector PedalContacts[2];
    bool bHasPedals = false;
    if (HasBicycleDrivetrain())
    {
        const UStaticMeshComponent* Left = FindServicePart(TEXT("PedalLeft"));
        const UStaticMeshComponent* Right = FindServicePart(TEXT("PedalRight"));
        if (Left && Right)
        {
            const auto ContactInVehicle = [this](const UStaticMeshComponent& Pedal)
            {
                return VehicleMesh->GetComponentTransform().InverseTransformPosition(
                    Pedal.GetComponentTransform().TransformPosition(VisualProfile->BicyclePedalContact));
            };
            PedalContacts[0] = ContactInVehicle(*Left);
            PedalContacts[1] = ContactInVehicle(*Right);
            bHasPedals = true;
        }
    }
    FitSeatedPose(*SeatedDriver, Rig, VehicleKind, IsValid(Character.GetMetaHumanVisual()), VisualProfile.Get(),
        VisualProfile && VisualProfile->Fork ? VisualFork.Get() : nullptr, VisualSteerAngle, IsDoubleDecker(),
        nullptr, bHasPedals ? PedalContacts : nullptr);
}

void ARanwarVehicle::RestoreDriver(ARanwarCharacter& Character, const FVector* ExitLocation)
{
    ARanwarBus* Bus = DrivenBus.Get();
    if (IsBus() && Bus)
    {
        Chassis->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Bus->UpdateWheelMotion(0.0, 0.0);
        Bus->SetDrivingVisuals(false);
    }
    else if (HasWalkableK7Cabin())
    {
        Chassis->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    }
    if (ExitLocation)
    {
        const FRotator Heading(0.0, GetActorRotation().Yaw, 0.0);
        Character.SetActorLocationAndRotation(*ExitLocation, Heading, false, nullptr, ETeleportType::TeleportPhysics);
    }
    Character.SetActorHiddenInGame(false);
    Character.RestoreMetaHumanVisual();
    Character.SetActorEnableCollision(true);
    Character.GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    if (Bus)
    {
        Bus->RebasePassenger(Character);
    }
    SeatedDriver->SetVisibility(false);
}

bool ARanwarVehicle::FindExitLocation(const ARanwarCharacter& Character, FVector& ExitLocation) const
{
    if (IsBus() && DrivenBus.IsValid())
    {
        const ARanwarBus* Bus = DrivenBus.Get();
        return Bus && Bus->FindDriverExitLocation(Character, ExitLocation);
    }
    if (HasWalkableK7Cabin() && FindK7DriverExit(Character, ExitLocation))
    {
        return true;
    }
    const UCapsuleComponent* Capsule = Character.GetCapsuleComponent();
    const float Radius = Capsule->GetScaledCapsuleRadius();
    const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, HalfHeight);
    const FVector Extent = Chassis->GetScaledBoxExtent();
    const double Side = Extent.Y + Radius + 18.0;
    const double End = Extent.X + Radius + 18.0;
    const FVector Offsets[] = {
        FVector(0.0, Side, 0.0), FVector(0.0, -Side, 0.0),
        FVector(-End, 0.0, 0.0), FVector(End, 0.0, 0.0)
    };
    const ECollisionChannel Channel = Capsule->GetCollisionObjectType();
    const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    const FVector Origin = GetActorLocation() - FVector(0.0, 0.0, RideHeight());
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVehicleExit), true, &Character);
    FCollisionQueryParams PathQuery(Query);
    PathQuery.AddIgnoredActor(this);
    for (const FVector& Offset : Offsets)
    {
        FVector Candidate = Origin + GetActorRotation().RotateVector(Offset);
        double GroundZ;
        if (!SampleGround(Candidate, 48.0, 90.0, GroundZ))
        {
            continue;
        }
        Candidate.Z = GroundZ + HalfHeight + 4.0;
        const FVector PathStart(Origin.X, Origin.Y, FMath::Max(Origin.Z, GroundZ) + HalfHeight + 4.0);
        if (!GetWorld()->OverlapBlockingTestByChannel(Candidate, FQuat::Identity, Channel, Shape, Query, Responses)
            && !GetWorld()->SweepTestByChannel(PathStart, Candidate, FQuat::Identity, Channel, Shape, PathQuery, Responses))
        {
            ExitLocation = Candidate;
            return true;
        }
    }
    return false;
}

bool ARanwarVehicle::SampleGround(const FVector& Position, double Up, double Down, double& GroundZ, FVector* Normal) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVehicleGround), true, this);
    if (const ARanwarBus* Bus = DrivenBus.Get())
    {
        Query.AddIgnoredActor(Bus);
    }
    const FCollisionObjectQueryParams WorldStatic(ECC_WorldStatic);
    FHitResult Hit;
    const FVector Above = Position + FVector(0.0, 0.0, Up);
    const FVector Below = Position - FVector(0.0, 0.0, Down);
    if (!GetWorld()->LineTraceSingleByObjectType(Hit, Above, Below, WorldStatic, Query) || Hit.ImpactNormal.Z < 0.60)
    {
        return false;
    }
    GroundZ = Hit.ImpactPoint.Z;
    if (Normal)
    {
        *Normal = Hit.ImpactNormal;
    }
    return true;
}

bool ARanwarVehicle::SampleBusGround(const FVector& RoadPlane, const FRotator& Heading, double& GroundZ) const
{
    const FRanwarCoachAxles Axles = DrivenBus->GetAxles();
    const FVector Forward = Heading.Vector();
    const FVector Right(-Forward.Y, Forward.X, 0.0);
    double Lowest = TNumericLimits<double>::Max();
    double Highest = -Lowest;
    double Total = 0.0;
    for (const double Axle : {Axles.Front, Axles.Rear})
    {
        for (const double Lateral : {-Axles.HalfTrack, Axles.HalfTrack})
        {
            double TireZ = 0.0;
            if (!SampleGround(RoadPlane + Forward * Axle + Right * Lateral, 25.0, 48.0, TireZ))
            {
                return false;
            }
            Lowest = FMath::Min(Lowest, TireZ);
            Highest = FMath::Max(Highest, TireZ);
            Total += TireZ;
        }
    }
    GroundZ = Total * 0.25;
    return Highest - Lowest <= 21.0 && FMath::Abs(GroundZ - RoadPlane.Z) <= 20.0;
}

bool ARanwarVehicle::HasChassisClearance(const FVector& Location, const FQuat& Rotation,
    const ARanwarCharacter* IgnoredCharacter) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarVehicleChassis), true, this);
    if (const ARanwarBus* Bus = DrivenBus.Get())
    {
        Query.AddIgnoredActor(Bus);
    }
    if (IgnoredCharacter)
    {
        Query.AddIgnoredActor(IgnoredCharacter);
    }
    const FCollisionShape Shape = FCollisionShape::MakeBox(Chassis->GetScaledBoxExtent() - FVector(1.0));
    const FCollisionResponseParams Responses(Chassis->GetCollisionResponseToChannels());
    return !GetWorld()->OverlapBlockingTestByChannel(Location, Rotation, Chassis->GetCollisionObjectType(), Shape, Query, Responses);
}

double ARanwarVehicle::RideHeight() const
{
    const double Clearance = UsesActivaDynamics() ? 17.1 : ChassisGroundClearance;
    return Chassis->GetScaledBoxExtent().Z + Clearance;
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarRoadDynamicsTest, "AamchiMumbai.Ranwar.VehicleRoadDynamics",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FRanwarRoadDynamicsTest::RunTest(const FString&)
{
    constexpr double TopSpeed = 2400.0;
    constexpr double ReverseSpeed = 260.0;
    constexpr double Launch = 420.0;
    constexpr double Brakes = 680.0;
    TestTrue(TEXT("Launch accelerates, rolling resistance coasts, brake slows"),
        RoadAcceleration(0.0, 1.0, TopSpeed, ReverseSpeed, Launch, Brakes, 1.0, false) > 0.0
        && RoadAcceleration(900.0, 0.0, TopSpeed, ReverseSpeed, Launch, Brakes, 1.0, false) < 0.0
        && RoadAcceleration(900.0, 1.0, TopSpeed, ReverseSpeed, Launch, Brakes, 1.0, true) == -Brakes);
    TestTrue(TEXT("Reverse input brakes before reversing"),
        RoadAcceleration(260.0, -1.0, TopSpeed, ReverseSpeed, Launch, Brakes, 1.0, false) == -Brakes
        && RoadAcceleration(0.0, -1.0, TopSpeed, ReverseSpeed, Launch, Brakes, 1.0, false) < 0.0);
    TestTrue(TEXT("Full throttle balances drag at the authored limit"),
        FMath::Abs(RoadAcceleration(TopSpeed, 1.0, TopSpeed, ReverseSpeed, Launch, Brakes, 1.0, false)) < 0.1);

    const double Steer = FMath::DegreesToRadians(27.0);
    const double Left = RoadWheelAngle(Steer, 240.0, -67.0);
    const double Right = RoadWheelAngle(Steer, 240.0, 67.0);
    TestTrue(TEXT("Inside front wheel turns more than the outside front wheel"), Right > Steer && Steer > Left);
    TestTrue(TEXT("Reversing reverses yaw and wheel roll"),
        GripLimitedYaw(340.0, Steer, 240.0, 650.0) > 0.0
        && GripLimitedYaw(-340.0, Steer, 240.0, 650.0) < 0.0
        && FMath::IsNearlyZero(WheelRotation(WheelRotation(0.0, 55.0, 32.0), -55.0, 32.0)));
    TestTrue(TEXT("Cornering cannot consume more than the remaining lateral grip"),
        FMath::Abs(2000.0 * GripLimitedYaw(2000.0, Steer, 240.0, 150.0)) <= 150.01);

    const FVector Speed(1200.0, 0.0, 0.0);
    const FVector Away(-1.0, 0.0, 0.0);
    const FVector Contact(145.0, 45.0, 0.0);
    const FRanwarVehicleImpact Heavy = RoadImpact(Speed, FVector::ZeroVector, Away, Contact, 80.0, 980.0, 160.0);
    const FRanwarVehicleImpact Light = RoadImpact(Speed, FVector::ZeroVector, Away, Contact, 38.0, 160.0, 980.0);
    const FRanwarVehicleImpact Wall = RoadImpact(Speed, FVector::ZeroVector, Away, Contact, 80.0, 980.0, 0.0);
    TestTrue(TEXT("A lighter vehicle receives a greater speed change and damage"),
        Heavy.Velocity.X > Light.Velocity.X && Light.ConditionLoss > Heavy.ConditionLoss);
    TestTrue(TEXT("A solid obstacle rebounds and damages a car at road speed"),
        Wall.Velocity.X < 0.0 && Wall.ConditionLoss > 15.0f && Wall.DentDepth > 2.0f);
    return true;
}
#endif

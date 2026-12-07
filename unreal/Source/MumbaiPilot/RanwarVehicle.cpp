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
    constexpr double VisualSteeringLimit = 25.0;
    constexpr double MetaHumanSoleAllowance = 1.4;
    constexpr double BusSteeringLimit = 35.0;
    constexpr double BusExitSpeed = 12.0;
    constexpr double CargoTailgateOpenAngle = -90.0;
    constexpr double CargoTailgateSpeed = 245.0;
    // MMRTA CNG auto-rickshaw and non-AC black-and-yellow taxi cards, effective 1 September 2026.
    constexpr FRanwarFareTariff MumbaiAutoTariff{1822};
    constexpr FRanwarFareTariff MumbaiTaxiTariff{2190};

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
        double TurnRate;
        double CameraDistance;
        double WheelRadius;
        int32 WheelCount;
    };

    const FVehicleSetup& SetupFor(ERanwarVehicleKind Kind, bool bDoubleDecker = false)
    {
        static const FVehicleSetup Hatchback{
            TEXT("Hatchback"), NSLOCTEXT("RanwarVehicle", "Hatchback", "Hatchback"),
            FVector(187.0, 82.0, 62.0), FVector(5.0, 35.0, 99.0), 0.72,
            2200.0, 425.0, 720.0, 92.0, 620.0, 32.0, 4
        };
        static const FVehicleSetup Rickshaw{
            TEXT("Rickshaw"), NSLOCTEXT("RanwarVehicle", "Rickshaw", "Auto-rickshaw"),
            FVector(134.0, 64.0, 76.0), FVector(18.5, 0.0, 74.5), 0.84,
            1300.0, 350.0, 580.0, 115.0, 570.0, 25.0, 3
        };
        static const FVehicleSetup CargoRickshaw{
            TEXT("CargoRickshaw"), NSLOCTEXT("RanwarVehicle", "CargoRickshaw", "Cargo rickshaw"),
            FVector(168.0, 78.0, 131.0), FVector(42.5, 0.0, 88.8), 0.85,
            1320.0, 280.0, 440.0, 91.0, 645.0, 24.6, 3
        };
        static const FVehicleSetup Motorcycle{
            TEXT("Motorcycle"), NSLOCTEXT("RanwarVehicle", "Motorcycle", "Motorcycle"),
            FVector(98.0, 37.0, 74.0), FVector(-10.0, 0.0, 86.5), 0.94,
            2000.0, 200.0, 880.0, 103.0, 530.0, 31.0, 2
        };
        static const FVehicleSetup Scooter{
            TEXT("Scooter"), NSLOCTEXT("RanwarVehicle", "Scooter", "Scooter"),
            FVector(93.0, 35.0, 73.0), FVector(-15.5, 0.0, 89.5), 0.94,
            1500.0, 180.0, 760.0, 116.0, 510.0, 24.5, 2
        };
        static const FVehicleSetup BestBus{
            TEXT("BestBus"), NSLOCTEXT("RanwarVehicle", "BestBus", "BEST bus"),
            FVector(435.0, 126.0, 153.0), FVector(365.0, 82.0, 155.0), 0.95,
            1250.0, 250.0, 280.0, 0.0, 1080.0, 47.0, 4
        };
        static const FVehicleSetup BestDoubleDecker{
            TEXT("BestDoubleDecker"), NSLOCTEXT("RanwarVehicle", "BestDoubleDecker", "BEST double-decker"),
            FVector(450.0, 126.0, 222.0), FVector(325.0, 61.1, 142.5), 0.95,
            1120.0, 250.0, 245.0, 0.0, 1240.0, 46.0, 4
        };
        switch (Kind)
        {
        case ERanwarVehicleKind::Rickshaw: return Rickshaw;
        case ERanwarVehicleKind::CargoRickshaw: return CargoRickshaw;
        case ERanwarVehicleKind::Motorcycle: return Motorcycle;
        case ERanwarVehicleKind::Scooter: return Scooter;
        case ERanwarVehicleKind::BestBus: return bDoubleDecker ? BestDoubleDecker : BestBus;
        default: return Hatchback;
        }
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

    void FitSeatedPose(UPoseableMeshComponent& Rider, const USkeletalMesh& Rig, ERanwarVehicleKind Kind,
        bool bMetaHuman, const URanwarVehicleVisualProfile* Profile, const USceneComponent* Fork, double SteerAngle,
        bool bDoubleDecker = false, const RanwarDriverPose::FAmbientCab* Cab = nullptr)
    {
        const FReferenceSkeleton& Reference = Rig.GetRefSkeleton();
        TArray<FTransform>& Pose = Rider.BoneSpaceTransforms;
        Pose = Reference.GetRefBonePose();
        FDriverContacts Contacts = ContactsFor(Kind, Profile != nullptr, bDoubleDecker);
        const double CenterY = Cab ? Cab->Hip.Y : SetupFor(Kind, bDoubleDecker).DriverHip.Y;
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
        const double GripCenterY = Cab ? Cab->SteeringCenter.Y : CenterY;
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
            const FVector Ankle(Contacts.Ankle.X, CenterY + Side * Contacts.Ankle.Y,
                Contacts.Ankle.Z + (bMetaHuman ? MetaHumanSoleAllowance : 0.0));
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
            ReachContact(Reference, Pose, Leg, Knee, Foot, RiderTransform.InverseTransformPosition(Ankle),
                RiderTransform.InverseTransformVectorNoScale(FVector(1.0, Side * Contacts.KneeSpread, 0.28)));
            const FVector ToeDirection = RiderTransform.InverseTransformVectorNoScale(
                FVector(1.0, Side * 0.12, -Contacts.ToeSlope));
            AlignFoot(Reference, Pose, Foot, Toe, ToeDirection);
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
    return Body && Fork && FrontWheel && RearWheel
        && !ForkPivot.ContainsNaN() && !FrontWheelPivot.ContainsNaN() && !RearWheelPivot.ContainsNaN()
        && !SteeringAxis.ContainsNaN() && SteeringAxis.IsNormalized() && !DriverHip.ContainsNaN()
        && FrontWheelRadius >= 10.0 && FrontWheelRadius <= 60.0
        && RearWheelRadius >= 10.0 && RearWheelRadius <= 60.0;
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
    const bool bKeepAssignedMesh = VehicleKind == Kind && VehicleMesh->GetStaticMesh() != nullptr;
    if (VehicleKind != Kind)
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
    }
    VehicleKind = Kind;
    Chassis->SetBoxExtent(Spec.ChassisExtent);
    VehicleMesh->SetRelativeLocation(FVector(0.0, 0.0, -RideHeight()));
    Arm->TargetArmLength = static_cast<float>(Spec.CameraDistance) * SlowCameraArmScale;

    if (IsBus())
    {
        Chassis->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        VehicleMesh->SetStaticMesh(nullptr);
        GlassWipers->Configure(*VehicleMesh);
        FareDisplay->Configure(*VehicleMesh, false);
        SetDetailedVisual(nullptr);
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

    Arm->SetRelativeLocation(FVector(0.0, 0.0, IsCargoRickshaw() ? 120.0 : 58.0));
    if (!bKeepAssignedMesh || AuthoredProfile)
    {
        const FString Package = FString(TEXT("/Game/Ranwar/Vehicles/")) + Spec.AssetName;
        const FString ProfileName = FString(Spec.AssetName) + TEXT("VinishProfile");
        const FString ProfilePackage = FString(TEXT("/Game/Ranwar/Vehicles/")) + ProfileName;
        URanwarVehicleVisualProfile* Detailed = AuthoredProfile;
        if (!Detailed && Spec.WheelCount == 2 && FPackageName::DoesPackageExist(ProfilePackage, nullptr, false))
        {
            Detailed = LoadObject<URanwarVehicleVisualProfile>(nullptr, *(ProfilePackage + TEXT(".") + ProfileName));
        }
        SetDetailedVisual(Detailed && Detailed->HasValidGeometry() ? Detailed : nullptr);
        if (!VisualProfile)
        {
            UStaticMesh* Asset = FPackageName::DoesPackageExist(Package, nullptr, false)
                ? LoadObject<UStaticMesh>(nullptr, *(Package + TEXT(".") + Spec.AssetName)) : nullptr;
            VehicleMesh->SetStaticMesh(Asset);
            VehicleMesh->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
        }
    }
    GlassWipers->Configure(*VehicleMesh, VisualProfile ? VisualProfile->WiperProfile.Get() : nullptr);
    FareDisplay->Configure(*VehicleMesh, Kind == ERanwarVehicleKind::Rickshaw);
    Headlamps->Configure(*VehicleMesh, Kind, Spec.ChassisExtent);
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
    VisualProfile = Profile;
    VisualFork->SetStaticMesh(Profile ? Profile->Fork.Get() : nullptr);
    VisualFrontWheel->SetStaticMesh(Profile ? Profile->FrontWheel.Get() : nullptr);
    VisualRearWheel->SetStaticMesh(Profile ? Profile->RearWheel.Get() : nullptr);
    if (Profile)
    {
        VehicleMesh->SetStaticMesh(Profile->Body.Get());
        VisualFork->SetRelativeLocationAndRotation(Profile->ForkPivot, FRotator::ZeroRotator);
        VisualFrontWheel->SetRelativeLocationAndRotation(
            Profile->FrontWheelPivot - Profile->ForkPivot, FRotator::ZeroRotator);
        VisualRearWheel->SetRelativeLocationAndRotation(Profile->RearWheelPivot, FRotator::ZeroRotator);
    }
    ConfigureCargoRear(Profile);
    VisualSteerAngle = 0.0;
    FrontWheelRoll = 0.0;
    RearWheelRoll = 0.0;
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
    if (CargoTailgateAngle == CargoTailgateTarget)
    {
        SetActorTickEnabled(false);
    }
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

void ARanwarVehicle::UpdateDetailedVisual(double Travel, double DeltaSeconds)
{
    if (!VisualProfile)
    {
        return;
    }
    const double TargetAngle = Steering * VisualSteeringLimit;
    const double Angle = FMath::FInterpConstantTo(VisualSteerAngle, TargetAngle, DeltaSeconds, 120.0);
    if (!FMath::IsNearlyEqual(VisualSteerAngle, Angle))
    {
        VisualSteerAngle = Angle;
        VisualFork->SetRelativeRotation(FQuat(VisualProfile->SteeringAxis, FMath::DegreesToRadians(Angle)));
        if (ARanwarCharacter* Character = Driver.Get())
        {
            if (const USkeletalMesh* Rig = Cast<USkeletalMesh>(SeatedDriver->GetSkinnedAsset()))
            {
                const bool bMetaHuman = IsValid(Character->GetMetaHumanVisual());
                FitSeatedPose(*SeatedDriver, *Rig, VehicleKind, bMetaHuman, VisualProfile.Get(), VisualFork.Get(), Angle);
                if (bMetaHuman)
                {
                    Character->RefreshMetaHumanRiderPose(*SeatedDriver);
                }
            }
        }
    }
    if (!FMath::IsNearlyZero(Travel))
    {
        FrontWheelRoll = FMath::UnwindRadians(FrontWheelRoll + Travel / VisualProfile->FrontWheelRadius);
        RearWheelRoll = FMath::UnwindRadians(RearWheelRoll + Travel / VisualProfile->RearWheelRadius);
        VisualFrontWheel->SetRelativeRotation(FQuat(FVector::RightVector, FrontWheelRoll));
        VisualRearWheel->SetRelativeRotation(FQuat(FVector::RightVector, RearWheelRoll));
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
    return HasChassisClearance(Location, Rotation.Quaternion())
        && SetActorLocationAndRotation(Location, Rotation, false, nullptr, ETeleportType::TeleportPhysics);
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
    if (IsBus())
    {
        const ARanwarBus* Bus = DrivenBus.Get();
        return Bus && Bus->CanTakeDriverSeat(*Character)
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
    if (IsBus())
    {
        Character->SetBase(static_cast<FMovementBaseInterfaceData*>(nullptr));
        Chassis->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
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
    EngineAudio = RanwarAudio::StartVehicleEngine(*this, VehicleKind);
    Headlamps->SetPowered(true);
    if (ARanwarBus* Bus = DrivenBus.Get())
    {
        Bus->SetDrivingVisuals(true);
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
    if (!Character || !Player || FMath::Abs(ForwardSpeed) > (IsBus() ? BusExitSpeed : ExitSpeed)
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
    if (IsBus())
    {
        Chassis->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    SeatedDriver->SetVisibility(false);
    ForwardSpeed = 0.0;
    Throttle = 0.0;
    Steering = 0.0;
    bBrakePressed = false;
    SetActorTickEnabled(false);
    Super::UnPossessed();
}

FText ARanwarVehicle::GetVehicleName() const
{
    return SetupFor(VehicleKind, IsDoubleDecker()).Name;
}

double ARanwarVehicle::GetSpeedKph() const
{
    return FMath::Abs(ForwardSpeed) * 0.036;
}

const ARanwarCharacter* ARanwarVehicle::GetDriver() const
{
    return Driver.Get();
}

UStaticMeshComponent* ARanwarVehicle::GetVehicleMesh() const
{
    return VehicleMesh;
}

FVector ARanwarVehicle::GetVelocity() const
{
    return GetActorForwardVector() * ForwardSpeed + LateralImpactVelocity;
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
    if (!HasDriver())
    {
        UpdateCargoTailgate(DeltaSeconds);
        return;
    }
    const FVector Start = GetActorLocation();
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
    UpdateDetailedVisual(Travel, DeltaSeconds);
    if (ARanwarBus* Bus = DrivenBus.Get())
    {
        Bus->UpdateWheelMotion(Travel, BusSteeringAngle(Steering, ForwardSpeed));
    }
    UpdateVehicleLook(DeltaSeconds);
    RanwarAudio::UpdateVehicleEngine(EngineAudio, static_cast<float>(GetSpeedKph()), static_cast<float>(Throttle));
}

void ARanwarVehicle::UseHorn()
{
    const double Now = GetWorld()->GetTimeSeconds();
    if (HasDriver() && Now - LastHornAt >= 0.5)
    {
        RanwarAudio::PlayHorn(*this, VehicleKind);
        LastHornAt = Now;
    }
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
    const bool bBus = IsBus();
    const ARanwarBus* Bus = DrivenBus.Get();
    if (bBus && !Bus)
    {
        ForwardSpeed = 0.0;
        return;
    }
    const FVehicleSetup& Spec = SetupFor(VehicleKind, Bus && Bus->IsDoubleDecker());
    const FRanwarCoachAxles Axles = bBus ? Bus->GetAxles() : FRanwarCoachAxles{};
    const bool bThrottle = FMath::Abs(Throttle) > 0.06 && Condition > 0.0f;
    const bool bSameDirection = ForwardSpeed * Throttle >= 0.0;
    const double DriveCondition = 0.55 + static_cast<double>(Condition) * 0.0045;
    const double Target = bBrakePressed || !bThrottle || !bSameDirection
        ? 0.0 : Throttle * (Throttle > 0.0 ? Spec.MaxSpeed : Spec.ReverseSpeed) * DriveCondition;
    const double Rate = bBrakePressed || (bThrottle && !bSameDirection)
        ? (bBus ? 510.0 : 1700.0) : (!bThrottle ? (bBus ? 155.0 : 300.0) : Spec.Acceleration);
    ForwardSpeed = FMath::FInterpConstantTo(ForwardSpeed, Target, Step, Rate);
    LateralImpactVelocity = FMath::VInterpConstantTo(LateralImpactVelocity, FVector::ZeroVector, Step, 720.0);
    ImpactTurnRate = FMath::FInterpConstantTo(ImpactTurnRate, 0.0, Step, 140.0);
    if (FMath::IsNearlyZero(ForwardSpeed, 1.0) && LateralImpactVelocity.IsNearlyZero(1.0)
        && FMath::IsNearlyZero(ImpactTurnRate, 1.0))
    {
        return;
    }
    const FVector Start = GetActorLocation();
    const double StartYaw = GetActorRotation().Yaw;
    const double Speed = FMath::Abs(ForwardSpeed);
    const double SteeringGain = FMath::Min(Speed / 225.0, 1.0)
        * FMath::GetMappedRangeValueClamped(FVector2D(350.0, Spec.MaxSpeed), FVector2D(1.0, 0.42), Speed);
    const double Travel = ForwardSpeed * Step;
    const double Yaw = bBus ? FMath::RadiansToDegrees(Travel
        * FMath::Tan(FMath::DegreesToRadians(BusSteeringAngle(Steering, ForwardSpeed))) / (Axles.Front - Axles.Rear))
        : Steering * Spec.TurnRate * SteeringGain * FMath::Sign(ForwardSpeed) * Step;
    const double TotalYaw = Yaw + ImpactTurnRate * Step;
    FRotator Rotation(0.0, StartYaw + TotalYaw, 0.0);
    if (!FMath::IsNearlyZero(TotalYaw) && !HasChassisClearance(Start, Rotation.Quaternion()))
    {
        Rotation.Yaw = StartYaw;
    }
    const FVector Direction = Rotation.Vector();
    FVector TargetLocation = Start + Direction * Travel + LateralImpactVelocity * Step;
    if (bBus)
    {
        // Keep the rear tyres on the driven arc and let the nose swing around them.
        const FVector StartDirection = FRotator(0.0, StartYaw, 0.0).Vector();
        const FVector MidDirection = FRotator(0.0, (StartYaw + Rotation.Yaw) * 0.5, 0.0).Vector();
        TargetLocation = Start + (StartDirection - Direction) * Axles.Rear + MidDirection * Travel;
    }
    const FVector RoadPlane = TargetLocation - FVector(0.0, 0.0, RideHeight());
    double GroundZ = 0.0;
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
        const FVector Axle = Direction * (Spec.ChassisExtent.X * 0.62);
        double FrontZ = 0.0;
        double RearZ = 0.0;
        if (!SampleGround(RoadPlane + Axle, StepHeight + 3.0, 82.0, FrontZ)
            || !SampleGround(RoadPlane - Axle, StepHeight + 3.0, 82.0, RearZ))
        {
            ForwardSpeed = 0.0;
            return;
        }
        GroundZ = (FrontZ + RearZ) * 0.5;
    }
    TargetLocation.Z = FMath::FInterpConstantTo(Start.Z, GroundZ + RideHeight(), Step, bBus ? 130.0 : 320.0);
    FHitResult Hit;
    SetActorLocationAndRotation(TargetLocation, Rotation, true, &Hit);
    if (Hit.bBlockingHit)
    {
        const FVector Incoming = (TargetLocation - Start) / FMath::Max(Step, UE_SMALL_NUMBER);
        ResolveChassisHit(Hit, FVector(Incoming.X, Incoming.Y, 0.0), Direction, bBus, Spec.ChassisExtent.Y);
    }
}

void ARanwarVehicle::ResolveChassisHit(const FHitResult& Hit, const FVector& Incoming, const FVector& Direction,
    bool bBus, double HalfWidth)
{
    AActor* Other = Hit.GetActor();
    const bool bVehicle = Other && (Other->IsA<ARanwarVehicle>() || Other->IsA<ARanwarTrafficCar>());
    ARanwarCharacter* Pedestrian = Cast<ARanwarCharacter>(Other);
    const double MassShare = bVehicle ? (bBus ? 0.22 : 0.57) : Pedestrian ? 0.22 : (bBus ? 0.66 : 1.0);
    const auto Result = ResolveRanwarVehicleImpact(Incoming, Other ? Other->GetVelocity() : FVector::ZeroVector,
        Hit.ImpactNormal, Hit.ImpactPoint - GetActorLocation(), HalfWidth, MassShare);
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

    const double Now = GetWorld()->GetTimeSeconds();
    if (Result.ConditionLoss > 0.01f && (LastImpactActor.Get() != Other || Now - LastImpactAt >= 0.50))
    {
        LastImpactAt = Now;
        LastImpactActor = Other;
        Condition = FMath::Max(0.0f, Condition - Result.ConditionLoss);
        if (Pedestrian && Pedestrian != Driver.Get())
        {
            UGameplayStatics::ApplyDamage(Pedestrian, FMath::Clamp(Result.ClosingSpeed * 0.018, 0.0, 40.0),
                GetController(), this, nullptr);
        }
        else if (VehicleKind == ERanwarVehicleKind::Hatchback && Result.DentDepth > 1.0f)
        {
            ApplyBodyDent(Hit, Result.DentDepth);
        }
    }
}

void ARanwarVehicle::ApplyBodyDent(const FHitResult& Hit, float Depth)
{
    UStaticMesh* Body = VehicleMesh->GetStaticMesh();
    if (!Body || !Body->bAllowCPUAccess || !Body->GetRenderData() || Body->GetNumLODs() < 1)
    {
        return;
    }
    const FTransform Frame = VehicleMesh->GetComponentTransform();
    FVector Point = Frame.InverseTransformPosition(Hit.ImpactPoint);
    const FBox Bounds = Body->GetBoundingBox();
    Point.Z = FMath::Clamp(Point.Z, Bounds.Min.Z + 34.0, Bounds.Max.Z - 48.0);
    const FVector Inward = Frame.InverseTransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal2D();
    if (Inward.IsNearlyZero())
    {
        return;
    }
    FRanwarPanelDent* Match = PanelDents.FindByPredicate([&](const FRanwarPanelDent& Dent)
        { return FVector::DistSquared(Dent.Position, Point) < 1600.0 && FVector::DotProduct(Dent.Inward, Inward) > 0.65; });
    if (Match)
    {
        Match->Depth = FMath::Min(28.0, Match->Depth + Depth * 0.70);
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
        DamagedBody = NewObject<UProceduralMeshComponent>(this, TEXT("DeformedTaxiBody"));
        DamagedBody->SetupAttachment(VehicleMesh);
        DamagedBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        DamagedBody->SetGenerateOverlapEvents(false);
        DamagedBody->RegisterComponent();
    }

    const int32 LOD = FMath::Min(1, Body->GetNumLODs() - 1);
    const auto& Sections = Body->GetRenderData()->LODResources[LOD].Sections;
    for (int32 Index = 0; Index < Sections.Num(); ++Index)
    {
        TArray<FVector> Positions;
        TArray<int32> Triangles;
        TArray<FVector> Normals;
        TArray<FVector2D> UVs;
        TArray<FProcMeshTangent> Tangents;
        UKismetProceduralMeshLibrary::GetSectionFromStaticMesh(Body, LOD, Index, Positions, Triangles, Normals, UVs, Tangents);
        for (FVector& Vertex : Positions)
        {
            const double LowerBody = FMath::SmoothStep(Bounds.Min.Z + 13.0, Bounds.Min.Z + 34.0, Vertex.Z);
            const double UpperBody = 1.0 - FMath::SmoothStep(Bounds.Max.Z - 49.0, Bounds.Max.Z - 20.0, Vertex.Z);
            Vertex = FMath::Lerp(Vertex, DentRanwarVehiclePanel(Vertex, MakeArrayView(PanelDents)), LowerBody * UpperBody);
        }
        DamagedBody->CreateMeshSection(Index, Positions, Triangles, Normals, UVs, {}, Tangents, false);
        DamagedBody->SetMaterial(Index, VehicleMesh->GetMaterial(Sections[Index].MaterialIndex));
    }
    VehicleMesh->SetVisibility(false, false);
}

void ARanwarVehicle::SetThrottle(float Value)
{
    Throttle = FMath::Clamp(Value, -1.0f, 1.0f);
}

void ARanwarVehicle::SetSteering(float Value)
{
    Steering = FMath::Clamp(Value, -1.0f, 1.0f);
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
    const double SpeedRatio = FMath::Abs(ForwardSpeed) / Spec.MaxSpeed;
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
    FVector DriverHip = VisualProfile ? VisualProfile->DriverHip : Spec.DriverHip;
    if (VisualProfile && VehicleKind == ERanwarVehicleKind::Motorcycle)
    {
        // Sit on the front half of the detailed saddle so the outer grip stays within reach at full steering lock.
        DriverHip.X += 5.0;
    }
    SeatedDriver->SetRelativeLocation(DriverHip - Orientation.RotateVector(Hip * Spec.DriverScale));

    FitSeatedPose(*SeatedDriver, *Rig, VehicleKind, bMetaHuman, VisualProfile.Get(), VisualFork.Get(), VisualSteerAngle,
        bDoubleDecker);
    SeatedDriver->SetVisibility(!bMetaHuman);
    return !bMetaHuman || Character.AttachMetaHumanRider(*VehicleMesh, *SeatedDriver);
}

void ARanwarVehicle::RestoreDriver(ARanwarCharacter& Character, const FVector* ExitLocation)
{
    ARanwarBus* Bus = DrivenBus.Get();
    if (IsBus())
    {
        Chassis->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (Bus)
        {
            Bus->UpdateWheelMotion(0.0, 0.0);
            Bus->SetDrivingVisuals(false);
        }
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
    if (IsBus())
    {
        const ARanwarBus* Bus = DrivenBus.Get();
        return Bus && Bus->FindDriverExitLocation(Character, ExitLocation);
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

bool ARanwarVehicle::SampleGround(const FVector& Position, double Up, double Down, double& GroundZ) const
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
    return Chassis->GetScaledBoxExtent().Z + ChassisGroundClearance;
}

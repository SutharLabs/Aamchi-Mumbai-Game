struct FBulletTourShot
{
    FString Id;
    FString Target;
    int32 Road = INDEX_NONE;
    int32 Frames = 180;
    double Fraction = 0.4;
    double Lead = 1800.0;
    double Speed = 19.0;
    double LaneShift = 0.0;
    double Side = 145.0;
    double Back = 620.0;
    double Height = 267.0;
    double Fov = 68.0;
    FVector2D Anchor = FVector2D::ZeroVector;
    bool bHasAnchor = false;
};

bool LoadBulletTourPlan(FAutomationTestBase& Test, const FJsonObject& Plan, TArray<FBulletTourShot>& Shots)
{
    const TArray<TSharedPtr<FJsonValue>>* Entries = nullptr;
    if (!Plan.TryGetArrayField(TEXT("shots"), Entries) || Entries->IsEmpty())
    {
        Test.AddError(TEXT("BulletTour needs a nonempty shots array."));
        return false;
    }
    TSet<FString> Seen;
    for (const auto& Entry : *Entries)
    {
        const TSharedPtr<FJsonObject> Json = Entry->AsObject();
        FBulletTourShot Shot;
        FString RoadName;
        double Frames = Shot.Frames;
        if (!Json || !Json->TryGetStringField(TEXT("id"), Shot.Id) || Shot.Id.IsEmpty() || Seen.Contains(Shot.Id)
            || !Json->TryGetStringField(TEXT("road"), RoadName))
        {
            Test.AddError(TEXT("Each BulletTour shot needs a unique id and a registered road."));
            return false;
        }
        for (int32 Index = 0; Index < DistrictCoreSurvey; ++Index)
        {
            if (RoadName.Equals(SurveyRoadNames[Index], ESearchCase::IgnoreCase))
            {
                Shot.Road = Index;
                break;
            }
        }
        if (Shot.Road == INDEX_NONE)
        {
            Test.AddError(FString::Printf(TEXT("Unknown BulletTour road: %s."), *RoadName));
            return false;
        }
        Json->TryGetStringField(TEXT("target"), Shot.Target);
        Json->TryGetNumberField(TEXT("frames"), Frames);
        Shot.Frames = FMath::Clamp(FMath::RoundToInt(Frames), 60, 420);
        Json->TryGetNumberField(TEXT("fraction"), Shot.Fraction);
        Json->TryGetNumberField(TEXT("lead_cm"), Shot.Lead);
        Json->TryGetNumberField(TEXT("speed_kph"), Shot.Speed);
        Json->TryGetNumberField(TEXT("lane_shift_cm"), Shot.LaneShift);
        Json->TryGetNumberField(TEXT("camera_side_cm"), Shot.Side);
        Json->TryGetNumberField(TEXT("camera_back_cm"), Shot.Back);
        Json->TryGetNumberField(TEXT("camera_height_cm"), Shot.Height);
        Json->TryGetNumberField(TEXT("fov"), Shot.Fov);
        Shot.bHasAnchor = Json->TryGetNumberField(TEXT("x"), Shot.Anchor.X)
            && Json->TryGetNumberField(TEXT("y"), Shot.Anchor.Y);
        Seen.Add(Shot.Id);
        Shots.Add(MoveTemp(Shot));
    }
    return true;
}

class FRecordBulletTour final : public IAutomationLatentCommand
{
public:
    FRecordBulletTour(FAutomationTestBase& InTest, TArray<FBulletTourShot>&& InShots)
        : Test(InTest), Shots(MoveTemp(InShots)) {}

    bool Update() override
    {
        UWorld* World = GetRanwarGameWorld();
        APlayerController* Player = World ? World->GetFirstPlayerController() : nullptr;
        if (FPlatformTime::Seconds() >= Deadline)
        {
            GIsDumpingMovie = 0;
            Test.AddError(TEXT("The Bullet tour exceeded its time limit."));
            return true;
        }
        if (!Player || !Player->IsLocalController())
        {
            return false;
        }
        if (!Bike.IsValid() && !Mount(*World, *Player))
        {
            return false;
        }
        if (Player->GetPawn() != Bike.Get() || !Bike->HasDriver())
        {
            GIsDumpingMovie = 0;
            Test.AddError(TEXT("The local player lost possession of the Bullet."));
            return true;
        }
        if (ShotIndex == Shots.Num())
        {
            DriveInput(*Player, 0.0f, 0.0f);
            return true;
        }
        const FBulletTourShot& Shot = Shots[ShotIndex];
        if (!bPlaced)
        {
            if (Bike->GetSpeedKph() > 0.7)
            {
                DriveInput(*Player, 0.0f, 0.0f);
                Brake(*Player, true);
                return false;
            }
            if (!Prepare(*World, Shot))
            {
                Test.AddError(FString::Printf(TEXT("TOUR %s could not start on %s."), *Shot.Id, SurveyRoadNames[Shot.Road]));
                ++ShotIndex;
                return false;
            }
            Brake(*Player, false);
        }

        const double Now = World->GetTimeSeconds();
        const FVector Position = Bike->GetActorLocation();
        const double Speed = Bike->GetSpeedKph();
        const double Travel = FVector::Dist2D(PreviousPosition, Position);
        PreviousPosition = Position;
        Distance += Travel;
        PeakSpeed = FMath::Max(PeakSpeed, Speed);
        Progress = FMath::Max(Progress, ClosestAlong(Position));
        ApplyCamera(*World, *Player, Shot, Position);
        const double Error = FMath::FindDeltaAngleDegrees(Bike->GetActorRotation().Yaw,
            (PointAt(Progress + FMath::Clamp(Speed * 13.0, 230.0, 420.0), Shot.LaneShift) - Position).Rotation().Yaw);
        const double TargetSpeed = FMath::Min(Shot.Speed, FMath::GetMappedRangeValueClamped(
            FVector2D(10.0, 55.0), FVector2D(Shot.Speed, 7.0), FMath::Abs(Error)));
        const float Throttle = static_cast<float>(FMath::Clamp(0.10 + (TargetSpeed - Speed) * 0.067, 0.0, 0.62));
        DriveInput(*Player, Throttle, static_cast<float>(FMath::Clamp(Error / 32.0, -1.0, 1.0)));

        if (FirstFrame == INDEX_NONE && Speed >= 7.0 && Distance >= 165.0 && Now - Started >= 0.70)
        {
            FirstFrame = FramesWritten;
            CaptureStartDistance = Distance;
            GIsDumpingMovie = bProbe ? 0 : -1;
            UE_LOG(LogTemp, Display, TEXT("TOUR OPEN|%s|%s|first=%d|speed=%.2f|%s"),
                *Shot.Id, SurveyRoadNames[Shot.Road], FirstFrame, Speed, *Position.ToCompactString());
        }
        else if (FirstFrame != INDEX_NONE)
        {
            ++FramesWritten;
        }
        const int32 Count = FirstFrame != INDEX_NONE ? FramesWritten - FirstFrame : 0;
        if (Speed > 2.0 || Travel > 2.0)
        {
            LastMotion = Now;
        }
        const bool bComplete = Count >= Shot.Frames;
        if (bComplete || Now - LastMotion > 1.65 || Progress > Lengths.Last() - 170.0 || Now - Started > 24.0)
        {
            GIsDumpingMovie = 0;
            const double CapturedMetres = (Distance - CaptureStartDistance) / 100.0;
            UE_LOG(LogTemp, Display, TEXT("TOUR CLOSE|%s|first=%d|count=%d|metres=%.2f|peak=%.2f|target=%s|%s"),
                *Shot.Id, FirstFrame, Count, CapturedMetres, PeakSpeed, *TargetName, *Position.ToCompactString());
            Test.TestTrue(FString::Printf(TEXT("Bullet travelled through %s during the take"), *Shot.Id),
                Count >= FMath::Min(Shot.Frames, 72) && CapturedMetres >= 4.0);
            if (!Shot.Target.IsEmpty())
            {
                Test.TestTrue(FString::Printf(TEXT("The shot passed the live %s"), *Shot.Target), bSawTarget);
            }
            ++ShotIndex;
            bPlaced = false;
            DriveInput(*Player, 0.0f, 0.0f);
            Brake(*Player, true);
        }
        return false;
    }

private:
    bool Mount(UWorld& World, APlayerController& Player)
    {
        ARanwarCharacter* Walker = Cast<ARanwarCharacter>(Player.GetPawn());
        if (!Walker || Walker->GetCharacterMovement()->IsFalling())
        {
            return false;
        }
        for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
        {
            ARanwarVehicle* Candidate = *It;
            if (Candidate->GetVehicleName().ToString() != TEXT("Royal Enfield Bullet 350") || Candidate->HasDriver())
            {
                continue;
            }
            const FVector Across = Candidate->GetActorRightVector() * 132.0;
            const FVector Center = Candidate->GetActorLocation();
            for (const double Side : {1.0, -1.0})
            {
                if (PlaceWalkerOnClearGround(World, *Walker, Center + Across * Side) && Candidate->TryEnter(Walker))
                {
                    Bike = Candidate;
                    Camera = World.SpawnActor<ACameraActor>(Center, FRotator::ZeroRotator);
                    UE_LOG(LogTemp, Display, TEXT("TOUR MOUNT|%s|%s"), *Candidate->GetVehicleName().ToString(),
                        *Center.ToCompactString());
                    return Camera.IsValid();
                }
            }
        }
        return false;
    }

    bool Prepare(UWorld& World, const FBulletTourShot& Shot)
    {
        FWalkaroundLeg Road;
        if (!BuildStreetSurvey(Test, World, true, Shot.Road, Road) || Road.Points.Num() < 2)
        {
            return false;
        }
        Points.Reset();
        Lengths.Reset();
        for (const FWalkaroundPoint& Point : Road.Points)
        {
            const double Segment = Points.IsEmpty() ? 0.0 : FVector::Dist2D(Points.Last(), Point.Position);
            if (Points.IsEmpty() || Segment > 1.0)
            {
                Points.Add(Point.Position);
                Lengths.Add(Lengths.IsEmpty() ? 0.0 : Lengths.Last() + Segment);
            }
        }
        if (Points.Num() < 2 || Lengths.Last() < 1200.0)
        {
            return false;
        }
        const double Center = Shot.bHasAnchor ? ClosestAlong(FVector(Shot.Anchor.X, Shot.Anchor.Y, 0.0))
            : Lengths.Last() * FMath::Clamp(Shot.Fraction, 0.0, 1.0);
        const double Preferred = FMath::Clamp(Center - Shot.Lead, 100.0, Lengths.Last() - 1100.0);
        for (const double Adjustment : {0.0, -300.0, 250.0, -650.0, 520.0})
        {
            const double Start = FMath::Clamp(Preferred + Adjustment, 25.0, Lengths.Last() - 900.0);
            const FVector Location = PointAt(Start, Shot.LaneShift);
            const FVector Ahead = PointAt(Start + 170.0, Shot.LaneShift);
            if (Bike->PlaceOnGround(Location, (Ahead - Location).Rotation()))
            {
                Progress = Start;
                Started = LastMotion = World.GetTimeSeconds();
                PreviousPosition = Bike->GetActorLocation();
                Distance = CaptureStartDistance = PeakSpeed = 0.0;
                FirstFrame = INDEX_NONE;
                Target.Reset();
                TargetName.Reset();
                bSawTarget = false;
                bPlaced = true;
                bCameraInitial = true;
                Camera->GetCameraComponent()->SetFieldOfView(static_cast<float>(Shot.Fov));
                Camera->GetCameraComponent()->bConstrainAspectRatio = false;
                Camera->GetCameraComponent()->bOverrideAspectRatioAxisConstraint = true;
                Camera->GetCameraComponent()->AspectRatioAxisConstraint = AspectRatio_MaintainXFOV;
                return true;
            }
        }
        return false;
    }

    double ClosestAlong(const FVector& Position) const
    {
        double Best = TNumericLimits<double>::Max();
        double Along = 0.0;
        for (int32 Index = 1; Index < Points.Num(); ++Index)
        {
            const FVector& A = Points[Index - 1];
            const FVector& B = Points[Index];
            const double Length = Lengths[Index] - Lengths[Index - 1];
            const double Local = FMath::Clamp(FVector::DotProduct(Position - A, (B - A).GetSafeNormal2D()), 0.0, Length);
            const double Error = FVector::DistSquared2D(Position, FMath::Lerp(A, B, Local / Length));
            if (Error < Best)
            {
                Best = Error;
                Along = Lengths[Index - 1] + Local;
            }
        }
        return Along;
    }

    FVector PointAt(double DistanceAlong, double Shift) const
    {
        DistanceAlong = FMath::Clamp(DistanceAlong, 0.0, Lengths.Last());
        for (int32 Index = 1; Index < Points.Num(); ++Index)
        {
            if (DistanceAlong <= Lengths[Index])
            {
                const FVector& A = Points[Index - 1];
                const FVector& B = Points[Index];
                const FVector Right = FVector::CrossProduct(FVector::UpVector, (B - A).GetSafeNormal2D());
                return FMath::Lerp(A, B, (DistanceAlong - Lengths[Index - 1]) / (Lengths[Index] - Lengths[Index - 1]))
                    + Right * Shift;
            }
        }
        return Points.Last();
    }

    void ApplyCamera(UWorld& World, APlayerController& Player, const FBulletTourShot& Shot, const FVector& Position)
    {
        const FVector Forward = (PointAt(Progress + 210.0, 0.0) - PointAt(Progress - 130.0, 0.0)).GetSafeNormal2D();
        const FVector Right = FVector::CrossProduct(FVector::UpVector, Forward);
        FVector Focus = Position + Forward * 155.0 + FVector(0.0, 0.0, 45.0);
        if (!Shot.Target.IsEmpty() && !Target.IsValid())
        {
            double Nearest = FMath::Square(1680.0);
            for (TActorIterator<ARanwarVehicle> It(&World); It; ++It)
            {
                const double Separation = FVector::DistSquared2D(Position, It->GetActorLocation());
                const FString Name = It->GetVehicleName().ToString();
                if (Separation < Nearest && Name.Contains(Shot.Target, ESearchCase::IgnoreCase))
                {
                    Target = *It;
                    TargetName = Name;
                    Nearest = Separation;
                }
            }
        }
        if (Target.IsValid())
        {
            const FVector Spot = Target->GetActorLocation();
            const double Separation = FVector::Dist2D(Spot, Position);
            const double Ahead = FVector::DotProduct(Spot - Position, Forward);
            const double Weight = 0.52 * FMath::GetMappedRangeValueClamped(
                FVector2D(1350.0, 550.0), FVector2D(0.0, 1.0), Separation);
            Focus = FMath::Lerp(Focus, Spot + FVector(0.0, 0.0, 44.0), Weight);
            if (!bSawTarget && Separation < 850.0 && FMath::Abs(Ahead) < 470.0 && FirstFrame != INDEX_NONE)
            {
                bSawTarget = true;
                UE_LOG(LogTemp, Display, TEXT("TOUR TARGET|%s|%s|frame=%d|%s"),
                    *Shot.Id, *TargetName, FramesWritten, *Spot.ToCompactString());
            }
        }
        const FVector Behind = Position - Forward * Shot.Back;
        FVector Eye = Behind + Right * Shot.Side + FVector(0.0, 0.0, Shot.Height);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RanwarBulletTourCamera), false, Bike.Get());
        if (Target.IsValid())
        {
            Query.AddIgnoredActor(Target.Get());
        }
        FHitResult Hit;
        const FVector CameraTraceOrigin = Position + FVector(0.0, 0.0, 98.0);
        if (World.LineTraceSingleByChannel(Hit, CameraTraceOrigin, Eye, ECC_Visibility, Query))
        {
            // A centerline chase view keeps the subject large enough when roadside props block the offset angle.
            Eye = Behind + FVector(0.0, 0.0, Shot.Height + 75.0);
            if (World.LineTraceSingleByChannel(Hit, CameraTraceOrigin, Eye, ECC_Visibility, Query))
            {
                Eye = Hit.ImpactPoint + (CameraTraceOrigin - Eye).GetSafeNormal() * 19.0;
            }
        }
        const FVector CurrentEye = bCameraInitial ? Eye : FMath::VInterpTo(Camera->GetActorLocation(), Eye, World.GetDeltaSeconds(), 9.5);
        const FRotator Heading = (Focus - CurrentEye).Rotation();
        const FRotator CurrentHeading = bCameraInitial ? Heading
            : FMath::RInterpTo(Camera->GetActorRotation(), Heading, World.GetDeltaSeconds(), 8.0);
        Camera->SetActorLocationAndRotation(CurrentEye, CurrentHeading);
        if (bCameraInitial)
        {
            bCameraInitial = false;
            Player.SetViewTarget(Camera.Get());
        }
    }

    void Brake(APlayerController& Player, bool bPressed)
    {
        if (bBraking != bPressed)
        {
            Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0),
                EKeys::SpaceBar, bPressed ? IE_Pressed : IE_Released, 0));
            bBraking = bPressed;
        }
    }

    FAutomationTestBase& Test;
    const TArray<FBulletTourShot> Shots;
    const bool bProbe = FParse::Param(FCommandLine::Get(), TEXT("RanwarTourProbe"));
    const double Deadline = FPlatformTime::Seconds() + 2400.0;
    TWeakObjectPtr<ARanwarVehicle> Bike;
    TWeakObjectPtr<ARanwarVehicle> Target;
    TWeakObjectPtr<ACameraActor> Camera;
    FString TargetName;
    TArray<FVector> Points;
    TArray<double> Lengths;
    FVector PreviousPosition = FVector::ZeroVector;
    int32 ShotIndex = 0;
    int32 FirstFrame = INDEX_NONE;
    int32 FramesWritten = 0;
    double Started = 0.0;
    double LastMotion = 0.0;
    double Distance = 0.0;
    double CaptureStartDistance = 0.0;
    double PeakSpeed = 0.0;
    double Progress = 0.0;
    bool bBraking = false;
    bool bPlaced = false;
    bool bCameraInitial = false;
    bool bSawTarget = false;
};

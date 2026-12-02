#include "CoreMinimal.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/PlatformTime.h"
#include "Misc/AutomationTest.h"
#include "MumbaiMapData.h"
#include "RanwarMap.h"
#include "RanwarTraffic.h"
#include "UObject/Package.h"

namespace
{
    class FCheckRanwarMapProjection final : public IAutomationLatentCommand
    {
    public:
        explicit FCheckRanwarMapProjection(FAutomationTestBase& InTest)
            : Test(InTest), Deadline(FPlatformTime::Seconds() + 10.0)
        {
        }

        bool Update() override
        {
            if (GEngine)
            {
                for (const FWorldContext& Context : GEngine->GetWorldContexts())
                {
                    UWorld* World = Context.World();
                    if (Context.WorldType == EWorldType::Game && World && World->HasBegunPlay()
                        && World->GetOutermost()->GetFName() == FName(TEXT("/Game/Ranwar/RanwarV1")))
                    {
                        const TActorIterator<ARanwarTraffic> Traffic(World);
                        if (Test.TestTrue(TEXT("Ranwar v1 has registered map roads"), static_cast<bool>(Traffic)))
                        {
                            Verify(**Traffic);
                        }
                        return true;
                    }
                }
            }
            if (FPlatformTime::Seconds() < Deadline)
            {
                return false;
            }
            Test.AddError(TEXT("The Ranwar v1 game map did not load."));
            return true;
        }

    private:
        void Verify(const ARanwarTraffic& Traffic)
        {
            const FBox2D Bounds = RanwarMap::GetPlayableBounds(Traffic);
            const FBox2D OriginalBounds = MumbaiMapData::RanwarBoundsCm;
            const TArray<FVector>& VaidyaBoundary = Traffic.GetVaidyaBoundary();
            const bool bVaidya = !VaidyaBoundary.IsEmpty();
            if (bVaidya)
            {
                FBox2D Expected(ForceInit);
                for (const FVector& Point : VaidyaBoundary)
                {
                    Expected += FVector2D(Point);
                }
                Test.TestTrue(TEXT("The full map bounds come from the extended Vaidya and Ranwar outline"),
                    VaidyaBoundary.Num() >= 3 && Bounds.bIsValid
                    && Bounds.Min.Equals(Expected.Min, 1.0) && Bounds.Max.Equals(Expected.Max, 1.0)
                    && Bounds.Max.Y > OriginalBounds.Max.Y + 1000.0);
            }
            else
            {
                Test.TestTrue(TEXT("The full Ranwar map covers the original 588.35 by 861.58 metre playable envelope"),
                    Bounds.bIsValid && Bounds.GetSize().Equals(FVector2D(86158.0, 58835.0), 1.0));
            }
            const auto RoadSegments = [](const FRanwarTrafficRoad& Road) { return FMath::Max(0, Road.Points.Num() - 1); };
            int32 ExpectedRoadStrokes = RoadSegments(Traffic.GetHillRoadEastbound()) + RoadSegments(Traffic.GetHillRoadWestExit());
            for (const FRanwarTrafficRoad& Road : Traffic.GetRoads())
            {
                ExpectedRoadStrokes += RoadSegments(Road);
            }
            for (const FRanwarTrafficRoad& Road : Traffic.GetVaidyaRoads())
            {
                ExpectedRoadStrokes += RoadSegments(Road);
            }
            const FVector2D Origin(19.0, 34.0);
            const FVector2D Size(202.0, 142.0);
            const FBox2D Viewport(Origin, Origin + Size);
            const FVector From(Bounds.Min.X + 1000.0, Bounds.Max.Y - 1000.0, 0.0);
            const auto ReadMarker = [&](const FVector& Where)
            {
                int32 Count = 0;
                int32 RoadStrokes = 0;
                int32 BoundaryStrokes = 0;
                bool bFits = true;
                FVector2D Nose = FVector2D::ZeroVector;
                FVector2D Left = FVector2D::ZeroVector;
                FVector2D Right = FVector2D::ZeroVector;
                RanwarMap::Draw(Traffic, Origin, Size, Where, FVector::ForwardVector, {},
                    [&](const FVector2D& A, const FVector2D& B, const FLinearColor& Color, float)
                    {
                        ++Count;
                        RoadStrokes += Color.Equals(FLinearColor(0.52f, 0.63f, 0.72f));
                        BoundaryStrokes += Color.Equals(FLinearColor(0.28f, 0.40f, 0.50f));
                        bFits &= Viewport.IsInside(A) && Viewport.IsInside(B);
                        Nose = Left;
                        Left = Right;
                        Right = A;
                    }, true);
                Test.TestTrue(TEXT("The boundary, roads, footway and player fit in the full map"), bFits && Count > 15);
                if (bVaidya)
                {
                    Test.TestEqual(TEXT("The full map draws the connected Vaidya roads and existing registered roads"),
                        RoadStrokes, ExpectedRoadStrokes);
                    Test.TestEqual(TEXT("The full map draws the merged playable outline"), BoundaryStrokes, VaidyaBoundary.Num());
                }
                return (Nose + Left + Right) / 3.0;
            };
            const FVector2D EdgeMarker = ReadMarker(From);
            const FVector2D CentreMarker = ReadMarker(FVector(Bounds.GetCenter().X, Bounds.GetCenter().Y, 0.0));
            Test.TestTrue(TEXT("The player marker tracks movement away from the central gameplay roads"),
                FVector2D::DistSquared(EdgeMarker, CentreMarker) > FMath::Square(40.0));

            const FVector2D MinimapCenter(108.0, 108.0);
            constexpr double MinimapRadius = 92.0;
            const FVector Church(MumbaiMapData::RanwarLandmarks[0].Position, 0.0);
            const FVector FarAway(Bounds.Max.X + 25000.0, Bounds.Max.Y + 25000.0, 0.0);
            const auto ReadMinimap = [&](const FVector& Where, const TOptional<FVector>& ActiveObjective,
                                         bool bExpectNearbyFeatures, int32 ExpectedMissionStrokes, const FString* ExpectedRoadName = nullptr)
            {
                TArray<FVector2D> LineStarts;
                TSet<FString> Names;
                int32 MissionStrokes = 0;
                bool bInside = true;
                const auto Measure = [ExpectedRoadName](const TCHAR* Text)
                {
                    return FVector2D(FCString::Strlen(Text) * (ExpectedRoadName ? 4.0 : 6.0), 12.0);
                };
                RanwarMap::DrawMinimap(Traffic, MinimapCenter, MinimapRadius, Where, FVector::ForwardVector, ActiveObjective,
                    [&](const FVector2D& From, const FVector2D& To, const FLinearColor& Color, float)
                    {
                        LineStarts.Add(From);
                        bInside &= FVector2D::DistSquared(From, MinimapCenter) < FMath::Square(MinimapRadius)
                            && FVector2D::DistSquared(To, MinimapCenter) < FMath::Square(MinimapRadius);
                        MissionStrokes += Color.R == 1.0f && Color.G == 0.45f ? 1 : 0;
                    }, Measure, [&](const TCHAR* Text, const FVector2D& Position, bool)
                    {
                        const FVector2D Size = Measure(Text);
                        bInside &= !Names.Contains(Text)
                            && FVector2D::DistSquared(Position, MinimapCenter) < FMath::Square(MinimapRadius)
                            && FVector2D::DistSquared(Position + Size, MinimapCenter) < FMath::Square(MinimapRadius);
                        Names.Add(Text);
                    });
                Test.TestTrue(TEXT("The minimap clips strokes and unique labels to its circle"), bInside);
                Test.TestTrue(TEXT("Only nearby streets and place names appear"),
                    bExpectNearbyFeatures ? LineStarts.Num() > 3 && Names.Num() > 0 && Names.Num() <= 4
                                          : LineStarts.Num() == 3 && Names.IsEmpty());
                if (ExpectedRoadName)
                {
                    Test.TestTrue(TEXT("The minimap labels Vaidya Marg from the extended roads"), Names.Contains(*ExpectedRoadName));
                }
                Test.TestEqual(TEXT("Only active missions draw a destination or edge direction"), MissionStrokes, ExpectedMissionStrokes);
                if (LineStarts.Num() >= 3)
                {
                    const FVector2D Nose = LineStarts[LineStarts.Num() - 3];
                    const FVector2D Back = (LineStarts[LineStarts.Num() - 2] + LineStarts.Last()) * 0.5;
                    Test.TestTrue(TEXT("The minimap marker stays over the player at the centre"),
                        FMath::Lerp(Nose, Back, 1.0 / 1.65).Equals(MinimapCenter, 0.01));
                }
            };
            ReadMinimap(Church, {}, true, 0);
            ReadMinimap(Church, TOptional<FVector>(Church + FVector(5000.0, 0.0, 0.0)), true, 4);
            ReadMinimap(Church, TOptional<FVector>(FarAway), true, 2);
            ReadMinimap(FarAway, {}, false, 0);
            if (bVaidya)
            {
                const FString* RoadName = nullptr;
                FVector ExteriorRoadMidpoint = FVector::ZeroVector;
                double LongestSegment = 0.0;
                for (const FRanwarTrafficRoad& Road : Traffic.GetVaidyaRoads())
                {
                    if (!Road.Name.Contains(TEXT("Vaidya")))
                    {
                        continue;
                    }
                    for (int32 Index = 1; Index < Road.Points.Num(); ++Index)
                    {
                        const FVector Midpoint = (Road.Points[Index - 1] + Road.Points[Index]) * 0.5;
                        const double Length = FVector::DistSquared2D(Road.Points[Index - 1], Road.Points[Index]);
                        if (Length > LongestSegment && !OriginalBounds.IsInsideOrOn(FVector2D(Midpoint)))
                        {
                            LongestSegment = Length;
                            RoadName = &Road.Name;
                            ExteriorRoadMidpoint = Midpoint;
                        }
                    }
                }
                if (Test.TestTrue(TEXT("Vaidya Marg has a mapped segment beyond the old playable boundary"), RoadName != nullptr))
                {
                    ReadMinimap(ExteriorRoadMidpoint, {}, true, 0, RoadName);
                }
            }
        }

        FAutomationTestBase& Test;
        const double Deadline;
    };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMumbaiMapDataTest, "AamchiMumbai.Ranwar.MumbaiMapData",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FMumbaiMapDataTest::RunTest(const FString&)
{
    using namespace MumbaiMapData;
    const FBox2D View(FVector2D::ZeroVector, MapSize);
    TestTrue(TEXT("Mumbai has city area triangles and ward outlines"), UE_ARRAY_COUNT(Vertices) > 100
        && UE_ARRAY_COUNT(Indices) % 3 == 0 && UE_ARRAY_COUNT(Borders) % 2 == 0);
    for (uint16 Index : Indices)
    {
        if (Index >= UE_ARRAY_COUNT(Vertices))
        {
            AddError(TEXT("Mumbai map has a triangle referencing an invalid vertex."));
            return false;
        }
    }
    TestTrue(TEXT("The playable area highlight is a closed ring within Mumbai"),
        UE_ARRAY_COUNT(RanwarOutline) == 5 && RanwarOutline[0].Equals(RanwarOutline[4])
        && View.IsInside(RanwarStart) && View.IsInside(RanwarEnd));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRanwarMapProjectionTest, "AamchiMumbai.Ranwar.MapProjection",
    EAutomationTestFlags::ClientContext | EAutomationTestFlags::ProductFilter)

bool FRanwarMapProjectionTest::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FCheckRanwarMapProjection(*this));
    return true;
}

#endif

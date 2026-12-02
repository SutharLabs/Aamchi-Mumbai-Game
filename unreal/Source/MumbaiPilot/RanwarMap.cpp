#include "RanwarMap.h"

#include "Engine/World.h"
#include "MumbaiMapData.h"
#include "RanwarTraffic.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateResourceHandle.h"
#include "Styling/CoreStyle.h"
#include "UObject/Package.h"
#include "Widgets/SLeafWidget.h"

namespace
{
    const FLinearColor RoadEdge(0.15f, 0.24f, 0.33f);
    const FLinearColor RoadCenter(0.52f, 0.63f, 0.72f);
    const FLinearColor Footway(0.38f, 0.77f, 0.67f);
    const FLinearColor PlayerColor(0.98f, 0.78f, 0.43f);
    const FLinearColor ObjectiveColor(1.00f, 0.45f, 0.19f);
    const FLinearColor BoundaryColor(0.28f, 0.40f, 0.50f);
    const FLinearColor MappedStreetColor(0.25f, 0.33f, 0.41f, 0.72f);

    bool IsRanwarV1(const ARanwarTraffic& Traffic)
    {
        const UWorld* World = Traffic.GetWorld();
        return World && World->GetOutermost()->GetFName() == FName(TEXT("/Game/Ranwar/RanwarV1"));
    }

    FVector2D NorthUp(const FVector2D& UnrealPoint)
    {
        // Unreal X is -game Z and Unreal Y is game X in the registered Ranwar exchange.
        return FVector2D(UnrealPoint.X * 0.99347 + UnrealPoint.Y * 0.11401,
            -UnrealPoint.X * 0.11401 + UnrealPoint.Y * 0.99347);
    }

    bool ClipToMinimap(FVector2D& Start, FVector2D& End, double Radius)
    {
        const FVector2D Delta = End - Start;
        const double LengthSquared = Delta.SizeSquared();
        if (LengthSquared < 0.25)
        {
            return false;
        }
        const double Along = FVector2D::DotProduct(Start, Delta);
        const double Offset = Start.SizeSquared() - FMath::Square(Radius);
        const double Discriminant = FMath::Square(Along) - LengthSquared * Offset;
        if (Discriminant <= 0.0)
        {
            return false;
        }
        const double Root = FMath::Sqrt(Discriminant);
        const double Enter = FMath::Max(0.0, (-Along - Root) / LengthSquared);
        const double Exit = FMath::Min(1.0, (-Along + Root) / LengthSquared);
        if (Exit <= Enter)
        {
            return false;
        }
        End = Start + Delta * Exit;
        Start += Delta * Enter;
        return true;
    }

    class SMumbaiCityMap final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SMumbaiCityMap) {}
        SLATE_END_ARGS()

        void Construct(const FArguments&) {}

        FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override
        {
            return FVector2D(530.0, 490.0);
        }

        int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
            FSlateWindowElementList& Elements, int32 LayerId, const FWidgetStyle& Style, bool bParentEnabled) const override
        {
            using namespace MumbaiMapData;
            const FVector2D Size = Geometry.GetLocalSize();
            const FVector2D Insets(32.0, 21.0);
            const FVector2D Available = Size - Insets * 2.0;
            if (Available.X <= 0.0 || Available.Y <= 0.0)
            {
                return LayerId;
            }
            const double Scale = FMath::Min(Available.X / MapSize.X, Available.Y / MapSize.Y);
            const FVector2D TopLeft = (Size - MapSize * Scale) * 0.5;
            const auto Project = [&](const FVector2D& Point) { return TopLeft + Point * Scale; };
            const FSlateRenderTransform& Transform = Geometry.GetAccumulatedRenderTransform();
            const auto Vertex = [&Transform](const FVector2D& Point, FColor Color)
            {
                return FSlateVertex::Make(Transform, FVector2f(Point), FVector2f(0.0f, 0.0f), Color);
            };

            TArray<FSlateVertex> Land;
            Land.Reserve(UE_ARRAY_COUNT(Vertices));
            for (const FVector2D& Point : Vertices)
            {
                Land.Add(Vertex(Project(Point), FColor(77, 84, 94)));
            }
            TArray<SlateIndex> LandIndices;
            LandIndices.Reserve(UE_ARRAY_COUNT(Indices));
            for (uint16 Index : Indices)
            {
                LandIndices.Add(Index);
            }
            const FSlateResourceHandle White;
            FSlateDrawElement::MakeCustomVerts(Elements, LayerId++, White, Land, LandIndices, nullptr, 0, 0);

            TArray<FSlateVertex> Boundaries;
            TArray<SlateIndex> BoundaryIndices;
            const auto Stroke = [&](const FVector2D& From, const FVector2D& To, double Width, FColor Color)
            {
                const FVector2D A = Project(From);
                const FVector2D B = Project(To);
                const FVector2D Direction = (B - A).GetSafeNormal();
                if (Direction.IsNearlyZero())
                {
                    return;
                }
                const FVector2D Offset(-Direction.Y * Width * 0.5, Direction.X * Width * 0.5);
                const SlateIndex Index = static_cast<SlateIndex>(Boundaries.Num());
                Boundaries.Add(Vertex(A - Offset, Color));
                Boundaries.Add(Vertex(A + Offset, Color));
                Boundaries.Add(Vertex(B + Offset, Color));
                Boundaries.Add(Vertex(B - Offset, Color));
                BoundaryIndices.Add(Index);
                BoundaryIndices.Add(Index + 1);
                BoundaryIndices.Add(Index + 2);
                BoundaryIndices.Add(Index);
                BoundaryIndices.Add(Index + 2);
                BoundaryIndices.Add(Index + 3);
            };
            static_assert(UE_ARRAY_COUNT(Borders) / 2 * 4 + UE_ARRAY_COUNT(RanwarOutline) * 4 < 65535);
            for (int32 Index = 0; Index + 1 < UE_ARRAY_COUNT(Borders); Index += 2)
            {
                Stroke(Borders[Index], Borders[Index + 1], 1.0, FColor(128, 138, 150));
            }
            FSlateDrawElement::MakeCustomVerts(Elements, LayerId++, White, Boundaries, BoundaryIndices, nullptr, 0, 0);
            Boundaries.Reset();
            BoundaryIndices.Reset();
            const FVector2D Center = (RanwarStart + RanwarEnd) * 0.5;
            for (int32 Index = 1; Index < UE_ARRAY_COUNT(RanwarOutline); ++Index)
            {
                Stroke(RanwarOutline[Index - 1], RanwarOutline[Index], 2.5, FColor(247, 192, 104));
            }
            const FVector2D Marker = Project(Center);
            const FVector2D Tip = Marker + FVector2D(-27.0, -13.0);
            const FVector2D LabelPosition = Tip - FVector2D(64.0, 11.0);
            Stroke(Center, Center + (Tip - Marker) / Scale, 1.2, FColor(247, 192, 104));
            FSlateDrawElement::MakeCustomVerts(Elements, LayerId++, White, Boundaries, BoundaryIndices, nullptr, 0, 0);

            const auto Label = [&](const FVector2D& Position, const TCHAR* Text, int32 FontSize, const FLinearColor& Color)
            {
                FSlateDrawElement::MakeText(Elements, LayerId,
                    Geometry.ToPaintGeometry(FVector2D(110.0, 20.0), FSlateLayoutTransform(Position)),
                    FString(Text), FCoreStyle::GetDefaultFontStyle("Regular", FontSize), ESlateDrawEffect::None, Color);
            };
            const FLinearColor PlaceName(0.78f, 0.82f, 0.87f);
            for (const FLabel& Place : Labels)
            {
                Label(Project(Place.Position) + FVector2D(5.0, -7.0), Place.Text, 11, PlaceName);
            }
            Label(FVector2D(13.0, 9.0), TEXT("N ↑"), 12, PlaceName);
            Label(LabelPosition, TEXT("Ranwar"), 14, PlayerColor);
            return LayerId;
        }
    };

    class SRanwarStreetMap final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SRanwarStreetMap) {}
            SLATE_ARGUMENT(TWeakObjectPtr<const ARanwarTraffic>, Traffic)
            SLATE_ARGUMENT(FVector, Player)
            SLATE_ARGUMENT(FVector, Forward)
            SLATE_ARGUMENT(TOptional<FVector>, Objective)
        SLATE_END_ARGS()

        void Construct(const FArguments& InArgs)
        {
            Traffic = InArgs._Traffic;
            Player = InArgs._Player;
            Forward = InArgs._Forward;
            Objective = InArgs._Objective;
        }

        FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override
        {
            return FVector2D(405.0, 260.0);
        }

        int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
            FSlateWindowElementList& Elements, int32 LayerId, const FWidgetStyle& Style, bool bParentEnabled) const override
        {
            if (!Traffic.IsValid())
            {
                return LayerId;
            }
            RanwarMap::Draw(*Traffic.Get(), FVector2D::ZeroVector, Geometry.GetLocalSize(), Player, Forward, Objective,
                [&Elements, &Geometry, LayerId](const FVector2D& Start, const FVector2D& End,
                    const FLinearColor& Color, float Thickness)
                {
                    FSlateDrawElement::MakeLines(Elements, LayerId, Geometry.ToPaintGeometry(),
                        TArray<FVector2d>{Start, End}, ESlateDrawEffect::None, Color, true, Thickness);
                }, false);
            return LayerId;
        }

    private:
        TWeakObjectPtr<const ARanwarTraffic> Traffic;
        FVector Player = FVector::ZeroVector;
        FVector Forward = FVector::ForwardVector;
        TOptional<FVector> Objective;
    };
}

FBox2D RanwarMap::GetPlayableBounds(const ARanwarTraffic& Traffic)
{
    if (IsRanwarV1(Traffic))
    {
        if (!Traffic.GetVaidyaBoundary().IsEmpty())
        {
            FBox2D Extended(ForceInit);
            for (const FVector& Point : Traffic.GetVaidyaBoundary())
            {
                Extended += FVector2D(Point);
            }
            return Extended;
        }
        return MumbaiMapData::RanwarBoundsCm;
    }
    FBox2D Bounds(ForceInit);
    for (const FRanwarTrafficRoad& Road : Traffic.GetRoads())
    {
        for (const FVector& Point : Road.Points)
        {
            Bounds += FVector2D(Point);
        }
    }
    for (const FVector& Point : Traffic.GetMapFootway())
    {
        Bounds += FVector2D(Point);
    }
    return Bounds;
}

void RanwarMap::Draw(const ARanwarTraffic& Traffic, const FVector2D& Origin, const FVector2D& Size,
    const FVector& Player, const FVector& Forward, const TOptional<FVector>& Objective,
    TFunctionRef<void(const FVector2D&, const FVector2D&, const FLinearColor&, float)> Line, bool bCompact)
{
    const FBox2D World = GetPlayableBounds(Traffic);
    if (!World.bIsValid || Size.X < 42.0 || Size.Y < 42.0)
    {
        return;
    }

    const FVector2D Corners[] = {World.Min, FVector2D(World.Max.X, World.Min.Y),
        World.Max, FVector2D(World.Min.X, World.Max.Y)};
    FBox2D Bounds(ForceInit);
    for (const FVector2D& Corner : Corners)
    {
        Bounds += NorthUp(Corner);
    }
    const double Margin = bCompact ? 10.0 : 20.0;
    const FVector2D Extent = Bounds.GetSize();
    const double Scale = FMath::Min((Size.X - Margin * 2.0) / FMath::Max(1.0, Extent.X),
        (Size.Y - Margin * 2.0) / FMath::Max(1.0, Extent.Y));
    const FVector2D Center = Bounds.GetCenter();
    const auto ProjectWorld = [&](const FVector2D& Point, bool bClamp)
    {
        const FVector2D Local = Size * 0.5 + (NorthUp(Point) - Center) * Scale;
        return Origin + (bClamp ? FVector2D(FMath::Clamp(Local.X, Margin, Size.X - Margin),
            FMath::Clamp(Local.Y, Margin, Size.Y - Margin)) : Local);
    };
    const auto Project = [&](const FVector& Point) { return ProjectWorld(FVector2D(Point), false); };

    if (IsRanwarV1(Traffic))
    {
        const TArray<FVector>& Outline = Traffic.GetVaidyaBoundary();
        const int32 Count = Outline.IsEmpty() ? UE_ARRAY_COUNT(Corners) : Outline.Num();
        const auto EdgePoint = [&](int32 Index)
        {
            return Outline.IsEmpty() ? Corners[Index] : FVector2D(Outline[Index]);
        };
        for (int32 Index = 0; Index < Count; ++Index)
        {
            Line(ProjectWorld(EdgePoint(Index), false), ProjectWorld(EdgePoint((Index + 1) % Count), false),
                BoundaryColor, bCompact ? 1.0f : 2.0f);
        }
        const auto& Streets = MumbaiMapData::RanwarStreets;
        for (int32 Index = 0; Index + 1 < UE_ARRAY_COUNT(Streets); Index += 2)
        {
            const FVector2D From = ProjectWorld(Streets[Index], false);
            const FVector2D To = ProjectWorld(Streets[Index + 1], false);
            if (!bCompact || FVector2D::DistSquared(From, To) >= 1.0)
            {
                Line(From, To, MappedStreetColor, bCompact ? 1.0f : 1.5f);
            }
        }
    }

    const auto DrawPath = [&](const TArray<FVector>& Points, const FLinearColor& Color, float Thickness)
    {
        for (int32 Index = 1; Index < Points.Num(); ++Index)
        {
            Line(Project(Points[Index - 1]), Project(Points[Index]), Color, Thickness);
        }
    };
    const auto DrawRoadLayer = [&](const FLinearColor& Color, float Thickness)
    {
        for (const FRanwarTrafficRoad& Road : Traffic.GetRoads())
        {
            DrawPath(Road.Points, Color, Thickness);
        }
        DrawPath(Traffic.GetHillRoadEastbound().Points, Color, Thickness);
        DrawPath(Traffic.GetHillRoadWestExit().Points, Color, Thickness);
        for (const FRanwarTrafficRoad& Road : Traffic.GetBandraJunctionRoads())
        {
            DrawPath(Road.Points, Color, Thickness);
        }
        for (const FRanwarTrafficRoad& Road : Traffic.GetVaidyaRoads())
        {
            DrawPath(Road.Points, Color, Thickness);
        }
    };
    DrawRoadLayer(RoadEdge, bCompact ? 5.0f : 9.0f);
    DrawRoadLayer(RoadCenter, bCompact ? 2.0f : 3.0f);
    for (const FRanwarTrafficRoad& Path : Traffic.GetVaidyaFootways())
    {
        DrawPath(Path.Points, Footway, bCompact ? 1.0f : 2.0f);
    }
    DrawPath(Traffic.GetBandraExtensionFootway(), Footway, bCompact ? 1.0f : 2.0f);
    const TArray<FVector>& FootwayPoints = Traffic.GetMapFootway();
    for (int32 Index = 1; Index < FootwayPoints.Num(); ++Index)
    {
        const FVector2D Start = Project(FootwayPoints[Index - 1]);
        const FVector2D End = Project(FootwayPoints[Index]);
        const FVector2D Vector = End - Start;
        const double Length = Vector.Size();
        if (Length > 0.01)
        {
            const FVector2D Direction = Vector / Length;
            for (double Distance = 0.0; Distance < Length; Distance += 7.0)
            {
                Line(Start + Direction * Distance, Start + Direction * FMath::Min(Distance + 4.0, Length), Footway, 2.0f);
            }
        }
    }

    if (Objective.IsSet())
    {
        const FVector2D Marker = ProjectWorld(FVector2D(Objective.GetValue()), true);
        const double Radius = bCompact ? 4.0 : 6.0;
        const FVector2D Up = Marker + FVector2D(0.0, -Radius);
        const FVector2D Right = Marker + FVector2D(Radius, 0.0);
        const FVector2D Down = Marker + FVector2D(0.0, Radius);
        const FVector2D Left = Marker + FVector2D(-Radius, 0.0);
        Line(Up, Right, ObjectiveColor, 2.5f);
        Line(Right, Down, ObjectiveColor, 2.5f);
        Line(Down, Left, ObjectiveColor, 2.5f);
        Line(Left, Up, ObjectiveColor, 2.5f);
    }

    const FVector2D Marker = ProjectWorld(FVector2D(Player), true);
    const FVector2D Direction = NorthUp(FVector2D(Forward)).GetSafeNormal();
    const FVector2D Facing = Direction.IsNearlyZero() ? FVector2D(0.0, -1.0) : Direction;
    const FVector2D Across(-Facing.Y, Facing.X);
    const double Radius = bCompact ? 5.0 : 8.0;
    const FVector2D Nose = Marker + Facing * Radius;
    const FVector2D Left = Marker - Facing * Radius * 0.65 + Across * Radius * 0.75;
    const FVector2D Right = Marker - Facing * Radius * 0.65 - Across * Radius * 0.75;
    Line(Nose, Left, PlayerColor, 3.0f);
    Line(Left, Right, PlayerColor, 3.0f);
    Line(Right, Nose, PlayerColor, 3.0f);
}

void RanwarMap::DrawMinimap(const ARanwarTraffic& Traffic, const FVector2D& Center, double Radius,
    const FVector& Player, const FVector& Forward, const TOptional<FVector>& ActiveObjective,
    TFunctionRef<void(const FVector2D&, const FVector2D&, const FLinearColor&, float)> Line,
    TFunctionRef<FVector2D(const TCHAR*)> MeasureLabel,
    TFunctionRef<void(const TCHAR*, const FVector2D&, bool)> DrawLabel)
{
    if (Radius < 24.0)
    {
        return;
    }

    const double PixelsPerCm = Radius / 11000.0;
    const double MarkerSize = Radius * 0.067;
    const FVector2D PlayerPoint(Player);
    const auto Project = [&](const FVector2D& Point) { return NorthUp(Point - PlayerPoint) * PixelsPerCm; };
    const FLinearColor LocalRoad(0.35f, 0.45f, 0.54f);
    const FLinearColor LocalStreet(0.24f, 0.32f, 0.40f);
    const FLinearColor LocalPath(0.31f, 0.42f, 0.42f);
    const FLinearColor LandmarkColor(0.55f, 0.72f, 0.66f);
    struct FNearbyLabel
    {
        const TCHAR* Name;
        FVector2D Anchor;
        double DistanceSquared;
        bool bLandmark;
    };
    TArray<FNearbyLabel, TInlineAllocator<64>> Nearby;
    const auto Street = [&](const FVector2D& From, const FVector2D& To, const FLinearColor& Color,
                            float Width, const TCHAR* Name = nullptr)
    {
        FVector2D Start = Project(From);
        FVector2D End = Project(To);
        if (!ClipToMinimap(Start, End, Radius - 3.0))
        {
            return;
        }
        Line(Center + Start, Center + End, Color, Width);
        if (Name)
        {
            const FVector2D Closest = FMath::ClosestPointOnSegment2D(FVector2D::ZeroVector, Start, End);
            const FVector2D Anchor = FMath::Lerp(Closest, (Start + End) * 0.5, 0.45);
            Nearby.Add({Name, Anchor, Closest.SizeSquared(), false});
        }
    };

    if (IsRanwarV1(Traffic))
    {
        const auto& Streets = MumbaiMapData::RanwarStreets;
        for (int32 Index = 0; Index + 1 < UE_ARRAY_COUNT(Streets); Index += 2)
        {
            Street(Streets[Index], Streets[Index + 1], LocalStreet, 1.0f);
        }
        for (const MumbaiMapData::FRanwarNamedSegment& Segment : MumbaiMapData::RanwarNamedRoads)
        {
            Street(Segment.A, Segment.B, LocalStreet, 1.15f, Segment.Text);
        }
        for (const MumbaiMapData::FLabel& Landmark : MumbaiMapData::RanwarLandmarks)
        {
            const FVector2D Anchor = Project(Landmark.Position);
            if (Anchor.SizeSquared() < FMath::Square(Radius - 4.0))
            {
                Nearby.Add({Landmark.Text, Anchor, Anchor.SizeSquared(), true});
            }
        }
        const auto RegisterLandmark = [&](const FRanwarMapLandmark& Landmark)
        {
            const FVector2D Anchor = Project(FVector2D(Landmark.Position));
            if (!Landmark.Name.IsEmpty() && Anchor.SizeSquared() < FMath::Square(Radius - 4.0))
            {
                Nearby.Add({*Landmark.Name, Anchor, Anchor.SizeSquared(), true});
            }
        };
        for (const FRanwarMapLandmark& Landmark : Traffic.GetVaidyaLandmarks())
        {
            RegisterLandmark(Landmark);
        }
        RegisterLandmark(Traffic.GetBandraIsland());
        for (const FRanwarMapLandmark& Landmark : Traffic.GetBandraExtensionLandmarks())
        {
            RegisterLandmark(Landmark);
        }
    }
    const auto DrawLocalRoad = [&](const FRanwarTrafficRoad& Road, const TCHAR* Name)
    {
        const float Width = static_cast<float>(FMath::Clamp(Road.Width * PixelsPerCm, 1.7, 4.5));
        for (int32 Index = 1; Index < Road.Points.Num(); ++Index)
        {
            Street(FVector2D(Road.Points[Index - 1]), FVector2D(Road.Points[Index]), LocalRoad, Width, Name);
        }
    };
    // The importer registers Hill westbound, St Peter's, Waroda east and Waroda west in this order.
    const TCHAR* RoadNames[] = {TEXT("Hill Road"), TEXT("St Peter's Road"), TEXT("Waroda Road"), TEXT("Waroda Road")};
    for (int32 Index = 0; Index < Traffic.GetRoads().Num(); ++Index)
    {
        DrawLocalRoad(Traffic.GetRoads()[Index], Index < UE_ARRAY_COUNT(RoadNames) ? RoadNames[Index] : nullptr);
    }
    DrawLocalRoad(Traffic.GetHillRoadEastbound(), TEXT("Hill Road"));
    DrawLocalRoad(Traffic.GetHillRoadWestExit(), TEXT("Hill Road"));
    for (const FRanwarTrafficRoad& Road : Traffic.GetBandraJunctionRoads())
    {
        DrawLocalRoad(Road, *Road.Name);
    }
    for (const FRanwarTrafficRoad& Road : Traffic.GetVaidyaRoads())
    {
        DrawLocalRoad(Road, *Road.Name);
    }
    const auto DrawLocalPath = [&](const TArray<FVector>& Points, const TCHAR* Name)
    {
        for (int32 Index = 1; Index < Points.Num(); ++Index)
        {
            Street(FVector2D(Points[Index - 1]), FVector2D(Points[Index]), LocalPath, 1.4f, Name);
        }
    };
    for (const FRanwarTrafficRoad& Path : Traffic.GetVaidyaFootways())
    {
        DrawLocalPath(Path.Points, *Path.Name);
    }
    DrawLocalPath(Traffic.GetMapFootway(), TEXT("Nagrana Lane"));
    DrawLocalPath(Traffic.GetBandraExtensionFootway(), TEXT("Seafront path"));

    TArray<FBox2D, TInlineAllocator<6>> Occupied;
    const FVector2D MarkerPadding(MarkerSize + 3.0, MarkerSize + 3.0);
    Occupied.Emplace(-MarkerPadding, MarkerPadding);
    FVector2D ObjectiveMark = FVector2D::ZeroVector;
    bool bObjectiveOutside = false;
    if (ActiveObjective.IsSet())
    {
        ObjectiveMark = Project(FVector2D(ActiveObjective.GetValue()));
        const double Limit = Radius - MarkerSize - 3.0;
        bObjectiveOutside = ObjectiveMark.SizeSquared() > FMath::Square(Limit);
        if (bObjectiveOutside)
        {
            ObjectiveMark = ObjectiveMark.GetSafeNormal() * Limit;
        }
        Occupied.Emplace(ObjectiveMark - MarkerPadding, ObjectiveMark + MarkerPadding);
    }

    Nearby.StableSort([](const FNearbyLabel& A, const FNearbyLabel& B) { return A.DistanceSquared < B.DistanceSquared; });
    TArray<const TCHAR*, TInlineAllocator<4>> DrawnNames;
    int32 RoadLabels = 0;
    int32 LandmarkLabels = 0;
    for (const FNearbyLabel& Place : Nearby)
    {
        int32& Count = Place.bLandmark ? LandmarkLabels : RoadLabels;
        if (Count == 2 || DrawnNames.ContainsByPredicate([&](const TCHAR* Name) { return FCString::Strcmp(Name, Place.Name) == 0; }))
        {
            continue;
        }
        const FVector2D TextSize = MeasureLabel(Place.Name);
        const double Gap = FMath::Max(4.0, Radius * 0.055);
        const FVector2D Offsets[] = {
            {-TextSize.X * 0.5, Gap}, {-TextSize.X * 0.5, -TextSize.Y - Gap},
            {Gap, -TextSize.Y * 0.5}, {-TextSize.X - Gap, -TextSize.Y * 0.5}
        };
        for (const FVector2D& Offset : Offsets)
        {
            const FVector2D Position = Place.Anchor + Offset;
            const FBox2D Box = FBox2D(Position, Position + TextSize).ExpandBy(2.0);
            const double FarthestX = FMath::Max(FMath::Abs(Box.Min.X), FMath::Abs(Box.Max.X));
            const double FarthestY = FMath::Max(FMath::Abs(Box.Min.Y), FMath::Abs(Box.Max.Y));
            if (FMath::Square(FarthestX) + FMath::Square(FarthestY) > FMath::Square(Radius - 3.0)
                || Occupied.ContainsByPredicate([&](const FBox2D& Other) { return Other.Intersect(Box); }))
            {
                continue;
            }
            if (Place.bLandmark)
            {
                const FVector2D Dot = Center + Place.Anchor;
                Line(Dot - FVector2D(0.0, 1.4), Dot + FVector2D(0.0, 1.4), LandmarkColor, 3.0f);
            }
            DrawLabel(Place.Name, Center + Position, Place.bLandmark);
            Occupied.Add(Box);
            DrawnNames.Add(Place.Name);
            ++Count;
            break;
        }
        if (RoadLabels == 2 && LandmarkLabels == 2)
        {
            break;
        }
    }

    if (ActiveObjective.IsSet() && ObjectiveMark.SizeSquared() > FMath::Square(MarkerSize))
    {
        const FVector2D Mark = Center + ObjectiveMark;
        const FVector2D Direction = bObjectiveOutside ? ObjectiveMark.GetSafeNormal() : FVector2D(0.0, -1.0);
        const FVector2D Across(-Direction.Y, Direction.X);
        const FVector2D Tip = Mark + Direction * MarkerSize;
        const FVector2D Left = Mark + Across * MarkerSize;
        const FVector2D Right = Mark - Across * MarkerSize;
        Line(Left, Tip, ObjectiveColor, 2.2f);
        Line(Tip, Right, ObjectiveColor, 2.2f);
        if (!bObjectiveOutside)
        {
            const FVector2D Rear = Mark - Direction * MarkerSize;
            Line(Right, Rear, ObjectiveColor, 2.2f);
            Line(Rear, Left, ObjectiveColor, 2.2f);
        }
    }

    const FVector2D Direction = NorthUp(FVector2D(Forward)).GetSafeNormal();
    const FVector2D Facing = Direction.IsNearlyZero() ? FVector2D(0.0, -1.0) : Direction;
    const FVector2D Across(-Facing.Y, Facing.X);
    const FVector2D Nose = Center + Facing * MarkerSize;
    const FVector2D Back = Center - Facing * MarkerSize * 0.65;
    const FVector2D Left = Back + Across * MarkerSize * 0.75;
    const FVector2D Right = Back - Across * MarkerSize * 0.75;
    Line(Nose, Left, PlayerColor, 2.7f);
    Line(Left, Right, PlayerColor, 2.7f);
    Line(Right, Nose, PlayerColor, 2.7f);
}

TSharedRef<SWidget> RanwarMap::BuildWidget(const ARanwarTraffic& Traffic, const FVector& Player,
    const FVector& Forward, const TOptional<FVector>& Objective)
{
    return SNew(SRanwarStreetMap).Traffic(&Traffic).Player(Player).Forward(Forward).Objective(Objective);
}

TSharedRef<SWidget> RanwarMap::BuildCityWidget()
{
    return SNew(SMumbaiCityMap);
}

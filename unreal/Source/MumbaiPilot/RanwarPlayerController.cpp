#include "RanwarPlayerController.h"

#include "AudioDevice.h"
#include "Brushes/SlateColorBrush.h"
#include "Components/InputComponent.h"
#include "ContentStreaming.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/Texture2D.h"
#include "Engine/UserInterfaceSettings.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/InputSettings.h"
#include "GameFramework/PlayerInput.h"
#include "Input/Events.h"
#include "Input/Reply.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RanwarGame.h"
#include "RanwarMap.h"
#include "RanwarProfiles.h"
#include "RanwarRoute.h"
#include "RanwarTraffic.h"
#include "RanwarVehicle.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "TimerManager.h"
#include "UObject/Package.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

#include <initializer_list>

#define LOCTEXT_NAMESPACE "RanwarMenu"

namespace
{
    constexpr TCHAR FreshGameOption[] = TEXT("RanwarFreshGame");
    const FSlateColorBrush Backdrop(FLinearColor(0.009f, 0.022f, 0.042f, 0.80f));
    const FSlateColorBrush PanelBackground(FLinearColor(0.010f, 0.022f, 0.046f, 0.84f));
    const FLinearColor Ivory = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F9F1E3")));
    const FLinearColor Muted = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("C3CFDE")));
    const FLinearColor Gold = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F3C684")));
    const FLinearColor ButtonInk = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("27190D")));
    const FSlateColorBrush MapBackground(FLinearColor(0.009f, 0.021f, 0.034f));
    const FSlateColorBrush GuideRowBackground(FLinearColor(0.025f, 0.047f, 0.079f, 0.92f));
    const FSlateColorBrush GuideKeyBackground(FLinearColor(0.086f, 0.146f, 0.212f));
    const FLinearColor GuideKeyText = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("B9F0E9")));

    FSlateColorBrush ColorBrush(const TCHAR* Hex)
    {
        return FSlateColorBrush(FLinearColor::FromSRGBColor(FColor::FromHex(Hex)));
    }

    const FButtonStyle& MenuButtonStyle(bool bPrimary)
    {
        static const FButtonStyle Primary = FButtonStyle(FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button"))
            .SetNormal(ColorBrush(TEXT("F3C684")))
            .SetHovered(ColorBrush(TEXT("FFDFAC")))
            .SetPressed(ColorBrush(TEXT("DBA859")));
        static const FButtonStyle Secondary = FButtonStyle(FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button"))
            .SetNormal(ColorBrush(TEXT("192C44")))
            .SetHovered(ColorBrush(TEXT("344F70")))
            .SetPressed(ColorBrush(TEXT("405F81")));
        return bPrimary ? Primary : Secondary;
    }

    class SRanwarMenuRoot final : public SCompoundWidget
    {
    public:
        SLATE_BEGIN_ARGS(SRanwarMenuRoot) {}
            SLATE_DEFAULT_SLOT(FArguments, Content)
            SLATE_EVENT(FSimpleDelegate, OnBack)
            SLATE_EVENT(FSimpleDelegate, OnMap)
        SLATE_END_ARGS()

        void Construct(const FArguments& Args)
        {
            OnBack = Args._OnBack;
            OnMap = Args._OnMap;
            ChildSlot[Args._Content.Widget];
        }

        FReply OnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
        {
            const FKey Key = Event.GetKey();
            if ((Key == EKeys::M || Key == EKeys::Gamepad_Special_Left) && OnMap.IsBound())
            {
                if (!Event.IsRepeat())
                {
                    OnMap.Execute();
                }
                return FReply::Handled();
            }
            if (Key != EKeys::Escape && Key != EKeys::Gamepad_Special_Right && Key != EKeys::Gamepad_FaceButton_Right)
            {
                return FReply::Unhandled();
            }
            if (!Event.IsRepeat())
            {
                OnBack.ExecuteIfBound();
            }
            return FReply::Handled();
        }

    private:
        FSimpleDelegate OnBack;
        FSimpleDelegate OnMap;
    };

    TSharedRef<STextBlock> MenuText(TAttribute<FText> Text, int32 Size, const FLinearColor& Color, bool bWrap = true)
    {
        return SNew(STextBlock)
            .Text(MoveTemp(Text))
            .Font(FCoreStyle::GetDefaultFontStyle(Size >= 28 ? TEXT("Bold") : TEXT("Regular"), Size))
            .ColorAndOpacity(FSlateColor(Color))
            .AutoWrapText(bWrap);
    }

    enum class EControlGuidePage : uint8 { OnFoot, Driving, Menus };

    struct FControlGuideRow
    {
        FText Action;
        TArray<FText> Inputs;
        FText Usage;
    };

    FText ControlKeyName(const FKey& Key, bool bShowStickAxis = false)
    {
        if (Key == EKeys::Gamepad_LeftX || Key == EKeys::Gamepad_LeftY)
        {
            if (bShowStickAxis)
            {
                return Key == EKeys::Gamepad_LeftX ? LOCTEXT("LeftStickHorizontal", "Left stick ← / →")
                    : LOCTEXT("LeftStickVertical", "Left stick ↑ / ↓");
            }
            return LOCTEXT("LeftStick", "Left stick");
        }
        if (Key == EKeys::Gamepad_RightX || Key == EKeys::Gamepad_RightY) { return LOCTEXT("RightStick", "Right stick"); }
        if (Key == EKeys::MouseX || Key == EKeys::MouseY) { return LOCTEXT("Mouse", "Mouse"); }
        if (Key == EKeys::Gamepad_FaceButton_Bottom) { return LOCTEXT("PadA", "A"); }
        if (Key == EKeys::Gamepad_FaceButton_Right) { return LOCTEXT("PadB", "B"); }
        if (Key == EKeys::Gamepad_FaceButton_Left) { return LOCTEXT("PadX", "X"); }
        if (Key == EKeys::Gamepad_FaceButton_Top) { return LOCTEXT("PadY", "Y"); }
        if (Key == EKeys::Gamepad_LeftThumbstick) { return LOCTEXT("PadLeftStickClick", "Left stick click"); }
        if (Key == EKeys::Gamepad_DPad_Down) { return LOCTEXT("PadDown", "D-pad Down"); }
        if (Key == EKeys::Gamepad_DPad_Up) { return LOCTEXT("PadUp", "D-pad Up"); }
        if (Key == EKeys::Gamepad_DPad_Right) { return LOCTEXT("PadRight", "D-pad Right"); }
        if (Key == EKeys::Gamepad_Special_Left) { return LOCTEXT("PadView", "View"); }
        if (Key == EKeys::Gamepad_Special_Right) { return LOCTEXT("PadMenu", "Menu"); }
        if (Key == EKeys::Escape) { return LOCTEXT("Esc", "Esc"); }
        if (Key == EKeys::SpaceBar) { return LOCTEXT("Space", "Space"); }
        return Key.GetDisplayName(false);
    }

    void AddControlKey(TArray<FText>& Keys, const FText& Text)
    {
        if (!Keys.ContainsByPredicate([&Text](const FText& Key) { return Key.EqualTo(Text); }))
        {
            Keys.Add(Text);
        }
    }

    TArray<FControlGuideRow> GetControlGuide(const UPlayerInput* Input, EControlGuidePage Page, bool bGamepad)
    {
        const auto Action = [Input, bGamepad](const FName Name)
        {
            TArray<FInputActionKeyMapping> Mappings;
            if (Input)
            {
                Mappings = Input->GetKeysForAction(Name);
            }
            else
            {
                GetDefault<UInputSettings>()->GetActionMappingByName(Name, Mappings);
            }
            TArray<FText> Keys;
            for (const FInputActionKeyMapping& Mapping : Mappings)
            {
                if (!Mapping.Key.IsValid() || Mapping.Key.IsGamepadKey() != bGamepad)
                {
                    continue;
                }
                FText NameText = ControlKeyName(Mapping.Key);
                const auto AddModifier = [&NameText](bool bHeld, const FText& Modifier)
                {
                    if (bHeld)
                    {
                        NameText = FText::Format(LOCTEXT("ControlChord", "{0} + {1}"), Modifier, NameText);
                    }
                };
                AddModifier(Mapping.bShift, LOCTEXT("ShiftModifier", "Shift"));
                AddModifier(Mapping.bAlt, LOCTEXT("AltModifier", "Alt"));
                AddModifier(Mapping.bCtrl, LOCTEXT("CtrlModifier", "Ctrl"));
                AddModifier(Mapping.bCmd, LOCTEXT("CmdModifier", "Cmd"));
                AddControlKey(Keys, NameText);
            }
            return Keys;
        };
        const auto Axes = [Input, bGamepad](std::initializer_list<FName> Names, bool bShowStickAxis = false)
        {
            TArray<FText> Keys;
            for (const FName Name : Names)
            {
                TArray<FInputAxisKeyMapping> Mappings;
                if (Input)
                {
                    Mappings = Input->GetKeysForAxis(Name);
                }
                else
                {
                    GetDefault<UInputSettings>()->GetAxisMappingByName(Name, Mappings);
                }
                for (const FInputAxisKeyMapping& Mapping : Mappings)
                {
                    if (Mapping.Key.IsValid() && Mapping.Key.IsGamepadKey() == bGamepad && !FMath::IsNearlyZero(Mapping.Scale))
                    {
                        AddControlKey(Keys, ControlKeyName(Mapping.Key, bShowStickAxis));
                    }
                }
            }
            return Keys;
        };
        const TArray<FText> Look = Axes({TEXT("Turn"), TEXT("LookUp"), TEXT("TurnWithStick"), TEXT("LookUpWithStick")});
        if (Page == EControlGuidePage::OnFoot)
        {
            return {
                {LOCTEXT("WalkAction", "Move"), Axes({TEXT("MoveForward"), TEXT("MoveRight")}),
                    LOCTEXT("WalkUsage", "Move relative to the direction the camera faces.")},
                {LOCTEXT("LookAction", "Look around"), Look, LOCTEXT("LookFootUsage", "Turn the camera to see around Omkar.")},
                {LOCTEXT("RunAction", "Run"), Action(TEXT("Run")), LOCTEXT("RunUsage", "Hold while moving. Release to walk.")},
                {LOCTEXT("JumpAction", "Jump"), Action(TEXT("Jump")), LOCTEXT("JumpUsage", "Press to clear a low obstacle.")},
                {LOCTEXT("InteractAction", "Interact"), Action(TEXT("Interact")),
                    LOCTEXT("InteractUsage", "Follow the prompt to talk, collect a parcel, or board a vehicle.")},
                {LOCTEXT("FleetAction", "Change parked model"), Action(TEXT("CycleParkedVehicle")),
                    LOCTEXT("FleetUsage", "Switch vehicles at a roadside bay when the prompt appears.")},
                {LOCTEXT("CargoTransferAction", "Load / unload cargo"), Action(TEXT("CargoTransfer")),
                    LOCTEXT("CargoTransferUsage", "Stand behind the parked cargo rickshaw and open its tailgate first.")},
            };
        }
        if (Page == EControlGuidePage::Driving)
        {
            return {
                {LOCTEXT("ThrottleAction", "Accelerate / reverse"), Axes({TEXT("MoveForward")}, true),
                    LOCTEXT("ThrottleUsage", "Accelerate forward. Use reverse to slow down and back up.")},
                {LOCTEXT("SteerAction", "Steer"), Axes({TEXT("MoveRight")}, true),
                    LOCTEXT("SteerUsage", "Turn the vehicle left or right.")},
                {LOCTEXT("LookAction", "Look around"), Look, LOCTEXT("LookDriveUsage", "Look around the vehicle while driving.")},
                {LOCTEXT("BrakeAction", "Brake"), Action(TEXT("Jump")), LOCTEXT("BrakeUsage", "Hold to slow down and stop.")},
                {LOCTEXT("HornAction", "Horn"), Action(TEXT("Horn")), LOCTEXT("HornUsage", "Press to sound the horn.")},
                {LOCTEXT("WiperAction", "Wipers"), Action(TEXT("WindshieldWipers")),
                    LOCTEXT("WiperUsage", "Toggle the wipers in an equipped vehicle.")},
                {LOCTEXT("MeterAction", "Fare meter"), Action(TEXT("FareMeter")),
                    LOCTEXT("MeterUsage", "Start, stop, then reset the taxi or rickshaw meter.")},
                {LOCTEXT("VehicleRefuelAction", "Refuel vehicle"), Action(TEXT("RefuelMotorcycle")),
                    LOCTEXT("VehicleRefuelUsage", "Stop in a vehicle with a working fuel gauge, then press to refill the tank.")},
                {LOCTEXT("ExitAction", "Leave the vehicle"), Action(TEXT("Interact")),
                    LOCTEXT("ExitUsage", "Stop where there is room to step out, then press to exit.")},
            };
        }
        return {
            {LOCTEXT("PauseAction", "Pause / resume"), {ControlKeyName(bGamepad ? EKeys::Gamepad_Special_Right : EKeys::Escape)},
                LOCTEXT("PauseUsage", "Open Pause during play. Press again at the Pause screen to resume.")},
            {LOCTEXT("MapAction", "Open / close the map"), {ControlKeyName(bGamepad ? EKeys::Gamepad_Special_Left : EKeys::M)},
                LOCTEXT("MapUsage", "Open the full map during play. Select Focus Ranwar to zoom into the playable area.")},
            {LOCTEXT("NavigateAction", "Move selection"),
                bGamepad ? TArray<FText>{LOCTEXT("PadDpad", "D-pad"), LOCTEXT("LeftStick", "Left stick")}
                    : TArray<FText>{LOCTEXT("ArrowKeys", "Arrow keys"), LOCTEXT("TabKey", "Tab")},
                LOCTEXT("NavigateUsage", "Move focus between menu items.")},
            {LOCTEXT("SelectAction", "Select"),
                bGamepad ? TArray<FText>{ControlKeyName(EKeys::Virtual_Gamepad_Accept.GetVirtualKey())}
                    : TArray<FText>{ControlKeyName(EKeys::Enter), ControlKeyName(EKeys::SpaceBar), LOCTEXT("LeftClick", "Left click")},
                LOCTEXT("SelectUsage", "Confirm the focused or clicked item.")},
            {LOCTEXT("MenuBackAction", "Back"),
                bGamepad ? TArray<FText>{ControlKeyName(EKeys::Gamepad_FaceButton_Right)} : TArray<FText>{ControlKeyName(EKeys::Escape)},
                LOCTEXT("MenuBackUsage", "Go to the previous menu.")},
        };
    }

    class SRanwarControlGuide final : public SCompoundWidget
    {
    public:
        SLATE_BEGIN_ARGS(SRanwarControlGuide) {}
            SLATE_ARGUMENT(const UPlayerInput*, PlayerInput)
            SLATE_ARGUMENT(bool, Gamepad)
            SLATE_ARGUMENT(EControlGuidePage, InitialPage)
            SLATE_EVENT(FOnClicked, OnBack)
        SLATE_END_ARGS()

        void Construct(const FArguments& Args)
        {
            Device = Args._Gamepad ? 1 : 0;
            Page = static_cast<int32>(Args._InitialPage);
            TSharedRef<SHorizontalBox> DeviceRow = SNew(SHorizontalBox);
            AddChoice(*DeviceRow, DeviceButtons, LOCTEXT("KeyboardMouse", "Keyboard & mouse"), true);
            AddChoice(*DeviceRow, DeviceButtons, LOCTEXT("Gamepad", "Gamepad"), true);

            TSharedRef<SHorizontalBox> PageRow = SNew(SHorizontalBox);
            AddChoice(*PageRow, PageButtons, LOCTEXT("FootGuideTab", "On foot"), false);
            AddChoice(*PageRow, PageButtons, LOCTEXT("DriveGuideTab", "Driving"), false);
            AddChoice(*PageRow, PageButtons, LOCTEXT("MenusGuideTab", "Menus & map"), false);

            Switcher = SNew(SWidgetSwitcher);
            for (const bool bGamepad : {false, true})
            {
                for (const EControlGuidePage Category : {EControlGuidePage::OnFoot, EControlGuidePage::Driving, EControlGuidePage::Menus})
                {
                    Switcher->AddSlot()[BuildPage(Args._PlayerInput, Category, bGamepad)];
                }
            }
            Refresh();

            ChildSlot
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 13)
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
                        [MenuText(LOCTEXT("ControlsTitle", "Controls"), 40, Ivory, false)]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                        [DeviceRow]
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)[PageRow]
                + SVerticalBox::Slot().FillHeight(1.0f)[Switcher.ToSharedRef()]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 0)
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
                    [
                        SNew(STextBlock).Text(LOCTEXT("ScrollControls", "Scroll with the wheel, Page Up / Down, or right stick"))
                        .Font(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 15))
                        .ColorAndOpacity(FSlateColor(Muted)).AutoWrapText(true)
                        .Visibility(this, &SRanwarControlGuide::GetScrollPromptVisibility)
                    ]
                    + SHorizontalBox::Slot().AutoWidth().Padding(8, 0, 0, 0)
                    [
                        SNew(SButton).ButtonStyle(&MenuButtonStyle(false)).ContentPadding(FMargin(20, 8))
                        .OnClicked(Args._OnBack)
                        [MenuText(LOCTEXT("BackButton", "Back"), 17, Ivory, false)]
                    ]
                ]
            ];
        }

        TSharedPtr<SWidget> GetInitialFocus() const
        {
            return PageButtons[Page];
        }

        FReply OnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override
        {
            const FKey Key = Event.GetKey();
            if (Key == EKeys::PageUp || Key == EKeys::PageDown)
            {
                SScrollBox& Scroll = ActiveScroll();
                const float PageHeight = static_cast<float>(Scroll.GetCachedGeometry().GetLocalSize().Y) * 0.8f;
                ScrollGuide(Key == EKeys::PageDown ? PageHeight : -PageHeight);
                return FReply::Handled();
            }
            return SCompoundWidget::OnPreviewKeyDown(Geometry, Event);
        }

        FReply OnAnalogValueChanged(const FGeometry& Geometry, const FAnalogInputEvent& Event) override
        {
            if (Event.GetKey() == EKeys::Gamepad_RightY && FMath::Abs(Event.GetAnalogValue()) > 0.32f)
            {
                ScrollGuide(-Event.GetAnalogValue() * 500.0f * FSlateApplication::Get().GetDeltaTime());
                return FReply::Handled();
            }
            return SCompoundWidget::OnAnalogValueChanged(Geometry, Event);
        }

    private:
        void AddChoice(SHorizontalBox& Parent, TArray<TSharedPtr<SButton>>& Buttons, const FText& Label, bool bDevice)
        {
            const int32 Index = Buttons.Num();
            const TSharedRef<SButton> Button = SNew(SButton)
                .HAlign(HAlign_Center)
                .ButtonStyle(&MenuButtonStyle(false))
                .ContentPadding(FMargin(13, 7))
                .OnClicked(this, &SRanwarControlGuide::SelectChoice, bDevice, Index)
                [
                    SNew(STextBlock).Text(Label).Font(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 17))
                    .ColorAndOpacity(this, &SRanwarControlGuide::GetChoiceColor, bDevice, Index)
                ];
            Buttons.Add(Button);
            Parent.AddSlot().AutoWidth().Padding(0, 0, 6, 0)[Button];
        }

        FReply SelectChoice(bool bDevice, int32 Index)
        {
            (bDevice ? Device : Page) = Index;
            Refresh();
            return FReply::Handled();
        }

        FSlateColor GetChoiceColor(bool bDevice, int32 Index) const
        {
            return FSlateColor((bDevice ? Device : Page) == Index ? ButtonInk : Ivory);
        }

        int32 GetActiveIndex() const
        {
            return Device * PageButtons.Num() + Page;
        }

        SScrollBox& ActiveScroll() const
        {
            return *GuideScrolls[GetActiveIndex()];
        }

        EVisibility GetScrollPromptVisibility() const
        {
            return ActiveScroll().GetScrollOffsetOfEnd() > 0.5f ? EVisibility::Visible : EVisibility::Hidden;
        }

        void ScrollGuide(float Delta)
        {
            SScrollBox& Scroll = ActiveScroll();
            Scroll.SetScrollOffset(FMath::Clamp(Scroll.GetScrollOffset() + Delta, 0.0f, Scroll.GetScrollOffsetOfEnd()));
        }

        void Refresh()
        {
            for (int32 Index = 0; Index < DeviceButtons.Num(); ++Index)
            {
                DeviceButtons[Index]->SetButtonStyle(&MenuButtonStyle(Index == Device));
            }
            for (int32 Index = 0; Index < PageButtons.Num(); ++Index)
            {
                PageButtons[Index]->SetButtonStyle(&MenuButtonStyle(Index == Page));
            }
            Switcher->SetActiveWidgetIndex(GetActiveIndex());
        }

        static TSharedRef<SWidget> ControlColumns(const TSharedRef<SWidget>& Action, const TSharedRef<SWidget>& Inputs,
            const TSharedRef<SWidget>& Usage)
        {
            return SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(0.24f).VAlign(VAlign_Center).Padding(0, 0, 12, 0)[Action]
                + SHorizontalBox::Slot().FillWidth(0.30f).VAlign(VAlign_Center).Padding(0, 0, 12, 0)[Inputs]
                + SHorizontalBox::Slot().FillWidth(0.46f).VAlign(VAlign_Center)[Usage];
        }

        TSharedRef<SWidget> BuildPage(const UPlayerInput* Input, EControlGuidePage Category, bool bGamepad)
        {
            const TSharedRef<SScrollBox> Rows = SNew(SScrollBox);
            GuideScrolls.Add(Rows);
            for (const FControlGuideRow& Row : GetControlGuide(Input, Category, bGamepad))
            {
                const TSharedRef<SWrapBox> Keys = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(5, 4));
                for (const FText& Key : Row.Inputs)
                {
                    Keys->AddSlot()
                    [
                        SNew(SBorder).BorderImage(&GuideKeyBackground).Padding(FMargin(7, 4))
                        [MenuText(Key, 16, GuideKeyText, false)]
                    ];
                }
                const TSharedRef<SWidget> InputCells = Row.Inputs.IsEmpty()
                    ? StaticCastSharedRef<SWidget>(MenuText(LOCTEXT("UnboundControl", "Unbound"), 16, Muted))
                    : StaticCastSharedRef<SWidget>(Keys);
                Rows->AddSlot().Padding(0, 0, 0, 4)
                [
                    SNew(SBorder).BorderImage(&GuideRowBackground).Padding(FMargin(10, 8))
                    [ControlColumns(MenuText(Row.Action, 17, Ivory), InputCells, MenuText(Row.Usage, 16, Muted))]
                ];
            }
            return SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight().Padding(10, 0, 10, 7)
                [
                    ControlColumns(MenuText(LOCTEXT("ActionColumn", "Action"), 15, Gold),
                        MenuText(LOCTEXT("InputColumn", "Input"), 15, Gold), MenuText(LOCTEXT("UsageColumn", "How to use it"), 15, Gold))
                ]
                + SVerticalBox::Slot().FillHeight(1.0f)[Rows];
        }

        TArray<TSharedPtr<SButton>> DeviceButtons;
        TArray<TSharedPtr<SButton>> PageButtons;
        TArray<TSharedRef<SScrollBox>> GuideScrolls;
        TSharedPtr<SWidgetSwitcher> Switcher;
        int32 Device = 0;
        int32 Page = 0;
    };

    constexpr int32 MaxGraphicsQuality = 3;

    FText QualityName(int32 Quality)
    {
        switch (Quality)
        {
        case 1: return LOCTEXT("Medium", "Medium");
        case 2: return LOCTEXT("High", "High");
        case 3: return LOCTEXT("Epic", "Epic");
        default: return LOCTEXT("Low", "Low");
        }
    }

    FText EnabledName(bool bEnabled)
    {
        return bEnabled ? LOCTEXT("On", "On") : LOCTEXT("Off", "Off");
    }
}

void ARanwarPlayerController::BeginPlay()
{
    Super::BeginPlay();
    GetWorldTimerManager().SetTimerForNextTick(this, &ARanwarPlayerController::InitializeRanwarView);
}

void ARanwarPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    RemoveMenuWidget();
    Super::EndPlay(EndPlayReason);
}

void ARanwarPlayerController::UpdateCameraManager(float DeltaSeconds)
{
    Super::UpdateCameraManager(DeltaSeconds);

    const APawn* ControlledPawn = GetPawn();
    if (!ControlledPawn || GetViewTarget() != ControlledPawn || !GetLocalPlayer() || !FApp::CanEverRender() || IsMenuOpen())
    {
        return;
    }

    constexpr double MinPrefetchSpeedCmPerSecond = 280.0;
    constexpr double LookAheadSeconds = 1.35;
    constexpr double MaxLookAheadCm = 2200.0;
    FVector DirectionOfTravel = ControlledPawn->GetVelocity();
    DirectionOfTravel.Z = 0.0;
    if (DirectionOfTravel.SizeSquared() < FMath::Square(MinPrefetchSpeedCmPerSecond))
    {
        return;
    }

    // Add a lower-priority view for this frame alongside the actual gameplay camera.
    const FVector Ahead = (DirectionOfTravel * LookAheadSeconds).GetClampedToMaxSize(MaxLookAheadCm);
    IStreamingManager::Get().AddViewLocation(ControlledPawn->GetActorLocation() + Ahead, 0.8f);
}

void ARanwarPlayerController::SetupInputComponent()
{
    Super::SetupInputComponent();
    if (InputComponent)
    {
        InputComponent->BindKey(EKeys::Escape, IE_Pressed, this, &ARanwarPlayerController::HandleMenuBack)
            .bExecuteWhenPaused = true;
        InputComponent->BindKey(EKeys::Gamepad_Special_Right, IE_Pressed, this, &ARanwarPlayerController::HandleMenuBack)
            .bExecuteWhenPaused = true;
        InputComponent->BindKey(EKeys::M, IE_Pressed, this, &ARanwarPlayerController::HandleMapShortcut)
            .bExecuteWhenPaused = true;
        InputComponent->BindKey(EKeys::Gamepad_Special_Left, IE_Pressed, this, &ARanwarPlayerController::HandleMapShortcut)
            .bExecuteWhenPaused = true;
    }
}

UGameViewportClient* ARanwarPlayerController::GetMenuViewport() const
{
    if (!IsLocalController() || FApp::IsUnattended() || !FApp::CanEverRender() || !FSlateApplication::IsInitialized())
    {
        return nullptr;
    }
    const ULocalPlayer* LocalPlayer = GetLocalPlayer();
    return LocalPlayer ? LocalPlayer->ViewportClient.Get() : nullptr;
}

ARanwarRoute* ARanwarPlayerController::GetRoute() const
{
    const ARanwarGameMode* Mode = GetWorld() ? GetWorld()->GetAuthGameMode<ARanwarGameMode>() : nullptr;
    return Mode ? Mode->GetRoute() : nullptr;
}

const ARanwarTraffic* ARanwarPlayerController::GetMapTraffic() const
{
    return MapTraffic.Get();
}

void ARanwarPlayerController::InitializeRanwarView()
{
    if (IsLocalController() && Cast<ARanwarCharacter>(GetPawn()))
    {
        FRotator View = GetControlRotation();
        View.Pitch = -12.0;
        SetControlRotation(View);
        MapTraffic = Cast<ARanwarTraffic>(UGameplayStatics::GetActorOfClass(this, ARanwarTraffic::StaticClass()));
        LoadPreferences();
        if (GetWorld()->URL.HasOption(FreshGameOption))
        {
            StartOrResume();
            return;
        }
    }
    if (!MenuWidget && !FApp::IsUnattended() && FApp::CanEverRender())
    {
        EMenuPage InitialPage = EMenuPage::Main;
#if WITH_DEV_AUTOMATION_TESTS
        if (FParse::Param(FCommandLine::Get(), TEXT("RanwarSettingsPreview")))
        {
            InitialPage = EMenuPage::Settings;
        }
        else if (FParse::Param(FCommandLine::Get(), TEXT("RanwarMapPreview"))
            || FParse::Param(FCommandLine::Get(), TEXT("RanwarMapFocusPreview")))
        {
            bStartedPlaying = true;
            InitialPage = EMenuPage::Map;
        }
        else if (FParse::Param(FCommandLine::Get(), TEXT("RanwarPausePreview")))
        {
            bStartedPlaying = true;
        }
        else if (FParse::Param(FCommandLine::Get(), TEXT("RanwarProfilesPreview")))
        {
            InitialPage = EMenuPage::Profiles;
        }
        else if (FParse::Param(FCommandLine::Get(), TEXT("RanwarControlsPreview")))
        {
            InitialPage = EMenuPage::Help;
        }
#endif
        ShowMenu(InitialPage);
#if WITH_DEV_AUTOMATION_TESTS
        if (InitialPage == EMenuPage::Map && FParse::Param(FCommandLine::Get(), TEXT("RanwarMapFocusPreview")))
        {
            ToggleMapFocus();
        }
#endif
    }
}

void ARanwarPlayerController::AddPitchInput(float Value)
{
    Super::AddPitchInput(Value * Settings.LookSensitivity);
}

void ARanwarPlayerController::AddYawInput(float Value)
{
    Super::AddYawInput(Value * Settings.LookSensitivity);
}

void ARanwarPlayerController::LoadPreferences()
{
    ActiveProfile = RanwarProfiles::Load(ProfileNames);
    if (GConfig)
    {
        using RanwarProfiles::Section;
        GConfig->GetFloat(Section, TEXT("MasterVolume"), Settings.MasterVolume, GGameUserSettingsIni);
        GConfig->GetFloat(Section, TEXT("DialogueVolume"), Settings.DialogueVolume, GGameUserSettingsIni);
        GConfig->GetFloat(Section, TEXT("LookSensitivity"), Settings.LookSensitivity, GGameUserSettingsIni);
        GConfig->GetBool(Section, TEXT("LiveMap"), Settings.bLiveMap, GGameUserSettingsIni);
        GConfig->GetBool(Section, TEXT("Subtitles"), Settings.bSubtitles, GGameUserSettingsIni);
        GConfig->GetBool(Section, TEXT("SpeakerNames"), Settings.bSpeakerNames, GGameUserSettingsIni);
        GConfig->GetBool(Section, TEXT("LargeSubtitles"), Settings.bLargeSubtitles, GGameUserSettingsIni);
    }
    if (const UGameUserSettings* Video = UGameUserSettings::GetGameUserSettings())
    {
        Settings.bFullscreen = Video->GetFullscreenMode() != EWindowMode::Windowed;
        Settings.bVSync = Video->IsVSyncEnabled();
        Settings.GraphicsQuality = FMath::Clamp(Video->GetOverallScalabilityLevel(), 0, MaxGraphicsQuality);
    }
    const auto ReadFloat = [](float Value, float Minimum, float Maximum)
    {
        return FMath::IsFinite(Value) ? FMath::Clamp(Value, Minimum, Maximum) : 1.0f;
    };
    Settings.MasterVolume = ReadFloat(Settings.MasterVolume, 0.0f, 1.0f);
    Settings.DialogueVolume = ReadFloat(Settings.DialogueVolume, 0.0f, 1.0f);
    Settings.LookSensitivity = ReadFloat(Settings.LookSensitivity, 0.25f, 2.0f);
    ApplyMasterVolume();
}

void ARanwarPlayerController::SavePreferences() const
{
    if (GConfig)
    {
        using RanwarProfiles::Section;
        GConfig->SetFloat(Section, TEXT("MasterVolume"), Settings.MasterVolume, GGameUserSettingsIni);
        GConfig->SetFloat(Section, TEXT("DialogueVolume"), Settings.DialogueVolume, GGameUserSettingsIni);
        GConfig->SetFloat(Section, TEXT("LookSensitivity"), Settings.LookSensitivity, GGameUserSettingsIni);
        GConfig->SetBool(Section, TEXT("LiveMap"), Settings.bLiveMap, GGameUserSettingsIni);
        GConfig->SetBool(Section, TEXT("Subtitles"), Settings.bSubtitles, GGameUserSettingsIni);
        GConfig->SetBool(Section, TEXT("SpeakerNames"), Settings.bSpeakerNames, GGameUserSettingsIni);
        GConfig->SetBool(Section, TEXT("LargeSubtitles"), Settings.bLargeSubtitles, GGameUserSettingsIni);
        GConfig->Flush(false, GGameUserSettingsIni);
    }
}

void ARanwarPlayerController::ApplyMasterVolume()
{
    if (UWorld* World = GetWorld())
    {
        if (FAudioDeviceHandle Audio = World->GetAudioDevice(); Audio.IsValid())
        {
            Audio->SetTransientPrimaryVolume(Settings.MasterVolume);
        }
    }
}

void ARanwarPlayerController::LoadTitleArt()
{
    if (TitleBackdrop)
    {
        return;
    }
    TitleBackdrop = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Ranwar/UI/TitleBackdrop.TitleBackdrop"));
    TitleMark = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Ranwar/UI/TitleMark.TitleMark"));
    TitleBackdropBrush.SetResourceObject(TitleBackdrop);
    TitleBackdropBrush.SetImageSize(FVector2D(1600.0, 900.0));
    TitleBackdropBrush.DrawAs = ESlateBrushDrawType::Image;
    TitleMarkBrush.SetResourceObject(TitleMark);
    TitleMarkBrush.SetImageSize(FVector2D(54.0, 54.0));
    TitleMarkBrush.DrawAs = ESlateBrushDrawType::Image;
}

void ARanwarPlayerController::HandleMenuBack()
{
    if (!MenuWidget)
    {
        ShowMenu(EMenuPage::Main);
    }
    else if (CurrentPage == EMenuPage::Map && bMapFromGameplay)
    {
        StartOrResume();
    }
    else if (CurrentPage != EMenuPage::Main)
    {
        ShowMenu(EMenuPage::Main);
    }
    else if (bStartedPlaying)
    {
        StartOrResume();
    }
}

void ARanwarPlayerController::HandleMapShortcut()
{
    if (!bStartedPlaying)
    {
        return;
    }
    if (MenuWidget && CurrentPage == EMenuPage::Map)
    {
        HandleMenuBack();
    }
    else if (!MenuWidget || CurrentPage == EMenuPage::Main)
    {
        ShowMenu(EMenuPage::Map);
    }
}

void ARanwarPlayerController::RemoveMenuWidget()
{
    if (MenuWidget && MenuViewport.IsValid())
    {
        MenuViewport->RemoveViewportWidgetContent(MenuWidget.ToSharedRef());
    }
    MenuWidget.Reset();
    MenuViewport.Reset();
    ProfileNameInput.Reset();
}

FReply ARanwarPlayerController::ShowMenu(EMenuPage Page)
{
    UGameViewportClient* Viewport = GetMenuViewport();
    if (!Viewport)
    {
        return FReply::Unhandled();
    }

    if (Page == EMenuPage::Map && (!MenuWidget || CurrentPage != EMenuPage::Map))
    {
        bMapFromGameplay = !MenuWidget;
        bFocusRanwar = false;
    }
    if (!MenuWidget)
    {
        bPausedByMenu = !UGameplayStatics::IsGamePaused(this) && SetPause(true);
        SetIgnoreMoveInput(true);
        SetIgnoreLookInput(true);
        if (PlayerInput)
        {
            PlayerInput->FlushPressedKeys();
        }
    }
    if (Page != CurrentPage)
    {
        MenuNotice = FText::GetEmpty();
    }
    if (Page == EMenuPage::Settings && (!MenuWidget || CurrentPage != EMenuPage::Settings))
    {
        PendingSettings = Settings;
    }
    const bool bReturningFromControls = MenuWidget && CurrentPage == EMenuPage::Help && Page == EMenuPage::Main;
    RemoveMenuWidget();
    CurrentPage = Page;
    if (Page == EMenuPage::Map)
    {
        return ShowMapPage(*Viewport);
    }
    if (!bStartedPlaying)
    {
        LoadTitleArt();
    }
    const bool bIllustrated = !bStartedPlaying && IsValid(TitleBackdrop);

    TSharedRef<SVerticalBox> Content = SNew(SVerticalBox);
    TSharedPtr<SWidget> FirstFocus;
    TArray<TPair<FText, TSharedRef<SWidget>>> SettingsSections;
    const FText GameCopyright = LOCTEXT("GameCopyright", "© 2026 SutharLabs");
    const auto MakeButton = [](TAttribute<FText> Text, FOnClicked Action, bool bPrimary)
    {
        return SNew(SButton)
            .OnClicked(MoveTemp(Action))
            .ContentPadding(FMargin(15.0f, 9.0f))
            .ButtonStyle(&MenuButtonStyle(bPrimary))
            [
                MenuText(MoveTemp(Text), 18, bPrimary ? ButtonInk : Ivory)
            ];
    };
    const auto AddButton = [&FirstFocus, &MakeButton](SVerticalBox& Parent, TAttribute<FText> Text,
        FOnClicked Action, bool bPrimary = false)
    {
        const TSharedRef<SButton> Button = MakeButton(MoveTemp(Text), MoveTemp(Action), bPrimary);
        if (!FirstFocus)
        {
            FirstFocus = Button;
        }
        Parent.AddSlot().AutoHeight().Padding(0.0f, 3.0f)[Button];
        return Button;
    };
    const auto AddText = [&Content](const FText& Text, int32 Size, const FLinearColor& Color, bool bWrap = true)
    {
        Content->AddSlot().AutoHeight().Padding(0, 0, 0, 9)[MenuText(Text, Size, Color, bWrap)];
    };
    const auto AddNotice = [this, &Content]()
    {
        Content->AddSlot().AutoHeight().Padding(1, 7)
        [
            MenuText(TAttribute<FText>::CreateLambda([this]() { return MenuNotice; }), 16, Gold)
        ];
    };
    const auto PageAction = [this](EMenuPage Destination)
    {
        return FOnClicked::CreateUObject(this, &ARanwarPlayerController::ShowMenu, Destination);
    };
    const auto AddControlsButton = [&]()
    {
        const TSharedRef<SButton> Button = AddButton(*Content, LOCTEXT("ControlsButton", "Controls"), PageAction(EMenuPage::Help));
        if (bReturningFromControls)
        {
            FirstFocus = Button;
        }
    };
    const ARanwarRoute* Route = GetRoute();

    if (Page == EMenuPage::Main && bStartedPlaying)
    {
        AddText(LOCTEXT("Paused", "Paused"), 46, Ivory);
        AddText(LOCTEXT("PausedName", "Omkar Shirodkar"), 19, Muted);
        AddButton(*Content, LOCTEXT("Resume", "Resume"),
            FOnClicked::CreateUObject(this, &ARanwarPlayerController::StartOrResume), true);
        if (MapTraffic.IsValid())
        {
            AddButton(*Content, LOCTEXT("MapButton", "Map"), PageAction(EMenuPage::Map));
        }
        if (Route && Route->CanAbandonJob())
        {
            AddButton(*Content, LOCTEXT("AbandonJobButton", "Abandon job"),
                FOnClicked::CreateUObject(this, &ARanwarPlayerController::AbandonJob));
        }
        AddButton(*Content, LOCTEXT("SettingsButton", "Settings"), PageAction(EMenuPage::Settings));
        AddControlsButton();
        AddButton(*Content, LOCTEXT("MainMenuButton", "Main Menu"),
            FOnClicked::CreateUObject(this, &ARanwarPlayerController::ReturnToMainMenu));
    }
    else if (Page == EMenuPage::Main)
    {
        TSharedRef<SHorizontalBox> Identity = SNew(SHorizontalBox);
        if (TitleMark)
        {
            Identity->AddSlot().AutoWidth().Padding(0, 0, 14, 0)
            [
                SNew(SImage).Image(&TitleMarkBrush).Visibility(EVisibility::HitTestInvisible)
            ];
        }
        Identity->AddSlot().AutoWidth().VAlign(VAlign_Center)
        [
            MenuText(LOCTEXT("District", "RANWAR, BANDRA WEST"), 17, Gold, false)
        ];
        Content->AddSlot().AutoHeight().Padding(0, 0, 0, 10)[Identity];
        AddText(LOCTEXT("Title", "Aamchi\nMumbai Game"), 46, Ivory, false);
        AddText(LOCTEXT("TitleMeaning", "Our Mumbai"), 22, Gold);
        if (ProfileNames.IsValidIndex(ActiveProfile - 1))
        {
            AddText(FText::Format(LOCTEXT("TitleProfile", "Profile  ·  {0}"),
                FText::FromString(ProfileNames[ActiveProfile - 1])), 17, Muted);
        }
        const bool bHasProgress = bCanResumeSession || (Route && Route->HasSavedProgress());
        if (bHasProgress)
        {
            AddButton(*Content, LOCTEXT("Continue", "Continue"),
                FOnClicked::CreateUObject(this, &ARanwarPlayerController::StartOrResume), true);
        }
        AddButton(*Content, LOCTEXT("NewGame", "New Game"),
            FOnClicked::CreateUObject(this, &ARanwarPlayerController::StartNewGame), !bHasProgress);
        AddButton(*Content, LOCTEXT("ProfilesButton", "Profiles"), PageAction(EMenuPage::Profiles));
        AddButton(*Content, LOCTEXT("SettingsButton", "Settings"), PageAction(EMenuPage::Settings));
        AddControlsButton();
        AddButton(*Content, LOCTEXT("CreditsButton", "Credits"), PageAction(EMenuPage::Credits));
#if PLATFORM_DESKTOP
        AddButton(*Content, LOCTEXT("QuitButton", "Quit to Desktop"),
            FOnClicked::CreateUObject(this, &ARanwarPlayerController::QuitGame));
#endif
        Content->AddSlot().AutoHeight().Padding(1, 9, 0, 0)[MenuText(GameCopyright, 14, Muted)];
    }
    else if (Page == EMenuPage::Profiles)
    {
        AddText(LOCTEXT("ProfilesTitle", "Profiles"), 34, Ivory);
        AddText(LOCTEXT("ProfilesDescription", "Select the local profile for your next session."), 16, Muted);
        for (int32 Index = 0; Index < ProfileNames.Num(); ++Index)
        {
            const bool bSelected = Index + 1 == ActiveProfile;
            const FText Name = FText::FromString(ProfileNames[Index]);
            AddButton(*Content, bSelected ? FText::Format(LOCTEXT("ActiveProfile", "{0}  ·  Active"), Name) : Name,
                FOnClicked::CreateUObject(this, &ARanwarPlayerController::SelectProfile, Index), bSelected);
        }
        ProfileNameInput = SNew(SEditableTextBox)
            .HintText(LOCTEXT("ProfileNameHint", "Enter a name"))
            .MinDesiredWidth(220.0f);
        Content->AddSlot().AutoHeight().Padding(0, 12, 0, 4)
        [
            SNew(SBox).MinDesiredHeight(40.0f)[ProfileNameInput.ToSharedRef()]
        ];
        if (ProfileNames.Num() < RanwarProfiles::MaxProfiles)
        {
            AddButton(*Content, LOCTEXT("CreateProfile", "Create profile"),
                FOnClicked::CreateUObject(this, &ARanwarPlayerController::EditProfile, true));
        }
        AddButton(*Content, LOCTEXT("RenameProfile", "Rename active profile"),
            FOnClicked::CreateUObject(this, &ARanwarPlayerController::EditProfile, false));
        AddNotice();
    }
    else if (Page == EMenuPage::ConfirmNewGame)
    {
        AddText(LOCTEXT("ConfirmNewGameTitle", "Start a new game?"), 34, Ivory);
        AddText(LOCTEXT("ConfirmNewGameDescription",
            "This starts Omkar's story over for the active profile. To keep its progress, create a separate profile."), 18, Ivory);
        AddButton(*Content, LOCTEXT("Cancel", "Cancel"), PageAction(EMenuPage::Main), true);
        AddButton(*Content, LOCTEXT("ConfirmNewGame", "Start New Game"),
            FOnClicked::CreateUObject(this, &ARanwarPlayerController::ConfirmNewGame));
        AddNotice();
    }
    else if (Page == EMenuPage::Settings)
    {
        const auto AddGroup = [&Content, &SettingsSections](const FText& Caption)
        {
            const TSharedRef<STextBlock> Heading = MenuText(Caption, 19, Gold);
            Content->AddSlot().AutoHeight().Padding(0, 9, 0, 3)[Heading];
            SettingsSections.Emplace(Caption, Heading);
        };
        const auto AddSlider = [this, &Content, &FirstFocus](const FText& Caption, float FSettings::* Member,
            float Lower, float Upper, float Step, bool bPercentage)
        {
            Content->AddSlot().AutoHeight().Padding(5, 6, 5, 3)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.0f)[MenuText(Caption, 17, Ivory)]
                + SHorizontalBox::Slot().AutoWidth()
                [
                    MenuText(TAttribute<FText>::CreateLambda([this, Member, bPercentage]()
                    {
                        const float Value = PendingSettings.*Member;
                        if (bPercentage)
                        {
                            return FText::AsPercent(Value);
                        }
                        FNumberFormattingOptions Format;
                        Format.SetMaximumFractionalDigits(2);
                        return FText::Format(LOCTEXT("SensitivityMultiplier", "{0}×"), FText::AsNumber(Value, &Format));
                    }), 17, Muted)
                ]
            ];
            const TSharedRef<SSlider> Slider = SNew(SSlider)
                .Value_Lambda([this, Member]() { return PendingSettings.*Member; })
                .MinValue(Lower).MaxValue(Upper).StepSize(Step)
                .SliderBarColor(Muted).SliderHandleColor(Gold)
                .OnValueChanged_Lambda([this, Member](float Value)
                {
                    PendingSettings.*Member = Value;
                    MenuNotice = FText::GetEmpty();
                });
            if (!FirstFocus)
            {
                FirstFocus = Slider;
            }
            Content->AddSlot().AutoHeight().Padding(5, 1, 5, 8)[SNew(SBox).MinDesiredHeight(26)[Slider]];
        };
        const auto AddToggle = [this, &Content, &AddButton](const FText& Caption, bool FSettings::* Member,
            const FText& On, const FText& Off)
        {
            AddButton(*Content, TAttribute<FText>::CreateLambda([this, Caption, Member, On, Off]()
            {
                return FText::Format(LOCTEXT("SettingsRow", "{0}   ·   {1}"), Caption, PendingSettings.*Member ? On : Off);
            }), FOnClicked::CreateLambda([this, Member]()
            {
                PendingSettings.*Member = !(PendingSettings.*Member);
                MenuNotice = FText::GetEmpty();
                return FReply::Handled();
            }));
        };
        AddGroup(LOCTEXT("GameplayGroup", "Gameplay"));
        AddToggle(LOCTEXT("LiveMap", "Live Map"), &FSettings::bLiveMap, EnabledName(true), EnabledName(false));
        AddGroup(LOCTEXT("ControlsGroup", "Controls"));
        AddSlider(LOCTEXT("CameraSensitivity", "Camera Sensitivity"), &FSettings::LookSensitivity, 0.25f, 2.0f, 0.05f, false);
        AddGroup(LOCTEXT("AudioGroup", "Audio"));
        AddSlider(LOCTEXT("MasterVolume", "Master Volume"), &FSettings::MasterVolume, 0.0f, 1.0f, 0.01f, true);
        AddSlider(LOCTEXT("DialogueVolume", "Dialogue Volume"), &FSettings::DialogueVolume, 0.0f, 1.0f, 0.01f, true);
        AddGroup(LOCTEXT("DisplayGroup", "Display"));
        if (FPlatformProperties::SupportsWindowedMode())
        {
            AddToggle(LOCTEXT("WindowMode", "Window Mode"), &FSettings::bFullscreen,
                LOCTEXT("Fullscreen", "Fullscreen"), LOCTEXT("Windowed", "Windowed"));
        }
        AddButton(*Content, TAttribute<FText>::CreateLambda([this]()
        {
            return FText::Format(LOCTEXT("GraphicsQuality", "Graphics Quality   ·   {0}"), QualityName(PendingSettings.GraphicsQuality));
        }), FOnClicked::CreateLambda([this]()
        {
            PendingSettings.GraphicsQuality = (PendingSettings.GraphicsQuality + 1) % (MaxGraphicsQuality + 1);
            MenuNotice = FText::GetEmpty();
            return FReply::Handled();
        }));
        AddToggle(LOCTEXT("VSync", "VSync"), &FSettings::bVSync, EnabledName(true), EnabledName(false));
        AddGroup(LOCTEXT("AccessibilityGroup", "Accessibility"));
        AddToggle(LOCTEXT("Subtitles", "Subtitles"), &FSettings::bSubtitles, EnabledName(true), EnabledName(false));
        AddToggle(LOCTEXT("SpeakerNames", "Speaker Names"), &FSettings::bSpeakerNames, EnabledName(true), EnabledName(false));
        AddToggle(LOCTEXT("SubtitleSize", "Subtitle Size"), &FSettings::bLargeSubtitles,
            LOCTEXT("Large", "Large"), LOCTEXT("Standard", "Standard"));
    }
    else if (Page == EMenuPage::Credits)
    {
        AddText(LOCTEXT("CreditsTitle", "Credits"), 34, Ivory);
        AddText(LOCTEXT("CreditsDeveloper", "Aamchi Mumbai Game\nSutharLabs"), 21, Gold);
        AddText(GameCopyright, 15, Muted);
        AddText(LOCTEXT("CreditsUnrealTrademark", "Aamchi Mumbai Game uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere."), 16, Ivory);
        AddText(LOCTEXT("CreditsUnrealCopyright", "Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved."), 16, Ivory);
        AddText(LOCTEXT("CreditsMap", "Map data: OpenStreetMap contributors, ODbL 1.0."), 17, Ivory);
        AddText(LOCTEXT("CreditsVehicles", "Drivable CC BY 4.0 vehicles include Hindustan Ambassador (rSquare), Tata Nano (BumpkinCZ), Mahindra Thar 4x4 (MB_Mahesh), Vintage Bicycle (VladNeko), and Auto-Rickshaw (Bhushan). Adapted for scale, wheel and fork pivots, and driving."), 15, Ivory);
        AddText(LOCTEXT("CreditsOriginalVehicles", "Original SutharLabs vehicles include WagonR Taxi, Bajaj RE v1 & Deluxe v2, Cargo Auto-Rickshaw, Tata Ace Gold, Maruti Ertiga Tour M, BEST Classic, Double-Decker & Electric AC Buses."), 15, Ivory);
        AddText(LOCTEXT("CreditsSources", "Full vehicle attribution, source links and modifications are listed in Notices/THIRD_PARTY.md. The Notices folder also contains sound, motion and license texts."), 16, Muted);
    }
    if (Page != EMenuPage::Main && Page != EMenuPage::ConfirmNewGame && Page != EMenuPage::Settings && Page != EMenuPage::Help)
    {
        AddButton(*Content, LOCTEXT("BackButton", "Back"), PageAction(EMenuPage::Main));
    }

    const TSharedRef<SScrollBox> Scroll = SNew(SScrollBox)
        .ScrollWhenFocusChanges(EScrollWhenFocusChanges::InstantScroll)
        .NavigationScrollPadding(10.0f)
        + SScrollBox::Slot()[Content];
    TSharedRef<SWidget> Panel = Scroll;
    if (Page == EMenuPage::Help)
    {
        EControlGuidePage InitialGuide = IsValid(Cast<ARanwarVehicle>(GetPawn())) ? EControlGuidePage::Driving : EControlGuidePage::OnFoot;
        bool bGamepad = false;
#if WITH_DEV_AUTOMATION_TESTS
        if (FParse::Param(FCommandLine::Get(), TEXT("RanwarControlsPreview")))
        {
            bGamepad = FParse::Param(FCommandLine::Get(), TEXT("RanwarControlsGamepad"));
            FString Tab;
            if (FParse::Value(FCommandLine::Get(), TEXT("RanwarControlsPage="), Tab))
            {
                if (Tab.Equals(TEXT("Driving"), ESearchCase::IgnoreCase)) { InitialGuide = EControlGuidePage::Driving; }
                if (Tab.Equals(TEXT("Menus"), ESearchCase::IgnoreCase)) { InitialGuide = EControlGuidePage::Menus; }
            }
        }
#endif
        const TSharedRef<SRanwarControlGuide> Guide = SNew(SRanwarControlGuide)
            .PlayerInput(PlayerInput)
            .Gamepad(bGamepad)
            .InitialPage(InitialGuide)
            .OnBack(PageAction(EMenuPage::Main));
        FirstFocus = Guide->GetInitialFocus();
        Panel = Guide;
    }
    else if (Page == EMenuPage::Settings)
    {
        TSharedRef<SHorizontalBox> SettingsIdentity = SNew(SHorizontalBox);
        if (TitleMark)
        {
            SettingsIdentity->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
            [
                SNew(SBox).WidthOverride(28.0f).HeightOverride(28.0f)
                [SNew(SImage).Image(&TitleMarkBrush).Visibility(EVisibility::HitTestInvisible)]
            ];
        }
        SettingsIdentity->AddSlot().AutoWidth().VAlign(VAlign_Center)
        [MenuText(LOCTEXT("SettingsGameName", "AAMCHI MUMBAI GAME"), 15, Gold, false)];
        const TSharedRef<SWrapBox> Shortcuts = SNew(SWrapBox)
            .PreferredSize(660.0f)
            .UseAllottedSize(true)
            .InnerSlotPadding(FVector2D(6.0f, 6.0f));
        for (const auto& Section : SettingsSections)
        {
            Shortcuts->AddSlot()
            [
                SNew(SButton).ContentPadding(FMargin(8, 6)).ButtonStyle(&MenuButtonStyle(false))
                .OnClicked_Lambda([WeakScroll = TWeakPtr<SScrollBox>(Scroll), Anchor = TWeakPtr<SWidget>(Section.Value)]()
                {
                    if (const TSharedPtr<SScrollBox> ActiveScroll = WeakScroll.Pin())
                    {
                        ActiveScroll->ScrollDescendantIntoView(Anchor.Pin(), true, EDescendantScrollDestination::TopOrLeft);
                    }
                    return FReply::Handled();
                })
                [
                    MenuText(Section.Key, 16, Ivory, false)
                ]
            ];
        }
        Panel = SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)[SettingsIdentity]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 13)[MenuText(LOCTEXT("SettingsTitle", "Settings"), 40, Ivory)]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 9)[Shortcuts]
            + SVerticalBox::Slot().FillHeight(1.0f)[Scroll]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 3)
            [
                SNew(SBox).MinDesiredHeight(22.0f)
                [
                    MenuText(TAttribute<FText>::CreateLambda([this]() { return MenuNotice; }), 16, Gold)
                ]
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
                [
                    MakeButton(LOCTEXT("ApplySettingsButton", "Apply Settings"),
                        FOnClicked::CreateUObject(this, &ARanwarPlayerController::ApplyPendingSettings), true)
                ]
                + SHorizontalBox::Slot().AutoWidth()
                [
                    MakeButton(LOCTEXT("BackButton", "Back"), PageAction(EMenuPage::Main), false)
                ]
            ];
    }

    TSharedRef<SOverlay> Layout = SNew(SOverlay).Clipping(EWidgetClipping::ClipToBounds);
    if (bIllustrated)
    {
        Layout->AddSlot()
        [
            SNew(SScaleBox).Stretch(EStretch::ScaleToFill).Clipping(EWidgetClipping::ClipToBounds)
            [
                SNew(SImage).Image(&TitleBackdropBrush).Visibility(EVisibility::HitTestInvisible)
            ]
        ];
    }
    else
    {
        Layout->AddSlot()[SNew(SBorder).BorderImage(&Backdrop).Padding(0)];
    }
    const auto ViewportSize = [WeakViewport = TWeakObjectPtr<UGameViewportClient>(Viewport)]()
    {
        FVector2D Size(1280.0, 720.0);
        if (const UGameViewportClient* ActiveViewport = WeakViewport.Get())
        {
            ActiveViewport->GetViewportSize(Size);
        }
        return Size;
    };
    const bool bUseArtMargin = bIllustrated && Page == EMenuPage::Main;
    const float PanelWidth = Page == EMenuPage::Help ? 930.0f : (Page == EMenuPage::Settings ? 705.0f : 465.0f);
    const float LeftMargin = Page == EMenuPage::Settings ? 76.0f : 48.0f;
    const TSharedRef<SBox> FramedPanel = SNew(SBox).WidthOverride(PanelWidth)
    [
        SNew(SBorder).BorderImage(bUseArtMargin ? FCoreStyle::Get().GetBrush("NoBrush") : &PanelBackground)
        .Padding(bUseArtMargin ? 0.0f : 18.0f)[Panel]
    ];
    TSharedRef<SWidget> SizedPanel = FramedPanel;
    if (Page == EMenuPage::Help)
    {
        constexpr float MinimumGuideScale = 0.72f;
        const auto LayerScale = [ViewportSize]()
        {
            const FVector2D Size = ViewportSize();
            return FMath::Max(0.01f, GetDefault<UUserInterfaceSettings>()->GetDPIScaleBasedOnSize(
                FIntPoint(FMath::RoundToInt(Size.X), FMath::RoundToInt(Size.Y))));
        };
        FramedPanel->SetHeightOverride(TAttribute<FOptionalSize>::CreateLambda([ViewportSize, LayerScale]()
        {
            const float Height = (static_cast<float>(ViewportSize().Y) - 54.0f) / FMath::Max(MinimumGuideScale, LayerScale());
            return FOptionalSize(FMath::Clamp(Height, 150.0f, 760.0f));
        }));
        SizedPanel = SNew(SDPIScaler)
        .DPIScale_Lambda([LayerScale]() { return FMath::Max(1.0f, MinimumGuideScale / LayerScale()); })
        [
            FramedPanel
        ];
    }
    else
    {
        FramedPanel->SetMaxDesiredHeight(TAttribute<FOptionalSize>::CreateLambda([ViewportSize]()
        {
            return FOptionalSize(FMath::Max(150.0f, static_cast<float>(ViewportSize().Y) - 50.0f));
        }));
    }
    Layout->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(FMargin(LeftMargin, 22, 24, 22))
    [
        SNew(SScaleBox).Stretch(EStretch::ScaleToFitX).StretchDirection(EStretchDirection::DownOnly)[SizedPanel]
    ];

    return PresentMenu(*Viewport, Layout, FirstFocus);
}

FReply ARanwarPlayerController::ToggleMapFocus()
{
    bFocusRanwar = !bFocusRanwar;
    return ShowMenu(EMenuPage::Map);
}

FReply ARanwarPlayerController::ShowMapPage(UGameViewportClient& Viewport)
{
    const APawn* LocalPawn = GetPawn();
    const ARanwarTraffic* Traffic = MapTraffic.Get();
    const bool bCanFocus = Traffic && LocalPawn;
    const bool bFocused = bFocusRanwar && bCanFocus;
    TOptional<FVector> Objective;
    if (const ARanwarRoute* Route = GetRoute())
    {
        FVector Destination;
        if (Route->GetWaypoint(Destination))
        {
            Objective = Destination;
        }
    }
    const TSharedRef<SWidget> Map = bFocused
        ? RanwarMap::BuildWidget(*Traffic, LocalPawn->GetActorLocation(), LocalPawn->GetActorForwardVector(), Objective)
        : RanwarMap::BuildCityWidget();
    const TSharedRef<SButton> ZoomButton = SNew(SButton)
        .IsEnabled(bCanFocus)
        .ButtonStyle(&MenuButtonStyle(true))
        .ContentPadding(FMargin(15.0f, 9.0f))
        .OnClicked(FOnClicked::CreateUObject(this, &ARanwarPlayerController::ToggleMapFocus))
        [MenuText(bFocused ? LOCTEXT("AtlasZoomOut", "Show Mumbai") : LOCTEXT("AtlasZoomIn", "Focus Ranwar"), 17, ButtonInk, false)];
    const TSharedRef<SButton> CloseButton = SNew(SButton)
        .ButtonStyle(&MenuButtonStyle(false))
        .ContentPadding(FMargin(15.0f, 9.0f))
        .OnClicked_Lambda([this]() { HandleMenuBack(); return FReply::Handled(); })
        [MenuText(LOCTEXT("AtlasClose", "Close"), 17, Ivory, false)];
    TSharedRef<SHorizontalBox> Legend = SNew(SHorizontalBox);
    const auto AddLegend = [&Legend](const FText& Text, const FLinearColor& Color)
    {
        Legend->AddSlot().AutoWidth().Padding(0.0f, 0.0f, 20.0f, 0.0f)
        [MenuText(Text, 14, Color, false)];
    };
    if (bFocused)
    {
        AddLegend(LOCTEXT("AtlasPlayer", "▲ You"), Gold);
        AddLegend(LOCTEXT("AtlasRoads", "Roads"), FLinearColor(0.52f, 0.63f, 0.72f));
        AddLegend(LOCTEXT("AtlasContextStreets", "Mapped streets"), FLinearColor(0.36f, 0.45f, 0.54f));
        AddLegend(LOCTEXT("AtlasFootway", "Nagrana footway"), FLinearColor(0.38f, 0.77f, 0.67f));
        if (Objective.IsSet())
        {
            AddLegend(LOCTEXT("AtlasObjective", "◇ Objective"), FLinearColor(1.0f, 0.45f, 0.19f));
        }
    }
    else
    {
        AddLegend(LOCTEXT("AtlasPlayable", "◇ Playable · Ranwar / Hill Road"), Gold);
        AddLegend(LOCTEXT("AtlasPending", "■ TBD areas"), Muted);
    }
    const TSharedRef<SWidget> Layout = SNew(SBorder)
        .BorderImage(&MapBackground)
        .Padding(FMargin(28.0f, 18.0f, 28.0f, 16.0f))
        .Clipping(EWidgetClipping::ClipToBounds)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0.0f, 0.0f, 0.0f, 9.0f)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
                [MenuText(bFocused ? LOCTEXT("AtlasDistrict", "Ranwar / Hill Road") : LOCTEXT("AtlasCity", "Mumbai"), 34, Ivory, false)]
                + SHorizontalBox::Slot().AutoWidth().Padding(0.0f, 0.0f, 10.0f, 0.0f)[ZoomButton]
                + SHorizontalBox::Slot().AutoWidth()[CloseButton]
            ]
            + SVerticalBox::Slot().FillHeight(1.0f)
            [SNew(SBorder).BorderImage(&Backdrop).Padding(0.0f).Clipping(EWidgetClipping::ClipToBounds)[Map]]
            + SVerticalBox::Slot().AutoHeight().Padding(0.0f, 11.0f, 0.0f, 0.0f)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.0f)[Legend]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [MenuText(LOCTEXT("AtlasAttribution", "© OpenStreetMap contributors · ODbL   |   Wards: BMC / OpenCity"), 12, Muted, false)]
            ]
        ];
    return PresentMenu(Viewport, Layout, bCanFocus ? ZoomButton : CloseButton);
}

FReply ARanwarPlayerController::PresentMenu(UGameViewportClient& Viewport, const TSharedRef<SWidget>& Layout,
    const TSharedPtr<SWidget>& FirstFocus)
{
    FSimpleDelegate MapShortcut;
    if (bStartedPlaying && (CurrentPage == EMenuPage::Main || CurrentPage == EMenuPage::Map))
    {
        MapShortcut = FSimpleDelegate::CreateUObject(this, &ARanwarPlayerController::HandleMapShortcut);
    }
    MenuWidget = SNew(SRanwarMenuRoot)
        .OnBack(FSimpleDelegate::CreateUObject(this, &ARanwarPlayerController::HandleMenuBack))
        .OnMap(MapShortcut)
        [
            Layout
        ];

    MenuViewport = &Viewport;
    Viewport.AddViewportWidgetContent(MenuWidget.ToSharedRef(), 50);

    bShowMouseCursor = true;
    FInputModeUIOnly InputMode;
    InputMode.SetWidgetToFocus(FirstFocus);
    InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(InputMode);
    return FReply::Handled();
}

FReply ARanwarPlayerController::StartOrResume()
{
    bStartedPlaying = true;
    bHasEnteredGameplay = true;
    bCanResumeSession = true;
    RemoveMenuWidget();
    if (bPausedByMenu)
    {
        SetPause(false);
        bPausedByMenu = false;
    }
    SetIgnoreMoveInput(false);
    SetIgnoreLookInput(false);
    bShowMouseCursor = false;
    SetInputMode(FInputModeGameOnly());
    return FReply::Handled();
}

FReply ARanwarPlayerController::StartNewGame()
{
    const ARanwarRoute* Route = GetRoute();
    if (bCanResumeSession || (Route && Route->HasSavedProgress()))
    {
        return ShowMenu(EMenuPage::ConfirmNewGame);
    }
    return bHasEnteredGameplay ? ConfirmNewGame() : StartOrResume();
}

FReply ARanwarPlayerController::ConfirmNewGame()
{
    ARanwarRoute* Route = GetRoute();
    if (!Route || !Route->ResetProgress())
    {
        MenuNotice = LOCTEXT("RestartFailed", "Starting over could not be saved. Your current progress is still available.");
        return FReply::Handled();
    }

    const FName Map(*UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName()));
    UGameplayStatics::OpenLevel(this, Map, true, FreshGameOption);
    return FReply::Handled();
}

FReply ARanwarPlayerController::ReturnToMainMenu()
{
    bCanResumeSession |= bStartedPlaying;
    bStartedPlaying = false;
    return ShowMenu(EMenuPage::Main);
}

FReply ARanwarPlayerController::AbandonJob()
{
    if (ARanwarRoute* Route = GetRoute())
    {
        Route->AbandonJob();
    }
    return StartOrResume();
}

FReply ARanwarPlayerController::ApplyPendingSettings()
{
    Settings = PendingSettings;
    ApplyMasterVolume();
    if (ARanwarRoute* Route = GetRoute())
    {
        Route->SetDialogueVolume(Settings.DialogueVolume);
    }
    if (UGameUserSettings* Video = UGameUserSettings::GetGameUserSettings())
    {
        const EWindowMode::Type DesiredMode = Settings.bFullscreen ? EWindowMode::WindowedFullscreen : EWindowMode::Windowed;
        const bool bWindowModeChanged = FPlatformProperties::SupportsWindowedMode() && Video->GetFullscreenMode() != DesiredMode;
        if (bWindowModeChanged)
        {
            Video->SetFullscreenMode(DesiredMode);
            Video->ApplyResolutionSettings(false);
            Video->ConfirmVideoMode();
        }
        Video->SetVSyncEnabled(Settings.bVSync);
        Video->SetOverallScalabilityLevel(Settings.GraphicsQuality);
        Video->ApplyNonResolutionSettings();
        Video->SaveSettings();
    }
    SavePreferences();
    MenuNotice = LOCTEXT("SettingsSaved", "Settings saved.");
    return FReply::Handled();
}

FReply ARanwarPlayerController::SelectProfile(int32 Index)
{
    if (!ProfileNames.IsValidIndex(Index))
    {
        return FReply::Unhandled();
    }
    if (ActiveProfile != Index + 1)
    {
        bCanResumeSession = false;
    }
    ActiveProfile = Index + 1;
    RanwarProfiles::Save(ProfileNames, ActiveProfile);
    if (ARanwarRoute* Route = GetRoute())
    {
        Route->SelectProfile(ActiveProfile);
    }
    MenuNotice = LOCTEXT("ProfileSelected", "Profile selected.");
    return ShowMenu(EMenuPage::Profiles);
}

FReply ARanwarPlayerController::EditProfile(bool bCreate)
{
    if (!ProfileNameInput || !ProfileNames.IsValidIndex(ActiveProfile - 1))
    {
        return FReply::Unhandled();
    }
    const FString NewName = RanwarProfiles::NormalizeName(ProfileNameInput->GetText().ToString());
    if (NewName.IsEmpty())
    {
        MenuNotice = LOCTEXT("ProfileNameInvalid", "Enter a name up to 32 characters.");
        return FReply::Handled();
    }
    const int32 ExistingIndex = ProfileNames.IndexOfByPredicate([&NewName](const FString& Existing)
    {
        return Existing.Equals(NewName, ESearchCase::IgnoreCase);
    });
    if (ExistingIndex != INDEX_NONE && (bCreate || ExistingIndex != ActiveProfile - 1))
    {
        MenuNotice = LOCTEXT("ProfileNameDuplicate", "A profile already uses that name.");
        return FReply::Handled();
    }
    if (bCreate)
    {
        if (ProfileNames.Num() >= RanwarProfiles::MaxProfiles)
        {
            return FReply::Handled();
        }
        SelectProfile(ProfileNames.Add(NewName));
        MenuNotice = LOCTEXT("ProfileCreated", "Profile created.");
    }
    else
    {
        ProfileNames[ActiveProfile - 1] = NewName;
        RanwarProfiles::Save(ProfileNames, ActiveProfile);
        MenuNotice = LOCTEXT("ProfileRenamed", "Profile renamed.");
        ShowMenu(EMenuPage::Profiles);
    }
    return FReply::Handled();
}

FReply ARanwarPlayerController::QuitGame()
{
    UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
    return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE

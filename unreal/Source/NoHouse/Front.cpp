#include "Front.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformApplicationMisc.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "Internationalization/Culture.h"
#include "Internationalization/Internationalization.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "NoHouse.h"
#include "NoHouseMode.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Rendering/DrawElements.h"
#include "Scalability.h"
#include "Styling/SlateTypes.h"
#include "Table.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "Words.h"

using NoHouseCore::B;
using NoHouseCore::N;
using NoHouseCore::S;
using Words::Str;
using Words::T;

/** The regulars at the table behind the menu. */
struct FFront::FIdle
{
	TUniquePtr<FTable> Table;
	double Next = 3;
	FScript Script;
};

namespace
{
	/** Darker on the left, where the menu is, than on the right. */
	class SShade : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SShade) : _Right(0.0f) {}
			SLATE_ARGUMENT(float, Right)
		SLATE_END_ARGS()
		void Construct(const FArguments& In) { Right = In._Right; SetVisibility(EVisibility::HitTestInvisible); }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1, 1); }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
		{
			const FVector2f Big(G.GetLocalSize());
			const FLinearColor Ink = Look::C(0.01f, 0.006f, 0.005f);
			TArray<FSlateGradientStop> Stops;
			Stops.Add(FSlateGradientStop(FVector2f(0, 0), Look::Fade(Ink, 0.94f)));
			Stops.Add(FSlateGradientStop(FVector2f(Big.X * 0.72f, 0), Look::Fade(Ink, Right)));
			Stops.Add(FSlateGradientStop(FVector2f(Big.X, 0), Look::Fade(Ink, Right)));
			FSlateDrawElement::MakeGradient(Out, Layer, G.ToPaintGeometry(), MoveTemp(Stops), Orient_Vertical, ESlateDrawEffect::None);
			return Layer + 1;
		}

	private:
		float Right = 0;
	};

	const FButtonStyle& Bare()
	{
		static const FButtonStyle Style = FButtonStyle().SetNormal(*Look::Nothing()).SetHovered(*Look::Nothing()).SetPressed(*Look::Nothing()).SetDisabled(*Look::Nothing()).SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
		return Style;
	}

	const FEditableTextBoxStyle& EntryStyle()
	{
		static const FEditableTextBoxStyle Style = [] {
			const FSlateBrush& Plain = *Look::Box(Look::C(0, 0, 0, 0.55f), Look::Fade(Look::Brass, 0.35f), 1);
			const FSlateBrush& Lit = *Look::Box(Look::C(0, 0, 0, 0.75f), Look::Brass, 1);
			FEditableTextBoxStyle E;
			E.SetBackgroundImageNormal(Plain).SetBackgroundImageHovered(Lit).SetBackgroundImageFocused(Lit).SetBackgroundImageReadOnly(Plain);
			E.SetPadding(FMargin(14, 6)).SetForegroundColor(Look::Cream).SetFocusedForegroundColor(Look::Cream).SetBackgroundColor(FLinearColor::White);
			E.SetTextStyle(FTextBlockStyle().SetFont(Look::Font(26)).SetColorAndOpacity(Look::Cream).SetSelectedBackgroundColor(Look::Fade(Look::Brass, 0.4f)));
			return E;
		}();
		return Style;
	}

	const FSliderStyle& SlideStyle()
	{
		static const FSliderStyle Style = [] {
			FSlateRoundedBoxBrush Thumb(Look::Brass, 4.0f, FVector2f(14, 26));
			const FSlateBrush& Bar = *Look::Box(Look::C(0, 0, 0, 0.6f), Look::Fade(Look::Brass, 0.35f), 1);
			return FSliderStyle().SetNormalBarImage(Bar).SetHoveredBarImage(Bar).SetDisabledBarImage(Bar).SetNormalThumbImage(Thumb).SetHoveredThumbImage(Thumb).SetDisabledThumbImage(Thumb).SetBarThickness(8);
		}();
		return Style;
	}

	void Console(const TCHAR* Name, float V)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name)) C->Set(V, ECVF_SetByGameSetting);
	}

	const int32 RaiseSteps[] = {4, 8, 15, 0};
}

// ---------------------------------------------------------------- start and end

FFront::FFront(UWorld* InWorld, ANoHousePawn* InPawn) : World(InWorld), Pawn(InPawn), Sound(InWorld) {}

void FFront::Start()
{
	Words::bChinese = Prefs::Yes(TEXT("zh"), FInternationalization::Get().GetDefaultLanguage()->GetTwoLetterISOLanguageName() == TEXT("zh"));
	Who = Prefs::Str(TEXT("who"), TEXT("cat"));
	if (!FPuppet::Kinds().Contains(Who)) Who = TEXT("cat");
	Foes = FMath::Clamp(int32(Prefs::Num(TEXT("foes"), 3)), 1, 5);
	Every = int32(Prefs::Num(TEXT("every"), 8));
	bShort = Prefs::Yes(TEXT("short"), false);
	Sens = Prefs::Num(TEXT("sens"), 0.4);
	Scene = FMath::Clamp(int32(Prefs::Num(TEXT("scene"), 0)), 0, 3);
	FTable::Tempo = 1.7 / FMath::Clamp(Prefs::Num(TEXT("speed"), 1), 0.5, 2.0);
	Quality();
	FullScreen(Prefs::Yes(TEXT("fullscreen"), true));
	Parts::Use(FStage::Stand(World.Get()));
	Levels();

	const auto Scale = [this] { return Root && Root->GetCachedGeometry().GetLocalSize().Y > 10 ? float(Root->GetCachedGeometry().GetLocalSize().Y / 900) : 1.0f; };
	SAssignNew(Root, SOverlay)
		+ SOverlay::Slot()[SAssignNew(HudView, SHudView)]
		+ SOverlay::Slot()[SNew(SDPIScaler).DPIScale_Lambda(Scale)[SAssignNew(Paper, SBox)]]
		+ SOverlay::Slot()[SNew(SBorder).Visibility(EVisibility::HitTestInvisible).BorderImage(Look::White()).BorderBackgroundColor_Lambda([this] { return FSlateColor(FLinearColor(0, 0, 0, Curtain)); })]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[SNew(SDPIScaler).DPIScale_Lambda(Scale)[SNew(STextBlock).Font(Look::Font(30)).ColorAndOpacity(Look::Dim)
			.Text_Lambda([] { return FText::FromString(T(TEXT("loading"))); })
			.Visibility_Lambda([this] { return Curtain >= 1 && Behind && !Awaited.IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Hidden; })]];
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->AddViewportWidgetContent(Root.ToSharedRef(), 5);

	SetScene(Scene);
	LookForUpdate();
	if (Updater) { Gate(); return; }
	Title();
}

FFront::~FFront()
{
	LeaveTable();
	Idle.Reset();
	HangUp(true);
	if (GEngine && GEngine->GameViewport && Root) GEngine->GameViewport->RemoveViewportWidgetContent(Root.ToSharedRef());
	if (AActor* A = Parts::Holder()) A->Destroy();
	Parts::Use(nullptr);
}

void FFront::SetScene(int32 I)
{
	const FString Name = FStage::Names()[FMath::Clamp(I, 0, FStage::Names().Num() - 1)];
	if (Stage.Name == Name) return;
	if (!Stage.Build(World.Get(), Name)) UE_LOG(LogNoHouse, Error, TEXT("No scene called %s"), *Name);
	Sound.Scene(Name);
	// The dealer behind the menu changes clothes with the place.
	if (Idle)
	{
		Idle.Reset();
		Extras();
	}
}

void FFront::Dark(FAct Then, int32 Which)
{
	Awaited = FStage::Names().IsValidIndex(Which) ? FStage::Names()[Which] : FString();
	if (!Awaited.IsEmpty()) FStage::Fetch(Awaited);
	Behind = MoveTemp(Then);
	CurtainTo = 1;
}

void FFront::Tick(double Dt)
{
	Time += Dt;
	const TArray<FAct> Now = MoveTemp(Todo);
	Todo.Reset();
	for (const FAct& A : Now) A();

	Curtain = FMath::FInterpConstantTo(Curtain, CurtainTo, FMath::Min(Dt, 0.05), CurtainTo > Curtain ? 2.8f : 1.3f);
	// The other scenes are loaded one by one while the menu is up, so that nobody has to wait for them later.
	if (Time > 4)
	{
		static const TArray<FString> All = [] {
			// The people first: whoever sits down next is one of them.
			TArray<FString> A;
			for (const FString& K : FPuppet::Kinds()) A.Add(TEXT("people_") + K);
			for (const FString& S : FStage::Names()) A.Add(TEXT("people_fox") + S);
			A.Append(FStage::Names());
			return A;
		}();
		for (const FString& S : All)
		{
			if (S == Stage.Name) continue;
			FStage::Fetch(S);
			if (!FStage::Ready(S)) break;
		}
	}
	if (Curtain >= 1 && Behind && !Awaited.IsEmpty() && !FStage::Ready(Awaited)) {}
	else if (Curtain >= 1 && Behind)
	{
		const FAct A = MoveTemp(Behind);
		Behind = nullptr;
		CurtainTo = 0;
		A();
	}
	else if (Curtain >= 1 && CurtainTo >= 1) CurtainTo = 0;

	if (Net && !Game) RoomNews();
	if (Finder) LobbyNews();
	UpdateNews();

	APlayerController* Player = Pawn.IsValid() ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
	if (Player && Seated() != bSeatedWas)
	{
		bSeatedWas = Seated();
		Player->SetShowMouseCursor(!bSeatedWas);
		if (bSeatedWas) Player->SetInputMode(FInputModeGameOnly());
		else
		{
			FInputModeGameAndUI Both;
			Both.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			Both.SetHideCursorDuringCapture(false);
			Player->SetInputMode(Both);
		}
	}

	FVector2D View(1600, 900);
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(View);
	const double Aspect = View.Y > 1 ? View.X / View.Y : 16.0 / 9.0;
	FEye Eye;
	if (Game)
	{
		Game->Hud.bPaused = bPage;
		Game->Tick(Dt, Aspect);
		Eye = Game->Eye;
	}
	else
	{
		Eye.At = FVector(1.42 + FMath::Sin(Time * 0.11) * 0.10, 1.42 + FMath::Sin(Time * 0.17) * 0.02, 1.72);
		const FVector To = FVector(-0.98, 1.13, -0.3) - Eye.At;
		Eye.Yaw = FMath::Atan2(-To.X, -To.Z);
		Eye.Pitch = FMath::Atan2(To.Y, FMath::Sqrt(To.X * To.X + To.Z * To.Z));
		Eye.Fov = 46;
		// On the dealer, with the wall behind a little soft.
		Eye.Focus = 3.1;
		Eye.Stop = 2.2;
	}
	if (Idle)
	{
		Idle->Script.Tick(Dt);
		Idle->Table->Eye = Eye.At;
		if ((Idle->Next -= Dt) < 0)
		{
			Idle->Next = FMath::FRandRange(3.0, 7.0);
			const int32 I = 1 + FMath::RandHelper(3);
			if (I != Idle->Table->Active && FMath::FRand() < 0.45) Idle->Table->Gesture(I, FHud::What()[FMath::RandHelper(8)]);
		}
		Idle->Table->Tick(Dt);
	}
	HudView->Hud = Game ? &Game->Hud : nullptr;

	if (Pawn.IsValid())
	{
		if (Fixed) Pawn->Show(Fixed->Eye, Fixed->Look, Fixed->Fov, Aspect, Stage.Exposure);
		else
		{
			FRotator Look = ToUnreal(Eye.Axes() * FVector(0, 0, -1)).Rotation();
			Look.Roll = -FMath::RadiansToDegrees(Eye.Roll);
			Pawn->Show(ToUnreal(Eye.At), Look, Eye.Fov, Aspect, Stage.Exposure);
			Pawn->Lens(Eye.Focus * 100, Eye.Stop, Game ? Stage.Drama : 0);
		}
		Stage.Tick(Dt, Pawn->GetActorLocation());
	}
	Sound.Tick(Dt);
}

// ---------------------------------------------------------------- input

bool FFront::Key(const FKey& K, bool bDown, bool bRepeat)
{
	if (bDown && !bRepeat && K == EKeys::F11)
	{
		const bool bOn = !Prefs::Yes(TEXT("fullscreen"), true);
		Prefs::Set(TEXT("fullscreen"), bOn);
		FullScreen(bOn);
		return true;
	}
	if (bDown && !bRepeat && K == EKeys::Escape && Game && !Game->bOver && Game->Hud.bShow && !Behind)
	{
		Todo.Add([this] { bPage ? ClearPage() : Pause(); });
		return true;
	}
	return Seated() && Game->Hud.Key(K, bDown, bRepeat);
}

void FFront::Mouse(const FVector2D& By) { if (Seated()) Game->Mouse(By, Sens); }

bool FFront::Wheel(double Clicks, bool bShift)
{
	if (!Seated()) return false;
	Game->Hud.Wheel(Clicks, bShift);
	return true;
}

// ---------------------------------------------------------------- pieces of a page

TSharedRef<SVerticalBox> FFront::Page(float Right)
{
	if (Finder)
	{
		NoHouseCore::Ask(TEXT("close"), {{TEXT("id"), N(Finder)}});
		Finder = 0;
	}
	Parts_.Reset();
	bHosting = bGuest = bGate = false;
	bPage = true;
	const TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
	Paper->SetContent(SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SShade).Right(Right)]
		+ SOverlay::Slot().Padding(96, 30, 0, 30).HAlign(HAlign_Left).VAlign(VAlign_Center)[V]);
	return V;
}

void FFront::ClearPage()
{
	Parts_.Reset();
	bPage = bHosting = bGuest = false;
	Paper->SetContent(SNullWidget::NullWidget);
}

void FFront::Add(const TSharedRef<SVerticalBox>& To, const TSharedRef<SWidget>& What, float Gap) const
{
	To->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 0, 0, Gap)[What];
}

TSharedRef<SWidget> FFront::Row(const TArray<TSharedRef<SWidget>>& What, float Gap) const
{
	const TSharedRef<SHorizontalBox> H = SNew(SHorizontalBox);
	for (const TSharedRef<SWidget>& W : What) H->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, Gap, 0)[W];
	return H;
}

TSharedRef<SWidget> FFront::Label(const FString& Text, float Size, const FLinearColor& Colour, Look::EFace Face, float Width) const
{
	const TSharedRef<STextBlock> L = SNew(STextBlock).Text(FText::FromString(Text)).Font(Look::Font(Size, Face)).ColorAndOpacity(Colour);
	if (Width <= 0) return L;
	return SNew(SBox).WidthOverride(Width)[L];
}

TSharedRef<SWidget> FFront::Head(const FString& Key) const { return Label(T(Key), 44, Look::Brass, Words::bChinese ? Look::EFace::Plain : Look::EFace::Show); }

TSharedRef<SWidget> FFront::Button(const FString& Text, FAct Act, float Size, float Width, bool bRed, TFunction<bool()> Chosen, TFunction<bool()> Enabled, const FString& Picture, FVector2D Cell)
{
	const TSharedRef<SButton> Q = SNew(SButton).ButtonStyle(&Bare()).ContentPadding(FMargin(0)).IsFocusable(false)
		.IsEnabled_Lambda([Enabled] { return !Enabled || Enabled(); })
		.OnHovered_Lambda([this] { Sound.Play(TEXT("hover"), -6); })
		.OnClicked_Lambda([this, Act] {
			Sound.Play(TEXT("click"), -4);
			Todo.Add(Act);
			return FReply::Handled();
		});
	const TWeakPtr<SButton> W = Q;
	const auto Brush = [W, bRed, Chosen]() -> const FSlateBrush* {
		const TSharedPtr<SButton> P = W.Pin();
		const bool bOver = P && P->IsHovered(), bOn = P && P->IsEnabled();
		if (!bOn) return Look::Box(Look::C(0.05f, 0.035f, 0.028f, 0.5f), Look::Fade(Look::Brass, 0.12f), 1);
		if (bRed) return bOver ? Look::Box(Look::C(0.56f, 0.11f, 0.07f), Look::Brass, 2) : Look::Box(Look::C(0.40f, 0.075f, 0.05f, 0.95f), Look::Brass, 1);
		if (Chosen && Chosen()) return Look::Box(Look::C(0.30f, 0.18f, 0.07f, 0.95f), Look::Brass, 2);
		return bOver ? Look::Box(Look::C(0.16f, 0.09f, 0.05f, 0.92f), Look::Brass, 1) : Look::Box(Look::C(0.05f, 0.035f, 0.028f, 0.82f), Look::Fade(Look::Brass, 0.35f), 1);
	};
	TSharedRef<SWidget> Inside = SNullWidget::NullWidget;
	if (!Picture.IsEmpty()) Inside = SNew(SBox).WidthOverride(Cell.X).HeightOverride(Cell.Y)[SNew(SImage).Image(Look::Portrait(Picture))];
	else
	{
		Inside = SNew(SBox).MinDesiredWidth(FMath::Max(0.0f, Width - 36)).HAlign(bRed || Width == 0 ? HAlign_Center : HAlign_Left)[
			SNew(STextBlock).Text(FText::FromString(Text)).Font(Look::Font(Size)).ColorAndOpacity_Lambda([W, Chosen] {
				const TSharedPtr<SButton> P = W.Pin();
				if (P && !P->IsEnabled()) return FSlateColor(Look::Fade(Look::Cream, 0.3f));
				return FSlateColor((P && P->IsHovered()) || (Chosen && Chosen()) ? FLinearColor::White : Look::Cream);
			})];
	}
	Q->SetContent(SNew(SBorder).Padding(Picture.IsEmpty() ? FMargin(18, 7) : FMargin(4)).BorderImage_Lambda(Brush).BorderBackgroundColor(FLinearColor::White)[Inside]);
	return Q;
}

TSharedRef<SEditableTextBox> FFront::Entry(const FString& Text, const FString& Hint, float Width, int32 Most, TFunction<void(const FString&)> Changed, FAct Done, bool bSecret)
{
	return SNew(SEditableTextBox).Style(&EntryStyle()).Font(Look::Font(26)).Text(FText::FromString(Text)).HintText(FText::FromString(Hint)).IsPassword(bSecret).MinDesiredWidth(Width)
		.OnVerifyTextChanged_Lambda([Most](const FText& X, FText&) { return X.ToString().Len() <= Most; })
		.OnTextChanged_Lambda([Changed](const FText& X) { Changed(X.ToString()); })
		.OnTextCommitted_Lambda([this, Done](const FText&, ETextCommit::Type How) { if (How == ETextCommit::OnEnter && Done) Todo.Add(Done); });
}

TSharedRef<SWidget> FFront::Choice(const FString& Name, int32 Count, TFunction<int32()> Now, TFunction<FString(int32)> Show, TFunction<void(int32)> Pick)
{
	TArray<TSharedRef<SWidget>> All = {Label(Name, 24, Look::Dim, Look::EFace::Plain, 260)};
	for (int32 I = 0; I < Count; ++I) All.Add(Button(Show(I), [Pick, I] { Pick(I); }, 24, 0, false, [Now, I] { return Now() == I; }));
	return Row(All, 8);
}

TSharedRef<SWidget> FFront::Slide(const FString& Name, double From, double To, double Step, double Now, TFunction<FString(double)> Show, TFunction<void(double)> Done)
{
	const TSharedRef<double> At = MakeShared<double>(Now);
	return Row({
		Label(Name, 24, Look::Dim, Look::EFace::Plain, 260),
		SNew(SBox).WidthOverride(420).HeightOverride(30)[
			SNew(SSlider).Style(&SlideStyle()).IsFocusable(false)
				.Value_Lambda([At, From, To] { return float((*At - From) / (To - From)); })
				.OnValueChanged_Lambda([=](float K) {
					const double V = FMath::Clamp(From + FMath::RoundToDouble(K * (To - From) / Step) * Step, From, To);
					if (FMath::IsNearlyEqual(V, *At, Step * 0.1)) return;
					*At = V;
					Done(V);
				})],
		SNew(STextBlock).Font(Look::Font(24)).ColorAndOpacity(Look::Cream).Text_Lambda([At, Show] { return FText::FromString(Show(*At)); }),
	});
}

TSharedRef<SWidget> FFront::Live(TFunction<TSharedRef<SWidget>()> Fill)
{
	// Only these parts change by themselves, so nobody loses what they are typing.
	const TSharedRef<SBox> Box = SNew(SBox)[Fill()];
	Parts_.Add({Box, MoveTemp(Fill)});
	return Box;
}

void FFront::Refresh(int32 Only)
{
	const TArray<FLive> All = Parts_;
	for (int32 I = 0; I < All.Num(); ++I) if (Only < 0 || Only == I) All[I].Box->SetContent(All[I].Fill());
}

TSharedRef<SWidget> FFront::Faces(FVector2D Cell)
{
	TArray<TSharedRef<SWidget>> All;
	for (const FString& K : FPuppet::Kinds())
	{
		All.Add(Button(FString(), [this, K] {
			Who = K;
			Prefs::Set(TEXT("who"), K);
		}, 10, 0, false, [this, K] { return Who == K; }, {}, K, Cell));
	}
	const TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
	Add(V, Row(All, 10), 8);
	Add(V, SNew(STextBlock).Font(Look::Font(25)).ColorAndOpacity(Look::Cream).Text_Lambda([this] { return FText::FromString(T(Who) + TEXT(".  ") + T(Who + TEXT("_bio"))); }), 0);
	return V;
}

TSharedRef<SWidget> FFront::DeckChoice(FAct Changed)
{
	const TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
	Add(V, Choice(T(TEXT("deck")), 2, [this] { return int32(bShort); }, [](int32 I) { return T(I ? TEXT("short_deck") : TEXT("full_deck")); }, [this, Changed](int32 I) {
		bShort = I == 1;
		Prefs::Set(TEXT("short"), bShort);
		if (Changed) Changed();
	}), 6);
	Add(V, SNew(STextBlock).Font(Look::Font(20)).ColorAndOpacity(Look::Dim).Text_Lambda([this] { return FText::FromString(T(bShort ? TEXT("short_note") : TEXT("full_note"))); }), 0);
	return V;
}

TSharedRef<SWidget> FFront::SceneChoice(FAct Changed)
{
	return Choice(T(TEXT("place")), 4, [this] { return Scene; }, [](int32 I) { return T(FStage::Names()[I]); }, [this, Changed](int32 I) {
		if (I == Scene) return;
		Scene = I;
		Prefs::Set(TEXT("scene"), double(I));
		Dark([this] { SetScene(Scene); }, Scene);
		if (Changed) Changed();
	});
}

TSharedRef<SWidget> FFront::RaiseChoice(FAct Changed)
{
	return Choice(T(TEXT("blinds_up")), 4, [this] { for (int32 I = 0; I < 4; ++I) if (RaiseSteps[I] == Every) return I; return -1; },
		[](int32 I) { return RaiseSteps[I] ? Words::Fill(TEXT("hands_n"), {Str(RaiseSteps[I])}) : T(TEXT("never")); }, [this, Changed](int32 I) {
			Every = RaiseSteps[I];
			Prefs::Set(TEXT("every"), double(Every));
			if (Changed) Changed();
		});
}

TSharedRef<SWidget> FFront::NameRow()
{
	return Row({Label(T(TEXT("your_name")), 24, Look::Dim, Look::EFace::Plain, 260), Entry(Prefs::Str(TEXT("name"), FString()), T(Who), 300, 16, [](const FString& X) { Prefs::Set(TEXT("name"), X); })});
}

// ---------------------------------------------------------------- pages

void FFront::Extras()
{
	if (Idle) return;
	Idle = MakeUnique<FIdle>();
	Idle->Table = MakeUnique<FTable>(Stage, Sound, TArray<FString>{TEXT("cat"), TEXT("croc"), TEXT("hare"), TEXT("bear"), TEXT("toad")}, false, 2);
	// Nobody sits where the picture is taken from.
	for (const int32 I : {0, 4}) Idle->Table->Vacate(I);
	for (int32 I = 1; I < 4; ++I) Idle->Table->Stacks[I].Set(700 + 190 * I);
	Idle->Table->Attract({1, 2, 3});
}

void FFront::LookForUpdate()
{
#if !WITH_EDITOR
	if (Updater) NoHouseCore::Ask(TEXT("close"), {{TEXT("id"), N(Updater)}});
	FString Version = TEXT("0.0.0");
	GConfig->GetString(TEXT("/Script/EngineSettings.GeneralProjectSettings"), TEXT("ProjectVersion"), Version, GGameIni);
	Updater = FNews(NoHouseCore::Ask(TEXT("updater"), {{TEXT("api"), S(TEXT("https://api.github.com"))}, {TEXT("repo"), S(TEXT("hodgeWWW/nohouse"))}, {TEXT("version"), S(Version)}, {TEXT("program"), S(TEXT("NoHouse/Binaries/Win64/") + FPaths::GetCleanFilename(FPlatformProcess::ExecutablePath()))}})).Int(TEXT("id"));
#endif
	UpdateState.Reset();
	bLeaving = false;
	Percent = 0;
	Moved = Time;
}

void FFront::UpdateNews()
{
	if (!Updater) return;
	const FString Was = UpdateState;
	for (const FNews& E : FNews::Poll(Updater))
	{
		UpdateState = E.Ev;
		Moved = Time;
		if (!E.Str(TEXT("version")).IsEmpty()) NewVersion = E.Str(TEXT("version"));
		if (E.Ev == TEXT("loading"))
		{
			Loaded = E.Num(TEXT("done")) / 1048576;
			Percent = int32(E.Num(TEXT("done")) * 100 / FMath::Max(1.0, E.Num(TEXT("total"))));
		}
		if (E.Ev == TEXT("failed")) UpdateWhy = E.Str(TEXT("why"));
	}
	// Nobody waits at a door for a server that does not answer, nor in front of a bar that stands still.
	if (UpdateState.IsEmpty() && bGate && Time - Moved > 9) { Title(); return; }
	if ((UpdateState == TEXT("found") || UpdateState == TEXT("loading")) && Time - Moved > 45)
	{
		UpdateState = TEXT("failed");
		UpdateWhy = T(TEXT("update_stuck"));
	}
	if (UpdateState != Was)
	{
		if (UpdateState == TEXT("current")) { if (bGate) Title(); }
		else if (!bGate) { if (!Net && !Finder && !Game) Gate(); }
		else Refresh();
	}
	if (UpdateState == TEXT("ready") && bGate && !bLeaving && Time - Moved > 0.8)
	{
		bLeaving = true;
		if (FNews(NoHouseCore::Ask(TEXT("install"), {{TEXT("id"), N(Updater)}})).Yes(TEXT("done"))) { FPlatformMisc::RequestExit(false); return; }
		UpdateState = TEXT("failed");
		UpdateWhy = T(TEXT("update_start"));
		Refresh();
	}
}

void FFront::Gate()
{
	// An old version does not get past this page: everybody at a table must play by the same rules.
	Extras();
	const TSharedRef<SVerticalBox> V = Page(0.9f);
	bGate = true;
	Add(V, Label(TEXT("NO HOUSE"), 92, Look::C(1, 0.24f, 0.18f), Look::EFace::Neon), 30);
	Add(V, Live([this]() -> TSharedRef<SWidget> {
		const TSharedRef<SVerticalBox> Q = SNew(SVerticalBox);
		if (UpdateState == TEXT("failed"))
		{
			Add(Q, Label(Words::Fill(TEXT("update_needed"), {NewVersion}), 34, Look::Cream), 8);
			Add(Q, Label(Words::Fill(TEXT("update_failed"), {UpdateWhy}), 24, Look::Red, Look::EFace::Plain, 900), 26);
			Add(Q, Button(T(TEXT("update_retry")), [this] { LookForUpdate(); Refresh(); }, 30, 360, true));
			Add(Q, Button(T(TEXT("update_hand")), [] { FPlatformProcess::LaunchURL(TEXT("https://github.com/hodgeWWW/nohouse/releases/latest"), nullptr, nullptr); }, 30, 360));
			Add(Q, Button(T(TEXT("quit")), [] { FPlatformMisc::RequestExit(false); }, 30, 360));
			return Q;
		}
		if (UpdateState.IsEmpty()) { Add(Q, Label(T(TEXT("update_check")), 30, Look::Dim)); return Q; }
		Add(Q, Label(Words::Fill(TEXT("update_found"), {NewVersion}), 34, Look::Cream), 18);
		const auto Done = [this] { return UpdateState == TEXT("ready") || UpdateState == TEXT("placing") ? 1.0f : Percent / 100.0f; };
		Add(Q, SNew(SBorder).BorderImage(Look::Box(Look::C(0, 0, 0, 0.6f), Look::Fade(Look::Brass, 0.5f), 1)).Padding(3)[
			SNew(SBox).WidthOverride(720).HeightOverride(16).HAlign(HAlign_Left)[
				SNew(SBox).WidthOverride_Lambda([Done] { return FOptionalSize(720 * Done()); })[SNew(SBorder).BorderImage(Look::White()).BorderBackgroundColor(Look::Brass)]]], 10);
		Add(Q, SNew(STextBlock).Font(Look::Font(24)).ColorAndOpacity(Look::Dim).Text_Lambda([this] {
			if (UpdateState == TEXT("placing")) return FText::FromString(T(TEXT("update_placing")));
			if (UpdateState == TEXT("ready")) return FText::FromString(T(TEXT("update_restart")));
			return FText::FromString(FString::Printf(TEXT("%d%%   %.0f MB"), Percent, Loaded));
		}));
		return Q;
	}));
}

void FFront::Title()
{
	if (Updater && !UpdateState.IsEmpty() && UpdateState != TEXT("current")) { Gate(); return; }
	Extras();
	const TSharedRef<SVerticalBox> V = Page();
	Add(V, Label(TEXT("NO HOUSE"), 92, Look::C(1, 0.24f, 0.18f), Look::EFace::Neon), 4);
	Add(V, Label(T(TEXT("tagline")), 26, Look::Dim), 38);
	Add(V, Button(T(TEXT("practice")), [this] { Setup(); }, 30, 360));
	Add(V, Button(T(TEXT("lobby")), [this] { Lobby(); }, 30, 360));
	Add(V, Button(T(TEXT("friends")), [this] { Friends(); }, 30, 360));
	Add(V, Button(T(TEXT("settings")), [this] { Settings([this] { Title(); }); }, 30, 360));
	Add(V, Button(T(TEXT("quit")), [this] { HangUp(true); FPlatformMisc::RequestExit(false); }, 30, 360), 24);
}

void FFront::Setup()
{
	const TSharedRef<SVerticalBox> V = Page(0.35f);
	Add(V, Head(TEXT("who")));
	Add(V, Faces(FVector2D(148, 168)), 22);
	Add(V, SceneChoice({}));
	Add(V, Choice(T(TEXT("opponents")), 5, [this] { return Foes - 1; }, [](int32 I) { return Str(I + 1); }, [this](int32 I) {
		Foes = I + 1;
		Prefs::Set(TEXT("foes"), double(Foes));
	}));
	Add(V, RaiseChoice({}));
	Add(V, DeckChoice({}), 26);
	Add(V, Row({Button(T(TEXT("deal_me_in")), [this] { Practice(false, Foes); }, 36, 300, true), Button(T(TEXT("back")), [this] { Title(); })}));
}

void FFront::Friends(const FString& Problem)
{
	const TSharedRef<SVerticalBox> V = Page(0.35f);
	Note = Problem;
	Add(V, Head(TEXT("friends")));
	Add(V, Label(T(TEXT("friends_sub")), 22, Look::Dim));
	Add(V, Faces(FVector2D(148, 168)), 18);
	Add(V, NameRow(), 22);
	Add(V, Button(T(TEXT("open_room")), [this] { OpenRoom(0); }, 34, 360, true), 22);
	Add(V, Label(T(TEXT("have_code")), 24, Look::Dim));
	const TSharedRef<FString> Code = MakeShared<FString>();
	const FAct Go = [this, Code] {
		if (Join(*Code, [this](const FString& P) { Friends(P); })) return;
		Note = T(TEXT("bad_code"));
		Refresh();
	};
	Add(V, Row({SNew(SBox).WidthOverride(560)[Entry(FString(), T(TEXT("paste")), 560, 4000, [Code](const FString& X) { *Code = X; }, Go)], Button(T(TEXT("join_room")), Go)}));
	Add(V, Live([this] { return Label(Note, 24, Look::Red); }));
	Add(V, Button(T(TEXT("back")), [this] { Title(); }, 30, 360));
}

void FFront::Settings(FAct Back)
{
	const TSharedRef<SVerticalBox> V = Page(0.5f);
	const auto Percents = [](double X) { return X > 0 ? FString::Printf(TEXT("%d%%"), int32(FMath::RoundToInt(X * 100))) : T(TEXT("off")); };
	Add(V, Head(TEXT("settings")), 20);
	Add(V, Choice(T(TEXT("quality")), 3, [] { return int32(Prefs::Num(TEXT("quality"), 2)); }, [](int32 I) { return T(TEXT("q") + Str(I)); }, [this](int32 I) {
		Prefs::Set(TEXT("quality"), double(I));
		Quality();
	}));
	Add(V, Slide(T(TEXT("sens")), 0.1, 3, 0.05, Sens, [](double X) { return FString::Printf(TEXT("%.2f"), X); }, [this](double X) {
		Sens = X;
		Prefs::Set(TEXT("sens"), X);
	}));
	Add(V, Slide(T(TEXT("fov")), 45, 80, 1, Prefs::Num(TEXT("fov"), 59), [](double X) { return FString::Printf(TEXT("%.0f\u00B0"), X); }, [this](double X) {
		Prefs::Set(TEXT("fov"), X);
		if (Game) Game->Fov = X;
	}));
	struct FLevel { const TCHAR* Key; const TCHAR* Name; double Otherwise; };
	for (const FLevel L : {FLevel{TEXT("music"), TEXT("music"), 0.7}, FLevel{TEXT("sfx"), TEXT("sounds"), 0.9}, FLevel{TEXT("voice"), TEXT("voices"), 1.0}})
	{
		Add(V, Slide(T(L.Name), 0, 1.5, 0.05, Prefs::Num(L.Key, L.Otherwise), Percents, [this, L](double X) {
			Prefs::Set(L.Key, X);
			Levels();
			if (FCString::Strcmp(L.Key, TEXT("sfx")) == 0) Sound.Play(TEXT("chip1"));
			else if (FCString::Strcmp(L.Key, TEXT("voice")) == 0 && Time - Tried > 1.6)
			{
				Tried = Time;
				Sound.Say(FString::Printf(TEXT("%s_nice%d"), *Who, FMath::RandHelper(3)), nullptr);
			}
		}));
	}
	Add(V, Slide(T(TEXT("tempo")), 0.5, 2, 0.05, 1.7 / FTable::Tempo, [](double X) { return FString::Printf(TEXT("\u00D7%.2f"), X); }, [](double X) {
		FTable::Tempo = 1.7 / X;
		Prefs::Set(TEXT("speed"), X);
	}));
	Add(V, Choice(T(TEXT("fullscreen")), 2, [] { return int32(Prefs::Yes(TEXT("fullscreen"), true)); }, [](int32 I) { return T(I ? TEXT("on") : TEXT("off")); }, [this](int32 I) {
		Prefs::Set(TEXT("fullscreen"), I == 1);
		FullScreen(I == 1);
	}));
	Add(V, Choice(T(TEXT("language")), 2, [] { return int32(Words::bChinese); }, [](int32 I) { return FString(I ? TEXT("\u4E2D\u6587") : TEXT("English")); }, [this, Back](int32 I) {
		Prefs::Set(TEXT("zh"), I == 1);
		Words::bChinese = I == 1;
		Settings(Back);
	}), 30);
	Add(V, Button(T(TEXT("back")), Back, 30, 360));
}

void FFront::Pause()
{
	const TSharedRef<SVerticalBox> V = Page(0.4f);
	Add(V, Button(T(TEXT("resume")), [this] { ClearPage(); }, 30, 360), 20);
	Add(V, Label(T(TEXT("controls")), 23, Look::Dim), 20);
	Add(V, Button(T(TEXT("settings")), [this] { Settings([this] { Pause(); }); }, 30, 360));
	Add(V, Button(T(TEXT("leave")), [this] { Dark([this] { LeaveTable(); HangUp(); Title(); }); }, 30, 360));
}

void FFront::Ending(const FString& Text, const FString& Small, bool bCanWatch)
{
	if (!Game) return;
	const TSharedRef<SVerticalBox> V = Page(0.6f);
	const bool bRed = bCanWatch || (!Small.IsEmpty() && Game->Who.bOnline && !Game->Table->Live[0]);
	Add(V, Label(Text, 72, bRed ? Look::Red : Look::Brass, Words::bChinese ? Look::EFace::Plain : Look::EFace::Show));
	if (!Small.IsEmpty()) Add(V, Label(Small, 28, Look::Dim));
	Add(V, SNew(SBox).HeightOverride(24));
	if (bCanWatch) Add(V, Button(T(TEXT("watch")), [this] { ClearPage(); if (Game) Game->Watch(); }, 30, 360, false, {}, [this] { return Game && !Game->bOver; }));
	if (!Game->Who.bOnline) Add(V, Button(T(TEXT("again")), [this] { Practice(false, Foes); }, 30, 360));
	else Add(V, Live([this, bCanWatch]() -> TSharedRef<SWidget> {
		// The match may end, or the owner may leave, while this page is open.
		if (!Game || !Game->bOver) return SNullWidget::NullWidget;
		if (Boss == Me) return Button(T(TEXT("again")), [this] { Tell(TEXT("begin")); }, 30, 360);
		return Label(T(TEXT("host_starts")), 26, Look::Dim);
	}));
	Add(V, Button(T(TEXT("leave")), [this] { Dark([this] { LeaveTable(); HangUp(); Title(); }); }, 30, 360));
}

// ---------------------------------------------------------------- rooms

FString FFront::MyName() const
{
	const FString Mine = Prefs::Str(TEXT("name"), FString()).TrimStartAndEnd();
	return Mine.IsEmpty() ? T(Who) : Mine;
}

FString FFront::RoomTitle() const
{
	const FString Mine = Prefs::Str(TEXT("room"), FString()).TrimStartAndEnd();
	return Mine.IsEmpty() ? Words::Fill(TEXT("room_of"), {MyName()}) : Mine;
}

FString FFront::Face(const FNews& P) const { return FPuppet::Kinds()[FMath::Clamp(int32(P.Int(TEXT("look"))), 0, 5)]; }

void FFront::Tell(const FString& Op, NoHouseCore::FFields Fields) const
{
	if (!Net) return;
	Fields.Add({TEXT("id"), N(Net)});
	NoHouseCore::Ask(Op, Fields);
}

NoHouseCore::FFields FFront::RuleFields() const
{
	return {{TEXT("stack"), N(1000)}, {TEXT("bb"), N(10)}, {TEXT("raise_every"), N(Every)}, {TEXT("short"), B(bShort)}, {TEXT("scene"), N(Scene)}};
}

void FFront::Rules() { Tell(TEXT("rules"), RuleFields()); }

void FFront::HangUp(bool bWait)
{
	if (Net) Tell(TEXT("close"), {{TEXT("wait"), B(bWait)}});
	Net = 0;
	Company = FNews();
}

void FFront::OpenRoom(int32 InOpen)
{
	HangUp();
	if (InOpen) Home = [this](const FString& P) { Lobby(P); };
	else Home = [this](const FString& P) { Friends(P); };
	Open = InOpen;
	Pass.Reset();
	Listing = TEXT("off");
	Invite = FNews();
	bCopied = false;
	Me = 0;
	NoHouseCore::FFields F = RuleFields();
	F.Add({TEXT("name"), S(MyName())});
	F.Add({TEXT("look"), N(FPuppet::Kinds().Find(Who))});
	Net = FNews(NoHouseCore::Ask(TEXT("host"), F)).Int(TEXT("id"));
	HostPage();
	Doors();
}

bool FFront::Join(const FString& Code, TFunction<void(const FString&)> InHome)
{
	const int64 Id = FNews(NoHouseCore::Ask(TEXT("join"), {{TEXT("code"), S(Code)}, {TEXT("name"), S(MyName())}, {TEXT("look"), N(FPuppet::Kinds().Find(Who))}})).Int(TEXT("id"));
	if (!Id) return false;
	HangUp();
	Net = Id;
	Home = MoveTemp(InHome);
	GuestPage();
	return true;
}

void FFront::LeaveRoom()
{
	HangUp();
	if (Home) Home(FString());
	else Title();
}

void FFront::Doors()
{
	// Tells the room who may come in.
	if (Open == 0 || (Open == 2 && Pass.TrimStartAndEnd().IsEmpty())) Tell(TEXT("private"));
	else Tell(TEXT("public"), {{TEXT("title"), S(RoomTitle())}, {TEXT("password"), S(Open == 2 ? Pass : FString())}});
	Refresh();
}

TSharedRef<SWidget> FFront::Seats(bool bMine)
{
	const TArray<TSharedPtr<FJsonValue>>& All = Company.List(TEXT("players"));
	const int64 Mine = Company.Int(TEXT("me"));
	TArray<TSharedRef<SWidget>> Cells;
	bool bBots = false;
	for (int32 I = 0; I < 6; ++I)
	{
		const TSharedRef<SVerticalBox> C = SNew(SVerticalBox);
		const bool bHere = I < All.Num();
		FNews P;
		if (bHere)
		{
			P.D = All[I]->AsObject();
			bBots |= P.Yes(TEXT("bot"));
			C->AddSlot().AutoHeight().HAlign(HAlign_Center)[SNew(SBox).WidthOverride(92).HeightOverride(100)[SNew(SImage).Image(Look::Portrait(Face(P)))]];
		}
		const FString Name = bHere ? P.Str(TEXT("name")) + (P.Yes(TEXT("bot")) ? TEXT(" \u00B7 ") + T(TEXT("bot")) : FString()) : T(TEXT("empty_seat"));
		C->AddSlot().AutoHeight().HAlign(HAlign_Center)[SNew(STextBlock).Text(FText::FromString(Name)).Font(Look::Font(22)).OverflowPolicy(ETextOverflowPolicy::Ellipsis).ColorAndOpacity(!bHere ? Look::Fade(Look::Cream, 0.25f) : I == Mine ? Look::Brass : Look::Cream)];
		if (bMine && bHere && I > 0) C->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4)[Button(T(TEXT("kick")), [this, I] { Tell(TEXT("kick"), {{TEXT("place"), N(I)}}); }, 18)];
		else if (bMine && I == All.Num())
		{
			// Takes a chair for one of the regulars who is not here yet.
			C->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4)[Button(T(TEXT("add_bot")), [this] {
				TArray<int32> Free = {0, 1, 2, 3, 4, 5};
				for (const TSharedPtr<FJsonValue>& V : Company.List(TEXT("players"))) { FNews Q; Q.D = V->AsObject(); Free.Remove(int32(Q.Int(TEXT("look")))); }
				const int32 K = Free.IsEmpty() ? FMath::RandHelper(6) : Free[FMath::RandHelper(Free.Num())];
				Tell(TEXT("bot"), {{TEXT("name"), S(T(FPuppet::Kinds()[K]))}, {TEXT("look"), N(K)}});
			}, 18)];
		}
		Cells.Add(SNew(SBox).WidthOverride(150).HeightOverride(172)[SNew(SBorder).BorderImage(Look::Box(Look::C(0.035f, 0.024f, 0.02f, 0.80f), Look::Fade(Look::Brass, 0.25f), 1)).Padding(6).HAlign(HAlign_Center).VAlign(VAlign_Center)[C]]);
	}
	const TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
	Add(V, Row(Cells, 10), 4);
	if (bBots) Add(V, Label(T(TEXT("bots_note")), 20, Look::Dim), 0);
	return V;
}

void FFront::HostPage()
{
	const TSharedRef<SVerticalBox> V = Page(0.45f);
	bHosting = true;
	Add(V, Head(TEXT("room_title")), 8);
	Add(V, Live([this] { return Seats(true); }));
	Add(V, Live([this]() -> TSharedRef<SWidget> {
		if (!Invite.D) return Label(T(TEXT("code_wait")), 24, Look::Dim);
		return Row({Button(T(bCopied ? TEXT("copied") : TEXT("copy")), [this] {
			FPlatformApplicationMisc::ClipboardCopy(*Invite.Str(TEXT("code")));
			bCopied = true;
			Refresh();
		}, 28, 420), Label(T(Invite.Yes(TEXT("online")) ? TEXT("code_ip") : TEXT("code_lan")), 20, Look::Dim)});
	}));
	// Not refreshed with the rest, so that nobody loses what they are typing.
	const TSharedRef<SBox> More = SNew(SBox);
	const TFunction<void()> Fill = [this, More] {
		if (!Open) { More->SetContent(SNullWidget::NullWidget); return; }
		TArray<TSharedRef<SWidget>> R = {Label(T(TEXT("room_name")), 24, Look::Dim, Look::EFace::Plain, 260), Entry(Prefs::Str(TEXT("room"), FString()), Words::Fill(TEXT("room_of"), {MyName()}), 360, 24, [this](const FString& X) {
			Prefs::Set(TEXT("room"), X);
			Doors();
		})};
		if (Open == 2) R.Add(Entry(Pass, T(TEXT("password")), 260, 32, [this](const FString& X) { Pass = X; Doors(); }));
		More->SetContent(Row(R));
	};
	Add(V, Choice(T(TEXT("who_comes")), 3, [this] { return Open; }, [](int32 I) { return T(TEXT("door") + Str(I)); }, [this, Fill](int32 I) {
		Open = I;
		Fill();
		Doors();
	}));
	Add(V, More, 6);
	Fill();
	Add(V, Live([this]() -> TSharedRef<SWidget> {
		if (!Open) return SNullWidget::NullWidget;
		return Label(Open == 2 && Pass.TrimStartAndEnd().IsEmpty() ? T(TEXT("need_pass")) : T(TEXT("listing_") + Listing), 20, Listing == TEXT("blocked") ? Look::Red : Look::Dim);
	}), 8);
	Add(V, SceneChoice([this] { Rules(); }));
	Add(V, RaiseChoice([this] { Rules(); }));
	Add(V, DeckChoice([this] { Rules(); }), 18);
	const auto Enough = [this] { return Company.List(TEXT("players")).Num() >= 2; };
	Add(V, Row({Button(T(TEXT("deal_me_in")), [this] { Tell(TEXT("begin")); }, 36, 300, true, {}, Enough), Button(T(TEXT("back")), [this] { LeaveRoom(); }),
		Live([this, Enough]() -> TSharedRef<SWidget> { return Enough() ? SNullWidget::NullWidget : Label(T(TEXT("need_two")), 22, Look::Dim); })}), 0);
}

void FFront::GuestPage()
{
	const TSharedRef<SVerticalBox> V = Page(0.45f);
	bGuest = true;
	Add(V, Head(TEXT("room_guest")));
	Add(V, Live([this]() -> TSharedRef<SWidget> {
		if (!Company.D) return Label(T(TEXT("connecting")), 28, Look::Dim);
		const TSharedRef<SVerticalBox> Q = SNew(SVerticalBox);
		const FNews R = Company.In(TEXT("rules"));
		const int64 Bb = R.Int(TEXT("bb"));
		Add(Q, Seats(false));
		Add(Q, Label(T(FStage::Names()[FMath::Clamp(int32(R.Int(TEXT("scene"))), 0, 3)]) + TEXT("    ") + T(R.Yes(TEXT("short")) ? TEXT("short_deck") : TEXT("full_deck")) + TEXT("    ") + Words::Fill(TEXT("blinds_n"), {Str(Bb / 2), Str(Bb)}), 24, Look::Brass));
		if (R.Yes(TEXT("short"))) Add(Q, Label(T(TEXT("short_note")), 20, Look::Dim));
		Add(Q, Label(T(TEXT("host_starts")), 26, Look::Dim));
		return Q;
	}), 22);
	Add(V, Button(T(TEXT("back")), [this] { LeaveRoom(); }, 30, 360));
}

void FFront::RoomNews()
{
	const TArray<FNews> News = FNews::Poll(Net);
	for (int32 I = 0; I < News.Num(); ++I)
	{
		const FNews& E = News[I];
		if (E.Ev == TEXT("invite")) { Invite = E; Refresh(); }
		else if (E.Ev == TEXT("listing")) { Listing = E.Str(TEXT("state")); Refresh(); }
		else if (E.Ev == TEXT("lobby"))
		{
			Company = E;
			Sound.Play(TEXT("chip1"), -6);
			Refresh();
		}
		else if (E.Ev == TEXT("failed"))
		{
			const FString Why = Words::Why(E.Str(TEXT("why")), E.Str(TEXT("detail")));
			HangUp();
			if (Home) Home(Why);
			return;
		}
		else if (E.Ev == TEXT("begin"))
		{
			PlayOnline(E, TArray<FNews>(News.GetData() + I + 1, News.Num() - I - 1));
			return;
		}
	}
}

// ---------------------------------------------------------------- the public lobby

void FFront::Lobby(const FString& Problem)
{
	const TSharedRef<SVerticalBox> V = Page(0.5f);
	Note = Problem;
	Rooms.Reset();
	Search = TEXT("searching");
	Asking.Reset();
	Add(V, Head(TEXT("lobby")));
	Add(V, Label(T(TEXT("lobby_sub")), 22, Look::Dim));
	Add(V, Faces(FVector2D(92, 104)));
	Add(V, NameRow());
	Add(V, SNew(SBox).WidthOverride(1100).HeightOverride(270)[SNew(SScrollBox) + SScrollBox::Slot()[Live([this]() -> TSharedRef<SWidget> {
		if (Rooms.IsEmpty()) return Label(T(TEXT("lobby_") + Search), 26, Look::Dim);
		const TSharedRef<SVerticalBox> L = SNew(SVerticalBox);
		for (const FNews& R : Rooms)
		{
			const bool bLocked = R.Yes(TEXT("locked")), bOther = R.Yes(TEXT("other_version"));
			const int64 Bots = R.Int(TEXT("bots")), Bb = R.Int(TEXT("bb"));
			const TSharedRef<SVerticalBox> Names = SNew(SVerticalBox);
			Add(Names, Label(R.Str(TEXT("title")), 26), 0);
			Add(Names, Label(R.Str(TEXT("host")), 19, Look::Dim), 0);
			Add(L, SNew(SBorder).BorderImage(Look::Box(Look::C(0.035f, 0.024f, 0.02f, 0.80f), Look::Fade(Look::Brass, 0.25f), 1)).Padding(FMargin(16, 6))[Row({
				SNew(SBox).WidthOverride(52).HeightOverride(56)[SNew(SImage).Image(Look::Portrait(Face(R)))],
				SNew(SBox).WidthOverride(330)[Names],
				Label(T(bLocked ? TEXT("locked") : TEXT("unlocked")), 22, bLocked ? Look::Brass : Look::Dim, Look::EFace::Plain, 100),
				Label(R.Yes(TEXT("short")) ? T(TEXT("short_deck")) : FString(), 22, Look::Brass, Look::EFace::Plain, 90),
				Label(Words::Fill(TEXT("blinds_n"), {Str(Bb / 2), Str(Bb)}), 22, Look::Dim, Look::EFace::Plain, 130),
				Label(Bots ? Words::Fill(TEXT("bots_n"), {Str(Bots)}) : FString(), 22, Look::Dim, Look::EFace::Plain, 76),
				Label(Str(R.Int(TEXT("players"))) + TEXT(" / ") + Str(R.Int(TEXT("seats"))), 22, Look::Cream, Look::EFace::Plain, 50),
				Button(T(bOther ? TEXT("other_version") : TEXT("join_room")), [this, R] { Enter(R); }, 24, 0, false, {}, [bOther] { return !bOther; }),
			}, 10)], 8);
		}
		return L;
	})]]);
	Add(V, Live([this]() -> TSharedRef<SWidget> {
		if (!Asking) return SNullWidget::NullWidget;
		const FString Id = Asking->Str(TEXT("id"));
		const TSharedRef<SEditableTextBox> E = Entry(Try, T(TEXT("password")), 260, 32, [this](const FString& X) { Try = X; }, [this, Id] { Knock(Id, Try); }, true);
		return Row({Label(Words::Fill(TEXT("password_for"), {Asking->Str(TEXT("title"))}), 24, Look::Brass), E, Button(T(TEXT("join_room")), [this, Id] { Knock(Id, Try); }, 24)});
	}), 6);
	Add(V, SNew(STextBlock).Font(Look::Font(22)).ColorAndOpacity(Look::Red).Text_Lambda([this] { return FText::FromString(Note); }));
	Add(V, Row({Button(T(TEXT("open_public")), [this] { OpenRoom(1); }, 32, 300, true), Button(T(TEXT("back")), [this] { Title(); })}), 0);
	Finder = FNews(NoHouseCore::Ask(TEXT("finder"))).Int(TEXT("id"));
}

void FFront::Enter(const FNews& Room)
{
	Note.Reset();
	Asking.Reset();
	Try.Reset();
	if (Room.Yes(TEXT("locked"))) Asking = Room;
	else Knock(Room.Str(TEXT("id")), FString());
	Refresh();
}

void FFront::Knock(const FString& Room, const FString& Password)
{
	Note = T(TEXT("connecting"));
	NoHouseCore::Ask(TEXT("knock"), {{TEXT("id"), N(Finder)}, {TEXT("room"), S(Room)}, {TEXT("password"), S(Password)}});
}

void FFront::LobbyNews()
{
	for (const FNews& E : FNews::Poll(Finder))
	{
		if (E.Ev == TEXT("rooms"))
		{
			Rooms.Reset();
			for (const TSharedPtr<FJsonValue>& V : E.List(TEXT("rooms"))) { FNews R; R.D = V->AsObject(); Rooms.Add(R); }
			Search = E.Yes(TEXT("searched")) ? TEXT("empty") : TEXT("searching");
			Refresh(0);
		}
		else if (E.Ev == TEXT("blocked")) { Search = TEXT("blocked"); Refresh(0); }
		else if (E.Ev == TEXT("shut")) Note = T(E.Str(TEXT("why")) == TEXT("password") ? FString(TEXT("wrong_password")) : E.Str(TEXT("why")));
		else if (E.Ev == TEXT("open"))
		{
			Join(E.Str(TEXT("code")), [this](const FString& P) { Lobby(P); });
			return;
		}
	}
}

// ---------------------------------------------------------------- playing

void FFront::LeaveTable()
{
	if (HudView) HudView->Hud = nullptr;
	Game.Reset();
}

void FFront::Sit(const FSeating& Seating)
{
	LeaveTable();
	Idle.Reset();
	ClearPage();
	SetScene(Seating.Scene);
	Game = MakeUnique<FGame>(Stage, Sound, Seating);
	Game->Fov = Prefs::Num(TEXT("fov"), 59);
	// All of these come from the middle of the match, which may only go away between frames.
	Game->Finished = [this](int32 Place) {
		Todo.Add([this, Place] {
			if (Place == 1) Ending(T(TEXT("champion")), T(TEXT("champion_sub")), false);
			else Dark([this, Place] { Ending(Words::Fill(TEXT("busted"), {Words::Place(Place)}), T(TEXT("busted_sub")), true); });
		});
	};
	Game->Champion = [this](const FString& Winner) { Todo.Add([this, Winner] { Ending(Words::Fill(TEXT("winner_is"), {Winner}), FString(), false); }); };
	Game->Trouble = [this](const FString& Why, const FString& Detail) { Todo.Add([this, Why, Detail] { Ending(T(TEXT("oops")), Words::Why(Why, Detail), false); }); };
	Game->Heir = [this](int32 Seat) { Boss = Seat; Todo.Add([this] { Refresh(); }); };
	Game->Again = [this](const FNews& Begin, const TArray<FNews>& Rest) { Todo.Add([this, Begin, Rest] { PlayOnline(Begin, Rest); }); };
}

void FFront::Practice(bool bDemo, int32 Others)
{
	TArray<FString> All = FPuppet::Kinds();
	All.Remove(Who);
	for (int32 I = All.Num() - 1; I > 0; --I) All.Swap(I, FMath::RandHelper(I + 1));
	FSeating Seating;
	Seating.Kinds = {Who};
	for (int32 I = 0; I < FMath::Min(Others, All.Num()); ++I) Seating.Kinds.Add(All[I]);
	Seating.RaiseEvery = Every;
	Seating.bShort = bShort;
	Seating.bDemo = bDemo;
	Seating.Scene = Scene;
	Seating.Shift = bDemo ? Scene : FMath::RandHelper(Seating.Kinds.Num());
	Dark([this, Seating] { Sit(Seating); }, Seating.Scene);
}

void FFront::PlayOnline(FNews E, TArray<FNews> Rest)
{
	Me = int32(E.Int(TEXT("me")));
	Boss = 0;
	const TArray<TSharedPtr<FJsonValue>>& All = E.List(TEXT("players"));
	FSeating Seating;
	Seating.bOnline = true;
	Seating.Room = Net;
	Seating.Me = Me;
	Seating.Shift = (Me + int32(E.Int(TEXT("turn")))) % FMath::Max(1, All.Num());
	Seating.bShort = E.In(TEXT("rules")).Yes(TEXT("short"));
	Seating.Scene = int32(E.In(TEXT("rules")).Int(TEXT("scene")));
	for (int32 I = 0; I < All.Num(); ++I)
	{
		FNews P;
		P.D = All[(I + Me) % All.Num()]->AsObject();
		Seating.Kinds.Add(Face(P));
		Seating.Names.Add(P.Str(TEXT("name")));
		if (P.Yes(TEXT("bot"))) Seating.Bots.Add(I);
	}
	// At once and not after a fade: what the others say in the meantime belongs to this match.
	Curtain = 1;
	CurtainTo = 0;
	Sit(Seating);
	Game->Feed(Rest);
}

// ---------------------------------------------------------------- settings

void FFront::Levels() { Sound.SetLevels(Prefs::Num(TEXT("music"), 0.7), Prefs::Num(TEXT("sfx"), 0.9), Prefs::Num(TEXT("voice"), 1)); }

void FFront::Quality()
{
	const int32 Q = FMath::Clamp(int32(Prefs::Num(TEXT("quality"), 2)), 0, 2);
	FPuppet::FurLayers = Q == 0 ? 8 : Q == 1 ? 12 : 18;
	Scalability::FQualityLevels L;
	L.SetFromSingleQualityLevel(Q == 0 ? 1 : Q == 1 ? 2 : 3);
	// Without its bounced light every scene would be black in the corners.
	L.SetGlobalIlluminationQuality(FMath::Max(2, Q + 1));
	L.SetReflectionQuality(FMath::Max(2, Q + 1));
	L.SetTextureQuality(3);
	// The picture is worked out at about this many lines and then made sharp.
	const double Lines[] = {720, 1080, 1440};
	FVector2D View(2560, 1440);
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(View);
	L.ResolutionQuality = FMath::Clamp(Lines[Q] / FMath::Max(720.0, View.Y) * 100, 50.0, 100.0);
	Scalability::SetQualityLevels(L);
	Console(TEXT("r.ScreenPercentage"), L.ResolutionQuality);
}

void FFront::FullScreen(bool bOn)
{
	UGameUserSettings* U = GEngine ? GEngine->GetGameUserSettings() : nullptr;
	if (!U || FCString::Strifind(FCommandLine::Get(), TEXT("-NoHouseShot"))) return;
	const FIntPoint Desk = U->GetDesktopResolution();
	U->SetFullscreenMode(bOn ? EWindowMode::WindowedFullscreen : EWindowMode::Windowed);
	U->SetScreenResolution(bOn ? Desk : FIntPoint(Desk.X * 3 / 4, Desk.Y * 3 / 4));
	U->SetVSyncEnabled(true);
	U->ApplyResolutionSettings(false);
	U->ApplyNonResolutionSettings();
	Todo.Add([this] { Quality(); });
}

#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"
#include "Look.h"
#include "RustCore.h"
#include "Widgets/SLeafWidget.h"

class FVoices;

/** A place on screen: 0 to 1 from the left and from the top. */
struct FSpot
{
	FVector2D At = FVector2D::ZeroVector;
	bool bSeen = false;
};

/** What can be read over the table, and the keys of your turn. Knows nothing about the match but what it is told. */
class FHud
{
public:
	/** What can be said, clockwise from the top of the wheel. */
	static const TArray<FString>& What();

	struct FPlate
	{
		FString Name, Say, Quote;
		int64 Amount = 0, Bet = 0;
		double Shown = 0;
		FLinearColor SayColour;
		double SayUntil = -9, QuoteFrom = -9, QuoteUntil = -9;
		bool bOut = false, bActive = false, bGone = false;
		FSpot Plate, BetAt;
	};

	FHud(FVoices& InSound) : Sound(InSound) {}
	void Tick(double Dt);

	TArray<FPlate> Plates;
	FString Info, Hand, Late, Banner, Small;
	FSpot PotAt, OfferAt;
	int64 Pot = 0;
	bool bShow = true, bOfferShown = false, bPaused = false, bAsking = false;
	bool bPeek = false, bCanPeek = false;       // the key to see your own cards is down
	double Time = 0;
	int32 Clock = -1;                 // the seat on the clock
	double Left = 0, Total = 45;

	void Say(int32 Seat, const FString& Text, const FLinearColor& Colour = Look::Cream, double Hold = 1.3);
	void Quote(int32 Seat, const FString& Text, double Hold);
	/** The dealer speaks, or somebody says something about them. */
	void HouseSays(const FString& Text, double Hold);
	FString House;
	FSpot HouseAt;
	double HouseFrom = -9, HouseUntil = -9;
	void ShowBanner(const FString& Text, const FString& Small, double Hold = 2.2);

	// Your turn.
	TFunction<void(const FString& Kind, int64 To)> Chose;
	TFunction<void(int64 To)> Counted;
	TFunction<void(int32 What)> Talk;       // 1 to 8
	TFunction<void()> Tip;
	void Ask(const FNews& Legal, int64 Level, int64 Pot, int64 Bb);
	void Choose(FString Kind);
	bool CanCheck() const { return Legal.Yes(TEXT("can_check")); }
	bool CanRaise() const { return Legal.Yes(TEXT("can_raise")); }
	int64 To = 0;

	bool Key(const FKey& K, bool bDown, bool bRepeat);
	void Wheel(double Clicks, bool bShift);
	/** Moves the pointer on the talk wheel. False if it is not open. */
	bool Push(const FVector2D& By);

	// The talk wheel.
	FString Kind = TEXT("cat");
	bool bWheel = false;
	int32 Pick = -1;
	FVector2D Pointer = FVector2D::ZeroVector;
	double Opened = 0, Asked = 0, BannerFrom = -9, BannerUntil = -9;
	FString CallText() const;
	FString RaiseText() const;

private:
	void SetTo(int64 V, bool bTouch = true);
	void Preset(const FString& Which);

	FVoices& Sound;
	FNews Legal;
	int64 Level = 0, AskPot = 0, Bb = 10;
	bool bTouched = false;
};

/** Paints it. */
class SHudView : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SHudView) {}
	SLATE_END_ARGS()
	void Construct(const FArguments&) { SetCanTick(false); SetVisibility(EVisibility::HitTestInvisible); }
	/** What to paint; nothing while there is no match. */
	FHud* Hud = nullptr;

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1, 1); }
	virtual bool ComputeVolatility() const override { return true; }
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;
};

#include "Hud.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Voices.h"
#include "Words.h"

using Words::Str;
using Words::T;

const TArray<FString>& FHud::What()
{
	static const TArray<FString> All = {TEXT("bluff"), TEXT("nice"), TEXT("hurry"), TEXT("laugh"), TEXT("ouch"), TEXT("trust"), TEXT("cheers"), TEXT("self")};
	return All;
}

void FHud::Tick(double Dt)
{
	Time += Dt;
	for (FPlate& P : Plates)
	{
		P.Shown = FMath::Lerp(P.Shown, double(P.Amount), 1 - FMath::Exp(-Dt * 9));
		if (FMath::Abs(P.Shown - P.Amount) < 1) P.Shown = P.Amount;
	}
	if (bPaused || !bShow) bWheel = bPeek = false;
}

void FHud::Say(int32 Seat, const FString& Text, const FLinearColor& Colour, double Hold)
{
	FPlate& P = Plates[Seat];
	P.Say = Text;
	P.SayColour = Colour;
	P.SayUntil = Time + Hold;
}

void FHud::Quote(int32 Seat, const FString& Text, double Hold)
{
	FPlate& P = Plates[Seat];
	P.Quote = Text;
	P.QuoteFrom = Time;
	P.QuoteUntil = Time + Hold;
}

void FHud::HouseSays(const FString& Text, double Hold)
{
	House = Text;
	HouseFrom = Time;
	HouseUntil = Time + Hold;
}

void FHud::ShowBanner(const FString& Text, const FString& InSmall, double Hold)
{
	Banner = Text;
	Small = InSmall;
	BannerFrom = Time;
	BannerUntil = Time + Hold;
}

// ---------------------------------------------------------------- your turn

void FHud::Ask(const FNews& L, int64 InLevel, int64 InPot, int64 InBb)
{
	Legal = L;
	Level = InLevel;
	AskPot = InPot;
	Bb = InBb;
	bAsking = true;
	bTouched = false;
	Asked = Time;
	if (CanRaise()) SetTo(Legal.Int(TEXT("min_to")), false);
}

FString FHud::CallText() const
{
	const int64 Call = Legal.Int(TEXT("to_call"));
	if (CanCheck()) return T(TEXT("check"));
	return T(Call >= Legal.Int(TEXT("max_to")) && !CanRaise() ? TEXT("all_in") : TEXT("call")) + TEXT(" ") + Str(Call);
}

FString FHud::RaiseText() const
{
	const bool bOpening = CanCheck() && Legal.Int(TEXT("min_to")) == Bb;
	return T(To == Legal.Int(TEXT("max_to")) ? TEXT("all_in") : bOpening ? TEXT("bet") : TEXT("raise")) + TEXT(" ") + Str(To);
}

void FHud::SetTo(int64 V, bool bTouch)
{
	const int64 Lo = Legal.Int(TEXT("min_to")), Hi = Legal.Int(TEXT("max_to")), Step = FMath::Max<int64>(1, Bb / 2);
	if (V != Lo && V != Hi) V = FMath::RoundToInt64(double(V) / Step) * Step;
	To = FMath::Clamp(V, Lo, Hi);
	if (!bTouch) return;
	bTouched = true;
	if (Counted) Counted(To);
}

void FHud::Preset(const FString& Which)
{
	// A pot-sized raise: call first, then raise by the whole pot.
	const int64 Call = Legal.Int(TEXT("to_call"));
	if (Which == TEXT("min")) SetTo(Legal.Int(TEXT("min_to")));
	else if (Which == TEXT("half")) SetTo(Level + (AskPot + Call) / 2);
	else if (Which == TEXT("pot")) SetTo(Level + AskPot + Call);
	else SetTo(Legal.Int(TEXT("max_to")));
}

void FHud::Choose(FString Kind_)
{
	if (!bAsking) return;
	if (Kind_ == TEXT("fold") && CanCheck()) return;
	if (Kind_ == TEXT("raise") && !CanRaise()) return;
	if (Kind_ == TEXT("raise") && !bTouched) SetTo(To);
	bAsking = false;
	if (Kind_ == TEXT("call") && CanCheck()) Kind_ = TEXT("check");
	if (Chose) Chose(Kind_, To);
}

bool FHud::Key(const FKey& K, bool bDown, bool bRepeat)
{
	if (bPaused || !bShow) return false;
	if (K == EKeys::T)
	{
		if (bDown && !bRepeat)
		{
			bWheel = true;
			Pick = -1;
			Pointer = FVector2D::ZeroVector;
			Opened = Time;
		}
		else if (!bDown && bWheel)
		{
			bWheel = false;
			if (Pick >= 0 && Talk) Talk(Pick + 1);
		}
		return true;
	}
	if (K == EKeys::RightMouseButton || K == EKeys::Q)
	{
		bPeek = bDown;
		return true;
	}
	if (!bDown || bRepeat) return false;
	static const FKey Digits[] = {EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight};
	for (int32 I = 0; I < 8; ++I)
	{
		if (K != Digits[I]) continue;
		if (Talk) Talk(I + 1);
		return true;
	}
	if (K == EKeys::G)
	{
		if (Tip) Tip();
		return true;
	}
	if (!bAsking) return false;
	if (K == EKeys::F) Choose(TEXT("fold"));
	else if (K == EKeys::SpaceBar) Choose(TEXT("call"));
	else if (K == EKeys::R) Choose(TEXT("raise"));
	else if (K == EKeys::Z && CanRaise()) Preset(TEXT("min"));
	else if (K == EKeys::X && CanRaise()) Preset(TEXT("half"));
	else if (K == EKeys::C && CanRaise()) Preset(TEXT("pot"));
	else if (K == EKeys::V && CanRaise()) Preset(TEXT("max"));
	else return false;
	return true;
}

void FHud::Wheel(double Clicks, bool bShift)
{
	if (bPaused || !bShow || !bAsking || !CanRaise() || Clicks == 0) return;
	const int64 Step = Bb * (bShift ? 5 : 1);
	// The first turn of the wheel counts out the smallest raise.
	SetTo(Clicks > 0 ? (bTouched ? To + Step : To) : To - Step);
}

bool FHud::Push(const FVector2D& By)
{
	if (!bWheel) return false;
	Pointer = (Pointer + By).GetClampedToMaxSize(130);
	const int32 Was = Pick;
	Pick = Pointer.Size() < 38 ? -1 : (FMath::RoundToInt((FMath::Atan2(Pointer.Y, Pointer.X) + HALF_PI) / (PI / 4)) + 8) % 8;
	if (Pick != Was) Sound.Play(TEXT("hover"), -4);
	return true;
}

// ---------------------------------------------------------------- painting

namespace
{
	/** Draws in units of a window 900 high. */
	struct FPen
	{
		FSlateWindowElementList& Out;
		const FGeometry& G;
		int32 Layer;
		float S;            // units to Slate's pixels
		float Alpha = 1;

		FVector2f Size(const FString& Text, float Px, Look::EFace Face = Look::EFace::Plain) const
		{
			return FVector2f(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Look::Font(Px, Face)));
		}

		FPaintGeometry Place(const FVector2f& At, const FVector2f& Big) const { return G.ToPaintGeometry(Big * S, FSlateLayoutTransform(At * S)); }

		void Box(const FVector2f& At, const FVector2f& Big, const FLinearColor& Fill, const FLinearColor& Edge = FLinearColor::Transparent, float Width = 0, float Radius = 3)
		{
			FSlateDrawElement::MakeBox(Out, Layer++, Place(At, Big), Look::Box(Look::Fade(Fill, Alpha), Look::Fade(Edge, Alpha), Width, Radius), ESlateDrawEffect::None, Look::Fade(Fill, Alpha));
		}

		void Text(const FString& What, const FVector2f& At, float Px, const FLinearColor& Colour, float Outline = 0, Look::EFace Face = Look::EFace::Plain)
		{
			if (What.IsEmpty()) return;
			FSlateFontInfo F = Look::Font(Px * S, Face, Outline * S);
			F.OutlineSettings.OutlineColor.A *= Alpha * Colour.A;
			FSlateDrawElement::MakeText(Out, Layer++, G.ToPaintGeometry(Size(What, Px, Face) * S, FSlateLayoutTransform(At * S)), What, F, ESlateDrawEffect::None, Look::Fade(Colour, Alpha));
		}

		/** Writes in the middle of AT.X, starting at AT.Y. */
		void Middle(const FString& What, const FVector2f& At, float Px, const FLinearColor& Colour, float Outline = 0, Look::EFace Face = Look::EFace::Plain)
		{
			Text(What, FVector2f(At.X - Size(What, Px, Face).X / 2, At.Y), Px, Colour, Outline, Face);
		}

		/** A key cap with what it does. Tells how wide it is. */
		float Key(const FString& Cap, const FString& What, const FVector2f& At, float Px, const FLinearColor& Colour = Look::Cream, bool bDraw = true)
		{
			const FVector2f C = Size(Cap, Px * 0.8f);
			const float Wide = FMath::Max(C.X + Px * 0.72f, C.Y), High = C.Y + 4;
			if (bDraw)
			{
				Box(At, FVector2f(Wide, High), Look::C(0.55f, 0.47f, 0.34f), FLinearColor::Transparent, 0, 4);
				Box(At, FVector2f(Wide, High - 3), Look::Fade(Look::Cream, 0.96f), FLinearColor::Transparent, 0, 4);
				Text(Cap, At + FVector2f((Wide - C.X) / 2, 0), Px * 0.8f, Look::C(0.09f, 0.06f, 0.04f));
				Text(What, At + FVector2f(Wide + Px * 0.35f, High / 2 - Size(What, Px).Y / 2), Px, Colour);
			}
			return Wide + Px * 0.35f + Size(What, Px).X;
		}
	};

	/** Breaks a line of speech so that it is no wider than MOST. */
	TArray<FString> Wrap(const FPen& P, const FString& Text, float Px, float Most)
	{
		TArray<FString> Out;
		FString Line, Word;
		const auto Fits = [&](const FString& L) { return P.Size(L, Px).X <= Most; };
		const auto Take = [&] {
			if (!Line.IsEmpty() && !Fits(Line + Word)) { Out.Add(Line.TrimEnd()); Line.Reset(); }
			Line += Word;
			Word.Reset();
		};
		for (const TCHAR Ch : Text)
		{
			// Chinese may break anywhere but before a mark.
			if (Ch >= 0x4E00 && Ch <= 0x9FFF) Take();
			Word += Ch;
			if (Ch == TEXT(' ')) Take();
		}
		Take();
		if (!Line.IsEmpty()) Out.Add(Line);
		return Out;
	}
}

int32 SHudView::OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const
{
	if (!Hud || !Hud->bShow) return Layer;
	const FHud& H = *Hud;
	const FVector2f Full(G.GetLocalSize());
	const float S = Full.Y / 900;
	if (S <= 0) return Layer;
	const FVector2f View = Full / S;
	FPen P{Out, G, Layer, S};
	const double Now = H.Time;
	// What I hold is named only while I look at it.
	const bool bHand = H.bPeek && H.bCanPeek && !H.Hand.IsEmpty();
	const auto At = [&](const FSpot& Q) { return FVector2f(Q.At.X * View.X, Q.At.Y * View.Y); };
	const auto Gone = [Now](double Until, double Long) { return float(FMath::Clamp(1 - (Now - Until) / Long, 0.0, 1.0)); };

	// Chips on the table
	if (H.Pot > 0 && H.PotAt.bSeen) P.Text(T(TEXT("pot")) + TEXT("  ") + Str(H.Pot), At(H.PotAt) - FVector2f(0, 42), 28, Look::Cream, 8);
	for (const FHud::FPlate& Q : H.Plates) if (Q.Bet > 0 && Q.BetAt.bSeen) P.Middle(Str(Q.Bet), At(Q.BetAt) - FVector2f(0, 14), 24, Look::Cream, 8);
	if (H.bOfferShown && H.OfferAt.bSeen) P.Middle(Str(H.To), At(H.OfferAt) - FVector2f(0, 16), 28, Look::Brass, 8);

	const auto Bubble = [&](const FString& Text, double From, double Until, TFunctionRef<FVector2f(const FVector2f&)> Place) {
		const TArray<FString> Lines = Wrap(P, Text, 21, 270);
		float Most = 0;
		for (const FString& L : Lines) Most = FMath::Max(Most, P.Size(L, 21).X);
		const FVector2f Size(Most + 28, Lines.Num() * 25 + 14), Where = Place(Size);
		P.Alpha = FMath::Min(float(FMath::Clamp((Now - From) / 0.1, 0.0, 1.0)), Gone(Until, 0.4));
		P.Box(Where, Size, Look::C(0.93f, 0.88f, 0.76f, 0.94f));
		for (int32 K = 0; K < Lines.Num(); ++K) P.Middle(Lines[K], Where + FVector2f(Size.X / 2, 6 + K * 25), 21, Look::C(0.10f, 0.06f, 0.04f));
		P.Alpha = 1;
	};
	if (Now < H.HouseUntil + 0.4 && H.HouseAt.bSeen) Bubble(H.House, H.HouseFrom, H.HouseUntil, [&](const FVector2f& Size) { return At(H.HouseAt) - FVector2f(Size.X / 2, Size.Y); });

	// Plates
	for (int32 I = 0; I < H.Plates.Num(); ++I)
	{
		const FHud::FPlate& Q = H.Plates[I];
		const bool bPlate = Q.Plate.bSeen && !Q.bGone;
		const FString Money = Str(FMath::RoundToInt64(Q.Shown));
		const float Wide = FMath::Max(P.Size(Q.Name, 19).X, P.Size(Money, 28).X) + 28;
		const FVector2f Big(Wide, 62);
		FVector2f Mid = At(Q.Plate);
		// Whoever sits at the edge of the picture is still named in full.
		const float Side = Wide / 2 + 10;
		Mid.X = Mid.X < Side ? Side + FMath::Min(0.0f, Mid.X) : Mid.X > View.X - Side ? View.X - Side + FMath::Max(0.0f, Mid.X - View.X) : Mid.X;
		const FVector2f Corner = Mid - Big / 2;
		if (bPlate)
		{
			P.Alpha = Q.bOut ? 0.45f : 1;
			P.Box(Corner, Big, Q.bActive ? Look::C(0.10f, 0.055f, 0.02f, 0.88f) : Look::C(0.03f, 0.02f, 0.017f, 0.72f), Q.bActive ? Look::Brass : Look::Fade(Look::Brass, 0.2f), Q.bActive ? 2 : 1);
			P.Middle(Q.Name, FVector2f(Mid.X, Corner.Y + 5), 19, Look::Dim);
			P.Middle(Money, FVector2f(Mid.X, Corner.Y + 24), 28, Look::Cream);
			P.Alpha = 1;
			if (H.Clock == I)
			{
				const float K = FMath::Clamp(H.Left / H.Total, 0.0, 1.0);
				const FLinearColor Colour = H.Left > 10 ? Look::Brass : FMath::Lerp(Look::Red, Look::C(1, 0.9f, 0.5f), 0.5f + 0.5f * FMath::Sin(float(H.Left) * 12));
				P.Box(FVector2f(Corner.X, Corner.Y + Big.Y + 3), FVector2f(Wide, 6), Look::C(0, 0, 0, 0.5f), FLinearColor::Transparent, 0, 1);
				P.Box(FVector2f(Corner.X, Corner.Y + Big.Y + 3), FVector2f(Wide * K, 6), Colour, FLinearColor::Transparent, 0, 1);
			}
		}
		if (Q.Plate.bSeen && Now < Q.SayUntil + 0.5)
		{
			P.Alpha = Gone(Q.SayUntil, 0.5);
			// Mine goes above the box that tells what I hold.
			const float Half = P.Size(Q.Say, 30).X / 2 + 16;
			P.Middle(Q.Say, FVector2f(I ? Mid.X : FMath::Max(Mid.X, Half), I || !bHand ? Corner.Y - 42 : View.Y - 256), 30, Q.SayColour, 10);
			P.Alpha = 1;
		}
		if (bPlate && Now < Q.QuoteUntil + 0.4)
		{
			Bubble(Q.Quote, Q.QuoteFrom, Q.QuoteUntil, [&](const FVector2f& Size) { return I ? FVector2f(Mid.X - Size.X / 2, Corner.Y + Big.Y + 14) : FVector2f(28, View.Y - Size.Y - 264); });
		}
	}

	// Corners
	TArray<FString> Info;
	H.Info.ParseIntoArrayLines(Info);
	// Snow and lamps are as light as the letters, so they get something dark to stand on.
	float Broad = 0;
	for (const FString& L : Info) Broad = FMath::Max(Broad, P.Size(L, 22).X);
	if (Broad > 0) P.Box(FVector2f(16, 14), FVector2f(Broad + 24, Info.Num() * 27 + 14), Look::C(0.03f, 0.02f, 0.017f, 0.5f));
	for (int32 I = 0; I < Info.Num(); ++I) P.Text(Info[I], FVector2f(28, 20 + I * 27), 22, Look::Fade(Look::Cream, 0.8f), 6);
	const TPair<FString, FString> Hints[] = {{TEXT("Esc"), T(TEXT("menu"))}, {TEXT("T"), T(TEXT("talk"))}, {T(TEXT("rmb")), T(TEXT("peek"))}, {TEXT("G"), T(TEXT("tip"))}};
	Broad = 0;
	for (const TPair<FString, FString>& L : Hints) Broad = FMath::Max(Broad, P.Key(L.Key, L.Value, FVector2f(0, 0), 18, Look::Cream, false));
	P.Box(FVector2f(View.X - 40 - Broad, 14), FVector2f(Broad + 24, 140), Look::C(0.03f, 0.02f, 0.017f, 0.5f));
	P.Alpha = 0.75f;
	for (int32 I = 0; I < 4; ++I)
	{
		const float Wide = P.Key(Hints[I].Key, Hints[I].Value, FVector2f(0, 0), 18, Look::Cream, false);
		P.Key(Hints[I].Key, Hints[I].Value, FVector2f(View.X - 28 - Wide, 22 + I * 34), 18);
	}
	P.Alpha = 1;
	if (!H.Late.IsEmpty()) P.Middle(H.Late, FVector2f(View.X / 2, 24), 24, Look::C(1, 0.62f, 0.35f), 8);

	// What you are holding
	if (bHand)
	{
		const float Wide = FMath::Max(P.Size(H.Hand, 32).X, P.Size(T(TEXT("your_hand")), 19).X) + 32;
		const FVector2f Where(28, View.Y - 138 - 76);
		P.Box(Where, FVector2f(Wide, 76), Look::C(0.035f, 0.024f, 0.02f, 0.80f), Look::Fade(Look::Brass, 0.25f), 1);
		P.Text(T(TEXT("your_hand")), Where + FVector2f(16, 7), 19, Look::Dim);
		P.Text(H.Hand, Where + FVector2f(16, 29), 32, Look::Brass);
	}

	// Result
	if (Now < H.BannerUntil + 0.5)
	{
		P.Alpha = FMath::Min(float(FMath::Clamp((Now - H.BannerFrom) / 0.2, 0.0, 1.0)), Gone(H.BannerUntil, 0.5));
		P.Middle(H.Banner, FVector2f(View.X / 2, 96), 58, Look::Brass, 10, Words::bChinese ? Look::EFace::Plain : Look::EFace::Show);
		P.Middle(H.Small, FVector2f(View.X / 2, 170), 28, Look::Cream, 10);
		P.Alpha = 1;
	}

	// Your turn
	if (H.bAsking)
	{
		P.Alpha = FMath::Clamp((Now - H.Asked) / 0.15, 0.0, 1.0);
		struct FCap { FString Cap, What; FLinearColor Colour; };
		TArray<FCap> Main = {{TEXT("F"), T(TEXT("fold")), Look::Fade(Look::Cream, H.CanCheck() ? 0.35f : 1.0f)}, {T(TEXT("space")), H.CallText(), Look::Cream}};
		if (H.CanRaise()) Main.Add({TEXT("R"), H.RaiseText(), Look::Brass});
		const TArray<FCap> Quick = {{T(TEXT("wheel")), T(TEXT("chips")), Look::Cream}, {TEXT("Z"), T(TEXT("min")), Look::Cream}, {TEXT("X"), T(TEXT("half_pot")), Look::Cream}, {TEXT("C"), T(TEXT("pot")), Look::Cream}, {TEXT("V"), T(TEXT("max")), Look::Cream}};
		const auto Long = [&P](const TArray<FCap>& Caps, float Px, float Gap) {
			float W = -Gap;
			for (const FCap& C : Caps) W += Gap + P.Key(C.Cap, C.What, FVector2f(0, 0), Px, C.Colour, false);
			return W;
		};
		const bool bClock = H.Clock == 0;
		const float Row = Long(Main, 32, 30) + (bClock ? 68 : 0), Row2 = H.CanRaise() ? Long(Quick, 19, 18) : 0;
		const FVector2f Big(FMath::Max(Row, Row2) + 32, H.CanRaise() ? 108 : 66), Corner = View - FVector2f(28, 28) - Big;
		P.Box(Corner, Big, Look::C(0.035f, 0.024f, 0.02f, 0.80f), Look::Fade(Look::Brass, 0.25f), 1);
		float X = Corner.X + 16;
		for (const FCap& C : Main) X += 30 + P.Key(C.Cap, C.What, FVector2f(X, Corner.Y + 15), 32, C.Colour);
		if (bClock) P.Text(Str(FMath::CeilToInt(H.Left)), FVector2f(Corner.X + Big.X - 52, Corner.Y + 14), 34, Look::Fade(Look::Red, H.Left <= 10 ? 1.0f : 0.6f));
		X = Corner.X + 16;
		const float Alpha = P.Alpha;
		P.Alpha *= 0.75f;
		if (H.CanRaise()) for (const FCap& C : Quick) X += 18 + P.Key(C.Cap, C.What, FVector2f(X, Corner.Y + 70), 19, C.Colour);
		P.Alpha = Alpha;
	}
	P.Alpha = 1;

	// The talk wheel
	if (H.bWheel)
	{
		const FVector2f Mid = View / 2;
		const float Grow = FMath::Lerp(0.9f, 1.0f, float(FMath::Clamp((Now - H.Opened) / 0.1, 0.0, 1.0)));
		const FSlateResourceHandle White = FSlateApplication::Get().GetRenderer()->GetResourceHandle(*Look::White());
		const FSlateRenderTransform& To = G.GetAccumulatedRenderTransform();
		const auto Way = [](float A, float R) { return FVector2f(FMath::Cos(A) * R, FMath::Sin(A) * R); };
		for (int32 K = 0; K < 8; ++K)
		{
			const float A = TWO_PI * K / 8 - HALF_PI;
			const bool bOn = K == H.Pick;
			TArray<FSlateVertex> V;
			TArray<SlateIndex> Index;
			TArray<FVector2f> Edge, Inner;
			const FColor Fill = (bOn ? Look::C(0.40f, 0.09f, 0.05f, 0.97f) : Look::C(0.05f, 0.035f, 0.028f, 0.95f)).ToFColor(true);
			for (int32 J = 0; J <= 16; ++J)
			{
				const FVector2f O = (Mid + Way(A + (J / 16.0f - 0.5f) * (TWO_PI / 8 - 0.03f), bOn ? 262 : 250) * Grow) * S, N = (Mid + Way(A + (J / 16.0f - 0.5f) * (TWO_PI / 8 - 0.07f), 92) * Grow) * S;
				V.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(To, O, FVector2f(0.5f, 0.5f), Fill));
				V.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(To, N, FVector2f(0.5f, 0.5f), Fill));
				if (J) for (const int32 Q : {J * 2 - 2, J * 2 - 1, J * 2, J * 2 - 1, J * 2 + 1, J * 2}) Index.Add(Q);
				Edge.Add(O);
				Inner.Insert(N, 0);
			}
			FSlateDrawElement::MakeCustomVerts(Out, P.Layer++, White, V, Index, nullptr, 0, 0);
			Edge.Append(Inner);
			const FVector2f First = Edge[0];
			Edge.Add(First);
			FSlateDrawElement::MakeLines(Out, P.Layer++, G.ToPaintGeometry(), Edge, ESlateDrawEffect::None, bOn ? Look::Brass : Look::Fade(Look::Brass, 0.3f), true, (bOn ? 2.0f : 1.0f) * S);
			const float Px = bOn ? 27 : 24;
			P.Middle(T(TEXT("w_") + (K == 7 ? H.Kind : FHud::What()[K])), Mid + Way(A, 174) - FVector2f(0, Px * 0.6f), Px, bOn ? FLinearColor::White : Look::Cream);
			P.Middle(Str(K + 1), Mid + Way(A, 112) - FVector2f(0, 10), 17, Look::Fade(Look::Cream, 0.4f));
		}
		P.Box(Mid - FVector2f(80, 80), FVector2f(160, 160), Look::C(0.03f, 0.02f, 0.017f, 0.9f), FLinearColor::Transparent, 0, 80);
		FSlateDrawElement::MakeBox(Out, P.Layer++, P.Place(Mid - FVector2f(64, 70), FVector2f(128, 140)), Look::Portrait(H.Kind));
		P.Box(Mid + FVector2f(H.Pointer) * 0.55f - FVector2f(6, 6), FVector2f(12, 12), Look::Brass, FLinearColor::Transparent, 0, 6);
	}
	return P.Layer;
}

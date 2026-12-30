#include "Game.h"
#include "Stage.h"
#include "Voices.h"
#include "Words.h"

using NoHouseCore::S;
using Words::Str;
using Words::T;

namespace
{
	const double TurnLong = 45;
	const double Down = FMath::DegreesToRadians(-25.5);     // how a head hangs over cards
}

FSpot FEye::See(const FVector& P, double Aspect) const
{
	const FVector V = Axes().Back(P - At);
	if (V.Z > -0.05) return {};
	const double K = 1 / (-V.Z * FMath::Tan(FMath::DegreesToRadians(Fov / 2)));
	return {FVector2D(0.5 + 0.5 * V.X * K / Aspect, 0.5 - 0.5 * V.Y * K), true};
}

FGame::FGame(FStage& InStage, FVoices& InSound, const FSeating& InWho) : Who(InWho), Hud(InSound), Stage(InStage), Sound(InSound), Id(InWho.Room)
{
	Table = MakeUnique<FTable>(Stage, Sound, Who.Kinds, true, Who.Shift);
	for (int32 I = 0; I < N(); ++I)
	{
		if (Who.bOnline && I && !Who.Bots.Contains(I)) Table->Looks.Add(I, FVector2D(0, -0.35));
		FHud::FPlate P;
		P.Name = I ? (Who.Names.IsValidIndex(I) ? Who.Names[I] : T(Who.Kinds[I])) : T(TEXT("you"));
		// So that nobody takes the regulars for real people.
		if (I && (!Who.bOnline || Who.Bots.Contains(I))) P.Name += TEXT(" \u00B7 ") + T(TEXT("bot"));
		P.Amount = 1000;
		Hud.Plates.Add(P);
		Table->Stacks[I].Set(1000);
	}
	Stacks.Init(1000, N());
	Owed.Init(0, N());
	Out.Init(false, N());
	Hud.Kind = Who.Kinds[0];
	Hud.Chose = [this](const FString& Kind, int64 To) {
		if (Kind != TEXT("raise")) Table->TakeBack(Stacks[0]);
		Tell(TEXT("act"), {{TEXT("kind"), S(Kind)}, {TEXT("to"), NoHouseCore::N(To)}});
		bAnswered = true;
	};
	Hud.Counted = [this](int64 To) { Table->CountOut(To - Mine, Stacks[0]); };
	Hud.Talk = [this](int32 What) {
		if (!Table->Live[0] || Time - Said.FindRef(0) < 2.5) return;
		const int32 Line = What + 8 * FMath::RandHelper(3);
		if (Who.bOnline) Tell(TEXT("emote"), {{TEXT("what"), NoHouseCore::N(Line)}});
		Shout(0, Line);
		Banter(0, 0.35, {4, 5, 6, 7});
	};
	Hud.Tip = [this] {
		if (!Table->Live[0] || Time - Asked < 0.4) return;
		Asked = Time;
		Tell(TEXT("tip"));
		if (bInHand && !Out[0]) Hud.Say(0, T(TEXT("tip_wait")), Look::Dim, 2.2);
		else if (Owed[0] + Sb > FMath::Min(Stacks[0] - 4 * Bb, 3 * Bb)) Hud.Say(0, T(TEXT("tip_poor")), Look::Dim, 2.2);
	};
	if (!Id)
	{
		Id = FNews(NoHouseCore::Ask(TEXT("practice"), {{TEXT("seats"), NoHouseCore::N(N())}, {TEXT("stack"), NoHouseCore::N(1000)}, {TEXT("bb"), NoHouseCore::N(10)}, {TEXT("raise_every"), NoHouseCore::N(Who.RaiseEvery)}, {TEXT("short"), NoHouseCore::B(Who.bShort)}, {TEXT("scene"), NoHouseCore::N(Who.Scene)}, {TEXT("demo"), NoHouseCore::B(Who.bDemo)}})).Int(TEXT("id"));
	}
	Run();
}

FGame::~FGame()
{
	Stage.Drama = 0;
	if (!Who.bOnline) Tell(TEXT("close"));
}

void FGame::Tell(const FString& Op, NoHouseCore::FFields Fields) const
{
	Fields.Add({TEXT("id"), NoHouseCore::N(Id)});
	NoHouseCore::Ask(Op, Fields);
}

FString FGame::Name(int32 I) const { return I ? Hud.Plates[I].Name.ToUpper() : T(TEXT("you")); }

TArray<int64> FGame::Stacked(const FNews& E) const
{
	const TArray<int64> All = E.Ints(TEXT("stacks"));
	TArray<int64> My;
	for (int32 I = 0; I < N(); ++I) My.Add(All.Num() == N() ? All[(I + Who.Me) % N()] : 0);
	return My;
}

// ---------------------------------------------------------------- events

void FGame::Feed(const TArray<FNews>& News)
{
	for (int32 K = 0; K < News.Num(); ++K)
	{
		const FNews& E = News[K];
		if (E.Ev == TEXT("begin"))
		{
			// What follows belongs to the next match.
			Stop();
			if (Again) Again(E, TArray<FNews>(News.GetData() + K + 1, News.Num() - K - 1));
			return;
		}
		if (E.Ev == TEXT("late"))
		{
			TArray<FString> Names;
			for (const int64 I : E.Ints(TEXT("seats"))) Names.Add(Hud.Plates[Seat(I)].Name);
			Hud.Late = Names.IsEmpty() ? FString() : Words::Fill(TEXT("waiting"), {FString::Join(Names, TEXT(", ")), Str(E.Int(TEXT("secs")))});
		}
		else if (E.Ev == TEXT("host")) { if (Heir) Heir(int32(E.Int(TEXT("seat")))); }
		else if (E.Ev == TEXT("emote"))
		{
			if (E.Int(TEXT("id")) == 200) Toss(Seat(E));
			else Shout(Seat(E), int32(E.Int(TEXT("id"))));
		}
		else if (E.Ev == TEXT("toss") && E.Int(TEXT("seat")) == Who.Me) Toss(0);
		else if (E.Ev == TEXT("look")) Table->Looks.Add(Seat(E), FVector2D(E.Num(TEXT("yaw")), E.Num(TEXT("pitch"))));
		else if (E.Ev != TEXT("lobby") && E.Ev != TEXT("invite") && E.Ev != TEXT("listing")) Queue.Add(E);
	}
}

FCo FGame::Run()
{
	co_await FTable::Wait(0.6);
	while (!bOver)
	{
		if (!Queue.IsEmpty())
		{
			const FNews E = Queue[0];
			Queue.RemoveAt(0);
			co_await Play(E);
		}
		else if (bNext)
		{
			bNext = false;
			co_await FTable::Wait(0.25);
			Tell(TEXT("next_hand"));
		}
		else co_await FScript::Wait(0);
	}
}

FCo FGame::Play(FNews E)
{
	const FString& Ev = E.Ev;
	if (Ev == TEXT("shuffling"))
	{
		if (Shuffles++ == 0)
		{
			Table->Clear();
			Hud.Hand.Reset();
		}
		Hud.Say(Seat(E), T(TEXT("shuffles")), Look::Dim, 0.4);
		co_await Table->Shuffle(Seat(E));
	}
	else if (Ev == TEXT("hand_start")) co_await OnHandStart(E);
	else if (Ev == TEXT("bet")) co_await OnBet(E);
	else if (Ev == TEXT("hole"))
	{
		co_await Table->PickUp(E.Words(TEXT("cards")));
		ReadHand();
		if (HandsPlayed < 2) Hud.Say(0, T(TEXT("peek_hint")), Look::Brass, 3.5);
	}
	else if (Ev == TEXT("turn")) co_await OnTurn(E);
	else if (Ev == TEXT("board"))
	{
		co_await BetsIn();
		Level = 0;
		co_await FTable::Wait(0.15);
		if (bShowing && E.List(TEXT("all")).Num() > 3)
		{
			Sound.Play(TEXT("heart"));
			co_await FTable::Wait(0.9);
		}
		co_await Table->OpenBoard(E.Words(TEXT("cards")));
		ReadHand();
	}
	else if (Ev == TEXT("reveal"))
	{
		bShowing = true;
		if (Table->Board.Num() < 5) DramaTo = 1;
		co_await BetsIn();
		co_await Table->Reveal(Seat(E), E.Words(TEXT("cards")));
		co_await FTable::Wait(0.25);
	}
	else if (Ev == TEXT("ranks") && bShowing)
	{
		TSet<int32> Lead;
		for (const int64 I : E.Ints(TEXT("leaders"))) Lead.Add(Seat(I));
		for (const TSharedPtr<FJsonValue>& V : E.List(TEXT("ranks")))
		{
			const TArray<TSharedPtr<FJsonValue>>& R = V->AsArray();
			if (R.Num() < 2) continue;
			const int32 I = Seat(int64(R[0]->AsNumber()));
			Hud.Say(I, T(R[1]->AsString()).ToUpper(), Lead.Contains(I) ? Look::Brass : Look::Dim, 2.6);
			Table->People[I]->Mood = Lead.Contains(I) ? 0.6 : -0.6;
			Table->People[I]->Tense = 0.7;
		}
		co_await FTable::Wait(0.9);
	}
	else if (Ev == TEXT("refund"))
	{
		const int32 I = Seat(E);
		Pot -= E.Int(TEXT("amount"));
		Stacks[I] = E.Int(TEXT("stack"));
		Hud.Plates[I].Amount = Stacks[I];
		Hud.Plates[I].Bet = 0;
		co_await Table->GiveBack(I, E.Int(TEXT("amount")), Stacks[I]);
	}
	else if (Ev == TEXT("pot")) co_await OnPot(E);
	else if (Ev == TEXT("hand_end")) co_await OnHandEnd();
	else if (Ev == TEXT("left")) co_await OnLeft(Seat(E));
	else if (Ev == TEXT("void")) co_await OnVoid(E);
	else if (Ev == TEXT("cheat"))
	{
		Hud.ShowBanner(Words::Fill(TEXT("cheat"), {Name(Seat(E))}), T(E.Str(TEXT("why"))), 4);
		Sound.Play(TEXT("heart"), 2);
		co_await FTable::Wait(2);
	}
	else if (Ev == TEXT("toss")) Toss(Seat(E));
	else if (Ev == TEXT("tip"))
	{
		// Now it is counted, for everybody at once.
		const int32 I = Seat(E);
		Stacks[I] = E.Int(TEXT("stack"));
		Owed[I] = FMath::Max<int64>(0, Owed[I] - E.Int(TEXT("amount")));
		Show(I);
	}
	else if (Ev == TEXT("removed")) Broke(TEXT("removed"));
	else if (Ev == TEXT("broken")) Broke(TEXT("broken"), T(E.Str(TEXT("why"))));
	else if (Ev == TEXT("failed")) Broke(E.Str(TEXT("why")), E.Str(TEXT("detail")));
	else if (Ev == TEXT("bust")) co_await OnBust(E);
	else if (Ev == TEXT("match_end")) co_await OnMatchEnd(Seat(E, TEXT("winner")));
}

void FGame::Broke(const FString& Why, const FString& Detail)
{
	if (bOver) return;
	bOver = true;
	if (Trouble) Trouble(Why, Detail);
}

void FGame::Shout(int32 I, int32 Line)
{
	if (Line < 1 || Line > 24 || !Table->Live[I] || (Said.Contains(I) && Time - Said[I] < 1.5)) return;
	const FString& What = FHud::What()[(Line - 1) % 8];
	Speak(I, What, (Line - 1) / 8);
	Table->Gesture(I, What);
}

void FGame::Speak(int32 I, const FString& What, int32 Which)
{
	Said.Add(I, Time);
	const TArray<FString> Line = FVoices::Line(Who.Kinds[I], What, Which);
	const FVector From = Table->People[I]->Head->Global().O;
	const double Long = Sound.Say(FString::Printf(TEXT("%s_%s%d"), *Who.Kinds[I], *What, Which), I ? &From : nullptr);
	Table->People[I]->Speaking = Long;
	Hud.Quote(I, Line[Words::bChinese ? 1 : 0], Long + 1);
}

void FGame::HouseSpeak(const FString& What, int32 Of, double Chance)
{
	if (Time - HouseSaid < 6 || FMath::FRand() > Chance) return;
	HouseSaid = Time;
	const int32 Which = FMath::RandHelper(Of);
	const FVector From = Table->House->Head->Global().O;
	const double Long = Sound.Say(FString::Printf(TEXT("fox_%s%d"), *What, Which), &From);
	Table->House->Speaking = Long;
	Hud.HouseSays(FVoices::Line(TEXT("fox"), What, Which)[Words::bChinese ? 1 : 0], Long + 1);
}

void FGame::Show(int32 I)
{
	Hud.Plates[I].Amount = FMath::Max<int64>(0, Stacks[I] - Owed[I]);
	Table->Stacks[I].Set(Hud.Plates[I].Amount);
}

void FGame::Toss(int32 I)
{
	// Everybody sees it fly at once. The rules take it from the match when the next hand starts.
	if (!Table->Live[I]) return;
	Owed[I] += Sb;
	Show(I);
	Table->Tip(I, Sb);
	Hud.Say(I, T(TEXT("tips")) + TEXT(" ") + Str(Sb), Look::Brass, 1.6);
	if (HandsPlayed < 1 || FMath::FRand() < 0.7) Script.After(2.2, [this] { HouseSpeak(TEXT("thanks"), 5); });
}

FCo FGame::Banter(int32 From, double Chance, TArray<int32> What)
{
	// In practice the regulars talk among themselves. Online every bot does so from the host's computer, so that all hear the same.
	if (Who.bOnline || FMath::FRand() > Chance) co_return;
	TArray<int32> Free;
	for (int32 K = 1; K < N(); ++K) if (K != From && Table->Live[K] && !(Said.Contains(K) && Time - Said[K] < 9)) Free.Add(K);
	if (Free.IsEmpty()) co_return;
	const int32 I = Free[FMath::RandHelper(Free.Num())];
	co_await FScript::Wait(FMath::FRandRange(1.2, 3.0));
	if (!bOver && Table->Live[I]) Shout(I, What[FMath::RandHelper(What.Num())] + 8 * FMath::RandHelper(3));
}

FCo FGame::Boast(int32 I)
{
	if (Who.bOnline || FMath::FRand() > 0.22) co_return;
	co_await FScript::Wait(0.8);
	static const int32 Lines[] = {4, 8, 7, 4};
	if (!bOver && Table->Live[I]) Shout(I, Lines[FMath::RandHelper(4)] + 8 * FMath::RandHelper(3));
}

void FGame::Activate(int32 I)
{
	Table->Active = I;
	Due = -1;
	for (const TSharedPtr<FAshtray>& A : Table->Trays) A->Stub();
	for (int32 K = 0; K < N(); ++K)
	{
		Hud.Plates[K].bOut = Out[K];
		Hud.Plates[K].bActive = K == I;
	}
}

void FGame::Money(const TArray<int64>& All)
{
	Stacks = All;
	for (int32 I = 0; I < N(); ++I)
	{
		Hud.Plates[I].Bet = 0;
		Show(I);
	}
}

FCo FGame::OnHandStart(FNews E)
{
	Hud.Hand.Reset();
	if (!Shuffles) Table->Clear();
	Shuffles = 0;
	bInHand = true;
	const int64 Was = Bb;
	Bb = E.Int(TEXT("bb"));
	Sb = FMath::Max<int64>(1, E.Int(TEXT("sb")));
	Level = Pot = 0;
	bSettling = true;
	if (HandsPlayed == 0) HouseSpeak(TEXT("start"), 3);
	else if (Bb > Was) HouseSpeak(TEXT("up"), 2);
	Money(Stacked(E));
	for (int32 I = 0; I < N(); ++I) Out[I] = Stacks[I] == 0;
	Activate(-1);
	Table->SetButton(Seat(E, TEXT("button")));
	Hud.Info = FString::Printf(TEXT("%s %lld / %lld"), *T(TEXT("blinds")), E.Int(TEXT("sb")), Bb);
	if (Who.bShort) Hud.Info += TEXT("   \u00B7   ") + T(TEXT("short_deck"));
	if (E.Int(TEXT("hands_to_raise")) > 0) Hud.Info += TEXT("   \u00B7   ") + Words::Fill(TEXT("next_up"), {Str(E.Int(TEXT("hands_to_raise")))});
	Hud.Info += TEXT("\n") + Words::Fill(TEXT("hand_n"), {Str(E.Int(TEXT("hand")))});
	co_await Table->Cut();
	Order.Reset();
	for (const int64 I : E.Ints(TEXT("order"))) Order.Add(Seat(I));
}

FCo FGame::OnBet(FNews E)
{
	const int32 I = Seat(E);
	const FString Kind = E.Str(TEXT("kind"));
	const int64 Paid = E.Int(TEXT("paid")), Bet = E.Int(TEXT("bet"));
	const bool bAllIn = E.Yes(TEXT("all_in")), bBlind = Kind == TEXT("sb") || Kind == TEXT("bb");
	Pot = E.Int(TEXT("pot"));
	Stacks[I] = E.Int(TEXT("stack"));
	Level = FMath::Max(Level, Bet);
	if (Kind == TEXT("fold"))
	{
		Out[I] = true;
		if (I == 0) Hud.Hand.Reset();
		Hud.Plates[I].bOut = true;
		Hud.Plates[I].bActive = false;
		Hud.Say(I, T(TEXT("fold")), Look::Dim);
		co_await Table->Fold(I);
	}
	else if (Kind == TEXT("check"))
	{
		Hud.Say(I, T(TEXT("check")));
		co_await Table->Check(I);
	}
	else
	{
		const bool bRaise = Kind == TEXT("raise") || Kind == TEXT("bet");
		if (bAllIn) Hud.Say(I, T(TEXT("all_in")) + TEXT("  ") + Str(Bet), Look::Red, 2);
		else Hud.Say(I, bBlind ? T(Kind) : T(Kind) + TEXT(" ") + Str(Kind == TEXT("call") ? Paid : Bet), bRaise ? Look::Brass : Look::Cream);
		Hud.Plates[I].Amount = Stacks[I];
		if (bRaise) Table->People[I]->Talk = 0.6;
		co_await Table->Pay(I, Kind, Paid, Bet, Stacks[I], bAllIn);
		Hud.Plates[I].Bet = Bet;
		if (bAllIn)
		{
			Sound.Play(TEXT("heart"), -2);
			DramaTo = FMath::Max(DramaTo, 0.45);
			Jolt = FMath::Max(Jolt, 0.5);
			if (!bBlind && FMath::FRand() < 0.6 && !(Said.Contains(I) && Time - Said[I] < 4)) Speak(I, TEXT("allin"), Paid % 2);
			else HouseSpeak(TEXT("allin"), 3);
			Banter(I, 0.4, {1, 5, 6});
		}
		else if (Kind == TEXT("raise")) Banter(I, 0.12, {1, 1, 3, 5});
	}
	// Cards come out once both blinds are in.
	if (Kind == TEXT("bb")) co_await Table->Deal(Order);
	else if (Kind != TEXT("sb")) co_await FTable::Wait(0.15);
}

void FGame::ReadHand()
{
	// Names the best hand in the cards I can see.
	Hud.Hand.Reset();
	if (Table->Holes[0].IsEmpty() || Out[0]) return;
	TArray<TSharedPtr<FJsonValue>> Cards;
	for (const TArray<FCardRef>* All : {&Table->Holes[0], &Table->Board}) for (const FCardRef& C : *All) if (!C->Code.IsEmpty()) Cards.Add(S(C->Code));
	if (Cards.Num() < 2) return;
	const FNews H(NoHouseCore::Ask(TEXT("best_hand"), {{TEXT("cards"), MakeShared<FJsonValueArray>(Cards)}, {TEXT("short"), NoHouseCore::B(Who.bShort)}}));
	if (!H.Str(TEXT("rank")).IsEmpty()) Hud.Hand = Words::Hand(H.Str(TEXT("rank")), H.Ints(TEXT("of")));
}

FCo FGame::OnTurn(FNews E)
{
	const int32 I = Seat(E);
	const double Call = E.Num(TEXT("to_call"));
	if (bSettling)
	{
		// Whatever was thrown before this hand is counted by now, or was not taken after all.
		bSettling = false;
		for (int32 K = 0; K < N(); ++K) if (Owed[K]) { Owed[K] = 0; Show(K); }
	}
	Activate(I);
	Table->Ask(I);
	if (Who.bOnline)
	{
		// Everybody has the same time. The others see it burn down.
		Due = Time + TurnLong;
		Table->Trays[I]->Light(TurnLong);
	}
	if (I == 0 && !Who.bDemo)
	{
		Sound.Play(TEXT("turn"), -8);
		bAnswered = false;
		AskedAt = Time;
		Mine = Level - E.Int(TEXT("to_call"));
		Hud.Ask(E, Level, Pot, Bb);
		// The game goes on without me if I take too long, but not because somebody else gets up.
		co_await FScript::Until([this] { return bAnswered || bOver || Queue.ContainsByPredicate([](const FNews& Q) { return Q.Ev != TEXT("left"); }); });
		Hud.bAsking = false;
		if (!bAnswered) Table->TakeBack(Stacks[0]);
		co_return;
	}
	Table->People[I]->Tense = FMath::Clamp(Call / FMath::Max(1.0, double(Stacks[I])) * 1.5, 0.0, 1.0);
	if (Who.bOnline) co_return;
	// Harder decisions take longer.
	const double Think = FMath::FRandRange(0.7, 1.5) + FMath::Min(1.6, Call / FMath::Max(1.0, double(Pot)) * FMath::FRandRange(0.5, 2.2));
	co_await FScript::Wait(Think * FMath::Lerp(1.0, FTable::Tempo, 0.4));
	Tell(TEXT("bot_act"));
}

FCo FGame::BetsIn()
{
	Activate(-1);
	for (FHud::FPlate& P : Hud.Plates) P.Bet = 0;
	co_await Table->Collect(Pot);
}

FCo FGame::OnPot(FNews E)
{
	co_await BetsIn();
	TArray<FPrize> Winners;
	TMap<int32, int64> New;
	int64 Total = 0;
	for (const TSharedPtr<FJsonValue>& V : E.List(TEXT("winners")))
	{
		const TArray<TSharedPtr<FJsonValue>>& W = V->AsArray();
		if (W.Num() < 2) continue;
		const FPrize P{Seat(int64(W[0]->AsNumber())), int64(W[1]->AsNumber())};
		Stacks[P.Seat] += P.Amount;
		New.Add(P.Seat, Stacks[P.Seat]);
		Winners.Add(P);
		Total += P.Amount;
	}
	Pot -= E.Int(TEXT("amount"));
	DramaTo = 0;
	if (Winners.IsEmpty()) co_return;
	TSet<FString> Best;
	for (const TSharedPtr<FJsonValue>& H : E.List(TEXT("best"))) for (const TSharedPtr<FJsonValue>& C : H->AsArray()) Best.Add(C->AsString());
	if (!Best.IsEmpty()) Table->Highlight(Best);
	const FString Rank = E.Str(TEXT("rank"));
	const bool bRank = !Rank.IsEmpty();
	const int32 First = Winners[0].Seat;
	Hud.ShowBanner(Winners.Num() > 1 ? T(TEXT("split")) : First == 0 ? Words::Fill(TEXT("you_win"), {Str(Total)}) : Words::Fill(TEXT("wins"), {Name(First), Str(Total)}), bRank ? T(Rank) : FString(), bRank ? 2.4 : 1.4);
	if (New.Contains(0)) Sound.Play(TEXT("turn"), -4, 1.33);
	for (int32 I = 0; I < N(); ++I)
	{
		if (New.Contains(I)) { if (I) Boast(I); }
		else if (!Out[I])
		{
			Table->People[I]->Mood = -1;
			Table->People[I]->Slump = 0.7;
		}
	}
	if (bRank) co_await FTable::Wait(0.9);
	for (TPair<int32, int64>& P : New) P.Value -= Owed[P.Key];
	co_await Table->Win(Winners, Pot, New);
	for (const TPair<int32, int64>& P : New) Hud.Plates[P.Key].Amount = Stacks[P.Key] - Owed[P.Key];
	co_await FTable::Wait(bRank ? 1.1 : 0.3);
}

FCo FGame::OnHandEnd()
{
	bShowing = false;
	DramaTo = 0;
	Activate(-1);
	bInHand = false;
	++HandsPlayed;
	co_await Table->Gather();
	bNext = true;
	const TArray<int32> Now = MoveTemp(Leaving);
	Leaving.Reset();
	for (const int32 I : Now) co_await DropOut(I);
}

FCo FGame::DropOut(int32 I)
{
	if (!Table->Live[I]) co_return;
	Hud.Plates[I].bGone = true;
	co_await Table->Bust(I);
}

FCo FGame::OnLeft(int32 I)
{
	// Somebody walked out, vanished or was thrown out.
	if (!Table->Live[I]) co_return;
	Out[I] = true;
	Hud.Say(I, T(TEXT("left")), Look::Red, 2);
	if (bInHand) Leaving.Add(I);
	else co_await DropOut(I);
}

FCo FGame::OnVoid(FNews E)
{
	Hud.Hand.Reset();
	Table->Clear();
	Shuffles = 0;
	Pot = 0;
	const int32 Quitter = Seat(E, TEXT("quitter"));
	Hud.ShowBanner(T(TEXT("called_off")), Words::Fill(TEXT("called_sub"), {Name(Quitter)}), 2.6);
	Money(Stacked(E));
	co_await FTable::Wait(1.8);
	co_await OnHandEnd();
	co_await DropOut(Quitter);
}

FCo FGame::OnBust(FNews E)
{
	const int32 I = Seat(E);
	if (I == 0)
	{
		bFalling = true;
		Hud.bShow = false;
	}
	Hud.Plates[I].bGone = true;
	if (I) HouseSpeak(TEXT("bye"), 3, 0.6);
	Script.After(0.9 * FTable::Tempo, [this] { Jolt = 1; });
	co_await Table->Bust(I);
	if (I == 0 && Finished) Finished(int32(E.Int(TEXT("place"))));
}

FCo FGame::OnMatchEnd(int32 Winner)
{
	bOver = true;
	if (!bFalling)
	{
		const TArray<int32> Now = MoveTemp(Leaving);
		Leaving.Reset();
		for (const int32 I : Now) co_await DropOut(I);
	}
	Table->Triumph(Winner);
	co_await FScript::Wait(bFalling ? 0.8 : 3.0);
	if (Winner == 0) { if (Finished) Finished(1); }
	else if (Champion) Champion(Hud.Plates[Winner].Name);
}

// ---------------------------------------------------------------- the player's head

void FGame::Watch()
{
	bWatching = true;
	Hud.bShow = true;
	Hud.Plates[0].bGone = true;
}

void FGame::Mouse(const FVector2D& By, double Sensitivity)
{
	// The mouse is your head, as in a first-person game.
	if (Hud.Push(By)) return;
	FacingTo -= By * 0.0022 * Sensitivity;
	FacingTo.X = FMath::Clamp(FacingTo.X, -1.6, 1.6);
	FacingTo.Y = FMath::Clamp(FacingTo.Y, -0.75, 0.95);
}

void FGame::Tick(double Dt, double Aspect)
{
	Time += Dt;
	if (!bDone) Feed(FNews::Poll(Id));
	Script.Tick(Dt);
	Hud.Tick(Dt);
	Hud.Clock = Due > 0 ? Table->Active : -1;
	Hud.Left = FMath::Max(0.0, Due - Time);
	Hud.Total = TurnLong;
	if (Who.bOnline && Hud.bAsking && Time - AskedAt > TurnLong) Hud.Choose(Hud.CanCheck() ? TEXT("call") : TEXT("fold"));

	const FVector2D Before = Facing;
	Facing = FMath::Lerp(Facing, FacingTo, 1 - FMath::Exp(-Dt * 32));
	Drama = FMath::FInterpTo(Drama, DramaTo, Dt, DramaTo > Drama ? 1.4 : 2.2);
	Stage.Drama = Drama;
	Jolt = FMath::Max(0.0, FMath::Max(Jolt - Dt * 1.9, Stage.Bump > 0.98 ? 0.8 : 0.0));
	// A neck has some weight: the head tips a little into the turn.
	Lag = FMath::FInterpTo(Lag, FMath::Clamp((Facing.X - Before.X) / FMath::Max(Dt, 1e-3), -4.0, 4.0), Dt, 7);
	// When everything is in, one leans in.
	Eye.Fov = Fov * (1 - 0.13 * FMath::SmoothStep(0.0, 1.0, Drama));
	Table->bPeek = Hud.bPeek;
	const FPlace Chair = Table->Seats[0].Root->At;
	const double Ahead = FMath::Atan2(-Chair.B.Z.X, -Chair.B.Z.Z);
	Eye.Yaw = Ahead + Facing.X;
	Hud.bCanPeek = Table->CanPeek();
	if (bWatching || (bFalling && Hud.bPaused))
	{
		Eye.At = Chair * FVector(-FMath::Sin(Time * 0.05) * 0.5, 2.05, -0.36);
		Eye.Pitch = FMath::DegreesToRadians(-38.0) + Facing.Y;
	}
	else
	{
		// To see their cards a person bends down over them.
		const double K = FMath::SmoothStep(0.0, 1.0, Table->Peek);
		// The eyes sit in front of the neck, so whoever turns their head also looks round things.
		const double A = Facing.X, B = Down + Facing.Y;
		const FVector Turned = FVector(0, 1.483, -0.140) + FAxes::Turn(-FMath::RadiansToDegrees(B), FMath::RadiansToDegrees(A), 0) * FVector(0, 0.112, 0.100) + FVector(FMath::Sin(A) * 0.035, 0, 0);
		const FVector Breath(FMath::Sin(Time * 0.53) * 0.0022, FMath::Sin(Time * 1.2) * 0.0026, FMath::Sin(Time * 0.41 + 1) * 0.0020);
		Eye.At = Chair * FMath::Lerp(Turned + Breath + FVector(0, -0.015, 0.05) * Drama, FVector(0, 1.30, 0.14), K) - FVector(0, Table->Fall, 0);
		Eye.Pitch = FMath::Lerp(Down + Facing.Y, FMath::DegreesToRadians(-56.0) + Facing.Y * 0.06, K);
		Eye.Yaw = Ahead + Facing.X * (1 - K * 0.94);
		Eye.Fov = FMath::Lerp(Eye.Fov, 25.0, K);
	}
	{
		const double J = Jolt * Jolt, Q = 1 - 0.8 * Table->Peek;
		Eye.Roll = (-Lag * 0.0042 + J * 0.010 * FMath::Sin(Time * 47)) * Q;
		Eye.Pitch += (J * 0.011 * FMath::Sin(Time * 61 + 1) + 0.0011 * FMath::Sin(Time * 0.77)) * Q;
		Eye.At.Y += J * 0.006 * FMath::Sin(Time * 53) * Q;
		// Sharp is what lies where one looks: on the table, or whoever sits behind it.
		const FVector Way = Eye.Axes() * FVector(0, 0, -1);
		const double Felt = Way.Y < -0.05 ? (0.80 - Eye.At.Y) / Way.Y : 9;
		Eye.Focus = FMath::Lerp(Eye.Focus, FMath::Clamp(Felt, 0.3, 2.3), 1 - FMath::Exp(-Dt * 6));
		Eye.Stop = FMath::Lerp(FMath::Lerp(7.0, 4.0, Drama), 5.6, Table->Peek);
	}
	Table->Eye = Eye.At;
	Table->Tick(Dt);

	// The others see my head turn.
	const FVector2D Now(Eye.Yaw - Ahead, Eye.Pitch);
	if (Who.bOnline && !bDone && Table->Live[0] && Time - ToldAt > 0.1 && (Now - Told).Size() > 0.03)
	{
		Told = Now;
		ToldAt = Time;
		Tell(TEXT("look"), {{TEXT("yaw"), NoHouseCore::N(Now.X)}, {TEXT("pitch"), NoHouseCore::N(Now.Y)}});
	}

	// Where the labels belong
	for (int32 I = 0; I < N(); ++I)
	{
		FHud::FPlate& P = Hud.Plates[I];
		P.BetAt = Eye.See(Table->Bets[I].Node->At.O + Table->Mid.B * FVector(0, 0, 0.055), Aspect);
		if (I == 0) P.Plate = {FVector2D(110.0 / (900 * Aspect), 1 - 84.0 / 900), !bWatching};
		else P.Plate = Eye.See(Table->Spot(I, 0, 0.13, 0.93), Aspect);
		if (!Table->Live[I]) P.Plate.bSeen = false;
	}
	Hud.HouseAt = Eye.See(Table->HouseHead(), Aspect);
	Hud.Pot = Pot;
	Hud.PotAt = Eye.See(Table->PotAt() + Table->Mid.B * FVector(0.05, 0.02, 0), Aspect);
	Hud.bOfferShown = Table->Offer.Amount > 0;
	Hud.OfferAt = Eye.See(Table->Offer.Node->At.O + FVector(0, 0.075, 0), Aspect);
}

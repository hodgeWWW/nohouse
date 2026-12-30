#include "Table.h"
#include "Moves.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Stage.h"
#include "Voices.h"

/**
 * The dealer: shuffles, deals, opens the board, gathers bets and pushes the pot.
 * All of it is for show. The real deck is shuffled by everybody together and
 * nobody can read it, the dealer least of all.
 */
namespace
{
	const FVector Holding(0.155, Y + 0.075, 0.36), HoldTurn(-84, -38, 10);
	const FVector LeftRest(0.27, Y + 0.022, 0.42);
	const FVector ParkHead(-0.42, Y, 0.62), ParkTail(-0.42, Y + 0.012, 0.40);

	/** The dealer is at it till this goes out of scope. */
	struct FWork
	{
		int32& N;
		FWork(int32& In) : N(In) { ++N; }
		~FWork() { --N; }
	};

	/** How a hand holds the rake whose head is at HEAD; all as the dealer has it. */
	FPlace OnRake(const FVector& Head)
	{
		const FVector Flat2(Head.X + 0.17, 0, Head.Z - 0.10);
		const double Far = Flat2.Size();
		const FVector Way = Far > 1e-3 ? Flat2 / Far : FVector(0, 0, 1);
		FVector Hand = FVector(-0.17, 0, 0.10) + Way * FMath::Clamp(Far - 0.30, 0.16, 0.40);
		Hand.Y = Y + 0.17;
		const FVector D = (Head + FVector(0, 0.03, 0) - Hand).GetSafeNormal(1e-9, FVector(0, 0, 1));
		// Thumb along the stick, knuckles half forward.
		const FVector Palm = -FVector::CrossProduct(D, FVector(0, 1, 0)).GetSafeNormal(1e-9, FVector(-1, 0, 0));
		FVector Low = FVector::CrossProduct(D, Palm).GetSafeNormal(1e-9, FVector(0, -1, 0));
		if (Low.Y > 0) Low = -Low;
		const double A = FMath::DegreesToRadians(50.0);
		const FVector Up = -(Low * FMath::Cos(A) + D * FMath::Sin(A));
		return {{FVector::CrossProduct(Up, Palm), Up, Palm}, Hand};
	}

	FAxes Yaw(double Radians) { return FAxes::About(FVector(0, 1, 0), Radians); }
}

void FTable::SetUpHouse()
{
	HouseRoot = World.Add();
	HouseRoot->At.O = FVector(0, 0, -1.09);
	Parts::Add(*HouseRoot, TEXT("chair"));
	// Dressed for the place.
	House = MakeShared<FPuppet>(*HouseRoot, TEXT("fox") + (FStage::Names().Contains(Stage.Name) ? Stage.Name : FStage::Names()[0]), false);
	HouseHand[0] = LeftRest;
	HouseHand[1] = HouseRight;
	HouseWrist[0] = HouseWrist[1] = Turned(Flat);
	House->Gaze = FVector(0, 1.2, 1);

	const FNodeRef Tray = Parts::Add(World, TEXT("tray"));
	Tray->At.O = Near(0, Y - 0.0015, 0.432);
	const FNodeRef Rows = Tray->Add();
	TArray<FPlace> Where;
	TArray<int32> What;
	static const int32 Kind[8] = {0, 1, 1, 2, 2, 3, 4, 5};
	for (int32 R = 0; R < 8; ++R)
	{
		// They stand on their edges, one row for each colour.
		for (int32 K = 0; K < 21 - (R * 5) % 7; ++K)
		{
			What.Add(Kind[R]);
			Where.Add({FAxes::Turn(90, 0, 0) * Yaw(FMath::FRand() * 6.28), FVector(-0.175 + R * 0.05, 0.0245, -0.062 + K * 0.0057)});
		}
	}
	FChips::Paint(Rows, Where, What);

	TipBox = Parts::Add(World, TEXT("tipbox"));
	TipBox->At.O = Near(-0.285, Y - 0.001, 0.43);
	TipChips = TipBox->Add();

	RakeHead = Parts::Add(World, TEXT("rake_head"));
	RakeRod = Parts::Add(World, TEXT("rake_rod"));
	RakeGrip = Parts::Add(World, TEXT("rake_grip"));
	RakeAt = ParkHead;
	RakeYaw = PI;

	Deck->At = FPlace{FAxes(), Near(0, Y, 0.585)}.Scaled(1.05);
}

// ---------------------------------------------------------------- every frame

FPlace FTable::DeckInHand() const
{
	return House->HandNode(0)->Global() * FPlace{FAxes::Turn(90, 0, 0) * FAxes::Turn(0, 18, 0), FVector(0.004, -0.085, 0.030)}.Scaled(1.05);
}

void FTable::TickHouse(double Dt)
{
	FPuppet& P = *House;
	if (Time < WatchedTill) P.Gaze = Watched;
	else if (Active >= 0) P.Gaze = FMath::Fmod(Time, 5.2) < 1.1 ? Near(0, 0.8, 0.6) : HeadPos(Active);
	else P.Gaze = Mid * FVector(0, 0.8, 0);
	for (int32 S = 0; S < 2; ++S)
	{
		P.Hand[S] = HouseHand[S];
		P.Wrist[S] = HouseWrist[S];
	}
	const double Firm = InOut(Raking);
	if (Raking > 0)
	{
		const FPlace H = OnRake(RakeAt);
		P.Hand[1] = FMath::Lerp(HouseHand[1], H.O, Firm);
		P.Wrist[1] = FQuat::Slerp(HouseWrist[1], H.B.Quat(), Firm);
	}
	P.Tick(Dt);
	if (bHolding) Deck->At = DeckFrom.Towards(DeckInHand(), InOut(InHand));

	// The rod runs from the head of the rake to the hand, however long that is.
	const FVector Head = HouseRoot->At * RakeAt, Top = Head + FVector(0, 0.030, 0);
	const FVector Tail = FMath::Lerp(HouseRoot->At * ParkTail, P.HandNode(1)->Global() * FVector(0, -0.066, 0.022), Firm);
	const double Long = FMath::Max(0.05, (Tail - Top).Size());
	const FVector Z = (Tail - Top).GetSafeNormal(1e-9, FVector(0, 0, -1));
	const FVector X = FVector::CrossProduct(FVector(0, 1, 0), Z).GetSafeNormal(1e-9, FVector(1, 0, 0));
	const FAxes B{X, FVector::CrossProduct(Z, X), Z};
	RakeHead->At = {Yaw(RakeYaw), Head};
	RakeRod->At = {B.Scaled(FVector(1, 1, Long)), Top};
	RakeGrip->At = {B, Top + Z * (Long - 0.06)};
}

// ---------------------------------------------------------------- hands

FVector FTable::Toward(const FVector& What, double Most, double H) const
{
	const FVector To = HouseRoot->At.Back(What), From(-0.17, 0, 0);
	FVector D(To.X - From.X, 0, To.Z - From.Z);
	D = D.GetClampedToMaxSize(Most);
	return FVector(From.X + D.X, Y + H, FMath::Max(0.34, From.Z + D.Z));
}

void FTable::HouseRest(double D)
{
	House->Lean = 0;
	House->Grip(1, EGrip::Rest);
	House->Grip(0, bHolding ? EGrip::Hold : EGrip::Rest);
	Reach(-1, 1, HouseRight, Flat, D);
	if (bHolding) Reach(-1, 0, Holding, HoldTurn, D);
	else Reach(-1, 0, LeftRest, Flat, D);
}

void FTable::Hold(bool bIn, double D)
{
	if (bIn == bHolding) return;
	bHolding = bIn;
	House->Grip(0, bIn ? EGrip::Hold : EGrip::Rest);
	if (!bIn)
	{
		Reach(-1, 0, LeftRest, Flat, D);
		return;
	}
	DeckFrom = Deck->At;
	InHand = 0;
	Move(D, [this](double K) { InHand = K; });
	Reach(-1, 0, Holding, HoldTurn, D);
}

FCo FTable::Ask(int32 I)
{
	if (HouseWork > 0 || I >= N) co_return;
	const int32 Mine = ++HouseTurn;
	const FVector To = HouseRoot->At.Back(HeadPos(I)) - FVector(-0.15, 0, 0.42);
	const double Way = FMath::Clamp(FMath::Atan2(To.X, To.Z), -1.25, 1.1);
	Reach(-1, 1, FVector(-0.14 + FMath::Sin(Way) * 0.12, Y + 0.085, 0.44 + FMath::Cos(Way) * 0.10), FVector(-72, FMath::RadiansToDegrees(Way), 0), 0.26);
	co_await Wait(0.75);
	if (HouseTurn == Mine && HouseWork == 0) HouseRest();
}

// ---------------------------------------------------------------- cards

void FTable::Pitch(const FCardRef& C, const FPlace& To, double D, double Turns)
{
	// Skimmed over the felt, spinning, as if it weighed nothing.
	const FNodeRef Node = C->Node;
	const FPlace A = Node->Global();
	Move(D, [Node, A, To, Turns](double T) {
		if (!Node->Up) return;
		const double K = OutCubic(T);
		FPlace X = A.Towards(To, K);
		X.B = Yaw(Turns * TWO_PI * (1 - K)) * X.B;
		// Down to the felt early, then it slides.
		X.O.Y = FMath::Lerp(A.O.Y, To.O.Y, FMath::Min(1.0, K * 1.6)) + FMath::Sin(FMath::Min(1.0, K * 1.6) * PI) * 0.012;
		Node->At = X;
	});
}

FCo FTable::Riffle()
{
	// Two halves side by side, let run into each other from the thumbs.
	const FVector C = Near(0, Y, 0.585);
	const double High = 0.0168;
	const int32 Count = 20;
	Deck->At = FPlace{FAxes(), C}.Scaled(1.05);
	FNodeRef Half[2], Heap = Parts::Add(World, TEXT("deck"));
	for (FNodeRef& H : Half) H = Parts::Add(World, TEXT("deck"));
	TArray<FNodeRef> Cards;
	for (int32 I = 0; I < Count; ++I)
	{
		Cards.Add(Parts::Add(World, TEXT("card_back"), false));
		Cards[I]->bShow = false;
	}
	Deck->bShow = Heap->bShow = false;
	const auto Halves = [Half, C, High](double Apart, double Left) {
		for (int32 S = 0; S < 2; ++S)
		{
			const double W = S ? -1 : 1;
			Half[S]->bShow = Left > 0.03;
			Half[S]->At = {(Yaw(W * Apart * 0.24)).Scaled(FVector(1.05, 1.05 * 0.5 * FMath::Max(0.03, Left), 1.05)), C + FVector(W * Apart * 0.052, S ? (1 - Apart) * High * 0.5 : 0, 0)};
		}
	};
	Halves(0, 1);
	for (int32 S = 0; S < 2; ++S)
	{
		House->Grip(S, EGrip::Rest);
		Reach(-1, S, FVector(S ? -0.105 : 0.105, Y + 0.040, 0.545), FVector(82, S ? 212 : 148, 0), 0.16);
	}
	co_await Wait(0.14);
	co_await FScript::Until(Move(0.16, [Halves](double K) { Halves(InOut(K), 1); }));
	Sound.Play(TEXT("riffle"), C, -2, 1.7 / FMath::Max(0.6, Tempo));
	Heap->bShow = true;
	co_await FScript::Until(Move(0.50, [Halves, Heap, Cards, C, High, Count](double K) {
		Halves(1, 1 - K);
		Heap->At = {FAxes().Scaled(FVector(1.05, 1.05 * FMath::Max(0.02, K), 1.05)), C};
		for (int32 I = 0; I < Count; ++I)
		{
			const double T = (K - 0.78 * I / Count) / 0.22, W = I % 2 ? -1 : 1;
			Cards[I]->bShow = T > 0 && T < 1;
			if (!Cards[I]->bShow) continue;
			const double Q = InOut(T);
			const FVector From(W * 0.050, High * (0.5 * (1 - K) + 0.35), 0), To(0, High * K + 0.001, 0);
			Cards[I]->At = FPlace{Yaw(W * 0.24 * (1 - Q)) * FAxes::Turn(0, 0, 180 + W * 26 * FMath::Sin(Q * PI)), C + FMath::Lerp(From, To, Q) + FVector(0, 0.010 * FMath::Sin(Q * PI), 0)}.Scaled(1.05);
		}
	}));
	for (const FNodeRef& Q : Cards) World.Remove(Q);
	for (const FNodeRef& Q : Half) World.Remove(Q);
	World.Remove(Heap);
	Deck->bShow = true;
	// Squared up with a knock.
	for (int32 S = 0; S < 2; ++S) Reach(-1, S, FVector(S ? -0.078 : 0.078, Y + 0.036, 0.555), FVector(84, S ? 200 : 160, 0), 0.10);
	co_await Wait(0.11);
	Sound.Play(TEXT("tap"), C, -9, 1.3);
	co_await Wait(0.07);
}

FCo FTable::Cut()
{
	const FWork Work(HouseWork);
	++HouseTurn;
	Hold(false, 0.15);
	const FPlace Here = FPlace{FAxes(), Near(0, Y, 0.585)}.Scaled(1.05);
	Watch(Here.O, 2.0 * Tempo);
	if (FVector::Dist(Deck->At.O, Here.O) > 0.02) co_await FScript::Until(Fly(Deck, Here, 0.3, 0.02));
	co_await Riffle();
	Hold(true, 0.24);
	co_await Wait(0.24);
}

FCo FTable::Deal(TArray<int32> Order)
{
	const FWork Work(HouseWork);
	++HouseTurn;
	Hold(true, 0.1);
	House->Lean = 0.25;
	for (int32 K = 0; K < 2; ++K)
	{
		for (const int32 I : Order)
		{
			// The right hand takes one off the top and lets it go towards its owner.
			Watch(HeadPos(I) - FVector(0, 0.25, 0), 0.4);
			Reach(-1, 1, FVector(0.045, Y + 0.112, 0.425), FVector(100, 212, 0), 0.055);
			co_await Wait(0.06);
			const FVector To = HouseRoot->At.Back(Spot(I, 0, 0.54)) - FVector(0.045, 0, 0.425);
			const double Way = FMath::Atan2(To.X, To.Z);
			const FCardRef C = NewCard({FAxes(), Deck->At * FVector(0, 0.022, 0)});
			C->Node->At = FPlace{Yaw(Way), C->Node->At.O}.Scaled(1.05);
			Holes[I].Add(C);
			Pitch(C, Lay(I, K).Scaled(1.05), 0.42, Way > 0 ? -1.0 : 1.0);
			Reach(-1, 1, FVector(0.02 + FMath::Sin(Way) * 0.13, Y + 0.095, 0.44 + FMath::Max(0.0, FMath::Cos(Way)) * 0.13), FVector(97, 180 + FMath::RadiansToDegrees(FMath::Clamp(Way, -0.9, 0.7)), 0), 0.085);
			Sound.Play(FString::Printf(TEXT("card%d"), FMath::RandHelper(3)), Spot(I, 0, 0.7), -5);
			co_await Wait(0.105);
		}
	}
	HouseRest();
	co_await Wait(0.34);
	for (const int32 I : Order) if (I != 0 || !bMe) Glance(I, 0.1 + FMath::FRand() * 1.6);
}

FCo FTable::OpenBoard(TArray<FString> Cards)
{
	const FWork Work(HouseWork);
	++HouseTurn;
	Hold(true, 0.1);
	const auto Top = [this] { return FPlace{FAxes(), Deck->At * FVector(0, 0.022, 0)}.Scaled(1.05); };
	// One is burnt first, unseen.
	Watch(Near(0, 0.8, 0.6), 1.2 * Tempo);
	Reach(-1, 1, FVector(0.045, Y + 0.112, 0.425), FVector(100, 212, 0), 0.12);
	co_await Wait(0.13);
	{
		const FCardRef C = NewCard(Top());
		Pitch(C, FPlace{Yaw(Range(-0.4, 0.4)), Near(0.33 + Range(-0.02, 0.02), Y + 0.001 + Muck.Num() * 0.0011, 0.56)}.Scaled(1.0), 0.26, 0.1);
		Muck.Add(C);
		Sound.Play(TEXT("card1"), Near(0.2, 0.8, 0.55), -9);
		Reach(-1, 1, FVector(0.15, Y + 0.06, 0.52), FVector(95, 160, 0), 0.12);
	}
	co_await Wait(0.18);
	const int32 First = Board.Num();
	const bool bFlop = Cards.Num() > 1;
	TArray<FCardRef> Fresh;
	House->Lean = 0.8;
	for (const FString& Code : Cards)
	{
		Reach(-1, 1, FVector(0.045, Y + 0.112, 0.43), FVector(100, 212, 0), 0.07);
		co_await Wait(0.07);
		const FCardRef C = NewCard(Top());
		C->Set(Code);
		// The first three come down on one heap, are turned together and only then spread.
		FPlace At = BoardAt(bFlop ? First : Board.Num());
		At.O += At.B.Y.GetSafeNormal() * 0.0016 * Fresh.Num();
		Fly(C->Node, At, 0.30, 0.05);
		Reach(-1, 1, Toward(At.O, 0.62, 0.07), FVector(96, 190, 0), 0.13);
		Board.Add(C);
		Fresh.Add(C);
		Sound.Play(FString::Printf(TEXT("card%d"), FMath::RandHelper(3)), At.O, -4);
		co_await Wait(bFlop ? 0.11 : 0.15);
	}
	co_await Wait(0.26);
	for (int32 I = 0; I < N; ++I) if (Live[I] && !Holes[I].IsEmpty()) People[I]->Gaze = Mid * FVector(0, 0.8, 0.05);
	const FVector There = BoardAt(bFlop ? First : Board.Num() - 1).O;
	Watch(There, 1.0 * Tempo);
	for (const FCardRef& C : Fresh) TurnOver(C, 0.36 * Tempo, 0, true);
	Reach(-1, 1, Toward(There, 0.62, 0.10), FVector(150, 200, 0), 0.20);
	Sound.Play(TEXT("flip"), There, -2);
	co_await Wait(0.38);
	if (bFlop)
	{
		Reach(-1, 1, Toward(There, 0.62, 0.045), FVector(92, 180, 0), 0.08);
		co_await Wait(0.10);
		for (int32 K = 1; K < Fresh.Num(); ++K) Fly(Fresh[K]->Node, BoardAt(First + K), 0.34, 0.006);
		Reach(-1, 1, Toward(BoardAt(First + Fresh.Num() - 1).O, 0.62, 0.045), FVector(92, 180, 0), 0.34);
		Sound.Play(TEXT("spread"), There, -3);
		co_await Wait(0.36);
	}
	HouseRest();
	co_await Wait(0.18);
}

FCo FTable::Gather()
{
	TArray<FCardRef> All = MoveTemp(Board);
	Board.Reset();
	for (int32 I = 0; I < N; ++I)
	{
		if (!Holes[I].IsEmpty()) LetGo(I);
		All.Append(Holes[I]);
		Holes[I].Reset();
	}
	All.Append(Muck);
	Muck.Reset();
	if (All.IsEmpty()) co_return;
	const FWork Work(HouseWork);
	++HouseTurn;
	Hold(false, 0.2);
	const FPlace Here = FPlace{FAxes(), Near(0, Y, 0.585)}.Scaled(1.05);
	Fly(Deck, Here, 0.25, 0.02);
	Watch(Mid * FVector(0, 0.8, 0), 0.7 * Tempo);
	House->Lean = 0.8;
	for (int32 S = 0; S < 2; ++S) Reach(-1, S, FVector(S ? -0.30 : 0.30, Y + 0.04, 0.72), FVector(90, S ? 205 : 155, 0), 0.22);
	co_await Wait(0.20);
	Sound.Play(TEXT("fold"), Mid * FVector(0, 0.8, 0), -3);
	for (int32 K = 0; K < All.Num(); ++K)
	{
		const FCardRef C = All[K];
		C->Curl(0);
		if (C->Turned < 0.5) TurnOver(C, 0.24 * Tempo, 1, true);
		FPlace To = Here;
		To.O += FVector(Range(-0.012, 0.012), 0.018 + K * 0.0008, Range(-0.012, 0.012));
		To.B = Yaw(Range(-0.25, 0.25)).Scaled(1.05);
		Fly(C->Node, To, 0.36 + Range(0, 0.10), 0.03);
	}
	for (int32 S = 0; S < 2; ++S) Reach(-1, S, FVector(S ? -0.085 : 0.085, Y + 0.04, 0.57), FVector(86, S ? 205 : 155, 0), 0.40);
	co_await Wait(0.48);
	for (const FCardRef& C : All) Drop(C);
	HouseRest(0.25);
}

FCo FTable::Attract(TArray<int32> Who)
{
	Button->bShow = true;
	while (true)
	{
		TArray<FString> Pack;
		for (const TCHAR R : FString(TEXT("23456789TJQKA"))) for (const TCHAR S : FString(TEXT("shdc"))) Pack.Add(FString::Chr(R) + FString::Chr(S));
		for (int32 I = 0; I < 5; ++I) Pack.Swap(I, FMath::RandRange(I, 51));
		SetButton(Who[FMath::RandHelper(Who.Num())]);
		co_await Cut();
		co_await Deal(Who);
		TArray<int32> In = Who;
		int64 Sum = 0;
		for (int32 Street = 0; Street < 4 && In.Num() > 1; ++Street)
		{
			TArray<FString> Fresh;
			for (int32 K = Street == 1 ? 0 : 1 + Street; Street && K < 2 + Street; ++K) Fresh.Add(Pack[K]);
			if (Street) co_await OpenBoard(Fresh);
			// Somebody bets, or they all knock on the table.
			const int64 Bet = Street == 0 || FMath::FRand() < 0.6 ? int64(FMath::RandRange(2, 9)) * 5 * (Street + 1) : 0;
			for (const int32 I : TArray<int32>(In))
			{
				Active = I;
				Ask(I);
				co_await FScript::Wait(FMath::FRandRange(1.6, 3.8));
				if (Bet && Street && In.Num() > 1 && In[0] != I && FMath::FRand() < 0.25)
				{
					In.Remove(I);
					co_await Fold(I);
				}
				else if (Bet && Stacks[I].Amount > Bet * 2)
				{
					Sum += Bet;
					co_await Pay(I, TEXT("call"), Bet, Bet, Stacks[I].Amount - Bet, false);
				}
				else co_await Check(I);
			}
			Active = -1;
			co_await Collect(Sum);
			co_await FScript::Wait(0.5);
		}
		const int32 W = In[FMath::RandHelper(In.Num())];
		TArray<FPrize> Prize;
		Prize.Add(FPrize{W, Sum});
		TMap<int32, int64> After;
		After.Add(W, Stacks[W].Amount + Sum);
		if (Sum > 0) co_await Win(Prize, 0, After);
		co_await FScript::Wait(1.2);
		co_await Gather();
		for (const int32 I : Who) People[I]->Mood = People[I]->Slump = 0;
		// Nobody goes broke here.
		for (const int32 I : Who) if (Stacks[I].Amount < 300) Stacks[I].Set(Stacks[I].Amount + 600);
		co_await FScript::Wait(1.5);
	}
}

// ---------------------------------------------------------------- chips

FCo FTable::Collect(int64 Total)
{
	bool bAny = false;
	for (const FChips& B : Bets) bAny |= B.Amount > 0;
	if (bAny)
	{
		const FWork Work(HouseWork);
		++HouseTurn;
		// Out with the arm, and everything comes in with it.
		House->Lean = 0.7;
		Watch(PotAt(), 0.8 * Tempo);
		Reach(-1, 1, Toward(PotAt() + FVector(-0.35, 0, 0.1), 0.64, 0.04), FVector(90, 215, 0), 0.20);
		co_await Wait(0.18);
		// Every chip has its place on the heap already; it only has to get there.
		if (Pot.Amount < 0) Pot.Set(0);
		for (FChips& B : Bets)
		{
			if (B.Amount <= 0) continue;
			const int32 First = Pot.At.Num();
			Pot.Pour(B.What);
			TArray<FPlace> From, To;
			for (int32 I = 0; I < B.What.Num(); ++I)
			{
				From.Add(B.Node->At * B.At[I]);
				To.Add(Pot.Node->At * Pot.At[First + I]);
			}
			Slide(B.What, From, To, 0.46, 0.022);
			B.Set(0);
		}
		Reach(-1, 1, Toward(PotAt() + FVector(0.10, 0, -0.1), 0.56, 0.035), FVector(90, 150, 0), 0.40);
		Sound.Play(TEXT("chips_push"), PotAt(), -3);
		for (int32 K = 0; K < 3; ++K) FScript::Now().After((0.20 + K * 0.07) * Tempo, [this, K] { Sound.Play(FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), PotAt(), -7 - K * 2, Range(0.92, 1.15)); });
		co_await Wait(0.46);
		Pot.Draw();
		HouseRest();
	}
	Pot.Set(Total);
}

FCo FTable::Push(FVector From, FVector To, int64 Amount, int64 Left, double D)
{
	FVector Way = To - From;
	Way.Y = 0;
	Way = Way.GetSafeNormal(1e-9, FVector(0, 0, 1));
	const FVector Base = HouseRoot->At.O;
	const auto Behind = [Way, Base](const FVector& Chips) {
		FVector P = Chips - Way * 0.085 - Base;
		P.Y = 0;
		P = P.GetClampedToMaxSize(1.32);
		P.Y = Y;
		return P;
	};
	// Its back is to the hand, whichever way it goes.
	double Turn = FMath::Atan2(-Way.X, -Way.Z);
	const FVector Hand = -(From - Base);
	if (Way.X * Hand.X + Way.Z * Hand.Z > 0) Turn += PI;
	Turn = RakeYaw + FMath::UnwindRadians(Turn - RakeYaw);
	const FVector A = RakeAt, B = Behind(From);
	const double Yaw0 = RakeYaw, Was = Raking;
	House->Grip(1, EGrip::Fist);
	Watch(From, 0.3 * Tempo);
	co_await FScript::Until(Move(0.30, [this, A, B, Turn, Yaw0, Was](double K) {
		Raking = FMath::Max(Was, FMath::Min(1.0, K * 1.8));
		RakeAt = FMath::Lerp(A, B, InOut(K)) + FVector(0, FMath::Sin(K * PI) * 0.07, 0);
		RakeYaw = FMath::Lerp(Yaw0, Turn, InOut(K));
	}));
	Pushed.Node = World.Add();
	Pushed.Node->At = {Mid.B, From};
	Pushed.Amount = -1;
	Pushed.At.Reset();
	Pushed.What.Reset();
	if (Left <= 0 && Pot.Worth() == Amount)
	{
		// All of it: the heap itself starts to move.
		Pushed.At = Pot.At;
		Pushed.What = Pot.What;
		Pushed.Draw();
	}
	else Pushed.Set(Amount);
	Pot.Set(Left);
	const FNodeRef Node = Pushed.Node;
	Watch(To, D * Tempo);
	Sound.Play(TEXT("rake"), From, Amount >= 200 ? 1 : -2);
	co_await FScript::Until(Move(D, [this, Node, From, To, Behind](double K) {
		Node->At.O = FMath::Lerp(From, To, InOut(K));
		RakeAt = Behind(Node->At.O);
		House->Lean = FMath::Clamp((RakeAt.Size() - 0.85) * 1.6, 0.0, 0.9);
	}));
}

void FTable::RakeBack()
{
	const FVector A = RakeAt;
	const double Yaw0 = RakeYaw, Turn = RakeYaw + FMath::UnwindRadians(PI - RakeYaw);
	Move(0.40, [this, A, Yaw0, Turn](double K) {
		RakeAt = FMath::Lerp(A, ParkHead, InOut(K)) + FVector(0, FMath::Sin(K * PI) * 0.06, 0);
		RakeYaw = FMath::Lerp(Yaw0, Turn, InOut(K));
		Raking = 1 - FMath::Clamp((K - 0.7) / 0.3, 0.0, 1.0);
	});
	HouseRest(0.42);
	House->Grip(1, EGrip::Fist);
	FScript::Now().After(0.40 * Tempo, [this] { if (Raking < 0.5) House->Grip(1, EGrip::Rest); });
}

FCo FTable::Take(FPrize W, TArray<int32> What, TArray<FPlace> From, int64 Stack)
{
	for (int32 S = 0; S < 2; ++S) Reach(W.Seat, S, FVector(S ? -0.22 : 0.10, Y + 0.05, 0.42), Flat, 0.50);
	TArray<FPlace> To = FChips::Columns(What, Stacks[W.Seat].Seed);
	for (FPlace& P : To) P = Stacks[W.Seat].Node->At * P;
	for (int32 K = 0; K < 3; ++K) FScript::Now().After((0.18 + K * 0.09) * Tempo, [this, K, W] { Sound.Play(FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), Stacks[W.Seat].Node->At.O, -8, Range(0.95, 1.15)); });
	co_await Slide(What, From, To, 0.55, 0.030);
	Sound.Play(TEXT("chip2"), Stacks[W.Seat].Node->At.O, -4);
	Stacks[W.Seat].Set(Stack);
	Rest(W.Seat);
}

FCo FTable::Win(TArray<FPrize> Winners, int64 LeftInPot, TMap<int32, int64> NewStacks)
{
	const FWork Work(HouseWork);
	++HouseTurn;
	int64 Left = LeftInPot;
	for (const FPrize& W : Winners)
	{
		Left += W.Amount;
		FPuppet& P = *People[W.Seat];
		LetGo(W.Seat);
		P.Mood = 1;
		P.Talk = 1;
	}
	Pot.Set(Left);
	Sound.Play(TEXT("chips_win"), PotAt());
	for (int32 K = 0; K < Winners.Num(); ++K)
	{
		const FPrize W = Winners[K];
		const FPlace To{Mid.B, Spot(W.Seat, 0, W.Seat || !bMe ? 0.64 : 0.74)};
		Left -= W.Amount;
		if (K < 2)
		{
			People[W.Seat]->Lean = 0.9;
			for (int32 S = 0; S < 2; ++S) Reach(W.Seat, S, FVector(S ? -0.14 : 0.14, Y + 0.05, 0.62), Flat, 0.45);
			co_await Push(PotAt(), To.O, W.Amount, Left, K ? 0.42 : 0.55);
			TArray<FPlace> There;
			for (const FPlace& P : Pushed.At) There.Add(Pushed.Node->At * P);
			World.Remove(Pushed.Node);
			Take(W, Pushed.What, There, NewStacks.FindRef(W.Seat));
		}
		else
		{
			Pot.Set(Left);
			const TArray<int32> What = FChips::Change(W.Amount);
			TArray<FPlace> There = FChips::Columns(What, 5);
			for (FPlace& P : There) P = Pot.Node->At * P;
			Take(W, What, There, NewStacks.FindRef(W.Seat));
		}
	}
	RakeBack();
	co_await Wait(0.55);
}

void FTable::IntoBox(int64 Amount)
{
	// It fills up two by two. More than that nobody can see through the brass.
	TipCount = FMath::Min(TipCount + 1, 22);
	TArray<FPlace> Where;
	TArray<int32> What;
	FRandomStream Dice(7);
	int32 Kind = 0;
	for (int32 K = 0; K < 6; ++K) if (ChipKinds[K].Worth <= Amount) Kind = K;
	for (int32 K = 0; K < TipCount; ++K)
	{
		What.Add(K == TipCount - 1 ? Kind : FMath::Clamp(Kind - (K * 7 % 3 == 0 ? 1 : 0), 0, 5));
		Where.Add({FAxes::Turn(Dice.FRandRange(-5.0f, 5.0f), Dice.FRand() * 360, Dice.FRandRange(-5.0f, 5.0f)), FVector((K % 2 ? 0.0205 : -0.0205) + Dice.FRandRange(-0.002f, 0.002f), 0.007 + K / 2 * 0.0060, Dice.FRandRange(-0.010f, 0.010f))});
	}
	FChips::Paint(TipChips, Where, What);
}

FCo FTable::Tip(int32 I, int64 Amount)
{
	if (Amount <= 0) co_return;
	// Thrown over the table, end over end.
	const int32 Turn = ++TurnOf[I];
	FChips C;
	C.Node = World.Add();
	C.Seed = FMath::Rand();
	C.Node->bShow = false;
	C.Set(Amount);
	const FNodeRef Node = C.Node;
	const FVector From = Stacks[I].Node->At.O + FVector(0, 0.03, 0), To = Near(-0.20 + Range(-0.03, 0.03), Y, 0.66 + Range(-0.03, 0.03));
	Reach(I, 1, FVector(-0.22, Y + 0.05, 0.48), Flat, 0.16);
	co_await Wait(0.16);
	Reach(I, 1, FVector(-0.14, Y + 0.16, 0.60), FVector(130, 185, 0), 0.12);
	Node->bShow = true;
	Sound.Play(TEXT("chip0"), From, -4, 1.1);
	const FVector Axis = FVector::CrossProduct(FVector(0, 1, 0), To - From).GetSafeNormal(1e-9, FVector(1, 0, 0));
	co_await FScript::Until(FScript::Now().Tween(0.55, [Node, From, To, Axis](double K) {
		Node->At = {FAxes::About(Axis, K * TWO_PI * 2), FMath::Lerp(From, To, K) + FVector(0, 0.26 * 4 * K * (1 - K), 0)};
	}));
	Sound.Play(TEXT("chip3"), To, -1);
	if (TurnOf[I] == Turn) Rest(I);
	// The dealer sees to it as soon as both hands are free.
	for (int32 K = 0; K < 80 && HouseWork > 0; ++K) co_await FScript::Wait(0.1);
	if (HouseWork == 0)
	{
		const FWork Work(HouseWork);
		++HouseTurn;
		const FVector At = HouseRoot->At.Back(To);
		House->Mood = 0.7;
		Reach(-1, 1, FVector(At.X, Y + 0.03, At.Z - 0.12), Flat, 0.18);
		co_await Wait(0.19);
		House->Grip(1, EGrip::Hold);
		World.Remove(Node);
		FChips Held;
		Held.Node = House->HandNode(1)->Add();
		Held.Node->At = {FAxes::Turn(20, 0, 70), FVector(-0.012, -0.125, 0.030)};
		Held.Set(Amount);
		Watch(HeadPos(I), 1.6 * Tempo);
		House->Nod = 1.2;
		// Tap, tap: that is how one says thank you here.
		for (int32 K = 0; K < 2; ++K)
		{
			Reach(-1, 1, FVector(-0.19, Y + 0.095, 0.40), FVector(100, 180, 0), 0.10);
			co_await Wait(0.10);
			Reach(-1, 1, FVector(-0.19, Y + 0.070, 0.40), FVector(108, 180, 0), 0.07);
			co_await Wait(0.07);
			Sound.Play(TEXT("chip1"), Near(-0.19, 0.8, 0.5), -3, 1.25);
		}
		Reach(-1, 1, FVector(-0.285, Y + 0.185, 0.36), FVector(125, 180, 0), 0.18);
		co_await Wait(0.19);
		House->HandNode(1)->Remove(Held.Node);
		House->Grip(1, EGrip::Rest);
		co_await Wait(0.06);
		Sound.Play(TEXT("tipbox"), TipBox->At.O, -1);
		IntoBox(Amount);
		co_await Wait(0.12);
		HouseRest();
		House->Mood = 0;
	}
	else
	{
		World.Remove(Node);
		IntoBox(Amount);
	}
}

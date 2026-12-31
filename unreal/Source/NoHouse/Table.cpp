#include "Table.h"
#include "Moves.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Texture2D.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Stage.h"
#include "Voices.h"

double FTable::Tempo = 1.7;

// ---------------------------------------------------------------- cards and chips

void FCard::Set(const FString& What)
{
	Code = What;
	Face->bShow = !Code.IsEmpty();
	if (!Code.IsEmpty()) Tint(FLinearColor(0.52f, 0.505f, 0.48f));
}

void FCard::Tint(const FLinearColor& C, float Shine)
{
	if (Code.IsEmpty()) return;
	UMaterialInstanceDynamic* M = Parts::Paint(Face);
	if (!M) return;
	const FString Name = TEXT("T_card_") + Code;
	if (UTexture2D* T = LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Scenes/Textures/%s.%s"), *Name, *Name))) M->SetTextureParameterValue(TEXT("Face"), T);
	M->SetVectorParameterValue(TEXT("Tint"), C);
	M->SetScalarParameterValue(TEXT("Shine"), Shine);
}

void FCard::Pose() { Spin->At = {FAxes::Turn(0, 0, Turned * 180), FVector(0, High, 0)}; }

void FCard::Curl(double K)
{
	if (K == Curled) return;
	Curled = K;
	for (const FNodeRef& N : {Face, Back}) if (UMaterialInstanceDynamic* M = Parts::Paint(N)) M->SetScalarParameterValue(TEXT("Bend"), K * PeekBend);
}

TArray<int32> FChips::Change(int64 V)
{
	TArray<int32> Out;
	int64 Rest = FMath::Max<int64>(0, V);
	for (int32 I = 0; I < 6; ++I)
	{
		const int64 D = ChipKinds[I].Worth;
		int64 Count = Rest / D;
		if (I < 5)
		{
			const int64 Ratio = ChipKinds[I + 1].Worth / D;
			Count %= Ratio;
			// Keep some small change in front of you, like a person would.
			if (D > 1 && Rest - Count * D >= Ratio * D * 2) Count += Ratio;
			Rest -= Count * D;
		}
		for (; Count > 0 && Out.Num() < 400; --Count) Out.Add(I);
	}
	return Out;
}

int64 FChips::Worth() const
{
	int64 Sum = 0;
	for (const int32 K : What) Sum += ChipKinds[K].Worth;
	return Sum;
}

TArray<FPlace> FChips::Columns(const TArray<int32>& What, int32 Seed)
{
	// Hexagonal packing, spiralling out from the first column.
	static const FVector2D Spots[] = {{0, 0}, {1, 0}, {0.5, 0.87}, {-0.5, 0.87}, {-1, 0}, {1.5, 0.87}, {-1.5, 0.87}, {0, 1.74}, {1, 1.74}, {-1, 1.74}, {0.5, -0.87}, {-0.5, -0.87}, {1.5, -0.87}, {-1.5, -0.87}};
	FRandomStream Dice(Seed);
	TArray<FPlace> Out;
	Out.SetNum(What.Num());
	int32 Column = 0;
	// The dear ones stand in the middle.
	for (int32 Kind = 5; Kind >= 0; --Kind)
	{
		int32 High = 0;
		for (int32 I = 0; I < What.Num(); ++I)
		{
			if (What[I] != Kind) continue;
			if (High == 10) { High = 0; ++Column; }
			const FVector2D S = Spots[Column % 14] * 0.046;
			Out[I] = {FAxes::Turn(0, Dice.FRand() * 360, 0), FVector(S.X + Dice.FRandRange(-0.0013f, 0.0013f), (Column / 14 * 10 + High) * 0.0056, S.Y + Dice.FRandRange(-0.0013f, 0.0013f))};
			++High;
		}
		if (High) ++Column;
	}
	return Out;
}

void FChips::Pour(const TArray<int32>& More)
{
	const double R = 0.0215, T = 0.0056;
	FRandomStream Dice(Seed + At.Num());
	auto Tilted = [](const FPlace& P) { return P.B.Y.Y < 0.9999; };
	for (const int32 K : More)
	{
		// A chip comes to rest where something holds it: flat on the felt, flat on others with its middle over them,
		// or with one side on the felt and the other on the rim of a single chip. Of a few such spots the lowest wins.
		const double Wide = FMath::Min(0.0195 * FMath::Sqrt(double(At.Num() + 2)), 0.135);
		int32 Leaning = 0;
		for (const FPlace& Q : At) Leaning += Tilted(Q);
		FPlace Best;
		double Least = 1e9;
		for (int32 Try = 0; Try < 30 || (Least > 1e8 && Try < 80); ++Try)
		{
			const double Far = Wide * (1 + FMath::Max(0, Try - 29) * 0.03) * FMath::Sqrt(Dice.FRand()), A = Dice.FRand() * TWO_PI, Spin = Dice.FRand() * 360, Luck = Dice.FRand();
			FVector P(FMath::Cos(A) * Far * 1.25, 0, FMath::Sin(A) * Far * 0.85);
			TArray<FVector2D, TInlineAllocator<16>> Held;
			bool bTilted = false;
			int32 Under = 0;
			for (const FPlace& Q : At)
			{
				const FVector2D D(Q.O.X - P.X, Q.O.Z - P.Z);
				if (D.Size() >= 2 * R) continue;
				++Under;
				bTilted |= Tilted(Q);
				if (Q.O.Y + T > P.Y + 1e-5) Held.Reset();
				P.Y = FMath::Max(P.Y, Q.O.Y + T);
				if (Q.O.Y + T > P.Y - 1e-5) Held.Add(D);
			}
			// Nothing lies on a chip that leans.
			if (bTilted) continue;
			FAxes B = FAxes::Turn(0, Spin, 0);
			if (Under > 0)
			{
				// Its middle has to be over one of them, or between some.
				bool bFlat = false;
				for (int32 X = 0; X < Held.Num() && !bFlat; ++X)
				{
					bFlat = Held[X].Size() < R * (P.Y > T + 1e-5 ? 0.25 : 0.70);
					for (int32 Z = 0; Z < X && !bFlat; ++Z) bFlat = FVector2D::DotProduct(Held[X].GetSafeNormal(), Held[Z].GetSafeNormal()) < -0.9;
				}
				const double Gap = Held[0].Size();
				if (!bFlat && (Leaning * 7 > At.Num() || Under > 1 || P.Y > T + 1e-5 || Gap < R * 1.15 || Gap > R * 1.85)) continue;
				if (!bFlat)
				{
					// The far side lies on the felt, the rim of the other one is GAP away from there.
					const FVector Way(Held[0].X / Gap, 0, Held[0].Y / Gap);
					const double Lean = FMath::Atan(T / Gap);
					B = FAxes::About(FVector::CrossProduct(Way, FVector(0, 1, 0)).GetSafeNormal(), Lean) * B;
					P.Y = R * FMath::Sin(Lean);
				}
			}
			const double Cost = P.Y / T * 1.5 + Far / 0.05 + Luck * 1.6;
			if (Cost >= Least) continue;
			Least = Cost;
			Best = {B, P};
		}
		if (Least > 1e8)
		{
			// No room: squarely on the lowest one that has nothing on it.
			for (const FPlace& Q : At)
			{
				if (Tilted(Q) || Q.O.Y >= Least) continue;
				bool bFree = true;
				for (const FPlace& O : At) bFree &= O.O.Y < Q.O.Y + T * 0.2 || FVector2D(O.O.X - Q.O.X, O.O.Z - Q.O.Z).Size() >= 2 * R;
				for (const FPlace& O : At) if (&O != &Q && Tilted(O)) bFree &= FVector2D(O.O.X - Q.O.X, O.O.Z - Q.O.Z).Size() >= 2 * R;
				if (!bFree) continue;
				Least = Q.O.Y;
				Best = {FAxes::Turn(0, Dice.FRand() * 360, 0), Q.O + FVector(0, T, 0)};
			}
		}
		At.Add(Best);
		What.Add(K);
	}
	Amount = Worth();
}

void FChips::Paint(const FNodeRef& Node, const TArray<FPlace>& At, const TArray<int32>& What)
{
	if (!Node->Shape.IsValid()) Node->Shape = Parts::Many(TEXT("chip"), 3);
	UInstancedStaticMeshComponent* C = Cast<UInstancedStaticMeshComponent>(Node->Shape.Get());
	if (!C) return;
	C->ClearInstances();
	if (At.IsEmpty()) return;
	TArray<FTransform> Where;
	Where.Reserve(At.Num());
	for (const FPlace& P : At) Where.Add(P.Unreal());
	C->AddInstances(Where, false);
	for (int32 I = 0; I < What.Num(); ++I)
	{
		const FLinearColor& Q = ChipKinds[What[I]].Colour;
		C->SetCustomDataValue(I, 0, Q.R, false);
		C->SetCustomDataValue(I, 1, Q.G, false);
		C->SetCustomDataValue(I, 2, Q.B, I == What.Num() - 1);
	}
}

void FChips::Set(int64 V)
{
	if (V == Amount) return;
	Amount = V;
	At.Reset();
	What.Reset();
	const TArray<int32> All = Change(V);
	if (bHeap) Pour(All);
	else
	{
		What = All;
		At = Columns(All, Seed);
	}
	Amount = V;
	Draw();
}

// ---------------------------------------------------------------- the clock

FAshtray::FAshtray(FNode& To)
{
	Time = FMath::FRand() * 9;
	Node = Parts::Add(To, TEXT("ashtray"));
	Lying = Node->Add();
	// Resting on the rim, the lit end over the middle.
	Lying->At = {FAxes::Turn(0, 18, -7), FVector(-0.086, 0.036, 0.028)};
	Parts::Add(*Lying, TEXT("cig_tip"))->At.B = FAxes().Scaled(FVector(0.026, 1, 1));
	Paper = Parts::Add(*Lying, TEXT("cig_paper"));
	Ash = Parts::Add(*Lying, TEXT("cig_ash"));
	Hot = Parts::Add(*Lying, TEXT("cig_hot"), false);
	if (AActor* A = Parts::Holder())
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(A);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(0);
		L->SetLightColor(FLinearColor(1, 0.36f, 0.10f));
		L->SetAttenuationRadius(45);
		L->SetSourceRadius(0.5f);
		L->SetCastShadows(false);
		L->SetVolumetricScatteringIntensity(0);
		L->SetupAttachment(A->GetRootComponent());
		L->RegisterComponent();
		Glow = L;
		const FNodeRef N = Lying->Add();
		N->Shape = L;
		N->At.O = FVector(0.1, 0.02, 0);
	}
	Smoke = MakeShared<FSmoke>(0.55);
	Show(1);
}

void FAshtray::Light(double Seconds)
{
	Total = Left = Seconds;
	bHissed = false;
	Show(1);
}

void FAshtray::Stub()
{
	if (Left < 0) return;
	Left = -1;
	if (Hiss.IsValid()) Hiss->Stop();
}

void FAshtray::Show(double K)
{
	const double Long = 0.105, Burnt = FMath::Lerp(0.027, Long, K), Tail = FMath::Min(Long - Burnt, 0.016);
	const auto Piece = [](const FNodeRef& N, double From, double Size) { N->At = {FAxes().Scaled(FVector(FMath::Max(0.0005, Size), 1, 1)), FVector(From, 0, 0)}; };
	Piece(Paper, 0.026, Burnt - 0.026);
	Piece(Hot, Burnt, 0.004);
	Piece(Ash, Burnt + 0.004, Tail);
	Ash->bShow = Tail > 0.001;
	Tip = FVector(Burnt + 0.004, 0.006, 0);
}

void FAshtray::Tick(double Dt, const FVector& Eye, FVoices& Sound)
{
	Time += Dt;
	const double Last = 10;
	const FVector At = Lying->Global() * Tip;
	double Heat = 0.6 + FMath::Sin(Time * 1.7) * 0.25, Light = 0, Hurry = 0;
	Smoke->bOn = Node->bShow;
	Smoke->Pace = 1;
	if (Left >= 0)
	{
		Left = FMath::Max(0.0, Left - Dt);
		Show(Left / Total);
		Hurry = FMath::Clamp(1 - Left / Last, 0.0, 1.0);
		Heat = 1.6 + FMath::Sin(Time * 9) * 0.6 + Hurry * 3.2;
		Light = 0.25 + 0.08 * FMath::Sin(Time * 13) + Hurry * (0.8 + 0.4 * FMath::Sin(Time * 47));
		Smoke->Pace = 1.6 + Hurry;
		if (Hurry > 0 && Left > 0 && !bHissed)
		{
			bHissed = true;
			Hiss = Sound.Hold(TEXT("fuse"), At, 1);
		}
		if (Left == 0 && Hiss.IsValid() && Hiss->IsPlaying())
		{
			Hiss->Stop();
			Sound.Play(TEXT("sizzle"), At, 2);
		}
		if (Hurry > 0 && Left > 0 && Sparks.Num() < 40 && FMath::FRand() < Dt * 90)
		{
			FSpark S;
			S.At = At;
			S.Speed = (FVector(0, 1, 0) + FMath::VRand() * 0.9).GetSafeNormal() * Range(0.15, 0.55);
			S.Left = 0.35;
			S.Node = Parts::Add(*Node, TEXT("spark"), false);
			Sparks.Add(S);
		}
	}
	for (int32 I = Sparks.Num() - 1; I >= 0; --I)
	{
		FSpark& S = Sparks[I];
		S.Left -= Dt;
		S.Speed.Y -= 1.6 * Dt;
		S.At += S.Speed * Dt;
		S.Node->SetGlobal({FAxes().Scaled(FMath::Max(0.05, S.Left / 0.35)), S.At});
		if (S.Left > 0) continue;
		Node->Remove(S.Node);
		Sparks.RemoveAt(I);
	}
	if (UStaticMeshComponent* C = Parts::Component(Hot))
	{
		UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(C->GetMaterial(0));
		if (!M) M = Parts::Paint(Hot);
		if (M) M->SetVectorParameterValue(TEXT("Glow"), FLinearColor(3, 0.9f, 0.18f) * Heat);
	}
	if (Glow.IsValid()) Glow->SetIntensity(Node->bShow ? Light * PI : 0);
	Smoke->Tick(Dt, At, Eye);
}

// ---------------------------------------------------------------- setting up

FPlace FTable::SeatAt(int32 I, int32 N)
{
	// An even walk round the edge: two straight sides and two half circles.
	const double L = 0.68, R = 1.09, Bend = PI * R, Round = 4 * L + 2 * Bend;
	double U = FMath::Fmod(L + Round / 2 + Round * (I % N + 1) / (N + 1), Round);
	const auto At = [](double X, double Z, double Yaw) { return FPlace{FAxes::Turn(0, FMath::RadiansToDegrees(Yaw), 0), FVector(X, 0, Z)}; };
	if (U < 2 * L) return At(L - U, R, PI);
	U -= 2 * L;
	if (U < Bend) return At(-L - R * FMath::Sin(U / R), R * FMath::Cos(U / R), PI - U / R);
	U -= Bend;
	if (U < 2 * L) return At(U - L, -R, 0);
	U -= 2 * L;
	return At(L + R * FMath::Sin(U / R), -R * FMath::Cos(U / R), -U / R);
}

FTable::FTable(FStage& InStage, FVoices& InSound, const TArray<FString>& InKinds, bool bInMe, int32 Shift) : Kinds(InKinds), Stage(InStage), Sound(InSound), bMe(bInMe)
{
	N = Kinds.Num();
	Parts::Add(World, TEXT("table"));
	{
		// On the long side everything lies in the middle; whoever sits further out has it brought closer.
		const FPlace P = SeatAt(Shift, N);
		Mid = {P.B * FAxes::Turn(0, 180, 0), (P * FVector(0, 0, 1.09)) * 0.55};
	}
	for (int32 S = 0; S < 2; ++S)
	{
		MyHand[S] = RestAt[S];
		MyWrist[S] = Turned(Flat);
	}
	const auto Pile = [this](const FPlace& At) {
		FChips C;
		C.Node = World.Add();
		C.Node->At = At;
		C.Seed = FMath::Rand();
		return C;
	};
	for (int32 I = 0; I < N; ++I)
	{
		FSeat S;
		S.Root = World.Add();
		S.Root->At = SeatAt(I + Shift, N);
		S.Pit = Parts::Add(*S.Root, TEXT("trap_frame"), false);
		S.Pit->bShow = false;
		for (int32 K = 0; K < 2; ++K)
		{
			S.Leaf[K] = Parts::Add(*S.Root, TEXT("trap_leaf"));
			S.Leaf[K]->bShow = false;
		}
		S.Drop = S.Root->Add();
		const bool bMine = bMe && I == 0;
		if (!bMine) Parts::Add(*S.Drop, TEXT("chair"));
		Seats.Add(S);
		const FAxes B = S.Root->At.B;
		const auto Here = [&](double X, double Z) { return FPlace{B, Spot(I, X, Z)}; };
		const TSharedPtr<FPuppet> P = MakeShared<FPuppet>(*S.Drop, Kinds[I], bMine);
		P->Hand[0] = RestAt[0];
		P->Hand[1] = RestAt[1];
		P->Gaze = Mid * FVector(0, 0.85, 0.05);
		People.Add(P);
		Cigars.Add(P->SmokeAt && !bMine ? MakeShared<FSmoke>(0.7) : TSharedPtr<FSmoke>());
		Live.Add(true);
		TurnOf.Add(0);
		Busy.Add(false);
		NextWhim.Add(Range(4, 22));
		Until.Add(0);
		Holes.AddDefaulted();
		Stacks.Add(Pile(bMine ? Here(-0.15, 0.61) : Here(-0.275, 0.525)));
		Bets.Add(Pile(bMine ? Here(-0.04, 0.80) : Here(0, 0.71)));
		const TSharedPtr<FAshtray> T = MakeShared<FAshtray>(World);
		T->Node->At = bMine ? Here(-0.36, 0.79) : Here(0.27, 0.535);
		Trays.Add(T);
		Glasses.Add(Drink(World, Kinds[I]));
		Glasses[I]->At = bMine ? Here(0.29, 0.60) : Here(-0.365, 0.455);
	}
	Pot = Pile({Mid.B, PotAt()});
	Pot.bHeap = Pushed.bHeap = true;
	Offer = Pile({Seats[0].Root->At.B, Spot(0, -0.16, 0.80)});
	Button = Parts::Add(World, TEXT("button"));
	Button->At = {Mid.B, Mid * FVector(0, Y, 0)};
	Eye = Seats[0].Root->At * FVector(0, 1.55, -0.02);
	Button->bShow = bMe;
	Deck = Parts::Add(World, TEXT("deck"));
	SetUpHouse();
}

FTable::~FTable() = default;

FNodeRef FTable::Drink(FNode& To, const FString& Kind) { return Parts::Add(To, TEXT("drink_") + Kind); }

FVector FTable::Spot(int32 I, double X, double Z, double H) const { return Seats[I].Root->At * FVector(X, H, Z); }
FVector FTable::Spot(int32 I, double X, double Z) const { return Spot(I, X, Z, Y); }
FVector FTable::HeadPos(int32 I) const { return I == 0 && bMe ? Spot(0, 0, 0.1, 1.42) : People[I]->Head->Global().O + FVector(0, 0.22, 0); }

void FTable::Tick(double Dt)
{
	Time += Dt;
	if (bMe) Peeking(Dt);
	// Attention: people watch whoever is acting; whoever is acting watches the pot or their cards.
	for (int32 I = 0; I < N; ++I)
	{
		FPuppet& P = *People[I];
		if (Busy[I]) continue;
		if (Time > NextWhim[I])
		{
			// Hands that have nothing to do find something.
			NextWhim[I] = Time + Range(11, 34) * (I == Active ? 0.4 : 1.0);
			if (Live[I] && !(I == 0 && bMe) && Time > Until[I] && FVector::Dist(P.Hand[1], RestAt[1]) < 0.01)
			{
				if (I == Active && FMath::FRand() < 0.55) Ponder(I);
				else Fiddle(I);
			}
		}
		if (Time < Until[I] && !Holes[I].IsEmpty())
		{
			P.bSteered = false;
			P.Gaze = Holes[I][0]->Node->Global().O;
			continue;
		}
		if (const FVector2D* D = Looks.Find(I))
		{
			P.bSteered = true;
			P.Gaze = Seats[I].Root->At * (FVector(0, 1.36, 0.05) + FVector(FMath::Sin(D->X) * FMath::Cos(D->Y), FMath::Sin(D->Y), FMath::Cos(D->X) * FMath::Cos(D->Y)) * 1.6);
		}
		else if (I == Active)
		{
			const double Phase = FMath::Fmod(Time + I * 1.7, 4.4);
			P.Gaze = Phase < 1.3 ? Spot(I, 0, 0.55) : Phase < 2.8 ? Mid * FVector(0, 0.8, 0.05) : HeadPos(0);
		}
		else if (Active >= 0) P.Gaze = HeadPos(Active);
	}
	TickHouse(Dt);
	for (int32 I = 0; I < N; ++I)
	{
		if (!Seats[I].Drop->bShow) { if (Cigars[I]) Cigars[I]->bOn = false; }
		else People[I]->Tick(Dt);
		if (Cigars[I]) Cigars[I]->Tick(Dt, People[I]->SmokeAt->Global().O, Eye);
		Trays[I]->Tick(Dt, Eye, Sound);
	}
	for (int32 I = Breaths.Num() - 1; I >= 0; --I)
	{
		Breaths[I].Smoke->Tick(Dt, Breaths[I].From, Eye);
		if ((Breaths[I].Left -= Dt) < 0) Breaths.RemoveAt(I);
	}
	World.Update(FPlace(), true);
}

// ---------------------------------------------------------------- hands

FTweenRef FTable::Reach(int32 I, int32 Side, const FVector& To, const FVector& Turn, double D) { return ReachQuat(I, Side, To, Turned(Turn), D); }

FTweenRef FTable::ReachQuat(int32 I, int32 Side, const FVector& To, const FQuat& Turn, double D)
{
	const TSharedPtr<FPuppet> P = I < 0 ? House : People[I];
	// While the player peeks their hands are over the cards. What they would do otherwise goes on underneath.
	const bool bMine = bMe && I == 0;
	FVector* H = I < 0 ? &HouseHand[Side] : bMine ? &MyHand[Side] : &P->Hand[Side];
	FQuat* W = I < 0 ? &HouseWrist[Side] : bMine ? &MyWrist[Side] : &P->Wrist[Side];
	const FVector A = *H;
	const FQuat Q = *W;
	FTweenRef& Now = Hands.FindOrAdd(I * 2 + Side);
	if (Now) Now->Stop();
	// Quick off the mark and soft at the end, over the top of things, the wrist a little ahead of the arm.
	const double Lift = FMath::Clamp(FVector::Dist(A, To) * 0.16, 0.0, 0.05);
	Now = Move(D, [P, H, W, A, Q, To, Turn, Lift](double T) {
		const double S = FMath::Pow(T, 0.82), K = S * S * S * (S * (S * 6 - 15) + 10), R = FMath::Min(1.0, T * 1.25);
		*H = FMath::Lerp(A, To, K) + FVector(0, FMath::Sin(K * PI) * Lift, 0);
		*W = FQuat::Slerp(Q, Turn, InOut(R));
	});
	return Now;
}

void FTable::Rest(int32 I, double D)
{
	People[I]->Lean = 0;
	for (int32 S = 0; S < 2; ++S)
	{
		People[I]->Grip(S, EGrip::Rest);
		Reach(I, S, RestAt[S], Flat, D);
	}
}

FTweenRef FTable::Fly(const FNodeRef& Node, const FPlace& To, double D, double Lift)
{
	const FPlace A = Node->Global();
	return Move(D, [Node, A, To, Lift](double T) {
		const double K = OutCubic(T);
		FPlace X = A.Towards(To, K);
		X.O.Y += FMath::Sin(K * PI) * Lift;
		if (Node->Up) Node->SetGlobal(X);
	});
}

FCo FTable::Slide(TArray<int32> What, TArray<FPlace> From, TArray<FPlace> To, double D, double Hop)
{
	if (What.IsEmpty()) co_return;
	const FNodeRef Node = World.Add();
	FChips::Paint(Node, From, What);
	TArray<double> Late;
	for (const FPlace& P : From) Late.Add(FMath::Clamp((P.O.Y - Y) / 0.056, 0.0, 1.0) * 0.10 + Range(0, 0.13));
	co_await FScript::Until(Move(D, [Node, From, To, Late, Hop](double K) {
		UInstancedStaticMeshComponent* C = Cast<UInstancedStaticMeshComponent>(Node->Shape.Get());
		if (!C) return;
		TArray<FTransform> Now;
		Now.Reserve(From.Num());
		for (int32 I = 0; I < From.Num(); ++I)
		{
			const double T = FMath::Clamp((K - Late[I]) / 0.77, 0.0, 1.0), E = OutCubic(T);
			FPlace P = From[I].Towards(To[I], E);
			P.O.Y += FMath::Sin(E * PI) * Hop * (0.5 + 4 * Late[I]);
			Now.Add(P.Unreal());
		}
		C->BatchUpdateInstancesTransforms(0, Now, false, true, true);
	}));
	World.Remove(Node);
}

FCo FTable::MoveChips(int64 Amount, FPlace From, FPlace To, double D, double Delay)
{
	if (Amount <= 0) co_return;
	if (Delay > 0) co_await Wait(Delay);
	const TArray<int32> What = FChips::Change(Amount);
	TArray<FPlace> A = FChips::Columns(What, 3), B = A;
	for (int32 I = 0; I < What.Num(); ++I)
	{
		A[I] = From * A[I];
		B[I] = To * B[I];
	}
	co_await Slide(What, A, B, D, 0.010);
}

// ---------------------------------------------------------------- cards

FCardRef FTable::NewCard(const FPlace& At)
{
	const FCardRef C = MakeShared<FCard>();
	C->Node = World.Add();
	C->Node->At = At;
	C->Spin = C->Node->Add();
	C->Face = Parts::Add(*C->Spin, TEXT("card_face"));
	C->Back = Parts::Add(*C->Spin, TEXT("card_back"));
	C->Set(FString());
	C->Pose();
	return C;
}

void FTable::Drop(const FCardRef& C) { if (C->Node->Up) World.Remove(C->Node); }

FCo FTable::TurnOver(FCardRef C, double Long, double To, bool bJump)
{
	const double From = C->Turned, Size = C->Node->At.B.X.Size();
	co_await FScript::Until(FScript::Now().Tween(Long, [C, From, To, bJump, Size](double K) {
		C->Turn(FMath::Lerp(From, To, InOut(K)), bJump ? FMath::Sin(K * PI) * 0.05 / Size : 0);
	}));
}

FPlace FTable::Lay(int32 I, int32 K) const
{
	return {Seats[I].Root->At.B * FAxes::About(FVector(0, 1, 0), PI + (K ? -0.10 : 0.09)), Spot(I, I || !bMe ? 0.018 - K * 0.036 : 0.034 - K * 0.068, I || !bMe ? 0.54 : 0.52) + FVector(0, 0.0012 * (I || !bMe ? K + 1 : 2 - K), 0)};
}

FPlace FTable::BoardAt(int32 K) const
{
	// With nobody to read them they lie flat. For a player they are larger and tip up a little.
	if (!bMe) return FPlace{Mid.B, Mid * FVector((K - 2) * 0.104, Y + 0.0012, 0.05)}.Scaled(1.28);
	return FPlace{Mid.B * FAxes::Turn(16, 0, 0), Mid * FVector((K - 2) * 0.139, Y + 0.0265, 0.09)}.Scaled(BoardScale);
}

FPlace FTable::Under(int32 K) const
{
	// One card a little to the side of the other, so that both corners show once the edge is up.
	return {Seats[0].Root->At.B * FAxes::About(FVector(0, 1, 0), PI), Spot(0, K ? -0.013 : 0.013, K ? 0.499 : 0.505) + FVector(0, K ? 0.0006 : 0.0020, 0)};
}

void FTable::Peeking(double Dt)
{
	// The way it is done at a real table: the cards stay where they are, one hand shields them, the thumb of the other
	// lifts the near edge just far enough for one pair of eyes, and the head goes down to it.
	const double Was = Peek;
	Peek = FMath::FInterpConstantTo(Peek, bPeek && CanPeek() ? 1.0 : 0.0, Dt, bPeek ? 3.2 : 4.2);
	if (Peek > 0 && Was == 0) Sound.Play(TEXT("card1"), Spot(0, 0, 0.5), -10, 0.8);
	const double Close = InOut(FMath::Clamp(Peek / 0.6, 0.0, 1.0)), Lift = InOut(FMath::Clamp((Peek - 0.45) / 0.55, 0.0, 1.0));
	const TSharedPtr<FPuppet> P = People[0];
	for (int32 S = 0; S < 2; ++S)
	{
		if (Peek > 0 || Was > 0) P->Grip(S, Close > 0.4 ? CoverGrip[S] : EGrip::Rest);
		P->Hand[S] = FMath::Lerp(MyHand[S], CoverAt[S], Close) + FVector(0, FMath::Sin(Close * PI) * 0.03, 0);
		P->Wrist[S] = FQuat::Slerp(MyWrist[S], Turned(CoverTurn[S]), Close);
	}
	if (Holes[0].Num() < 2 || (Peek == 0 && Was == 0)) return;
	for (int32 K = 0; K < 2; ++K)
	{
		const FCardRef& C = Holes[0][K];
		C->Curl(Lift);
		if (bDown) C->Node->SetGlobal(Lay(0, K).Towards(Under(K), Close).Scaled(1.05));
	}
}

void FTable::Clear()
{
	for (int32 I = 0; I < N; ++I)
	{
		Until[I] = 0;
		Trays[I]->Stub();
		for (const FCardRef& C : Holes[I]) Drop(C);
		Holes[I].Reset();
	}
	bDown = false;
	for (const FCardRef& C : Board) Drop(C);
	for (const FCardRef& C : Muck) Drop(C);
	Board.Reset();
	Muck.Reset();
	Offer.Set(0);
	Pot.Set(0);
	for (int32 I = 0; I < N; ++I)
	{
		Bets[I].Set(0);
		People[I]->Mood = People[I]->Slump = People[I]->Tense = 0;
		if (Live[I]) Rest(I);
	}
}

void FTable::Vacate(int32 I)
{
	Live[I] = false;
	Seats[I].Drop->bShow = Seats[I].Root->bShow = false;
	Trays[I]->Node->bShow = false;
	Glasses[I]->bShow = false;
	Stacks[I].Set(0);
	Bets[I].Set(0);
}

void FTable::SetButton(int32 I) { Fly(Button, {Mid.B, Spot(I, 0.19, 0.60)}, 0.5, 0.03); }

FCo FTable::Shuffle(int32 I)
{
	// The deck goes round and everybody shuffles it: in the encrypted deal that is exactly what happens.
	Hold(false);
	const bool bMine = I == 0 && bMe;
	const FPlace There{Seats[I].Root->At.B, Spot(I, 0, bMine ? 0.60 : 0.55)};
	Fly(Deck, There, 0.24, 0.02);
	for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.075 : 0.075, Y + 0.035, bMine ? 0.57 : 0.52), Flat, 0.22);
	People[I]->Gaze = There.O;
	co_await Wait(0.24);
	Sound.Play(TEXT("shuffle"), There.O, -5, 1.15);
	const FNodeRef D = Deck;
	const FAxes B = There.B;
	Move(0.26, [D, B](double K) { D->At.B = B * FAxes::About(FVector(0, 1, 0), FMath::Sin(K * PI * 3) * 0.35 * (1 - K * 0.3)); });
	co_await Wait(0.26);
	Rest(I, 0.3);
}

FCo FTable::PickUp(TArray<FString> Cards)
{
	// This is the only place a hidden face is ever set, because these are the only hidden cards this computer can read.
	// They stay face down until their owner lifts the edge.
	if (Holes[0].Num() < 2 || Cards.Num() < 2) co_return;
	for (int32 K = 0; K < 2; ++K)
	{
		const FCardRef C = Holes[0][K];
		C->Set(Cards[K]);
		// Between two hands it is dark, so they get a little light of their own.
		C->Tint(FLinearColor(0.52f, 0.505f, 0.48f), 0.16f);
		// Far enough to tell the suits apart. The lower one rolls up round the upper one.
		for (const FNodeRef& N : {C->Face, C->Back}) if (UMaterialInstanceDynamic* M = Parts::Paint(N)) M->SetScalarParameterValue(TEXT("Reach"), PeekReach[K]);
	}
	bDown = true;
	co_await Wait(0.15);
}

FCo FTable::Glance(int32 I, double Delay)
{
	// Everybody else does as the player: hands over the cards, the edge up, a short look, and down again.
	co_await Wait(Delay);
	if (Holes[I].Num() < 2 || !Live[I]) co_return;
	const int32 Mine = ++TurnOf[I];
	const TArray<FCardRef> Cards = Holes[I];
	const double Long = Range(0.7, 1.3);
	Until[I] = Time + (0.35 + 0.25 + Long) * Tempo;
	People[I]->Lean = 0.55;
	for (int32 S = 0; S < 2; ++S)
	{
		People[I]->Grip(S, CoverGrip[S]);
		Reach(I, S, CoverAt[S] + FVector(0, 0, 0.037), CoverTurn[S], 0.35);
	}
	co_await Wait(0.35);
	const auto Curl = [Cards](double From, double To) {
		return Move(0.22, [Cards, From, To](double K) { for (const FCardRef& C : Cards) C->Curl(FMath::Lerp(From, To, InOut(K))); });
	};
	if (TurnOf[I] == Mine)
	{
		co_await FScript::Until(Curl(0, 0.55));
		for (double Left = Long; Left > 0 && TurnOf[I] == Mine; Left -= 0.1) co_await Wait(0.1);
		Curl(0.55, 0);
	}
	if (TurnOf[I] != Mine) co_return;
	Until[I] = 0;
	Rest(I);
}

void FTable::LetGo(int32 I)
{
	++TurnOf[I];
	Until[I] = 0;
	if (I == 0 && bMe) bDown = false;
	for (int32 S = 0; S < 2; ++S) People[I]->Grip(S, EGrip::Rest);
}

FCo FTable::Reveal(int32 I, TArray<FString> Cards)
{
	if (Holes[I].Num() < 2 || Cards.Num() < 2) co_return;
	LetGo(I);
	if (I == 0 && bMe)
	{
		for (int32 K = 0; K < 2; ++K)
		{
			Holes[0][K]->Set(Cards[K]);
			Fly(Holes[0][K]->Node, FPlace{Mid.B * FAxes::About(FVector(1, 0, 0), 0.25), Spot(0, 0.045 - K * 0.09, 0.62) + FVector(0, 0.02, 0)}.Scaled(1.15), 0.4);
			TurnOver(Holes[0][K], 0.36 * Tempo, 0, false);
		}
		Reach(0, 0, RestAt[0], Flat, 0.5);
		Sound.Play(TEXT("flip"), -4);
		co_await Wait(0.4);
		co_return;
	}
	People[I]->Lean = 0.6;
	for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.09 : 0.09, Y + 0.03, 0.50), Flat, 0.28);
	co_await Wait(0.28);
	// Turned towards the player who has to read them.
	const FVector At = Spot(I, 0, 0.60), To = Spot(0, 0, 0, 1.5) - At;
	const FAxes Yaw = FAxes::About(FVector(0, 1, 0), FMath::Atan2(To.X, To.Z));
	for (int32 K = 0; K < 2; ++K)
	{
		const FCardRef C = Holes[I][K];
		C->Set(Cards[K]);
		Fly(C->Node, FPlace{Yaw * FAxes::Turn(32, 0, 0), At + Yaw * FVector(-0.052 + K * 0.104, 0.042, 0)}.Scaled(1.32), 0.35);
		TurnOver(C, 0.33 * Tempo, 0, false);
	}
	Sound.Play(TEXT("flip"), At);
	co_await Wait(0.35);
	for (int32 S = 0; S < 2; ++S) Reach(I, S, RestAt[S], Flat, 0.28);
}

void FTable::Highlight(const TSet<FString>& Best)
{
	TArray<FCardRef> All = Board;
	for (const TArray<FCardRef>& H : Holes) All.Append(H);
	for (const FCardRef& C : All)
	{
		if (C->Code.IsEmpty()) continue;
		if (!Best.Contains(C->Code)) { C->Tint(FLinearColor(0.15f, 0.14f, 0.135f)); continue; }
		C->Tint(FLinearColor(0.60f, 0.585f, 0.55f), 0.06f);
		const FVector From = C->Node->At.O, Up = C->Node->At.B.Y.GetSafeNormal() * 0.022;
		FScript::Now().Tween(0.25, [C, From, Up](double K) { C->Node->At.O = From + Up * OutBack(K); });
	}
}

// ---------------------------------------------------------------- actions

FCo FTable::Pay(int32 I, FString Kind, int64 Paid, int64 Bet, int64 Stack, bool bAllIn)
{
	const bool bBlind = Kind == TEXT("sb") || Kind == TEXT("bb"), bMine = I == 0 && bMe;
	const TSharedPtr<FPuppet> P = People[I];
	++TurnOf[I];
	const FPlace From = Stacks[I].Node->At, To = Bets[I].Node->At;
	const double Side = bMine ? -0.15 : -0.27;
	if (bMine && Offer.Amount > 0)
	{
		// Already counted out: just push them in.
		Reach(0, 1, FVector(-0.16, Y + 0.05, 0.72), Flat, 0.25);
		co_await Wait(0.25);
		Offer.Set(0);
		Stacks[0].Set(Stack);
		if (bAllIn) Stage.Flicker(0.5);
		Reach(0, 1, FVector(-0.05, Y + 0.05, 0.72), Flat, 0.35);
		Sound.Play(bAllIn ? TEXT("chips_allin") : TEXT("chips_push"), To.O);
		co_await MoveChips(Paid, Offer.Node->At, To, 0.35);
		Bets[0].Set(Bet);
	}
	else if (bAllIn)
	{
		P->Lean = 1;
		P->Tense = 1;
		for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(Side + (S ? -0.05 : 0.09), Y + 0.045, 0.45), Flat, 0.25);
		co_await Wait(0.25);
		Stacks[I].Set(0);
		MoveChips(Paid, From, To, 0.45);
		for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.09 : 0.07, Y + 0.04, 0.62), Flat, 0.45);
		Sound.Play(TEXT("chips_allin"), To.O, 1);
		Stage.Flicker(0.5);
		co_await Wait(0.45);
		Bets[I].Set(Bet);
		co_await Wait(0.25);
	}
	else
	{
		P->Lean = 0.35;
		Reach(I, 1, FVector(Side, Y + 0.055, bMine ? 0.52 : 0.46), Flat, bBlind ? 0.20 : 0.28);
		co_await Wait(bBlind ? 0.18 : 0.27);
		Stacks[I].Set(Stack);
		MoveChips(Paid, From, To, 0.30);
		Reach(I, 1, FVector(-0.06, Y + 0.05, 0.60), Flat, 0.30);
		Sound.Play(Paid >= 100 ? FString(TEXT("chips_push")) : FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), To.O);
		co_await Wait(0.30);
		Bets[I].Set(Bet);
	}
	Rest(I);
}

void FTable::CountOut(int64 Amount, int64 Stack)
{
	if (Amount == Offer.Amount) return;
	Sound.Play(FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), Offer.Node->At.O, -7, Amount > Offer.Amount ? 1.0 : 0.85);
	Offer.Set(Amount);
	Stacks[0].Set(Stack - Amount);
}

void FTable::TakeBack(int64 Stack)
{
	if (Offer.Amount <= 0) return;
	MoveChips(Offer.Amount, Offer.Node->At, Stacks[0].Node->At, 0.2);
	Offer.Set(0);
	Stacks[0].Set(Stack);
}

FCo FTable::Check(int32 I)
{
	++TurnOf[I];
	People[I]->Grip(1, EGrip::Fist);
	Reach(I, 1, FVector(-0.13, Y + 0.075, 0.44), FVector(75, 180, 0), 0.18);
	co_await Wait(0.18);
	Sound.Play(TEXT("check"), Spot(I, -0.13, 0.5));
	for (int32 K = 0; K < 2; ++K)
	{
		Reach(I, 1, FVector(-0.13, Y + 0.03, 0.45), FVector(80, 180, 0), 0.07);
		co_await Wait(0.07);
		Reach(I, 1, FVector(-0.13, Y + 0.07, 0.44), FVector(75, 180, 0), 0.08);
		co_await Wait(0.08);
	}
	Rest(I);
}

FCo FTable::Fold(int32 I)
{
	const bool bMine = I == 0 && bMe;
	LetGo(I);
	if (!bMine)
	{
		for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.05 : 0.05, Y + 0.03, 0.47), Flat, 0.2);
		co_await Wait(0.2);
	}
	Sound.Play(TEXT("fold"), Spot(I, 0, 0.6));
	const TArray<FCardRef> Cards = MoveTemp(Holes[I]);
	Holes[I].Reset();
	for (const FCardRef& C : Cards)
	{
		C->Set(FString());
		C->Curl(0);
		TurnOver(C, 0.2 * Tempo, 1, false);
		// Thrown to the dealer, who keeps them on a heap until the hand is over.
		Pitch(C, {FAxes::Turn(0, Range(-70, 70), 0), Near(0.33 + Range(-0.03, 0.03), Y + 0.001 + Muck.Num() * 0.0011, 0.56 + Range(-0.025, 0.025))}, 0.5, Range(-0.7, 0.7));
		Muck.Add(C);
	}
	if (!bMine) for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.08 : 0.08, Y + 0.03, 0.62), Flat, 0.18);
	co_await Wait(0.25);
	People[I]->Lean = -0.5;
	People[I]->Slump = 0.35;
	Rest(I);
}

FCo FTable::GiveBack(int32 I, int64 Amount, int64 Stack)
{
	Bets[I].Set(Bets[I].Amount - Amount);
	Sound.Play(TEXT("chip2"), Stacks[I].Node->At.O);
	co_await MoveChips(Amount, Bets[I].Node->At, Stacks[I].Node->At, 0.35);
	Stacks[I].Set(Stack);
}

FCo FTable::Bust(int32 I)
{
	Live[I] = false;
	LetGo(I);
	Trays[I]->Stub();
	Trays[I]->Node->bShow = false;
	Glasses[I]->bShow = false;
	const TSharedPtr<FPuppet> P = People[I];
	P->Tense = 1;
	P->Slump = 0;
	Busy[I] = true;
	P->Gaze = Spot(I, 0, 0.4, 0.2);
	for (const FCardRef& C : Holes[I]) Drop(C);
	Holes[I].Reset();
	co_await Wait(0.7);
	P->Gaze = Eye;
	Watch(HeadPos(I), 2.5);
	Stage.Flicker(1);
	Sound.Play(TEXT("trapdoor"), Spot(I, 0, 0, 0.3), 3);
	const FVector From = Spot(I, 0, 0, 0.6);
	Sound.Say(FString::Printf(TEXT("%s_fall%d"), *Kinds[I], FMath::RandHelper(2)), I || !bMe ? &From : nullptr);
	co_await Wait(0.25);
	// Arms go up as the chair goes down.
	for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.34 : 0.34, 1.50, 0.12), FVector(180, 0, 0), 0.45);
	for (int32 O = 0; O < N; ++O)
	{
		if (O == I || !Live[O]) continue;
		People[O]->Tense = 0.6;
		People[O]->Gaze = Spot(I, 0, 0, 0.7);
	}
	if (I == 0 && bMe) FScript::Now().Tween(0.85, [this](double K) { Fall = K * K * 3.6; }, 0.28);
	co_await OpenTrap(I);
}

FCo FTable::OpenTrap(int32 I)
{
	const FSeat S = Seats[I];
	S.Pit->bShow = true;
	const auto Leaves = [S](double A) {
		for (int32 K = 0; K < 2; ++K)
		{
			S.Leaf[K]->bShow = A < 0.9;
			S.Leaf[K]->At = {FAxes::Turn(0, 0, (K ? 1 : -1) * A * 92.8) * FAxes::Turn(0, K ? 180 : 0, 0), FVector(K ? 0.44 : -0.44, 0.008, 0)};
		}
	};
	Leaves(0);
	FScript& Do = FScript::Now();
	Do.Tween(0.22, [Leaves](double K) { Leaves(K * K); });
	Do.Tween(0.85, [S](double K) { S.Drop->At = {FAxes::About(FVector(1, 0, 0), -0.5 * K), FVector(0, -3.4 * K * K, 0)}; }, 0.30);
	co_await FScript::Wait(1.2);
	S.Drop->bShow = false;
	co_await FScript::Wait(0.7);
	Do.Tween(0.30, [Leaves, S](double K) { Leaves(1 - FMath::Clamp(OutBack(K), 0.0, 1.0)); });
}

// ---------------------------------------------------------------- personality

const TArray<FTable::FMove>& FTable::Moves(const FString& What)
{
	// Right hand: seconds, wrist, turn, grip. Everyone has a way of saying things.
	static const FVector PalmOut(180, 180, 0), PalmIn(180, 0, 0), ThumbUp(0, 90, -90), Across(0, 180, -100);
	static const FVector Low(-0.13, Y + 0.028, 0.47), High(-0.13, Y + 0.05, 0.47), Down(95, 180, 0), Raised(75, 180, 0);
	static const EGrip R = EGrip::Rest, F = EGrip::Fist;
	static const TMap<FString, TArray<FMove>> All = {
		{TEXT("bluff"), {{0.25, {-0.16, 1.02, 0.46}, Flat, F}, {0.12, {-0.14, 1.04, 0.54}, Flat, F}, {0.12, {-0.16, 1.02, 0.46}, Flat, F}, {0.12, {-0.14, 1.04, 0.54}, Flat, F}, {0.6, {-0.14, 1.04, 0.53}, Flat, F}}},
		{TEXT("nice"), {{0.3, {-0.22, 1.10, 0.36}, PalmOut, R}, {0.7, {-0.23, 1.12, 0.38}, {172, 180, 10}, R}}},
		{TEXT("hurry"), {{0.2, High, Raised, R}, {0.1, Low, Down, R}, {0.1, High, Raised, R}, {0.1, Low, Down, R}, {0.1, High, Raised, R}, {0.1, Low, Down, R}, {0.4, High, Raised, R}}},
		{TEXT("laugh"), {{0.25, {-0.10, 0.93, 0.31}, Across, R}, {1.2, {-0.09, 0.92, 0.29}, Across, R}}},
		{TEXT("ouch"), {{0.25, {-0.08, 1.06, 0.38}, PalmIn, R}, {0.9, {-0.05, 1.07, 0.35}, {170, 0, 14}, R}}},
		{TEXT("trust"), {{0.3, {-0.07, 1.00, 0.29}, {0, 180, -115}, R}, {1.1, {-0.05, 1.01, 0.26}, {0, 180, -115}, R}}},
		{TEXT("cheers"), {{0.35, {-0.20, 1.04, 0.40}, ThumbUp, F}, {0.7, {-0.17, 1.13, 0.48}, ThumbUp, F}, {0.3, {-0.13, 1.16, 0.33}, {0, 90, -115}, F}, {0.6, {-0.11, 1.20, 0.31}, {0, 90, -145}, F}}},
		{TEXT("croc"), {{0.35, {-0.10, 1.12, 0.36}, PalmIn, R}, {0.5, {-0.10, 1.13, 0.35}, PalmIn, R}, {0.8, {-0.26, 1.05, 0.40}, {150, 180, 30}, R}}},
		{TEXT("crow"), {{0.35, {-0.15, 1.22, 0.20}, PalmIn, R}, {0.5, {-0.14, 1.24, 0.21}, PalmIn, R}, {0.4, {-0.24, 1.17, 0.36}, PalmOut, R}}},
		{TEXT("hare"), {{0.35, {-0.05, 1.10, 0.27}, PalmIn, R}, {0.35, {-0.05, 1.10, 0.26}, PalmIn, R}, {0.8, {-0.17, 1.10, 0.48}, {120, 0, 0}, R}}},
		{TEXT("bear"), {{0.3, {-0.20, 1.16, 0.38}, Flat, F}, {0.12, {-0.17, Y + 0.035, 0.47}, Flat, F}, {0.7, {-0.17, Y + 0.035, 0.47}, Flat, F}}},
		{TEXT("toad"), {{0.3, {-0.17, 1.12, 0.32}, {180, 0, 20}, R}, {0.14, {-0.14, 1.12, 0.30}, {180, 0, -20}, R}, {0.14, {-0.18, 1.12, 0.32}, {180, 0, 25}, R}, {0.14, {-0.14, 1.12, 0.30}, {180, 0, -20}, R}, {0.14, {-0.18, 1.12, 0.32}, {180, 0, 25}, R}, {0.14, {-0.14, 1.12, 0.30}, {180, 0, -20}, R}, {0.14, {-0.18, 1.12, 0.32}, {180, 0, 25}, R}}},
		{TEXT("cat"), {{0.3, {-0.20, 0.98, 0.42}, {270, 180, 0}, R}, {1.3, {-0.20, 1.00, 0.42}, {270, 180, 0}, R}}},
		{TEXT("allin"), {}},
	};
	static const TArray<FMove> None;
	const TArray<FMove>* Found = All.Find(What);
	return Found ? *Found : None;
}

FCo FTable::Gesture(int32 I, FString What)
{
	// Shows a feeling with the whole body. Dealing with chips and cards comes first.
	const TSharedPtr<FPuppet> P = People[I];
	const int32 Mine = ++TurnOf[I];
	if (What == TEXT("laugh")) { P->Shake = 1.6; P->Mood = 1; P->Lean = -0.6; }
	else if (What == TEXT("nice")) { P->Mood = 0.8; P->Nod = 1; }
	else if (What == TEXT("ouch")) { P->Slump = 0.8; P->Mood = -1; }
	else if (What == TEXT("bluff")) { P->Tense = 0.9; P->Lean = 0.7; }
	else if (What == TEXT("hurry")) { P->Tense = 0.4; P->Mood = -0.5; }
	else if (What == TEXT("trust")) { P->Mood = 0.7; P->Nod = 0.7; }
	else if (What == TEXT("cheers")) P->Mood = 0.8;
	else if (What == TEXT("allin")) P->Tense = 1;
	const bool bCheers = What == TEXT("cheers"), bSelf = What == TEXT("self");
	FNodeRef Glass;
	if (bCheers)
	{
		Glasses[I]->bShow = false;
		Glass = Drink(*P->HandNode(1), Kinds[I]);
		// Upright in the fist.
		Glass->At = {FAxes::Turn(0, 0, 90), FVector(0.045, -0.075, 0.035)};
	}
	int32 Step = 0;
	for (const FMove& M : Moves(bSelf ? Kinds[I] : What))
	{
		if (TurnOf[I] != Mine || !Live[I]) break;
		P->Grip(1, M.Grip);
		Reach(I, 1, M.At, M.Turn, M.Long / Tempo);
		co_await FScript::Wait(M.Long);
		++Step;
		if (TurnOf[I] != Mine) break;
		const FVector Hand = P->HandNode(1)->Global().O;
		if (bCheers && Step == 2) Sound.Play(TEXT("clink"), Hand, -2);
		if (What == TEXT("hurry") && Step % 2 == 0) Sound.Play(TEXT("tap"), Hand);
		if (bSelf) Flourish(I, Step, Hand);
	}
	if (Glass) P->HandNode(1)->Remove(Glass);
	if (bCheers && Live[I]) Glasses[I]->bShow = true;
	if (TurnOf[I] != Mine) co_return;
	P->Slump = 0;
	P->Tense = 0;
	Rest(I, 0.35 / Tempo);
}

FCo FTable::Fiddle(int32 I)
{
	// The old trick with two little columns that run into each other and are cut again.
	const int32 Mine = ++TurnOf[I], Each = 5;
	int32 Kind = 1;
	while (Kind > 0 && ChipKinds[Kind].Worth * Each * 2 * 3 > Stacks[I].Amount) --Kind;
	const int64 Out = ChipKinds[Kind].Worth * Each * 2, All = Stacks[I].Amount;
	if (All < Out * 2) co_return;
	const FNodeRef Node = World.Add();
	Node->At = {Seats[I].Root->At.B, Spot(I, -0.155, 0.515)};
	const TSharedPtr<FPuppet> P = People[I];
	Reach(I, 1, FVector(-0.24, Y + 0.05, 0.46), Flat, 0.5 / Tempo);
	co_await FScript::Wait(0.5);
	if (TurnOf[I] != Mine) { World.Remove(Node); co_return; }
	Stacks[I].Set(All - Out);
	TArray<int32> What;
	What.Init(Kind, Each * 2);
	const auto Pose = [Node, Each](double Open, double Mix) {
		// OPEN: how far apart the two halves are. MIX: how far they have run into each other.
		TArray<FPlace> At;
		for (int32 K = 0; K < Each * 2; ++K)
		{
			const int32 Side = K % 2, High = K / 2;
			const double Own = High * 0.0056, Whole = K * 0.0056, Mine = FMath::Clamp(Mix * 1.8 - 0.8 * K / (Each * 2), 0.0, 1.0);
			const double Up = FMath::Sin(Mine * PI) * 0.010;
			At.Add({FAxes::Turn(0, K * 71, (Side ? -1 : 1) * FMath::Sin(Mine * PI) * 16), FVector((Side ? 0.0225 : -0.0225) * Open * (1 - Mine), FMath::Lerp(Own, Whole, Mine) + Up, 0)});
		}
		return At;
	};
	FChips::Paint(Node, Pose(1, 0), What);
	const auto Show = [Node](const TArray<FPlace>& At) {
		TArray<FTransform> Now;
		for (const FPlace& Q : At) Now.Add(Q.Unreal());
		if (UInstancedStaticMeshComponent* C = Cast<UInstancedStaticMeshComponent>(Node->Shape.Get())) C->BatchUpdateInstancesTransforms(0, Now, false, true, true);
	};
	Reach(I, 1, FVector(-0.155, Y + 0.062, 0.435), FVector(98, 180, 0), 0.3 / Tempo);
	co_await FScript::Wait(0.35);
	for (int32 Round = FMath::RandRange(2, 5); Round > 0 && TurnOf[I] == Mine && Live[I]; --Round)
	{
		Sound.Play(FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), Node->At.O, -15, 1.25);
		Reach(I, 1, FVector(-0.155, Y + 0.072, 0.43), FVector(92, 180, 0), 0.34 / Tempo);
		co_await FScript::Until(FScript::Now().Tween(0.42, [Show, Pose](double K) { Show(Pose(1, K)); }));
		if (TurnOf[I] != Mine) break;
		co_await FScript::Wait(0.10);
		if (TurnOf[I] != Mine) break;
		Reach(I, 1, FVector(-0.155, Y + 0.058, 0.435), FVector(100, 180, 0), 0.26 / Tempo);
		// Cut again: the whole column parts in the middle.
		co_await FScript::Until(FScript::Now().Tween(0.30, [Show, Each](double K) {
			const double E = InOut(K);
			TArray<FPlace> At;
			for (int32 J = 0; J < Each * 2; ++J)
			{
				const bool bTop = J >= Each;
				const double From = J * 0.0056, To = (J % Each) * 0.0056;
				At.Add({FAxes::Turn(0, J * 71, 0), FVector((bTop ? 0.0225 : -0.0225) * E, FMath::Lerp(From, To, FMath::Square(E)) + (bTop ? FMath::Sin(E * PI) * 0.006 : 0), 0)});
			}
			Show(At);
		}));
	}
	World.Remove(Node);
	// Unless they were paid out in the meantime.
	if (Stacks[I].Amount == All - Out) Stacks[I].Set(All);
	if (TurnOf[I] == Mine && Live[I]) Rest(I, 0.5 / Tempo);
}

FCo FTable::Ponder(int32 I)
{
	// Chin in hand, a look at the board, a look at whoever bet.
	const TSharedPtr<FPuppet> P = People[I];
	const int32 Mine = ++TurnOf[I];
	P->Lean = 0.45;
	const bool bLongJaw = Kinds[I] == TEXT("croc");
	Reach(I, 1, FVector(-0.05, bLongJaw ? 1.01 : 1.045, bLongJaw ? 0.28 : 0.255), FVector(168, 0, 20), 0.7 / Tempo);
	co_await FScript::Wait(0.35);
	if (TurnOf[I] != Mine) co_return;
	P->Grip(1, EGrip::Fist);
	for (int32 K = 0; K < 22 && TurnOf[I] == Mine && Live[I]; ++K) co_await FScript::Wait(0.1);
	if (TurnOf[I] == Mine && Live[I]) Rest(I, 0.6 / Tempo);
}

void FTable::Flourish(int32 I, int32 Step, const FVector& Hand)
{
	const FString& Kind = Kinds[I];
	if (Kind == TEXT("croc") && Step == 3)
	{
		const FPlace H = People[I]->Head->Global();
		const FVector Way = H.B.Z.GetSafeNormal();
		FBreath B{MakeShared<FSmoke>(1.6, true), H.O + Way * 0.30, 4};
		B.Smoke->Way = Way;
		Breaths.Add(B);
	}
	else if (Kind == TEXT("crow") && Step == 2) People[I]->Nod = 1.4;
	else if (Kind == TEXT("hare") && Step == 3)
	{
		Sound.Play(TEXT("kiss"), Hand);
		for (int32 K = 0; K < 5; ++K) Heart(Hand, Spot(I, Range(-0.3, 0.3), 1.2, 1.35 + FMath::FRand() * 0.2), K * 0.08);
	}
	else if (Kind == TEXT("bear") && Step == 2)
	{
		Sound.Play(TEXT("slam"), Hand, 3);
		Stage.Flicker(0.4);
		Stage.Bump = 1;
		for (const FChips& C : Stacks) Hop(C.Node);
		for (const FChips& C : Bets) Hop(C.Node);
		for (const TSharedPtr<FAshtray>& T : Trays) Hop(T->Node);
		for (const FNodeRef& G : Glasses) Hop(G);
		Startle(I);
	}
	else if (Kind == TEXT("cat") && Step == 1) Trick(Hand + FVector(0, 0.035, 0));
}

FCo FTable::Trick(FVector From)
{
	FChips C;
	C.Node = World.Add();
	C.Set(5);
	C.Node->At.O = From;
	const FNodeRef Node = C.Node;
	for (int32 K = 0; K < 2; ++K)
	{
		co_await FScript::Until(FScript::Now().Tween(0.52, [Node, From](double T) { Node->At = {FAxes::Turn(T * 720, 0, 0), From + FVector(0, 0.30 * 4 * T * (1 - T), 0)}; }));
		Sound.Play(TEXT("chip1"), From, -2);
	}
	co_await FScript::Wait(0.35);
	World.Remove(Node);
}

void FTable::Startle(int32 By)
{
	// Everybody else jumps, looks who it was, and calms down again.
	const FVector There = HeadPos(By);
	const auto Jump = [There](const TSharedPtr<FPuppet>& P) {
		const double Tense = P->Tense, Lean = P->Lean;
		P->Tense = 1;
		P->Lean = Lean - 0.45;
		P->Shake = 0.35;
		P->Gaze = There;
		FScript::Now().After(0.45, [P, Lean] { if (FMath::IsNearlyEqual(P->Lean, Lean - 0.45)) P->Lean = Lean; });
		FScript::Now().After(1.3, [P, Tense] { if (P->Tense == 1) P->Tense = Tense; });
	};
	for (int32 O = 0; O < N; ++O) if (O != By && Live[O] && !Busy[O] && !(O == 0 && bMe)) Jump(People[O]);
	Watch(There, 1.2);
	if (HouseWork == 0) Jump(House);
}

void FTable::Shower()
{
	struct FBit { double Wait; FVector At, Speed, Axis; double Yaw, Angle, Rate; int32 Falls; bool bLies; };
	struct FRain { TArray<FBit> All; double Was = 0; };
	const TSharedRef<FRain> Rain = MakeShared<FRain>();
	const int32 Count = 170;
	const double Thick = 0.0056, Wide = 0.0195, Down = 6.5, Long = 5.5;
	TArray<int32> What;
	for (int32 K = 0; K < Count; ++K)
	{
		FBit B;
		// From above, round the lamp and not through it.
		do B.At = FVector(Range(-0.85, 0.85), 2.35, Range(-0.42, 0.36)); while (FVector2D(B.At.X, B.At.Z).Size() < 0.27);
		B.Wait = 2.2 * FMath::Sqrt(FMath::FRand());
		B.Speed = FVector(Range(-0.10, 0.10), Range(-0.6, 0.0), Range(-0.08, 0.08));
		const double A = FMath::FRand() * TWO_PI;
		B.Axis = FVector(FMath::Cos(A), 0, FMath::Sin(A));
		B.Yaw = FMath::FRand() * TWO_PI;
		B.Angle = FMath::FRand() * PI;
		B.Rate = Range(7, 18);
		B.Falls = 0;
		B.bLies = false;
		Rain->All.Add(B);
		What.Add(FMath::RandRange(1, 5));
	}
	const auto Place = [Thick](const FBit& B) {
		const FAxes X = FAxes::About(B.Axis, B.Angle) * FAxes::About(FVector(0, 1, 0), B.Yaw);
		return FPlace{X, B.At - X.Y * Thick * 0.5};
	};
	TArray<FPlace> First;
	for (const FBit& B : Rain->All) First.Add(Place(B));
	const FNodeRef Node = World.Add();
	FChips::Paint(Node, First, What);
	FScript::Now().Tween(Long, [this, Rain, Node, Place, Thick, Wide, Down, Long](double K) {
		const double Now = K * Long, All = FMath::Min(Now - Rain->Was, 0.1);
		Rain->Was = Now;
		int32 Heard = 0;
		TArray<FTransform> Where;
		for (FBit& B : Rain->All)
		{
			if (!B.bLies && Now > B.Wait)
			{
				B.Speed.Y -= Down * All;
				B.At += B.Speed * All;
				B.Angle += B.Rate * All;
				// The felt, or whatever already lies there.
				double Floor = Y;
				for (const FBit& Q : Rain->All) if (Q.bLies && FVector2D(Q.At.X - B.At.X, Q.At.Z - B.At.Z).Size() < Wide * 1.6) Floor = FMath::Max(Floor, Q.At.Y + Thick * 0.5);
				const double Low = Floor + Thick * 0.5 + Wide * FMath::Abs(FMath::Sin(B.Angle)) * (B.Falls ? 0.0 : 1.0);
				if (B.Speed.Y < 0 && B.At.Y <= Low)
				{
					if (++Heard <= 2 && B.Falls == 0) Sound.Play(FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), B.At, -9 - FMath::FRand() * 6, Range(0.9, 1.25));
					const double Up = -B.Speed.Y * Range(0.28, 0.42);
					++B.Falls;
					B.At.Y = Low;
					if (B.Falls > 3 || Up < 0.16)
					{
						B.bLies = true;
						B.At.Y = Floor + Thick * 0.5;
						B.Angle = FMath::RoundToDouble(B.Angle / PI) * PI;
					}
					else
					{
						// It turns over so far that it comes down flat the next time.
						const double Flat2 = (FMath::RoundToDouble(B.Angle / PI) + (Up > 0.7 ? 1 : 0)) * PI;
						const double Air = FMath::Max(0.05, 2 * Up / Down);
						B.Rate = (Flat2 - B.Angle) / Air;
						B.Speed = FVector(B.Speed.X * 0.6 + Range(-0.10, 0.10), Up, B.Speed.Z * 0.6 + Range(-0.08, 0.08));
					}
				}
			}
			Where.Add(Place(B).Unreal());
		}
		if (UInstancedStaticMeshComponent* C = Cast<UInstancedStaticMeshComponent>(Node->Shape.Get())) C->BatchUpdateInstancesTransforms(0, Where, false, true, true);
	});
}

FCo FTable::Triumph(int32 I)
{
	const TSharedPtr<FPuppet> P = People[I];
	const int32 Mine = ++TurnOf[I];
	LetGo(I);
	P->Mood = 1;
	P->Slump = P->Tense = 0;
	P->Lean = -0.4;
	P->Nod = 1;
	Watch(HeadPos(I), 6);
	House->Mood = 0.8;
	Shower();
	Sound.Play(TEXT("chips_win"), PotAt(), 0);
	for (int32 K = 0; K < 3 && TurnOf[I] == Mine && Live[I]; ++K)
	{
		for (int32 S = 0; S < 2; ++S)
		{
			P->Grip(S, EGrip::Fist);
			Reach(I, S, FVector(S ? -0.29 : 0.29, K % 2 ? 1.36 : 1.47, 0.26), FVector(180, 0, S ? 12 : -12), 0.34 / Tempo);
		}
		co_await FScript::Wait(0.40);
	}
	co_await FScript::Wait(0.9);
	for (int32 S = 0; S < 2; ++S) P->Grip(S, EGrip::Rest);
	if (TurnOf[I] == Mine && Live[I]) Rest(I, 0.6 / Tempo);
}

void FTable::Hop(const FNodeRef& Node)
{
	if (Hopping.Contains(Node.Get())) return;
	Hopping.Add(Node.Get());
	const double From = Node->At.O.Y, High = Range(0.012, 0.03);
	FScript::Now().Tween(0.20, [this, Node, From, High](double K) {
		Node->At.O.Y = From + High * 4 * K * (1 - K);
		if (K < 1) return;
		Hopping.Remove(Node.Get());
		Sound.Play(FString::Printf(TEXT("chip%d"), FMath::RandHelper(4)), Node->At.O, -12);
	});
}

FCo FTable::Heart(FVector From, FVector To, double Delay)
{
	co_await FScript::Wait(Delay);
	const FNodeRef Node = Parts::Add(World, TEXT("heart"), false);
	co_await FScript::Until(FScript::Now().Tween(1.3, [this, Node, From, To](double K) {
		const FVector At = FMath::Lerp(From, To, OutQuad(K));
		const FVector Z = (Eye - At).GetSafeNormal(1e-9, FVector(0, 0, 1)), X = FVector::CrossProduct(FVector(0, 1, 0), Z).GetSafeNormal(1e-9, FVector(1, 0, 0));
		Node->At = FPlace{{X, FVector::CrossProduct(Z, X), Z}, At}.Scaled(FMath::Max(0.001, FMath::Min(1.0, (1 - K) / 0.35) * FMath::Min(1.0, K * 8)));
	}));
	World.Remove(Node);
}

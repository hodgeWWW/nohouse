#include "Table.h"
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

namespace
{
	const double Y = 0.7665;          // just above the felt
	const double BoardScale = 1.72;
	const FVector RestAt[2] = {FVector(0.21, Y + 0.022, 0.40), FVector(-0.21, Y + 0.022, 0.40)};
	const FVector Flat(90, 180, 0);

	double InOut(double K) { return 0.5 - 0.5 * FMath::Cos(K * PI); }
	double OutCubic(double K) { return 1 - FMath::Pow(1 - K, 3.0); }
	double OutQuad(double K) { return 1 - (1 - K) * (1 - K); }
	double OutBack(double K) { const double Q = K - 1; return 1 + 2.70158 * Q * Q * Q + 1.70158 * Q * Q; }
	double Range(double A, double B) { return FMath::FRandRange(A, B); }
	FQuat Turned(const FVector& Deg) { return FAxes::Turn(Deg.X, Deg.Y, Deg.Z).Quat(); }

	FTweenRef Move(double Long, TFunction<void(double)> Step, double Delay = 0)
	{
		return FScript::Now().Tween(Long * FTable::Tempo, MoveTemp(Step), Delay * FTable::Tempo);
	}
}

const FVector FTable::PotAt(0, Y, -0.13);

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

void FChips::Set(int64 V)
{
	if (V == Amount) return;
	if (!Node->Shape.IsValid()) Node->Shape = Parts::Many(TEXT("chip"), 3);
	Amount = V;
	UInstancedStaticMeshComponent* C = Cast<UInstancedStaticMeshComponent>(Node->Shape.Get());
	if (!C) return;
	C->ClearInstances();
	struct FKind { int64 Worth; FLinearColor Colour; };
	static const FKind Kinds[] = {{1, {0.62f, 0.58f, 0.50f}}, {5, {0.42f, 0.035f, 0.035f}}, {25, {0.03f, 0.20f, 0.09f}}, {100, {0.022f, 0.022f, 0.028f}}, {500, {0.17f, 0.04f, 0.26f}}, {2500, {0.50f, 0.30f, 0.05f}}};
	TArray<TPair<int32, int32>> Columns;      // how many, of which
	int64 Rest = FMath::Max<int64>(0, V);
	for (int32 I = 0; I < 6; ++I)
	{
		const int64 D = Kinds[I].Worth;
		int64 Count = Rest / D;
		if (I < 5)
		{
			const int64 Ratio = Kinds[I + 1].Worth / D;
			Count %= Ratio;
			// Keep some small change in front of you, like a person would.
			if (D > 1 && Rest - Count * D >= Ratio * D * 2) Count += Ratio;
			Rest -= Count * D;
		}
		for (; Count > 0; Count -= 10) Columns.Add({int32(FMath::Min<int64>(Count, 10)), I});
	}
	// Hexagonal packing, spiralling out from the first column.
	static const FVector2D Spots[] = {{0, 0}, {1, 0}, {0.5, 0.87}, {-0.5, 0.87}, {-1, 0}, {1.5, 0.87}, {-1.5, 0.87}, {0, 1.74}, {1, 1.74}, {-1, 1.74}, {0.5, -0.87}, {-0.5, -0.87}, {1.5, -0.87}, {-1.5, -0.87}};
	FRandomStream Dice(Seed);
	TArray<FTransform> Where;
	TArray<int32> What;
	for (int32 K = 0; K < Columns.Num(); ++K)
	{
		const TPair<int32, int32>& Col = Columns[Columns.Num() - 1 - K];
		const FVector2D S = Spots[K % 14] * 0.046;
		const double Up = K / 14 * 10 * 0.0056;
		for (int32 J = 0; J < Col.Key; ++J)
		{
			Where.Add(FPlace{FAxes::Turn(0, Dice.FRand() * 360, 0), FVector(S.X + Dice.FRandRange(-0.001f, 0.001f), Up + J * 0.0056, S.Y + Dice.FRandRange(-0.001f, 0.001f))}.Unreal());
			What.Add(Col.Value);
		}
	}
	if (Where.IsEmpty()) return;
	C->AddInstances(Where, false);
	for (int32 I = 0; I < What.Num(); ++I)
	{
		const FLinearColor& Q = Kinds[What[I]].Colour;
		C->SetCustomDataValue(I, 0, Q.R, false);
		C->SetCustomDataValue(I, 1, Q.G, false);
		C->SetCustomDataValue(I, 2, Q.B, I == What.Num() - 1);
	}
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
	const double L = 0.68, R = 1.09, Bend = PI * R;
	double U = FMath::Fmod((4 * L + 2 * Bend) * I / N + L, 4 * L + 2 * Bend);
	const auto At = [](double X, double Z, double Yaw) { return FPlace{FAxes::Turn(0, FMath::RadiansToDegrees(Yaw), 0), FVector(X, 0, Z)}; };
	if (U < 2 * L) return At(L - U, R, PI);
	U -= 2 * L;
	if (U < Bend) return At(-L - R * FMath::Sin(U / R), R * FMath::Cos(U / R), PI - U / R);
	U -= Bend;
	if (U < 2 * L) return At(U - L, -R, 0);
	U -= 2 * L;
	return At(L + R * FMath::Sin(U / R), -R * FMath::Cos(U / R), -U / R);
}

FTable::FTable(FStage& InStage, FVoices& InSound, const TArray<FString>& InKinds, bool bInMe) : Kinds(InKinds), Stage(InStage), Sound(InSound), bMe(bInMe)
{
	N = Kinds.Num();
	Parts::Add(World, TEXT("table"));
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
		S.Root->At = SeatAt(I, N);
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
		P->Gaze = FVector(0, 0.85, 0.05);
		People.Add(P);
		Cigars.Add(P->SmokeAt && !bMine ? MakeShared<FSmoke>(0.7) : TSharedPtr<FSmoke>());
		Live.Add(true);
		Holding.Add(false);
		TurnOf.Add(0);
		Busy.Add(false);
		Holes.AddDefaulted();
		Stacks.Add(Pile(bMine ? Here(-0.15, 0.61) : Here(-0.27, 0.52)));
		Bets.Add(Pile(bMine ? Here(-0.04, 0.80) : Here(0, 0.71)));
		const TSharedPtr<FAshtray> T = MakeShared<FAshtray>(World);
		T->Node->At = bMine ? Here(-0.36, 0.79) : Here(0.29, 0.50);
		Trays.Add(T);
		Glasses.Add(Drink(World, Kinds[I]));
		Glasses[I]->At = bMine ? Here(-0.54, 0.76) : Here(-0.375, 0.585);
	}
	Pot = Pile({FAxes(), PotAt});
	Offer = Pile({Seats[0].Root->At.B, Spot(0, -0.16, 0.80)});
	Button = Parts::Add(World, TEXT("button"));
	Button->At.O = FVector(0, Y, 0);
	Button->bShow = bMe;
	Deck = Parts::Add(World, TEXT("deck"));
	Deck->bShow = false;
}

FTable::~FTable() = default;

FNodeRef FTable::Drink(FNode& To, const FString& Kind) { return Parts::Add(To, TEXT("drink_") + Kind); }

FVector FTable::Spot(int32 I, double X, double Z, double H) const { return Seats[I].Root->At * FVector(X, H, Z); }
FVector FTable::Spot(int32 I, double X, double Z) const { return Spot(I, X, Z, Y); }
FVector FTable::HeadPos(int32 I) const { return I == 0 && bMe ? Spot(0, 0, 0.1, 1.42) : People[I]->Head->Global().O + FVector(0, 0.22, 0); }

void FTable::Tick(double Dt)
{
	Time += Dt;
	// Attention: people watch whoever is acting; whoever is acting watches the pot or their cards.
	for (int32 I = 0; I < N; ++I)
	{
		FPuppet& P = *People[I];
		if (Busy[I]) continue;
		if (const FVector2D* D = Looks.Find(I))
		{
			P.bSteered = true;
			P.Gaze = Seats[I].Root->At * (FVector(0, 1.36, 0.05) + FVector(FMath::Sin(D->X) * FMath::Cos(D->Y), FMath::Sin(D->Y), FMath::Cos(D->X) * FMath::Cos(D->Y)) * 1.6);
		}
		else if (I == Active)
		{
			const double Phase = FMath::Fmod(Time + I * 1.7, 4.4);
			P.Gaze = Phase < 1.3 ? (Holding[I] && !Holes[I].IsEmpty() ? Holes[I][0]->Node->Global().O : Spot(I, 0, 0.55)) : Phase < 2.8 ? FVector(0, 0.8, 0.05) : HeadPos(0);
		}
		else if (Active >= 0) P.Gaze = HeadPos(Active);
	}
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
	if (Side == 0 && Holding[I]) return Move(D, [](double) {});
	const TSharedPtr<FPuppet> P = People[I];
	const FVector A = P->Hand[Side];
	const FQuat Q = P->Wrist[Side];
	FTweenRef& Now = Hands.FindOrAdd(I * 2 + Side);
	if (Now) Now->Stop();
	Now = Move(D, [P, A, Q, To, Turn, Side](double T) {
		const double K = InOut(T);
		P->Hand[Side] = FMath::Lerp(A, To, K) + FVector(0, FMath::Sin(K * PI) * 0.035, 0);
		P->Wrist[Side] = FQuat::Slerp(Q, Turn, K);
	});
	return Now;
}

void FTable::Rest(int32 I, double D)
{
	People[I]->Lean = 0;
	for (int32 S = 0; S < 2; ++S)
	{
		if (S == 0 && Holding[I]) continue;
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

FCo FTable::MoveChips(int64 Amount, FPlace From, FPlace To, double D, double Delay)
{
	if (Amount <= 0) co_return;
	FChips C;
	C.Node = World.Add();
	C.Node->At = From;
	C.Seed = FMath::Rand();
	C.Set(Amount);
	if (Delay > 0) co_await Wait(Delay);
	co_await FScript::Until(Fly(C.Node, To, D, 0.035));
	World.Remove(C.Node);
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
	return {Seats[I].Root->At.B * FAxes::About(FVector(0, 1, 0), PI + (K ? -0.10 : 0.09)), Spot(I, 0.034 - K * 0.068, I || !bMe ? 0.54 : 0.52) + FVector(0, 0.0012 * (K + 1), 0)};
}

FPlace FTable::BoardAt(int32 K) const { return FPlace{FAxes::Turn(27, 0, 0), FVector((K - 2) * 0.139, Y + 0.043, 0.09)}.Scaled(BoardScale); }

FPlace FTable::Held(int32 I, double K) const
{
	// Fanned in one plane, square to the eye; the second card lies on the first.
	const bool bMine = I == 0 && bMe;
	const FVector Mid = bMine ? Spot(0, 0.199, 0.416, 1.107) : Spot(I, 0.152, 0.386, 1.031);
	const FVector From = Spot(I, 0, bMine ? 0.05 : 0.0, bMine ? 1.52 : 1.22);
	const FVector Up = (From - Mid).GetSafeNormal();
	FVector Right = Seats[I].Root->At.B * FVector(-1, 0, 0);
	Right = (Right - Up * FVector::DotProduct(Right, Up)).GetSafeNormal();
	const FAxes Plane{Right, Up, FVector::CrossProduct(Right, Up)};
	const double S = bMine ? 1.32 : 1.05;
	// They turn about a point near the thumb.
	const FAxes B = FAxes::About(Up, 0.16 - K * 0.32) * Plane;
	const FVector Pivot = Mid + Plane.Z * 0.050 * S;
	return FPlace{B, Pivot - B.Z * 0.050 * S + B.X * (K - 0.5) * 0.034 * S + Up * (K - 0.5) * 0.0024}.Scaled(S);
}

void FTable::Clear()
{
	for (int32 I = 0; I < N; ++I)
	{
		Holding[I] = false;
		Trays[I]->Stub();
		for (const FCardRef& C : Holes[I]) Drop(C);
		Holes[I].Reset();
	}
	for (const FCardRef& C : Board) Drop(C);
	Board.Reset();
	Offer.Set(0);
	Pot.Set(0);
	for (int32 I = 0; I < N; ++I)
	{
		Bets[I].Set(0);
		People[I]->Mood = People[I]->Slump = People[I]->Tense = 0;
		if (Live[I]) Rest(I);
	}
}

void FTable::SetButton(int32 I) { Fly(Button, {FAxes(), Spot(I, 0.19, 0.60)}, 0.5, 0.03); }

FCo FTable::Shuffle(int32 I)
{
	// The deck goes round and everybody shuffles it: in the encrypted deal that is exactly what happens.
	if (!Deck->bShow)
	{
		Deck->bShow = true;
		Deck->At = {FAxes(), FVector(0, Y, -0.12)};
	}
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

FCo FTable::Cut()
{
	if (Deck->bShow) co_await FScript::Until(Fly(Deck, {FAxes(), FVector(0, Y, -0.12)}, 0.3, 0.02));
	else Sound.Play(TEXT("shuffle"), FVector(0, 0.8, -0.1), -3);
	co_await Wait(0.2);
}

FCo FTable::Deal(TArray<int32> Order)
{
	for (int32 K = 0; K < 2; ++K)
	{
		for (const int32 I : Order)
		{
			const FCardRef C = NewCard(FPlace{FAxes(), FVector(0, Y + 0.02, -0.12)}.Scaled(1.05));
			Holes[I].Add(C);
			Fly(C->Node, Lay(I, K).Scaled(1.05), 0.34, 0.06);
			Sound.Play(FString::Printf(TEXT("card%d"), FMath::RandHelper(3)), Spot(I, 0, 0.5), -5);
			co_await Wait(0.16);
		}
	}
	Deck->bShow = false;
	co_await Wait(0.28);
	for (const int32 I : Order) if (I != 0 || !bMe) Lift(I, 0.1 + FMath::FRand() * 0.9);
}

FCo FTable::PickUp(TArray<FString> Cards)
{
	// This is the only place a hidden face is ever set, because these are the only hidden cards this computer can read.
	if (Holes[0].Num() < 2 || Cards.Num() < 2) co_return;
	Take(0);
	for (int32 K = 0; K < 2; ++K)
	{
		const FCardRef C = Holes[0][K];
		C->Set(Cards[K]);
		// Cards in your own hand catch a little extra light so they are always readable.
		C->Tint(FLinearColor(0.52f, 0.505f, 0.48f), 0.10f);
		Fly(C->Node, Held(0, K), 0.45, 0.02);
		TurnOver(C, 0.4 * Tempo, 0, false);
	}
	Sound.Play(TEXT("flip"), -6);
	co_await Wait(0.45);
}

FCo FTable::Lift(int32 I, double Delay)
{
	co_await Wait(Delay);
	if (Holes[I].Num() < 2 || Holding[I] || !Live[I]) co_return;
	Take(I);
	for (int32 K = 0; K < 2; ++K)
	{
		Fly(Holes[I][K]->Node, Held(I, K), 0.45, 0.02);
		TurnOver(Holes[I][K], 0.4 * Tempo, 0, false);
	}
}

void FTable::Take(int32 I)
{
	// The left hand closes round the cards: fingers behind, thumb in front.
	const FPlace C = Held(I, 0.5);
	const double S = C.B.X.Size();
	const FAxes B = C.B.Straight();
	const FAxes Palm{-B.X, B.Z, B.Y};
	const FVector At = C.O - Palm * FVector(-0.002, -0.054 - 0.0525 * S, 0.031);
	const FPlace Seat = Seats[I].Root->At;
	const FAxes In{Seat.B.Back(Palm.X), Seat.B.Back(Palm.Y), Seat.B.Back(Palm.Z)};
	People[I]->Grip(0, EGrip::Hold);
	ReachQuat(I, 0, Seat.Back(At), In.Quat(), 0.45);
	Holding[I] = true;
}

void FTable::LetGo(int32 I)
{
	++TurnOf[I];
	Holding[I] = false;
	People[I]->Grip(0, EGrip::Rest);
}

FCo FTable::OpenBoard(TArray<FString> Cards)
{
	TArray<FCardRef> Fresh;
	for (const FString& Code : Cards)
	{
		const FCardRef C = NewCard({FAxes(), FVector(0, Y + 0.02, -0.14)});
		C->Set(Code);
		Fly(C->Node, BoardAt(Board.Num()), 0.30, 0.04);
		Board.Add(C);
		Fresh.Add(C);
		Sound.Play(FString::Printf(TEXT("card%d"), FMath::RandHelper(3)), FVector(0, 0.8, 0), -4);
		co_await Wait(0.12);
	}
	co_await Wait(0.28);
	for (int32 I = 0; I < N; ++I) if (Live[I] && !Holes[I].IsEmpty()) People[I]->Gaze = FVector(0, 0.8, 0.05);
	for (const FCardRef& C : Fresh)
	{
		TurnOver(C, 0.36 * Tempo, 0, true);
		Sound.Play(TEXT("flip"), FVector(0, 0.8, 0), -2);
		co_await Wait(Fresh.Num() > 1 ? 0.22 : 0.40);
	}
	co_await Wait(0.25);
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
			Fly(Holes[0][K]->Node, FPlace{FAxes::About(FVector(1, 0, 0), 0.25), Spot(0, 0.045 - K * 0.09, 0.62) + FVector(0, 0.02, 0)}.Scaled(1.15), 0.4);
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
		TurnOver(C, 0.2 * Tempo, 1, false);
		Fly(C->Node, {FAxes::Turn(0, FMath::FRand() * 360, 0), FVector(-0.36 + Range(-0.04, 0.04), Y + 0.002 + FMath::FRand() * 0.004, -0.20 + Range(-0.03, 0.03))}, 0.45, 0.07);
		Fade(C);
	}
	if (!bMine) for (int32 S = 0; S < 2; ++S) Reach(I, S, FVector(S ? -0.08 : 0.08, Y + 0.03, 0.62), Flat, 0.18);
	co_await Wait(0.25);
	People[I]->Lean = -0.5;
	People[I]->Slump = 0.35;
	Rest(I);
}

FCo FTable::Fade(FCardRef C)
{
	co_await Wait(0.95);
	const FAxes B = C->Node->At.B;
	co_await FScript::Until(FScript::Now().Tween(0.25, [C, B](double K) { C->Node->At.B = B.Scaled(FMath::Max(0.001, 1 - K)); }));
	Drop(C);
}

FCo FTable::Collect(int64 Total)
{
	bool bAny = false;
	for (FChips& B : Bets)
	{
		if (B.Amount <= 0) continue;
		bAny = true;
		MoveChips(B.Amount, B.Node->At, Pot.Node->At, 0.38);
		B.Set(0);
	}
	if (bAny)
	{
		Sound.Play(TEXT("chips_push"), PotAt, -3);
		co_await Wait(0.38);
	}
	Pot.Set(Total);
}

FCo FTable::GiveBack(int32 I, int64 Amount, int64 Stack)
{
	Bets[I].Set(Bets[I].Amount - Amount);
	Sound.Play(TEXT("chip2"), Stacks[I].Node->At.O);
	co_await MoveChips(Amount, Bets[I].Node->At, Stacks[I].Node->At, 0.35);
	Stacks[I].Set(Stack);
}

FCo FTable::Win(TArray<FPrize> Winners, int64 LeftInPot, TMap<int32, int64> NewStacks)
{
	Pot.Set(LeftInPot);
	for (const FPrize& W : Winners)
	{
		FPuppet& P = *People[W.Seat];
		LetGo(W.Seat);
		P.Mood = 1;
		P.Talk = 1;
		P.Lean = 0.9;
		for (int32 S = 0; S < 2; ++S) Reach(W.Seat, S, FVector(S ? -0.13 : 0.13, Y + 0.05, 0.68), Flat, 0.35);
		MoveChips(W.Amount, Pot.Node->At, Stacks[W.Seat].Node->At, 0.7, 0.25);
	}
	Sound.Play(TEXT("chips_win"), PotAt);
	co_await Wait(0.4);
	for (const FPrize& W : Winners) for (int32 S = 0; S < 2; ++S) Reach(W.Seat, S, FVector(S ? -0.22 : 0.10, Y + 0.05, 0.42), Flat, 0.55);
	co_await Wait(0.55);
	for (const FPrize& W : Winners)
	{
		Stacks[W.Seat].Set(NewStacks.FindRef(W.Seat));
		Rest(W.Seat);
	}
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

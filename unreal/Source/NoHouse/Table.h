#pragma once

#include "CoreMinimal.h"
#include "Puppet.h"
#include "Script.h"
#include "Space.h"

class FStage;
class FVoices;
class UAudioComponent;
class UPointLightComponent;

/** The chairs round the oval, each on its own trapdoor. */
struct FSeat
{
	FNodeRef Root;        // stands on the floor, +Z towards the table
	FNodeRef Drop;        // what goes down with the trapdoor
	FNodeRef Leaf[2];
	FNodeRef Pit;
};

struct FCard
{
	FNodeRef Node, Spin, Face, Back;
	FString Code;
	/** An unknown card has no face at all. There is nothing here to peek at. */
	void Set(const FString& Code);
	void Tint(const FLinearColor& C, float Shine = 0);
	/** Turned about its length: 0 is face up, 1 is face down. */
	double Turned = 1, High = 0;
	void Turn(double T, double H) { Turned = T; High = H; Pose(); }
	void Pose();
};
using FCardRef = TSharedPtr<FCard>;

/** Chips worth an exact amount. */
struct FChips
{
	FNodeRef Node;
	int64 Amount = -1;
	int32 Seed = 0;
	void Set(int64 V);
};

/** The clock of the house: when it is your turn, your cigarette starts to burn. When it is gone, so is your turn. */
class FAshtray
{
public:
	FAshtray(FNode& To);
	void Light(double Seconds);
	void Stub();
	void Tick(double Dt, const FVector& Eye, FVoices& Sound);
	FNodeRef Node;

private:
	void Show(double K);
	FNodeRef Lying, Paper, Ash, Hot;
	TWeakObjectPtr<UPointLightComponent> Glow;
	TSharedPtr<FSmoke> Smoke;
	struct FSpark { FVector At, Speed; double Left = 0; FNodeRef Node; };
	TArray<FSpark> Sparks;
	double Left = -1, Total = 45, Time = 0;
	FVector Tip;
	bool bHissed = false;
	TWeakObjectPtr<UAudioComponent> Hiss;
};

/** One winner and what they get. */
struct FPrize { int32 Seat; int64 Amount; };

/**
 * Everything that moves on the table: people, cards, chips. Told what happened,
 * it shows it; it never decides anything about the game.
 */
class FTable
{
public:
	/** How long every movement takes, compared to the quickest setting. */
	static double Tempo;
	static const FVector PotAt;
	/** Seat I of N: all the same way apart along the edge of the oval. */
	static FPlace SeatAt(int32 I, int32 N);

	/** With ME the first of them is the player, of whom only the arms are drawn. */
	FTable(FStage& Stage, FVoices& Sound, const TArray<FString>& Kinds, bool bMe);
	~FTable();

	int32 N = 0;
	TArray<FString> Kinds;
	TArray<TSharedPtr<FPuppet>> People;
	TArray<FSeat> Seats;
	TArray<FChips> Stacks, Bets;
	TArray<TArray<FCardRef>> Holes;
	TArray<FCardRef> Board;
	FChips Pot, Offer;
	TArray<bool> Live, Holding;
	TArray<TSharedPtr<FAshtray>> Trays;
	TMap<int32, FVector2D> Looks;       // seat -> where a real person looks (turn, tilt)
	int32 Active = -1;
	FVector Eye = FVector(0, 1.55, 1.11);    // the player's
	double Fall = 0;                         // how far the player has fallen, in metres

	void Tick(double Dt);

	FVector Spot(int32 I, double X, double Z, double Y) const;
	FVector Spot(int32 I, double X, double Z) const;
	FVector HeadPos(int32 I) const;
	static FScript::FPause Wait(double S) { return FScript::Wait(S * Tempo); }

	void Clear();
	void SetButton(int32 I);
	FCo Shuffle(int32 I);
	FCo Cut();
	FCo Deal(TArray<int32> Order);
	FCo PickUp(TArray<FString> Cards);
	FCo OpenBoard(TArray<FString> Cards);
	FCo Reveal(int32 I, TArray<FString> Cards);
	void Highlight(const TSet<FString>& Best);
	FCo Pay(int32 I, FString Kind, int64 Paid, int64 Bet, int64 Stack, bool bAllIn);
	void CountOut(int64 Amount, int64 Stack);
	void TakeBack(int64 Stack);
	FCo Check(int32 I);
	FCo Fold(int32 I);
	FCo Collect(int64 Total);
	FCo GiveBack(int32 I, int64 Amount, int64 Stack);
	FCo Win(TArray<FPrize> Winners, int64 LeftInPot, TMap<int32, int64> NewStacks);
	FCo Bust(int32 I);
	FCo Gesture(int32 I, FString What);

private:
	struct FMove { double Long; FVector At; FVector Turn; EGrip Grip; };
	static const TArray<FMove>& Moves(const FString& What);

	FPlace SeatPlace(int32 I) const { return Seats[I].Root->Global(); }
	FTweenRef Reach(int32 I, int32 Side, const FVector& To, const FVector& Turn, double D);
	FTweenRef ReachQuat(int32 I, int32 Side, const FVector& To, const FQuat& Turn, double D);
	void Rest(int32 I, double D = 0.4);
	FTweenRef Fly(const FNodeRef& Node, const FPlace& To, double D, double Lift = 0.05);
	FCo MoveChips(int64 Amount, FPlace From, FPlace To, double D = 0.35, double Delay = 0);
	FCardRef NewCard(const FPlace& At);
	void Drop(const FCardRef& C);
	FPlace Lay(int32 I, int32 K) const;
	FPlace Held(int32 I, double K) const;
	FPlace BoardAt(int32 K) const;
	void Take(int32 I);
	void LetGo(int32 I);
	FCo Lift(int32 I, double Delay);
	FCo OpenTrap(int32 I);
	FCo Fade(FCardRef C);
	FCo Heart(FVector From, FVector To, double Delay);
	FCo Trick(FVector From);
	FCo TurnOver(FCardRef C, double Long, double To, bool bJump);
	void Flourish(int32 I, int32 Step, const FVector& Hand);
	void Hop(const FNodeRef& N);
	FNodeRef Drink(FNode& To, const FString& Kind);

	FStage& Stage;
	FVoices& Sound;
	FNode World;
	FNodeRef Button, Deck;
	TArray<FNodeRef> Glasses;
	TArray<TSharedPtr<FSmoke>> Cigars;      // one per seat, or none
	struct FBreath { TSharedPtr<FSmoke> Smoke; FVector From; double Left; };
	TArray<FBreath> Breaths;
	TMap<int32, FTweenRef> Hands;
	TArray<int32> TurnOf;                   // counts what each person does; a gesture stops when it changes
	TSet<FNode*> Hopping;
	TArray<bool> Busy;
	double Time = 0;
	bool bMe = true;
};

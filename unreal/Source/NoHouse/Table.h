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
	/** The edge nearest to its owner curls up: 0 flat, 1 as far as somebody peeking lifts it. */
	double Curled = 0;
	void Curl(double K);
};
using FCardRef = TSharedPtr<FCard>;

/** Chips worth an exact amount: in neat columns, or thrown on a heap. */
struct FChips
{
	FNodeRef Node;
	int64 Amount = -1;
	int32 Seed = 0;
	bool bHeap = false;
	TArray<FPlace> At;           // every chip, as NODE has it
	TArray<int32> What;          // and its kind
	void Set(int64 V);
	/** More of them on top, without moving those that lie there already. Draw shows them. */
	void Pour(const TArray<int32>& More);
	void Draw() { Paint(Node, At, What); }
	int64 Worth() const;

	static TArray<int32> Change(int64 V);
	static TArray<FPlace> Columns(const TArray<int32>& What, int32 Seed);
	static void Paint(const FNodeRef& Node, const TArray<FPlace>& At, const TArray<int32>& What);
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
	/** The middle of the table as the player has it: a little nearer to them than the real one, and turned to them. */
	FPlace Mid;
	FVector PotAt() const { return Mid * FVector(0, 0.7614, -0.225); }
	/** Seat I of N: all the same way apart along the edge of the oval, the dealer in the middle of the far side being one more. */
	static FPlace SeatAt(int32 I, int32 N);

	/** With ME the first of them is the player, of whom only the arms are drawn. SHIFT is the chair of the first. */
	FTable(FStage& Stage, FVoices& Sound, const TArray<FString>& Kinds, bool bMe, int32 Shift = 0);
	~FTable();

	int32 N = 0;
	TArray<FString> Kinds;
	TArray<TSharedPtr<FPuppet>> People;
	TArray<FSeat> Seats;
	TArray<FChips> Stacks, Bets;
	TArray<TArray<FCardRef>> Holes;
	TArray<FCardRef> Board;
	FChips Pot, Offer;
	TArray<bool> Live;
	TArray<TSharedPtr<FAshtray>> Trays;
	TMap<int32, FVector2D> Looks;       // seat -> where a real person looks (turn, tilt)
	int32 Active = -1;
	FVector Eye = FVector(0, 1.55, 1.11);    // the player's
	double Fall = 0;                         // how far the player has fallen, in metres
	bool bPeek = false;                      // the player wants to see their cards
	double Peek = 0;                         // and how far along that is, 0 to 1
	bool CanPeek() const { return bDown && Live[0]; }

	void Tick(double Dt);

	FVector Spot(int32 I, double X, double Z, double Y) const;
	FVector Spot(int32 I, double X, double Z) const;
	FVector HeadPos(int32 I) const;
	static FScript::FPause Wait(double S) { return FScript::Wait(S * Tempo); }

	void Clear();
	/** Takes a person away, with everything of theirs. */
	void Vacate(int32 I);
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
	/** Whoever is left at the end: fists in the air, and it rains chips. */
	FCo Triumph(int32 I);

	// The dealer. Only ever told what everybody sees; never knows a face-down card.
	TSharedPtr<FPuppet> House;
	FVector HouseHead() const { return House->Head->Global().O + FVector(0, 0.30, 0); }
	void Watch(const FVector& What, double Seconds) { Watched = What; WatchedTill = Time + Seconds; }
	/** All cards go back to the dealer. */
	FCo Gather();
	/** Chips for the dealer: tapped on the tray, then into the box. */
	FCo Tip(int32 I, int64 Amount);
	/** An open hand towards whoever is to act. */
	FCo Ask(int32 I);
	/** A quiet game that never ends, to be looked at from outside. */
	FCo Attract(TArray<int32> Who);

private:
	struct FMove { double Long; FVector At; FVector Turn; EGrip Grip; };
	static const TArray<FMove>& Moves(const FString& What);

	FPlace SeatPlace(int32 I) const { return Seats[I].Root->Global(); }
	FTweenRef Reach(int32 I, int32 Side, const FVector& To, const FVector& Turn, double D);
	FTweenRef ReachQuat(int32 I, int32 Side, const FVector& To, const FQuat& Turn, double D);
	void Rest(int32 I, double D = 0.4);
	FTweenRef Fly(const FNodeRef& Node, const FPlace& To, double D, double Lift = 0.05);
	FCo MoveChips(int64 Amount, FPlace From, FPlace To, double D = 0.35, double Delay = 0);
	/** Each chip on its own way, those on top a little behind. */
	FCo Slide(TArray<int32> What, TArray<FPlace> From, TArray<FPlace> To, double D, double Hop);
	FCo Fiddle(int32 I);
	FCo Ponder(int32 I);
	TArray<double> NextWhim;                 // when each will next do something for no reason
	FCardRef NewCard(const FPlace& At);
	void Drop(const FCardRef& C);
	FPlace Lay(int32 I, int32 K) const;
	FPlace Under(int32 K) const;
	void Peeking(double Dt);
	FVector MyHand[2];                       // where the player's hands are when they do not peek
	FQuat MyWrist[2];
	bool bDown = false;                      // the player's cards lie in front of them, and they know them
	FPlace BoardAt(int32 K) const;
	void LetGo(int32 I);
	FCo Glance(int32 I, double Delay);
	FCo OpenTrap(int32 I);
	FCo Heart(FVector From, FVector To, double Delay);
	FCo Trick(FVector From);
	void Startle(int32 By);
	void Shower();
	FCo TurnOver(FCardRef C, double Long, double To, bool bJump);
	void Flourish(int32 I, int32 Step, const FVector& Hand);
	void Hop(const FNodeRef& N);
	FNodeRef Drink(FNode& To, const FString& Kind);

	FPuppet& Body(int32 I) const { return I < 0 ? *House : *People[I]; }
	void SetUpHouse();
	void TickHouse(double Dt);
	void HouseRest(double D = 0.35);
	/** A place in front of the dealer. */
	FVector Near(double X, double H, double Z) const { return HouseRoot->At * FVector(X, H, Z); }
	FPlace DeckInHand() const;
	void Hold(bool bIn, double D = 0.25);
	FCo Riffle();
	void Pitch(const FCardRef& C, const FPlace& To, double D, double Turns);
	FCo Push(FVector From, FVector To, int64 Amount, int64 Left, double D);

	FNodeRef HouseRoot;
	FVector HouseHand[2];
	FQuat HouseWrist[2];
	FVector Watched;
	double WatchedTill = 0;
	int32 HouseTurn = 0;                     // counts what the dealer does, as TurnOf
	bool bHolding = false;                   // the deck is in the dealer's left hand
	double InHand = 0;
	FPlace DeckFrom;
	FNodeRef RakeHead, RakeRod, RakeGrip;
	FVector RakeAt;                          // its head, as the dealer has it
	double RakeYaw = 0, Raking = 0;          // how firmly it is held, 0 to 1
	FNodeRef TipBox, TipChips;
	int32 TipCount = 0;
	int32 HouseWork = 0;                     // what the dealer has in hand just now, tips aside
	void IntoBox(int64 Amount);
	void RakeBack();
	FVector Toward(const FVector& What, double Most, double H) const;
	FCo Take(FPrize W, TArray<int32> What, TArray<FPlace> From, int64 Stack);
	FChips Pushed;                           // what the rake has in front of it
	TArray<FCardRef> Muck;                   // folded and burnt cards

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
	TArray<double> Until;                    // looking at their own cards till then
	double Time = 0;
	bool bMe = true;
};

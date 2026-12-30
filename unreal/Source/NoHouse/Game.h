#pragma once

#include "CoreMinimal.h"
#include "Hud.h"
#include "RustCore.h"
#include "Script.h"
#include "Table.h"

class FStage;
class FVoices;

/** Who sits where. The first is always the one at this computer. */
struct FSeating
{
	TArray<FString> Kinds, Names;
	TSet<int32> Bots;
	bool bOnline = false;
	bool bDemo = false;        // the player's seat plays itself; used for testing
	bool bShort = false;
	int32 Me = 0;              // my seat number in the core; on screen I am always 0
	int64 Room = 0;            // what the core calls the room, or 0 to start a practice game
	int32 RaiseEvery = 8;
	int32 Scene = 0;
};

/** Where somebody looks from: metres, and radians to the left and up. */
struct FEye
{
	FVector At = FVector(0, 1.55, 1.11);
	double Yaw = 0, Pitch = 0;
	double Fov = 59;           // from top to bottom, in degrees
	FAxes Axes() const { return FAxes::Turn(FMath::RadiansToDegrees(Pitch), FMath::RadiansToDegrees(Yaw), 0); }
	/** Where a place in the room is on screen. */
	FSpot See(const FVector& P, double Aspect) const;
};

/** Runs one match: pulls events from the rules core and plays them in order. */
class FGame
{
public:
	FGame(FStage& Stage, FVoices& Sound, const FSeating& Who);
	~FGame();

	void Tick(double Dt, double Aspect);
	/** Moves the head: pixels of the mouse. */
	void Mouse(const FVector2D& By, double Sensitivity);
	/** Out of chips, but still curious. */
	void Watch();
	void Feed(const TArray<FNews>& News);
	void Stop() { bOver = bDone = true; }

	const FSeating Who;
	FEye Eye;
	FHud Hud;
	TUniquePtr<FTable> Table;
	bool bOver = false, bWatching = false;
	double Fov = 59;
	int32 HandsPlayed = 0;

	TFunction<void(int32 Place)> Finished;
	TFunction<void(const FString& Winner)> Champion;
	TFunction<void(const FString& Why, const FString& Detail)> Trouble;
	/** The room starts another match. */
	TFunction<void(const FNews& Begin, const TArray<FNews>& Rest)> Again;

private:
	int32 N() const { return Who.Kinds.Num(); }
	int32 Seat(int64 I) const { return int32(((I - Who.Me) % N() + N()) % N()); }
	int32 Seat(const FNews& E, const TCHAR* K = TEXT("seat")) const { return Seat(E.Int(K)); }
	TArray<int64> Stacked(const FNews& E) const;
	void Tell(const FString& Op, NoHouseCore::FFields Fields = {}) const;
	FString Name(int32 I) const;

	FCo Run();
	FCo Play(FNews E);
	void Shout(int32 I, int32 Id);
	void Speak(int32 I, const FString& What, int32 Which);
	FCo Banter(int32 From, double Chance, TArray<int32> What);
	FCo Boast(int32 I);
	void Activate(int32 I);
	void ReadHand();
	void Money(const TArray<int64>& All);
	FCo BetsIn();
	FCo DropOut(int32 I);
	FCo OnHandStart(FNews E);
	FCo OnBet(FNews E);
	FCo OnTurn(FNews E);
	FCo OnPot(FNews E);
	FCo OnVoid(FNews E);
	FCo OnHandEnd();
	FCo OnLeft(int32 I);
	FCo OnBust(FNews E);
	FCo OnMatchEnd(int32 Winner);
	void Broke(const FString& Why, const FString& Detail = FString());

	FVoices& Sound;
	TArray<FNews> Queue;
	int64 Id = 0;
	int64 Bb = 10, Pot = 0, Level = 0, Mine = 0;
	TArray<int64> Stacks;
	TArray<bool> Out;
	TArray<int32> Order, Leaving;
	FVector2D Facing = FVector2D::ZeroVector, FacingTo = FVector2D::ZeroVector, Told = FVector2D(9, 9);
	double Time = 0, Due = -1, AskedAt = 0, ToldAt = 0;
	TMap<int32, double> Said;
	bool bFalling = false, bNext = true, bInHand = false, bDone = false, bAnswered = false, bShowing = false;
	int32 Shuffles = 0;

	// Last, so that everything still going on is stopped before the rest goes.
	FScript Script;
};

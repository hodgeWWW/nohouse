#pragma once

#include "CoreMinimal.h"
#include "Space.h"

class FJsonObject;

/** Cup and Pinch are for one's own cards: the hand that shields them and the one that lifts their edge. */
enum class EGrip : uint8 { Rest, Hold, Fist, Cup, Pinch, Count };

/** Smoke from one point: soft cards that rise, grow and thin out. */
class FSmoke
{
public:
	/** ONCE: a single puff that blows along WAY. */
	FSmoke(double Size, bool bOnce = false);
	~FSmoke();
	void Tick(double Dt, const FVector& From, const FVector& Eye);
	double Pace = 1;
	FVector Way = FVector::ZeroVector;
	bool bOn = true;

private:
	struct FPuff { FVector At, Speed; double Age, Life, Seed; bool bUsed; };
	TArray<FPuff> Puffs;
	TWeakObjectPtr<UInstancedStaticMeshComponent> Shape;
	double Size, Next = 0;
	bool bOnce;
	double Age = 0;
};

/** One seated character: put together from sculpted parts and posed entirely here. Faces +Z; the floor under the chair is the origin. */
class FPuppet
{
public:
	/** Kinds in the order that rooms number them. */
	static const TArray<FString>& Kinds();
	static int32 FurLayers;

	FPuppet(FNode& To, const FString& Kind, bool bOnlyArms);

	FString Kind;
	FNodeRef Root, Body, Head;
	FNodeRef SmokeAt;

	/** What it should be doing. The table moves these. */
	FVector Hand[2] = {FVector(0.24, 0.79, 0.40), FVector(-0.24, 0.79, 0.40)};
	FQuat Wrist[2];
	FVector Gaze = FVector(0, 0.8, 1.2);      // where it looks, in the room
	double Lean = 0, Slump = 0, Mood = 0, Talk = 0, Tense = 0;
	double Speaking = 0, Shake = 0, Nod = 0;  // seconds left
	bool bSteered = false;                    // a real person turns this head

	void Grip(int32 Side, EGrip Pose);
	const FNodeRef& HandNode(int32 Side) const { return Arms[Side].Hand; }
	void Tick(double Dt);

private:
	struct FArm { double S = 1; FVector Shoulder; FNodeRef Upper, Fore, Hand, Pose[int32(EGrip::Count)]; };
	struct FEar { FNodeRef Node; FVector Rest, Now; };

	FNodeRef Part(FNode& To, const FString& Name);
	void Eyes(const FJsonObject& E);
	void TickHead(double Dt);
	void TickLids(double Dt);
	void Solve(int32 Side);
	static void Bone(const FNodeRef& N, const FVector& From, const FVector& To, double Length, double Mirror);

	FArm Arms[2];
	TArray<FEar> Ears;
	TArray<FNodeRef> Balls, Lids;
	FNodeRef Jaw;
	double Droop = 0.3, Time = 0, Blink = 2, NextGlance = 0, JawOpen = 0;
	FVector Turn = FVector::ZeroVector;       // of the body, in radians
	double Bob = 0;
	FVector HeadWay = FVector(0, 0, 1), EyeWay = FVector(0, 0, 1);
	FVector2D Glance = FVector2D::ZeroVector;
};

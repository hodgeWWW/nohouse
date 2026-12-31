#pragma once

#include "Table.h"

/** What Table.cpp and Dealer.cpp both move things with. */
namespace Moving
{
	inline const double Y = 0.7614;          // just above the felt
	inline const double BoardScale = 1.72;
	inline const FVector RestAt[2] = {FVector(0.16, Y + 0.022, 0.40), FVector(-0.16, Y + 0.022, 0.40)};
	inline const FVector Flat(90, 180, 0);
	inline const FVector HouseRight(-0.15, Y + 0.022, 0.555);
	// Looking at one's cards: the left hand lies round the far side as a screen, the right one holds the cards down
	// with its fingers and lifts the near edge with the thumb.
	inline const FVector CoverAt[2] = {FVector(0.125, 0.804, 0.540), FVector(-0.074, 0.838, 0.401)};
	inline const FVector CoverTurn[2] = {FVector(84, 108, 0), FVector(85, 208, 4)};
	inline const EGrip CoverGrip[2] = {EGrip::Cup, EGrip::Pinch};
	// How far the edge rolls up, and over how much of the card. The lower one goes round the upper one.
	inline const double PeekBend = 0.92, PeekReach[2] = {0.058, 0.0625};

	struct FChipKind { int64 Worth; FLinearColor Colour; };
	inline const FChipKind ChipKinds[6] = {{1, {0.62f, 0.58f, 0.50f}}, {5, {0.42f, 0.035f, 0.035f}}, {25, {0.03f, 0.20f, 0.09f}}, {100, {0.022f, 0.022f, 0.028f}}, {500, {0.17f, 0.04f, 0.26f}}, {2500, {0.50f, 0.30f, 0.05f}}};

	inline double InOut(double K) { return 0.5 - 0.5 * FMath::Cos(K * PI); }
	inline double OutCubic(double K) { return 1 - FMath::Pow(1 - K, 3.0); }
	inline double OutQuad(double K) { return 1 - (1 - K) * (1 - K); }
	inline double OutBack(double K) { const double Q = K - 1; return 1 + 2.70158 * Q * Q * Q + 1.70158 * Q * Q; }
	inline double Range(double A, double B) { return FMath::FRandRange(A, B); }
	inline FQuat Turned(const FVector& Deg) { return FAxes::Turn(Deg.X, Deg.Y, Deg.Z).Quat(); }

	inline FTweenRef Move(double Long, TFunction<void(double)> Step, double Delay = 0)
	{
		return FScript::Now().Tween(Long * FTable::Tempo, MoveTemp(Step), Delay * FTable::Tempo);
	}
}

using namespace Moving;

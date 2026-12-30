#pragma once

#include "CoreMinimal.h"

/** Everything that is written on screen, in English and Chinese. See Art/Data/lang.json. */
namespace Words
{
	extern bool bChinese;
	FString T(const FString& Key);
	/** Puts VALUES in place of each %s and %d. */
	FString Fill(const FString& Key, const TArray<FString>& Values);
	inline FString Str(int64 N) { return FString::Printf(TEXT("%lld"), N); }
	/** "TWO PAIR  K & 10" for the hand you hold. */
	FString Hand(const FString& Rank, const TArray<int64>& Of);
	FString Place(int32 N);
	/** Whatever the core gives as a reason. */
	FString Why(const FString& Reason, const FString& Detail);
}

/** What the player has chosen, kept in Saved/settings.json. */
namespace Prefs
{
	double Num(const FString& Key, double Otherwise);
	bool Yes(const FString& Key, bool Otherwise);
	FString Str(const FString& Key, const FString& Otherwise);
	void Set(const FString& Key, double V);
	void Set(const FString& Key, bool V);
	void Set(const FString& Key, const FString& V);
}

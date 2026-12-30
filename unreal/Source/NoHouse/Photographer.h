#pragma once

#include "CoreMinimal.h"

class FFront;

/** Goes through every scene, a hand that plays itself and every menu, takes pictures, and closes the game. Writes result.json. */
class FPhotographer
{
public:
	FPhotographer(FFront& Front, const FString& Folder);
	void Tick();

private:
	struct FShot { FString Name; double Settle; TFunction<void()> Set; bool bPicture = true; };
	void Finish(bool bComplete);
	static bool Compiling();
	static void Tell(const FString& Command);

	FFront& Front;
	FString Folder, Core;
	TArray<FShot> Shots;
	int32 Now = -1;
	double Started, Calm, Shown = 0;
	int32 Frames = 0;
	bool bTaken = false, bDone = false;
	TArray<TPair<FString, double>> Pace;     // milliseconds per frame in each picture
	TArray<FString> Missing;
	int32 Meshes = 0, Woken = 0;
	double Gpu = 0, Game = 0, Render = 0;    // milliseconds, summed over the frames of one shot
	TArray<TPair<FString, FString>> Costs;
	TArray<FString> Unseen;
	FString Undoing;                         // switches on again what was switched off for a measurement
};

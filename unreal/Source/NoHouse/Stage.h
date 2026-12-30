#pragma once

#include "CoreMinimal.h"
#include "Space.h"

class AActor;
class FJsonObject;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UWorld;

/** Where somebody looks from, in Unreal's centimetres. */
struct FStageView
{
	FVector Eye = FVector::ZeroVector;
	FRotator Look = FRotator::ZeroRotator;
	float Fov = 60.0f;
};

/** One of the places to play in, made by tools/scenes, with its light, its air and whatever lives there. */
class FStage
{
public:
	/** The scenes in the order that a room's rules number them. */
	static const TArray<FString>& Names();

	TArray<FStageView> Views;
	FString Name;
	float Exposure = 0.0f;
	int32 Meshes = 0;
	TArray<FString> Missing;
	double Bump = 0;         // somebody hit the table
	double Drama = 0;        // everything but the lamp over the table goes down

	~FStage() { Clear(); }
	/** Puts up another scene in place of the one that stands. False if there is no such scene. */
	bool Build(UWorld* World, const FString& Name);
	void Clear();
	/** Starts to load everything a scene is made of, without holding up the game. It then stays in memory. */
	static void Fetch(const FString& Name);
	/** Whether all that was asked for has come. */
	static bool Ready(const FString& Name);
	void Tick(double Dt, const FVector& Eye);
	void Flicker(double Amount) { Unsteady = FMath::Max(Unsteady, Amount); }

	static TSharedPtr<FJsonObject> ReadJson(const FString& File);
	/** Name -> asset, for everything that is not part of a scene. */
	static void ReadAssets(TMap<FString, FString>& All);
	/** A bare actor that things can be hung on. */
	static AActor* Stand(UWorld* World, const FTransform& At = FTransform::Identity);

private:
	struct FLamp { TWeakObjectPtr<UPointLightComponent> Light; float Power = 0; FString Name; double Phase = 0; };
	struct FSwimmer { double Phase, Lane, High, Deep, Size, Rush; };
	struct FShoal
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Shape;
		TArray<FSwimmer> All;
		FString Way;
		FVector Centre, Size;
		double Speed = 1;
		TArray<FTransform> Now;
	};
	struct FDrop { FVector At; double Fall, Phase; };

	void Shine(const FJsonObject& Scene);
	void Air(UWorld* World, const FJsonObject& Scene);
	void Life(const FJsonObject& Scene, const TMap<FString, FString>& Assets);
	void Swim();
	void Weather(double Dt);

	TArray<TWeakObjectPtr<AActor>> Actors;
	TWeakObjectPtr<AActor> Root;
	TArray<FLamp> Lamps;
	TArray<FShoal> Shoals;
	TWeakObjectPtr<UInstancedStaticMeshComponent> Falling;
	TArray<FDrop> Drops;
	bool bRises = false;
	TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> Bulbs;
	double Time = 0, Unsteady = 0, Dramatic = 0;
};

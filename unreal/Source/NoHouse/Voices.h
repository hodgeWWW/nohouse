#pragma once

#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/WeakObjectPtr.h"

class UAudioComponent;
class USceneComponent;
class USoundAttenuation;
class USoundBase;
class UWorld;

/** Every sound: what happens at the table, what is said, the music and the room behind it. */
class FVoices
{
public:
	FVoices(UWorld* World);
	~FVoices();

	/** Volumes from 0 to 1.5. */
	void SetLevels(double Music, double Sounds, double Voice);
	/** Each scene has its own music and its own hum. */
	void Scene(const FString& Name);
	void Tick(double Dt);

	/** AT is a place in the room; without one the sound is in your head. */
	void Play(const FString& Name, const FVector& At, double Db = 0, double Pitch = 1);
	void Play(const FString& Name, double Db = 0, double Pitch = 1);
	/** The same, but it can be stopped again. */
	TWeakObjectPtr<UAudioComponent> Hold(const FString& Name, const FVector& At, double Db = 0);
	/** Says a line and tells how long that takes. */
	double Say(const FString& Clip, const FVector* At);
	/** What KIND can say of WHAT: English, then Chinese, for each way of saying it. */
	static TArray<FString> Line(const FString& Kind, const FString& What, int32 Which);

private:
	USoundBase* Load(const FString& Name);
	USoundAttenuation* Fade(double Metres);

	TWeakObjectPtr<UWorld> World;
	/** Nothing else in the engine holds on to these: without a strong pointer the music is gone at the next cleaning up. */
	struct FLoop { TStrongObjectPtr<UAudioComponent> Now; double Base = 0, Level = 0; };
	FLoop Music, Room;
	TArray<TPair<TStrongObjectPtr<UAudioComponent>, double>> Leaving;
	double MusicLevel = 0.7, SoundLevel = 0.9, VoiceLevel = 1.0;
	FString Playing;
};

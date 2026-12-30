#include "Voices.h"
#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "NoHouse.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWave.h"
#include "Space.h"
#include "Stage.h"
#include "UObject/StrongObjectPtr.h"

namespace
{
	double Loud(double Db) { return FMath::Pow(10.0, Db / 20.0); }

	TMap<FString, TStrongObjectPtr<USoundBase>>& Cache()
	{
		static TMap<FString, TStrongObjectPtr<USoundBase>>& Map = *new TMap<FString, TStrongObjectPtr<USoundBase>>;   // never taken down: at exit the engine goes first
		return Map;
	}
}

FVoices::FVoices(UWorld* InWorld) : World(InWorld) {}

FVoices::~FVoices()
{
	for (FLoop* L : {&Music, &Room}) if (L->Now.IsValid()) L->Now->Stop();
}

USoundBase* FVoices::Load(const FString& Name)
{
	if (const TStrongObjectPtr<USoundBase>* Found = Cache().Find(Name)) return Found->Get();
	USoundBase* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Sounds/S_%s.S_%s"), *Name, *Name));
	if (!S) UE_LOG(LogNoHouse, Warning, TEXT("No sound called %s"), *Name);
	Cache().Add(Name, TStrongObjectPtr<USoundBase>(S));
	return S;
}

USoundAttenuation* FVoices::Fade(double Metres)
{
	static TMap<int32, TStrongObjectPtr<USoundAttenuation>>& Made = *new TMap<int32, TStrongObjectPtr<USoundAttenuation>>;   // never taken down: at exit the engine goes first
	TStrongObjectPtr<USoundAttenuation>& A = Made.FindOrAdd(FMath::RoundToInt(Metres * 10));
	if (!A.IsValid())
	{
		A.Reset(NewObject<USoundAttenuation>());
		FSoundAttenuationSettings& S = A->Attenuation;
		S.bAttenuate = true;
		S.bSpatialize = true;
		S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		S.AttenuationShape = EAttenuationShape::Sphere;
		S.AttenuationShapeExtents = FVector(Metres * 100);
		S.FalloffDistance = 2600;
		S.dBAttenuationAtMax = -40;
	}
	return A.Get();
}

void FVoices::SetLevels(double InMusic, double Sounds, double Voice)
{
	MusicLevel = InMusic;
	SoundLevel = Sounds;
	VoiceLevel = Voice;
}

void FVoices::Scene(const FString& Name)
{
	if (Playing == Name || !World.IsValid()) return;
	Playing = Name;
	const auto Change = [this](FLoop& L, const FString& File, double Db) {
		if (L.Now.IsValid()) Leaving.Add({L.Now, L.Level});
		L = FLoop();
		L.Base = Loud(Db);
		if (USoundBase* S = Load(File))
		{
			if (USoundWave* W = Cast<USoundWave>(S)) W->bLooping = true;
			L.Now.Reset(UGameplayStatics::SpawnSound2D(World.Get(), S, 0.001f, 1.0f, 0.0f, nullptr, true, false));
			// The game may be paused behind a menu; the music goes on.
			if (L.Now.IsValid()) L.Now->bIsUISound = true;
		}
	};
	Change(Music, TEXT("music_") + Name, -9);
	Change(Room, TEXT("room_") + Name, -14);
}

void FVoices::Tick(double Dt)
{
	const double K = 1 - FMath::Exp(-Dt * 1.6);
	const auto Follow = [K](FLoop& L, double Want) {
		if (!L.Now.IsValid()) return;
		L.Level = FMath::Lerp(L.Level, Want * L.Base, K);
		L.Now->SetVolumeMultiplier(FMath::Max(0.0001, L.Level));
		// Whatever may have stopped it, it goes on.
		if (!L.Now->IsPlaying() && Want > 0) L.Now->Play();
	};
	Follow(Music, MusicLevel);
	Follow(Room, SoundLevel);
	for (int32 I = Leaving.Num() - 1; I >= 0; --I)
	{
		TPair<TStrongObjectPtr<UAudioComponent>, double>& L = Leaving[I];
		L.Value *= 1 - K;
		if (L.Key.IsValid() && L.Value > 0.002) { L.Key->SetVolumeMultiplier(L.Value); continue; }
		if (L.Key.IsValid()) L.Key->Stop();
		Leaving.RemoveAt(I);
	}
}

void FVoices::Play(const FString& Name, const FVector& At, double Db, double Pitch)
{
	if (USoundBase* S = World.IsValid() && SoundLevel > 0 ? Load(Name) : nullptr)
	{
		UGameplayStatics::PlaySoundAtLocation(World.Get(), S, ToUnreal(At), FRotator::ZeroRotator, Loud(Db) * SoundLevel, Pitch * FMath::FRandRange(0.96, 1.04), 0.0f, Fade(2.2));
	}
}

void FVoices::Play(const FString& Name, double Db, double Pitch)
{
	if (USoundBase* S = World.IsValid() && SoundLevel > 0 ? Load(Name) : nullptr)
	{
		UGameplayStatics::PlaySound2D(World.Get(), S, Loud(Db) * SoundLevel, Pitch * FMath::FRandRange(0.96, 1.04));
	}
}

TWeakObjectPtr<UAudioComponent> FVoices::Hold(const FString& Name, const FVector& At, double Db)
{
	USoundBase* S = World.IsValid() && SoundLevel > 0 ? Load(Name) : nullptr;
	return S ? UGameplayStatics::SpawnSoundAtLocation(World.Get(), S, ToUnreal(At), FRotator::ZeroRotator, Loud(Db) * SoundLevel, 1.0f, 0.0f, Fade(2.2)) : nullptr;
}

double FVoices::Say(const FString& Clip, const FVector* At)
{
	USoundBase* S = World.IsValid() ? Load(Clip) : nullptr;
	if (!S) return 1;
	if (VoiceLevel > 0)
	{
		if (At) UGameplayStatics::PlaySoundAtLocation(World.Get(), S, ToUnreal(*At), FRotator::ZeroRotator, VoiceLevel, 1.0f, 0.0f, Fade(3.5));
		else UGameplayStatics::PlaySound2D(World.Get(), S, VoiceLevel);
	}
	return S->GetDuration();
}

TArray<FString> FVoices::Line(const FString& Kind, const FString& What, int32 Which)
{
	static const TSharedPtr<FJsonObject> All = FStage::ReadJson(TEXT("lines.json"));
	TArray<FString> Out = {FString(), FString()};
	const TSharedPtr<FJsonObject>* K = nullptr;
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (All && All->TryGetObjectField(Kind, K) && (*K)->TryGetArrayField(FStringView(What), A) && A->IsValidIndex(Which))
	{
		const TArray<TSharedPtr<FJsonValue>>& L = (*A)[Which]->AsArray();
		for (int32 I = 0; I < FMath::Min(2, L.Num()); ++I) Out[I] = L[I]->AsString();
	}
	return Out;
}

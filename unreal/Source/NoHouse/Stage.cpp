#include "Stage.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NoHouse.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/Package.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UObjectGlobals.h"

namespace
{
	using FList = TArray<TSharedPtr<FJsonValue>>;

	FVector Three(const FList& A) { return A.Num() == 3 ? FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()) : FVector::ZeroVector; }

	FLinearColor Colour(const FList& A)
	{
		const FVector V = Three(A);
		return FLinearColor(V.X, V.Y, V.Z);
	}

	/** A component of a class of its own on the scene's actor. */
	template <class T>
	T* Hang(AActor* A)
	{
		T* C = NewObject<T>(A);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(A->GetRootComponent());
		return C;
	}

	TMap<FString, FString> AssetsOf(const FJsonObject& Scene)
	{
		TMap<FString, FString> All;
		const TSharedPtr<FJsonObject>* Assets = nullptr;
		if (Scene.TryGetObjectField(TEXT("assets"), Assets))
		{
			for (const auto& Pair : (*Assets)->Values) All.Add(FString(Pair.Key), Pair.Value->AsString());
		}
		return All;
	}

	struct FShelf
	{
		TArray<TStrongObjectPtr<UObject>> Kept;
		int32 Left = 0;
	};

	TMap<FString, TSharedPtr<FShelf>>& Shelves()
	{
		static TMap<FString, TSharedPtr<FShelf>>& All = *new TMap<FString, TSharedPtr<FShelf>>;
		return All;
	}

	double Rough(double X) { return FMath::Sin(X) * 0.6 + FMath::Sin(X * 2.31 + 1.7) * 0.3 + FMath::Sin(X * 4.97 + 0.4) * 0.1; }
}

const TArray<FString>& FStage::Names()
{
	static const TArray<FString> All = {TEXT("bar"), TEXT("lake"), TEXT("ship"), TEXT("sub")};
	return All;
}

TSharedPtr<FJsonObject> FStage::ReadJson(const FString& File)
{
	FString Text;
	TSharedPtr<FJsonObject> Out;
	if (FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir() / TEXT("Data") / File)))
	{
		const TSharedRef<TJsonReader<TCHAR>> Reader = TJsonReaderFactory<TCHAR>::Create(Text);
		FJsonSerializer::Deserialize(Reader, Out);
	}
	return Out;
}

void FStage::ReadAssets(TMap<FString, FString>& All)
{
	TArray<FString> Files;
	IFileManager::Get().FindFiles(Files, *(FPaths::ProjectContentDir() / TEXT("Data/*.json")), true, false);
	for (const FString& File : Files)
	{
		if (!File.StartsWith(TEXT("people")) && !File.StartsWith(TEXT("parts")) && !File.StartsWith(TEXT("props"))) continue;
		if (const TSharedPtr<FJsonObject> D = ReadJson(File)) All.Append(AssetsOf(*D));
	}
}

AActor* FStage::Stand(UWorld* World, const FTransform& At)
{
	AActor* A = World->SpawnActor<AActor>();
	USceneComponent* Middle = NewObject<USceneComponent>(A);
	Middle->SetMobility(EComponentMobility::Movable);
	A->SetRootComponent(Middle);
	Middle->RegisterComponent();
	A->SetActorTransform(At);
	return A;
}

void FStage::Fetch(const FString& Which)
{
	TSharedPtr<FShelf>& Mine = Shelves().FindOrAdd(Which);
	if (Mine) return;
	Mine = MakeShared<FShelf>();
	const TSharedPtr<FShelf> Shelf = Mine;
	const TSharedPtr<FJsonObject> Scene = ReadJson(Which + TEXT(".json"));
	if (!Scene) return;
	TSet<FString> Packages;
	for (const TPair<FString, FString>& P : AssetsOf(*Scene)) Packages.Add(FPackageName::ObjectPathToPackageName(P.Value));
	Shelf->Left = Packages.Num();
	for (const FString& P : Packages)
	{
		LoadPackageAsync(P, FLoadPackageAsyncDelegate::CreateLambda([Shelf](const FName&, UPackage* Package, EAsyncLoadingResult::Type) {
			--Shelf->Left;
			if (UObject* A = Package ? Package->FindAssetInPackage() : nullptr) Shelf->Kept.Emplace(A);
		}));
	}
}

bool FStage::Ready(const FString& Which)
{
	const TSharedPtr<FShelf>* Shelf = Shelves().Find(Which);
	return !Shelf || (*Shelf)->Left <= 0;
}

void FStage::Clear()
{
	for (const TWeakObjectPtr<AActor>& A : Actors) if (A.IsValid()) A->Destroy();
	Actors.Reset();
	Lamps.Reset();
	Shoals.Reset();
	Bulbs.Reset();
	Drops.Reset();
	Views.Reset();
	Missing.Reset();
	Meshes = 0;
	Falling = nullptr;
}

bool FStage::Build(UWorld* World, const FString& Which)
{
	const TSharedPtr<FJsonObject> Scene = ReadJson(Which + TEXT(".json"));
	if (!Scene.IsValid()) return false;
	Clear();
	Name = Which;
	AActor* A = Stand(World);
	Root = A;
	Actors.Add(A);

	// What stands in many places is not put up once more where it was modelled.
	const TMap<FString, FString> Assets = AssetsOf(*Scene);
	TSet<FString> Loose;
	const FList* Scatter = nullptr;
	const FList* Swims = nullptr;
	Scene->TryGetArrayField(TEXT("scatter"), Scatter);
	Scene->TryGetArrayField(TEXT("swim"), Swims);
	if (Scatter) for (const auto& V : *Scatter) Loose.Add(V->AsObject()->GetStringField(TEXT("object")));
	if (Swims) for (const auto& V : *Swims) Loose.Add(V->AsObject()->GetStringField(TEXT("object")));

	for (const TPair<FString, FString>& Pair : Assets)
	{
		if (Loose.Contains(Pair.Key)) continue;
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Pair.Value);
		if (!Mesh) { Missing.Add(Pair.Value); continue; }
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(A->GetRootComponent());
		// The sky must not stand in its own light, nor in Lumen's way.
		const bool bSky = Pair.Key.StartsWith(TEXT("space")) || Pair.Key.StartsWith(TEXT("deep"));
		if (bSky)
		{
			C->SetCastShadow(false);
			C->bAffectDistanceFieldLighting = false;
		}
		if (Pair.Key.StartsWith(TEXT("flames"))) C->SetCastShadow(false);
		C->RegisterComponent();
		++Meshes;
		for (int32 I = 0; I < C->GetNumMaterials(); ++I)
		{
			const UMaterialInterface* M = C->GetMaterial(I);
			if (M && (M->GetName() == TEXT("MI_bulb") || M->GetName() == TEXT("MI_neon"))) Bulbs.Add(C->CreateDynamicMaterialInstance(I));
		}
	}
	if (Scatter)
	{
		for (const TSharedPtr<FJsonValue>& V : *Scatter)
		{
			const TSharedPtr<FJsonObject> D = V->AsObject();
			const FString* Path = Assets.Find(D->GetStringField(TEXT("object")));
			UStaticMesh* Mesh = Path ? LoadObject<UStaticMesh>(nullptr, **Path) : nullptr;
			if (!Mesh) { Missing.Add(D->GetStringField(TEXT("object"))); continue; }
			UInstancedStaticMeshComponent* C = Hang<UInstancedStaticMeshComponent>(A);
			C->SetStaticMesh(Mesh);
			C->SetNumCustomDataFloats(1);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->RegisterComponent();
			TArray<FTransform> Where;
			for (const TSharedPtr<FJsonValue>& P : D->GetArrayField(TEXT("places")))
			{
				const FList& N = P->AsArray();
				Where.Add(FPlace{FAxes::Turn(0, N[3]->AsNumber(), 0).Scaled(N[4]->AsNumber()), FVector(N[0]->AsNumber(), N[1]->AsNumber(), N[2]->AsNumber())}.Unreal());
			}
			C->AddInstances(Where, false);
			for (int32 I = 0; I < Where.Num(); ++I) C->SetCustomDataValue(I, 0, FMath::Frac(I * 0.618f), I == Where.Num() - 1);
			++Meshes;
		}
	}

	Shine(*Scene);
	Air(World, *Scene);
	Life(*Scene, Assets);

	Exposure = Scene->GetNumberField(TEXT("exposure"));
	for (const TSharedPtr<FJsonValue>& V : Scene->GetArrayField(TEXT("views")))
	{
		const TSharedPtr<FJsonObject> D = V->AsObject();
		FStageView W;
		W.Eye = ToUnreal(Three(D->GetArrayField(TEXT("eye"))));
		W.Look = (ToUnreal(Three(D->GetArrayField(TEXT("target")))) - W.Eye).Rotation();
		W.Fov = D->GetNumberField(TEXT("fov"));
		Views.Add(W);
	}
	UE_LOG(LogNoHouse, Display, TEXT("Scene %s: %d meshes, %d missing, %d lamps"), *Which, Meshes, Missing.Num(), Lamps.Num());
	return true;
}

void FStage::Shine(const FJsonObject& Scene)
{
	AActor* A = Root.Get();
	for (const TSharedPtr<FJsonValue>& V : Scene.GetArrayField(TEXT("lamps")))
	{
		const TSharedPtr<FJsonObject> D = V->AsObject();
		const bool bSpot = D->GetStringField(TEXT("kind")) == TEXT("spot");
		UPointLightComponent* C = bSpot ? Hang<USpotLightComponent>(A) : Hang<UPointLightComponent>(A);
		C->SetRelativeLocation(ToUnreal(Three(D->GetArrayField(TEXT("pos")))));
		if (USpotLightComponent* Spot = Cast<USpotLightComponent>(C))
		{
			const float Angle = D->GetNumberField(TEXT("angle"));
			Spot->SetOuterConeAngle(Angle);
			Spot->SetInnerConeAngle(Angle * 0.45f);
			C->SetRelativeRotation(ToUnreal(Three(D->GetArrayField(TEXT("dir")))).Rotation());
		}
		FLamp L;
		C->SetLightColor(Colour(D->GetArrayField(TEXT("color"))));
		C->SetIntensityUnits(ELightUnits::Candelas);
		// The scene file says how bright white paper gets at one metre.
		L.Power = D->GetNumberField(TEXT("energy")) * PI;
		C->SetIntensity(L.Power);
		C->SetAttenuationRadius(D->GetNumberField(TEXT("reach")) * 100.0f);
		C->SetSourceRadius(D->GetNumberField(TEXT("size")) * 100.0f);
		C->SetCastShadows(D->GetBoolField(TEXT("shadow")));
		C->SetVolumetricScatteringIntensity(D->GetNumberField(TEXT("fog")));
		double Spec = 1;
		if (D->TryGetNumberField(TEXT("spec"), Spec)) C->SetSpecularScale(Spec);
		C->RegisterComponent();
		L.Light = C;
		L.Name = D->GetStringField(TEXT("name"));
		L.Phase = Lamps.Num() * 1.37;
		Lamps.Add(L);
	}
}

void FStage::Air(UWorld* World, const FJsonObject& Scene)
{
	AActor* A = Root.Get();
	double Density = 0.02;
	FLinearColor Glow = FLinearColor::Black;
	const TSharedPtr<FJsonObject>* F = nullptr;
	if (Scene.TryGetObjectField(TEXT("fog"), F))
	{
		Density = (*F)->GetNumberField(TEXT("density"));
		Glow = Colour((*F)->GetArrayField(TEXT("glow")));
	}
	AExponentialHeightFog* Mist = World->SpawnActor<AExponentialHeightFog>();
	Actors.Add(Mist);
	UExponentialHeightFogComponent* Fog = Mist->GetComponent();
	Fog->SetMobility(EComponentMobility::Movable);
	Fog->SetFogDensity(Density);
	Fog->SetFogHeightFalloff(0.001f);
	Fog->SetFogInscatteringColor(Glow);
	Fog->SetVolumetricFog(true);
	Fog->SetVolumetricFogScatteringDistribution(0.35f);
	Fog->SetVolumetricFogExtinctionScale(1.0f);
	Fog->SetVolumetricFogDistance(Name == TEXT("sub") ? 3500.0f : 1200.0f);

	const TSharedPtr<FJsonObject>* S = nullptr;
	if (!Scene.TryGetObjectField(TEXT("sky"), S)) return;
	bool bAtmosphere = true, bClouds = false;
	(*S)->TryGetBoolField(TEXT("atmosphere"), bAtmosphere);
	(*S)->TryGetBoolField(TEXT("clouds"), bClouds);
	if (bAtmosphere)
	{
		USkyAtmosphereComponent* Sky = Hang<USkyAtmosphereComponent>(A);
		Sky->RegisterComponent();
	}
	UDirectionalLightComponent* Sun = Hang<UDirectionalLightComponent>(A);
	Sun->SetRelativeRotation((-ToUnreal(Three((*S)->GetArrayField(TEXT("sun"))))).Rotation());
	Sun->SetIntensity((*S)->GetNumberField(TEXT("lux")) * PI);
	// Under a real sky the air itself makes the evening sun red.
	Sun->SetLightColor(bAtmosphere ? FLinearColor(1.0f, 0.93f, 0.84f) : Colour((*S)->GetArrayField(TEXT("color"))));
	Sun->SetAtmosphereSunLight(bAtmosphere);
	Sun->SetVolumetricScatteringIntensity(1.0f);
	Sun->RegisterComponent();
	if (!bAtmosphere) return;
	if (bClouds)
	{
		UVolumetricCloudComponent* Clouds = Hang<UVolumetricCloudComponent>(A);
		if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst"))) Clouds->SetMaterial(M);
		Clouds->RegisterComponent();
	}
	USkyLightComponent* Day = Hang<USkyLightComponent>(A);
	Day->SetRealTimeCapture(true);
	double Fill = 1;
	(*S)->TryGetNumberField(TEXT("fill"), Fill);
	Day->SetIntensity(Fill);
	Day->RegisterComponent();
}

void FStage::Life(const FJsonObject& Scene, const TMap<FString, FString>& Assets)
{
	AActor* A = Root.Get();
	FRandomStream Dice(7);
	const FList* Swims = nullptr;
	if (Scene.TryGetArrayField(TEXT("swim"), Swims))
	{
		for (const TSharedPtr<FJsonValue>& V : *Swims)
		{
			const TSharedPtr<FJsonObject> D = V->AsObject();
			const FString* Path = Assets.Find(D->GetStringField(TEXT("object")));
			UStaticMesh* Mesh = Path ? LoadObject<UStaticMesh>(nullptr, **Path) : nullptr;
			if (!Mesh) { Missing.Add(D->GetStringField(TEXT("object"))); continue; }
			FShoal H;
			H.Way = D->GetStringField(TEXT("way"));
			H.Speed = D->GetNumberField(TEXT("speed"));
			H.Centre = Three(D->GetArrayField(TEXT("centre")));
			H.Size = Three(D->GetArrayField(TEXT("size")));
			const FList& Scale = D->GetArrayField(TEXT("scale"));
			const int32 N = D->GetIntegerField(TEXT("count"));
			UInstancedStaticMeshComponent* C = Hang<UInstancedStaticMeshComponent>(A);
			C->SetStaticMesh(Mesh);
			C->SetNumCustomDataFloats(2);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->RegisterComponent();
			H.Now.Init(FTransform::Identity, N);
			C->AddInstances(H.Now, false);
			for (int32 I = 0; I < N; ++I)
			{
				H.All.Add({Dice.FRand(), Dice.FRandRange(-1, 1), Dice.FRandRange(-1, 1), Dice.FRandRange(-1, 1), Dice.FRandRange(Scale[0]->AsNumber(), Scale[1]->AsNumber()), Dice.FRandRange(0.8f, 1.25f)});
				C->SetCustomDataValue(I, 0, Dice.FRand(), false);
				C->SetCustomDataValue(I, 1, FMath::Clamp(H.Speed * 0.6 + Dice.FRandRange(-0.15f, 0.15f), 0.0, 1.0), I == N - 1);
			}
			H.Shape = C;
			Shoals.Add(MoveTemp(H));
		}
	}
	FString Kind;
	if (!Scene.TryGetStringField(TEXT("weather"), Kind)) return;
	bRises = Kind == TEXT("bubbles");
	UInstancedStaticMeshComponent* C = Hang<UInstancedStaticMeshComponent>(A);
	C->SetStaticMesh(Parts::Mesh(TEXT("spark")));
	C->SetMaterial(0, Parts::Material(bRises ? TEXT("d_clear") : TEXT("l_snow")));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(false);
	C->RegisterComponent();
	const int32 N = bRises ? 160 : 900;
	for (int32 I = 0; I < N; ++I)
	{
		// Bubbles come from a few vents; snow falls anywhere in front of the lodge.
		const int32 Vent = I % 4;
		const FVector At = bRises ? FVector(FMath::Lerp(-5.5, 5.5, Vent / 3.0), Dice.FRandRange(-2.6f, 6), -6.2 - 1.7 * (Vent % 2)) : FVector(Dice.FRandRange(-16, 16), Dice.FRandRange(-1, 9), Dice.FRandRange(-22, -4.9f));
		Drops.Add({At, Dice.FRandRange(0.7f, 1.3f), Dice.FRand() * 20});
	}
	TArray<FTransform> None;
	None.Init(FTransform::Identity, N);
	C->AddInstances(None, false);
	Falling = C;
}

void FStage::Swim()
{
	for (FShoal& H : Shoals)
	{
		UInstancedStaticMeshComponent* C = H.Shape.Get();
		if (!C) continue;
		const FVector Half = H.Size * 0.5;
		const auto Where = [&](const FSwimmer& F, double T) -> FVector {
			if (H.Way == TEXT("school"))
			{
				// All follow one winding line, each a little beside and behind it.
				const double S = T * H.Speed * 0.16 / FMath::Max(1.0, Half.X * 0.3) - F.Phase * 0.55;
				const FVector Line(FMath::Sin(S * 2.0) * Half.X * 0.85, FMath::Sin(S * 1.3 + 0.7) * Half.Y * 0.5, FMath::Cos(S * 1.0 + 0.4) * Half.Z * 0.6);
				return H.Centre + Line + FVector(F.Lane * 0.9 + Rough(T * 0.4 * F.Rush + F.Phase * 40) * 0.25, F.High * 0.55 + Rough(T * 0.5 + F.Lane * 30) * 0.12, F.Deep * 0.8 + Rough(T * 0.37 + F.High * 30) * 0.2);
			}
			if (H.Way == TEXT("patrol"))
			{
				const double S = T * H.Speed / FMath::Max(1.0, Half.X * 1.6) + F.Phase * 6.2832;
				return H.Centre + FVector(FMath::Sin(S) * Half.X, F.High * Half.Y + Rough(T * 0.2 + F.Phase * 9) * Half.Y * 0.4, FMath::Cos(S) * Half.Z);
			}
			if (H.Way == TEXT("drift"))
			{
				const double Y = FMath::Frac(F.Phase + T * H.Speed * 0.05 * F.Rush);
				return H.Centre + FVector(F.Lane * Half.X + Rough(T * 0.09 + F.Phase * 50) * 0.8, (Y * 2 - 1) * Half.Y * 1.6, F.Deep * Half.Z);
			}
			// Around the reef: small rounds near home, now this way, now that.
			const double S = T * H.Speed * 0.45 * F.Rush + F.Phase * 60;
			return H.Centre + FVector(F.Lane * Half.X + Rough(S * 0.7) * 1.1, F.High * Half.Y + Rough(S * 0.55 + 9) * 0.3, F.Deep * Half.Z + Rough(S * 0.6 + 4) * 0.9);
		};
		for (int32 I = 0; I < H.All.Num(); ++I)
		{
			const FSwimmer& F = H.All[I];
			const FVector P = Where(F, Time);
			FPlace At;
			At.O = P;
			if (H.Way != TEXT("drift"))
			{
				const FVector Z = (Where(F, Time + 0.12) - P).GetSafeNormal(1e-9, FVector(1, 0, 0));
				const FVector X = FVector::CrossProduct(FVector(0, 1, 0), Z).GetSafeNormal(1e-9, FVector(1, 0, 0));
				At.B = {X, FVector::CrossProduct(Z, X), Z};
			}
			At.B = At.B.Scaled(F.Size);
			H.Now[I] = At.Unreal();
		}
		C->BatchUpdateInstancesTransforms(0, H.Now, true, true, false);
	}
}

void FStage::Weather(double Dt)
{
	UInstancedStaticMeshComponent* C = Falling.Get();
	if (!C) return;
	TArray<FTransform> Now;
	Now.Reserve(Drops.Num());
	for (FDrop& D : Drops)
	{
		FVector P = D.At;
		double Size;
		if (bRises)
		{
			D.At.Y += Dt * (0.55 + 0.35 * D.Fall);
			if (D.At.Y > 6) D.At.Y = -2.6;
			const double Up = D.At.Y + 2.6;
			P.X += FMath::Sin(Time * 4 + D.Phase) * 0.03 + FMath::Sin(D.Phase * 7) * 0.03 * Up;
			P.Z += FMath::Cos(Time * 3.4 + D.Phase * 3) * 0.03;
			Size = (2.0 + 9.0 * FMath::Frac(D.Phase * 3.7)) * (1 + Up * 0.10);
		}
		else
		{
			D.At.Y -= Dt * 0.55 * D.Fall;
			D.At.X += Dt * 0.18;
			if (D.At.Y < -1) D.At.Y = 9;
			if (D.At.X > 16) D.At.X = -16;
			P.X += FMath::Sin(Time * 0.8 * D.Fall + D.Phase) * 0.22;
			P.Z += FMath::Cos(Time * 0.7 * D.Fall + D.Phase * 2) * 0.18;
			Size = 3.0 + 3.0 * FMath::Frac(D.Phase * 3.7);
		}
		Now.Add(FPlace{FAxes().Scaled(Size), P}.Unreal());
	}
	C->BatchUpdateInstancesTransforms(0, Now, true, true, true);
}

void FStage::Tick(double Dt, const FVector& Eye)
{
	Time += Dt;
	Bump = FMath::Max(0.0, Bump - Dt * 0.35);
	Unsteady = FMath::Max(0.0, Unsteady - Dt * 0.9);
	const double Dim = 1.0 - Unsteady * (0.35 + 0.45 * (FMath::Sin(Time * 71) * FMath::Sin(Time * 43) > 0 ? 1.0 : 0.0));
	const double Buzz = FMath::Fmod(Time, 13.0) > 12.6 && FMath::Sin(Time * 90) > 0 ? 0.25 : 1.0;
	for (const FLamp& L : Lamps)
	{
		UPointLightComponent* C = L.Light.Get();
		if (!C) continue;
		const double Quiet = 1 - 0.62 * Drama;
		if (L.Name == TEXT("lamp")) C->SetIntensity(L.Power * Dim * (1 + 0.12 * Drama));
		else if (L.Name == TEXT("neon")) C->SetIntensity(L.Power * Buzz * Quiet);
		else if (L.Name == TEXT("fire")) C->SetIntensity(L.Power * (1.0 + 0.22 * Rough(Time * 9.0) + 0.10 * Rough(Time * 23.0)) * Quiet);
		else if (L.Name == TEXT("search")) C->SetRelativeRotation((ToUnreal(FVector(FMath::Sin(Time * 0.13 + L.Phase) * 2.2, -4.4 + 0.8 * FMath::Sin(Time * 0.21 + L.Phase), -7.5))).Rotation());
		else if (Drama != Dramatic) C->SetIntensity(L.Power * Quiet);
	}
	Dramatic = Drama;
	for (const TWeakObjectPtr<UMaterialInstanceDynamic>& M : Bulbs)
	{
		if (!M.IsValid()) continue;
		const bool bNeon = M->Parent && M->Parent->GetName() == TEXT("MI_neon");
		M->SetVectorParameterValue(TEXT("Glow"), bNeon ? FLinearColor(14, 1.1f, 0.9f) * Buzz : FLinearColor(0.62f, 0.42f, 0.21f) * Dim);
	}
	Swim();
	Weather(Dt);
}

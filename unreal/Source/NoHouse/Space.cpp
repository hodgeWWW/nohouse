#include "Space.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NoHouse.h"
#include "Stage.h"
#include "UObject/StrongObjectPtr.h"

FAxes FAxes::Straight() const { return {X.GetSafeNormal(), Y.GetSafeNormal(), Z.GetSafeNormal()}; }

FVector FAxes::Back(const FVector& V) const
{
	const FVector A = FVector::CrossProduct(Y, Z), B = FVector::CrossProduct(Z, X), C = FVector::CrossProduct(X, Y);
	const double D = FVector::DotProduct(X, A);
	return FMath::Abs(D) < 1e-18 ? FVector::ZeroVector : FVector(FVector::DotProduct(A, V), FVector::DotProduct(B, V), FVector::DotProduct(C, V)) / D;
}

FQuat FAxes::Quat() const
{
	const FAxes R = Straight();
	const double T = R.X.X + R.Y.Y + R.Z.Z;
	FQuat Q;
	if (T > 0)
	{
		const double S = FMath::Sqrt(T + 1) * 2;
		Q = FQuat((R.Y.Z - R.Z.Y) / S, (R.Z.X - R.X.Z) / S, (R.X.Y - R.Y.X) / S, S / 4);
	}
	else if (R.X.X > R.Y.Y && R.X.X > R.Z.Z)
	{
		const double S = FMath::Sqrt(1 + R.X.X - R.Y.Y - R.Z.Z) * 2;
		Q = FQuat(S / 4, (R.Y.X + R.X.Y) / S, (R.Z.X + R.X.Z) / S, (R.Y.Z - R.Z.Y) / S);
	}
	else if (R.Y.Y > R.Z.Z)
	{
		const double S = FMath::Sqrt(1 + R.Y.Y - R.X.X - R.Z.Z) * 2;
		Q = FQuat((R.Y.X + R.X.Y) / S, S / 4, (R.Z.Y + R.Y.Z) / S, (R.Z.X - R.X.Z) / S);
	}
	else
	{
		const double S = FMath::Sqrt(1 + R.Z.Z - R.X.X - R.Y.Y) * 2;
		Q = FQuat((R.Z.X + R.X.Z) / S, (R.Z.Y + R.Y.Z) / S, S / 4, (R.X.Y - R.Y.X) / S);
	}
	Q.Normalize();
	return Q;
}

FAxes FAxes::From(const FQuat& Q) { return {Q.RotateVector(FVector(1, 0, 0)), Q.RotateVector(FVector(0, 1, 0)), Q.RotateVector(FVector(0, 0, 1))}; }

FAxes FAxes::Turn(double X, double Y, double Z)
{
	return From(FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(Y)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(X)) * FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(Z)));
}

FPlace FPlace::Towards(const FPlace& P, double K) const
{
	const FVector S0(B.X.Size(), B.Y.Size(), B.Z.Size()), S1(P.B.X.Size(), P.B.Y.Size(), P.B.Z.Size());
	return {FAxes::From(FQuat::Slerp(B.Quat(), P.B.Quat(), K)).Scaled(FMath::Lerp(S0, S1, K)), FMath::Lerp(O, P.O, K)};
}

FVector ToUnreal(const FVector& M) { return FVector(M.X, M.Z, M.Y) * 100.0; }
FVector FromUnreal(const FVector& C) { return FVector(C.X, C.Z, C.Y) * 0.01; }

FTransform FPlace::Unreal() const
{
	const auto Swap = [](const FVector& V) { return FVector(V.X, V.Z, V.Y); };
	return FTransform(FMatrix(Swap(B.X), Swap(B.Z), Swap(B.Y), ToUnreal(O)));
}

// ---------------------------------------------------------------- nodes

FNode::~FNode()
{
	if (Shape.IsValid()) Shape->DestroyComponent();
}

TSharedRef<FNode> FNode::Add()
{
	TSharedRef<FNode> N = MakeShared<FNode>();
	N->Up = this;
	Kids.Add(N);
	return N;
}

void FNode::Remove(const TSharedPtr<FNode>& Kid)
{
	if (Kid) Kid->Up = nullptr;
	Kids.Remove(Kid);
}

FPlace FNode::Global() const { return Up ? Up->Global() * At : At; }

void FNode::SetGlobal(const FPlace& P)
{
	if (!Up) { At = P; return; }
	const FPlace G = Up->Global();
	At = {{G.B.Back(P.B.X), G.B.Back(P.B.Y), G.B.Back(P.B.Z)}, G.Back(P.O)};
}

void FNode::Update(const FPlace& Above, bool bAbove)
{
	const bool bNow = bAbove && bShow;
	const FPlace G = Above * At;
	if (USceneComponent* S = Shape.Get())
	{
		if (bNow != bWas || !bEver) S->SetVisibility(bNow);
		if (bNow)
		{
			const FTransform T = G.Unreal();
			if (!bEver || !T.Equals(Was, 1e-5)) S->SetWorldTransform(T);
			Was = T;
		}
		bEver = true;
	}
	// Nothing below needs to be moved while it cannot be seen.
	if (bNow || bWas) for (const TSharedPtr<FNode>& K : Kids) K->Update(G, bNow);
	bWas = bNow;
}

// ---------------------------------------------------------------- parts

namespace
{
	TWeakObjectPtr<AActor> GHolder;
	TMap<FString, TStrongObjectPtr<UObject>>& Kept()
	{
		static TMap<FString, TStrongObjectPtr<UObject>>& Map = *new TMap<FString, TStrongObjectPtr<UObject>>;   // never taken down: at exit the engine goes first
		return Map;
	}

	template <class T>
	T* Load(const FString& Path)
	{
		if (const TStrongObjectPtr<UObject>* Found = Kept().Find(Path)) return Cast<T>(Found->Get());
		T* A = LoadObject<T>(nullptr, *Path);
		if (!A) UE_LOG(LogNoHouse, Warning, TEXT("Not there: %s"), *Path);
		Kept().Add(Path, TStrongObjectPtr<UObject>(A));
		return A;
	}
}

void Parts::Use(AActor* Holder) { GHolder = Holder; }
AActor* Parts::Holder() { return GHolder.Get(); }

UStaticMesh* Parts::Mesh(const FString& Name)
{
	static const TMap<FString, FString> Where = [] {
		// The importer decides on the names of the assets and writes them down.
		TMap<FString, FString> All;
		FStage::ReadAssets(All);
		return All;
	}();
	const FString* Path = Where.Find(Name);
	if (!Path) Path = Where.Find(Name + TEXT("_001"));
	if (!Path)
	{
		UE_LOG(LogNoHouse, Warning, TEXT("No mesh called %s"), *Name);
		return nullptr;
	}
	return Load<UStaticMesh>(*Path);
}

UMaterialInterface* Parts::Material(const FString& Name) { return Load<UMaterialInterface>(FString::Printf(TEXT("/Game/Scenes/Materials/MI_%s.MI_%s"), *Name, *Name)); }

FNodeRef Parts::Add(FNode& To, const FString& Name, bool bShadow)
{
	const FNodeRef N = To.Add();
	AActor* A = GHolder.Get();
	if (!A) return N;
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(Mesh(Name));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCastShadow(bShadow);
	C->SetupAttachment(A->GetRootComponent());
	C->RegisterComponent();
	N->Shape = C;
	return N;
}

UStaticMeshComponent* Parts::Component(const FNodeRef& N) { return N ? Cast<UStaticMeshComponent>(N->Shape.Get()) : nullptr; }

UMaterialInstanceDynamic* Parts::Paint(const FNodeRef& N, int32 Slot)
{
	UStaticMeshComponent* C = Component(N);
	return C && C->GetStaticMesh() ? C->CreateDynamicMaterialInstance(Slot) : nullptr;
}

UInstancedStaticMeshComponent* Parts::Many(const FString& Name, int32 Numbers)
{
	AActor* A = GHolder.Get();
	if (!A) return nullptr;
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(A);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(Mesh(Name));
	C->SetNumCustomDataFloats(Numbers);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetupAttachment(A->GetRootComponent());
	C->RegisterComponent();
	return C;
}

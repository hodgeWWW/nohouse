#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"

class AActor;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Everything at the table is thought out in the axes of the scene files:
 * metres, Y up, +Z towards the player, right-handed. Only when something is
 * shown it is turned into Unreal's.
 */

/** Three axes, which may be stretched. */
struct FAxes
{
	FVector X = FVector(1, 0, 0), Y = FVector(0, 1, 0), Z = FVector(0, 0, 1);

	FVector operator*(const FVector& V) const { return X * V.X + Y * V.Y + Z * V.Z; }
	FAxes operator*(const FAxes& B) const { return {*this * B.X, *this * B.Y, *this * B.Z}; }
	FAxes Scaled(const FVector& S) const { return {X * S.X, Y * S.Y, Z * S.Z}; }
	FAxes Scaled(double S) const { return {X * S, Y * S, Z * S}; }
	FAxes Straight() const;             // same directions, no stretch
	FVector Back(const FVector& V) const;    // the inverse, applied to V
	FQuat Quat() const;

	static FAxes From(const FQuat& Q);
	/** Turned about Z, then X, then Y, in degrees. */
	static FAxes Turn(double X, double Y, double Z);
	static FAxes About(const FVector& Axis, double Radians) { return From(FQuat(Axis, Radians)); }
};

struct FPlace
{
	FAxes B;
	FVector O = FVector::ZeroVector;

	FVector operator*(const FVector& V) const { return O + B * V; }
	FPlace operator*(const FPlace& P) const { return {B * P.B, *this * P.O}; }
	FVector Back(const FVector& V) const { return B.Back(V - O); }
	FPlace Scaled(double S) const { return {B.Scaled(S), O}; }
	/** Part of the way to another place. */
	FPlace Towards(const FPlace& P, double K) const;
	FTransform Unreal() const;
};

FVector ToUnreal(const FVector& Metres);
FVector FromUnreal(const FVector& Centimetres);

/** A thing with other things hanging on it. */
struct FNode : TSharedFromThis<FNode>
{
	FPlace At;
	bool bShow = true;
	TWeakObjectPtr<USceneComponent> Shape;
	TArray<TSharedPtr<FNode>> Kids;
	FNode* Up = nullptr;

	~FNode();
	TSharedRef<FNode> Add();
	void Remove(const TSharedPtr<FNode>& Kid);
	FPlace Global() const;
	void SetGlobal(const FPlace& P);
	void Update(const FPlace& Above, bool bAbove);

private:
	FTransform Was;
	bool bWas = true, bEver = false;
};
using FNodeRef = TSharedPtr<FNode>;

/** The meshes made by tools/scenes, by the names they have there. */
namespace Parts
{
	/** Hangs every component made from now on on this actor. */
	void Use(AActor* Holder);
	AActor* Holder();
	UStaticMesh* Mesh(const FString& Name);
	UMaterialInterface* Material(const FString& Name);
	FNodeRef Add(FNode& To, const FString& Name, bool bShadow = true);
	UStaticMeshComponent* Component(const FNodeRef& N);
	/** One material of its own, to be changed while the game runs. */
	UMaterialInstanceDynamic* Paint(const FNodeRef& N, int32 Slot = 0);
	/** Many of the same, each with NUMBERS numbers for its material. */
	UInstancedStaticMeshComponent* Many(const FString& Name, int32 Numbers);
}

#include "Puppet.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Stage.h"

int32 FPuppet::FurLayers = 26;

namespace
{
	const FVector Neck(0, 1.135, 0.01);
	const double HeadSize = 1.2, UpperLong = 0.27, ForeLong = 0.27;

	const FJsonObject& Info(const FString& Kind)
	{
		static const TSharedPtr<FJsonObject> All = FStage::ReadJson(TEXT("characters.json"));
		static const FJsonObject None;
		const TSharedPtr<FJsonObject>* One = nullptr;
		return All && All->TryGetObjectField(Kind, One) ? **One : None;
	}

	bool Point(const FJsonObject& D, const TCHAR* Key, FVector& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (!D.TryGetArrayField(FStringView(Key), A) || A->Num() != 3) return false;
		Out = FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber());
		return true;
	}

	double Near(double Dt, double Rate) { return 1 - FMath::Exp(-Dt * Rate); }

	FVector Swing(const FVector& A, const FVector& B, double K)
	{
		return FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(A, B), K).RotateVector(A).GetSafeNormal(1e-9, B);
	}

	FAxes Rad(const FVector& R) { return FAxes::Turn(FMath::RadiansToDegrees(R.X), FMath::RadiansToDegrees(R.Y), FMath::RadiansToDegrees(R.Z)); }
}

// ---------------------------------------------------------------- smoke

FSmoke::FSmoke(double InSize, bool bInOnce) : Size(InSize), bOnce(bInOnce)
{
	Puffs.SetNumZeroed(bOnce ? 30 : 72);
	UInstancedStaticMeshComponent* C = Parts::Many(TEXT("puff"), 2);
	if (!C) return;
	C->SetCastShadow(false);
	TArray<FTransform> None;
	None.Init(FTransform(FQuat::Identity, FVector(0, 0, -10000), FVector(0.001)), Puffs.Num());
	C->AddInstances(None, false);
	Shape = C;
}

FSmoke::~FSmoke()
{
	if (Shape.IsValid()) Shape->DestroyComponent();
}

void FSmoke::Tick(double Dt, const FVector& From, const FVector& Eye)
{
	UInstancedStaticMeshComponent* C = Shape.Get();
	if (!C) return;
	Dt *= Pace;
	Age += Dt;
	Next -= Dt;
	const double Life = bOnce ? 2.6 : 5.0;
	const bool bMore = bOn && (bOnce ? Age < 0.35 : true);
	if (bMore && Next <= 0)
	{
		for (FPuff& P : Puffs)
		{
			if (P.bUsed) continue;
			// A cigarette gives off one thread: every puff goes the way of the one before it. A breath is a cloud.
			const FVector Off = bOnce ? FVector(FMath::FRandRange(-0.008, 0.008), FMath::FRandRange(0.09, 0.13), FMath::FRandRange(-0.008, 0.008))
				: FVector(FMath::Sin(Age * 1.1) * 0.007, 0.11, FMath::Cos(Age * 0.83) * 0.007);
			P = {From, bOnce ? Way * FMath::FRandRange(0.2, 0.5) + Off * 0.4 + FMath::VRand() * 0.03 : Off, 0, Life, FMath::FRand(), true};
			break;
		}
		Next = bOnce ? 0.011 : Life / Puffs.Num();
	}
	TArray<FTransform> Where;
	Where.Reserve(Puffs.Num());
	for (int32 I = 0; I < Puffs.Num(); ++I)
	{
		FPuff& P = Puffs[I];
		double Alpha = 0, Wide = 0.001;
		if (P.bUsed)
		{
			P.Age += Dt;
			const double K = P.Age / P.Life;
			P.Speed = P.Speed * FMath::Exp(-Dt * (bOnce ? 1.4 : 0.1)) + FVector(0.012, 0.018, 0.004) * Dt;
			// Neighbours feel the same draught, or the thread would fall apart into beads.
			const double High = bOnce ? P.Seed * 20 : (P.At.Y - From.Y) * 16;
			P.Speed += FVector(FMath::Sin(P.Age * 1.7 + High - Age * 0.9), 0, FMath::Cos(P.Age * 1.3 + High * 0.8 - Age * 0.7)) * 0.05 * Dt;
			P.At += P.Speed * Dt;
			if (K >= 1) P.bUsed = false;
			else
			{
				Alpha = K < 0.08 ? K / 0.08 : K < 0.5 ? FMath::Lerp(1.0, 0.4, (K - 0.08) / 0.42) : FMath::Lerp(0.4, 0.0, (K - 0.5) / 0.5);
				Alpha *= bOnce ? 0.30 : 0.17;
				Wide = 0.17 * Size * (K < 0.4 ? FMath::Lerp(bOnce ? 0.17 : 0.13, 0.75, K / 0.4) : FMath::Lerp(0.75, 1.7, (K - 0.4) / 0.6));
			}
		}
		// The card faces the eye and slowly turns.
		const FVector Z = (Eye - P.At).GetSafeNormal(1e-9, FVector(0, 0, 1));
		const FVector X = FVector::CrossProduct(FVector(0, 1, 0), Z).GetSafeNormal(1e-9, FVector(1, 0, 0));
		const FAxes B = FAxes{X, FVector::CrossProduct(Z, X), Z} * FAxes::About(FVector(0, 0, 1), P.Seed * 6.28 + P.Age * (P.Seed - 0.5) * 0.7);
		Where.Add(FPlace{B.Scaled(Wide), P.bUsed ? P.At : FVector(0, -100, 0)}.Unreal());
		C->SetCustomDataValue(I, 0, Alpha, false);
		C->SetCustomDataValue(I, 1, P.Seed, I == Puffs.Num() - 1);
	}
	C->BatchUpdateInstancesTransforms(0, Where, true, true, true);
}

// ---------------------------------------------------------------- the character

const TArray<FString>& FPuppet::Kinds()
{
	static const TArray<FString> All = {TEXT("cat"), TEXT("croc"), TEXT("hare"), TEXT("crow"), TEXT("bear"), TEXT("toad")};
	return All;
}

FNodeRef FPuppet::Part(FNode& To, const FString& Name)
{
	const FString Mesh = Kind + TEXT("_") + Name;
	const FNodeRef N = Parts::Add(To, Mesh);
	// Its coat, if it has one: the same thin mesh, drawn once per layer.
	TArray<FString> Furry;
	Info(Kind).TryGetStringArrayField(TEXT("furry"), Furry);
	const bool bFur = Furry.Contains(Name);
	if (bFur && FurLayers > 0)
	{
		if (UInstancedStaticMeshComponent* C = Parts::Many(Mesh + TEXT("_fur"), 1))
		{
			TArray<FTransform> Same;
			Same.Init(FTransform::Identity, FurLayers);
			C->AddInstances(Same, false);
			for (int32 I = 0; I < FurLayers; ++I) C->SetCustomDataValue(I, 0, (I + 1.0f) / FurLayers, I == FurLayers - 1);
			C->SetCastShadow(false);
			C->SetVisibleInRayTracing(false);
			C->bAffectDynamicIndirectLighting = false;
			C->MarkRenderStateDirty();
			N->Add()->Shape = C;
		}
	}
	return N;
}

FPuppet::FPuppet(FNode& To, const FString& InKind, bool bOnlyArms) : Kind(InKind)
{
	Time = FMath::FRand() * 50;
	Blink = FMath::FRandRange(1.0, 5.0);
	Wrist[0] = Wrist[1] = FAxes::Turn(90, 180, 0).Quat();
	const FJsonObject& D = Info(Kind);
	Root = To.Add();
	Body = Root->Add();
	Part(*Body, TEXT("body"))->bShow = !bOnlyArms;
	Head = Body->Add();
	Head->At = {FAxes().Scaled(HeadSize), Neck};
	Head->bShow = !bOnlyArms;
	Part(*Head, TEXT("head"));
	FVector P = FVector::ZeroVector, Smoke;
	if (Point(D, TEXT("jaw"), P))
	{
		Jaw = Head->Add();
		Jaw->At.O = P;
		Part(*Jaw, TEXT("jaw"))->At.O = -P;
	}
	const TSharedPtr<FJsonObject>* E = nullptr;
	if (D.TryGetObjectField(TEXT("ears"), E))
	{
		for (const TCHAR* Key : {TEXT("ear_l"), TEXT("ear_r")})
		{
			FVector At;
			if (!Point(**E, Key, At)) continue;
			FEar Ear;
			Ear.Node = Part(*Head, Key);
			Ear.Node->At.O = At;
			Ear.Rest = Ear.Now = FVector(FMath::DegreesToRadians(-8.0), 0, FMath::DegreesToRadians(At.X > 0 ? -9.0 : 14.0));
			Ears.Add(Ear);
		}
	}
	if (Point(D, TEXT("smoke"), Smoke))
	{
		SmokeAt = (Jaw ? *Jaw : *Head).Add();
		SmokeAt->At.O = Smoke - (Jaw ? P : FVector::ZeroVector);
	}
	if (D.TryGetObjectField(TEXT("eyes"), E)) Eyes(**E);
	double Shoulder = 0.2;
	D.TryGetNumberField(TEXT("shoulder"), Shoulder);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FArm& A = Arms[Side];
		A.S = Side ? -1 : 1;
		A.Shoulder = FVector(Shoulder * A.S, 1.045, -0.01);
		A.Upper = Part(*Body, TEXT("upper"));
		A.Fore = Part(*Body, TEXT("fore"));
		A.Hand = Body->Add();
		const TCHAR* Poses[] = {TEXT("hand_rest"), TEXT("hand_hold"), TEXT("hand_fist"), TEXT("hand_cup"), TEXT("hand_pinch")};
		static_assert(UE_ARRAY_COUNT(Poses) == int32(EGrip::Count));
		// The dealer never has cards to look at.
		for (int32 K = 0; K < (Kind.StartsWith(TEXT("fox")) ? 3 : int32(EGrip::Count)); ++K)
		{
			A.Pose[K] = Part(*A.Hand, Poses[K]);
			A.Pose[K]->At.B = FAxes().Scaled(FVector(A.S, 1, 1));
			A.Pose[K]->bShow = K == 0;
		}
	}
}

void FPuppet::Eyes(const FJsonObject& E)
{
	FVector P;
	Point(E, TEXT("pos"), P);
	const double R = E.GetNumberField(TEXT("r")), Tilt = E.GetNumberField(TEXT("tilt"));
	Droop = E.GetNumberField(TEXT("droop"));
	const FString Pupil = E.GetStringField(TEXT("pupil"));
	const FLinearColor Iris(FColor::FromHex(E.GetStringField(TEXT("iris")))), Lid(FColor::FromHex(E.GetStringField(TEXT("lid"))));
	bool bLash = false;
	E.TryGetBoolField(TEXT("lash"), bLash);
	for (const double S : {1.0, -1.0})
	{
		const FVector At(P.X * S, P.Y, P.Z);
		const FNodeRef Ball = Parts::Add(*Head, TEXT("eye"), false);
		Ball->At = {FAxes().Scaled(R), At};
		if (UMaterialInstanceDynamic* M = Parts::Paint(Ball))
		{
			M->SetVectorParameterValue(TEXT("Iris"), Iris);
			M->SetScalarParameterValue(TEXT("Pupil"), Pupil == TEXT("round") ? 0.0f : Pupil == TEXT("slit") ? 1.0f : 2.0f);
		}
		Balls.Add(Ball);
		for (const double Up : {1.0, -1.0})
		{
			const FNodeRef Hold = Head->Add();
			Hold->At = {FAxes::Turn(0, 0, -S * Tilt * (Up > 0 ? 1.0 : 0.4)).Scaled(R * 1.07), At};
			const FNodeRef L = Parts::Add(*Hold, TEXT("lid"), false);
			if (UMaterialInstanceDynamic* M = Parts::Paint(L)) M->SetVectorParameterValue(TEXT("Color"), Lid);
			if (bLash && Up > 0) Parts::Add(*L, S > 0 ? TEXT("lash_l") : TEXT("lash_r"), false);
			Lids.Add(L);
		}
	}
}

void FPuppet::Grip(int32 Side, EGrip Pose)
{
	for (int32 K = 0; K < int32(EGrip::Count); ++K) if (Arms[Side].Pose[K]) Arms[Side].Pose[K]->bShow = K == int32(Pose);
}

void FPuppet::Tick(double Dt)
{
	Time += Dt;
	const double Breath = FMath::Sin(Time * 1.3) * 0.5 + 0.5;
	Shake = FMath::Max(0.0, Shake - Dt);
	const double Way = bSteered ? FMath::Clamp(FMath::Atan2(HeadWay.X, HeadWay.Z) + Turn.Y, -1.6, 1.6) * 0.32 : 0.0;
	// Nobody reaches with the arm alone: the shoulder goes with it, and the back.
	const double Out = FMath::Clamp((FMath::Max(Hand[0].Z, Hand[1].Z) - 0.47) * 0.55, 0.0, 0.16);
	const double Twist = FMath::Clamp((Hand[1].Z - Hand[0].Z) * 0.75, -0.24, 0.24), Tip = FMath::Clamp(-(Hand[0].X + Hand[1].X) * 0.14, -0.07, 0.07);
	Turn.X = FMath::Lerp(Turn.X, FMath::DegreesToRadians(Lean * 14 + Slump * 10 + Breath * 0.5) + Out, Near(Dt, 6));
	Turn.Y = FMath::Lerp(Turn.Y, Way + Twist, Near(Dt, 6));
	Turn.Z = FMath::Lerp(Turn.Z, FMath::DegreesToRadians(FMath::Sin(Time * 0.31) * 1.2) + Tip, Near(Dt, 3.5));
	Body->At.B = Rad(Turn).Scaled(FVector(1, 1 + Breath * 0.004, 1));
	Body->At.O.Y = FMath::Abs(FMath::Sin(Time * 15)) * 0.012 * FMath::Min(1.0, Shake);
	Speaking = FMath::Max(0.0, Speaking - Dt);
	// Syllables: uneven, a few a second.
	if (Speaking > 0) Talk = 0.35 + 0.65 * FMath::Abs(FMath::Sin(Time * 9) * FMath::Sin(Time * 5.3 + 1));
	Nod = FMath::Max(0.0, Nod - Dt);
	TickHead(Dt);
	TickLids(Dt);
	Solve(0);
	Solve(1);
	if (Jaw)
	{
		const double Open = 0.02 + FMath::Max(0.0, Mood) * 0.10 + FMath::Abs(FMath::Sin(Time * 11)) * Talk * 0.22;
		JawOpen = FMath::Lerp(JawOpen, Open, Near(Dt, 14));
		Jaw->At.B = Rad(FVector(JawOpen, 0, 0));
	}
	Talk = FMath::Max(0.0, Talk - Dt * 0.8);
	for (FEar& E : Ears)
	{
		const double Twitch = FMath::Pow(FMath::Max(0.0, FMath::Sin(Time * 0.7 + E.Node->At.O.X * 40)), 24.0) * FMath::Sin(Time * 26) * 0.12;
		E.Now = FMath::Lerp(E.Now, E.Rest + FVector(-0.45 * FMath::Max(Slump, -Mood * 0.6) + Twitch, 0, 0), Near(Dt, 6));
		E.Node->At.B = Rad(E.Now);
	}
}

void FPuppet::TickHead(double Dt)
{
	FVector Want = (Body->Global().Back(Gaze) - Neck - FVector(0, 0.2, 0)).GetSafeNormal(1e-9, FVector(0, 0, 1));
	if (Want.Z < 0.2) Want = FVector(FMath::Sign(Want.X) * 0.98, Want.Y, 0.2).GetSafeNormal();
	NextGlance -= Dt;
	if (NextGlance < 0)
	{
		NextGlance = FMath::FRandRange(0.5, 2.6);
		Glance = FVector2D(FMath::FRandRange(-0.09, 0.09), FMath::FRandRange(-0.05, 0.05));
	}
	HeadWay = Swing(HeadWay, Want, Near(Dt, 4));
	EyeWay = Swing(EyeWay, (Want + FVector(Glance.X, Glance.Y, 0)).GetSafeNormal(), Near(Dt, 22));
	const double Far = bSteered ? 1.35 : 1.15;
	const double Yaw = FMath::Clamp(FMath::Atan2(HeadWay.X, HeadWay.Z), -Far, Far);
	const double Pitch = FMath::Clamp(-FMath::Asin(FMath::Clamp(HeadWay.Y, -1.0, 1.0)), -0.5, 0.75);
	const FAxes B = Rad(FVector(Pitch * (bSteered ? 0.95 : 0.85) + Slump * 0.45 + FMath::Sin(Nod * 9) * 0.16 * FMath::Min(1.0, Nod) + FMath::Sin(Time * 12) * 0.035 * FMath::Min(1.0, Talk),
		Yaw * (bSteered ? 1.0 : 0.85), FMath::Sin(Time * 0.43) * 0.035 - Yaw * 0.08));
	// Those with no hinge to their jaw talk with the whole head.
	const FVector Size = Jaw ? FVector(1) : FVector(1 - Talk * 0.010, 1 + FMath::Sin(Time * 17) * Talk * 0.022, 1);
	Head->At = {B.Scaled(Size * HeadSize), Neck};
	const FVector G = B.Back(EyeWay);
	const FAxes Look = Rad(FVector(FMath::Clamp(-FMath::Asin(FMath::Clamp(G.Y, -1.0, 1.0)), -0.35, 0.24), FMath::Clamp(FMath::Atan2(G.X, G.Z), -0.55, 0.55), 0));
	for (const FNodeRef& E : Balls) E->At.B = Look.Scaled(E->At.B.X.Size());
}

void FPuppet::TickLids(double Dt)
{
	Blink -= Dt;
	if (Blink < -0.16) Blink = FMath::FRandRange(1.6, 6.0) * (Tense > 0.5 ? 0.5 : 1.0);
	const double Shut = FMath::Clamp(1 - FMath::Abs(Blink + 0.08) / 0.08, 0.0, 1.0);
	// Bored, but awake: the pupils show even when they look down at the table.
	const double Hang = FMath::Clamp(Droop * 0.72 - Tense * 0.28 + Slump * 0.25 + FMath::Max(0.0, Mood) * 0.05, 0.0, 0.9);
	// A closed upper lid sweeps to just below the middle of the eye.
	const double Up = FMath::Lerp(-22 + Hang * 62, 70.0, Shut);
	const double Low = FMath::Lerp(180 + 42 - (Tense * 0.4 + FMath::Max(0.0, Mood)) * 16, 180.0 - 68 + 60, Shut);
	for (int32 I = 0; I < Lids.Num(); ++I) Lids[I]->At.B = FAxes::Turn(I % 2 ? Low : Up, 0, 0);
}

/** Two bones between fixed ends. Hands are placed exactly; elbows fall down and out. */
void FPuppet::Solve(int32 Side)
{
	FArm& A = Arms[Side];
	const FAxes In = Body->At.B.Straight();
	const FAxes W = FAxes::From(Wrist[Side]);
	const FVector To = Body->At.Back(Hand[Side]);
	const FVector D = To - A.Shoulder;
	const double Most = UpperLong + ForeLong - 0.004;
	const double Far = FMath::Clamp(D.Size(), 0.08, Most), Stretch = FMath::Max(1.0, D.Size() / Most);
	const FVector Dir = D.GetSafeNormal(1e-9, FVector(0, 0, 1));
	const double C = (UpperLong * UpperLong + Far * Far - ForeLong * ForeLong) / (2 * UpperLong * Far);
	FVector Pole(A.S * 0.75, -0.8, -0.35);
	Pole = (Pole - Dir * FVector::DotProduct(Pole, Dir)).GetSafeNormal(1e-9, FVector(0, -1, 0));
	const FVector Elbow = A.Shoulder + (Dir * C + Pole * FMath::Sqrt(FMath::Max(0.0, 1 - C * C))) * UpperLong * Stretch;
	Bone(A.Upper, A.Shoulder, Elbow, UpperLong, A.S);
	Bone(A.Fore, Elbow, To, ForeLong, A.S);
	A.Hand->At = {{In.Back(W.X), In.Back(W.Y), In.Back(W.Z)}, To};
}

void FPuppet::Bone(const FNodeRef& N, const FVector& From, const FVector& To, double Length, double Mirror)
{
	const FVector L = From - To;
	const double S = L.Size() / Length;
	const FVector Y = L.GetSafeNormal(1e-9, FVector(0, 1, 0));
	const FVector X = FVector::CrossProduct(Y, FVector(0, 0, 1)).GetSafeNormal(1e-9, FVector(1, 0, 0));
	N->At = {FAxes{X * Mirror, Y * S, FVector::CrossProduct(X, Y)}, From};
}

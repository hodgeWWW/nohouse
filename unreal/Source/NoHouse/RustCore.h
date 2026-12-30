#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

/** The rules of the game, the encrypted deck, the network and the updates, written in Rust. See crates/unreal-bridge. */
namespace NoHouseCore
{
	/** Sends one JSON question and returns the JSON answer. Empty if the library is missing. */
	FString Call(const FString& Ask);

	using FFields = TArray<TPair<FString, TSharedPtr<FJsonValue>>>;
	/** The same with fields: Ask("act", {{"id", N(4)}, {"kind", S("fold")}}). Never null. */
	TSharedRef<FJsonObject> Ask(const FString& Op, const FFields& Fields = {});

	inline TSharedPtr<FJsonValue> N(double V) { return MakeShared<FJsonValueNumber>(V); }
	inline TSharedPtr<FJsonValue> S(const FString& V) { return MakeShared<FJsonValueString>(V); }
	inline TSharedPtr<FJsonValue> B(bool V) { return MakeShared<FJsonValueBoolean>(V); }
}

/** One thing that happened, as the core tells it. */
struct FNews
{
	TSharedPtr<FJsonObject> D;
	FString Ev;

	FNews() = default;
	explicit FNews(const TSharedPtr<FJsonObject>& In) : D(In) { Ev = Str(TEXT("ev")); }
	bool Has(const TCHAR* K) const { return D && D->HasTypedField<EJson::Number>(FStringView(K)); }
	int64 Int(const TCHAR* K) const { double V = 0; if (D) D->TryGetNumberField(FStringView(K), V); return int64(V); }
	double Num(const TCHAR* K) const { double V = 0; if (D) D->TryGetNumberField(FStringView(K), V); return V; }
	bool Yes(const TCHAR* K) const { bool V = false; if (D) D->TryGetBoolField(FStringView(K), V); return V; }
	FString Str(const TCHAR* K) const { FString V; if (D) D->TryGetStringField(FStringView(K), V); return V; }
	const TArray<TSharedPtr<FJsonValue>>& List(const TCHAR* K) const
	{
		static const TArray<TSharedPtr<FJsonValue>> None;
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		return D && D->TryGetArrayField(FStringView(K), A) ? *A : None;
	}
	TArray<FString> Words(const TCHAR* K) const { TArray<FString> Out; for (const auto& V : List(K)) Out.Add(V->AsString()); return Out; }
	TArray<int64> Ints(const TCHAR* K) const { TArray<int64> Out; for (const auto& V : List(K)) Out.Add(int64(V->AsNumber())); return Out; }
	FNews In(const TCHAR* K) const
	{
		const TSharedPtr<FJsonObject>* O = nullptr;
		FNews Out;
		if (D && D->TryGetObjectField(FStringView(K), O)) Out.D = *O;
		return Out;
	}

	/** Everything new at whatever is open under ID. */
	static TArray<FNews> Poll(int64 Id);
};

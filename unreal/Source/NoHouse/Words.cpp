#include "Words.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Stage.h"

bool Words::bChinese = false;

FString Words::T(const FString& Key)
{
	static const TSharedPtr<FJsonObject> All = FStage::ReadJson(TEXT("lang.json"));
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (All && All->TryGetArrayField(FStringView(Key), A) && A->Num() == 2) return (*A)[bChinese ? 1 : 0]->AsString();
	return Key;
}

FString Words::Fill(const FString& Key, const TArray<FString>& Values)
{
	const FString Text = T(Key);
	FString Out;
	int32 Next = 0;
	for (int32 I = 0; I < Text.Len(); ++I)
	{
		if (Text[I] == TEXT('%') && I + 1 < Text.Len())
		{
			++I;
			if (Text[I] == TEXT('%')) Out += TEXT("%");
			else if (Values.IsValidIndex(Next)) Out += Values[Next++];
		}
		else Out += Text[I];
	}
	return Out;
}

FString Words::Hand(const FString& Rank, const TArray<int64>& Of)
{
	TArray<FString> N;
	for (const int64 R : Of) N.Add(R == 14 ? TEXT("A") : R == 13 ? TEXT("K") : R == 12 ? TEXT("Q") : R == 11 ? TEXT("J") : *Str(R));
	if (N.IsEmpty()) return FString();
	if (Rank == TEXT("straight_flush") && Of[0] == 14) return T(TEXT("royal"));
	const bool bTop = Rank == TEXT("straight") || Rank == TEXT("flush") || Rank == TEXT("straight_flush");
	const FString High = N.Num() > 1 ? FString::Join(N, *T(Rank == TEXT("full_house") ? TEXT("join_over") : TEXT("join_and"))) : bTop ? N[0] + T(TEXT("is_high")) : N[0];
	return T(TEXT("h_") + Rank) + TEXT("  ") + High;
}

FString Words::Place(int32 N)
{
	if (bChinese) return Str(N);
	return Str(N) + (N == 1 ? TEXT("ST") : N == 2 ? TEXT("ND") : N == 3 ? TEXT("RD") : TEXT("TH"));
}

FString Words::Why(const FString& Reason, const FString& Detail)
{
	return T(Reason).Contains(TEXT("%")) ? Fill(Reason, {Detail}) : (T(Reason) + TEXT("  ") + Detail).TrimEnd();
}

// ---------------------------------------------------------------- settings

namespace
{
	FString Where() { return FPaths::ProjectSavedDir() / TEXT("settings.json"); }

	const TSharedRef<FJsonObject>& Kept()
	{
		static const TSharedRef<FJsonObject> All = [] {
			FString Text;
			TSharedPtr<FJsonObject> D;
			if (FFileHelper::LoadFileToString(Text, *Where()))
			{
				const TSharedRef<TJsonReader<TCHAR>> Reader = TJsonReaderFactory<TCHAR>::Create(Text);
				FJsonSerializer::Deserialize(Reader, D);
			}
			return D ? D.ToSharedRef() : MakeShared<FJsonObject>();
		}();
		return All;
	}

	void Save()
	{
		FString Text;
		const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Text);
		FJsonSerializer::Serialize(Kept(), Writer);
		FFileHelper::SaveStringToFile(Text, *Where(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
}

double Prefs::Num(const FString& Key, double V) { Kept()->TryGetNumberField(FStringView(Key), V); return V; }
bool Prefs::Yes(const FString& Key, bool V) { Kept()->TryGetBoolField(FStringView(Key), V); return V; }
FString Prefs::Str(const FString& Key, const FString& Otherwise) { FString V; return Kept()->TryGetStringField(FStringView(Key), V) ? V : Otherwise; }
void Prefs::Set(const FString& Key, double V) { Kept()->SetNumberField(Key, V); Save(); }
void Prefs::Set(const FString& Key, bool V) { Kept()->SetBoolField(Key, V); Save(); }
void Prefs::Set(const FString& Key, const FString& V) { Kept()->SetStringField(Key, V); Save(); }

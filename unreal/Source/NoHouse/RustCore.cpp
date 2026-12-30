#include "RustCore.h"
#include "HAL/PlatformProcess.h"
#include "Misc/Paths.h"
#include "NoHouse.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
	typedef char* (*FCall)(const char*);
	typedef void (*FFree)(char*);

	struct FLibrary
	{
		FCall Call = nullptr;
		FFree Free = nullptr;

		FLibrary()
		{
			const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("ThirdParty/nohouse_core.dll"));
			void* Handle = FPlatformProcess::GetDllHandle(*Path);
			if (!Handle)
			{
				UE_LOG(LogNoHouse, Error, TEXT("Could not load %s"), *Path);
				return;
			}
			Call = reinterpret_cast<FCall>(FPlatformProcess::GetDllExport(Handle, TEXT("nh_call")));
			Free = reinterpret_cast<FFree>(FPlatformProcess::GetDllExport(Handle, TEXT("nh_free")));
		}
	};
}

FString NoHouseCore::Call(const FString& Ask)
{
	static FLibrary Library;
	if (!Library.Call || !Library.Free) return FString();
	char* Raw = Library.Call(TCHAR_TO_UTF8(*Ask));
	const FString Answer = UTF8_TO_TCHAR(Raw);
	Library.Free(Raw);
	return Answer;
}

TSharedRef<FJsonObject> NoHouseCore::Ask(const FString& Op, const FFields& Fields)
{
	const TSharedRef<FJsonObject> Question = MakeShared<FJsonObject>();
	Question->SetStringField(TEXT("op"), Op);
	for (const TPair<FString, TSharedPtr<FJsonValue>>& F : Fields) Question->SetField(F.Key, F.Value);
	FString Text;
	const auto Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Text);
	FJsonSerializer::Serialize(Question, Writer);
	TSharedPtr<FJsonObject> Answer;
	const TSharedRef<TJsonReader<TCHAR>> Reader = TJsonReaderFactory<TCHAR>::Create(Call(Text));
	FJsonSerializer::Deserialize(Reader, Answer);
	return Answer ? Answer.ToSharedRef() : MakeShared<FJsonObject>();
}

TArray<FNews> FNews::Poll(int64 Id)
{
	TArray<FNews> Out;
	const TSharedRef<FJsonObject> Answer = NoHouseCore::Ask(TEXT("poll"), {{TEXT("id"), NoHouseCore::N(Id)}});
	const TArray<TSharedPtr<FJsonValue>>* All = nullptr;
	if (Answer->TryGetArrayField(TEXT("events"), All)) for (const TSharedPtr<FJsonValue>& V : *All) Out.Add(FNews(V->AsObject()));
	return Out;
}

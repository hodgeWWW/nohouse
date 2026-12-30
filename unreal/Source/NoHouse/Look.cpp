#include "Look.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateNoResource.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "Misc/Paths.h"
#include "UObject/StrongObjectPtr.h"

FSlateFontInfo Look::Font(float Size, EFace Face, float Outline)
{
	static const auto Make = [](const TCHAR* File) {
		const FString Folder = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Data/fonts"));
		const TSharedRef<FCompositeFont> F = MakeShared<FStandaloneCompositeFont>();
		F->DefaultTypeface.AppendFont(TEXT("Regular"), Folder / File, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		// None of ours knows Chinese.
		F->FallbackTypeface.Typeface.AppendFont(TEXT("Regular"), Folder / TEXT("NotoSansSC-Bold.otf"), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		return F;
	};
	static const TSharedRef<FCompositeFont> Faces[] = {Make(TEXT("BarlowCondensed-SemiBold.ttf")), Make(TEXT("Limelight-Regular.ttf")), Make(TEXT("Monoton-Regular.ttf"))};
	FSlateFontInfo I(TSharedPtr<const FCompositeFont>(Faces[int32(Face)]), Size * 0.75f, TEXT("Regular"));
	if (Outline > 0) I.OutlineSettings = FFontOutlineSettings(FMath::Max(1, FMath::RoundToInt(Outline * 0.4f)), C(0.02f, 0.012f, 0.01f, 0.75f));
	return I;
}

const FSlateBrush* Look::Box(const FLinearColor& Fill, const FLinearColor& Edge, float Width, float Radius)
{
	static TMap<FString, TUniquePtr<FSlateRoundedBoxBrush>>& All = *new TMap<FString, TUniquePtr<FSlateRoundedBoxBrush>>;   // never taken down: at exit the engine goes first
	const FString Key = FString::Printf(TEXT("%s %s %.1f %.1f"), *Fill.ToFColor(true).ToHex(), *Edge.ToFColor(true).ToHex(), Width, Radius);
	TUniquePtr<FSlateRoundedBoxBrush>& B = All.FindOrAdd(Key);
	if (!B) B = MakeUnique<FSlateRoundedBoxBrush>(Fill, Radius, Edge, Width);
	return B.Get();
}

const FSlateBrush* Look::Portrait(const FString& Kind)
{
	static TMap<FString, TUniquePtr<FSlateBrush>>& All = *new TMap<FString, TUniquePtr<FSlateBrush>>;   // never taken down: at exit the engine goes first
	static TArray<TStrongObjectPtr<UTexture2D>>& Kept = *new TArray<TStrongObjectPtr<UTexture2D>>;   // never taken down: at exit the engine goes first
	TUniquePtr<FSlateBrush>& B = All.FindOrAdd(Kind);
	if (!B)
	{
		B = MakeUnique<FSlateBrush>();
		const FString Name = TEXT("T_face_") + Kind;
		if (UTexture2D* T = LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Scenes/Textures/%s.%s"), *Name, *Name)))
		{
			Kept.Emplace(T);
			B->SetResourceObject(T);
			B->ImageSize = FVector2f(T->GetSizeX(), T->GetSizeY());
			B->DrawAs = ESlateBrushDrawType::Image;
		}
		else B->DrawAs = ESlateBrushDrawType::NoDrawType;
	}
	return B.Get();
}

const FSlateBrush* Look::White()
{
	static const FSlateColorBrush B(FLinearColor::White);
	return &B;
}

const FSlateBrush* Look::Nothing()
{
	static const FSlateNoResource B;
	return &B;
}

#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateBrush.h"

/** Colours, letters and boxes that the menus and the labels over the table share. Sizes are for a window 900 high. */
namespace Look
{
	/** A colour as it is seen on screen. */
	inline FLinearColor C(float R, float G, float B, float A = 1)
	{
		const auto L = [](float V) { return V <= 0.04045f ? V / 12.92f : FMath::Pow((V + 0.055f) / 1.055f, 2.4f); };
		return FLinearColor(L(R), L(G), L(B), A);
	}
	inline FLinearColor Fade(FLinearColor Q, float A) { Q.A *= A; return Q; }

	inline const FLinearColor Brass = C(0.86f, 0.66f, 0.34f);
	inline const FLinearColor Cream = C(0.93f, 0.88f, 0.76f);
	inline const FLinearColor Dim = C(0.93f, 0.88f, 0.76f, 0.55f);
	inline const FLinearColor Red = C(1.0f, 0.36f, 0.24f);

	enum class EFace : uint8 { Plain, Show, Neon };
	/** SIZE in pixels, OUTLINE too. */
	FSlateFontInfo Font(float Size, EFace Face = EFace::Plain, float Outline = 0);
	/** A box with slightly round corners. Kept for as long as the program runs. */
	const FSlateBrush* Box(const FLinearColor& Fill, const FLinearColor& Edge = FLinearColor::Transparent, float Width = 0, float Radius = 3);
	/** The portrait of one of the regulars. */
	const FSlateBrush* Portrait(const FString& Kind);
	const FSlateBrush* White();
	const FSlateBrush* Nothing();
}

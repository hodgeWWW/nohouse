#include "NoHouseMode.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Framework/Application/IInputProcessor.h"
#include "Framework/Application/SlateApplication.h"
#include "Front.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NoHouse.h"
#include "Photographer.h"
#include "RustCore.h"

ANoHousePawn::ANoHousePawn()
{
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	SetRootComponent(Camera);
	Camera->bConstrainAspectRatio = false;
	FPostProcessSettings& P = Camera->PostProcessSettings;
	P.bOverride_AutoExposureMethod = true;
	P.AutoExposureMethod = AEM_Manual;
	P.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	P.AutoExposureApplyPhysicalCameraExposure = false;
	P.bOverride_AutoExposureBias = true;
	P.bOverride_MotionBlurAmount = true;
	// Enough for a card in flight, not for a turned head.
	P.MotionBlurAmount = 0.22f;
	P.bOverride_MotionBlurMax = true;
	P.MotionBlurMax = 1.6f;
	P.bOverride_DepthOfFieldSensorWidth = true;
	P.DepthOfFieldSensorWidth = 36.0f;
	P.bOverride_DepthOfFieldFocalDistance = true;
	P.bOverride_DepthOfFieldFstop = true;
	P.bOverride_VignetteIntensity = true;
	P.bOverride_SceneFringeIntensity = true;
	P.SceneFringeIntensity = 0.10f;
	P.bOverride_FilmGrainIntensity = true;
	P.FilmGrainIntensity = 0.10f;
	// The eye sees into the corners and into the lamp at the same time; a camera has to be helped.
	P.bOverride_LocalExposureHighlightContrastScale = true;
	P.LocalExposureHighlightContrastScale = 0.82f;
	P.bOverride_LocalExposureShadowContrastScale = true;
	P.LocalExposureShadowContrastScale = 0.86f;
	P.bOverride_LumenMaxTraceDistance = true;
	P.LumenMaxTraceDistance = 20000.0f;
	P.bOverride_LumenSceneLightingQuality = true;
	P.LumenSceneLightingQuality = 1.5f;
	P.bOverride_LumenSceneDetail = true;
	P.LumenSceneDetail = 2.0f;
	P.bOverride_LumenFinalGatherQuality = true;
	P.LumenFinalGatherQuality = 2.0f;
	P.bOverride_LumenReflectionQuality = true;
	P.LumenReflectionQuality = 2.0f;
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = 0.6f;
	// Softer than the film curve: the corners of a dim room should not be black, nor its wood red.
	P.bOverride_FilmToe = true;
	P.FilmToe = 0.42f;
	P.bOverride_FilmSlope = true;
	P.FilmSlope = 0.82f;
	P.bOverride_ColorSaturation = true;
	P.ColorSaturation = FVector4(0.90, 0.90, 0.90, 1.0);
	Lens(200, 8, 0);
}

void ANoHousePawn::Lens(double Focus, double Stop, double Drama)
{
	FPostProcessSettings& P = Camera->PostProcessSettings;
	P.DepthOfFieldFocalDistance = FMath::Max(10.0, Focus);
	P.DepthOfFieldFstop = Stop;
	P.VignetteIntensity = 0.42 + 0.50 * Drama;
	P.ColorSaturation = FVector4(1, 1, 1, 0) * (0.90 - 0.16 * Drama) + FVector4(0, 0, 0, 1);
}

void ANoHousePawn::Show(const FVector& Eye, const FRotator& Look, double Fov, double Aspect, float Exposure)
{
	SetActorLocationAndRotation(Eye, Look);
	// The scene gives the angle from top to bottom, Unreal wants it from side to side.
	Camera->SetFieldOfView(FMath::RadiansToDegrees(2 * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(Fov * 0.5)) * Aspect)));
	Camera->PostProcessSettings.AutoExposureBias = Exposure;
}

/** Hears keys, wheel and mouse before the menus do, exactly as they come. */
class FKeys : public IInputProcessor
{
public:
	explicit FKeys(const TSharedPtr<FFront>& In) : Front(In) {}
	virtual void Tick(const float, FSlateApplication&, TSharedRef<ICursor>) override {}
	virtual bool HandleKeyDownEvent(FSlateApplication&, const FKeyEvent& E) override
	{
		const TSharedPtr<FFront> F = Front.Pin();
		return F && F->Key(E.GetKey(), true, E.IsRepeat());
	}
	virtual bool HandleKeyUpEvent(FSlateApplication&, const FKeyEvent& E) override
	{
		const TSharedPtr<FFront> F = Front.Pin();
		return F && F->Key(E.GetKey(), false, false);
	}
	virtual bool HandleMouseButtonDownEvent(FSlateApplication&, const FPointerEvent& E) override
	{
		const TSharedPtr<FFront> F = Front.Pin();
		return F && F->Key(E.GetEffectingButton(), true, false);
	}
	virtual bool HandleMouseButtonUpEvent(FSlateApplication&, const FPointerEvent& E) override
	{
		const TSharedPtr<FFront> F = Front.Pin();
		if (F) F->Key(E.GetEffectingButton(), false, false);
		return false;
	}
	virtual bool HandleMouseMoveEvent(FSlateApplication&, const FPointerEvent& E) override
	{
		if (const TSharedPtr<FFront> F = Front.Pin()) F->Mouse(FVector2D(E.GetCursorDelta()));
		return false;
	}
	virtual bool HandleMouseWheelOrGestureEvent(FSlateApplication&, const FPointerEvent& E, const FPointerEvent*) override
	{
		const TSharedPtr<FFront> F = Front.Pin();
		return F && F->Wheel(E.GetWheelDelta(), E.IsShiftDown());
	}

private:
	TWeakPtr<FFront> Front;
};

ANoHouseMode::ANoHouseMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = ANoHousePawn::StaticClass();
}

void ANoHouseMode::BeginPlay()
{
	Super::BeginPlay();
	// The engine writes its worries across the picture.
	GAreScreenMessagesEnabled = false;
	FMath::RandInit(int32(FPlatformTime::Cycles()));
	FMath::SRandInit(int32(FPlatformTime::Cycles()));
}

void ANoHouseMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Front)
	{
		// The pawn comes a moment after the mode.
		ANoHousePawn* Pawn = Cast<ANoHousePawn>(UGameplayStatics::GetPlayerPawn(this, 0));
		if (!Pawn) return;
		Front = MakeShared<FFront>(GetWorld(), Pawn);
		FString Folder;
		if (FParse::Value(FCommandLine::Get(), TEXT("NoHouseShot="), Folder)) Photographer = MakeShared<FPhotographer>(*Front, Folder);
		Front->Start();
		if (!Photographer && FSlateApplication::IsInitialized())
		{
			Keys = MakeShared<FKeys>(Front);
			FSlateApplication::Get().RegisterInputPreProcessor(Keys);
		}
	}
	// After a long wait nothing should jump.
	Front->Tick(FMath::Min(DeltaSeconds, 0.1f));
	if (Photographer) Photographer->Tick();
}

void ANoHouseMode::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Keys && FSlateApplication::IsInitialized()) FSlateApplication::Get().UnregisterInputPreProcessor(Keys);
	Keys.Reset();
	Photographer.Reset();
	Front.Reset();
	Super::EndPlay(Reason);
}

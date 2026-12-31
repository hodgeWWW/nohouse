#include "Photographer.h"
#include "Dom/JsonObject.h"
#include "Front.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NoHouse.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "RustCore.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"
#include "Widgets/SWindow.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

FPhotographer::FPhotographer(FFront& InFront, const FString& InFolder) : Front(InFront), Folder(InFolder)
{
	Core = NoHouseCore::Call(TEXT("{\"op\":\"probe\"}"));
	UE_LOG(LogNoHouse, Display, TEXT("Core: %s"), Core.IsEmpty() ? TEXT("not loaded") : *Core);
	Started = Calm = FPlatformTime::Seconds();
	for (int32 S = 0; S < FStage::Names().Num(); ++S)
	{
		const FString Name = FStage::Names()[S];
		for (int32 V = 0; V < 4; ++V)
		{
			Shots.Add({FString::Printf(TEXT("%s_%d"), *Name, V), V ? 2.5 : 6.0, [this, S, V] {
				if (V == 0) Front.SetScene(S);
				Front.ClearPage();
				if (V == 0) Front.Bring();
				if (Front.Stage.Views.IsValidIndex(V)) Front.Fixed = Front.Stage.Views[V];
				if (V == 0) { Meshes += Front.Stage.Meshes; Missing.Append(Front.Stage.Missing); }
			}});
		}
		// The same table with six people, seen from the player's chair.
		Shots.Add({Name + TEXT("_seat"), 9, [this, S] {
			Front.Fixed.Reset();
			Front.Scene = S;
			Front.Practice(true, 5);
		}});
		Shots.Add({Name + TEXT("_hand"), 9, [this] { if (Front.Game) Front.Game->Hud.bPeek = true; }});
		Shots.Add({Name + TEXT("_dealer"), 3, [this] {
			if (Front.Game) Front.Game->Hud.bPeek = false;
			FStageView W;
			W.Eye = ToUnreal(FVector(0.35, 1.45, 0.45));
			W.Look = (ToUnreal(FVector(0, 1.05, -1.0)) - W.Eye).Rotation();
			W.Fov = 40;
			Front.Fixed = W;
		}});
		Shots.Add({Name + TEXT("_back"), 1, [this] { Front.Fixed.Reset(); }, false});
		// What costs how much: the same view with one thing after another switched off. No pictures of these.
		static const TCHAR* Off[][3] = {
			{TEXT("all"), TEXT(""), TEXT("")},
			{TEXT("no_layers"), TEXT("ShowFlag.InstancedStaticMeshes 0"), TEXT("ShowFlag.InstancedStaticMeshes 2")},
			{TEXT("no_translucent"), TEXT("ShowFlag.Translucency 0"), TEXT("ShowFlag.Translucency 2")},
			{TEXT("no_shadows"), TEXT("ShowFlag.DynamicShadows 0"), TEXT("ShowFlag.DynamicShadows 2")},
			{TEXT("no_fog"), TEXT("ShowFlag.VolumetricFog 0"), TEXT("ShowFlag.VolumetricFog 2")},
			{TEXT("no_gi"), TEXT("ShowFlag.LumenGlobalIllumination 0"), TEXT("ShowFlag.LumenGlobalIllumination 2")},
			{TEXT("no_reflections"), TEXT("ShowFlag.LumenReflections 0"), TEXT("ShowFlag.LumenReflections 2")},
			{TEXT("software_gi"), TEXT("r.Lumen.HardwareRayTracing 0"), TEXT("r.Lumen.HardwareRayTracing 1")},
		};
		for (const auto& O : Off)
		{
			const FString Do = O[1], Undo = O[2];
			Shots.Add({Name + TEXT("_") + O[0], 2.5, [this, Do, Undo] { if (!Do.IsEmpty()) Tell(Do); Undoing = Undo; }, false});
		}
	}
	for (int32 I = 0; I < 6; ++I) Shots.Add({FString::Printf(TEXT("play_%d"), I), 5, [this, I] {
		if (!Front.Game) return;
		Front.Game->Hud.bPeek = false;
		if (I < 5) Front.Game->Table->Gesture(1 + I, TEXT("self"));
	}});
	Shots.Add({TEXT("wheel"), 1, [this] { if (Front.Game) { Front.Game->Hud.bWheel = true; Front.Game->Hud.Pick = 2; Front.Game->Hud.Pointer = FVector2D(90, 0); } }});
	Shots.Add({TEXT("turn"), 1, [this] {
		if (!Front.Game) return;
		Front.Game->Hud.bWheel = false;
		const TSharedPtr<FJsonObject> L = MakeShared<FJsonObject>();
		L->SetStringField(TEXT("ev"), TEXT("turn"));
		for (const TPair<FString, int32>& P : TMap<FString, int32>{{TEXT("to_call"), 20}, {TEXT("min_to"), 40}, {TEXT("max_to"), 980}}) L->SetNumberField(P.Key, P.Value);
		L->SetBoolField(TEXT("can_raise"), true);
		Front.Game->Hud.Ask(FNews(L), 20, 60, 20);
		Front.Game->Hud.Wheel(1, false);
		Front.Game->Hud.Wheel(1, true);
	}});
	// A big pot from close by: every chip has to lie on something.
	Shots.Add({TEXT("pot"), 2, [this] {
		if (!Front.Game) return;
		Front.Game->Table->Pot.Set(1868);
		const FVector At = Front.Game->Table->PotAt();
		FStageView W;
		W.Eye = ToUnreal(At + FVector(0.32, 0.30, 0.42));
		W.Look = (ToUnreal(At) - W.Eye).Rotation();
		W.Fov = 40;
		Front.Fixed = W;
	}});
	Shots.Add({TEXT("menu_title"), 4, [this] { Front.Fixed.Reset(); Front.Bring(); Front.Title(); }});
	Shots.Add({TEXT("menu_setup"), 2, [this] { Front.Setup(); }});
	Shots.Add({TEXT("menu_settings"), 2, [this] { Front.Settings([] {}); }});
	Shots.Add({TEXT("menu_friends"), 2, [this] { Front.Friends(); }});
	Shots.Add({TEXT("menu_room"), 8, [this] { Front.OpenRoom(0); }});
	Shots.Add({TEXT("menu_lobby"), 5, [this] { Front.LeaveRoom(); Front.Lobby(); }});
}

bool FPhotographer::Compiling()
{
#if WITH_EDITOR
	return GShaderCompilingManager && GShaderCompilingManager->IsCompiling();
#else
	return false;
#endif
}

void FPhotographer::Tick()
{
	if (bDone) return;
	const double T = FPlatformTime::Seconds();
	// A window that is put away is not painted. Wait until it is back.
	if (GEngine && GEngine->GameViewport)
	{
		const TSharedPtr<SWindow> W = GEngine->GameViewport->GetWindow();
		if (W && W->IsWindowMinimized())
		{
			++Woken;
			Shown = Calm = T;
			Frames = 0;
			return;
		}
	}
	const FString File = Now >= 0 && Now < Shots.Num() ? Folder / (Shots[Now].Name + TEXT(".png")) : FString();
	if (bTaken && Shots[Now].bPicture && T - Shown < 12 && !IFileManager::Get().FileExists(*File)) return;
	if (Now < 0 || (bTaken && T - Shown > (Shots[Now].bPicture ? 1.5 : 0.0)))
	{
		if (Now >= 0 && Shots[Now].bPicture && !IFileManager::Get().FileExists(*File)) Unseen.Add(Shots[Now].Name);
		if (!Undoing.IsEmpty()) Tell(Undoing);
		Undoing.Reset();
		if (++Now >= Shots.Num()) { Finish(true); return; }
		bTaken = false;
		Shots[Now].Set();
		Shown = Calm = T;
		Frames = 0;
		Gpu = Game = Render = 0;
		return;
	}
	if (bTaken) return;
	// Wait for the shaders, but not for ever.
	if (Compiling() && T - Started < 3000)
	{
		Calm = Shown = T;
		Frames = 0;
		return;
	}
	if (T - Calm < 1) { Shown = T; Frames = 0; Gpu = Game = Render = 0; return; }
	++Frames;
	Gpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0));
	Game += FPlatformTime::ToMilliseconds(GGameThreadTime);
	Render += FPlatformTime::ToMilliseconds(GRenderThreadTime);
	if (T - Shown < Shots[Now].Settle || Frames < 30) return;
	Pace.Add({Shots[Now].Name, (T - Shown) * 1000.0 / Frames});
	Costs.Add({Shots[Now].Name, FString::Printf(TEXT("gpu %.1f game %.1f render %.1f"), Gpu / Frames, Game / Frames, Render / Frames)});
	if (Shots[Now].bPicture) FScreenshotRequest::RequestScreenshot(File, true, false);
	else if (Shots[Now].Name.EndsWith(TEXT("_all"))) Tell(TEXT("ProfileGPU"));
	bTaken = true;
	Shown = T;
}

void FPhotographer::Tell(const FString& Command)
{
	if (GEngine && GEngine->GameViewport) GEngine->Exec(GEngine->GameViewport->GetWorld(), *Command);
}

void FPhotographer::Finish(bool bComplete)
{
	bDone = true;
	const TSharedRef<FJsonObject> R = MakeShared<FJsonObject>();
	R->SetBoolField(TEXT("complete"), bComplete);
	R->SetStringField(TEXT("core"), Core);
	R->SetStringField(TEXT("gpu"), FPlatformMisc::GetPrimaryGPUBrand());
	R->SetNumberField(TEXT("meshes"), Meshes);
	R->SetNumberField(TEXT("pictures"), Pace.Num());
	R->SetNumberField(TEXT("seconds"), FPlatformTime::Seconds() - Started);
	const TSharedRef<FJsonObject> Times = MakeShared<FJsonObject>();
	for (const TPair<FString, double>& P : Pace) Times->SetNumberField(P.Key, P.Value);
	R->SetObjectField(TEXT("ms_per_frame"), Times);
	const TSharedRef<FJsonObject> Where = MakeShared<FJsonObject>();
	for (const TPair<FString, FString>& P : Costs) Where->SetStringField(P.Key, P.Value);
	R->SetObjectField(TEXT("ms_by_part"), Where);
	R->SetNumberField(TEXT("window_put_away"), Woken);
	TArray<TSharedPtr<FJsonValue>> Blank;
	for (const FString& M : Unseen) Blank.Add(MakeShared<FJsonValueString>(M));
	R->SetArrayField(TEXT("not_taken"), Blank);
	TArray<TSharedPtr<FJsonValue>> Gone;
	for (const FString& M : Missing) Gone.Add(MakeShared<FJsonValueString>(M));
	R->SetArrayField(TEXT("missing"), Gone);
	FString Text;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Text);
	FJsonSerializer::Serialize(R, Writer);
	FFileHelper::SaveStringToFile(Text, *(Folder / TEXT("result.json")));
	FPlatformMisc::RequestExit(false);
}

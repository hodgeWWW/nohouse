#include "NoHouse.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Modules/ModuleManager.h"
#include "RustCore.h"

DEFINE_LOG_CATEGORY(LogNoHouse);

class FNoHouseModule : public FDefaultGameModuleImpl
{
	virtual void StartupModule() override
	{
		// A fresh download is started once with this word, puts itself in place of the old version and starts that again.
		if (FCString::Strstr(FCommandLine::GetOriginal(), TEXT("--install")) && FNews(NoHouseCore::Ask(TEXT("finish_install"))).Yes(TEXT("done"))) FPlatformMisc::RequestExit(true);
	}
};

IMPLEMENT_PRIMARY_GAME_MODULE(FNoHouseModule, NoHouse, "NoHouse");

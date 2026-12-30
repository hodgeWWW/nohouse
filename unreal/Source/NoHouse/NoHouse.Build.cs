using UnrealBuildTool;

public class NoHouse : ModuleRules
{
	public NoHouse(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "RenderCore", "RHI", "Slate", "SlateCore", "ApplicationCore" });
		// Coroutines tell what happens at the table one thing after another.
		CppStandard = CppStandardVersion.Cpp20;
		bUseUnity = false;
		// Coroutines confuse the first of these, short names the second.
		CppCompileWarningSettings.UnreachableCodeWarningLevel = WarningLevel.Off;
		CppCompileWarningSettings.ShadowVariableWarningLevel = WarningLevel.Off;
		// The rules, the encrypted deck and the network, written in Rust.
		RuntimeDependencies.Add("$(ProjectDir)/ThirdParty/nohouse_core.dll");
	}
}

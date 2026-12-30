using UnrealBuildTool;

public class NoHouseEditorTarget : TargetRules
{
	public NoHouseEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
		ExtraModuleNames.Add("NoHouse");
	}
}

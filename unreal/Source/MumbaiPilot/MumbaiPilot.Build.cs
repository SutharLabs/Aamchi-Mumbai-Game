using UnrealBuildTool;

public class MumbaiPilot : ModuleRules
{
    public MumbaiPilot(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore" });
        PrivateDependencyModuleNames.AddRange(new[] { "AnimationCore", "AudioExtensions", "HairStrandsCore", "Json", "ProceduralMeshComponent", "Slate", "SlateCore" });
    }
}

# Labs_Apks checkout

Open this Aamchi Mumbai checkout under `C:\Suresh\Software\Labs_Apks`. The neighboring repositories own portable workflow tooling and reusable asset sources. The game stores its maps, native private build inputs, prepared exchanges, and materialized runtime assets within this checkout.

| Checkout | Role |
| --- | --- |
| `Aamchi-Mumbai-Game` | Game code and project-specific authoring and build inputs |
| `GameDevAssets` | Versioned portable asset packs |
| `GameDevWorkflow` | Shared development guides, skills, scaffold and validation procedures |

[The game dependency lock](../game-dependencies.lock.json) records the shared revisions, asset ZIP digest, and hashes of the three CC0 props at their in-game paths. The same release ZIP is staged with the game under `builds/local/dependencies`. Keep the game-owned input manifest and its covered files together when moving or backing up this checkout. Generated Unreal content, exchange inputs, engine toolchains and study evidence use their local storage paths.

Use [Development updates](DEVELOPMENT_UPDATES.md) for daily models, adopting shared packs, and updating the workflow pin.

Use the [patch guide](PATCH_GUIDE.md) to restore a development snapshot from a branch ZIP.

## Windows Development build

From the game root, with Unreal Engine 5.8.4, Visual Studio C++ Build Tools and the Windows SDK installed, use the checked source and staged maps.

```powershell
powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -Plan -SmokeTest
powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -FullCook -SmokeTest
```

The plan should report both map regeneration flags as false when packaging the staged maps. The installed Development payload and `BuildReceipt.json` are under `builds/local/unreal-windows/Windows`. The existing package layout also contains the legacy exchange and matching v1 foundation exchange for deliberate map regeneration work. Verify their compatibility before replacing the accepted maps.

The portable Godot 4.7.2 executables and matching Windows and Android debug templates are under `.toolchain/godot-4.7.2-stable`. Android APK export uses a configured JDK, Android SDK and signing identity. Keep signing credentials with their authorized owner. Blender 5.3 remains an installed authoring tool.

For shared workflow updates, review and adopt a specific sibling commit. For asset updates, prepare the new pack, check its manifest and materialize the new version inside the game. Review game-specific changes before updating the lock. The existing Aamchi publication route is epyc24 → Oracle → GitHub.

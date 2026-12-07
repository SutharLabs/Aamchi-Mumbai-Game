# Development updates

Use this guide for daily models, shared asset adoption, and workflow changes. Start in the relocated Aamchi checkout. The [workspace setup guide](workspace_setup_guide.md) covers engine setup and the Windows build. The [dependency lock](../game-dependencies.lock.json) records the shared revisions and local input hashes used by the game.

| Change | Owning checkout |
| --- | --- |
| Ranwar layout, landmark façade, character, mission-specific vehicle, or game placement | Aamchi-Mumbai-Game |
| Portable prop, material, or kit with standalone distribution rights | GameDevAssets |
| Repeatable technique for layout, import, playtest, or build verification | GameDevWorkflow |

## Update a game-owned model

1. Keep the editable master or generator, dated references, and exported runtime asset together by asset ID. Record scale, axes, pivots, slots, colliders, and any separately moving parts. Study references and third-party rights follow the [source ledger](THIRD_PARTY.md).
2. Iterate in the game where the model will be used. For example, check a façade from the pavement and from a vehicle. Exercise a door, curb, or gate in motion when it affects access. Test a drivable or walkable vehicle through normal boarding, driving, and exit.
3. Re-export the changed source and use the owning importer. Aamchi reads many vehicle and reusable-model exports from `assets/generated/` and imports native assets into `/Game/ModelLibrary/`. Godot’s shared street props use `res://world/props/`. Map layout and collision changes follow the [Ranwar exchange workflow](../unreal/ContentSource/RANWAR_STREET.md).
4. Keep the last accepted source and exports available while testing the candidate. Record the exact exported and staged bytes when the change is accepted. Update the game-owned input manifest and its lock digest for affected build inputs.

## Adopt a versioned asset pack

1. Choose an exact version from the sibling GameDevAssets checkout. Check the catalog, the ZIP’s SHA-256, and the pack’s manifest, license, and notices before staging.
2. Keep the verified ZIP in `builds/local/dependencies/`. Record the pack ID, version, source commit, ZIP path and hash, and the mapping from each pack member to its local game path and SHA-256. Keep the license and attribution with the adopted asset.
3. Stage the selected files at the paths Aamchi already uses. Preserve imported pivots and references when replacing a model. The Urban Street Props pack uses `prototype/world/props/` for the shutter, framed water tank, and condenser pair.
4. Reimport and test the affected gameplay view or route. Keep the adopted pack revision and local hashes with the tested game change. For rollback, restore the previous pack, its materialized files, the associated lock and native import, then repeat the affected check.

When a game-owned model becomes useful across projects, send its reviewed portable export, editable source where licensed, and provenance to GameDevAssets. Keep Aamchi’s placement, mission setup, and engine-specific imports in this game.

## Download and test an owned Fab asset

1. Sign in to the Epic account that holds the asset. For Unreal packages, open **Epic Games Launcher → Unreal Engine → Library → Fab Library**. Search by the exact pack name and publisher. Choose **Add to Project** for a content pack or **Create Project** for a full sample. For FBX, GLB, or other exchange files, choose the format under **My Library** on Fab. [Fab download instructions](https://dev.epicgames.com/documentation/fab/purchasing-and-downloading-assets-in-fab)
2. Send native content to the separate UE 5.8 intake project, `C:/Suresh/Software/FabRanwarIntake/FabRanwarIntake.uproject`, when the Launcher lists a compatible release. Keep the original downloads in approved private storage. For the Bandra coast comparison, start with **Water Materials** by tharlevfx. The next material candidates are **Advanced Glass Material Pack** by UB and **Fabric Material Pack** by JulioSillet. [Water Materials](https://www.fab.com/listings/063155ea-d9d2-4f29-b09f-33270b0bc861) · [Advanced Glass](https://www.fab.com/listings/aa73c72c-0eb9-4745-88ff-34e82e32551d) · [Fabric Material Pack](https://www.fab.com/listings/56541b76-497a-4b76-b497-0016761b98ef)
3. Record the listing URL, version or acquisition date, license, intake project path and asset path inside Unreal, and the exact file hashes. Test one representative asset in the intake project. Unreal's **Migrate** command can copy an approved native asset with its dependencies. Review the dependency list before moving it into the game.
4. Put reusable files in GameDevAssets when their license permits standalone redistribution. Keep Fab Standard source packages in approved private storage. Aamchi records their approved in-game use, source, and applicable terms in the [source ledger](THIRD_PARTY.md). Use the [shared intake procedure](https://github.com/SutharLabs/GameDevWorkflow/blob/main/docs/workflows/ASSET_INTAKE.md) for the reusable method after that guide is published. [Fab license](https://www.fab.com/eula)
5. Apply the candidate to one known scene in Aamchi. For water, compare matching Bandstand shots with the same time and weather. For materials, inspect the surface from the gameplay camera. Capture a Windows DX11 frame-time sample before increasing the number of placements. Keep the previously accepted pins and staged assets for rollback.

## Share or adopt a workflow update

1. Put exact Ranwar measurements, route IDs, commands, and captures in the game handoff and owning area record.
2. When a lesson applies across games, write the general method in GameDevWorkflow’s owning guide. Prove any new command with a neutral sample and record the exact shared commit.
3. Review what changes for Aamchi before updating the workflow pin. Keep engine versions, scene paths, game data, and acceptance criteria with Aamchi. Shared documentation changes can be adopted independently of an asset pack upgrade.
4. If an adopted workflow tool causes a regression, return to the previous pinned revision and repeat the check that exposed the issue.

## Verify and hand off the build

Use a focused editor or gameplay check for daily iteration. For Windows validation, run the command from the Aamchi game root that matches the change.

| Change | Existing Windows command |
| --- | --- |
| Check required staged inputs and the planned build | `powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -Plan -SmokeTest` |
| Test a normal package using the staged native maps | `powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -SmokeTest` |
| Regenerate native maps from the prepared legacy and v1 exchanges | `powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -RefreshMap -SmokeTest` |
| Recheck the full cook using the staged native maps | `powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -FullCook -SmokeTest` |

Record the game revision and local edits, the asset and map hashes, the workflow revision used, the test route and conditions, and the resulting `BuildReceipt.json`. Preserve the previous accepted package through verification. Use the [game build guide](BUILD_WORKFLOW.md) for platform results and the release procedure.

Use the [patch guide](PATCH_GUIDE.md) when handing off or restoring a branch patch ZIP.

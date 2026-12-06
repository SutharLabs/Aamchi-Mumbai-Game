# Aamchi Mumbai Game workflows

Open the Aamchi Mumbai Game checkout at `C:/Suresh/Software/Labs_Apks/Aamchi-Mumbai-Game` and start with [AGENTS.md](../../AGENTS.md). Use the table to load the workflow for the task. A request that crosses engines, assets or delivery steps may use several workflows.

| Task | Workflow | Expected handoff |
| --- | --- | --- |
| Restore changes from a local source patch | [Patch archive workflow](GIT_AND_RELEASE.md#create-a-local-patch-archive) | Base commit, game-only build proof, independent workflow and supporting archives, and verified checksums |
| Review changes, commit, sync, push or release | [Git and release](GIT_AND_RELEASE.md) | Reviewed changes, commit or tag when requested, and verified remote or package status |
| Create a production asset and hand it to someone who can review it without the game | [Asset creation and independent review](ASSET_CREATION.md) | Editable source, portable exchange, rights receipt and a clean Blender or Unreal review |
| Turn a style sheet into a playable character or equip gear by story stage | [Character, wardrobe and equipment](CHARACTER_ASSET_PIPELINE.md) | Bound character with movement evidence, compatible fit and attachment guide, and reviewed equipment variants |
| Build a realistic present-day Mumbai street, façade or landmark kit | [Environment asset pipeline](ENVIRONMENT_ASSET_PIPELINE.md) | Measured reference packet, reusable modules, assembled proof and separate collision and cost checks |
| Learn or apply UVs, baking, PBR, trims, decals or material wear | [Texture workshop](TEXTURE_WORKSHOP.md) | Source maps and channel assignments, detail and gameplay-distance checks, and matched Blender and Unreal views |
| Author or regenerate a model in Blender | [Blender](BLENDER.md) | Editable source or generator, exchange files, and technical checks |
| Import, port or package in Unreal | [Unreal](UNREAL.md) | Identified engine build, import evidence, and an in-game or packaged check |
| Change controls, driving, missions, NPCs or world rules | [Gameplay](GAMEPLAY.md) | A reproducible route with expected outcomes, progression checks and engine status |
| Capture a playtest, trailer shot or behind-the-scenes demo | [Gameplay demo capture](DEMO_CAPTURE.md) | Media with the build, route, settings and capture method recorded |
| Design characters, vehicles, buildings or props | [In-game asset design](ASSET_DESIGN.md) | Reference and rights record, source asset, and gameplay-camera review |
| Change the title, menus, HUD, map or touch controls | [In-game UI design](UI_DESIGN.md) | Screens and input-flow checks for each affected engine |
| Write or check Hindi and Marathi signs, menus, and map labels | [Hindi and Marathi text](LOCALIZED_TEXT.md) | Approved wording, shaped lettering, and comparison in the packaged game |
| Reproduce a defect or verify a build, device or phase gate | [Playtest and acceptance](PLAYTEST.md) | Clear observations tied to the exact build and test conditions |
| Integrate animation, VFX, audio, UI or a level change and compare it in the game | [Native gameplay integration and review](NATIVE_GAMEPLAY_REVIEW.md) | Event and lifecycle contracts, comparable native captures, and a repeatable handoff |

## Before changing files

1. Check the repository, branch, revision and pending changes. Keep other work intact and assign disjoint files if several agents work in parallel. [Agent ownership](../AGENT_WORKFLOW.md#team-shape-and-ownership)
2. Use the [project record](../PROJECT_RECORD.md) for current decisions, the [development specification](../OPEN_WORLD_GAME_SPEC.md) for requirements, and the [phase tracker](../PHASE_PROGRESS.md) for verified status. Check the owning code or current build when a dated entry could have changed.
3. Pick the relevant workflow and define what the player, build or asset reviewer should be able to verify. Use the existing scripts and source layouts linked in the workflow.

## Combine workflows for the requested outcome

MotionGraphics routes each project to a named recipe and keeps shared steps in their owning documentation. For game work, use the relevant guides in order and return to the same source for commands and acceptance criteria. A short fix can use the affected steps directly. A larger update benefits from an explicit baseline and a representative proof before expanding it. [MotionGraphics named workflows](../../../../MotionGraphics/workflows/README.md) · [MotionGraphics production quality](../../../../MotionGraphics/.github/skills/video-launcher/references/production-quality.md)

| Request | Read in order | First useful proof |
| --- | --- | --- |
| Turn Omkar or Ira into a better in-game model | Asset creation → Character and equipment → Texture workshop → Unreal if in scope → Playtest | Watch the rig and wardrobe through a handover, run or seat contact in a clean preview, then confirm the result at the gameplay camera |
| Replace a street corner or shopfront | Asset creation → Environment → Texture workshop → Unreal if in scope → Playtest | Assemble one representative corner with correct seams and clearance. Check the material strip close and at gameplay scale before producing more bays. |
| Fix a parcel handover or mission reward | Gameplay → Playtest → Unreal if in scope | Start from a known quest stage, perform the handover, then reload and verify the objective and balance |
| Improve the menu or HUD | UI design → Playtest | Show the busy screen with long dialogue or labels, exercise navigation, and verify the setting after restart |
| Repair a blank Windows build | Unreal → Playtest | Compare the receipt and launch the affected package from a clean profile through the point where the screen blanks |
| Make a gameplay video | Demo capture → Playtest | Record one short take of the hardest shot with the intended audio and final framing before recording the full route |
| Commit, sync or release a completed change | Git and release → the relevant engine and Playtest guides | Verify the exact staged source and tested build identity before transfer or publication |
| Build a new area or change its layout | Reference packet → [Greybox lock](GREYBOX_LOCK.md) → Gameplay → Playtest | Walk and drive the flat, measured blockout with mission beats in place, then sign the lock |
| Recreate another part of the map from references with agents (stitched map, typology, greybox, layers L1–L5, entrances and gates, review) | [Area recreation](AREA_RECREATION.md) with its [prompts](area-recreation/PROMPTS.md) | Rerun the L0 greybox, the stacked L5 renders and the review report for the new area, with the layout delta at 0 |
| Check or update the status of areas across Greater Mumbai | [Mumbai development map](city-map/CITY_MAP.md) | A dated registry entry and refreshed city map and Bandra inset |
| Update or roll back the active Ranwar v1 area | [Area replacement and recovery](REPLACE_AREA_MODEL.md#current-v1-entry-and-recovery) → [Playtest](PLAYTEST.md) | Matched source, package and route proof, with the accepted build available for recovery |
| Start an art pass on an area | [Greybox lock](GREYBOX_LOCK.md) (must be signed) → Asset creation → Environment → Texture workshop → Unreal if in scope → Playtest | Add one layer and compare matched frames and frame time with the greybox baseline |

## Keep one home for each decision

| Information | Owning location |
| --- | --- |
| Requirements, scope and open decisions | [Project record](../PROJECT_RECORD.md) and [development specification](../OPEN_WORLD_GAME_SPEC.md) |
| Implementation, engine pins and build commands | Owning source and [build workflow](../BUILD_WORKFLOW.md) |
| Current route, data and model exchange | [Godot playtest guide](../../prototype/README.md) and [Unreal Ranwar exchange](../../unreal/ContentSource/RANWAR_STREET.md) |
| Agents, skills, editor MCP servers and their provenance | [Agent tooling](AGENT_TOOLING.md) |
| Art direction, accepted assets and their rights | [Asset production plan](../ASSET_PRODUCTION_PLAN.md), [reference register](../../assets/references/REFERENCE_REGISTER.md) and [third-party ledger](../THIRD_PARTY.md) |
| Current acceptance and remaining checks | [Phase tracker](../PHASE_PROGRESS.md) |
| Night worker options and live status | [Overnight runbook](../OVERNIGHT_MODELING.md) and [overnight handoff](../OVERNIGHT_HANDOFF.md), followed by a current status check when operating the queue |
| Brand and capture art | [Brand guide](../BRAND.md) and [YouTube source assets](../../assets/yt/README.md) |

When a command or decision changes, update its owner and repair the affected links. Keep dated results as evidence for their original build and test conditions. Read the live worktree, build receipt, process state or worker log before presenting an older observation as current.

## Handoff between chats

Record enough detail for another chat to repeat the result. Include the branch or commit, any local changes included in the build, affected engines, files changed, and the exact verification command or playtest route. Link the log, capture, receipt or asset source where it lives. List unresolved checks with the reason they remain open. Record durable acceptance evidence in [PHASE_PROGRESS.md](../PHASE_PROGRESS.md) or the relevant asset ledger. Use the [overnight handoff](../OVERNIGHT_HANDOFF.md) for modeling queue state.

Use this short record when the task spans several chats, agents, machines or builds. Fill only the fields that apply.

```text
Request and user decisions
Workspace, branch and full source commit
Local changes included in the tested build
Engines, device and mode affected
Owned files or asset IDs and other pending work to preserve
Start state, inputs, route, expected result
Commands run, settings, output and evidence paths
Observed result, test host and evidence boundaries
Outstanding checks or defects and the next dependent action
Remote job or publishing state, when used
```

For a remote job, include the node, job or output ID, source/input revision, latest log time and confirmed process or exit state. For moving visuals, include which section was watched and its playback or capture settings. Use the recorded exact package or source when continuing. [MotionGraphics evidence practices](../../../../MotionGraphics/.github/skills/video-launcher/references/production-quality.md#separate-technical-completion-from-visual-acceptance)

## Keep the guides local

`docs/workflows/` is excluded in this checkout through `.git/info/exclude`. Follow the user's instruction to leave the guides and the associated routing edits in `AGENTS.md`, `README.md` and `docs/AGENT_WORKFLOW.md` out of commits. The routing files already exist in Git, so review their staged hunks if a source change also touches them. [Commit workflow](GIT_AND_RELEASE.md#prepare-a-commit)

## MotionGraphics references

These references live in the sibling MotionGraphics workspace. Use the game owners above for game settings, release rules and queue commands. If the task includes producing or editing a film in MotionGraphics, open that workspace and follow its own instructions for the channel, style, approvals, source rights and local media generation.

For the six linked production tutorials, use the [timestamped tutorial study](ASSET_TUTORIAL_STUDY.md). It records the source examples and how the game adapts them into its own workflow.

| Reference | Applied to the game workflows |
| --- | --- |
| [MotionGraphics workspace instructions](../../../../MotionGraphics/AGENTS.md) · [Always-on rules](../../../../MotionGraphics/.github/copilot-instructions.md) | One home per item, clear task routing, deterministic review inputs and artifact ownership |
| [Named workflows](../../../../MotionGraphics/workflows/README.md) · [Video launcher](../../../../MotionGraphics/.github/skills/video-launcher/SKILL.md) | Ordered task recipes, small briefs, shotlists and handoffs |
| [Production quality](../../../../MotionGraphics/.github/skills/video-launcher/references/production-quality.md) · [Reference remake](../../../../MotionGraphics/.github/skills/video-launcher/references/reference-remake.md) | Early proof of the hardest case, rights and provenance, comparable snapshots and actual motion review |
| [Studio 3D](../../../../MotionGraphics/.github/skills/studio-3d-explainer/SKILL.md) · [Remote rendering](../../../../MotionGraphics/.github/skills/remote-render/SKILL.md) | Scene-scale imports, contacts and pivots, short representative proofs, detached job monitoring |
| [Render quality](../../../../MotionGraphics/.github/skills/video-launcher/references/render-quality.md) · [Shorts layout](../../../../MotionGraphics/.github/skills/video-launcher/references/shorts-layout.md) · [Output map](../../../../MotionGraphics/.github/skills/video-launcher/references/outputs.md) | Finish and encoded review, framing at playback size, named outputs and retained source takes |
| [Commercial use](../../../../MotionGraphics/docs/COMMERCIAL-USE.md) | Per-file attribution, approved-use boundaries and a durable source record |

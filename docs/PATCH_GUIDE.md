# Aamchi Mumbai Game patch guide

Use a branch patch ZIP to transfer or recover an Aamchi development snapshot. The ZIP contains a Git bundle for source changes and the staged files identified in its manifest. The Windows development patch includes the pinned game-owned inputs, prepared Ranwar exchanges, and the staged shared asset pack. Apply it by itself to restore those inputs.

## Apply a patch ZIP

1. Keep the ZIP outside the receiving checkout. Read `PATCH-INSTRUCTIONS.md` or `PATCH_MANIFEST.json` inside the archive for the full base and snapshot commits. Use a clean Aamchi checkout at that exact base. For a fresh recovery checkout, install Git LFS and set `$env:GIT_LFS_SKIP_SMUDGE = '1'` before checking out the base. The patch hydrates the locked Ranwar map file.
2. From the ZIP directory, set the two example values below. Compare the displayed SHA-256 with the entry for that filename in the accompanying `SHA256SUMS.txt`. Confirm the checkout reports no changes and its HEAD equals the full base commit.

```powershell
$patchZip = 'Aamchi-Mumbai-Game-BASE-patch.zip'
$targetRepo = 'C:/path/to/Aamchi-Mumbai-Game'
Get-FileHash -Algorithm SHA256 -LiteralPath $patchZip
git -C $targetRepo status --porcelain
git -C $targetRepo rev-parse HEAD
```

3. Extract the helper from the verified archive. Run `--check` before applying. Resolve any reported checkout or file conflicts in a separate recovery checkout before continuing.

```powershell
tar -xf $patchZip apply_patch.py
if ($LASTEXITCODE -ne 0) { throw 'Could not extract the patch helper.' }
python apply_patch.py $patchZip --repo $targetRepo --check
if ($LASTEXITCODE -ne 0) { throw 'Patch preflight failed.' }
python apply_patch.py $patchZip --repo $targetRepo
```

The installer fast-forwards Git, applies tracked deletions, and verifies the staged files. After applying, confirm HEAD is the full snapshot commit and `git status --porcelain` is empty. `SOURCE-CHANGES.tsv` records additions, modifications, and deletions. `LOCAL-WORKTREE-EDITS.tsv` records the edits captured after the original branch HEAD.

## Verify the restored Windows inputs

From the restored game root, run the normal build preflight with the installed Unreal and Windows development toolchain. Run the map-refresh preflight when the handoff covers the Ranwar exchange inputs.

```powershell
powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -Plan -SmokeTest
powershell -NoProfile -File .\unreal\Tools\make-dev.ps1 -RefreshMap -Plan -SmokeTest
```

With the build plan verified, use the matching command in [Development updates](DEVELOPMENT_UPDATES.md#verify-and-hand-off-the-build) to cook a Windows build and run packaged gameplay validation. See the [workspace setup guide](workspace_setup_guide.md) for the toolchain and build receipt location.

## Prepare the next patch ZIP

1. Record the intended receiving base, branch, and HEAD. Review the commits since that base and the staged, unstaged, and untracked edits. Capture the approved edits in a snapshot commit made in a disposable checkout.
2. Package the Git bundle against the exact base with the manifest, source and working-edit inventories, application instructions, and helper. Include the staged inputs covered by the [game dependency lock](../game-dependencies.lock.json). Check the lock and its referenced manifest against the bytes before packaging. Keep optional authoring files and review captures in their own handoff when needed.
3. Record the ZIP's SHA-256 and apply it to a fresh checkout at the base. Verify the snapshot, changed paths, and locked files, then run the relevant Windows check from the restored game root. Use the [Git publishing procedure](AGENT_WORKFLOW.md#git-commit-synchronization-and-publishing) when promoting a reviewed snapshot.

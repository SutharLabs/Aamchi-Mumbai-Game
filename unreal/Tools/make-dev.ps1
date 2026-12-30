#requires -Version 5.1
[CmdletBinding()]
param(
    [string]$EngineRoot,
    [switch]$RefreshMap,
    [switch]$RefreshLicensedK7,
    [switch]$RefreshLicensedThar,
    [switch]$FullCook,
    [switch]$SmokeTest,
    [ValidateRange(30, 600)]
    [int]$SmokeTimeoutSeconds = 90,
    [switch]$Plan,
    [ValidatePattern('\A[a-z][a-z0-9-]{0,63}\z')]
    [string]$VerificationName,
    [ValidatePattern('\A[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*)?\z')]
    [ValidateLength(5, 50)]
    [string]$ReleaseVersion,
    [switch]$IterativeCook,
    [switch]$PreviewInstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Resolve-EngineRoot {
    param([string]$RequestedRoot)

    if ($RequestedRoot) { return (Get-Item -LiteralPath $RequestedRoot).FullName }
    if ($env:AMG_UE_INSTALL) { return (Get-Item -LiteralPath $env:AMG_UE_INSTALL).FullName }

    $manifestPath = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
    if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
        $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        foreach ($installation in $manifest.InstallationList) {
            if ($installation.AppName -eq 'UE_5.8' -and
                (Test-Path -LiteralPath $installation.InstallLocation -PathType Container)) {
                return (Get-Item -LiteralPath $installation.InstallLocation).FullName
            }
        }
    }

    $programFiles = if ($env:ProgramW6432) { $env:ProgramW6432 } else { $env:ProgramFiles }
    $defaultRoot = Join-Path $programFiles 'Epic Games\UE_5.8'
    if (Test-Path -LiteralPath $defaultRoot -PathType Container) { return $defaultRoot }
    throw 'Unreal Engine 5.8 for Windows was not found. Install it in the Epic Games Launcher, then use -EngineRoot or set AMG_UE_INSTALL if needed.'
}

function Assert-PlainPath {
    param([string]$Path)

    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($null -ne $item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Cannot use the reparse point at $Path for build data."
    }
}

function Restore-GeneratedAndroidDefaults {
    param([string]$Path, [byte[]]$Before)

    Assert-PlainPath $Path
    $heading = '[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]'
    $beforeText = [Text.Encoding]::UTF8.GetString($Before).TrimStart([char]0xFEFF)
    if ($beforeText.Contains($heading)) { return }
    $afterText = [IO.File]::ReadAllText($Path)
    $index = $afterText.IndexOf($heading, [StringComparison]::Ordinal)
    if ($index -lt 0 -or $afterText.Substring(0, $index).TrimEnd() -cne $beforeText.TrimEnd()) { return }
    $expectedDefaults = @(
        'bEnablePlugin=True', 'bAllowNetworkConnection=True', 'bIncludeInShipping=False',
        'bAllowExternalStartInShipping=False', 'bCompileAFSProject=False', 'bUseCompression=False',
        'bLogFiles=False', 'bReportStats=False', 'ConnectionType=USBOnly',
        'bUseManualIPAddress=False', 'ManualIPAddress='
    )
    $settings = @($afterText.Substring($index + $heading.Length) -split '\r?\n' | Where-Object { $_ })
    $generatedToken = @($settings | Where-Object { $_ -match '^SecurityToken=[0-9a-f]{32}$' })
    if ($settings.Count -ne $expectedDefaults.Count + 1 -or $generatedToken.Count -ne 1) { return }
    foreach ($expected in $expectedDefaults) {
        if ($expected -cnotin $settings) { return }
    }
    [IO.File]::WriteAllBytes($Path, $Before)
}

function Test-NonemptyFile {
    param([string]$Path)

    $item = Get-Item -LiteralPath $Path -ErrorAction SilentlyContinue
    return ($item -is [IO.FileInfo] -and $item.Length -gt 0)
}

function Get-Sha256FileDigest {
    param([string]$Path)

    $digest = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($Path)
        try {
            return [BitConverter]::ToString($digest.ComputeHash($stream)).Replace('-', '')
        } finally {
            $stream.Dispose()
        }
    } finally {
        $digest.Dispose()
    }
}

function Remove-BuildDirectory {
    param([string]$Path, [string]$ExpectedParent)

    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($null -eq $item) { return }
    if ($item -isnot [IO.DirectoryInfo] -or $item.Parent.FullName -ne $ExpectedParent) {
        throw "Cannot clean $Path outside its expected parent directory."
    }
    Assert-PlainPath $item.FullName
    # Directory.Delete removes nested directory links without following their targets.
    [IO.Directory]::Delete($item.FullName, $true)
}

function Invoke-UnrealTool {
    param([string]$Tool, [string[]]$Arguments)

    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$([IO.Path]::GetFileName($Tool)) exited with code $LASTEXITCODE."
    }
}

function Assert-GameClosed {
    param([string]$Package)

    $runningGame = Get-Process -Name 'AamchiMumbaiUnreal*' -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and $_.Path.StartsWith("$Package\", [StringComparison]::OrdinalIgnoreCase) } |
        Select-Object -First 1
    if ($runningGame) { throw "Close the running development build before replacing $Package" }
}

function Get-ProfileItem {
    param([string]$Path, [switch]$Directory)

    try {
        $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    } catch [System.Management.Automation.ItemNotFoundException] {
        return $null
    }
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        ($item -is [IO.DirectoryInfo]) -ne $Directory.IsPresent) {
        throw "Unexpected item at the packaged player profile path $Path"
    }
    return $item
}

function Copy-DevelopmentProfile {
    param([string]$PriorWindows, [string]$StagedWindows)

    $saved = 'AamchiMumbaiUnreal\Saved'
    $saves = "$saved\SaveGames"
    $preferences = "$saved\Config\Windows\GameUserSettings.ini"
    # Check each ancestor before reading or writing paths below it.
    foreach ($relativeDirectory in @('', 'AamchiMumbaiUnreal', $saved, $saves, "$saved\Config", "$saved\Config\Windows")) {
        foreach ($package in @($PriorWindows, $StagedWindows)) {
            $profileDirectory = if ($relativeDirectory) { Join-Path $package $relativeDirectory } else { $package }
            $null = Get-ProfileItem $profileDirectory -Directory
        }
    }

    $files = @($preferences)
    $saveDirectory = Join-Path $PriorWindows $saves
    if (Get-ProfileItem $saveDirectory -Directory) {
        $files += Get-ChildItem -LiteralPath $saveDirectory -File -Filter '*.sav' -Force -ErrorAction Stop |
            ForEach-Object { Join-Path $saves $_.Name }
    }
    foreach ($relativeFile in $files) {
        $source = Get-ProfileItem (Join-Path $PriorWindows $relativeFile)
        if ($null -eq $source) { continue }
        $destination = Join-Path $StagedWindows $relativeFile
        if (Get-ProfileItem $destination) { [IO.File]::Delete($destination) }
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destination)) | Out-Null
        [IO.File]::Copy($source.FullName, $destination)
    }
}

function Move-WindowsPayload {
    param([string]$Source, [string]$Destination)

    for ($attempt = 0; $attempt -lt 8; $attempt++) {
        try {
            [IO.Directory]::Move($Source, $Destination)
            return
        } catch {
            if ($attempt -eq 7 -or -not [IO.Directory]::Exists($Source) -or [IO.Directory]::Exists($Destination)) {
                throw
            }
            # Windows indexing or process teardown can retain a short-lived handle.
            Start-Sleep -Milliseconds (250 * ($attempt + 1))
        }
    }
}

function Invoke-StagedSmokeTest {
    param([string]$Executable, [string]$UserDir, [string]$Log, [int]$TimeoutSeconds,
        [switch]$IncludeFleet, [switch]$IncludeK7Boarding, [switch]$IncludeVestibuleDoors)

    [IO.Directory]::CreateDirectory($UserDir) | Out-Null
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $Executable
    $info.WorkingDirectory = $UserDir
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $reportDir = Join-Path $UserDir 'automation-report'
    if (Test-Path -LiteralPath $reportDir) { Remove-Item -LiteralPath $reportDir -Recurse -Force }
    [IO.Directory]::CreateDirectory($reportDir) | Out-Null
    $requiredTests = @('AamchiMumbai.Ranwar.Playable', 'AamchiMumbai.Ranwar.CollisionContainment',
        'AamchiMumbai.Ranwar.VehicleAudio', 'AamchiMumbai.Ranwar.RoadDust')
    if ($IncludeFleet) {
        $requiredTests += @('AamchiMumbai.Ranwar.LicensedRoadside', 'AamchiMumbai.Ranwar.VehicleRoadDynamics')
    }
    if ($IncludeK7Boarding) { $requiredTests += 'AamchiMumbai.Ranwar.K7Boarding' }
    if ($IncludeVestibuleDoors) { $requiredTests += 'AamchiMumbai.Ranwar.VestibuleDoors' }
    $info.Arguments = '-unattended -NullRHI -nosound -NoSplash -UseFixedTimeStep -FPS=30 -RanwarV1Smoke -RanwarLedgerSmoke -UserDir="' + $UserDir + '" -abslog="' + $Log + '" ' +
        '-ReportExportPath="' + $reportDir + '" -ExecCmds="Automation RunTests ' + ($requiredTests -join '+') +
        '" -TestExit="Automation Test Queue Empty"'
    $process = [Diagnostics.Process]::Start($info)
    try {
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
            $process.Kill()
            if (-not $process.WaitForExit(5000)) { throw "Timed out closing the staged test process. See $Log" }
            throw "The staged gameplay test timed out after $TimeoutSeconds seconds. See $Log"
        }
        $reportJson = Join-Path $reportDir 'index.json'
        $verifiedViaJson = $false
        if (Test-NonemptyFile $reportJson) {
            $rep = Get-Content -LiteralPath $reportJson -Raw | ConvertFrom-Json
            $byPath = @{}
            foreach ($t in $rep.tests) { $byPath[$t.fullTestPath] = $t }
            foreach ($req in $requiredTests) {
                if (-not $byPath.ContainsKey($req) -or $byPath[$req].state -ne 'Success' -or $byPath[$req].errors -gt 0) {
                    throw "Structured automation report failed for $req. See $reportJson and $Log"
                }
            }
            $verifiedViaJson = $true
        }
        if ($process.ExitCode -ne 0 -or -not (Test-NonemptyFile $Log)) {
            throw "The staged gameplay/collision test failed. See $Log"
        }
        if (-not $verifiedViaJson) {
            foreach ($req in $requiredTests) {
                $name = $req.Split('.')[-1]
                $marker = "Result={Success} Name={$name} Path={$req}"
                if (-not (Select-String -LiteralPath $Log -Pattern $marker -SimpleMatch -Quiet)) {
                    throw "The staged gameplay test failed for $req. See $Log"
                }
            }
        }
    } finally {
        $process.Dispose()
    }
}

if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw 'Run this packaging script on a Windows host.'
}
if ($PreviewInstall -and (-not $VerificationName -or $ReleaseVersion)) {
    throw 'PreviewInstall requires a VerificationName and uses a Development build.'
}
if ($FullCook -and $IterativeCook) { throw 'Use either FullCook or IterativeCook.' }
if ($ReleaseVersion -and $VerificationName) { throw 'Use either VerificationName or ReleaseVersion.' }
if ($ReleaseVersion -and $IterativeCook) { throw 'Shipping packages require a full cook.' }

$root = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$engine = Resolve-EngineRoot $EngineRoot
foreach ($path in @($root, $engine)) {
    # Epic's .bat files forward arguments through cmd.exe.
    if ($path -match '[%!"&^|<>\r\n]') {
        throw "Unreal batch tools cannot safely forward the path $path"
    }
}
$project = Join-Path $root 'unreal\AamchiMumbaiUnreal.uproject'
$versionPath = Join-Path $engine 'Engine\Build\Build.version'
$builder = Join-Path $engine 'Engine\Build\BatchFiles\Build.bat'
$runUat = Join-Path $engine 'Engine\Build\BatchFiles\RunUAT.bat'
$editor = Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
foreach ($path in @($project, $versionPath, $builder, $runUat, $editor)) {
    if (-not (Test-NonemptyFile $path)) { throw "Windows packaging requires the missing file $path" }
}
$version = Get-Content -LiteralPath $versionPath -Raw | ConvertFrom-Json
$versionText = '{0}.{1}.{2}' -f $version.MajorVersion, $version.MinorVersion, $version.PatchVersion
if ($version.MajorVersion -ne 5 -or $version.MinorVersion -ne 8) {
    throw "Ranwar requires Unreal Engine 5.8.x. Found $versionText at $engine"
}
Write-Host "Using Unreal Engine $versionText at $engine"

$builds = Join-Path $root 'builds'
$local = Join-Path $builds 'local'
$work = Join-Path $local 'unreal-work'
$logs = Join-Path $work 'logs'
$uatLogs = Join-Path $logs 'uat'
$incoming = Join-Path $work 'staging'
$previous = Join-Path $work 'previous-windows'
$legacyWorkPrevious = Join-Path $work 'previous-package'
$legacyPrevious = Join-Path $local '.unreal-windows.previous'
$ranwarBackup = Join-Path $work 'previous-ranwar'
$smokeProfile = Join-Path $work 'smoke-profile'
$configuration = 'Development'
$outputParent = $local
$releaseRoot = Join-Path $builds 'release'
if ($PreviewInstall) {
    Write-Warning 'PreviewInstall is accepted for compatibility. All Development builds use builds/local/unreal-windows/Windows.'
}
if ($ReleaseVersion) {
    if ($SmokeTest) { throw 'The packaged automation suite is available only in Development builds.' }
    $configuration = 'Shipping'
    $outputParent = Join-Path $releaseRoot $ReleaseVersion
}
$output = Join-Path $outputParent 'unreal-windows'
$separateInstall = [bool]$ReleaseVersion
$lockPath = Join-Path $local '.unreal-windows.lock'
$unrealProject = Join-Path $root 'unreal'
$content = Join-Path $unrealProject 'Content'
$ranwar = Join-Path $content 'Ranwar'
$seaLinkMaterial = Join-Path $content 'ModelLibrary\RanwarNightLighting\M_RanwarSeaLinkNight.uasset'
$waterMaterial = 'V1\BandraOpenWater.uasset'
$waterInstaller = Join-Path $PSScriptRoot 'install_bandra_water.py'
$waterReceipt = Join-Path $local 'bandra-water-installed.txt'
$exchange = Join-Path $local 'unreal-ranwar'
$v1Exchange = Join-Path $local 'unreal-ranwar-v1'
$v1Tiles = Join-Path $root 'prototype\world\areas\ranwar_v1\ranwar-v1.glb'
$curbsideLayout = Join-Path $root 'prototype\world\areas\ranwar_v1\parking.json'
$curbsideInstaller = Join-Path $PSScriptRoot 'install_ranwar_curbside_fleet.py'
$curbsideReceipt = Join-Path $local 'ranwar-curbside-installed.txt'
$activaSource = Join-Path $root 'assets\generated\mumbai-honda-activa-6g\MumbaiHondaActiva6G.glb'
$activaDashboard = Join-Path $root 'assets\generated\mumbai-honda-activa-6g\activa_6g_instruments.json'
$vehicleImporter = Join-Path $PSScriptRoot 'import_ranwar_vehicles.py'
$activaPartBuilder = Join-Path $PSScriptRoot 'build_activa_6g_visuals.py'
$activaProfile = 'Vehicles\Activa6GProfile.uasset'
$activaReceipt = Join-Path $exchange 'vehicles\activa-6g\installed.json'
$fleetSource = Join-Path $root 'assets\generated\licensed-ranwar-vehicles'
$fleetProfile = 'Vehicles\Licensed\VehicleFleet.uasset'
$fleetReceipt = Join-Path $local 'licensed-fleet-installed.json'
$intakeImporter = Join-Path $PSScriptRoot 'import_indian_vehicle_intake.py'
$intakePlacement = Join-Path $PSScriptRoot 'create_ranwar_v1_level.py'
$intakeReceipt = Join-Path $local 'indian-vehicle-intake-installed.json'
$intakePlacementReceipt = Join-Path $local 'indian-vehicle-placement-installed.txt'
$intakeAssets = @(
    'Ranwar\Vehicles\Licensed\chetak_classic_v001\Profile.uasset'
    'Ranwar\Vehicles\TevyDeliveryScooter\Profile.uasset'
    'ModelLibrary\MintTealHatchback\MintTealHatchbackBody.uasset'
    'ModelLibrary\MintTealHatchback\MintTealHatchbackWheel.uasset'
)
$launchExe = 'AamchiMumbaiUnreal.exe'
$vehicleNames = @('Hatchback', 'Rickshaw', 'Motorcycle', 'Scooter')
$arrivalNames = @('BestBus', 'AnjaliKurta', 'Pedestrian', 'Farah', 'Nitin', 'Leena', 'Iqbal', 'Ravi', 'Kavita')
$contactNames = @('Ravi', 'Kavita')
$generatedAssets = @('RanwarStreet.umap', 'UI\TitleBackdrop.uasset', 'UI\TitleMark.uasset') + @(
    @('Omkar', 'OmkarIdle', 'OmkarWalk', 'OmkarRun') | ForEach-Object { "Characters\Omkar\$_.uasset" }
) + @($vehicleNames | ForEach-Object { "Vehicles\$_.uasset" }) + @(
    $arrivalNames | ForEach-Object { "Arrival\$_.uasset" }
) + @(
    $contactNames | ForEach-Object {
        $contact = $_
        @($contact, "${contact}Breath", "${contact}Gesture") | ForEach-Object { "Characters\Contacts\$contact\$_.uasset" }
    }
)
$exchangeFiles = @('ranwar-level.json', 'omkar.glb') + @(
    $vehicleNames | ForEach-Object { "vehicles\$_.glb" }
) + @($arrivalNames | ForEach-Object { "arrival\$_.glb" }) + @($contactNames | ForEach-Object { "contacts\$_.glb" })

foreach ($path in @($builds, $local, $work, $logs, $uatLogs, $lockPath, $incoming, $previous, $legacyWorkPrevious, $legacyPrevious,
        $ranwarBackup, $smokeProfile, $output, $unrealProject, $content, $ranwar)) {
    Assert-PlainPath $path
}
if ($separateInstall) {
    if ($ReleaseVersion) { Assert-PlainPath $releaseRoot }
    Assert-PlainPath $outputParent
    if (Test-Path -LiteralPath $output) { throw "A Windows package already exists at $output" }
} else {
    Assert-PlainPath (Join-Path $output 'Windows')
}
$commit = git -C $root rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw 'Could not read the source revision.' }
$changes = if ($ReleaseVersion) { @(git -C $root status --porcelain) } else { @(git -C $root status --porcelain -- unreal) }
if ($LASTEXITCODE -ne 0) { throw 'Could not read the Git worktree status.' }
if ($ReleaseVersion -and $null -ne $changes) {
    throw 'Build a Shipping candidate from a clean, reviewed commit.'
}

$assetRoot = if ([IO.Directory]::Exists($ranwarBackup)) { $ranwarBackup } else { $ranwar }
$missingAssets = @($generatedAssets | Where-Object { -not (Test-NonemptyFile (Join-Path $assetRoot $_)) })
$needsImport = $RefreshMap -or $missingAssets.Count -gt 0
$existingWaterMaterial = Join-Path $assetRoot $waterMaterial
$needsV1Import = $needsImport -or -not (Test-NonemptyFile (Join-Path $assetRoot 'RanwarV1.umap')) -or
    -not (Test-NonemptyFile $existingWaterMaterial)
$curbsideSourceHash = Get-Sha256FileDigest $curbsideLayout
$currentV1Map = Join-Path $assetRoot 'RanwarV1.umap'
$needsCurbsideImport = $needsV1Import -or -not (Test-NonemptyFile $curbsideReceipt) -or
    (Get-Content -LiteralPath $curbsideReceipt -Raw).Trim() -ne ($curbsideSourceHash + ':' + (Get-Sha256FileDigest $currentV1Map))
$waterSourceHash = Get-Sha256FileDigest $waterInstaller
$needsWaterMaterial = $needsV1Import -or -not (Test-NonemptyFile $waterReceipt) -or
    (Get-Content -LiteralPath $waterReceipt -Raw).Trim() -ne ($waterSourceHash + ':' + (Get-Sha256FileDigest $existingWaterMaterial))
$needsSeaLinkMaterial = -not (Test-NonemptyFile $seaLinkMaterial)
if (-not (Test-NonemptyFile $activaSource)) { throw "Missing the Activa gameplay source at $activaSource" }
if (-not (Test-NonemptyFile $activaDashboard)) { throw "Missing the Activa dashboard at $activaDashboard" }
$activaSourceSha = Get-Sha256FileDigest $activaSource
$activaDashboardSha = Get-Sha256FileDigest $activaDashboard
$activaImporterSha = Get-Sha256FileDigest $vehicleImporter
$activaBuilderSha = Get-Sha256FileDigest $activaPartBuilder

function Test-ActivaProfileCurrent([string]$ProfileFile) {
    if (-not (Test-NonemptyFile $ProfileFile) -or -not (Test-NonemptyFile $activaReceipt)) { return $false }
    try {
        $receipt = Get-Content -LiteralPath $activaReceipt -Raw | ConvertFrom-Json
        return $receipt.source_sha256 -eq $activaSourceSha -and $receipt.dashboard_sha256 -eq $activaDashboardSha -and
            $receipt.importer_sha256 -eq $activaImporterSha -and
            $receipt.builder_sha256 -eq $activaBuilderSha -and
            $receipt.profile_sha256 -eq (Get-Sha256FileDigest $ProfileFile)
    } catch { return $false }
}

$needsActivaImport = -not (Test-ActivaProfileCurrent (Join-Path $assetRoot $activaProfile))
$fleetManifests = @(Get-ChildItem -LiteralPath $fleetSource -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { Join-Path $_.FullName 'vehicle.json' } |
    Where-Object { Test-NonemptyFile $_ })
$fleetInputs = @()
if ($fleetManifests.Count -gt 0) {
    $fleetInputs = @((Join-Path $fleetSource 'specifications.json'),
        (Join-Path $PSScriptRoot 'import_licensed_vehicle_fleet.py'))
    foreach ($manifestPath in $fleetManifests) {
        $fleetInputs += $manifestPath
        $manifestDirectory = Split-Path -Parent $manifestPath
        Assert-PlainPath $manifestDirectory
        $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        foreach ($part in $manifest.parts.PSObject.Properties) {
            if ($part.Value.file -notmatch '\A[A-Za-z]+\.glb\z') {
                throw "Unrecognized fleet part in $manifestPath."
            }
            $file = Join-Path $manifestDirectory $part.Value.file
            Assert-PlainPath $file
            if (-not (Test-NonemptyFile $file) -or (Get-Sha256FileDigest $file) -ne $part.Value.sha256) {
                throw "Fleet part differs from its exchange manifest: $file."
            }
        }
    }
}
$orderedFleetInputs = @($fleetInputs | Sort-Object)
$fleetDigests = @($orderedFleetInputs | ForEach-Object { Get-Sha256FileDigest $_ })
$fleetFingerprint = $fleetDigests -join ':'
$k7Manifest = Join-Path $fleetSource 'best-electric-ac-bus\vehicle.json'
$hasK7Boarding = $false
if (Test-NonemptyFile $k7Manifest) {
    $k7 = Get-Content -LiteralPath $k7Manifest -Raw | ConvertFrom-Json
    $hasK7Boarding = $null -ne $k7.PSObject.Properties['bus_doors'] -and @($k7.bus_doors).Count -eq 4
}
function Test-LicensedFleetCurrent([string]$ProfileFile) {
    if (-not (Test-NonemptyFile $ProfileFile) -or -not (Test-NonemptyFile $fleetReceipt)) { return $false }
    try {
        $receipt = Get-Content -LiteralPath $fleetReceipt -Raw | ConvertFrom-Json
        return $receipt.source_fingerprint -eq $fleetFingerprint -and
            $receipt.profile_sha256 -eq (Get-Sha256FileDigest $ProfileFile)
    } catch { return $false }
}
$needsFleetImport = $fleetManifests.Count -gt 0 -and
    ($needsImport -or -not (Test-LicensedFleetCurrent (Join-Path $assetRoot $fleetProfile)))
$selectedFleetRefresh = @()
if ($RefreshLicensedK7) { $selectedFleetRefresh += 'best-electric-ac-bus' }
if ($RefreshLicensedThar) { $selectedFleetRefresh += 'mahindra-thar' }
if ($selectedFleetRefresh.Count) {
    $nativeFleet = Join-Path $assetRoot $fleetProfile
    if ($needsImport -or ($RefreshLicensedK7 -and -not $hasK7Boarding) -or -not (Test-NonemptyFile $nativeFleet) -or
        -not (Test-NonemptyFile $fleetReceipt)) {
        throw 'A selected vehicle refresh needs an installed fleet and complete staged parts. Use the full build for a new project.'
    }
    $previousFleet = Get-Content -LiteralPath $fleetReceipt -Raw | ConvertFrom-Json
    $previousDigests = $previousFleet.source_fingerprint -split ':'
    if ($previousDigests.Count -ne $fleetDigests.Count -or
        $previousFleet.profile_sha256 -ne (Get-Sha256FileDigest $nativeFleet)) {
        throw 'The installed fleet must be refreshed in full before refreshing selected vehicles.'
    }
    $allowed = @((Join-Path $PSScriptRoot 'import_licensed_vehicle_fleet.py'))
    $allowed += @($selectedFleetRefresh | ForEach-Object { Join-Path $fleetSource "$_\vehicle.json" })
    for ($index = 0; $index -lt $orderedFleetInputs.Count; $index++) {
        if ($previousDigests[$index] -ne $fleetDigests[$index] -and $orderedFleetInputs[$index] -notin $allowed) {
            throw "Run a full fleet refresh for changed input $($orderedFleetInputs[$index])."
        }
    }
    $needsFleetImport = $true
}
$deliveryImporter = Join-Path $PSScriptRoot 'import_tevy_delivery_scooter.py'
$intakeInputs = @($intakeImporter, $deliveryImporter, $vehicleImporter,
    (Join-Path $PSScriptRoot 'import_licensed_vehicle_fleet.py'))
$intakePlacementFingerprint = (@($intakePlacement, $curbsideInstaller, $deliveryImporter) |
    ForEach-Object { Get-Sha256FileDigest $_ }) -join ':'
foreach ($model in @('chetak-classic-v001', 'tevy-delivery-scooter-v001', 'mint-teal-compact-hatchback')) {
    $directory = Join-Path $root "assets\generated\$model"
    Assert-PlainPath $directory
    $parts = @(Get-ChildItem -LiteralPath $directory -File | Where-Object { $_.Extension -in '.glb', '.json' })
    if ($parts.Count -eq 0) { throw "Missing the source exchange for $model." }
    $intakeInputs += $parts.FullName
}
$minivanExchange = Join-Path $root 'assets\generated\mint-boxy-minivan-v001\MintBoxyMinivan.glb'
if (Test-NonemptyFile $minivanExchange) {
    $intakeInputs += $minivanExchange
    $intakeAssets += 'Ranwar\Vehicles\IndianIntake\MintBoxyMinivan.uasset'
}
$intakeFingerprint = (@($intakeInputs | Sort-Object | ForEach-Object { Get-Sha256FileDigest $_ }) -join ':')

function Get-IntakeNativeFingerprint {
    return (@($intakeAssets | ForEach-Object { Get-Sha256FileDigest (Join-Path $content $_) }) -join ':')
}

$needsIntakeImport = $true
if (-not $needsImport -and (Test-NonemptyFile $intakeReceipt) -and
    @($intakeAssets | Where-Object { -not (Test-NonemptyFile (Join-Path $content $_)) }).Count -eq 0) {
    try {
        $receipt = Get-Content -LiteralPath $intakeReceipt -Raw | ConvertFrom-Json
        $needsIntakeImport = $receipt.source_fingerprint -ne $intakeFingerprint -or
            $receipt.native_fingerprint -ne (Get-IntakeNativeFingerprint)
    } catch { $needsIntakeImport = $true }
}
$needsIntakePlacement = $needsIntakeImport -or $needsCurbsideImport -or
    -not (Test-NonemptyFile $intakePlacementReceipt) -or
    (Get-Content -LiteralPath $intakePlacementReceipt -Raw).Trim() -ne $intakePlacementFingerprint
if ($needsImport) {
    foreach ($exchangeFile in $exchangeFiles) {
        if (-not (Test-NonemptyFile (Join-Path $exchange $exchangeFile))) {
            throw "Missing $exchangeFile in $exchange. Build or collect the Ranwar exchange documented in unreal/ContentSource/RANWAR_STREET.md."
        }
    }
}
if ($needsV1Import) {
    $v1Manifest = Join-Path $v1Exchange 'ranwar-level.json'
    foreach ($inputFile in @($v1Manifest, $v1Tiles)) {
        Assert-PlainPath $inputFile
        if (-not (Test-NonemptyFile $inputFile)) {
            throw "Missing Ranwar v1 input $inputFile. See unreal/ContentSource/RANWAR_STREET.md."
        }
    }
}
$audio = Join-Path $content 'Audio\Ranwar'
$sharedAudio = Join-Path $root 'prototype\shared\audio'
$worldSoundNames = @('parcel-pickup.wav')
foreach ($gait in @('walk', 'run')) {
    foreach ($variant in (1..3)) { $worldSoundNames += "sandal-$gait-$variant.wav" }
}
foreach ($path in @($sharedAudio, (Join-Path $sharedAudio 'SOURCES.md'))) { Assert-PlainPath $path }
foreach ($name in $worldSoundNames) {
    $soundFile = Join-Path $sharedAudio $name
    Assert-PlainPath $soundFile
    if (-not (Test-NonemptyFile $soundFile)) { throw "Missing shared world sound at $soundFile" }
}
$dialogue = Join-Path $root 'prototype\shared\dialogue'
$dialogueCatalog = Join-Path $dialogue 'lines.json'
$dialogueNotice = Join-Path $dialogue 'SOURCES.md'
foreach ($path in @($dialogue, $dialogueCatalog, $dialogueNotice)) { Assert-PlainPath $path }
$dialogueRows = Get-Content -LiteralPath $dialogueCatalog -Raw -Encoding UTF8 | ConvertFrom-Json
if ($dialogueRows -isnot [array] -or $dialogueRows.Count -eq 0) {
    throw "Expected a non-empty array in the shared dialogue catalogue at $dialogueCatalog"
}
$dialogueFiles = @($dialogueCatalog)
$dialogueIds = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($line in $dialogueRows) {
    if ($line.id -cnotmatch '^[a-z]+(-[a-z]+)+$' -or $line.duration -lt 0.5 -or $line.duration -gt 30 -or
        [string]::IsNullOrWhiteSpace($line.speaker) -or [string]::IsNullOrWhiteSpace($line.text) -or
        -not $dialogueIds.Add($line.id)) {
        throw "Invalid or duplicate dialogue entry in $dialogueCatalog"
    }
    $lineFile = Join-Path $dialogue "$($line.id).wav"
    Assert-PlainPath $lineFile
    if (-not (Test-NonemptyFile $lineFile)) { throw "Missing shared dialogue WAV at $lineFile" }
    $dialogueFiles += $lineFile
}
Assert-PlainPath (Join-Path $content 'Audio')
Assert-PlainPath $audio
$engineRecordingFamilies = @($vehicleNames) + @('activa','chetak','enfield','rx100','bajaj','pulsar',
    'light-diesel','diesel-bus','thar','best-electric')
foreach ($family in $engineRecordingFamilies) {
    $states = @('idle','loaded')
    if ($family -in @('activa','rx100','thar')) { $states += 'high' }
    foreach ($state in $states) {
        $sample = Join-Path $audio ('{0}-{1}.wav' -f $family.ToLowerInvariant(), $state)
        Assert-PlainPath $sample
        if (-not (Test-NonemptyFile $sample)) { throw "Missing recorded vehicle audio at $sample" }
    }
}
$incremental = $IterativeCook.IsPresent -and -not $needsV1Import
if ($Plan) {
    Write-Host "Configuration: $configuration"
    Write-Host "Source revision: $commit"
    Write-Host "Regenerate Ranwar: $needsImport"
    Write-Host "Regenerate Ranwar v1: $needsV1Import"
    Write-Host "Refresh the Bandstand water material: $needsWaterMaterial"
    Write-Host "Install the Sea Link lighting material: $($needsV1Import -or $needsSeaLinkMaterial)"
    Write-Host "Refresh the Activa vehicle profile: $($needsImport -or $needsActivaImport)"
    Write-Host "Licensed roadside models: $($fleetManifests.Count), refresh: $needsFleetImport"
    Write-Host "Indian vehicle intake refresh: $needsIntakeImport"
    Write-Host "Incremental cook: $incremental"
    if ($VerificationName) { Write-Host "Verification label: $VerificationName" }
    Write-Host "Packaged gameplay test: $($SmokeTest.IsPresent)"
    Write-Host "Launch path: $(Join-Path $output "Windows\$launchExe")"
    Write-Host "Build work and logs: $work"
    return
}

foreach ($directory in @($builds, $local, $work, $logs)) {
    [IO.Directory]::CreateDirectory($directory) | Out-Null
}
try {
    $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
} catch {
    throw "Could not lock $lockPath. Check whether another Unreal Windows build is running. $($_.Exception.Message)"
}

$ranwarChanged = $false
$keepVerifiedStaging = $false
$engineConfigPath = Join-Path $unrealProject 'Config\DefaultEngine.ini'
$engineConfigBefore = $null
$oldUatLogs = $env:uebp_LogFolder
$oldUatFinalLogs = $env:uebp_FinalLogFolder
try {
    Assert-PlainPath (Join-Path $unrealProject 'Config')
    Assert-PlainPath $engineConfigPath
    $engineConfigBefore = [IO.File]::ReadAllBytes($engineConfigPath)
    if ($separateInstall) {
        if (Test-Path -LiteralPath $output) { throw "A Windows package already exists at $output" }
        [IO.Directory]::CreateDirectory($outputParent) | Out-Null
    } else {
        Assert-PlainPath $output
        foreach ($recovery in @($legacyWorkPrevious, $legacyPrevious)) {
            if ([IO.Directory]::Exists($recovery) -and -not [IO.Directory]::Exists($output)) {
                [IO.Directory]::Move($recovery, $output)
                Write-Host "Restored the previous development build to $output"
            }
        }

        $developmentWindows = Join-Path $output 'Windows'
        Assert-PlainPath $developmentWindows
        if ([IO.Directory]::Exists($previous) -and -not [IO.Directory]::Exists($developmentWindows)) {
            [IO.Directory]::CreateDirectory($output) | Out-Null
            [IO.Directory]::Move($previous, $developmentWindows)
            Write-Host "Restored the previous development payload to $developmentWindows"
        }
        Assert-GameClosed $output
    }
    if ([IO.Directory]::Exists($ranwarBackup)) {
        Remove-BuildDirectory $ranwar $content
        [IO.Directory]::Move($ranwarBackup, $ranwar)
        Write-Host 'Restored the previous generated Ranwar content after an interrupted build.'
    }
    # Unreal owns reusable cook and compile caches under the project. Clean only our staging and per-run logs.
    Remove-BuildDirectory $incoming $work
    Remove-BuildDirectory $logs $work
    Remove-BuildDirectory $smokeProfile $work
    [IO.Directory]::CreateDirectory($uatLogs) | Out-Null
    $env:uebp_LogFolder = $uatLogs
    $env:uebp_FinalLogFolder = $uatLogs

    if ($needsImport) {

        Write-Host 'Building the Unreal editor module for the initial Ranwar import'
        $editorLog = Join-Path $logs 'editor-build.log'
        Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
            '-WaitMutex', "-Log=$editorLog")

        Write-Host 'Importing the Ranwar map, Omkar, arrival scene, and vehicles'
        $importer = Join-Path $PSScriptRoot 'create_ranwar_level.py'
        $importLog = Join-Path $logs 'ranwar-import.log'
        if ([IO.Directory]::Exists($ranwar)) {
            $generated = Get-Item -LiteralPath $ranwar -Force
            if ($generated.FullName -ne $ranwar -or $generated.Parent.FullName -ne $content) {
                throw "Cannot back up Ranwar content outside the expected project path $ranwar"
            }
            [IO.Directory]::Move($ranwar, $ranwarBackup)
        }
        $ranwarChanged = $true
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$importer",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$importLog")
        if (-not (Test-NonemptyFile $importLog) -or
            -not (Select-String -LiteralPath $importLog -Pattern 'Saved /Game/Ranwar/RanwarStreet with' -SimpleMatch -Quiet)) {
            throw "The Ranwar importer did not finish saving the map. See $importLog"
        }
    }

    $editorBuilt = $needsImport
    if ($needsActivaImport -and -not $needsImport) {
        if (-not $editorBuilt) {
            $editorLog = Join-Path $logs 'editor-build.log'
            Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
                '-WaitMutex', "-Log=$editorLog")
            $editorBuilt = $true
        }
        Write-Host 'Importing the Activa 6G player vehicle profile'
        $activaImporter = Join-Path $PSScriptRoot 'import_activa_6g.py'
        $activaLog = Join-Path $logs 'activa-import.log'
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$activaImporter",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$activaLog")
    }
    if (-not (Test-ActivaProfileCurrent (Join-Path $ranwar $activaProfile))) {
        throw 'The Activa 6G profile is missing or does not match the verified source model.'
    }

    if ($needsFleetImport) {
        if (-not $editorBuilt) {
            $editorLog = Join-Path $logs 'editor-build.log'
            Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
                '-WaitMutex', "-Log=$editorLog")
            $editorBuilt = $true
        }
        if ($selectedFleetRefresh.Count) { Write-Host "Refreshing licensed vehicle profiles $($selectedFleetRefresh -join ', ')" }
        else { Write-Host 'Importing the licensed roadside fleet and vehicle specification profiles' }
        $fleetLog = Join-Path $logs 'licensed-fleet-import.log'
        $fleetImporter = Join-Path $PSScriptRoot 'import_licensed_vehicle_fleet.py'
        $expectedFleetMessages = @("Saved licensed roadside fleet with $($fleetManifests.Count) drivable models.")
        $previousK7Refresh = $env:AMG_REFRESH_LICENSED_K7
        $previousTharRefresh = $env:AMG_REFRESH_LICENSED_THAR
        try {
            $env:AMG_REFRESH_LICENSED_K7 = if ($RefreshLicensedK7) { '1' } else { '0' }
            $env:AMG_REFRESH_LICENSED_THAR = if ($RefreshLicensedThar) { '1' } else { '0' }
            if ($selectedFleetRefresh.Count) {
                $expectedFleetMessages = @($selectedFleetRefresh | ForEach-Object { "Saved verified vehicle refresh for $_." })
            }
            Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$fleetImporter",
                '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$fleetLog")
        } finally {
            $env:AMG_REFRESH_LICENSED_K7 = $previousK7Refresh
            $env:AMG_REFRESH_LICENSED_THAR = $previousTharRefresh
        }
        $nativeFleetProfile = Join-Path $ranwar $fleetProfile
        $missingFleetMessages = @($expectedFleetMessages | Where-Object {
            -not (Select-String -LiteralPath $fleetLog -Pattern $_ -SimpleMatch -Quiet)
        })
        if (-not (Test-NonemptyFile $nativeFleetProfile) -or $missingFleetMessages.Count) {
            throw "The licensed fleet importer did not save each driving profile. See $fleetLog."
        }
        @{
            source_fingerprint = $fleetFingerprint
            profile_sha256 = Get-Sha256FileDigest $nativeFleetProfile
        } | ConvertTo-Json | Set-Content -LiteralPath $fleetReceipt -Encoding UTF8
    }

    if ($needsIntakeImport) {
        if (-not $editorBuilt) {
            $editorLog = Join-Path $logs 'editor-build.log'
            Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
                '-WaitMutex', "-Log=$editorLog")
            $editorBuilt = $true
        }
        $intakeLog = Join-Path $logs 'indian-vehicle-intake-import.log'
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$intakeImporter",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$intakeLog")
        if (@($intakeAssets | Where-Object { -not (Test-NonemptyFile (Join-Path $content $_)) }).Count -gt 0 -or
            -not (Select-String -LiteralPath $intakeLog -Pattern 'Saved Indian intake scooter profiles' -SimpleMatch -Quiet)) {
            throw "Could not import the complete vehicle intake. See $intakeLog."
        }
        @{
            source_fingerprint = $intakeFingerprint
            native_fingerprint = Get-IntakeNativeFingerprint
        } | ConvertTo-Json | Set-Content -LiteralPath $intakeReceipt -Encoding UTF8
    }

    if ($needsV1Import) {
        if (-not $editorBuilt) {
            $editorLog = Join-Path $logs 'editor-build.log'
            Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
                '-WaitMutex', "-Log=$editorLog")
            $editorBuilt = $true
        }
        $v1Importer = Join-Path $PSScriptRoot 'create_ranwar_v1_level.py'
        $v1ImportLog = Join-Path $logs 'ranwar-v1-import.log'
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$v1Importer",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput',
            '-NoAssetRegistryCacheRead', "-abslog=$v1ImportLog")
        if (-not (Test-NonemptyFile $v1ImportLog) -or
            -not (Select-String -LiteralPath $v1ImportLog -Pattern 'Saved /Game/Ranwar/RanwarV1 with' -SimpleMatch -Quiet)) {
            throw "The v1 importer did not finish saving the playable map. See $v1ImportLog"
        }
    }

    if (($needsIntakePlacement -or $needsFleetImport) -and -not $needsV1Import) {
        Write-Host 'Applying the shared curbside fleet to the Ranwar v1 map'
        if (-not $editorBuilt) {
            $editorLog = Join-Path $logs 'editor-build.log'
            Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
                '-WaitMutex', "-Log=$editorLog")
            $editorBuilt = $true
        }
        $curbsideLog = Join-Path $logs 'ranwar-curbside-import.log'
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$curbsideInstaller",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$curbsideLog")
        if (-not (Test-NonemptyFile $curbsideLog) -or
            -not (Select-String -LiteralPath $curbsideLog -Pattern 'Saved the Ranwar v1 curbside fleet with' -SimpleMatch -Quiet)) {
            throw "The curbside installer could not save the playable map. See $curbsideLog"
        }
    }
    if ($needsIntakePlacement -or $needsFleetImport) {
        ($curbsideSourceHash + ':' + (Get-Sha256FileDigest (Join-Path $ranwar 'RanwarV1.umap'))) |
            Set-Content -LiteralPath $curbsideReceipt -Encoding ASCII
    }
    if ($needsIntakePlacement) {
        $intakePlacementFingerprint | Set-Content -LiteralPath $intakePlacementReceipt -Encoding ASCII
    }

    if ($needsWaterMaterial -and -not $needsV1Import) {
        Write-Host 'Refreshing the Bandstand water material'
        $waterLog = Join-Path $logs 'ranwar-water-material.log'
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$waterInstaller",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$waterLog")
        if (-not (Test-NonemptyFile $waterLog) -or
            -not (Select-String -LiteralPath $waterLog -Pattern 'Saved the Bandstand open-water material.' -SimpleMatch -Quiet)) {
            throw "The Bandstand water material did not refresh. See $waterLog"
        }
    }
    if ($needsWaterMaterial) {
        ($waterSourceHash + ':' + (Get-Sha256FileDigest (Join-Path $ranwar $waterMaterial))) |
            Set-Content -LiteralPath $waterReceipt -Encoding ASCII
    }

    if ($needsSeaLinkMaterial -and -not $needsV1Import) {
        if (-not $editorBuilt) {
            $editorLog = Join-Path $logs 'editor-build.log'
            Invoke-UnrealTool $builder @('AamchiMumbaiUnrealEditor', 'Win64', 'Development', "-Project=$project",
                '-WaitMutex', "-Log=$editorLog")
        }
        Write-Host 'Installing the Sea Link lighting material'
        $lightingInstaller = Join-Path $PSScriptRoot 'install_ranwar_sea_link_lighting.py'
        $lightingLog = Join-Path $logs 'ranwar-sea-link-lighting.log'
        Invoke-UnrealTool $editor @($project, '-run=pythonscript', "-script=$lightingInstaller",
            '-unattended', '-nosound', '-NoP4', '-NullRHI', '-stdout', '-FullStdOutLogOutput', "-abslog=$lightingLog")
    }
    if (-not (Test-NonemptyFile $seaLinkMaterial)) {
        throw "The Sea Link lighting material is missing at $seaLinkMaterial."
    }

    foreach ($relativeAsset in $generatedAssets) {
        if (-not (Test-NonemptyFile (Join-Path $ranwar $relativeAsset))) {
            throw "Ranwar is missing $relativeAsset. Run again with -RefreshMap after generating the latest exchange."
        }
    }
    if (-not (Test-NonemptyFile (Join-Path $ranwar 'RanwarV1.umap'))) {
        throw 'RanwarV1.umap is missing from the verified map set.'
    }

    [IO.Directory]::CreateDirectory($incoming) | Out-Null
    foreach ($name in $worldSoundNames) {
        $stagedSound = Join-Path $audio $name
        Assert-PlainPath $stagedSound
        Copy-Item -LiteralPath (Join-Path $sharedAudio $name) -Destination $stagedSound -Force
    }
    $stagedDialogue = Join-Path $audio 'Dialogue'
    Assert-PlainPath $stagedDialogue
    [IO.Directory]::CreateDirectory($stagedDialogue) | Out-Null
    foreach ($source in $dialogueFiles) {
        $dialogueFile = Join-Path $stagedDialogue ([IO.Path]::GetFileName($source))
        Assert-PlainPath $dialogueFile
        Copy-Item -LiteralPath $source -Destination $dialogueFile -Force
    }
    Write-Host "Building, cooking, and staging a Win64 $configuration package. Incremental cook: $incremental"
    $uatArguments = @('BuildCookRun', "-project=$project", '-platform=Win64',
        "-clientconfig=$configuration", '-build', '-cook', '-map=/Game/Ranwar/RanwarV1+/Game/Ranwar/RanwarStreet',
        '-stage', '-pak', '-package', '-prereqs', '-nodebuginfo', "-stagingdirectory=$incoming",
        '-unattended', '-nop4', '-utf8output')
    # Versioned packages let the legacy iterative cooker handle C++ serialization changes safely.
    if (-not $ReleaseVersion) { $uatArguments += '-VersionCookedContent' }
    if ($incremental) { $uatArguments += '-iterativecooking' }
    if ($needsV1Import -or $FullCook -or (-not $ReleaseVersion -and -not $incremental)) {
        # A fresh Development cook must discover the current native asset set.
        $uatArguments += '-AdditionalCookerOptions=-NoAssetRegistryCacheRead'
    }
    Invoke-UnrealTool $runUat $uatArguments

    $staged = Join-Path $incoming 'Windows'
    $nativeFile = if ($ReleaseVersion) { 'AamchiMumbaiUnreal-Win64-Shipping.exe' } else { $launchExe }
    $nativeExe = Join-Path $staged "AamchiMumbaiUnreal\Binaries\Win64\$nativeFile"
    $stagedLauncher = Join-Path $staged $launchExe
    $paks = Join-Path $staged 'AamchiMumbaiUnreal\Content\Paks'
    $pakBase = Join-Path $paks 'AamchiMumbaiUnreal-Windows'
    foreach ($file in @($stagedLauncher, $nativeExe, "$pakBase.pak", "$pakBase.ucas", "$pakBase.utoc")) {
        if (-not (Test-NonemptyFile $file)) { throw "The staged package is missing $file" }
    }
    if ($SmokeTest) {
        Write-Host 'Running the staged Ranwar gameplay smoke test with isolated save data'
        $areaManifest = Join-Path $root 'prototype/world/areas/ranwar_v1/area.json'
        $hasVestibuleDoors = $false
        if (Test-NonemptyFile $areaManifest) {
            $area = Get-Content -LiteralPath $areaManifest -Raw | ConvertFrom-Json
            $hasVestibuleDoors = $null -ne $area.PSObject.Properties['vestibule_doors_sha256']
        }
        Invoke-StagedSmokeTest $nativeExe $smokeProfile (Join-Path $logs 'ranwar-smoke.log') $SmokeTimeoutSeconds `
            -IncludeFleet:($fleetManifests.Count -gt 0) -IncludeK7Boarding:$hasK7Boarding `
            -IncludeVestibuleDoors:$hasVestibuleDoors
    }

    $notices = Join-Path $staged 'Notices'
    [IO.Directory]::CreateDirectory($notices) | Out-Null
    Copy-Item -LiteralPath (Join-Path $root 'LICENSE') -Destination (Join-Path $notices 'LICENSE')
    Copy-Item -LiteralPath (Join-Path $root 'docs\THIRD_PARTY.md') -Destination (Join-Path $notices 'THIRD_PARTY.md')
    Copy-Item -LiteralPath (Join-Path $audio 'SOURCES.md') -Destination (Join-Path $notices 'VehicleAudio.md')
    Copy-Item -LiteralPath (Join-Path $sharedAudio 'SOURCES.md') -Destination (Join-Path $notices 'SharedAudio.md')
    Copy-Item -LiteralPath $dialogueNotice -Destination (Join-Path $notices 'Dialogue.md')
    $motionNotices = Join-Path $root 'prototype\character\motion'
    Copy-Item -LiteralPath (Join-Path $motionNotices '100STYLE-ATTRIBUTION.txt') -Destination $notices
    Copy-Item -LiteralPath (Join-Path $motionNotices 'CMU-ATTRIBUTION.txt') -Destination $notices
    $mapNotices = Join-Path $root 'assets\maps\reference\bandra-ranwar-modern-osm-2026-11-20'
    Copy-Item -LiteralPath (Join-Path $mapNotices 'ATTRIBUTION.md') -Destination (Join-Path $notices 'OpenStreetMap.md')
    Copy-Item -LiteralPath (Join-Path $mapNotices 'ODbL-1.0.txt') -Destination $notices
    $v1MapNotices = Join-Path $root 'assets\maps\reference\bandra-ranwar-wide-osm-2026-07-15'
    Copy-Item -LiteralPath (Join-Path $v1MapNotices 'ATTRIBUTION.md') -Destination (Join-Path $notices 'OpenStreetMap-RanwarV1.md')

    [ordered]@{
        build = $configuration
        release_version = $ReleaseVersion
        verification_name = $VerificationName
        source_commit = $commit
        worktree_dirty = $null -ne $changes
        unreal_engine = $versionText
        incremental_cook = $incremental
        generated_map_refreshed = $needsImport
        generated_v1_map_refreshed = $needsV1Import
        default_map = '/Game/Ranwar/RanwarV1'
        licensed_roadside_models = $fleetManifests.Count
        ranwar_v1_map_sha256 = Get-Sha256FileDigest (Join-Path $ranwar 'RanwarV1.umap')
        gameplay_smoke = if ($SmokeTest) { 'passed' } else { 'not run' }
        created_utc = [DateTimeOffset]::UtcNow.ToString('o')
        launcher_sha256 = Get-Sha256FileDigest $stagedLauncher
        native_exe_sha256 = Get-Sha256FileDigest $nativeExe
    } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $staged 'BuildReceipt.json') -Encoding UTF8

    if ($separateInstall) {
        try {
            [IO.Directory]::Move($incoming, $output)
        } catch {
            $keepVerifiedStaging = [IO.Directory]::Exists($staged)
            throw
        }
    } else {
        Assert-GameClosed $output
        Assert-PlainPath $output
        Assert-PlainPath $developmentWindows
        [IO.Directory]::CreateDirectory($output) | Out-Null
        if ([IO.Directory]::Exists($developmentWindows)) {
            Copy-DevelopmentProfile $developmentWindows $staged
            Assert-GameClosed $output
        }
        Remove-BuildDirectory $previous $work
        # The outer install folder can be open in Explorer. Replace only the Windows payload.
        if ([IO.Directory]::Exists($developmentWindows)) { Move-WindowsPayload $developmentWindows $previous }
        try {
            Move-WindowsPayload $staged $developmentWindows
        } catch {
            $keepVerifiedStaging = [IO.Directory]::Exists($staged)
            if ([IO.Directory]::Exists($previous) -and -not [IO.Directory]::Exists($developmentWindows)) {
                Move-WindowsPayload $previous $developmentWindows
            }
            throw
        }
    }
    $ranwarChanged = $false
    $discardedBuilds = @($ranwarBackup)
    if (-not $separateInstall) { $discardedBuilds += $previous }
    foreach ($discard in $discardedBuilds) {
        try {
            Remove-BuildDirectory $discard $work
        } catch {
            Write-Warning "The new package is ready. The recovery folder remains at $discard. $($_.Exception.Message)"
        }
    }
    Write-Host "Windows $configuration build ready at $(Join-Path $output "Windows\$launchExe")"
} catch {
    if ($ranwarChanged) {
        try {
            Remove-BuildDirectory $ranwar $content
            if ([IO.Directory]::Exists($ranwarBackup)) {
                [IO.Directory]::Move($ranwarBackup, $ranwar)
                Write-Warning "Restored the previous Ranwar content to $ranwar"
            }
        } catch {
            Write-Warning "Could not restore the earlier Ranwar content. Check $ranwar and $ranwarBackup. $($_.Exception.Message)"
        }
    }
    Write-Warning "See the build logs at $logs"
    throw
} finally {
    try {
        if ($keepVerifiedStaging) {
            Write-Warning "The candidate passed validation and remains at $incoming."
        } else {
            Remove-BuildDirectory $incoming $work
        }
    } catch {
        Write-Warning "Could not clean the staging directory at $incoming. $($_.Exception.Message)"
    } finally {
        try {
            if ($null -ne $engineConfigBefore) {
                Restore-GeneratedAndroidDefaults $engineConfigPath $engineConfigBefore
            }
        } catch {
            Write-Warning 'Could not restore the original Unreal project config after the Windows build.'
        } finally {
            $env:uebp_LogFolder = $oldUatLogs
            $env:uebp_FinalLogFolder = $oldUatFinalLogs
            $lock.Dispose()
        }
    }
}

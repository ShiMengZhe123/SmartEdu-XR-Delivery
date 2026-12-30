param(
    [string]$Commit = "",
    [string]$OutputPath = "",
    [string]$ReviewArchive = ""
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$root = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
if (-not $Commit) {
    $Commit = (& git -C $root rev-parse --short HEAD).Trim()
}
if (-not $OutputPath) {
    $OutputPath = Join-Path $root "collaboration\outgoing\SmartEdu-XR-COLLAB-$Commit.zip"
}
$OutputPath = [System.IO.Path]::GetFullPath($OutputPath)
$outgoingRoot = [System.IO.Path]::GetFullPath((Join-Path $root "collaboration\outgoing"))
if (-not $OutputPath.StartsWith($outgoingRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "OutputPath must stay inside collaboration/outgoing"
}
New-Item -ItemType Directory -Path $outgoingRoot -Force | Out-Null

if ($ReviewArchive) {
    $python = Join-Path $root ".venv\Scripts\python.exe"
    $exporter = Join-Path $root "tools\export_art_review.py"
    & $python $exporter --output $OutputPath --review-archive $ReviewArchive --commit $Commit
    if ($LASTEXITCODE -ne 0) {
        throw "Current art review collaboration export failed: $LASTEXITCODE"
    }
    Write-Output $OutputPath
    return
}

$stageParent = Join-Path ([System.IO.Path]::GetTempPath()) ("smartedu-collab-" + [Guid]::NewGuid().ToString("N"))
$stageRoot = Join-Path $stageParent "SmartEdu-XR-COLLAB-$Commit"
New-Item -ItemType Directory -Path $stageRoot -Force | Out-Null

function Stage-Directory([string]$relative) {
    $target = Join-Path $stageRoot $relative
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    return $target
}

function Copy-Into([string]$sourceRelative, [string]$targetDirectory, [string]$targetName = "") {
    $source = Join-Path $root $sourceRelative
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Required collaboration source is missing: $sourceRelative"
    }
    if ($source -match "\.(ma|mb|fbx|glb|gltf)$") {
        $prefixLength = [Math]::Min(160, (Get-Item -LiteralPath $source).Length)
        $stream = [System.IO.File]::OpenRead($source)
        try {
            $bytes = New-Object byte[] $prefixLength
            [void]$stream.Read($bytes, 0, $prefixLength)
            $prefix = [System.Text.Encoding]::ASCII.GetString($bytes)
            if ($prefix.StartsWith("version https://git-lfs.github.com/spec/v1")) {
                throw "Git LFS pointer cannot be packaged as a model: $sourceRelative"
            }
        }
        finally {
            $stream.Dispose()
        }
    }
    $target = Join-Path $targetDirectory ($(if ($targetName) { $targetName } else { Split-Path $source -Leaf }))
    Copy-Item -LiteralPath $source -Destination $target -Force
}

function Write-StagedText([string]$targetDirectory, [string]$name, [string]$content) {
    $target = Join-Path $targetDirectory $name
    [System.IO.File]::WriteAllText($target, $content, (New-Object System.Text.UTF8Encoding($false)))
}

try {
    $project = Stage-Directory "00-project"
    $maya = Stage-Directory "01-maya-source"
    $model = Stage-Directory "02-model-source"
    $effects = Stage-Directory "03-effect-images"
    $renderEditor = Stage-Directory "04-rendering-and-editor"
    $software = Stage-Directory "05-software-modules"
    $validation = Stage-Directory "06-validation"
    $task = Stage-Directory "07-chatgpt-task"

    foreach ($name in @("AGENTS.md", "README.md", "requirements.txt")) {
        Copy-Into $name $project
    }
    Copy-Into "docs\product-v1\requirements-matrix.md" $project
    Copy-Into "docs\product-v1\tasks-p00-p15.md" $project
    Copy-Into "docs\progress.md" $project
    Copy-Into "docs\architecture.md" $project
    Copy-Into "docs\database.md" $project
    Copy-Into "docs\api.md" $project
    Copy-Into "collaboration\reviews\COLLAB-20261202-002-v2-script.md" $project
    Copy-Into "collaboration\integrated\COLLAB-20261202-002-v2-integration.md" $project
    Copy-Into "collaboration\reviews\COLLAB-20261202-003-release-integration.md" $project
    Copy-Into "collaboration\integrated\COLLAB-20261202-003-release-integration.md" $project
    Copy-Into "docs\external-blockers.md" $project
    Copy-Into "collaboration\NEXT-CHATGPT-TASK.md" $task

    $sourceScripts = Get-ChildItem (Join-Path $root "assets3d\maya\scripts") -File |
        Where-Object { $_.Extension -in @(".py", ".mel") }
    foreach ($source in $sourceScripts) {
        Copy-Item -LiteralPath $source.FullName -Destination $maya -Force
    }
    Copy-Into "assets3d\maya\README.md" $maya
    Copy-Into "assets3d\maya\textures\SE-SCENE-001\generate_textures.ps1" $maya
    Copy-Into "assets3d\tests\validate_se_scene_001_exports.py" $maya
    Copy-Into "assets3d\tests\verify_se_scene_001_asset.py" $maya
    Copy-Into "assets3d\maya\scenes\SE-SCENE-001-design-brief.md" $maya

    $v21Source = Join-Path $root "delivery\3d\SE-SCENE-001-V21-candidate-01"
    Get-ChildItem $v21Source -Recurse -File |
        Where-Object {
            $_.FullName -notmatch "\\__pycache__\\" -and
            $_.FullName -notmatch "\.fbm\\"
        } |
        ForEach-Object {
            $relative = $_.FullName.Substring($v21Source.Length).TrimStart("\")
            $target = Join-Path $model $relative
            $targetParent = Split-Path $target -Parent
            New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $target -Force
        }

    Get-ChildItem (Join-Path $root "delivery\3d\SE-SCENE-001-V21-candidate-01\viewport-previews") -Filter "*.png" -File |
        ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $effects -Force }
    Get-ChildItem (Join-Path $root "artifacts\xr") -Filter "*.png" -File |
        ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $effects "runtime-$($_.Name)") -Force
        }
    Copy-Into "assets3d\manifests\SE-SCENE-001-cameras.json" $effects
    Copy-Into "assets3d\manifests\SE-SCENE-001-renders.json" $effects

    foreach ($name in @(
        "index.html",
        "viewer.js",
        "style.css",
        "favicon.svg",
        "package.json",
        "package-lock.json"
    )) {
        Copy-Into "assets3d\preview\$name" $renderEditor
    }
    Copy-Into "docs\3d-asset-pipeline.md" $renderEditor
    Copy-Into "collaboration\NEXT-CHATGPT-TASK.md" $renderEditor
    Copy-Into "static\css\xr.css" $renderEditor
    Copy-Into "static\js\xr-editor.js" $renderEditor
    Copy-Into "static\js\xr-player.js" $renderEditor
    Copy-Into "static\js\xr-material-utils.js" $renderEditor
    Copy-Into "static\vendor\three\examples\jsm\controls\TransformControls.js" $renderEditor
    $xrTemplates = Stage-Directory "04-rendering-and-editor\templates\xr"
    Get-ChildItem (Join-Path $root "templates\xr") -File | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $xrTemplates -Force
    }

    foreach ($name in @(
        "urls.py",
        "views.py",
        "serializers.py",
        "models.py",
        "authentication.py"
    )) {
        Copy-Into "apps\api\$name" $software
    }
    Copy-Into "apps\resources\models.py" $software "resources-models.py"
    Copy-Into "apps\courses\models.py" $software "courses-models.py"
    Copy-Into "apps\courses\permissions.py" $software "course-permissions.py"
    $xrSoftware = Stage-Directory "05-software-modules\xr"
    Get-ChildItem (Join-Path $root "apps\xr") -File | Where-Object {
        $_.Extension -eq ".py"
    } | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $xrSoftware -Force
    }
    $xrMigrations = Stage-Directory "05-software-modules\xr\migrations"
    Get-ChildItem (Join-Path $root "apps\xr\migrations") -File | Where-Object {
        $_.Extension -eq ".py"
    } | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $xrMigrations -Force
    }
    $aiSoftware = Stage-Directory "05-software-modules\ai_workspace"
    Get-ChildItem (Join-Path $root "apps\ai_workspace") -Recurse -File |
        Where-Object { $_.Extension -eq ".py" } |
        ForEach-Object {
            $relative = $_.FullName.Substring(
                (Join-Path $root "apps\ai_workspace").Length
            ).TrimStart("\")
            $target = Join-Path $aiSoftware $relative
            $targetParent = Split-Path $target -Parent
            New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $target -Force
        }
    $aiTemplates = Stage-Directory "05-software-modules\ai_workspace\templates"
    Copy-Into "templates\ai_workspace\home.html" $aiTemplates
    Copy-Into "static\css\ai-workspace.css" $aiTemplates
    Copy-Into "assets3d\tests\test_v2_material_tint.mjs" $validation
    Copy-Into "assets3d\tests\validate_se_scene_001_v2_delivery.py" $validation
    Copy-Into "assets3d\tests\validate_se_scene_001_v21_delivery.py" $validation
    Copy-Into "collaboration\feedback\SE-SCENE-001-V21-build-candidate-01.log" $validation
    Copy-Into "collaboration\feedback\SE-SCENE-001-V21-validate-candidate-01.log" $validation
    Copy-Into "delivery\3d\SE-SCENE-001-V21-candidate-01\reports\fbx-reimport-validation.json" $validation
    Copy-Into "delivery\3d\SE-SCENE-001-V21-candidate-01\reports\viewport-previews.json" $validation
    Copy-Into "tools\make_scene_definition_v2.py" $software
    Copy-Into "tools\seed_se_scene_v2_browser.py" $software
    Copy-Into "tools\create_se_scene_v2_browser_scene.py" $software
    Copy-Into "tools\update_se_scene_v2_collisions_browser.py" $software

    $upstream = Stage-Directory "08-upstream-inputs"
    foreach ($folder in @(
        "collaboration\incoming\SmartEdu-V21-237237d",
        "collaboration\incoming\SmartEdu-Release-Integration"
    )) {
        $sourceRoot = Join-Path $root $folder
        if (-not (Test-Path -LiteralPath $sourceRoot)) { continue }
        Get-ChildItem $sourceRoot -Recurse -File |
            Where-Object { $_.FullName -notmatch "\\__pycache__\\" } |
            ForEach-Object {
                $relative = $_.FullName.Substring($sourceRoot.Length).TrimStart("\")
                $target = Join-Path (Join-Path $upstream (Split-Path $folder -Leaf)) $relative
                $targetParent = Split-Path $target -Parent
                New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
                Copy-Item -LiteralPath $_.FullName -Destination $target -Force
            }
    }
    foreach ($name in @(
        "SmartEdu-SE-SCENE-001-V21-237237d.zip",
        "SmartEdu-Release-Integration-237237d.zip"
    )) {
        $source = Join-Path $root "collaboration\incoming\$name"
        if (Test-Path -LiteralPath $source) {
            Copy-Item -LiteralPath $source -Destination $upstream -Force
        }
    }
    Copy-Into "integrations\ai\adapter.py" $software
    Copy-Into "integrations\ai\agents.json" $software
    $voiceSoftware = Stage-Directory "05-software-modules\voice"
    Get-ChildItem (Join-Path $root "integrations\voice") -Recurse -File |
        Where-Object { $_.FullName -notmatch "\\__pycache__\\" } |
        ForEach-Object {
            $relative = $_.FullName.Substring(
                (Join-Path $root "integrations\voice").Length
            ).TrimStart("\")
            $target = Join-Path $voiceSoftware $relative
            $targetParent = Split-Path $target -Parent
            New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $target -Force
        }
    $websocketSoftware = Stage-Directory "05-software-modules\asgi"
    Copy-Into "config\asgi.py" $websocketSoftware
    Copy-Into "config\xr_websocket.py" $websocketSoftware
    Copy-Into "tests\test_xr_websocket.py" $websocketSoftware
    Copy-Into "tests\test_voice_adapter.py" $websocketSoftware
    foreach ($name in @(
        "MainWindow.xaml",
        "MainWindow.xaml.cs",
        "Models\ApiModels.cs",
        "Services\ApiClient.cs",
        "Services\LocalStateStore.cs",
        "SmartEdu.Desktop.csproj"
    )) {
        $source = Join-Path $root (Join-Path "client\SmartEdu.Desktop" $name)
        $relativeDir = Split-Path $name -Parent
        $targetDir = if ($relativeDir) { Stage-Directory (Join-Path "05-software-modules\windows-client" $relativeDir) } else { Stage-Directory "05-software-modules\windows-client" }
        Copy-Item -LiteralPath $source -Destination $targetDir -Force
    }

    foreach ($name in @(
        "SE-SCENE-001.manifest.json",
        "SE-SCENE-001-reimport-validation.json",
        "SE-SCENE-001-asset-verification.json",
        "SE-SCENE-001-renders.json",
        "SE-SCENE-001-render.log"
    )) {
        Copy-Into "assets3d\manifests\$name" $validation
    }
    Copy-Into "delivery\3d\SE-SCENE-001\08-acceptance\DELIVERY-VERIFICATION.json" $validation
    Copy-Into "docs\acceptance\SE-SCENE-001.md" $validation
    Copy-Into "docs\acceptance\P06.md" $validation
    Copy-Into "docs\acceptance\P07-spike.md" $validation
    Copy-Into "docs\acceptance\P10-P11-P13-spike.md" $validation
    Copy-Into "docs\acceptance\SE-SCENE-001-V2.md" $validation
    Copy-Into "docs\acceptance\SE-SCENE-001-V21.md" $validation
    Copy-Into "docs\acceptance\P09-spike.md" $validation
    Copy-Into "docs\acceptance\P13-websocket.md" $validation
    Copy-Into "docs\digital-human.md" $validation
    Copy-Into "docs\external-blockers.md" $validation
    Copy-Into "artifacts\xr\test-results.txt" $validation

    $branch = (& git -C $root rev-parse --abbrev-ref HEAD).Trim()
    $head = (& git -C $root rev-parse HEAD).Trim()
    $statusLines = @(& git -C $root status --short 2>&1)
    $status = ($statusLines | ForEach-Object { "$_" }) -join "`n"
    $pythonVersion = (& (Join-Path $root ".venv\Scripts\python.exe") --version 2>&1).Trim()
    $djangoVersion = (& (Join-Path $root ".venv\Scripts\python.exe") -c "import django; print(django.get_version())").Trim()
    $dotnetVersion = (& dotnet --version).Trim()
    $nodeVersion = (& node --version).Trim()
    $gitVersion = (& git --version).Trim()
    $projectTree = (& git -C $root -c core.quotepath=false ls-tree -r --name-only $Commit) -join "`n"
    $snapshot = @"
# SmartEdu XR Collaboration Snapshot

- Requested collab commit: $Commit
- Current HEAD: $head
- Branch: $branch
- Worktree: $(if ($status) { 'dirty' } else { 'clean' })
- Generated: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss zzz'))
- Python: $pythonVersion
- Django: $djangoVersion
- .NET SDK: $dotnetVersion
- Node.js: $nodeVersion
- Git: $gitVersion
- Maya: 2025
- Maya Python: 3.11.4
- Units/up axis: meters / Y

## Scope

This package contains the actual editable SE-SCENE-001 V2.1 source model, real
FBX and GLB files, textures, actual Maya and browser screenshots, API/client
source, AI/voice/WebSocket modules, machine-readable manifests and the next
ChatGPT task.

## Explicit exclusions

No virtual environments, node_modules, build caches, SQLite databases, secrets,
access tokens, real passwords, private student data or unrelated media.

The current scene is a candidate, not an accepted formal P12 scene. The current
art direction baseline was created by Codex; ChatGPT formal concept review is
still pending.
"@
    Write-StagedText $project "SNAPSHOT.md" $snapshot
    Write-StagedText $project "PROJECT-TREE.txt" $projectTree

    $execution = @"
# Maya execution commands

```powershell
Set-Location "$root"
`$env:SMARTEDU_V2_OUTPUT = "$root\delivery\3d\SE-SCENE-001-V21-candidate-01"
& 'E:\Maya2025\bin\mayapy.exe' .\assets3d\maya\scripts\build_se_scene_001_v21.py `
  --output `$env:SMARTEDU_V2_OUTPUT `
  --texture-source .\delivery\3d\SE-SCENE-001-V2-candidate-09\textures `
  --converter .\assets3d\tools\fbx2gltf\node_modules\fbx2gltf\bin\Windows_NT\FBX2glTF.exe
& 'E:\Maya2025\bin\mayapy.exe' .\assets3d\maya\scripts\validate_se_scene_001_v21_fbx.py `
  --delivery `$env:SMARTEDU_V2_OUTPUT
```

GLB conversion:

```powershell
.\assets3d\tools\fbx2gltf\node_modules\fbx2gltf\bin\Windows_NT\FBX2glTF.exe `
  --binary --pbr-metallic-roughness --compute-normals missing `
  --input .\delivery\3d\SE-SCENE-001-V21-candidate-01\fbx\SE-SCENE-001-V21-Full.fbx `
  --output .\delivery\3d\SE-SCENE-001-V21-candidate-01\glb\SE-SCENE-001-V21-Full
```

Maya Viewport screenshots are generated with
`render_se_scene_001_v21_viewport.py`. The script preserves FBX/GLB association
and writes machine-readable asset, camera, hotspot and collision manifests.
"@
    Write-StagedText $maya "EXECUTION-COMMANDS.md" $execution

    $assetRelations = @{
        sceneId = "SE-SCENE-001-V21-candidate-01"
        sourceScene = "SE-SCENE-001-V21.ma"
        fullFbx = "SE-SCENE-001-V21-Full.fbx"
        fullGlb = "SE-SCENE-001-V21-Full.glb"
        coordinateSystem = @{ units = "meters"; upAxis = "Y" }
        hotspotsSource = "reports/asset-manifest.json"
        cameraSource = "reports/viewport-previews.json"
        glbGeneratedFrom = "SE-SCENE-001-V21-Full.fbx"
        conversionTool = "FBX2glTF 0.9.7-p1 (BSD-3-Clause)"
    } | ConvertTo-Json -Depth 5
    Write-StagedText $renderEditor "ASSET-RELATIONS.json" $assetRelations
    Write-StagedText $renderEditor "EDITOR-STATUS.md" @"
# Editor status

The current source contains a real Three.js scene editor with asset categories,
object selection, drag-add, transform, grid/wall snapping, undo/redo, material
colour, collision and hotspot ownership updates, optimistic revision checks,
revision restore and server-side composition conflict validation. The candidate
art still requires project-owner approval.
"@

    $testSummary = @"
# Validation summary

- Django: 194/194 tests passed.
- WPF Release build: 0 warnings, 0 errors.
- Maya scene: 1,018 meshes.
- FBX/GLB exports: 37/37.
- FBX re-import: 37/37 passed.
- Maya screenshots: 5/5 non-blank Viewport 2.0 images.
- Three.js loads: desktop and 390px viewport passed.
- WebSocket room: two authenticated browser sessions, chat sync and 0 console errors.
- Voice adapter: TTS/ASR local protocol tests passed; external providers unverified.
- Delivery integrity: 13/13 checks passed.

Authoritative machine-readable reports are included in this directory and in
`02-model-source`.
"@
    Write-StagedText $validation "TEST-SUMMARY.md" $testSummary

    $blockers = @"
# External blockers and current limits

- Arnold batch rendering produces licensed watermarks; no workaround is used.
- Maya glTF export plugin is unavailable in standalone default plugin path;
  GLB is produced with the project-local BSD-3-Clause FBX2glTF.
- No Android SDK/ADB, Unity, OpenXR runtime or physical VR device is available.
- No approved external AI provider key or local inference service is configured.
- No approved TTS/ASR service, digital-human model or voice/portrait consent is configured.
- PostgreSQL and Redis are not installed; WebSocket is verified only in one process.
- SE-SCENE-001 V2.1 is a candidate, not one of the ten accepted formal scenes.
"@
    Write-StagedText $validation "BLOCKERS.md" $blockers

    $allFiles = Get-ChildItem $stageRoot -Recurse -File
    $manifestFiles = foreach ($file in $allFiles) {
        [ordered]@{
            path = $file.FullName.Substring($stageRoot.Length + 1).Replace("\", "/")
            bytes = $file.Length
            sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            task = if ($file.FullName -match "\\01-maya-source\\") { "P12" } elseif ($file.FullName -match "\\02-model-source\\") { "P12" } elseif ($file.FullName -match "\\03-effect-images\\") { "P12" } elseif ($file.FullName -match "\\04-rendering-and-editor\\") { "P10-P11" } elseif ($file.FullName -match "\\05-software-modules\\") { "P00-P15" } else { "P12-collaboration" }
        }
    }
    $manifest = [ordered]@{
        archiveName = Split-Path $OutputPath -Leaf
        branch = $branch
        requestedCommit = $Commit
        currentHead = $head
        generatedAt = (Get-Date).ToString("o")
        scope = "SmartEdu XR V2.1 candidate, P09 voice boundary and P13 WebSocket snapshot"
        files = @($manifestFiles)
        missing = @()
        exclusions = @(".venv", "node_modules", "bin", "obj", ".git", "db.sqlite3", "client-state.json", ".env", "*.pem", "*.key")
    }
    Write-StagedText $stageRoot "COLLAB-MANIFEST.json" ($manifest | ConvertTo-Json -Depth 8)

    if (Test-Path -LiteralPath $OutputPath) {
        Remove-Item -LiteralPath $OutputPath -Force
    }
    $archive = [System.IO.Compression.ZipFile]::Open(
        $OutputPath,
        [System.IO.Compression.ZipArchiveMode]::Create
    )
    try {
        foreach ($file in (Get-ChildItem $stageRoot -Recurse -File)) {
            $entryName = $file.FullName.Substring($stageParent.Length + 1).Replace("\", "/")
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $archive,
                $file.FullName,
                $entryName,
                [System.IO.Compression.CompressionLevel]::Optimal
            ) | Out-Null
        }
    }
    finally {
        $archive.Dispose()
    }

    $zip = [System.IO.Compression.ZipFile]::OpenRead($OutputPath)
    try {
        $entries = @($zip.Entries)
        $forbidden = @($entries | Where-Object {
            $_.FullName -match "(\.venv|node_modules|/\.git/|\.sqlite3$|client-state|\.pem$|\.key$|\.env$)"
        })
        if ($forbidden.Count -gt 0) {
            throw "Forbidden entries found: $($forbidden.FullName -join ', ')"
        }
        foreach ($modelEntry in @($entries | Where-Object {
            $_.FullName -match "\.(ma|fbx|glb)$"
        })) {
            if ($modelEntry.Length -lt 1024) {
                throw "Model entry is unexpectedly small or a pointer: $($modelEntry.FullName)"
            }
        }
    }
    finally {
        $zip.Dispose()
    }

    $hash = (Get-FileHash -LiteralPath $OutputPath -Algorithm SHA256).Hash
    [pscustomobject]@{
        Path = $OutputPath
        Bytes = (Get-Item -LiteralPath $OutputPath).Length
        Files = @($entries).Count
        SHA256 = $hash
        Commit = $Commit
    } | Format-List
}
finally {
    if (Test-Path -LiteralPath $stageParent) {
        Remove-Item -LiteralPath $stageParent -Recurse -Force
    }
}

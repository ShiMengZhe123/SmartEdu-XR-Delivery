param(
    [ValidateSet("source", "models-001", "models-002-005", "models-b")]
    [string]$Kind = "source",
    [string]$OutputPath = ""
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$root = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$commit = (& git -C $root rev-parse --short HEAD).Trim()
$outgoing = Join-Path $root "collaboration\outgoing"
New-Item -ItemType Directory -Path $outgoing -Force | Out-Null
if (-not $OutputPath) {
    $suffix = @{
        source = "source"
        "models-001" = "models-001"
        "models-002-005" = "models-002-005"
        "models-b" = "models-B"
    }[$Kind]
    $OutputPath = Join-Path $outgoing "SmartEdu-XR-$suffix-$commit.zip"
}
$OutputPath = [System.IO.Path]::GetFullPath($OutputPath)
if (-not $OutputPath.StartsWith([System.IO.Path]::GetFullPath($outgoing), [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "OutputPath must stay inside collaboration/outgoing"
}

$stageParent = Join-Path ([System.IO.Path]::GetTempPath()) ("smartedu-final-" + [Guid]::NewGuid().ToString("N"))
$stageRoot = Join-Path $stageParent "SmartEdu-XR-$Kind-$commit"
New-Item -ItemType Directory -Path $stageRoot -Force | Out-Null

function Should-Skip([string]$relative) {
    return (
        $relative -match "(\\|/)(__pycache__|\.git|\.runtime|\.venv|node_modules|bin|obj|staticfiles)(\\|/)" -or
        $relative -match "\.(pyc|pyo|sqlite3|log|zip|pem|key)$" -or
        $relative -match "\\\.fbm\\"
    )
}

function Copy-Filtered([string[]]$relativePaths, [string]$targetRoot = $stageRoot) {
    foreach ($relativePath in $relativePaths) {
        $source = Join-Path $root $relativePath
        if (-not (Test-Path -LiteralPath $source)) { continue }
        $files = if (Test-Path -LiteralPath $source -PathType Leaf) {
            @(Get-Item -LiteralPath $source)
        } else {
            @(Get-ChildItem -LiteralPath $source -Recurse -File)
        }
        foreach ($file in $files) {
            $relative = $file.FullName.Substring($root.Length).TrimStart("\")
            if (Should-Skip $relative) { continue }
            $destination = Join-Path $targetRoot $relative
            $parent = Split-Path $destination -Parent
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
            Copy-Item -LiteralPath $file.FullName -Destination $destination -Force
        }
    }
}

function Write-UTF8([string]$relative, [string]$content) {
    $destination = Join-Path $stageRoot $relative
    $parent = Split-Path $destination -Parent
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    [System.IO.File]::WriteAllText(
        $destination,
        $content,
        (New-Object System.Text.UTF8Encoding($false))
    )
}

try {
    $common = @(
        "AGENTS.md",
        "README.md",
        "requirements.txt",
        "requirements-production.txt",
        "docs\product-v1\requirements-matrix.md",
        "docs\product-v1\tasks-p00-p15.md",
        "docs\progress.md",
        "docs\external-blockers.md",
        "docs\multi-end-environment-checklist.md",
        "deploy",
        "integrations\ai",
        "integrations\voice",
        "collaboration\NEXT-CHATGPT-TASK.md",
        "collaboration\reviews\COLLAB-20261202-003-release-integration.md",
        "collaboration\integrated\COLLAB-20261202-003-release-integration.md"
    )
    if ($Kind -eq "source") {
        Copy-Filtered $common
        Copy-Filtered @(
            "apps",
            "config",
            "templates",
            "static",
            "tools",
            "tests",
            "docs",
            "artifacts\xr",
            "assets3d\maya\scripts",
            "assets3d\tests",
            "assets3d\manifests",
            "assets3d\preview",
            "delivery\3d\catalog.json",
            "delivery\ownership",
            "client"
        )
        Write-UTF8 "BUNDLE.md" @"
# SmartEdu XR source bundle

Commit: $commit

This bundle contains source, tests, deployment templates, scene scripts, preview
and validation code. Actual model binaries are in the separately named
models-001, models-002-005 and models-B ZIPs; the Windows client publish ZIP is
under delivery/windows-client in the project workspace.
"@
    } elseif ($Kind -eq "models-001") {
        Copy-Filtered @(
            "delivery\3d\SE-SCENE-001-V21-candidate-01",
            "delivery\3d\catalog.json"
        )
        Copy-Filtered @("assets3d\maya\scripts\build_se_scene_001_v21.py", "assets3d\maya\scripts\render_se_scene_001_v21_viewport.py", "assets3d\tests\validate_se_scene_001_v21_delivery.py")
    } elseif ($Kind -eq "models-002-005") {
        Copy-Filtered @(
            "delivery\3d\SE-SCENE-002",
            "delivery\3d\SE-SCENE-003",
            "delivery\3d\SE-SCENE-004",
            "delivery\3d\SE-SCENE-005",
            "delivery\3d\catalog.json"
        )
        Copy-Filtered @("assets3d\maya\scripts\build_curriculum_scenes.py", "assets3d\maya\scripts\render_curriculum_scene_viewport.py", "assets3d\tests\validate_curriculum_deliveries.py")
    } else {
        Copy-Filtered @(
            "delivery\3d\SE-SCENE-006",
            "delivery\3d\SE-SCENE-007",
            "delivery\3d\SE-SCENE-008",
            "delivery\3d\SE-SCENE-009",
            "delivery\3d\SE-SCENE-010",
            "delivery\3d\SE-DIGITAL-HUMAN-001",
            "delivery\3d\catalog.json"
        )
        Copy-Filtered @(
            "assets3d\maya\scripts\build_curriculum_scenes.py",
            "assets3d\maya\scripts\render_curriculum_scene_viewport.py",
            "assets3d\maya\scripts\build_digital_human.py",
            "assets3d\maya\scripts\render_digital_human_viewport.py",
            "assets3d\tests\validate_curriculum_deliveries.py",
            "assets3d\tests\validate_digital_human.py"
        )
        Write-UTF8 "DIGITAL-HUMAN.md" @"
# Digital-human technical candidate

SE-DIGITAL-HUMAN-001 is an original procedural Maya technical avatar with 19
joints, 16 meshes, 15 skin clusters, 12 animation curves, FBX and animated GLB.
It is not a production art or voice/portrait acceptance.
"@
    }

    $allFiles = Get-ChildItem -LiteralPath $stageRoot -Recurse -File
    $manifestFiles = foreach ($file in $allFiles) {
        $relative = $file.FullName.Substring($stageRoot.Length + 1).Replace("\", "/")
        [ordered]@{
            path = $relative
            bytes = $file.Length
            sha256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    $manifest = [ordered]@{
        bundle = $Kind
        archive = Split-Path $OutputPath -Leaf
        commit = $commit
        generatedAt = (Get-Date).ToString("o")
        files = @($manifestFiles)
        scope = if ($Kind -eq "source") { "source, tests, deployment and scene tooling" } else { "real Maya/FBX/GLB/renders; no LFS pointers" }
        missing = @()
        exclusions = @(".venv", ".runtime", ".git", "node_modules", "bin", "obj", "*.sqlite3", "*.pyc", "*.pem", "*.key", "*.log", "*.zip")
    }
    Write-UTF8 "COLLAB-MANIFEST.json" ($manifest | ConvertTo-Json -Depth 8)

    if (Test-Path -LiteralPath $OutputPath) { [System.IO.File]::Delete($OutputPath) }
    $archive = [System.IO.Compression.ZipFile]::Open($OutputPath, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($file in (Get-ChildItem -LiteralPath $stageRoot -Recurse -File)) {
            $entryName = $file.FullName.Substring($stageParent.Length + 1).Replace("\", "/")
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $archive, $file.FullName, $entryName,
                [System.IO.Compression.CompressionLevel]::Optimal
            ) | Out-Null
        }
    } finally {
        $archive.Dispose()
    }

    $inspection = [System.IO.Compression.ZipFile]::OpenRead($OutputPath)
    try {
        $entries = @($inspection.Entries)
        $forbidden = @($entries | Where-Object {
            $_.FullName -match "(\.venv|node_modules|/\.git/|\.sqlite3$|\.pem$|\.key$|\.env$)"
        })
        if ($forbidden.Count) { throw "Forbidden entries: $($forbidden.FullName -join ', ')" }
        foreach ($model in @($entries | Where-Object { $_.FullName -match "\.(ma|fbx|glb)$" })) {
            if ($model.Length -lt 1024) { throw "Model pointer or empty model: $($model.FullName)" }
        }
    } finally {
        $inspection.Dispose()
    }

    $zip = Get-Item -LiteralPath $OutputPath
    [pscustomobject]@{
        Bundle = $Kind
        Path = $zip.FullName
        Bytes = $zip.Length
        MiB = [Math]::Round($zip.Length / 1MB, 2)
        Files = $entries.Count
        SHA256 = (Get-FileHash -LiteralPath $zip.FullName -Algorithm SHA256).Hash
        Commit = $commit
    } | Format-List
} finally {
    if (Test-Path -LiteralPath $stageParent) {
        [System.IO.Directory]::Delete($stageParent, $true)
    }
}

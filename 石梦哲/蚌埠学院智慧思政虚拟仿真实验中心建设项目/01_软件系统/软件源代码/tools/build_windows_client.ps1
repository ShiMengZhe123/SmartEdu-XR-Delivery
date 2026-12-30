param(
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
$root = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$project = Join-Path $root "client\SmartEdu.Desktop\SmartEdu.Desktop.csproj"
$delivery = Join-Path $root "delivery\windows-client"
$publish = Join-Path $delivery "SmartEdu-XR-Windows-$Version"
$archive = Join-Path $delivery "SmartEdu-XR-Windows-$Version-win-x64.zip"

if (Test-Path -LiteralPath $publish) {
    [System.IO.Directory]::Delete($publish, $true)
}
New-Item -ItemType Directory -Path $delivery -Force | Out-Null
& dotnet publish $project `
    -c Release `
    -r win-x64 `
    --self-contained true `
    -p:PublishSingleFile=false `
    -o $publish `
    --nologo
if ($LASTEXITCODE -ne 0) { throw "WPF publish failed" }
if (Test-Path -LiteralPath $archive) { [System.IO.File]::Delete($archive) }
Compress-Archive -Path (Join-Path $publish "*") -DestinationPath $archive -CompressionLevel Optimal
$zip = Get-Item -LiteralPath $archive
[pscustomobject]@{
    Path = $zip.FullName
    Bytes = $zip.Length
    MiB = [Math]::Round($zip.Length / 1MB, 2)
    SHA256 = (Get-FileHash -LiteralPath $zip.FullName -Algorithm SHA256).Hash
} | Format-List

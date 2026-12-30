param(
    [Parameter(Mandatory=$true)][string]$InputPath,
    [Parameter(Mandatory=$true)][string]$OutputPath
)

$ErrorActionPreference = "Stop"
$input = [System.IO.Path]::GetFullPath($InputPath)
$output = [System.IO.Path]::GetFullPath($OutputPath)
if (-not [System.IO.File]::Exists($input)) { throw "Missing DOCX: $input" }
if ([System.IO.File]::Exists($output)) { [System.IO.File]::Delete($output) }

$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $document = $word.Documents.Open($input, $false, $true, $false)
    $document.ExportAsFixedFormat(
        $output,
        17,
        $false,
        0,
        0,
        0,
        0,
        0,
        $true,
        $true,
        0,
        $true,
        $true,
        $false
    )
    $document.Close($false)
}
finally {
    $word.Quit()
}
Get-Item -LiteralPath $output | Select-Object FullName, Length

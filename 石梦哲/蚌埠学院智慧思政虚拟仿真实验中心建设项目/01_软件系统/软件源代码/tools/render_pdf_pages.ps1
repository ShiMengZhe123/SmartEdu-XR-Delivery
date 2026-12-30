param(
    [Parameter(Mandatory=$true)][string]$PdfPath,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime] | Out-Null

$methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
$asTaskGeneric = (
    $methods |
        Where-Object {
            $_.Name -eq "AsTask" -and
            $_.IsGenericMethod -and
            $_.GetParameters().Count -eq 1 -and
            $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
        }
)[0]
$asTaskAction = (
    $methods |
        Where-Object {
            $_.Name -eq "AsTask" -and
            -not $_.IsGenericMethod -and
            $_.GetParameters().Count -eq 1
        }
)[0]

function Await-Operation($operation, $resultType) {
    $task = $asTaskGeneric.MakeGenericMethod($resultType).Invoke($null, @($operation))
    $task.Wait()
    $task.Result
}

function Wait-Action($action) {
    $task = $asTaskAction.Invoke($null, @($action))
    $task.Wait()
}

$pdf = [System.IO.Path]::GetFullPath($PdfPath)
$output = [System.IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Path $output -Force | Out-Null
Get-ChildItem -LiteralPath $output -Filter "page-*.png" -File -ErrorAction SilentlyContinue |
    Remove-Item -Force

$storageFile = Await-Operation `
    ([Windows.Storage.StorageFile]::GetFileFromPathAsync($pdf)) `
    ([Windows.Storage.StorageFile])
$document = Await-Operation `
    ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($storageFile)) `
    ([Windows.Data.Pdf.PdfDocument])

for ($index = 0; $index -lt $document.PageCount; $index++) {
    $page = $document.GetPage($index)
    $stream = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    try {
        Wait-Action ($page.RenderToStreamAsync($stream))
        $stream.Seek(0)
        $net = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
        $target = Join-Path $output ("page-{0:D2}.png" -f ($index + 1))
        $file = [System.IO.File]::Create($target)
        try {
            $net.CopyTo($file)
        }
        finally {
            $file.Dispose()
            $net.Dispose()
        }
    }
    finally {
        $stream.Dispose()
        $page.Dispose()
    }
}
[pscustomobject]@{
    Pdf = $pdf
    Pages = (Get-ChildItem -LiteralPath $output -Filter "page-*.png" -File).Count
    Output = $output
} | Format-List

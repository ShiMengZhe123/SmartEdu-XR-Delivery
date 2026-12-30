param(
    [Parameter(Mandatory = $true)]
    [string]$OutputDirectory
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$root = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$jpegCodec = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() |
    Where-Object { $_.MimeType -eq "image/jpeg" } |
    Select-Object -First 1
$encoderParams = New-Object Drawing.Imaging.EncoderParameters(1)
$encoderParams.Param[0] = New-Object Drawing.Imaging.EncoderParameter(
    [Drawing.Imaging.Encoder]::Quality,
    [long]68
)

$files = @(
    @{ Source = "assets3d\maya\renders\hall_visitor_eye.png"; Name = "hall_visitor_eye.jpg" },
    @{ Source = "assets3d\maya\renders\hall_gallery_wide.png"; Name = "hall_gallery_wide.jpg" },
    @{ Source = "docs\evidence\P06\threejs-glb-loaded.png"; Name = "threejs-glb-loaded.jpg" }
)

try {
    foreach ($item in $files) {
        $sourcePath = Join-Path $root $item.Source
        $targetPath = Join-Path $OutputDirectory $item.Name
        $source = [Drawing.Image]::FromFile($sourcePath)
        try {
            $bitmap = New-Object Drawing.Bitmap 960, 600
            try {
                $graphics = [Drawing.Graphics]::FromImage($bitmap)
                try {
                    $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                    $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::HighQuality
                    $graphics.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
                    $graphics.DrawImage($source, 0, 0, 960, 600)
                }
                finally {
                    $graphics.Dispose()
                }
                $bitmap.Save($targetPath, $jpegCodec, $encoderParams)
            }
            finally {
                $bitmap.Dispose()
            }
        }
        finally {
            $source.Dispose()
        }
    }
}
finally {
    $encoderParams.Dispose()
}

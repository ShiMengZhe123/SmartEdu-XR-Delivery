param(
    [Parameter(Mandatory = $true)]
    [string]$OutputDirectory
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null

function Convert-CodePoints {
    param([int[]]$Codes)
    return -join ($Codes | ForEach-Object { [char]$_ })
}

function New-LabelImage {
    param(
        [string]$Path,
        [int]$Width,
        [int]$Height,
        [string]$Title,
        [string]$Subtitle,
        [string]$Background,
        [string]$Foreground
    )

    $bitmap = New-Object Drawing.Bitmap $Width, $Height
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $graphics.Clear([Drawing.ColorTranslator]::FromHtml($Background))
        $titleSize = if ($Height -gt 500) { 150 } else { 72 }
        $subtitleSize = if ($Height -gt 500) { 64 } else { 42 }
        $titleFont = New-Object Drawing.Font("Microsoft YaHei UI", $titleSize, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
        $subtitleFont = New-Object Drawing.Font("Microsoft YaHei UI", $subtitleSize, [Drawing.FontStyle]::Regular, [Drawing.GraphicsUnit]::Pixel)
        $titleBrush = New-Object Drawing.SolidBrush([Drawing.ColorTranslator]::FromHtml($Foreground))
        $subtitleBrush = New-Object Drawing.SolidBrush([Drawing.ColorTranslator]::FromHtml("#EEE8DA"))
        $format = New-Object Drawing.StringFormat
        $format.Alignment = [Drawing.StringAlignment]::Center
        $format.LineAlignment = [Drawing.StringAlignment]::Center
        try {
            if ($Subtitle) {
                $titleRect = New-Object Drawing.RectangleF 0, ($Height * 0.18), $Width, ($Height * 0.42)
                $subtitleRect = New-Object Drawing.RectangleF 0, ($Height * 0.58), $Width, ($Height * 0.22)
                $graphics.DrawString($Title, $titleFont, $titleBrush, $titleRect, $format)
                $graphics.DrawString($Subtitle, $subtitleFont, $subtitleBrush, $subtitleRect, $format)
            }
            else {
                $graphics.DrawString($Title, $titleFont, $titleBrush, (New-Object Drawing.RectangleF 0, 0, $Width, $Height), $format)
            }
        }
        finally {
            $format.Dispose()
            $titleBrush.Dispose()
            $subtitleBrush.Dispose()
            $titleFont.Dispose()
            $subtitleFont.Dispose()
        }
        $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    }
    finally {
        $graphics.Dispose()
        $bitmap.Dispose()
    }
}

New-LabelImage `
    -Path (Join-Path $OutputDirectory "hero_inscription.png") `
    -Width 2048 -Height 640 `
    -Title (Convert-CodePoints @(0x515A,0x53F2,0x6559,0x80B2,0x5C55,0x9986)) `
    -Subtitle ((Convert-CodePoints @(0x521D,0x5FC3)) + " / " + (Convert-CodePoints @(0x4F7F,0x547D)) + " / " + (Convert-CodePoints @(0x5F81,0x7A0B))) `
    -Background "#351016" -Foreground "#D8BE83"

$labels = @(
    @{ Name = "panel_01.png"; Title = (Convert-CodePoints @(0x661F,0x706B,0x521D,0x71C3)); Background = "#071B32" },
    @{ Name = "panel_02.png"; Title = (Convert-CodePoints @(0x4F1F,0x5927,0x8F6C,0x6298)); Background = "#071B32" },
    @{ Name = "panel_03.png"; Title = (Convert-CodePoints @(0x590D,0x5174,0x5F81,0x7A0B)); Background = "#071B32" },
    @{ Name = "panel_04.png"; Title = (Convert-CodePoints @(0x65F6,0x4EE3,0x7B54,0x5377)); Background = "#071B32" }
)

foreach ($label in $labels) {
    New-LabelImage `
        -Path (Join-Path $OutputDirectory $label.Name) `
        -Width 1024 -Height 512 `
        -Title $label.Title `
        -Subtitle "" `
        -Background $label.Background `
        -Foreground "#D8BE83"
}

param(
    [Parameter(Mandatory)][string]$AndroidJar,
    [Parameter(Mandatory)][string]$Aapt2,
    [Parameter(Mandatory)][string]$R8,
    [Parameter(Mandatory)][string]$ApkSig,
    [Parameter(Mandatory)][string]$Output
)

$ErrorActionPreference = 'Stop'
$AndroidJar = (Resolve-Path -LiteralPath $AndroidJar).Path
$Aapt2 = (Resolve-Path -LiteralPath $Aapt2).Path
$R8 = (Resolve-Path -LiteralPath $R8).Path
$ApkSig = (Resolve-Path -LiteralPath $ApkSig).Path
$Output = [IO.Path]::GetFullPath($Output)
$working = Join-Path $Output ('compile-' + [guid]::NewGuid().ToString('N'))
$classes = Join-Path $working 'classes'
$dex = Join-Path $working 'dex'
New-Item -ItemType Directory -Path $classes,$dex -Force | Out-Null
$src = Join-Path $PSScriptRoot 'src\main'
$resources = Join-Path $working 'resources.zip'
$apk = Join-Path $working 'resources.apk'
$unsigned = Join-Path $working 'unsigned.apk'

function Invoke-Checked($command, [string[]]$arguments) {
    & $command @arguments
    if ($LASTEXITCODE -ne 0) { throw "Build command failed: $command ($LASTEXITCODE)" }
}

Invoke-Checked $Aapt2 @('compile','--dir',(Join-Path $src 'res'),'-o',$resources)
Invoke-Checked $Aapt2 @('link','-o',$apk,'-I',$AndroidJar,'--manifest',(Join-Path $src 'AndroidManifest.xml'),$resources)
$sources = @(Get-ChildItem -LiteralPath (Join-Path $src 'java') -Recurse -Filter '*.java' -File | ForEach-Object FullName)
Invoke-Checked javac (@('--release','11','-encoding','UTF-8','-classpath',$AndroidJar,'-d',$classes) + $sources)
$program = Join-Path $working 'program.jar'
Invoke-Checked jar @('cf',$program,'-C',$classes,'.')
Invoke-Checked java @('-cp',$R8,'com.android.tools.r8.D8','--min-api','26','--lib',$AndroidJar,'--output',$dex,$program)
Copy-Item -LiteralPath $apk -Destination $unsigned
Invoke-Checked jar @('uf',$unsigned,'-C',$dex,'classes.dex')
$keystore = Join-Path $Output 'development.keystore'
if (!(Test-Path -LiteralPath $keystore)) {
    Invoke-Checked keytool @('-genkeypair','-keystore',$keystore,'-storetype','PKCS12',
        '-storepass','android','-keypass','android','-alias','smartedu-debug','-keyalg','RSA',
        '-keysize','2048','-validity','365','-dname','CN=SmartEdu XR Development')
}
$deliverable = Join-Path $Output 'SmartEdu-XR-Android-debug.apk'
Invoke-Checked java @('-cp',$ApkSig,(Join-Path $PSScriptRoot 'tools\SignApk.java'),$unsigned,$deliverable,$keystore)
Get-FileHash -LiteralPath $deliverable -Algorithm SHA256

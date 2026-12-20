$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
$bt='C:\Android\Sdk\build-tools\35.0.0'
$platform='C:\Android\Sdk\platforms\android-36\android.jar'
function Invoke-OdinBuildStep($exe,[string[]]$argv){ & $exe @argv; if($LASTEXITCODE -ne 0){throw "Failed $exe"} }
$private=Join-Path $PSScriptRoot 'private'
New-Item -ItemType Directory -Path $private -Force|Out-Null
$nums=Get-Content -Raw -LiteralPath "$private\recipients.json"|ConvertFrom-Json
if($nums.Count -ne 2 -or $nums[0] -eq $nums[1] -or ($nums -notmatch '^\+1[0-9]{10}$')){throw 'Invalid pair'}
$src='package com.echoop.odinthor.solar; final class Destinations {static final String[] NUMBERS={"'+$nums[0]+'","'+$nums[1]+'"};}'
[IO.File]::WriteAllText("$private\Destinations.java",$src)
Set-Location $private
New-Item -ItemType Directory -Path classes -Force|Out-Null
Invoke-OdinBuildStep javac @('-encoding','UTF-8','--release','17','-cp',$platform,'-d','classes','..\Main.java','Destinations.java')
Invoke-OdinBuildStep jar @('cf','app.jar','-C','classes','.')
Invoke-OdinBuildStep "$bt\d8.bat" @('--min-api','33','--lib',$platform,'--output','.','app.jar')
Invoke-OdinBuildStep "$bt\aapt2.exe" @('link','-o','base.apk','-I',$platform,'--manifest','..\AndroidManifest.xml')
Invoke-OdinBuildStep "$bt\aapt.exe" @('add','base.apk','classes.dex')
Invoke-OdinBuildStep "$bt\zipalign.exe" @('-f','4','base.apk','aligned.apk')
if(!(Test-Path solar.p12)){
 if(!(Test-Path pass.txt)){[IO.File]::WriteAllText("$private\pass.txt",[guid]::NewGuid().ToString('N'))}
 Invoke-OdinBuildStep keytool @('-genkeypair','-alias','odin','-keystore','solar.p12','-storepass:file','pass.txt','-keyalg','RSA','-keysize','3072','-validity','10000','-dname','CN=ODINTHOR Private')
}
Invoke-OdinBuildStep "$bt\apksigner.bat" @('sign','--ks','solar.p12','--ks-pass','file:pass.txt','--out','Solar.apk','aligned.apk')
Invoke-OdinBuildStep "$bt\apksigner.bat" @('verify','--verbose','Solar.apk')

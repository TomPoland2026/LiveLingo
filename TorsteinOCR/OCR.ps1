#requires -Version 5.1
param([Parameter(Mandatory=$true)][string]$Path,[string]$Language='auto',[string]$Target='',
      [int]$FirstPage=1,[int]$MaxPages=20,[string]$Output='')
$ErrorActionPreference='Stop'
Import-Module (Join-Path $PSScriptRoot 'OcrEngine.psm1') -Force
if([IO.Path]::GetExtension($Path) -eq '.pdf'){$r=Invoke-TorsteinPdf $Path $Language $FirstPage $MaxPages}
else{$r=Invoke-TorsteinImage $Path $Language}
$text=$r.Text
if($Target){$text=Convert-TorsteinText $text $Target ($r.Language -split '-')[0]}
if($Output){[IO.File]::WriteAllText([IO.Path]::GetFullPath($Output),$text,[Text.UTF8Encoding]::new($true))}
else{$text}

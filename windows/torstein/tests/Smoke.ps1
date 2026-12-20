#requires -Version 5.1
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=Split-Path $PSScriptRoot -Parent
Import-Module (Join-Path $root 'OcrEngine.psm1') -Force
function Assert($truth,[string]$message){if(-not $truth){throw $message}}
$installed=@(Get-TorsteinLanguages)
$installed|Format-Table -AutoSize|Out-Host
$en=$installed|Where-Object {$_.Tag -like 'en-*'}|Select-Object -First 1
if(-not $en){throw 'English OCR capability not installed on Windows runner.'}
$dir=Join-Path ([IO.Path]::GetTempPath()) ('torstein-test-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item $dir -ItemType Directory)
function New-TestImage([string]$Path,[string]$Text,[int]$Width,[int]$Height,[int]$FontSize){
    $bmp=[Drawing.Bitmap]::new($Width,$Height)
    $g=[Drawing.Graphics]::FromImage($bmp);$font=[Drawing.Font]::new('Arial',$FontSize,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    try{
        $g.Clear([Drawing.Color]::White)
        $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $g.DrawString($Text,$font,[Drawing.Brushes]::Black,35,30)
        $bmp.Save($Path,[Drawing.Imaging.ImageFormat]::Png)
    }finally{$font.Dispose();$g.Dispose();$bmp.Dispose()}
}
try{
    $image=Join-Path $dir 'test.png'
    New-TestImage $image 'Torstein OCR automatic recognition' 1500 200 65
    $r=Invoke-TorsteinImage $image $en.Tag
    Write-Output "IMAGE OCR: $($r.Text)"
    Assert ($r.Text -match 'automatic recognition') 'English recognition failed.'
    $large=Join-Path $dir 'wide.png'
    New-TestImage $large 'Offline recognition' 5500 500 180
    $r=Invoke-TorsteinImage $large $en.Tag
    Write-Output "LARGE OCR: $($r.Text)"
    Assert ($r.Text -match 'Offline recognition') 'Resized image recognition failed.'
    $fixture=Join-Path $PSScriptRoot 'two_pages.pdf'
    $pdf=Invoke-TorsteinPdf $fixture $en.Tag 2 1
    Write-Output "PDF OCR: $($pdf.Text)"
    Assert ($pdf.TotalPages -eq 2 -and $pdf.LastPage -eq 2 -and $pdf.Text -match 'Second page') 'PDF render/recognition failed.'
    $pieces=@(Split-TorsteinText ('hello world '*200) 100)
    Assert (($pieces -join '') -eq ('hello world '*200)) 'Translation chunk preservation failed.'
    $srt=ConvertTo-TorsteinSrt @([pscustomobject]@{Start=1.5;End=3.25;Text='test'})
    Assert ($srt -match '00:00:01,500 --> 00:00:03,250') 'SRT formatting failed.'
    $pol=$installed|Where-Object {$_.Tag -like 'pl-*'}|Select-Object -First 1
    if($pol){
        $p=Join-Path $dir 'polish.png';New-TestImage $p 'Dzień dobry, Polska' 1200 240 60
        $r=Invoke-TorsteinImage $p $pol.Tag;Write-Output "POLISH OCR: $($r.Text)"
        Assert ($r.Text -match 'Dzień dobry') 'Polish recognition failed.'
    }else{Write-Output 'Optional Polish language capability absent.'}
    # Initialize the exact GUI, controls and background runspace.
    & (Join-Path $root 'TorsteinOCR.ps1') -SmokeUI
    Write-Output 'TORSTEIN SMOKE TESTS PASSED'
}finally{Remove-Item $dir -Recurse -Force}

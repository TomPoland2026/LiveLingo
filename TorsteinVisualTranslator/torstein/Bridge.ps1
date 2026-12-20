$ErrorActionPreference='Stop'
$OutputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Import-Module (Join-Path $PSScriptRoot 'OcrEngine.psm1') -Force
function Send-Response($value){
    $json=ConvertTo-Json -InputObject $value -Depth 8 -Compress
    [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
}
$engines=@{}
$resolved=@{}
while($null -ne ($line=[Console]::ReadLine())){
    try{
        $request=ConvertFrom-Json $line
        if($request.action -eq 'quit'){break}
        if($request.action -eq 'languages'){Send-Response @{ok=$true;languages=@(Get-TorsteinLanguages)};continue}
        if($request.action -eq 'pdf'){Export-TorsteinPdfPage ([string]$request.path) ([int]$request.page) ([string]$request.output);Send-Response @{ok=$true};continue}
        if($request.action -eq 'camera'){Export-TorsteinCameraPhoto ([string]$request.output);Send-Response @{ok=$true};continue}
        if($request.action -ne 'layout'){throw 'Unknown OCR action.'}
        $tag=[string]$request.language
        if($tag -ne 'auto' -and -not $resolved.ContainsKey($tag)){
            $lang=Get-TorsteinLanguages | Where-Object {$_.Tag -eq $tag -or $_.Tag.Split('-')[0] -eq $tag} | Select-Object -First 1
            if(-not $lang){throw "Brak pakietu OCR Windows dla $tag. Dodaj go w Ustawienia → Czas i język → Język i region."}
            $resolved[$tag]=$lang.Tag
        }
        if($resolved.ContainsKey($tag)){$tag=$resolved[$tag]}
        if(-not $engines.ContainsKey($tag)){$engines[$tag]=Get-TorsteinEngine $tag}
        $r=Invoke-TorsteinLayout ([string]$request.path) $tag ($engines[$tag])
        Send-Response @{ok=$true;result=$r}
    }catch{Send-Response @{ok=$false;error=$_.Exception.Message}}
}

# Native Torstein OCR bridge; newline JSON request and UTF-8 base64 JSON response.
$ErrorActionPreference='Stop'
$OutputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Import-Module (Join-Path $PSScriptRoot 'OcrEngine.psm1') -Force
function Send-Response($value){
    $json=ConvertTo-Json -InputObject $value -Depth 6 -Compress
    [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
}
while($null -ne ($line=[Console]::ReadLine())){
    try{
        $request=ConvertFrom-Json $line
        if($request.action -eq 'quit'){break}
        if($request.action -eq 'languages'){Send-Response @{ok=$true;languages=@(Get-TorsteinLanguages)};continue}
        if($request.action -ne 'image'){throw 'Unknown OCR action.'}
        $tag=[string]$request.language
        if($tag -ne 'auto'){
            $lang=Get-TorsteinLanguages | Where-Object {$_.Tag -eq $tag -or $_.Tag.Split('-')[0] -eq $tag} | Select-Object -First 1
            if(-not $lang){throw "Brak pakietu OCR Windows dla $tag. Dodaj go w Ustawienia → Czas i język → Język i region lub wybierz Tesseract."}
            $tag=$lang.Tag
        }
        $r=Invoke-TorsteinImage ([string]$request.path) $tag
        Send-Response @{ok=$true;text=$r.Text;language=$r.Language}
    }catch{Send-Response @{ok=$false;error=$_.Exception.Message}}
}

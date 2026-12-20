# Windows desktop speech synthesis. No network, audio input, or external service.
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
function Send-Response($value){
    $json=ConvertTo-Json -InputObject $value -Depth 5 -Compress
    [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
}
function Select-LocalVoice($synth,$language){
    $lang=([string]$language).Split('-')[0]
    $voice=$synth.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $lang} | Select-Object -First 1
    if($null -eq $voice){throw "Brak glosu Windows ($language). Dodaj glos w ustawieniach mowy Windows."}
    $synth.SelectVoice($voice.VoiceInfo.Name)
}
$synth=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    while($null -ne ($line=[Console]::ReadLine())){
        try{
            $request=ConvertFrom-Json $line
            switch($request.action){
                'quit' { break }
                'ping' { Send-Response @{ok=$true} }
                'voices' {
                    $voices=@($synth.GetInstalledVoices() | Where-Object {$_.Enabled} | ForEach-Object {$_.VoiceInfo.Culture.Name})
                    Send-Response @{ok=$true;voices=$voices}
                }
                'stop' { $synth.SpeakAsyncCancelAll();Send-Response @{ok=$true} }
                'speak' {
                    $synth.SpeakAsyncCancelAll()
                    Select-LocalVoice $synth $request.language
                    $synth.Rate=[Math]::Max(-10,[Math]::Min(10,[int]$request.rate))
                    $synth.Volume=100
                    $synth.SetOutputToDefaultAudioDevice()
                    $null=$synth.SpeakAsync([string]$request.text)
                    Send-Response @{ok=$true}
                }
                'probe' {
                    $probe=New-Object System.Speech.Synthesis.SpeechSynthesizer
                    $stream=New-Object System.IO.MemoryStream
                    try{
                        Select-LocalVoice $probe $request.language
                        $probe.SetOutputToWaveStream($stream)
                        $probe.Speak([string]$request.text)
                        Send-Response @{ok=$true;bytes=$stream.Length}
                    }finally{$probe.Dispose();$stream.Dispose()}
                }
                default { throw 'Unknown speech action' }
            }
            if($request.action -eq 'quit'){break}
        }catch{Send-Response @{ok=$false;error=$_.Exception.Message}}
    }
}finally{$synth.SpeakAsyncCancelAll();$synth.Dispose()}

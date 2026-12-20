# Torstein OCR 1.0; Windows PowerShell 5.1, Windows native recognition.
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.FileAccessMode, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapTransform, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapPixelFormat, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapAlphaMode, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.ExifOrientationMode, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.ColorManagementMode, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType=WindowsRuntime]
$null = [Windows.Data.Pdf.PdfPageRenderOptions, Windows.Data.Pdf, ContentType=WindowsRuntime]
$methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
$script:asTaskOperation = $methods | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetGenericArguments().Length -eq 1 -and $_.GetParameters().Length -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
$script:asTaskAction = $methods | Where-Object {
    $_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and $_.GetParameters().Length -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction'
} | Select-Object -First 1
function Wait-TorsteinWinRT {
    param([Parameter(Mandatory=$true)]$Operation,[Type]$ResultType,[int]$TimeoutSeconds=45)
    if ($ResultType) {
        $task = $script:asTaskOperation.MakeGenericMethod($ResultType).Invoke($null,@($Operation))
    } else {
        $task = $script:asTaskAction.Invoke($null,@($Operation))
    }
    if (-not $task.Wait([TimeSpan]::FromSeconds($TimeoutSeconds))) { throw 'Operacja Windows trwa zbyt długo.' }
    if ($ResultType) { return $task.GetAwaiter().GetResult() }
    $task.GetAwaiter().GetResult()
}
function Get-TorsteinLanguages {
    foreach ($lang in [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages) {
        [pscustomobject]@{ Tag=$lang.LanguageTag; Name=$lang.DisplayName }
    }
}
function Get-TorsteinEngine {
    param([string]$Language='auto')
    if ($Language -eq 'auto') {
        $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
        if (-not $engine) {
            $available=@([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages)
            if ($available.Count -gt 0) { $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($available[0]) }
        }
    }
    else {
        $lang=[Windows.Globalization.Language]::new($Language)
        $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
    }
    if (-not $engine) { throw 'Brak modelu rozpoznawania dla wybranego języka. Otwórz Ustawienia Windows → Czas i język → Język i region, dodaj pakiet z rozpoznawaniem tekstu.' }
    return $engine
}
function Invoke-TorsteinStream {
    param([Parameter(Mandatory=$true)]$Stream,[Parameter(Mandatory=$true)]$Engine)
    $Stream.Seek(0)
    $decoder=Wait-TorsteinWinRT ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($Stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $max=[int][Windows.Media.Ocr.OcrEngine]::MaxImageDimension
    $transform=[Windows.Graphics.Imaging.BitmapTransform]::new()
    $w=[int]$decoder.PixelWidth; $h=[int]$decoder.PixelHeight
    # Improve small subtitle screenshots; cap both dimensions to the native engine limit.
    $scale=[Math]::Min(1.0,[double]$max/[Math]::Max($w,$h))
    if ($h -lt 180 -and $scale -eq 1.0) { $scale=[Math]::Min(2.0,[double]$max/[Math]::Max($w,$h)) }
    $transform.ScaledWidth=[uint32][Math]::Max(1,[Math]::Floor($w*$scale))
    $transform.ScaledHeight=[uint32][Math]::Max(1,[Math]::Floor($h*$scale))
    $bitmap=Wait-TorsteinWinRT ($decoder.GetSoftwareBitmapAsync(
        [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,
        [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied,
        $transform,
        [Windows.Graphics.Imaging.ExifOrientationMode]::RespectExifOrientation,
        [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage
    )) ([Windows.Graphics.Imaging.SoftwareBitmap])
    try {
        $result=Wait-TorsteinWinRT ($Engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        $lines=@($result.Lines | ForEach-Object {$_.Text})
        [pscustomobject]@{ Text=($lines -join "`r`n"); Language=$Engine.RecognizerLanguage.LanguageTag; Lines=$lines.Count }
    } finally { $bitmap.Dispose() }
}
function Invoke-TorsteinImage {
    param([Parameter(Mandatory=$true)][string]$Path,[string]$Language='auto')
    $full=[IO.Path]::GetFullPath($Path)
    if (-not [IO.File]::Exists($full)) { throw "Nie znaleziono pliku: $full" }
    $engine=Get-TorsteinEngine $Language
    $file=Wait-TorsteinWinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync($full)) ([Windows.Storage.StorageFile])
    $stream=Wait-TorsteinWinRT ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try { Invoke-TorsteinStream $stream $engine } finally { $stream.Dispose() }
}
function Invoke-TorsteinPdf {
    param([Parameter(Mandatory=$true)][string]$Path,[string]$Language='auto',
          [ValidateRange(1,100000)][int]$FirstPage=1,[ValidateRange(1,100)][int]$MaxPages=20)
    $full=[IO.Path]::GetFullPath($Path)
    $engine=Get-TorsteinEngine $Language
    $file=Wait-TorsteinWinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync($full)) ([Windows.Storage.StorageFile])
    $pdf=Wait-TorsteinWinRT ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
    $total=[int]$pdf.PageCount
    if ($FirstPage -gt $total){throw "PDF ma tylko $total stron."}
    $last=[Math]::Min($total,$FirstPage+$MaxPages-1)
    $pages=New-Object 'System.Collections.Generic.List[object]'
    for ($i=$FirstPage; $i -le $last; $i++) {
        $page=$pdf.GetPage([uint32]($i-1))
        $stream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
        try {
            $opts=[Windows.Data.Pdf.PdfPageRenderOptions]::new()
            $max=[Math]::Min(2600,[int][Windows.Media.Ocr.OcrEngine]::MaxImageDimension)
            $ratio=[double]$max/[Math]::Max($page.Size.Width,$page.Size.Height)
            $opts.DestinationWidth=[uint32][Math]::Max(1,[Math]::Round($page.Size.Width*$ratio))
            $opts.DestinationHeight=[uint32][Math]::Max(1,[Math]::Round($page.Size.Height*$ratio))
            Wait-TorsteinWinRT ($page.RenderToStreamAsync($stream,$opts))
            $ocr=Invoke-TorsteinStream $stream $engine
            $pages.Add([pscustomobject]@{ Page=$i; Text=$ocr.Text })
        } finally { $stream.Dispose(); $page.Dispose() }
    }
    $text=($pages | ForEach-Object { "— Strona $($_.Page) —`r`n$($_.Text)" }) -join "`r`n`r`n"
    [pscustomobject]@{Text=$text; Language=$engine.RecognizerLanguage.LanguageTag; Pages=$pages.ToArray(); TotalPages=$total; LastPage=$last}
}
function Invoke-TorsteinCamera {
    param([string]$Language='auto')
    # One explicit photo, no background or audio capture.
    $null=[Windows.Media.Capture.MediaCapture,Windows.Media.Capture,ContentType=WindowsRuntime]
    $null=[Windows.Media.Capture.MediaCaptureInitializationSettings,Windows.Media.Capture,ContentType=WindowsRuntime]
    $null=[Windows.Media.Capture.StreamingCaptureMode,Windows.Media.Capture,ContentType=WindowsRuntime]
    $null=[Windows.Media.MediaProperties.ImageEncodingProperties,Windows.Media.MediaProperties,ContentType=WindowsRuntime]
    $engine=Get-TorsteinEngine $Language
    $camera=[Windows.Media.Capture.MediaCapture]::new()
    $stream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    try {
        $settings=[Windows.Media.Capture.MediaCaptureInitializationSettings]::new()
        $settings.StreamingCaptureMode=[Windows.Media.Capture.StreamingCaptureMode]::Video
        Wait-TorsteinWinRT ($camera.InitializeAsync($settings))
        Wait-TorsteinWinRT ($camera.CapturePhotoToStreamAsync([Windows.Media.MediaProperties.ImageEncodingProperties]::CreateJpeg(),$stream))
        Invoke-TorsteinStream $stream $engine
    } finally { $stream.Dispose(); $camera.Dispose() }
}
function Split-TorsteinText {
    param([AllowEmptyString()][string]$Text,[int]$Limit=1500)
    if ($Limit -lt 20) { throw 'Nieprawidłowy limit.' }
    while ($Text.Length -gt $Limit) {
        $start=$Text.Substring(0,$Limit)
        $cut=$start.LastIndexOf("`n")
        if ($cut -lt $Limit/2) {$cut=$start.LastIndexOf(' ')}
        if ($cut -lt $Limit/2) {$cut=$Limit-1}
        if ([char]::IsHighSurrogate($Text[$cut])) {$cut--}
        $cut++
        $Text.Substring(0,$cut)
        $Text=$Text.Substring($cut)
    }
    if ($Text.Length) { $Text }
}
function Convert-TorsteinText {
    param([AllowEmptyString()][string]$Text,[string]$Target='pl',[string]$Source='auto')
    if ([string]::IsNullOrWhiteSpace($Text)) { return '' }
    if ($Target -notmatch '^[a-z]{2,3}(-[A-Z]{2})?$') {throw 'Nieprawidłowy język tłumaczenia.'}
    if ($Source -ne 'auto' -and $Source -notmatch '^[a-z]{2,3}(-[A-Z]{2})?$') {$Source='auto'}
    if ($Source -eq $Target) {return $Text}
    $out=New-Object 'System.Collections.Generic.List[string]'
    foreach ($piece in @(Split-TorsteinText $Text)) {
        $query=[Uri]::EscapeDataString($piece)
        $url="https://translate.googleapis.com/translate_a/single?client=gtx&sl=$Source&tl=$Target&dt=t&q=$query"
        $response=Invoke-RestMethod -Uri $url -TimeoutSec 15 -ErrorAction Stop
        $result=($response[0] | ForEach-Object { if ($_ -and $_[0]) { [string]$_[0] } }) -join ''
        if ([string]::IsNullOrWhiteSpace($result)) { throw 'Usługa nie zwróciła tłumaczenia.' }
        $out.Add($result)
    }
    $out -join "`r`n"
}
function Get-TorsteinSrtStamp {
    param([double]$Seconds)
    $ms=[long][Math]::Max(0,[Math]::Round($Seconds*1000))
    '{0:00}:{1:00}:{2:00},{3:000}' -f [Math]::Floor($ms/3600000),[Math]::Floor(($ms%3600000)/60000),[Math]::Floor(($ms%60000)/1000),($ms%1000)
}
function ConvertTo-TorsteinSrt {
    param([object[]]$Cues)
    $out=New-Object 'System.Collections.Generic.List[string]'
    $index=0
    foreach($cue in $Cues){
        if([string]::IsNullOrWhiteSpace($cue.Text) -or $cue.End -le $cue.Start){continue}
        $index++
        $out.Add(("{0}`r`n{1} --> {2}`r`n{3}" -f $index,(Get-TorsteinSrtStamp $cue.Start),(Get-TorsteinSrtStamp $cue.End),$cue.Text.Trim()))
    }
    ($out -join "`r`n`r`n")+"`r`n"
}
Export-ModuleMember -Function Get-TorsteinLanguages,Invoke-TorsteinImage,Invoke-TorsteinPdf,Invoke-TorsteinCamera,Convert-TorsteinText,ConvertTo-TorsteinSrt,Get-TorsteinSrtStamp,Split-TorsteinText

# Spatial OCR used by Visual Translator, separate from LiveLingo.
function Invoke-TorsteinLayout {
    param([Parameter(Mandatory=$true)][string]$Path,[string]$Language='auto',[object]$CachedEngine=$null)
    $engine=$CachedEngine
    if($null -eq $engine){$engine=Get-TorsteinEngine $Language}
    $file=Wait-TorsteinWinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync([IO.Path]::GetFullPath($Path))) ([Windows.Storage.StorageFile])
    $stream=Wait-TorsteinWinRT ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder=Wait-TorsteinWinRT ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $w=[int]$decoder.PixelWidth;$h=[int]$decoder.PixelHeight
        $max=[int][Windows.Media.Ocr.OcrEngine]::MaxImageDimension
        $scale=[Math]::Min(1.0,[double]$max/[Math]::Max($w,$h))
        if ($h -lt 200 -and $scale -eq 1.0) {$scale=[Math]::Min(2.0,[double]$max/[Math]::Max($w,$h))}
        $transform=[Windows.Graphics.Imaging.BitmapTransform]::new()
        $transform.ScaledWidth=[uint32][Math]::Max(1,[Math]::Floor($w*$scale))
        $transform.ScaledHeight=[uint32][Math]::Max(1,[Math]::Floor($h*$scale))
        $bitmap=Wait-TorsteinWinRT ($decoder.GetSoftwareBitmapAsync(
            [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,
            [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied,
            $transform,
            [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation,
            [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage
        )) ([Windows.Graphics.Imaging.SoftwareBitmap])
        try {
            $result=Wait-TorsteinWinRT ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
            $sx=$w/[double]$bitmap.PixelWidth; $sy=$h/[double]$bitmap.PixelHeight
            $lines=New-Object 'System.Collections.Generic.List[object]'
            foreach($line in $result.Lines){
                $words=@($line.Words)
                if($words.Count -eq 0 -or [string]::IsNullOrWhiteSpace($line.Text)){continue}
                $x1=[double]::PositiveInfinity;$y1=[double]::PositiveInfinity;$x2=0.0;$y2=0.0
                foreach($word in $words){
                    $r=$word.BoundingRect
                    $x1=[Math]::Min($x1,[double]$r.X);$y1=[Math]::Min($y1,[double]$r.Y)
                    $x2=[Math]::Max($x2,[double]($r.X+$r.Width));$y2=[Math]::Max($y2,[double]($r.Y+$r.Height))
                }
                $lines.Add([pscustomobject]@{text=[string]$line.Text;box=@([int][Math]::Floor($x1*$sx),[int][Math]::Floor($y1*$sy),[int][Math]::Ceiling($x2*$sx),[int][Math]::Ceiling($y2*$sy))})
            }
            [pscustomobject]@{width=$w;height=$h;language=$engine.RecognizerLanguage.LanguageTag;lines=$lines.ToArray()}
        }finally{$bitmap.Dispose()}
    }finally{$stream.Dispose()}
}
function Copy-TorsteinStreamToFile {
    param($Stream,[string]$Output)
    $Stream.Seek(0)
    $net=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($Stream)
    $dest=[IO.File]::Create($Output)
    try{$net.CopyTo($dest)}finally{$dest.Dispose();$net.Dispose()}
}
function Export-TorsteinPdfPage {
    param([string]$Path,[int]$Page,[string]$Output)
    $file=Wait-TorsteinWinRT ([Windows.Storage.StorageFile]::GetFileFromPathAsync([IO.Path]::GetFullPath($Path))) ([Windows.Storage.StorageFile])
    $pdf=Wait-TorsteinWinRT ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
    if($Page -lt 1 -or $Page -gt [int]$pdf.PageCount){throw "PDF: dostępne strony 1–$($pdf.PageCount)."}
    $p=$pdf.GetPage([uint32]($Page-1));$stream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    try{
        $max=2600;$ratio=[double]$max/[Math]::Max($p.Size.Width,$p.Size.Height)
        $opts=[Windows.Data.Pdf.PdfPageRenderOptions]::new()
        $opts.DestinationWidth=[uint32][Math]::Max(1,[Math]::Round($p.Size.Width*$ratio))
        $opts.DestinationHeight=[uint32][Math]::Max(1,[Math]::Round($p.Size.Height*$ratio))
        Wait-TorsteinWinRT ($p.RenderToStreamAsync($stream,$opts))
        Copy-TorsteinStreamToFile $stream $Output
    }finally{$stream.Dispose();$p.Dispose()}
}
function Export-TorsteinCameraPhoto {
    param([string]$Output)
    $null=[Windows.Media.Capture.MediaCapture,Windows.Media.Capture,ContentType=WindowsRuntime]
    $null=[Windows.Media.Capture.MediaCaptureInitializationSettings,Windows.Media.Capture,ContentType=WindowsRuntime]
    $null=[Windows.Media.Capture.StreamingCaptureMode,Windows.Media.Capture,ContentType=WindowsRuntime]
    $null=[Windows.Media.MediaProperties.ImageEncodingProperties,Windows.Media.MediaProperties,ContentType=WindowsRuntime]
    $camera=[Windows.Media.Capture.MediaCapture]::new();$stream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    try{
        $settings=[Windows.Media.Capture.MediaCaptureInitializationSettings]::new()
        $settings.StreamingCaptureMode=[Windows.Media.Capture.StreamingCaptureMode]::Video
        Wait-TorsteinWinRT ($camera.InitializeAsync($settings))
        Wait-TorsteinWinRT ($camera.CapturePhotoToStreamAsync([Windows.Media.MediaProperties.ImageEncodingProperties]::CreateJpeg(),$stream))
        Copy-TorsteinStreamToFile $stream $Output
    }finally{$stream.Dispose();$camera.Dispose()}
}
Export-ModuleMember -Function Invoke-TorsteinLayout,Export-TorsteinPdfPage,Export-TorsteinCameraPhoto,Get-TorsteinEngine

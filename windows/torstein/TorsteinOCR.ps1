#requires -Version 5.1
param([switch]$SmokeUI,[string]$OfflinePython="")
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Speech
try {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class TorsteinDpi {
 [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr context);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
'@
    try { [void][TorsteinDpi]::SetProcessDpiAwarenessContext([IntPtr](-4)) } catch { [void][TorsteinDpi]::SetProcessDPIAware() }
} catch {}
[Windows.Forms.Application]::EnableVisualStyles()
$module=Join-Path $PSScriptRoot 'OcrEngine.psm1'
Import-Module $module -Force
$script:languages=@([pscustomobject]@{Tag='auto';Name='Domyślny język Windows'})+@(Get-TorsteinLanguages)
$targets=[ordered]@{'Polski'='pl';'Angielski'='en';'Hiszpański'='es';'Niemiecki'='de';'Francuski'='fr';'Włoski'='it';'Portugalski'='pt';'Ukraiński'='uk';'Rosyjski'='ru';'Czeski'='cs';'Słowacki'='sk';'Niderlandzki'='nl';'Szwedzki'='sv';'Duński'='da';'Norweski'='no';'Fiński'='fi';'Turecki'='tr';'Japoński'='ja';'Chiński'='zh-CN';'Koreański'='ko';'Arabski'='ar'}
$bg=[Drawing.Color]::FromArgb(19,26,38);$panel=[Drawing.Color]::FromArgb(30,40,55)
$field=[Drawing.Color]::FromArgb(40,52,68);$ink=[Drawing.Color]::FromArgb(232,239,247)
$muted=[Drawing.Color]::FromArgb(159,178,197);$accent=[Drawing.Color]::FromArgb(89,221,193)
$font=[Drawing.Font]::new('Segoe UI',10)
$script:form=[Windows.Forms.Form]::new()
$form.Text='Torstein OCR 1.0 — rozpoznawanie tekstu';$form.BackColor=$bg;$form.ForeColor=$ink;$form.Font=$font
$form.Size=[Drawing.Size]::new(1150,770);$form.MinimumSize=[Drawing.Size]::new(1050,680)
$form.StartPosition='CenterScreen';$form.AutoScaleMode='Dpi'
$form.Padding=[Windows.Forms.Padding]::new(16)
function New-Label($text,[int]$size=10,$color=$ink){
    $l=[Windows.Forms.Label]::new();$l.Text=$text;$l.Font=[Drawing.Font]::new('Segoe UI',$size);$l.ForeColor=$color;$l.AutoSize=$true;$l.Margin=[Windows.Forms.Padding]::new(5,6,8,2);return $l
}
function New-Button($text,[int]$width=138,[switch]$primary){
    $b=[Windows.Forms.Button]::new();$b.Text=$text;$b.Width=$width;$b.Height=38;$b.FlatStyle='Flat';$b.FlatAppearance.BorderSize=0
    $b.BackColor=$field;$b.ForeColor=$ink;$b.Font=$font;$b.Margin=[Windows.Forms.Padding]::new(4)
    if($primary){$b.BackColor=$accent;$b.ForeColor=$bg;$b.Font=[Drawing.Font]::new('Segoe UI Semibold',10)}
    return $b
}
function New-Flow([int]$height){
    $f=[Windows.Forms.FlowLayoutPanel]::new();$f.Dock='Fill';$f.Height=$height;$f.WrapContents=$true;$f.AutoScroll=$false;return $f
}
function New-TextBox {
    $b=[Windows.Forms.RichTextBox]::new();$b.Dock='Fill';$b.BackColor=$field;$b.ForeColor=$ink;$b.BorderStyle='None'
    $b.Font=[Drawing.Font]::new('Segoe UI',13);$b.Multiline=$true;$b.WordWrap=$true;$b.DetectUrls=$false;$b.AcceptsTab=$true;return $b
}
function New-Combo([int]$width){
    $b=[Windows.Forms.ComboBox]::new();$b.Width=$width;$b.DropDownStyle='DropDownList';$b.BackColor=$field;$b.ForeColor=$ink;$b.FlatStyle='Flat';$b.Margin=[Windows.Forms.Padding]::new(4,4,8,4);return $b
}
$layout=[Windows.Forms.TableLayoutPanel]::new();$layout.Dock='Fill';$layout.ColumnCount=1;$layout.RowCount=7
foreach($h in @(60,54,49,46)){[void]$layout.RowStyles.Add([Windows.Forms.RowStyle]::new('Absolute',$h))}
[void]$layout.RowStyles.Add([Windows.Forms.RowStyle]::new('Percent',100))
[void]$layout.RowStyles.Add([Windows.Forms.RowStyle]::new('Absolute',50))
[void]$layout.RowStyles.Add([Windows.Forms.RowStyle]::new('Absolute',32))
$form.Controls.Add($layout)
$head=New-Flow 60;$brand=New-Label 'Torstein OCR' 23 $ink;$brand.Font=[Drawing.Font]::new('Segoe UI Semibold',23);$head.Controls.Add($brand)
$badge=New-Label 'LOKALNE OCR • Windows' 10 $accent;$badge.Margin=[Windows.Forms.Padding]::new(15,20,0,0);$head.Controls.Add($badge);$layout.Controls.Add($head,0,0)
$tools=New-Flow 54
$open=New-Button 'Otwórz obraz / PDF' 172 -primary;$paste=New-Button 'Schowek' 100;$regionButton=New-Button 'Zaznacz ekran' 142;$scan=New-Button 'Skanuj obszar' 126
$live=New-Button '▶ Na żywo' 113 -primary;$stop=New-Button '■ Zatrzymaj' 110;$camera=New-Button 'Kamera' 90
foreach($b in @($open,$paste,$regionButton,$scan,$live,$stop,$camera)){$tools.Controls.Add($b)}
$layout.Controls.Add($tools,0,1)
$langs=New-Flow 49
$langs.Controls.Add((New-Label 'Język OCR' 10 $muted))
$languageCombo=New-Combo 215
foreach($l in $languages){[void]$languageCombo.Items.Add("$($l.Name) ($($l.Tag))")}
$languageCombo.SelectedIndex=0;$langs.Controls.Add($languageCombo)
$languageSettings=New-Button 'Dodaj język Windows' 165;$languageSettings.Height=29;$langs.Controls.Add($languageSettings)
$langs.Controls.Add((New-Label 'Tłumacz na' 10 $muted))
$targetCombo=New-Combo 150;foreach($n in $targets.Keys){[void]$targetCombo.Items.Add($n)};$targetCombo.SelectedIndex=0;$langs.Controls.Add($targetCombo)
$translateButton=New-Button 'Przetłumacz' 120 -primary;$translateButton.Height=30;$langs.Controls.Add($translateButton);$layout.Controls.Add($langs,0,2)
$opts=New-Flow 46
$autoTranslate=[Windows.Forms.CheckBox]::new();$autoTranslate.AutoSize=$true;$autoTranslate.Text=if($OfflinePython){'Tłumacz podczas skanowania (offline)'}else{'Tłumacz podczas skanowania (Internet)'};$autoTranslate.Margin=[Windows.Forms.Padding]::new(5,9,10,0)
$opts.Controls.Add($autoTranslate)
$autoRead=[Windows.Forms.CheckBox]::new();$autoRead.AutoSize=$true;$autoRead.Text='Czytaj wynik na głos';$autoRead.Margin=[Windows.Forms.Padding]::new(5,9,10,0);$opts.Controls.Add($autoRead)
$opts.Controls.Add((New-Label 'Skan co (s)' 10 $muted));$interval=[Windows.Forms.NumericUpDown]::new();$interval.Minimum=1;$interval.Maximum=10;$interval.DecimalPlaces=1;$interval.Increment=0.5;$interval.Value=1.5;$interval.Width=65;$interval.BackColor=$field;$interval.ForeColor=$ink;$interval.Margin=[Windows.Forms.Padding]::new(2,5,10,0);$opts.Controls.Add($interval)
$opts.Controls.Add((New-Label 'PDF: od strony' 10 $muted));$pdfFrom=[Windows.Forms.NumericUpDown]::new();$pdfFrom.Minimum=1;$pdfFrom.Maximum=100000;$pdfFrom.Width=65;$pdfFrom.BackColor=$field;$pdfFrom.ForeColor=$ink;$pdfFrom.Value=1;$pdfFrom.Margin=[Windows.Forms.Padding]::new(2,5,3,0);$opts.Controls.Add($pdfFrom)
$opts.Controls.Add((New-Label 'stron' 10 $muted));$pdfCount=[Windows.Forms.NumericUpDown]::new();$pdfCount.Minimum=1;$pdfCount.Maximum=100;$pdfCount.Value=10;$pdfCount.Width=54;$pdfCount.BackColor=$field;$pdfCount.ForeColor=$ink;$pdfCount.Margin=[Windows.Forms.Padding]::new(2,5,3,0);$opts.Controls.Add($pdfCount)
$layout.Controls.Add($opts,0,3)
$split=[Windows.Forms.SplitContainer]::new();$split.Dock='Fill';$split.Orientation='Vertical';$split.BackColor=$bg;$split.SplitterWidth=12
$split.Size=[Drawing.Size]::new(1040,360);$split.SplitterDistance=510
$split.Panel1MinSize=265;$split.Panel2MinSize=265
function New-EditorCard($title,$parent){
    $card=[Windows.Forms.TableLayoutPanel]::new();$card.Dock='Fill';$card.RowCount=2;$card.ColumnCount=1;$card.BackColor=$panel;$card.Padding=[Windows.Forms.Padding]::new(12)
    [void]$card.RowStyles.Add([Windows.Forms.RowStyle]::new('Absolute',35))
    [void]$card.RowStyles.Add([Windows.Forms.RowStyle]::new('Percent',100))
    $label=New-Label $title 12 $accent;$card.Controls.Add($label,0,0);$edit=New-TextBox;$card.Controls.Add($edit,0,1);$parent.Controls.Add($card);return $edit
}
$script:original=New-EditorCard 'Rozpoznany tekst' $split.Panel1;$script:translation=New-EditorCard 'Tłumaczenie' $split.Panel2
$layout.Controls.Add($split,0,4)
$actions=New-Flow 50
$copy=New-Button 'Kopiuj tekst' 118;$read=New-Button '🔊 Czytaj' 105;$stopRead=New-Button 'Wycisz' 90;$txt=New-Button 'Eksport TXT' 110
$csv=New-Button 'Eksport CSV' 110;$srt=New-Button 'Eksport SRT' 110;$clear=New-Button 'Wyczyść' 90;$cameraApp=New-Button 'Aparat Windows' 135
foreach($b in @($copy,$read,$stopRead,$txt,$csv,$srt,$clear,$cameraApp)){$actions.Controls.Add($b)}
$layout.Controls.Add($actions,0,5)
$statusRow=New-Flow 32;$script:status=New-Label 'Gotowy — wybierz obraz, PDF, schowek lub obszar ekranu.' 10 $muted;$statusRow.Controls.Add($status)
$script:progress=[Windows.Forms.ProgressBar]::new();$progress.Size=[Drawing.Size]::new(120,12);$progress.Style='Marquee';$progress.MarqueeAnimationSpeed=20;$progress.Visible=$false;$progress.Margin=[Windows.Forms.Padding]::new(8,10,0,0);$statusRow.Controls.Add($progress);$layout.Controls.Add($statusRow,0,6)
$script:job=$null;$script:region=$null;$script:isLive=$false;$script:overlay=$null;$script:caption=$null
$script:consent=$false;$script:clock=[Diagnostics.Stopwatch]::new();$script:nextScan=0.0;$script:lastRaw='';$script:lastTranslated='';$script:lastCaption='';$script:currentCue=$null
$script:cues=New-Object 'System.Collections.Generic.List[object]';$script:records=New-Object 'System.Collections.Generic.List[object]'
$script:tts=$null;$script:closing=$false;$script:sourceName='';$script:sourceLang='auto'
$session=[Management.Automation.Runspaces.InitialSessionState]::CreateDefault()
$session.ImportPSModule(@($module))
$script:runspace=[Management.Automation.Runspaces.RunspaceFactory]::CreateRunspace($session)
$runspace.ApartmentState='STA';$runspace.ThreadOptions='ReuseThread';$runspace.Open()
function Show-Status([string]$text){$script:status.Text=$text}
function Show-Error([string]$text){Show-Status $text;[void][Windows.Forms.MessageBox]::Show($form,$text,'Torstein OCR','OK','Warning')}
function Get-OcrLang { $languages[$languageCombo.SelectedIndex].Tag }
function Get-TargetLang { [string]$targets[[string]$targetCombo.SelectedItem] }
function Allow-Translation {
    if($OfflinePython){return $true}
    if($script:consent){return $true}
    $r=[Windows.Forms.MessageBox]::Show($form,'Tłumaczenie wysyła wyłącznie rozpoznany tekst do publicznej usługi Google Translate. Obraz, PDF ani nagrania nie są wysyłane. Usługa może mieć limity. Czy kontynuować?','Tłumaczenie online','YesNo','Question')
    $script:consent=($r -eq 'Yes');return $script:consent
}
function Set-Controls {
    $busy=($null -ne $script:job)
    foreach($b in @($open,$paste,$regionButton,$scan,$live,$camera,$translateButton,$languageCombo,$targetCombo,$pdfFrom,$pdfCount,$clear,$languageSettings,$autoTranslate)){
        $b.Enabled=(-not $busy -and -not $script:isLive)
    }
    $stop.Enabled=($script:isLive -or $busy);$progress.Visible=$busy
    $original.ReadOnly=($script:isLive -or $busy);$translation.ReadOnly=($script:isLive -or $busy)
}
function Speak-Result([string]$text,[string]$lang){
    if([string]::IsNullOrWhiteSpace($text)){return}
    try {
        if(-not $script:tts){$script:tts=[System.Speech.Synthesis.SpeechSynthesizer]::new()}
        $script:tts.SpeakAsyncCancelAll()
        $prefix=($lang -split '-')[0]
        $voice=$script:tts.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $prefix} | Select-Object -First 1
        if($voice){$script:tts.SelectVoice($voice.VoiceInfo.Name)}
        elseif($prefix -ne 'auto'){Show-Status "Brak głosu SAPI dla $lang; używam domyślnego."}
        [void]$script:tts.SpeakAsync($text)
    } catch {Show-Status ("Lektor: "+$_.Exception.Message)}
}
function Get-DisplayText {if($translation.Text.Trim()){return $translation.Text};return $original.Text}
function Get-DisplayLang {if($translation.Text.Trim()){return Get-TargetLang};return $script:sourceLang}
function Close-Cue([double]$end){
    if($script:currentCue){
        $script:currentCue.End=[Math]::Max($script:currentCue.Start+0.15,$end)
        $script:cues.Add($script:currentCue);$script:currentCue=$null
    }
}
function Stop-Live {
    if($script:isLive){
        Close-Cue $script:clock.Elapsed.TotalSeconds
        $script:isLive=$false;$script:clock.Stop()
        if(-not $script:closing -and $form.WindowState -eq 'Minimized'){$form.WindowState='Normal';$form.Activate()}
        if($script:overlay){$w=$script:overlay;$script:overlay=$null;$w.Close();$w.Dispose()}
        Show-Status "Nasłuch ekranu zatrzymany • $($script:cues.Count) napisów do eksportu."
    }
    if($script:job){$script:job.Cancelled=$true;Show-Status 'Zatrzymywanie bieżącej operacji…'}
    Set-Controls
}
function New-CaptionOverlay {
    $w=[Windows.Forms.Form]::new();$w.Text='Torstein OCR — napisy';$w.Size=[Drawing.Size]::new(720,145)
    $w.MinimumSize=[Drawing.Size]::new(300,90);$w.BackColor=$bg;$w.ForeColor=[Drawing.Color]::White;$w.TopMost=$true;$w.ShowInTaskbar=$false;$w.StartPosition='Manual'
    $screen=[Windows.Forms.Screen]::PrimaryScreen.WorkingArea
    $w.Location=[Drawing.Point]::new($screen.Left+20,$screen.Top+20)
    $l=[Windows.Forms.Label]::new();$l.Text='Oczekiwanie na tekst…';$l.Font=[Drawing.Font]::new('Segoe UI Semibold',18);$l.Dock='Fill';$l.TextAlign='MiddleCenter';$l.Padding=[Windows.Forms.Padding]::new(8);$w.Controls.Add($l)
    $script:overlay=$w;$script:caption=$l
    $w.Add_FormClosed({if($script:isLive){$script:overlay=$null;Stop-Live}})
    $w.Show()
}
function Save-Capture($rect){
    $hidden=$false
    if($script:overlay -and $script:overlay.Visible -and $script:overlay.Bounds.IntersectsWith($rect)){
        $script:overlay.Hide();$hidden=$true;Start-Sleep -Milliseconds 100
    }
    $path=Join-Path ([IO.Path]::GetTempPath()) ("TorsteinOCR-"+[Guid]::NewGuid().ToString('N')+'.png')
    $bmp=[Drawing.Bitmap]::new($rect.Width,$rect.Height,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g=[Drawing.Graphics]::FromImage($bmp)
    try{
        $g.CopyFromScreen($rect.Location,[Drawing.Point]::Empty,$rect.Size)
        $bmp.Save($path,[Drawing.Imaging.ImageFormat]::Png)
        return $path
    } finally{
        $g.Dispose();$bmp.Dispose()
        if($hidden -and $script:overlay -and $script:isLive){$script:overlay.Show()}
    }
}
function Choose-Region {
    $form.Hide();Start-Sleep -Milliseconds 220
    $bounds=[Windows.Forms.SystemInformation]::VirtualScreen
    $bmp=[Drawing.Bitmap]::new($bounds.Width,$bounds.Height)
    $g=[Drawing.Graphics]::FromImage($bmp)
    $selector=$null
    try {
        $g.CopyFromScreen($bounds.Location,[Drawing.Point]::Empty,$bounds.Size)
        $selector=[Windows.Forms.Form]::new();$selector.FormBorderStyle='None';$selector.StartPosition='Manual';$selector.Bounds=$bounds
        $selector.TopMost=$true;$selector.ShowInTaskbar=$false;$selector.KeyPreview=$true;$selector.Cursor=[Windows.Forms.Cursors]::Cross
        $selector.BackColor=$bg;$selector.BackgroundImage=$bmp;$selector.BackgroundImageLayout='Stretch'
        $script:dragStart=$null;$script:dragRect=[Drawing.Rectangle]::Empty
        $selector.Add_Paint({
            param($sender,$eventArgs)
            $pen=[Drawing.Pen]::new($accent,3)
            try {
                if($script:dragRect.Width -gt 0){$eventArgs.Graphics.DrawRectangle($pen,$script:dragRect)}
                $font2=[Drawing.Font]::new('Segoe UI Semibold',18)
                $brush=[Drawing.SolidBrush]::new($bg)
                try{
                    $eventArgs.Graphics.FillRectangle($brush,10,10,680,43)
                    $eventArgs.Graphics.DrawString('Zaznacz prostokąt z tekstem • Esc anuluje',$font2,[Drawing.Brushes]::White,20,14)
                }finally{$font2.Dispose();$brush.Dispose()}
            } finally{$pen.Dispose()}
        })
        $selector.Add_MouseDown({param($sender,$e) if($e.Button -eq 'Left'){$script:dragStart=$e.Location}})
        $selector.Add_MouseMove({
            param($sender,$e)
            if($null -ne $script:dragStart){
                $a=$script:dragStart;$b=$e.Location
                $script:dragRect=[Drawing.Rectangle]::FromLTRB([Math]::Min($a.X,$b.X),[Math]::Min($a.Y,$b.Y),[Math]::Max($a.X,$b.X),[Math]::Max($a.Y,$b.Y))
                $sender.Invalidate()
            }
        })
        $selector.Add_MouseUp({
            param($sender,$e)
            if($script:dragRect.Width -ge 25 -and $script:dragRect.Height -ge 15){
                $r=$script:dragRect;$sender.Tag=[Drawing.Rectangle]::new($sender.Left+$r.X,$sender.Top+$r.Y,$r.Width,$r.Height)
                $sender.DialogResult='OK';$sender.Close()
            }else{$script:dragStart=$null;$script:dragRect=[Drawing.Rectangle]::Empty;$sender.Invalidate()}
        })
        $selector.Add_KeyDown({param($sender,$e) if($e.KeyCode -eq 'Escape'){$sender.DialogResult='Cancel';$sender.Close()}})
        if($selector.ShowDialog() -eq 'OK'){$script:region=$selector.Tag;Show-Status "Obszar: $($script:region.Width) × $($script:region.Height) px. Gotowy do skanowania."}
    } finally {if($selector){$selector.Dispose()};$g.Dispose();$bmp.Dispose();$form.Show();$form.Activate()}
}
function Start-Task([string]$kind,[string]$path='', [switch]$Temporary,[switch]$LiveScan,[double]$At=0){
    if($script:job){return}
    $withTranslation=($kind -eq 'translate') -or $autoTranslate.Checked
    if($withTranslation -and -not $script:consent){
        if(-not (Allow-Translation)){if($kind -eq 'translate'){return};$withTranslation=$false;$autoTranslate.Checked=$false}
    }
    $req=[pscustomobject]@{Kind=$kind;Path=$path;Language=(Get-OcrLang);Target=(Get-TargetLang);Translate=$withTranslation;Text=$original.Text;InputLang=$script:sourceLang;First=[int]$pdfFrom.Value;Count=[int]$pdfCount.Value;Previous=$script:lastRaw;PreviousTranslation=$script:lastTranslated;OfflinePython=$OfflinePython;LocalHelper=(Join-Path (Split-Path $PSScriptRoot -Parent) 'local_translate_cli.py')}
    $ps=[PowerShell]::Create();$ps.Runspace=$script:runspace
    [void]$ps.AddScript({
        param($request)
        $ErrorActionPreference='Stop'
        $r=$null;$translated='';$warning=''
        switch($request.Kind){
            'pdf' {$r=Invoke-TorsteinPdf $request.Path $request.Language $request.First $request.Count}
            'camera' {$r=Invoke-TorsteinCamera $request.Language}
            'translate' {$r=[pscustomobject]@{Text=$request.Text;Language=$request.InputLang}}
            default {$r=Invoke-TorsteinImage $request.Path $request.Language}
        }
        if($request.Translate -and $r.Text.Trim()){
            if($request.Kind -ne 'translate' -and $r.Text -eq $request.Previous -and $request.PreviousTranslation){$translated=$request.PreviousTranslation}
            else {
                try{
                    $src=($r.Language -split '-')[0]
                    if($src -eq 'zh'){$src='auto'}
                    if($request.OfflinePython){
                        $psi=[Diagnostics.ProcessStartInfo]::new()
                        $psi.FileName=$request.OfflinePython
                        $psi.Arguments='"'+$request.LocalHelper+'"'
                        $psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
                        $psi.RedirectStandardInput=$true;$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
                        $proc=[Diagnostics.Process]::Start($psi)
                        try{
                            $stdout=$proc.StandardOutput.ReadToEndAsync();$stderr=$proc.StandardError.ReadToEndAsync()
                            $json=ConvertTo-Json -Compress -InputObject @{text=$r.Text;source=$src;target=$request.Target}
                            $proc.StandardInput.WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
                            $proc.StandardInput.Close()
                            if(-not $proc.WaitForExit(90000)){$proc.Kill();throw 'Lokalny model nie odpowiedzial na czas.'}
                            $payload=$stdout.Result.Trim()
                            if($proc.ExitCode -ne 0 -or -not $payload){throw 'Nie udalo sie uruchomic lokalnego modelu.'}
                            $reply=ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($payload)))
                            if(-not $reply.ok){throw $reply.error}
                            $translated=[string]$reply.text
                        }finally{if(-not $proc.HasExited){$proc.Kill()};$proc.Dispose()}
                    }else{$translated=Convert-TorsteinText $r.Text $request.Target $src}
                }catch{$warning="Tłumaczenie niedostępne: "+$_.Exception.Message}
            }
        }
        $info=''
        if($request.Kind -eq 'pdf'){$info="PDF: strona $($request.First)–$($r.LastPage) z $($r.TotalPages)."}
        [pscustomobject]@{Text=$r.Text;Translation=$translated;Language=$r.Language;Warning=$warning;Info=$info;Kind=$request.Kind}
    }).AddArgument($req)
    $script:job=[pscustomobject]@{Ps=$ps;Result=$ps.BeginInvoke();Temporary=[bool]$Temporary;Path=$path;LiveScan=[bool]$LiveScan;At=$At;Cancelled=$false;Kind=$kind}
    Show-Status $(if($kind -eq 'translate'){'Tłumaczenie…'}elseif($kind -eq 'pdf'){'Rozpoznawanie wybranych stron PDF…'}else{'Rozpoznawanie tekstu…'})
    Set-Controls
}
function Complete-Task {
    $j=$script:job;if(-not $j -or -not $j.Result.IsCompleted){return}
    $script:job=$null
    try{
        $results=$j.Ps.EndInvoke($j.Result)
        if($j.Ps.HadErrors){throw ($j.Ps.Streams.Error | Select-Object -First 1).ToString()}
        if($j.Cancelled){Show-Status 'Operacja anulowana.';return}
        $r=$results | Select-Object -Last 1
        $script:sourceLang=$r.Language
        if($j.LiveScan){
            if(-not $script:isLive){return}
            $raw=[string]$r.Text;$out=[string]$r.Translation
            $captionText=if($out.Trim()){$out}else{$raw}
            if($captionText -ne $script:lastCaption){
                Close-Cue $j.At
                if($captionText.Trim()){
                    $script:currentCue=[pscustomobject]@{Start=$j.At;End=$j.At+0.15;Text=$captionText}
                    $script:records.Add([pscustomobject]@{Seconds=[Math]::Round($j.At,2);Source='Ekran';Original=$raw;Translation=$out})
                    if($autoRead.Checked){Speak-Result $captionText $(if($out.Trim()){Get-TargetLang}else{$r.Language})}
                }
                $script:lastCaption=$captionText
            }
            $script:lastRaw=$raw;$script:lastTranslated=$out
            $script:original.Text=$raw;$script:translation.Text=$out
            if($script:caption){$script:caption.Text=$(if($captionText.Trim()){$captionText}else{'Oczekiwanie na tekst…'})}
            Show-Status $(if($r.Warning){$r.Warning}else{'OCR na żywo • zapis SRT po zatrzymaniu'})
        }else{
            $script:original.Text=[string]$r.Text;$script:translation.Text=[string]$r.Translation
            if($r.Kind -ne 'translate'){$script:records.Clear()}
            $script:records.Add([pscustomobject]@{Seconds='';Source=$script:sourceName;Original=$script:original.Text;Translation=$script:translation.Text})
            if($autoRead.Checked){Speak-Result (Get-DisplayText) (Get-DisplayLang)}
            $summary=if($r.Warning){$r.Warning}elseif($r.Info){$r.Info}elseif(-not $r.Text.Trim()){'Nie znaleziono tekstu. Zmień język lub powiększ napis.'}else{"Rozpoznano $($r.Text.Length) znaków • $($r.Language)"}
            Show-Status $summary
        }
    }catch{
        $errorText=$_.Exception.Message
        if($j.LiveScan){Stop-Live}
        if($j.Kind -eq 'camera'){$errorText+=' Możesz użyć przycisku Aparat Windows i otworzyć wykonane zdjęcie.'}
        Show-Error $errorText
    }finally{
        if($j.Temporary -and $j.Path){Remove-Item -LiteralPath $j.Path -Force -ErrorAction SilentlyContinue}
        $j.Ps.Dispose();Set-Controls
    }
}
function Scan-One([switch]$LiveScan){
    if($null -eq $script:region){if(-not $LiveScan){Show-Error 'Najpierw zaznacz obszar ekranu.'};return}
    $at=$script:clock.Elapsed.TotalSeconds
    $path=$null
    try{
        $hideMain=($form.Visible -and $form.WindowState -ne 'Minimized' -and (-not $LiveScan -or $form.Bounds.IntersectsWith($script:region)))
        if($hideMain){$form.Hide();Start-Sleep -Milliseconds 180}
        try{$path=Save-Capture $script:region}finally{if($hideMain){$form.Show();$form.Activate()}}
        Start-Task 'image' $path -Temporary -LiveScan:$LiveScan -At $at
        if(-not $script:job -and $path){Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue}
        $script:nextScan=$at+[double]$interval.Value
    }catch{if($path){Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue};if($LiveScan){Stop-Live};Show-Error $_.Exception.Message}
}
function Export-Data([string]$type){
    if($type -eq 'srt' -and $script:isLive){Show-Error 'Zatrzymaj OCR na żywo przed eksportem.';return}
    if($type -eq 'srt' -and $script:cues.Count -eq 0){Show-Error 'SRT powstaje z sesji OCR na żywo. Zwykły obraz nie zawiera czasu.';return}
    $dialog=[Windows.Forms.SaveFileDialog]::new();$dialog.Filter="$($type.ToUpper()) (*.$type)|*.$type";$dialog.DefaultExt=$type;$dialog.AddExtension=$true;$dialog.FileName="TorsteinOCR-"+(Get-Date -Format 'yyyyMMdd-HHmmss')+".$type"
    try{if($dialog.ShowDialog($form) -ne 'OK'){return}
        switch($type){
            'srt' {[IO.File]::WriteAllText($dialog.FileName,(ConvertTo-TorsteinSrt $script:cues.ToArray()),[Text.UTF8Encoding]::new($false))}
            'csv' {
                $rows=if($script:records.Count){$script:records.ToArray()}else{@([pscustomobject]@{Seconds='';Source=$script:sourceName;Original=$original.Text;Translation=$translation.Text})}
                $rows | Export-Csv -LiteralPath $dialog.FileName -NoTypeInformation -Encoding UTF8
            }
            default {[IO.File]::WriteAllText($dialog.FileName,(Get-DisplayText),[Text.UTF8Encoding]::new($true))}
        }
        Show-Status "Zapisano: $([IO.Path]::GetFileName($dialog.FileName))"
    }catch{Show-Error $_.Exception.Message}finally{$dialog.Dispose()}
}
$open.Add_Click({
    $d=[Windows.Forms.OpenFileDialog]::new();$d.Filter='Dokumenty i obrazy|*.png;*.jpg;*.jpeg;*.bmp;*.tif;*.tiff;*.pdf|Wszystkie pliki|*.*'
    try{if($d.ShowDialog($form) -eq 'OK'){$script:sourceName=[IO.Path]::GetFileName($d.FileName);$script:lastRaw='';$script:lastTranslated='';Start-Task $(if([IO.Path]::GetExtension($d.FileName) -eq '.pdf'){'pdf'}else{'image'}) $d.FileName}}
    catch{Show-Error $_.Exception.Message}finally{$d.Dispose()}
})
$paste.Add_Click({
    try{
        if(-not [Windows.Forms.Clipboard]::ContainsImage()){Show-Error 'W schowku nie ma obrazu. Użyj Win+Shift+S.';return}
        $img=[Windows.Forms.Clipboard]::GetImage();$p=Join-Path ([IO.Path]::GetTempPath()) ('TorsteinOCR-'+[Guid]::NewGuid().ToString('N')+'.png')
        try{$img.Save($p,[Drawing.Imaging.ImageFormat]::Png)}finally{$img.Dispose()}
        $script:sourceName='Schowek';Start-Task image $p -Temporary
    }catch{Show-Error $_.Exception.Message}
})
$regionButton.Add_Click({try{Choose-Region}catch{Show-Error $_.Exception.Message}})
$scan.Add_Click({$script:sourceName='Ekran';Scan-One})
$live.Add_Click({
    try{
        if($null -eq $script:region){Choose-Region};if($null -eq $script:region){return}
        if($autoTranslate.Checked -and -not (Allow-Translation)){$autoTranslate.Checked=$false}
        $script:cues.Clear();$script:records.Clear();$script:currentCue=$null;$script:lastCaption='';$script:lastRaw='';$script:lastTranslated=''
        $script:isLive=$true;$script:clock.Restart();$script:nextScan=0;New-CaptionOverlay;$form.WindowState='Minimized';Set-Controls
    }catch{Stop-Live;Show-Error $_.Exception.Message}
})
$stop.Add_Click({Stop-Live})
$camera.Add_Click({$script:sourceName='Kamera';try{Start-Task camera}catch{Show-Error $_.Exception.Message}})
$cameraApp.Add_Click({try{Start-Process 'microsoft.windows.camera:'}catch{Show-Error 'Otwórz aplikację Aparat z menu Start.'}})
$languageSettings.Add_Click({Start-Process 'ms-settings:regionlanguage';Show-Status 'Po doinstalowaniu języka uruchom Torstein OCR ponownie.'})
$translateButton.Add_Click({if(-not $original.Text.Trim()){Show-Error 'Najpierw rozpoznaj lub wpisz tekst.';return};Start-Task translate})
$copy.Add_Click({if((Get-DisplayText).Trim()){[Windows.Forms.Clipboard]::SetText((Get-DisplayText));Show-Status 'Skopiowano.'}})
$read.Add_Click({Speak-Result (Get-DisplayText) (Get-DisplayLang)})
$stopRead.Add_Click({if($script:tts){$script:tts.SpeakAsyncCancelAll()}})
$txt.Add_Click({Export-Data txt});$csv.Add_Click({Export-Data csv});$srt.Add_Click({Export-Data srt})
$clear.Add_Click({$original.Clear();$translation.Clear();$script:cues.Clear();$script:records.Clear();$script:lastRaw='';$script:lastTranslated='';Show-Status 'Wyczyszczono.'})
$timer=[Windows.Forms.Timer]::new();$timer.Interval=120
$timer.Add_Tick({
    try{
        if($script:job){Complete-Task}
        if($script:isLive -and -not $script:job -and $script:clock.Elapsed.TotalSeconds -ge $script:nextScan){Scan-One -LiveScan}
    }catch{Stop-Live;Show-Error $_.Exception.Message}
})
$form.Add_FormClosing({
    $script:closing=$true;$timer.Stop();Stop-Live
    if($script:job){
        $script:job.Cancelled=$true
        try{$script:job.Ps.Stop()}catch{}
        if($script:job.Temporary -and $script:job.Path){Remove-Item -LiteralPath $script:job.Path -ErrorAction SilentlyContinue}
        $script:job.Ps.Dispose();$script:job=$null
    }
    if($script:tts){$script:tts.Dispose()};$script:runspace.Dispose()
})
Set-Controls
if($languages.Count -eq 1){Show-Status 'Brak języków OCR — dodaj pakiet językowy w Windows.'}
if($SmokeUI){
    $form.CreateControl();$form.PerformLayout()
    if($form.Controls.Count -lt 1 -or $languageCombo.Items.Count -lt 1){throw 'UI initialization failed'}
    Write-Output 'Torstein OCR UI initialized.';$script:runspace.Dispose();$form.Dispose();return
}
$timer.Start();[void]$form.ShowDialog()

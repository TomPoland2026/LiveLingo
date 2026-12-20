# Window-local, bounded UI Automation reader. No audio, clipboard, ValuePattern,
# TextPattern/document dump, keystrokes, password/edit fields or hidden controls.
$ErrorActionPreference='Stop'
$OutputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class SilentWin {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
'@
function Send-Response($value){
    $json=ConvertTo-Json -InputObject $value -Depth 6 -Compress
    [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
}
function Read-Window($request){
    $debugInfo=[Collections.Generic.List[string]]::new()
    $found=[Collections.Generic.List[object]]::new()
    function Result { return @{lines=$found.ToArray();diagnostics=if($request.debug){$debugInfo.ToArray()}else{@()}} }
    $hwnd=[IntPtr]([long]$request.hwnd)
    if([SilentWin]::GetForegroundWindow() -ne $hwnd){$debugInfo.Add('foreground mismatch');return (Result)}
    $root=[System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
    if($null -eq $root){$debugInfo.Add('no root');return (Result)}
    if($root.Current.ProcessId -ne [int]$request.pid){$debugInfo.Add('pid mismatch');return (Result)}
    $limit=$request.bounds
    $walker=[System.Windows.Automation.TreeWalker]::ControlViewWalker
    $items=[Collections.Generic.Queue[System.Windows.Automation.AutomationElement]]::new()
    $items.Enqueue($root)
    $stopwatch=[Diagnostics.Stopwatch]::StartNew()
    $visited=0
    while($items.Count -gt 0 -and $visited -lt 100 -and $found.Count -lt 80 -and $stopwatch.ElapsedMilliseconds -lt 110){
        $element=$items.Dequeue();$visited++
        try{
            $p=$element.Current
            $type=$p.ControlType.ProgrammaticName
            if($request.debug){$debugInfo.Add("type=$type, offscreen=$($p.IsOffscreen), password=$($p.IsPassword), rect=$($p.BoundingRectangle)")}
            if($p.IsPassword -or $p.IsOffscreen -or $type -in @('ControlType.Edit','ControlType.ComboBox')){continue}
            $rect=$p.BoundingRectangle
            if($rect.IsEmpty -or $rect.Right -le $limit[0] -or $rect.Left -ge $limit[2] -or
                $rect.Bottom -le $limit[1] -or $rect.Top -ge $limit[3]){continue}
            # Only single, visible static labels, not accessible names for icons/buttons.
            if($type -eq 'ControlType.Text'){
                $name=([string]$p.Name).Trim()
                if($name.Length -gt 1 -and $name.Length -le 300 -and $name -notmatch '[\r\n]' -and
                    $rect.Width -gt 3 -and $rect.Width -le 1000 -and $rect.Height -gt 3 -and $rect.Height -le 80 -and
                    $rect.Left -ge $limit[0] -and $rect.Top -ge $limit[1] -and
                    $rect.Right -le $limit[2] -and $rect.Bottom -le $limit[3]){
                    $found.Add(@{text=$name;box=@($rect.Left,$rect.Top,$rect.Right,$rect.Bottom)})
                }
                continue
            }
            $child=$walker.GetFirstChild($element)
            while($null -ne $child -and ($items.Count+$visited) -lt 120 -and $stopwatch.ElapsedMilliseconds -lt 110){
                $items.Enqueue($child)
                $child=$walker.GetNextSibling($child)
            }
        }catch{if($request.debug){$debugInfo.Add("node: $($_.Exception.Message)")}}
    }
    if([SilentWin]::GetForegroundWindow() -ne $hwnd){$found.Clear();$debugInfo.Add('foreground changed')}
    return (Result)
}
while($null -ne ($line=[Console]::ReadLine())){
    try{
        $request=ConvertFrom-Json $line
        if($request.action -eq 'quit'){break}
        if($request.action -eq 'ping'){Send-Response @{ok=$true};continue}
        if($request.action -ne 'window'){throw 'Unknown action'}
        $result=Read-Window $request
        Send-Response @{ok=$true;lines=@($result.lines);diagnostics=@($result.diagnostics)}
    }catch{Send-Response @{ok=$true;lines=@();diagnostics=@(if($request.debug){$_.Exception.Message})}}
}

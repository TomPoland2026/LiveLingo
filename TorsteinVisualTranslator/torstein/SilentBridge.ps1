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
    $hwnd=[IntPtr]([long]$request.hwnd)
    if([SilentWin]::GetForegroundWindow() -ne $hwnd){return @()}
    $root=[System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
    if($null -eq $root -or $root.Current.ProcessId -ne [int]$request.pid){return @()}
    $limit=$request.bounds
    $walker=[System.Windows.Automation.TreeWalker]::ControlViewWalker
    $items=[Collections.Generic.Queue[System.Windows.Automation.AutomationElement]]::new()
    $items.Enqueue($root)
    $found=[Collections.Generic.List[object]]::new()
    $stopwatch=[Diagnostics.Stopwatch]::StartNew()
    $visited=0
    while($items.Count -gt 0 -and $visited -lt 100 -and $found.Count -lt 80 -and $stopwatch.ElapsedMilliseconds -lt 110){
        $element=$items.Dequeue();$visited++
        try{
            $p=$element.Current
            $type=$p.ControlType.ProgrammaticName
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
        }catch{}
    }
    if([SilentWin]::GetForegroundWindow() -ne $hwnd){return @()}
    return $found.ToArray()
}
while($null -ne ($line=[Console]::ReadLine())){
    try{
        $request=ConvertFrom-Json $line
        if($request.action -eq 'quit'){break}
        if($request.action -eq 'ping'){Send-Response @{ok=$true};continue}
        if($request.action -ne 'window'){throw 'Unknown action'}
        Send-Response @{ok=$true;lines=@(Read-Window $request)}
    }catch{Send-Response @{ok=$true;lines=@()}}
}

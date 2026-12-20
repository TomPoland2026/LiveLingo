# Read only the single visible accessibility control at the cursor. No clipboard,
# document traversal, hidden text, editable values or password fields.
$ErrorActionPreference='Stop'
$OutputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase
function Send-Response($value){
    $json=ConvertTo-Json -InputObject $value -Depth 4 -Compress
    [Console]::WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
}
$allowed=@('ControlType.Text','ControlType.Hyperlink','ControlType.Button','ControlType.MenuItem','ControlType.CheckBox','ControlType.RadioButton')
while($null -ne ($line=[Console]::ReadLine())){
    try{
        $request=ConvertFrom-Json $line
        if($request.action -eq 'quit'){break}
        if($request.action -eq 'ping'){Send-Response @{ok=$true};continue}
        if($request.action -ne 'point'){throw 'Unknown action'}
        $point=[Windows.Point]::new([double]$request.x,[double]$request.y)
        $element=[System.Windows.Automation.AutomationElement]::FromPoint($point)
        $text=$null
        if($null -ne $element){
            $current=$element.Current
            $rect=$current.BoundingRectangle
            if(-not $current.IsPassword -and -not $current.IsOffscreen -and
               $allowed -contains $current.ControlType.ProgrammaticName -and
               $rect.Contains($point) -and $rect.Width -gt 3 -and $rect.Width -le 900 -and
               $rect.Height -gt 3 -and $rect.Height -le 96){
                $name=([string]$current.Name).Trim()
                $safe=$true
                $parent=$element
                for($i=0;$i -lt 4 -and $null -ne $parent;$i++){
                    $props=$parent.Current
                    if($props.IsPassword -or $props.ControlType.ProgrammaticName -eq 'ControlType.Edit'){$safe=$false;break}
                    $parent=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($parent)
                }
                if($safe -and $name.Length -gt 1 -and $name.Length -le 300 -and $name -notmatch '[\r\n]'){$text=$name}
            }
        }
        Send-Response @{ok=$true;text=$text}
    }catch{Send-Response @{ok=$true;text=$null}}
}

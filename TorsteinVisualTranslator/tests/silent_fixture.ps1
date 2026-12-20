$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$form=[Windows.Forms.Form]::new()
$form.Text='Torstein silent reader integration'
$form.Size=[Drawing.Size]::new(480,240)
$form.StartPosition='CenterScreen'
$label=[Windows.Forms.Label]::new()
$label.Text='Open the door'
$label.Location=[Drawing.Point]::new(15,20)
$label.Size=[Drawing.Size]::new(200,24)
$form.Controls.Add($label)
$hidden=[Windows.Forms.Label]::new()
$hidden.Text='Hidden private label'
$hidden.Visible=$false
$form.Controls.Add($hidden)
$password=[Windows.Forms.TextBox]::new()
$password.Text='Demo secret not to read'
$password.UseSystemPasswordChar=$true
$password.Location=[Drawing.Point]::new(15,80)
$form.Controls.Add($password)
$form.Add_Shown({
    $form.Activate()
    [Console]::WriteLine($form.Handle.ToInt64())
    [Console]::Out.Flush()
})
[Windows.Forms.Application]::Run($form)

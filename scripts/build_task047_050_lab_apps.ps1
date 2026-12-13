param([string]$OutputDirectory = (Join-Path (Split-Path -Parent $PSScriptRoot) 'dist/task047-050-lab-apps'))

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$output = (Resolve-Path -LiteralPath $OutputDirectory).Path

foreach ($name in @('game-lab', 'study-lab')) {
    $title = if ($name -eq 'game-lab') { 'OpenGuard Kids - game lab' } else { 'OpenGuard Kids - study lab' }
    $source = @"
using System;
using System.Drawing;
using System.Windows.Forms;
public static class LabApp {
    [STAThread]
    public static void Main() {
        Application.EnableVisualStyles();
        Form form = new Form();
        form.Text = "$title";
        form.Size = new Size(440, 160);
        Label label = new Label();
        label.Dock = DockStyle.Fill;
        label.TextAlign = ContentAlignment.MiddleCenter;
        label.Text = "$title";
        form.Controls.Add(label);
        Application.Run(form);
    }
}
"@
    $path = Join-Path $output "$name.exe"
    if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    Add-Type -TypeDefinition $source -ReferencedAssemblies 'System.Windows.Forms','System.Drawing' -OutputAssembly $path -OutputType WindowsApplication
}

$manifest = foreach ($name in @('game-lab', 'study-lab')) {
    $path = Join-Path $output "$name.exe"
    [pscustomobject]@{ app_id = $name; process_name = "$name.exe"; sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant(); group_id = $(if ($name -eq 'game-lab') { 'games' } else { 'study' }); action = 'allow' }
}
$manifest | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $output 'rules.json') -Encoding UTF8
$manifest | Format-Table -AutoSize

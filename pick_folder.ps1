# Folder picker used by install.bat. Prints the chosen folder (nothing if cancelled).
Add-Type -AssemblyName System.Windows.Forms
$d = New-Object System.Windows.Forms.FolderBrowserDialog
$d.Description = "Choose the folder where Keryx Node Sentinel should be installed"
$d.ShowNewFolderButton = $true
if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { $d.SelectedPath }

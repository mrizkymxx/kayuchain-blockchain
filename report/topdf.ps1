param([string]$src = "C:\Users\M RIZKY\Documents\KayuChain_Blockchain\report\Laporan_KayuChain_Teknologi_Blockchain")
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$d = $w.Documents.Open($src + ".docx")
$n = 0
$idx = @()
for ($i = 1; $i -le $d.Paragraphs.Count; $i++) {
  if ($d.Paragraphs.Item($i).Range.Text.StartsWith("[[EQ]]")) { $idx += $i }
}
[array]::Reverse($idx)
foreach ($i in $idx) {
  $p = $d.Paragraphs.Item($i)
  $r = $p.Range
  $r.MoveEnd(1, -1) | Out-Null
  $r.Text = $r.Text.Substring(6)
  $r = $d.Paragraphs.Item($i).Range
  $r.MoveEnd(1, -1) | Out-Null
  $om = $d.OMaths.Add($r)
  $om.OMaths(1).Type = 0
  $om.OMaths(1).BuildUp()
  $n++
}
foreach ($sid in @(-20, -21, -36)) {
  $stl = $d.Styles.Item($sid)
  $stl.Font.Name = "Times New Roman"
  $stl.Font.Size = 11
  $stl.ParagraphFormat.SpaceAfter = 0
  $stl.ParagraphFormat.SpaceBefore = 0
  $stl.ParagraphFormat.LineSpacingRule = 0
}
Write-Output ("equations: " + $n)
$d.Fields.Update() | Out-Null
foreach ($toc in @($d.TablesOfContents)) { $toc.Update() | Out-Null }
foreach ($tof in @($d.TablesOfFigures)) { $tof.Update() | Out-Null }
$d.Fields.Update() | Out-Null
foreach ($toc in @($d.TablesOfContents)) { $toc.Update() | Out-Null }
foreach ($tof in @($d.TablesOfFigures)) { $tof.Update() | Out-Null }
$d.Save()
$d.SaveAs([ref]($src + ".pdf"), [ref]17)
Write-Output ("pages: " + $d.ComputeStatistics(2))
$d.Close([ref]0)
$w.Quit()

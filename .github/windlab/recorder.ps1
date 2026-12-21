# Private screen recorder for the disposable runner: full-screen JPEG every $env:REC_MS ms (default 400),
# cursor drawn as a red cross, UTC timestamp burned in and used as the file name. Stops on $REC_DIR\stop.
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
$dir = $env:REC_DIR; New-Item -ItemType Directory -Force $dir | Out-Null
$ms = [int]($(if ($env:REC_MS) { $env:REC_MS } else { 400 }))
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$enc = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
$ep = New-Object System.Drawing.Imaging.EncoderParameters 1
$ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), 70L
$font = New-Object System.Drawing.Font 'Consolas', 11; $pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::Red), 2
$deadline = (Get-Date).AddMinutes(40)
while (-not (Test-Path "$dir\stop") -and (Get-Date) -lt $deadline) {
  try {
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height; $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $c = [System.Windows.Forms.Cursor]::Position
    $g.DrawLine($pen, $c.X - 12, $c.Y, $c.X + 12, $c.Y); $g.DrawLine($pen, $c.X, $c.Y - 12, $c.X, $c.Y + 12)
    $ts = [DateTime]::UtcNow.ToString('HH:mm:ss.fff')
    $g.FillRectangle([System.Drawing.Brushes]::Black, 0, $b.Height - 22, 330, 22)
    $g.DrawString("$ts UTC cursor=($($c.X),$($c.Y))", $font, [System.Drawing.Brushes]::Yellow, 2, $b.Height - 20)
    $bmp.Save("$dir\" + $ts.Replace(':', '') + '.jpg', $enc, $ep); $g.Dispose(); $bmp.Dispose()
  } catch { }
  Start-Sleep -Milliseconds $ms
}

param($List,$Out)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime] | Out-Null
$m=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function W($o,$t){$k=$m.MakeGenericMethod($t).Invoke($null,@($o));$k.Wait()|Out-Null;$k.Result}
$null=[Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]; $e=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$sw=New-Object IO.StreamWriter($Out,$false,(New-Object Text.UTF8Encoding($false)))
foreach($p in [IO.File]::ReadAllLines($List)){try{
 $s=W ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
 $st=W ($s.OpenAsync(0)) ([Windows.Storage.Streams.IRandomAccessStream])
 $d=W ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $b=W ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $r=W ($e.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
 $q=($r.Lines|%{($_.Words|%{$b0=$_.BoundingRect;$_.Text+' '+[int]$b0.X+' '+[int]$b0.Y+' '+[int]$b0.Width+' '+[int]$b0.Height}) -join "`t"}) -join "`t|`t"; $sw.WriteLine($p+"`t"+$b.PixelWidth+' '+$b.PixelHeight+"`t"+$q); $st.Dispose(); $b.Dispose()
}catch{}}
$sw.Close()


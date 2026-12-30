param([ValidateSet('voices','synthesize','recognize')][string]$Mode)
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
if ($Mode -eq 'recognize') {
    $engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new([Globalization.CultureInfo]::GetCultureInfo('zh-CN'))
    $inputAudio = [IO.MemoryStream]::new([Convert]::FromBase64String([Console]::In.ReadToEnd()))
    try {
        $engine.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
        $engine.SetInputToWaveStream($inputAudio)
        $answer = $engine.Recognize([TimeSpan]::FromSeconds(8))
        @{ text = $(if ($answer) { $answer.Text } else { '' }) } | ConvertTo-Json -Compress
    } finally {
        $engine.Dispose()
        $inputAudio.Dispose()
    }
    exit
}
$speaker = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $voices = @($speaker.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'zh-CN' } | ForEach-Object { $_.VoiceInfo.Name })
    if ($Mode -eq 'voices') {
        @{ voices = $voices } | ConvertTo-Json -Compress
        exit
    }
    $request = [Console]::In.ReadToEnd() | ConvertFrom-Json
    if ($request.voice -notin $voices) { throw 'Local voice unavailable' }
    $speaker.SelectVoice($request.voice)
    $audio = [IO.MemoryStream]::new()
    try {
        $speaker.SetOutputToWaveStream($audio)
        $speaker.Speak([string]$request.text)
        $speaker.SetOutputToNull()
        @{ audio = [Convert]::ToBase64String($audio.ToArray()) } | ConvertTo-Json -Compress
    } finally {
        $audio.Dispose()
    }
} finally {
    $speaker.Dispose()
}

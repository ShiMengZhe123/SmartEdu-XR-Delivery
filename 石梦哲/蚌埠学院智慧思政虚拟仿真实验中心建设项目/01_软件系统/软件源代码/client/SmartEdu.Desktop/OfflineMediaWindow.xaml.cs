using System.Windows;
using System.Windows.Threading;

namespace SmartEdu.Desktop;

public partial class OfflineMediaWindow : Window
{
    private readonly DispatcherTimer _clock = new() { Interval = TimeSpan.FromMilliseconds(300) };
    private bool _updating;
    private bool _playing;

    public OfflineMediaWindow(string localPath, string resourceTitle)
    {
        InitializeComponent();
        Title = resourceTitle;
        _clock.Tick += (_, _) =>
        {
            _updating = true;
            PositionSlider.Value = Media.Position.TotalSeconds;
            _updating = false;
            if (Media.NaturalDuration.HasTimeSpan)
                Status.Text = $"{Media.Position:mm\\:ss} / {Media.NaturalDuration.TimeSpan:mm\\:ss}";
        };
        Closed += (_, _) =>
        {
            _clock.Stop();
            Media.Close();
        };
        Loaded += (_, _) =>
        {
            Media.Source = new Uri(localPath, UriKind.Absolute);
            Media.Play();
        };
    }

    private void Media_Opened(object sender, RoutedEventArgs e)
    {
        PlayToggle.IsEnabled = true;
        _playing = true;
        if (Media.NaturalDuration.HasTimeSpan)
        {
            PositionSlider.Maximum = Media.NaturalDuration.TimeSpan.TotalSeconds;
            PositionSlider.IsEnabled = true;
        }
        _clock.Start();
    }

    private void Media_Failed(object sender, ExceptionRoutedEventArgs e)
    {
        _clock.Stop();
        PlayToggle.IsEnabled = false;
        PositionSlider.IsEnabled = false;
        Status.Text = "无法播放此文件，请检查系统媒体解码器或重新下载。";
    }

    private void Media_Ended(object sender, RoutedEventArgs e)
    {
        _playing = false;
        PlayToggle.Content = "重新播放";
    }

    private void Play_Click(object sender, RoutedEventArgs e)
    {
        if (_playing) Media.Pause();
        else
        {
            if (Media.NaturalDuration.HasTimeSpan && Media.Position >= Media.NaturalDuration.TimeSpan)
                Media.Position = TimeSpan.Zero;
            Media.Play();
        }
        _playing = !_playing;
        PlayToggle.Content = _playing ? "暂停" : "继续";
    }

    private void Position_Changed(object sender, RoutedPropertyChangedEventArgs<double> e)
    {
        if (!_updating && PositionSlider.IsEnabled)
            Media.Position = TimeSpan.FromSeconds(e.NewValue);
    }
}

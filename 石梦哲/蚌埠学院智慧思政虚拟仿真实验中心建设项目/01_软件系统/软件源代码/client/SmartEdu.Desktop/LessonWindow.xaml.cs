using System.Text.Json.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Diagnostics;
using SmartEdu.Desktop.Models;
using SmartEdu.Desktop.Services;

namespace SmartEdu.Desktop;

public partial class LessonWindow : Window
{
    private readonly CourseItem _course;
    private readonly LessonProject? _project;
    private readonly DispatcherTimer _timer = new() { Interval = TimeSpan.FromSeconds(1) };
    private readonly CancellationTokenSource _lifetime = new();
    private LessonState? _state;
    private int _offset;
    private bool _rendering;
    private bool _busy;
    private int? _mediaPage;
    private string? _audioFile;
    private readonly MediaPlayer _narration = new();
    private readonly Stopwatch _playClock = new();
    private int _playStartedAt;

    public LessonWindow(CourseItem course)
    {
        InitializeComponent();
        _course = course;
        Title = course.Title;
        Caption.Visibility = Visibility.Visible;
        _timer.Tick += Tick;
        _narration.MediaFailed += (_, _) => Feedback.Text = "本页音频无法播放，可继续阅读字幕。";
    }

    internal LessonWindow(LessonProject project)
        : this(new CourseItem { Title = string.IsNullOrWhiteSpace(project.Document.Title) ? "本地课程工程" : project.Document.Title })
    {
        _project = project;
        CaptionToggle.IsChecked = project.Document.ShowSubtitles;
        ProjectDetails.Visibility = Visibility.Visible;
    }

    private async void LoadLesson(object sender, RoutedEventArgs e)
    {
        if (_project is null)
        {
            await Request(null);
            return;
        }
        var pages = _project.Document.Pages.Select(page => new LessonPage
        {
            Number = page.Number, Position = page.Position, Title = page.Title, Chapter = page.Chapter,
            Seconds = page.Seconds, Text = page.Text, Narration = page.Narration, Passed = true,
            Image = page.Image is not null, Audio = page.Audio is not null, Checkpoint = page.Checkpoint,
        }).ToList();
        _state = new LessonState { Preview = true, Available = pages, Pages = pages, Feedback = "本地工程预览，学习记录不会上传。" };
        await LoadMedia();
        Render();
    }

    private void CloseLesson(object? sender, EventArgs e)
    {
        _timer.Stop();
        _lifetime.Cancel();
        ReleaseMedia();
    }

    private LessonPage? Current => _state?.Available.FirstOrDefault(page => page.Position == _state.Position);

    private async Task<bool> Request(object? action, bool render = true)
    {
        if (_busy || _lifetime.IsCancellationRequested) return false;
        _busy = true;
        try
        {
            _state = await App.Api.GetLessonAsync(_course.Slug, action, _lifetime.Token);
            _offset = _state.Offset;
            if (render)
            {
                await LoadMedia();
                Render();
            }
            return true;
        }
        catch (OperationCanceledException) when (_lifetime.IsCancellationRequested) { }
        catch (Exception error) when (error is HttpRequestException or ApiException or TaskCanceledException)
        {
            Stop();
            Feedback.Text = error is ApiException { Status: 403 }
                ? "请检查课程授权。设有访问密码的课程请使用网页播放器。"
                : error.Message;
        }
        finally { _busy = false; }
        return false;
    }

    private void ReleaseMedia()
    {
        _narration.Close();
        if (_audioFile is not null)
        {
            try { File.Delete(_audioFile); }
            catch (IOException) { }
            _audioFile = null;
        }
    }

    private async Task LoadMedia()
    {
        var page = Current;
        if (page is null || page.Number == _mediaPage) return;
        _mediaPage = page.Number;
        ReleaseMedia();
        SlideImage.Source = null;
        SlideImage.Visibility = Visibility.Collapsed;
        try
        {
            if (page.Image)
            {
                var image = await LoadPageMedia(page, "image");
                using var buffer = new MemoryStream(image);
                var bitmap = new BitmapImage();
                bitmap.BeginInit();
                bitmap.CacheOption = BitmapCacheOption.OnLoad;
                bitmap.StreamSource = buffer;
                bitmap.EndInit();
                SlideImage.Source = bitmap;
                SlideImage.Visibility = Visibility.Visible;
            }
            if (page.Audio)
            {
                var audio = await LoadPageMedia(page, "audio");
                _lifetime.Token.ThrowIfCancellationRequested();
                var path = Path.Combine(App.Store.RootDirectory, $"smartedu-lesson-{Guid.NewGuid():N}.wav");
                _audioFile = path;
                File.WriteAllBytes(path, audio);
                _narration.Open(new Uri(path, UriKind.Absolute));
            }
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or InvalidDataException
                                      or ApiException or HttpRequestException or NotSupportedException)
        {
            _state!.Feedback = "部分课件媒体未能读取，可继续阅读讲稿。";
        }
    }

    private Task<byte[]> LoadPageMedia(LessonPage page, string kind)
    {
        if (_project is null)
            return App.Api.GetLessonMediaAsync(_course.Slug, page.Number, kind, _lifetime.Token);
        var source = _project.Document.Pages[page.Position];
        return Task.FromResult(_project.ReadMedia(kind == "image" ? source.Image : source.Audio)
            ?? throw new InvalidDataException("本地工程缺少课件媒体。"));
    }

    private void Render()
    {
        var page = Current;
        if (_state is null || page is null) return;
        _rendering = true;
        try
        {
            Pages.ItemsSource = _state.Available;
            Pages.DisplayMemberPath = nameof(LessonPage.Title);
            Pages.SelectedItem = page;
            PageHeading.Text = page.Title;
            Chapter.Text = page.Chapter;
            SlideText.Text = page.Text;
            Caption.Text = page.Narration;
            if (_project is not null)
            {
                var document = _project.Document;
                var details = new List<string>();
                if (document.Objectives.Length > 0) details.Add($"教学目标　{document.Objectives}");
                if (document.Summary.Length > 0) details.Add($"课程小结　{document.Summary}");
                if (document.Voice.Length > 0) details.Add($"讲解音色　{document.Voice}");
                if (document.ShowAvatar) details.Add("课程已配置数字人，本地工程可回放讲解音频，数字人在网页端显示。");
                if (page.Checkpoint.Stem.Length > 0)
                {
                    details.Add($"课堂题　{page.Checkpoint.Stem}");
                    details.AddRange(page.Checkpoint.Options.Select(option => $"{option.Key}　{option.Text}"));
                }
                ProjectDetails.Text = string.Join("\n", details);
            }
            Question.Text = page.Checkpoint.Stem;
            Answers.Children.Clear();
            if (page.Checkpoint.Options.Count > 0)
            {
                foreach (var option in page.Checkpoint.Options)
                {
                    var label = $"{option.Key} · {option.Text}";
                    System.Windows.Controls.Primitives.ToggleButton control = page.Checkpoint.Type == "multiple_choice"
                        ? new CheckBox { Content = label, Tag = option.Key }
                        : new RadioButton { Content = label, Tag = option.Key, GroupName = "answer" };
                    control.Margin = new Thickness(0, 4, 0, 4);
                    Answers.Children.Add(control);
                }
            }
            else if (page.Checkpoint.Type == "true_false")
            {
                Answers.Children.Add(new RadioButton { Content = "正确", Tag = "TRUE", GroupName = "answer" });
                Answers.Children.Add(new RadioButton { Content = "错误", Tag = "FALSE", GroupName = "answer" });
            }
            else
            {
                Answers.Children.Add(new TextBox { MaxLength = 4000, AcceptsReturn = true, MinHeight = 45 });
            }
            Feedback.Text = _state.Completed ? "课程学习已完成。" : _state.Feedback;
            UpdateTime();
        }
        finally { _rendering = false; }
    }

    private void UpdateTime()
    {
        var page = Current;
        if (page is null || _state is null) return;
        Progress.Maximum = page.Seconds;
        Progress.Value = _offset;
        bool atEnd = _offset >= page.Seconds;
        Play.IsEnabled = !_state.Completed && !atEnd;
        Next.IsEnabled = atEnd && page.Passed && !_state.Completed;
        Next.Content = page.Position == _state.Pages.Count - 1 ? "完成课程" : "下一页";
        Checkpoint.Visibility = atEnd && !page.Passed && page.Checkpoint.Stem.Length > 0
            ? Visibility.Visible : Visibility.Collapsed;
    }

    private void Stop()
    {
        _timer.Stop();
        _playClock.Stop();
        _narration.Pause();
        Play.Content = "播放";
    }

    private object Action(string action, int? position = null, int? offset = null, string[]? answers = null) =>
        new { action, position = position ?? _state?.Position ?? 0, offset = offset ?? _offset, answers = answers ?? [] };

    private async void TogglePlayback(object sender, RoutedEventArgs e)
    {
        if (_busy || Current is null || _state is null) return;
        if (_timer.IsEnabled)
        {
            Stop();
            if (!_state.Preview) await Request(Action("pause"));
            return;
        }
        if (!_state.Preview)
        {
            if (!await Request(Action("tick"), render: false)) return;
            Feedback.Text = _state.Feedback;
        }
        _playStartedAt = _offset;
        _playClock.Restart();
        if (_audioFile is not null)
        {
            _narration.Position = TimeSpan.FromSeconds(_offset);
            _narration.Play();
        }
        _timer.Start();
        Play.Content = "暂停";
    }

    private async void Tick(object? sender, EventArgs e)
    {
        if (_busy || Current is not { } page || _state is null) return;
        _offset = Math.Min(page.Seconds, _playStartedAt + (int)_playClock.Elapsed.TotalSeconds);
        UpdateTime();
        if (_offset == page.Seconds)
        {
            Stop();
            if (!_state.Preview) await Request(Action("pause"));
        }
        else if (!_state.Preview && _offset % 4 == 0)
        {
            if (!await Request(Action("tick"), render: false)) return;
        }
    }

    private async void ChangePage(object sender, SelectionChangedEventArgs e)
    {
        if (_rendering || _busy || _state is null || Pages.SelectedItem is not LessonPage page) return;
        Stop();
        if (_state.Preview)
        {
            _state.Position = page.Position;
            _state.Offset = 0;
            _offset = 0;
            await LoadMedia();
            Render();
        }
        else await Request(Action("seek", page.Position, 0));
    }

    private async void Advance(object sender, RoutedEventArgs e)
    {
        if (_busy || _state is null) return;
        if (_state.Preview)
        {
            if (_state.Position < _state.Available.Count - 1)
            {
                _state.Position++;
                _state.Offset = 0;
                _offset = 0;
            }
            else _state.Completed = true;
            await LoadMedia();
            Render();
        }
        else await Request(Action("next"));
    }

    private async void SubmitAnswer(object sender, RoutedEventArgs e)
    {
        var answers = Answers.Children.OfType<System.Windows.Controls.Primitives.ToggleButton>()
            .Where(button => button.IsChecked == true).Select(button => (string)button.Tag).ToList();
        answers.AddRange(Answers.Children.OfType<TextBox>().Select(box => box.Text));
        await Request(Action("answer", answers: answers.ToArray()));
    }

    private void ToggleCaption(object sender, RoutedEventArgs e)
    {
        if (Caption is not null && sender is CheckBox toggle)
            Caption.Visibility = toggle.IsChecked == true ? Visibility.Visible : Visibility.Collapsed;
    }

    private void FullScreen(object sender, RoutedEventArgs e)
    {
        if (WindowStyle == WindowStyle.None)
        {
            WindowState = WindowState.Normal;
            WindowStyle = WindowStyle.SingleBorderWindow;
        }
        else
        {
            WindowStyle = WindowStyle.None;
            WindowState = WindowState.Maximized;
        }
    }
}

public sealed class LessonState
{
    public List<LessonPage> Available { get; set; } = [];
    public List<LessonPage> Pages { get; set; } = [];
    public int Position { get; set; }
    public int Offset { get; set; }
    public bool Completed { get; set; }
    public bool Preview { get; set; }
    public string Feedback { get; set; } = "";
}

public sealed class LessonPage
{
    public int Position { get; set; }
    public int Number { get; set; }
    public bool Image { get; set; }
    public bool Audio { get; set; }
    public int Seconds { get; set; }
    public string Title { get; set; } = "";
    public string Chapter { get; set; } = "";
    public string Text { get; set; } = "";
    public string Narration { get; set; } = "";
    public bool Passed { get; set; }
    public LessonCheckpoint Checkpoint { get; set; } = new();
}

public sealed class LessonCheckpoint
{
    public string Stem { get; set; } = "";
    [JsonPropertyName("question_type")] public string Type { get; set; } = "";
    public List<LessonOption> Options { get; set; } = [];
}

public sealed class LessonOption
{
    public string Key { get; set; } = "";
    public string Text { get; set; } = "";
}

using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Diagnostics;
using System.Net.Http;
using System.Security.Cryptography;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Microsoft.Win32;
using SmartEdu.Desktop.Models;
using SmartEdu.Desktop.Services;

namespace SmartEdu.Desktop;

public partial class MainWindow : Window
{
    private readonly ObservableCollection<CourseItem> _courses = [];
    private readonly ObservableCollection<ResourceItem> _resources = [];
    private readonly ObservableCollection<LocalResourceRecord> _localResources = [];
    private readonly ObservableCollection<GradeRecordView> _grades = [];
    private readonly ObservableCollection<ClientNotificationItem> _notifications = [];
    private readonly DispatcherTimer _learningTimer;
    private CancellationTokenSource? _downloadCancellation;
    private ResourceItem? _lastDownloadResource;
    private CourseItem? _activeLearningCourse;
    private bool _syncingSelection;
    private bool _windowActive = true;

    public MainWindow()
    {
        InitializeComponent();
        CourseListBox.ItemsSource = _courses;
        DashboardCourseList.ItemsSource = _courses;
        ResourceListBox.ItemsSource = _resources;
        DownloadResourceListBox.ItemsSource = _resources;
        LocalResourceListBox.ItemsSource = _localResources;
        DashboardGradeList.ItemsSource = _grades;
        NotificationListBox.ItemsSource = _notifications;
        _learningTimer = new DispatcherTimer
        {
            Interval = TimeSpan.FromSeconds(15),
        };
        _learningTimer.Tick += LearningTimer_Tick;
        Loaded += async (_, _) =>
        {
            PopulateIdentity();
            LoadLocalResources();
            ShowPage("dashboard");
            await RefreshAllAsync();
            await Dispatcher.InvokeAsync(
                CaptureRequestedEvidence,
                DispatcherPriority.ApplicationIdle);
        };
    }

    private void PopulateIdentity()
    {
        var user = App.Api.CurrentUser;
        HeaderUser.Text = user?.DisplayName ?? "教学账号";
        SideUserName.Text = user?.DisplayName ?? "未登录";
        SideUserRole.Text = user?.RoleLabel ?? "";
        WelcomeTitle.Text = $"你好，{user?.DisplayName ?? "教学用户"}";
        ProfileName.Text = user?.DisplayName ?? "-";
        ProfileRole.Text = user?.RoleLabel ?? "-";
        ProfileUsername.Text = $"账号：{user?.Username ?? "-"}";
        ProfileOrganization.Text = $"组织：{user?.Organization ?? "暂未填写"}";
        SettingsServerUrl.Text = App.Api.ApiBaseUrl;
        LocalPathText.Text = App.Store.DownloadDirectory;
        ExportCourseButton.Visibility = OpenCourseProjectButton.Visibility =
            user?.Role == "teacher" ? Visibility.Visible : Visibility.Collapsed;
    }

    private async Task RefreshAllAsync()
    {
        NetworkStatus.Text = "正在同步云端数据";
        try
        {
            var coursesTask = App.Api.GetCoursesAsync();
            var resourcesTask = App.Api.GetResourcesAsync();
            var notificationsTask = App.Api.GetNotificationsAsync();
            await Task.WhenAll(coursesTask, resourcesTask, notificationsTask);
            ReplaceCollection(_courses, await coursesTask);
            ReplaceCollection(_resources, await resourcesTask);
            ReplaceCollection(_notifications, await notificationsTask);
            UpdateMetricCounts();
            NetworkStatus.Text = "云端数据已同步";
            if (App.Api.CurrentUser?.Role == "student")
            {
                try
                {
                    ReplaceCollection(_grades, await App.Api.GetGradesAsync());
                }
                catch (Exception error) when (
                    error is ApiException
                    or HttpRequestException
                    or TaskCanceledException
                    or System.Text.Json.JsonException)
                {
                    _grades.Clear();
                    DownloadStatus.Text = $"课程与资源已同步，成绩暂未加载：{error.Message}";
                }
            }
            else
            {
                _grades.Clear();
            }
        }
        catch (Exception error) when (
            error is ApiException or HttpRequestException or TaskCanceledException)
        {
            NetworkStatus.Text = "离线模式 · 本地内容可用";
            DownloadStatus.Text = error.Message;
        }
    }

    private static void ReplaceCollection<T>(
        ObservableCollection<T> target,
        IEnumerable<T> source)
    {
        target.Clear();
        foreach (var item in source) target.Add(item);
    }

    private void UpdateMetricCounts()
    {
        CourseCountText.Text = _courses.Count.ToString();
        ResourceCountText.Text = _resources.Count.ToString();
        LocalCountText.Text = _localResources.Count.ToString();
        PendingSyncText.Text = App.Store.PendingLearningEvents.Count.ToString();
        LearningPendingText.Text = $"待同步事件：{App.Store.PendingLearningEvents.Count}";
    }

    private void CaptureRequestedEvidence()
    {
        var requestedPath =
            Environment.GetEnvironmentVariable("SMARTEDU_CLIENT_CAPTURE_PATH");
        if (string.IsNullOrWhiteSpace(requestedPath)) return;
        UpdateLayout();
        var width = (int)Math.Ceiling(ActualWidth);
        var height = (int)Math.Ceiling(ActualHeight);
        if (width <= 0 || height <= 0) return;
        var bitmap = new RenderTargetBitmap(
            width,
            height,
            96,
            96,
            PixelFormats.Pbgra32);
        bitmap.Render(this);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        Directory.CreateDirectory(Path.GetDirectoryName(requestedPath)!);
        using var stream = File.Create(requestedPath);
        encoder.Save(stream);
    }

    private void LoadLocalResources()
    {
        ReplaceCollection(_localResources, App.Store.LocalResources);
        UpdateMetricCounts();
    }

    private void NavButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is Button button && button.Tag is string page)
            ShowPage(page);
    }

    private void ShowPage(string page)
    {
        var pages = new Dictionary<string, (Grid Grid, string Title, string Subtitle)>
        {
            ["dashboard"] = (DashboardPage, "教学首页", "今日教学概览"),
            ["cloud"] = (CloudPage, "云端内容", "已授权资源与离线下载"),
            ["courses"] = (CoursesPage, "我的课程", "课程进度与学习入口"),
            ["local"] = (LocalPage, "我的本地内容", "离线资源与授权状态"),
            ["downloads"] = (DownloadsPage, "下载管理", "进度、取消与断点续传"),
            ["learning"] = (LearningPage, "学习记录", "离线事件与幂等同步"),
            ["notifications"] = (NotificationsPage, "消息通知", "课程、测评与实践提醒"),
            ["profile"] = (ProfilePage, "个人中心", "账号信息与业务角色"),
            ["settings"] = (SettingsPage, "系统设置", "服务地址、状态与本地存储"),
        };
        foreach (var value in pages.Values)
            value.Grid.Visibility = Visibility.Collapsed;
        var selected = pages[page];
        selected.Grid.Visibility = Visibility.Visible;
        PageTitle.Text = selected.Title;
        PageSubtitle.Text = selected.Subtitle;
    }

    private void CourseList_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_syncingSelection) return;
        if (sender is not ListBox listBox || listBox.SelectedItem is not CourseItem course)
            return;
        _syncingSelection = true;
        if (!ReferenceEquals(listBox, CourseListBox))
            CourseListBox.SelectedItem = course;
        if (!ReferenceEquals(listBox, DashboardCourseList))
            DashboardCourseList.SelectedItem = course;
        _syncingSelection = false;
        _activeLearningCourse = course;
        LearningSummaryText.Text =
            $"正在学习：{course.Title} · 课程进度 {course.ProgressPercent}%";
        StartLearningTimer();
    }

    private void OpenLesson(object sender, RoutedEventArgs e)
    {
        if (CourseListBox.SelectedItem is not CourseItem course)
        {
            MessageBox.Show("请先选择一门课程。", "原生交互课件");
            return;
        }
        _learningTimer.Stop();
        try { new LessonWindow(course) { Owner = this }.ShowDialog(); }
        finally { StartLearningTimer(); }
    }

    private void ExportLesson(object sender, RoutedEventArgs e)
    {
        if (CourseListBox.SelectedItem is not CourseItem course)
        {
            MessageBox.Show(this, "请先选择要导出的课程。", "导出交互课件");
            return;
        }
        new CourseExportWindow(course) { Owner = this }.ShowDialog();
    }

    private void OpenLessonProject(object sender, RoutedEventArgs e)
    {
        var picker = new OpenFileDialog { Title = "打开本地课程工程", Filter = "课程工程|*.zip" };
        if (picker.ShowDialog(this) != true) return;
        try
        {
            using var project = LessonProject.Open(picker.FileName);
            new LessonWindow(project) { Owner = this }.ShowDialog();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or InvalidDataException)
        {
            MessageBox.Show(this, error.Message, "课程工程无法打开");
        }
    }

    private void CourseList_MouseDoubleClick(object sender, System.Windows.Input.MouseButtonEventArgs e)
    {
        if (DashboardCourseList.SelectedItem is CourseItem)
            ShowPage("courses");
    }

    private void StartLearningTimer()
    {
        if (_activeLearningCourse is not null && _windowActive)
            _learningTimer.Start();
    }

    private void LearningTimer_Tick(object? sender, EventArgs e)
    {
        if (_activeLearningCourse is null || !_windowActive) return;
        App.Store.QueueLearningEvent(
            new QueuedLearningEvent
            {
                CourseId = _activeLearningCourse.Id,
                EventType = "heartbeat",
                ActiveSeconds = 15,
                OccurredAt = DateTimeOffset.UtcNow,
            });
        UpdateMetricCounts();
    }

    private async void SyncButton_Click(object sender, RoutedEventArgs e)
    {
        var pending = App.Store.PendingLearningEvents;
        if (pending.Count == 0)
        {
            MessageBox.Show("当前没有待同步学习记录。", "学习记录",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }
        try
        {
            var result = await App.Api.SyncLearningAsync(pending);
            var rejectedIds = result.Rejected
                .Select(item => item.ClientEventId)
                .ToHashSet(StringComparer.OrdinalIgnoreCase);
            App.Store.RemoveLearningEvents(
                pending.Select(item => item.ClientEventId)
                    .Where(id => !rejectedIds.Contains(id)));
            UpdateMetricCounts();
            MessageBox.Show(
                $"同步完成：接受 {result.Accepted} 条，去重 {result.Duplicates} 条，拒绝 {result.Rejected.Count} 条。",
                "学习记录",
                MessageBoxButton.OK,
                result.Rejected.Count == 0
                    ? MessageBoxImage.Information
                    : MessageBoxImage.Warning);
        }
        catch (Exception error) when (error is ApiException or HttpRequestException or TaskCanceledException)
        {
            MessageBox.Show(
                $"暂未同步，记录已安全保留在本地队列。\n{error.Message}",
                "学习记录",
                MessageBoxButton.OK,
                MessageBoxImage.Warning);
        }
    }

    private void ChooseDownload_Click(object sender, RoutedEventArgs e)
    {
        if (sender is Button { Tag: ResourceItem resource })
        {
            DownloadResourceListBox.SelectedItem = resource;
            ShowPage("downloads");
            DownloadStatus.Text = $"已选择：{resource.Title}";
        }
    }

    private async void StartDownloadButton_Click(object sender, RoutedEventArgs e)
    {
        if (DownloadResourceListBox.SelectedItem is not ResourceItem resource)
        {
            MessageBox.Show("请先选择要下载的资源。", "下载管理",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }
        if (!resource.IsOfflineAllowed)
        {
            MessageBox.Show("该资源未授权离线下载。", "下载管理",
                MessageBoxButton.OK, MessageBoxImage.Warning);
            return;
        }
        _lastDownloadResource = resource;
        _downloadCancellation = new CancellationTokenSource();
        StartDownloadButton.IsEnabled = false;
        CancelDownloadButton.IsEnabled = true;
        RetryDownloadButton.IsEnabled = false;
        DownloadProgressBar.Value = 0;
        DownloadStatus.Text = $"准备下载：{resource.Title}";
        var progress = new Progress<double>(value =>
        {
            DownloadProgressBar.Value = value * 100;
            DownloadStatus.Text = $"正在下载：{value:P0}";
        });
        try
        {
            var record = await App.Api.DownloadResourceAsync(
                resource,
                progress,
                _downloadCancellation.Token);
            DownloadStatus.Text = $"下载完成并校验通过：{record.OriginalFilename}";
            LoadLocalResources();
        }
        catch (OperationCanceledException)
        {
            DownloadStatus.Text = "下载已取消，未完成部分保留用于断点续传。";
            RetryDownloadButton.IsEnabled = true;
        }
        catch (ApiException error)
        {
            DownloadStatus.Text = error.Message;
            RetryDownloadButton.IsEnabled = true;
        }
        catch (HttpRequestException)
        {
            DownloadStatus.Text = "网络失败，未完成部分保留用于重试。";
            RetryDownloadButton.IsEnabled = true;
        }
        finally
        {
            StartDownloadButton.IsEnabled = true;
            CancelDownloadButton.IsEnabled = false;
            _downloadCancellation?.Dispose();
            _downloadCancellation = null;
        }
    }

    private void CancelDownloadButton_Click(object sender, RoutedEventArgs e)
    {
        _downloadCancellation?.Cancel();
    }

    private void RetryDownloadButton_Click(object sender, RoutedEventArgs e)
    {
        if (_lastDownloadResource is not null)
            DownloadResourceListBox.SelectedItem = _lastDownloadResource;
        StartDownloadButton_Click(sender, e);
    }

    private async void RefreshNotificationsButton_Click(object sender, RoutedEventArgs e)
    {
        try
        {
            ReplaceCollection(_notifications, await App.Api.GetNotificationsAsync());
        }
        catch (Exception error) when (
            error is ApiException or HttpRequestException or TaskCanceledException)
        {
            MessageBox.Show(
                $"消息暂未加载：{error.Message}",
                "消息通知",
                MessageBoxButton.OK,
                MessageBoxImage.Warning);
        }
    }

    private async void MarkNotificationReadButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: ClientNotificationItem notification })
            return;
        try
        {
            await App.Api.MarkNotificationReadAsync(notification.Id);
            ReplaceCollection(_notifications, await App.Api.GetNotificationsAsync());
        }
        catch (Exception error) when (
            error is ApiException or HttpRequestException or TaskCanceledException)
        {
            MessageBox.Show(
                $"未能标记消息：{error.Message}",
                "消息通知",
                MessageBoxButton.OK,
                MessageBoxImage.Warning);
        }
    }

    private void OpenGallery(object sender, RoutedEventArgs e) => new GalleryWindow { Owner = this }.ShowDialog();

    private void WebModuleButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is not Button { Tag: string path })
            return;
        var url = new Uri(new Uri(App.Api.ApiBaseUrl), path).ToString();
        Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });

    }

    private async void OpenLocalButton_Click(object sender, RoutedEventArgs e)
    {
        if (LocalResourceListBox.SelectedItem is not LocalResourceRecord record)
        {
            MessageBox.Show("请先选择一个本地资源。", "我的本地内容",
                MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }
        if (record.OfflineGrantExpiresAt <= DateTimeOffset.UtcNow)
        {
            MessageBox.Show("该资源的离线授权已过期，请联网重新登录并下载。",
                "离线授权", MessageBoxButton.OK, MessageBoxImage.Warning);
            return;
        }
        if (!File.Exists(record.LocalPath))
        {
            MessageBox.Show("本地文件不存在，请在下载管理中重新下载。",
                "本地资源", MessageBoxButton.OK, MessageBoxImage.Warning);
            return;
        }
        await using (var stream = File.OpenRead(record.LocalPath))
        {
            var hash = await SHA256.HashDataAsync(stream);
            if (!string.Equals(
                    Convert.ToHexString(hash).ToLowerInvariant(),
                    record.ChecksumSha256,
                    StringComparison.OrdinalIgnoreCase))
            {
                MessageBox.Show("本地文件校验失败，请在下载管理中重新下载。",
                    "本地资源", MessageBoxButton.OK, MessageBoxImage.Error);
                return;
            }
        }
        if (Path.GetExtension(record.LocalPath).ToLowerInvariant() is ".mp4" or ".wmv" or ".mp3" or ".wav")
        {
            var player = new OfflineMediaWindow(record.LocalPath, Path.GetFileName(record.LocalPath)) { Owner = this };
            player.Show();
            return;
        }
        Process.Start(new ProcessStartInfo(record.LocalPath) { UseShellExecute = true });
    }

    private async void HealthButton_Click(object sender, RoutedEventArgs e)
    {
        SettingsStatus.Text = "正在检测服务…";
        try
        {
            var health = await App.Api.GetHealthAsync();
            SettingsStatus.Text =
                $"服务状态：{health.Status} · 平台版本：{health.Version} · 服务器时间：{health.ServerTime:yyyy-MM-dd HH:mm}";
        }
        catch (Exception error) when (error is HttpRequestException or TaskCanceledException)
        {
            SettingsStatus.Text = $"服务不可用：{error.Message}";
        }
    }

    private void SaveSettingsButton_Click(object sender, RoutedEventArgs e)
    {
        var url = SettingsServerUrl.Text.Trim();
        if (!Uri.TryCreate(url, UriKind.Absolute, out _))
        {
            SettingsStatus.Text = "请输入有效的服务地址。";
            return;
        }
        var previous = App.Api.ApiBaseUrl;
        App.Api.SetApiBaseUrl(url);
        SettingsStatus.Text = "服务地址已保存。";
        if (!string.Equals(previous.TrimEnd('/'), url.TrimEnd('/'), StringComparison.OrdinalIgnoreCase))
        {
            MessageBox.Show("服务地址已更改，请重新登录。", "系统设置",
                MessageBoxButton.OK, MessageBoxImage.Information);
            ReturnToLogin();
        }
    }

    private async void LogoutButton_Click(object sender, RoutedEventArgs e)
    {
        _learningTimer.Stop();
        await App.Api.LogoutAsync();
        ReturnToLogin();
    }

    private void ReturnToLogin()
    {
        var login = new LoginWindow();
        Application.Current.MainWindow = login;
        login.Show();
        Close();
    }

    private void Window_Activated(object sender, EventArgs e)
    {
        _windowActive = true;
        StartLearningTimer();
    }

    private void Window_Deactivated(object sender, EventArgs e)
    {
        _windowActive = false;
        _learningTimer.Stop();
    }

    private void Window_Closing(object? sender, CancelEventArgs e)
    {
        _learningTimer.Stop();
        _downloadCancellation?.Cancel();
    }
}

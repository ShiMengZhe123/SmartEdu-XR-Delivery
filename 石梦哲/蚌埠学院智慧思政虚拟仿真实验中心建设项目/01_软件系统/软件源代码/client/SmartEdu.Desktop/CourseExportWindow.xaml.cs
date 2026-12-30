using System.Net.Http;
using System.Windows;
using System.Windows.Controls;
using Microsoft.Win32;
using SmartEdu.Desktop.Models;

namespace SmartEdu.Desktop;

public partial class CourseExportWindow : Window
{
    private const int LogoLimit = 1024 * 1024;
    private readonly CourseItem _course;
    private CancellationTokenSource? _operation;
    private byte[]? _logo;

    public CourseExportWindow(CourseItem course)
    {
        _course = course;
        InitializeComponent();
        CourseName.Text = course.Title;
    }

    private bool Project => (Format.SelectedItem as ComboBoxItem)?.Tag as string == "project";

    private void SelectFormat(object sender, SelectionChangedEventArgs e)
    {
        if (Watermark is null || ProjectNote is null) return;
        Watermark.Visibility = Project ? Visibility.Collapsed : Visibility.Visible;
        ProjectNote.Visibility = Project ? Visibility.Visible : Visibility.Collapsed;
    }

    private void ChooseLogo(object sender, RoutedEventArgs e)
    {
        var picker = new OpenFileDialog { Title = "选择机构标志", Filter = "PNG 图片|*.png" };
        if (picker.ShowDialog(this) != true) return;
        try
        {
            using var file = File.OpenRead(picker.FileName);
            if (file.Length is <= 0 or > LogoLimit) throw new IOException("机构标志必须小于或等于 1 MB。");
            var image = new byte[file.Length];
            file.ReadExactly(image);
            _logo = image;
            LogoName.Text = picker.SafeFileName;
            Feedback.Text = "";
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            Feedback.Text = error.Message;
        }
    }

    private void ClearLogo(object sender, RoutedEventArgs e)
    {
        _logo = null;
        LogoName.Text = "可选 PNG 图片，最大 1 MB。";
    }

    private async void SaveExport(object sender, RoutedEventArgs e)
    {
        var kind = (Format.SelectedItem as ComboBoxItem)?.Tag as string;
        if (_operation is not null || kind is null) return;
        var destination = new SaveFileDialog
        {
            Title = "保存导出文件",
            Filter = Project ? "课程工程|*.zip" : "MP4 视频|*.mp4",
            DefaultExt = Project ? ".zip" : ".mp4",
            FileName = Project ? $"{_course.Slug}-课程工程" : $"{_course.Slug}-{kind}p",
        };
        if (destination.ShowDialog(this) != true) return;
        using var operation = new CancellationTokenSource();
        _operation = operation;
        Options.IsEnabled = SaveButton.IsEnabled = false;
        CancelButton.IsEnabled = true;
        Feedback.Text = Project ? "正在整理课程工程……" : "本地平台正在渲染视频，请等待文件保存。";
        try
        {
            await App.Api.ExportLessonAsync(_course.Slug, kind, Project ? null : _logo, destination.FileName, operation.Token);
            Feedback.Text = $"已保存 {Path.GetFileName(destination.FileName)}。";
        }
        catch (OperationCanceledException)
        {
            Feedback.Text = operation.IsCancellationRequested ? "已取消保存。" : "导出超时，请缩短课件后重试。";
        }
        catch (Exception error) when (error is ApiException or HttpRequestException or IOException or UnauthorizedAccessException)
        {
            Feedback.Text = error.Message;
        }
        finally
        {
            _operation = null;
            Options.IsEnabled = SaveButton.IsEnabled = true;
            CancelButton.IsEnabled = false;
        }
    }

    private void CancelExport(object sender, RoutedEventArgs e) => _operation?.Cancel();

    private void CloseExport(object? sender, EventArgs e) => _operation?.Cancel();
}

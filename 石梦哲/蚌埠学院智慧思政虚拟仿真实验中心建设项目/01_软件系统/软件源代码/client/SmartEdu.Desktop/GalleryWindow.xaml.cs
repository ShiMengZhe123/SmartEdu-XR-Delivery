using System.Windows;
using System.Windows.Controls;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Web.WebView2.Core;
using SmartEdu.Desktop.Models;
using SmartEdu.Desktop.Services;

namespace SmartEdu.Desktop;

public sealed class GalleryItem
{
    public string Title { get; set; } = "";
    public string Path { get; set; } = "";
    public string Slug { get; set; } = "";
}

public partial class GalleryWindow : Window
{
    private readonly CancellationTokenSource _lifetime = new();
    private readonly Uri _server = new(App.Api.ApiBaseUrl);
    private bool _ready;
    private bool _online;
    private string? _offlineHost;

    public GalleryWindow() => InitializeComponent();

    private bool SameOrigin(string url) => Uri.TryCreate(url, UriKind.Absolute, out var uri)
        && uri.UserInfo.Length == 0 && uri.Scheme == _server.Scheme
        && uri.IdnHost == _server.IdnHost && uri.Port == _server.Port;

    private async void LoadGalleries(object sender, RoutedEventArgs e)
    {
        GalleryStatus.Text = "正在读取授权场馆。";
        try
        {
            List<GalleryItem> galleries;
            System.Net.CookieCollection cookies;
            try
            {
                galleries = await App.Api.GetGalleriesAsync(_lifetime.Token);
                cookies = await App.Api.GetWorkspaceCookiesAsync(_lifetime.Token);
                _online = true;
            }
            catch (Exception error) when (error is HttpRequestException or TaskCanceledException &&
                                          !_lifetime.IsCancellationRequested)
            {
                galleries = OfflineGallery.Available().ToList();
                cookies = new System.Net.CookieCollection();
            }
            SaveOfflineButton.IsEnabled = _online;
            if (galleries.Count == 0)
            {
                GalleryStatus.Text = "当前账号暂无可进入的三维场馆。";
                return;
            }
            _lifetime.Token.ThrowIfCancellationRequested();
            var platform = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(_server.GetLeftPart(UriPartial.Authority))));
            var profile = Path.Combine(App.Store.RootDirectory, "gallery-learning", platform,
                (App.Api.CurrentUser?.Id ?? 0).ToString());
            var environment = await CoreWebView2Environment.CreateAsync(userDataFolder: profile);
            _lifetime.Token.ThrowIfCancellationRequested();
            await Viewer.EnsureCoreWebView2Async(environment);
            _lifetime.Token.ThrowIfCancellationRequested();
            var web = Viewer.CoreWebView2;
            web.Settings.AreDevToolsEnabled = false;
            web.Settings.AreDefaultContextMenusEnabled = false;
            web.Settings.IsStatusBarEnabled = false;
            web.NewWindowRequested += (_, args) =>
            {
                args.Handled = true;
                if (_offlineHost is null && SameOrigin(args.Uri)) web.Navigate(args.Uri);
            };
            web.NavigationStarting += (_, args) => args.Cancel = _offlineHost is null
                ? !SameOrigin(args.Uri)
                : args.Uri != $"https://{_offlineHost}/index.html";
            web.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
            web.WebResourceRequested += (_, args) =>
            {
                if (_offlineHost is null || args.Request.Uri.StartsWith($"https://{_offlineHost}/", StringComparison.Ordinal)) return;
                args.Response = web.Environment.CreateWebResourceResponse(Stream.Null, 403, "Forbidden", "");
            };
            web.DownloadStarting += (_, args) => args.Cancel = true;
            web.NavigationCompleted += (_, args) => GalleryStatus.Text = args.IsSuccess
                ? (_offlineHost is null ? "" : "离线场馆")
                : "场馆页面未加载，请检查连接或离线文件。";
            foreach (System.Net.Cookie item in cookies)
            {
                var cookie = web.CookieManager.CreateCookie(item.Name, item.Value, _server.IdnHost, item.Path);
                cookie.IsHttpOnly = item.HttpOnly;
                cookie.IsSecure = item.Secure;
                web.CookieManager.AddOrUpdateCookie(cookie);
            }
            _ready = true;
            GalleryList.ItemsSource = galleries;
            GalleryList.SelectedIndex = 0;
        }
        catch (OperationCanceledException) when (_lifetime.IsCancellationRequested) { }
        catch (WebView2RuntimeNotFoundException)
        {
            GalleryStatus.Text = "此电脑需要 Microsoft Edge WebView2 运行时。";
        }
        catch (Exception error) when (error is ApiException or HttpRequestException or InvalidOperationException
                                      or System.Runtime.InteropServices.COMException or IOException)
        {
            if (!_lifetime.IsCancellationRequested) GalleryStatus.Text = "场馆窗口无法初始化，请核对登录和播放器环境。";
        }
    }

    private async void OpenSelectedGallery(object sender, SelectionChangedEventArgs e)
    {
        if (!_ready || GalleryList.SelectedItem is not GalleryItem item) return;
        if (!_online) { await OpenOfflineAsync(item); return; }
        if (!Uri.TryCreate(_server, item.Path, out var target) || !SameOrigin(target.AbsoluteUri)) return;
        _offlineHost = null;
        Viewer.CoreWebView2.Navigate(target.AbsoluteUri);
    }

    private async void SaveOffline(object sender, RoutedEventArgs e)
    {
        if (!_ready || !_online || GalleryList.SelectedItem is not GalleryItem item) return;
        SaveOfflineButton.IsEnabled = false;
        GalleryStatus.Text = "正在下载并校验场馆。";
        try
        {
            await OfflineGallery.DownloadAsync(item.Slug, _lifetime.Token);
            GalleryStatus.Text = "已下载并校验。点击「打开离线场馆」使用。";
        }
        catch (OperationCanceledException) when (_lifetime.IsCancellationRequested) { }
        catch (Exception error) when (error is IOException or ApiException or HttpRequestException or
                                      UnauthorizedAccessException or System.Text.Json.JsonException or
                                      InvalidOperationException or KeyNotFoundException or FormatException)
        { GalleryStatus.Text = "场馆下载失败，请检查授权、网络或磁盘空间。"; }
        finally { SaveOfflineButton.IsEnabled = _online; }
    }

    private async void OpenOffline(object sender, RoutedEventArgs e)
    {
        if (GalleryList.SelectedItem is GalleryItem item) await OpenOfflineAsync(item);
    }

    private async Task OpenOfflineAsync(GalleryItem item)
    {
        if (!_ready) return;
        try
        {
            var folder = await Task.Run(() => OfflineGallery.Open(item.Slug), _lifetime.Token);
            if (_online)
            {
                try { await App.Api.CheckGalleryAccessAsync(item.Slug, _lifetime.Token); }
                catch (HttpRequestException) { }
                catch (TaskCanceledException) when (!_lifetime.IsCancellationRequested) { }
            }
            if (GalleryList.SelectedItem != item || _lifetime.IsCancellationRequested) return;
            var host = $"{item.Slug}.offline.smartedu.invalid";
            Viewer.CoreWebView2.SetVirtualHostNameToFolderMapping(host, folder, CoreWebView2HostResourceAccessKind.DenyCors);
            _offlineHost = host;
            Viewer.CoreWebView2.Navigate($"https://{host}/index.html");
        }
        catch (OperationCanceledException) when (_lifetime.IsCancellationRequested) { }
        catch (Exception error) when (error is IOException or ApiException or UnauthorizedAccessException or
                                      System.Text.Json.JsonException or InvalidOperationException or
                                      KeyNotFoundException or FormatException)
        { GalleryStatus.Text = "场馆离线授权已到期、文件未下载或校验失败。"; }
    }

    private void CloseGallery(object? sender, EventArgs e)
    {
        _lifetime.Cancel();
        if (Viewer.CoreWebView2 is { } web) web.CookieManager.DeleteAllCookies();
        Viewer.Dispose();
    }

    private void ToggleFullScreen(object sender, RoutedEventArgs e)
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

using System.Net.Http;
using System.Windows;
using SmartEdu.Desktop.Models;

namespace SmartEdu.Desktop;

public partial class LoginWindow : Window
{
    public LoginWindow()
    {
        InitializeComponent();
        ServerUrlBox.Text = App.Api.ApiBaseUrl;
        Loaded += async (_, _) =>
        {
            if (App.Api.IsAuthenticated)
            {
                OpenMainWorkspace();
                return;
            }
            await CheckServerAsync();
            if (Environment.GetEnvironmentVariable("SMARTEDU_CLIENT_AUTOLOGIN") == "1")
            {
                var apiUrl =
                    Environment.GetEnvironmentVariable("SMARTEDU_CLIENT_API_URL")
                    ?? ServerUrlBox.Text;
                var username =
                    Environment.GetEnvironmentVariable("SMARTEDU_CLIENT_USERNAME") ?? "";
                var password =
                    Environment.GetEnvironmentVariable("SMARTEDU_CLIENT_PASSWORD") ?? "";
                ConnectionStatus.Text = "正在建立安全会话…";
                ServerUrlBox.Text = apiUrl;
                UsernameBox.Text = username;
                PasswordInput.Password = password;
                await PerformLoginAsync(apiUrl, username, password);
            }
        };
    }

    private async Task CheckServerAsync()
    {
        try
        {
            var health = await App.Api.GetHealthAsync();
            ConnectionStatus.Text = health.Status == "ok"
                ? $"服务可用 · 平台版本 {health.Version}"
                : "服务状态异常";
        }
        catch
        {
            ConnectionStatus.Text = "服务暂不可用，可检查服务地址后重试";
        }
    }

    private async void LoginButton_Click(object sender, RoutedEventArgs e)
    {
        ErrorText.Text = "";
        var baseUrl = ServerUrlBox.Text.Trim();
        var username = UsernameBox.Text.Trim();
        var password = PasswordInput.Password;
        if (!Uri.TryCreate(baseUrl, UriKind.Absolute, out _))
        {
            ErrorText.Text = "请输入有效的服务地址。";
            return;
        }
        if (string.IsNullOrWhiteSpace(username) || string.IsNullOrEmpty(password))
        {
            ErrorText.Text = "请输入账号和密码。";
            return;
        }
        await PerformLoginAsync(baseUrl, username, password);
    }

    private async Task PerformLoginAsync(string baseUrl, string username, string password)
    {
        ErrorText.Text = "";
        if (string.IsNullOrWhiteSpace(username) || string.IsNullOrEmpty(password))
        {
            ErrorText.Text = "请输入账号和密码。";
            return;
        }
        LoginButton.IsEnabled = false;
        LoginButton.Content = "正在登录…";
        try
        {
            await App.Api.LoginAsync(baseUrl, username, password);
            var main = new MainWindow();
            Application.Current.MainWindow = main;
            main.Show();
            Close();
        }
        catch (ApiException error)
        {
            ErrorText.Text = error.Message;
        }
        catch (HttpRequestException)
        {
            ErrorText.Text = "无法连接教学服务，请检查地址和网络。";
        }
        catch (TaskCanceledException)
        {
            ErrorText.Text = "连接超时，请稍后重试。";
        }
        finally
        {
            LoginButton.IsEnabled = true;
            LoginButton.Content = "登录教学中心";
        }
    }

    private void OpenMainWorkspace()
    {
        var main = new MainWindow();
        Application.Current.MainWindow = main;
        main.Show();
        Close();
    }
}

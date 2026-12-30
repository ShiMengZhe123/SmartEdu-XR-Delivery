using System.Windows;
using SmartEdu.Desktop.Services;

namespace SmartEdu.Desktop;

public partial class App : Application
{
    public static LocalStateStore Store { get; } = new();
    public static SmartEduApiClient Api { get; } = new(Store);

    protected override void OnStartup(StartupEventArgs e)
    {
        Api.RestoreSession();
        base.OnStartup(e);
    }
}

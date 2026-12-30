using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace SmartEdu.Desktop.Services;

internal static class OfflineGallery
{
    public const long MaxBytes = 184 * 1024 * 1024;
    private static readonly Regex Slug = new(@"\A[a-z0-9-]{1,80}\z");
    private static readonly Regex Entry = new(@"\A(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*\z");

    public static int UserId => App.Api.CurrentUser?.Id ?? 0;

    private static string Root => Path.Combine(App.Store.RootDirectory, "offline-galleries",
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(App.Api.ApiBaseUrl)))[..24], UserId.ToString());

    public static bool IsGallerySlug(string slug) => Slug.IsMatch(slug);

    public static IEnumerable<GalleryItem> Available()
    {
        if (UserId == 0 || !Directory.Exists(Root)) yield break;
        foreach (var directory in Directory.EnumerateDirectories(Root))
        {
            var slug = Path.GetFileName(directory);
            if (!IsGallerySlug(slug) || !TryRead(directory, slug, out var manifest)) continue;
            yield return new GalleryItem { Slug = slug, Title = manifest.GetProperty("title").GetString() ?? slug };
        }
    }

    private static string PackageDirectory(string slug)
    {
        if (UserId == 0 || !IsGallerySlug(slug)) throw new IOException("场馆授权无效。");
        return Path.Combine(Root, slug);
    }

    public static async Task DownloadAsync(string slug, CancellationToken token)
    {
        var directory = PackageDirectory(slug);
        Directory.CreateDirectory(Root);
        var staging = Path.Combine(Root, "." + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(staging);
        try
        {
            using (var zip = new FileStream(Path.Combine(staging, "bundle.zip"), FileMode.CreateNew,
                FileAccess.ReadWrite, FileShare.None, 65536, FileOptions.DeleteOnClose | FileOptions.Asynchronous))
            {
                await App.Api.DownloadGalleryAsync(slug, zip, token);
                zip.Position = 0;
                using var archive = new ZipArchive(zip, ZipArchiveMode.Read);
                var manifest = archive.GetEntry("manifest.json") ?? throw new IOException("缺少离线校验清单。");
                if (manifest.Length > 256 * 1024 || archive.Entries.Count > 150) throw new IOException("离线清单超限。");
                long total = 0;
                var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach (var item in archive.Entries)
                {
                    token.ThrowIfCancellationRequested();
                    total += item.Length;
                    if (total > MaxBytes || !Entry.IsMatch(item.FullName) || !seen.Add(item.FullName))
                        throw new IOException("离线文件名称或大小无效。");
                    var path = Path.Combine(staging, item.FullName);
                    Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                    item.ExtractToFile(path);
                }
            }
            await Task.Run(() => Verify(staging, slug), token);
            var backup = staging + ".old";
            if (Directory.Exists(directory)) Directory.Move(directory, backup);
            try { Directory.Move(staging, directory); }
            catch
            {
                if (Directory.Exists(backup)) Directory.Move(backup, directory);
                throw;
            }
            if (Directory.Exists(backup)) Directory.Delete(backup, recursive: true);
        }
        finally { if (Directory.Exists(staging)) Directory.Delete(staging, recursive: true); }
    }

    public static string Open(string slug)
    {
        var directory = PackageDirectory(slug);
        Verify(directory, slug);
        return directory;
    }

    private static bool TryRead(string directory, string slug, out JsonElement data)
    {
        data = default;
        try
        {
            var path = Path.Combine(directory, "manifest.json");
            if (new FileInfo(path).Length > 256 * 1024) return false;
            using var document = JsonDocument.Parse(File.ReadAllBytes(path));
            var root = document.RootElement;
            if (root.GetProperty("schema").GetInt32() != 1 || root.GetProperty("slug").GetString() != slug ||
                root.GetProperty("user").GetInt32() != UserId ||
                root.GetProperty("expires").GetDateTimeOffset() <= DateTimeOffset.UtcNow) return false;
            data = root.Clone();
            return true;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException
            or InvalidOperationException or KeyNotFoundException or FormatException) { return false; }
    }

    private static void Verify(string directory, string slug)
    {
        if (!TryRead(directory, slug, out var manifest)) throw new IOException("该离线场馆的授权已过期或文件有损坏。");
        var files = manifest.GetProperty("files");
        if (!files.TryGetProperty("index.html", out _)) throw new IOException("离线场馆缺少入口。");
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "manifest.json" };
        long total = 0;
        foreach (var entry in files.EnumerateObject())
        {
            if (!Entry.IsMatch(entry.Name) || !names.Add(entry.Name)) throw new IOException("校验文件名称无效。");
            using var file = File.OpenRead(Path.Combine(directory, entry.Name));
            total += file.Length;
            if (total > MaxBytes || file.Length != entry.Value.GetProperty("bytes").GetInt64() ||
                !Convert.ToHexString(SHA256.HashData(file)).Equals(entry.Value.GetProperty("sha256").GetString(),
                    StringComparison.OrdinalIgnoreCase)) throw new IOException("离线场馆完整性验证失败。");
        }
        foreach (var path in Directory.EnumerateFiles(directory, "*", SearchOption.AllDirectories))
            if (!names.Contains(Path.GetRelativePath(directory, path).Replace('\\', '/'))) throw new IOException("离线包包含未校验文件。");
    }
}

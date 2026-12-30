using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text.Json;
using SmartEdu.Desktop.Models;

namespace SmartEdu.Desktop.Services;

public sealed class SmartEduApiClient
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        NumberHandling =
            System.Text.Json.Serialization.JsonNumberHandling.AllowReadingFromString,
    };

    private readonly HttpClient _http = new()
    {
        Timeout = TimeSpan.FromSeconds(45),
    };
    private readonly LocalStateStore _store;
    private StoredSession? _session;
    private string _accessToken = "";
    private string _refreshToken = "";

    public SmartEduApiClient(LocalStateStore store)
    {
        _store = store;
    }

    public string ApiBaseUrl { get; private set; } =
        "http://127.0.0.1:8000/api/v1/";
    public UserProfile? CurrentUser => _session?.User;
    public bool IsAuthenticated => _session is not null;

    public void RestoreSession()
    {
        _session = _store.RestoreSession();
        if (_session is not null)
        {
            ApiBaseUrl = _session.ApiBaseUrl;
            _accessToken = _session.ProtectedAccessToken;
            _refreshToken = _session.ProtectedRefreshToken;
        }
    }

    public void SetApiBaseUrl(string apiBaseUrl)
    {
        ApiBaseUrl = apiBaseUrl.TrimEnd('/') + "/";
        if (_session is not null)
        {
            _session = null;
            _accessToken = "";
            _refreshToken = "";
            _store.ClearSession();
        }
    }

    public async Task<LoginData> LoginAsync(
        string apiBaseUrl,
        string username,
        string password,
        CancellationToken cancellationToken = default)
    {
        ApiBaseUrl = apiBaseUrl.TrimEnd('/') + "/";
        var login = await PostPublicAsync<LoginData>(
            "auth/login/",
            new
            {
                username,
                password,
                device_name = Environment.MachineName,
                client_version = "0.1.0",
            },
            cancellationToken);
        _session = _store.StoreSession(ApiBaseUrl, login);
        _accessToken = login.AccessToken;
        _refreshToken = login.RefreshToken;
        return login;
    }

    public async Task LogoutAsync(CancellationToken cancellationToken = default)
    {
        if (_session is not null)
        {
            try
            {
                await SendDataAsync<object?>(
                    HttpMethod.Post,
                    "auth/logout/",
                    null,
                    cancellationToken);
            }
            catch
            {
                // Local logout still clears the credential even when offline.
            }
        }
        _session = null;
        _accessToken = "";
        _refreshToken = "";
        _store.ClearSession();
    }

    public async Task<HealthData> GetHealthAsync(CancellationToken cancellationToken = default)
    {
        return await GetPublicAsync<HealthData>("health/", cancellationToken);
    }

    public async Task<List<CourseItem>> GetCoursesAsync(
        CancellationToken cancellationToken = default)
    {
        return await SendDataAsync<List<CourseItem>>(
            HttpMethod.Get,
            "my/courses/",
            null,
            cancellationToken);
    }

    public Task<LessonState> GetLessonAsync(string slug, object? action, CancellationToken token)
    {
        return SendDataAsync<LessonState>(action is null ? HttpMethod.Get : HttpMethod.Post,
            $"courses/{Uri.EscapeDataString(slug)}/lesson/", action, token);
    }

    public async Task ExportLessonAsync(
        string slug, string kind, byte[]? logo, string destination, CancellationToken token)
    {
        if (_session is null) throw new ApiException("请先登录。", "authentication_required", 401);
        if (kind is not ("720" or "1080" or "project"))
            throw new ArgumentOutOfRangeException(nameof(kind));
        var temporary = Path.Combine(Path.GetDirectoryName(destination)!, $".smartedu-{Guid.NewGuid():N}.part");
        var mediaType = kind == "project" ? "application/zip" : "video/mp4";
        const int limit = 128 * 1024 * 1024;
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
        timeout.CancelAfter(TimeSpan.FromMinutes(2));
        using var client = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false })
        {
            Timeout = Timeout.InfiniteTimeSpan,
        };
        try
        {
            for (var attempt = 0; attempt < 2; attempt++)
            {
                using var request = new HttpRequestMessage(HttpMethod.Post,
                    AbsoluteUrl($"courses/{Uri.EscapeDataString(slug)}/lesson/export/{kind}/"));
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _accessToken);
                if (logo is not null)
                {
                    var multipart = new MultipartFormDataContent();
                    var picture = new ByteArrayContent(logo);
                    picture.Headers.ContentType = new MediaTypeHeaderValue("image/png");
                    multipart.Add(picture, "logo", "logo.png");
                    request.Content = multipart;
                }
                using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, timeout.Token);
                if (response.StatusCode == HttpStatusCode.Unauthorized && attempt == 0)
                {
                    await RefreshAsync(timeout.Token);
                    continue;
                }
                if (!response.IsSuccessStatusCode)
                    await ReadEnvelopeAsync<JsonElement>(response, timeout.Token);
                if (response.Content.Headers.ContentType?.MediaType != mediaType
                    || response.Content.Headers.ContentLength > limit)
                    throw new IOException("导出文件类型或大小不符合要求。");
                await using (var file = File.Open(temporary, FileMode.CreateNew, FileAccess.Write))
                await using (var source = await response.Content.ReadAsStreamAsync(timeout.Token))
                {
                    var buffer = new byte[65536];
                    for (int count; (count = await source.ReadAsync(buffer, timeout.Token)) > 0;)
                    {
                        if (file.Length + count > limit) throw new IOException("导出文件超过 128 MB。");
                        await file.WriteAsync(buffer.AsMemory(0, count), timeout.Token);
                    }
                    if (file.Length == 0 || (response.Content.Headers.ContentLength is long size && size != file.Length))
                        throw new IOException("未收到完整导出文件，请重试。");
                }
                timeout.Token.ThrowIfCancellationRequested();
                File.Move(temporary, destination, overwrite: true);
                return;
            }
            throw new ApiException("课件导出授权已失效。", "authentication_required", 401);
        }
        finally
        {
            if (File.Exists(temporary)) File.Delete(temporary);
        }
    }

    public async Task<byte[]> GetLessonMediaAsync(string slug, int number, string kind, CancellationToken token)
    {
        if (_session is null) throw new ApiException("请先登录。", "authentication_required", 401);
        for (var attempt = 0; attempt < 2; attempt++)
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                AbsoluteUrl($"courses/{Uri.EscapeDataString(slug)}/lesson/{number}/{kind}/"));
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _accessToken);
            using var response = await _http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, token);
            if (response.StatusCode == HttpStatusCode.Unauthorized && attempt == 0)
            {
                await RefreshAsync(token);
                continue;
            }
            if (!response.IsSuccessStatusCode)
                throw new ApiException("此课件媒体暂时无法读取。", "lesson_media", (int)response.StatusCode);
            const int limit = 24 * 1024 * 1024;
            using var buffer = new MemoryStream();
            await using var body = await response.Content.ReadAsStreamAsync(token);
            var chunk = new byte[65536];
            for (var read = await body.ReadAsync(chunk, token); read > 0; read = await body.ReadAsync(chunk, token))
            {
                if (buffer.Length + read > limit) throw new IOException("单页媒体超过播放器上限。");
                buffer.Write(chunk, 0, read);
            }
            return buffer.ToArray();
        }
        throw new ApiException("媒体授权已失效。", "authentication_required", 401);
    }

    public Task<List<GalleryItem>> GetGalleriesAsync(CancellationToken token) =>
        SendDataAsync<List<GalleryItem>>(HttpMethod.Get, "my/scenes/", null, token);

    public Task CheckGalleryAccessAsync(string slug, CancellationToken token) =>
        SendDataAsync<JsonElement>(HttpMethod.Get, $"my/scenes/{Uri.EscapeDataString(slug)}/offline/access/", null, token);

    public async Task DownloadGalleryAsync(string slug, Stream target, CancellationToken token)
    {
        for (var attempt = 0; attempt < 2; attempt++)
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, AbsoluteUrl($"my/scenes/{Uri.EscapeDataString(slug)}/offline/"));
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _accessToken);
            using var response = await _http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, token);
            if (response.StatusCode == HttpStatusCode.Unauthorized && attempt == 0)
            {
                await RefreshAsync(token);
                continue;
            }
            if (!response.IsSuccessStatusCode || response.Content.Headers.ContentType?.MediaType != "application/zip")
                throw new ApiException("该场馆暂时无法离线下载。", "offline_scene", (int)response.StatusCode);
            await using var body = await response.Content.ReadAsStreamAsync(token);
            var chunk = new byte[65536];
            for (int length; (length = await body.ReadAsync(chunk, token)) > 0;)
            {
                if (target.Length + length > OfflineGallery.MaxBytes) throw new IOException("场馆下载超过大小上限。");
                await target.WriteAsync(chunk.AsMemory(0, length), token);
            }
            return;
        }
        throw new ApiException("场馆下载授权已失效。", "offline_scene", 401);
    }

    public async Task<CookieCollection> GetWorkspaceCookiesAsync(CancellationToken token)
    {
        var jar = new CookieContainer();
        using var handler = new HttpClientHandler { CookieContainer = jar, AllowAutoRedirect = false };
        using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(20) };
        var uri = new Uri(AbsoluteUrl("client/workspace/"));
        for (var attempt = 0; attempt < 2; attempt++)
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, uri);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _accessToken);
            request.Content = CreateJsonContent(new { });
            using var response = await client.SendAsync(request, token);
            if (response.StatusCode == HttpStatusCode.Unauthorized && attempt == 0)
            {
                await RefreshAsync(token);
                continue;
            }
            await ReadEnvelopeAsync<JsonElement>(response, token);
            var cookies = jar.GetCookies(new Uri(ApiBaseUrl));
            if (cookies.Count == 0) throw new ApiException("教学空间未取得登录会话。", "workspace_cookie");
            return cookies;
        }
        throw new ApiException("教学空间登录已过期。", "authentication_required", 401);
    }

    public async Task<List<ResourceItem>> GetResourcesAsync(
        CancellationToken cancellationToken = default)
    {
        return await SendDataAsync<List<ResourceItem>>(
            HttpMethod.Get,
            "resources/",
            null,
            cancellationToken);
    }

    public async Task<List<GradeRecordView>> GetGradesAsync(
        CancellationToken cancellationToken = default)
    {
        return await SendDataAsync<List<GradeRecordView>>(
            HttpMethod.Get,
            "grades/",
            null,
            cancellationToken);
    }

    public async Task<List<ClientNotificationItem>> GetNotificationsAsync(
        CancellationToken cancellationToken = default)
    {
        return await SendDataAsync<List<ClientNotificationItem>>(
            HttpMethod.Get,
            "notifications/",
            null,
            cancellationToken);
    }

    public async Task<ClientNotificationItem> MarkNotificationReadAsync(
        int notificationId,
        CancellationToken cancellationToken = default)
    {
        return await SendDataAsync<ClientNotificationItem>(
            HttpMethod.Post,
            $"notifications/{notificationId}/read/",
            null,
            cancellationToken);
    }

    public async Task<SyncResult> SyncLearningAsync(
        IReadOnlyList<QueuedLearningEvent> events,
        CancellationToken cancellationToken = default)
    {
        return await SendDataAsync<SyncResult>(
            HttpMethod.Post,
            "learning/sync/",
            new
            {
                events = events.Select(item => new
                {
                    client_event_id = item.ClientEventId,
                    course_id = item.CourseId,
                    chapter_id = item.ChapterId,
                    event_type = item.EventType,
                    active_seconds = item.ActiveSeconds,
                    occurred_at = item.OccurredAt,
                }),
            },
            cancellationToken);
    }

    public async Task<LocalResourceRecord> DownloadResourceAsync(
        ResourceItem resource,
        IProgress<double>? progress = null,
        CancellationToken cancellationToken = default)
    {
        var grant = await SendDataAsync<DownloadGrantData>(
            HttpMethod.Post,
            $"resources/{resource.Id}/grant/",
            null,
            cancellationToken);
        var safeName = $"{resource.Id}-{SafeFileName(grant.Filename)}";
        var finalPath = Path.Combine(_store.DownloadDirectory, safeName);
        var partPath = finalPath + ".part";
        long existingBytes = File.Exists(partPath) ? new FileInfo(partPath).Length : 0;
        if (existingBytes == grant.FileSize && grant.FileSize > 0)
        {
            progress?.Report(1);
        }
        else
        {
            using var request = new HttpRequestMessage(
                HttpMethod.Get,
                AbsoluteUrl($"resources/{resource.Id}/download/"));
            request.Headers.Authorization = new AuthenticationHeaderValue(
                "Bearer",
                _accessToken);
            request.Headers.Add("X-Download-Grant", grant.GrantToken);
            if (existingBytes > 0)
            {
                request.Headers.Range = new RangeHeaderValue(existingBytes, null);
            }
            using var response = await _http.SendAsync(
                request,
                HttpCompletionOption.ResponseHeadersRead,
                cancellationToken);
            if (response.StatusCode == HttpStatusCode.Unauthorized)
            {
                await RefreshAsync(cancellationToken);
                return await DownloadResourceAsync(resource, progress, cancellationToken);
            }
            response.EnsureSuccessStatusCode();
            var append = response.StatusCode == HttpStatusCode.PartialContent;
            if (!append) existingBytes = 0;
            await using var source = await response.Content.ReadAsStreamAsync(cancellationToken);
            await using var target = new FileStream(
                partPath,
                append ? FileMode.Append : FileMode.Create,
                FileAccess.Write,
                FileShare.None,
                128 * 1024,
                true);
            var buffer = new byte[128 * 1024];
            long totalRead = existingBytes;
            while (true)
            {
                var read = await source.ReadAsync(buffer, cancellationToken);
                if (read == 0) break;
                await target.WriteAsync(buffer.AsMemory(0, read), cancellationToken);
                totalRead += read;
                if (grant.FileSize > 0)
                    progress?.Report(Math.Min(1, totalRead / (double)grant.FileSize));
            }
        }

        var actualHash = await ComputeSha256Async(partPath, cancellationToken);
        if (!string.Equals(
                actualHash,
                grant.ChecksumSha256,
                StringComparison.OrdinalIgnoreCase))
        {
            File.Delete(partPath);
            throw new ApiException(
                "下载文件校验失败，已删除不完整文件，请重试。",
                "checksum_mismatch");
        }
        File.Move(partPath, finalPath, true);
        var record = new LocalResourceRecord
        {
            ResourceId = resource.Id,
            Title = resource.Title,
            LocalPath = finalPath,
            OriginalFilename = grant.Filename,
            ChecksumSha256 = grant.ChecksumSha256,
            DownloadedAt = DateTimeOffset.UtcNow,
            OfflineGrantExpiresAt = grant.ExpiresAt,
            License = resource.License,
        };
        _store.UpsertLocalResource(record);
        progress?.Report(1);
        return record;
    }

    private async Task RefreshAsync(CancellationToken cancellationToken)
    {
        if (_session is null || string.IsNullOrEmpty(_refreshToken))
            throw new ApiException("登录会话已过期，请重新登录。", "session_expired", 401);
        var refreshed = await PostPublicAsync<LoginData>(
            "auth/refresh/",
            new { refresh_token = _refreshToken },
            cancellationToken);
        var user = _session.User;
        _session = _store.StoreSession(ApiBaseUrl, refreshed, user);
        _accessToken = refreshed.AccessToken;
        _refreshToken = refreshed.RefreshToken;
    }

    private async Task<T> GetPublicAsync<T>(
        string path,
        CancellationToken cancellationToken)
    {
        using var response = await _http.GetAsync(AbsoluteUrl(path), cancellationToken);
        return await ReadEnvelopeAsync<T>(response, cancellationToken);
    }

    private async Task<T> PostPublicAsync<T>(
        string path,
        object body,
        CancellationToken cancellationToken)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, AbsoluteUrl(path))
        {
            Content = CreateJsonContent(body),
        };
        using var response = await _http.SendAsync(request, cancellationToken);
        return await ReadEnvelopeAsync<T>(response, cancellationToken);
    }

    private async Task<T> SendDataAsync<T>(
        HttpMethod method,
        string path,
        object? body,
        CancellationToken cancellationToken)
    {
        if (_session is null)
            throw new ApiException("请先登录。", "authentication_required", 401);
        for (var attempt = 0; attempt < 2; attempt++)
        {
            using var request = new HttpRequestMessage(method, AbsoluteUrl(path));
            request.Headers.Authorization = new AuthenticationHeaderValue(
                "Bearer",
                _accessToken);
            if (body is not null)
                request.Content = CreateJsonContent(body);
            using var response = await _http.SendAsync(request, cancellationToken);
            if (response.StatusCode == HttpStatusCode.Unauthorized && attempt == 0)
            {
                await RefreshAsync(cancellationToken);
                continue;
            }
            return await ReadEnvelopeAsync<T>(response, cancellationToken);
        }
        throw new ApiException("请求未完成。", "request_failed");
    }

    private static async Task<T> ReadEnvelopeAsync<T>(
        HttpResponseMessage response,
        CancellationToken cancellationToken)
    {
        var text = await response.Content.ReadAsStringAsync(cancellationToken);
        ApiEnvelope<T>? envelope = null;
        try
        {
            envelope = JsonSerializer.Deserialize<ApiEnvelope<T>>(text, JsonOptions);
        }
        catch (JsonException)
        {
            // The server returned an unexpected response.
        }
        if (!response.IsSuccessStatusCode || envelope is null || !envelope.Success)
        {
            throw new ApiException(
                envelope?.Error?.Message ?? $"服务请求失败（HTTP {(int)response.StatusCode}）。",
                envelope?.Error?.Code ?? "api_error",
                (int)response.StatusCode);
        }
        return envelope.Data!;
    }

    private string AbsoluteUrl(string path)
    {
        return new Uri(new Uri(ApiBaseUrl), path).ToString();
    }

    private static StringContent CreateJsonContent(object body)
    {
        return new StringContent(
            JsonSerializer.Serialize(body, JsonOptions),
            System.Text.Encoding.UTF8,
            "application/json");
    }

    private static string SafeFileName(string name)
    {
        var fileName = Path.GetFileName(name);
        foreach (var character in Path.GetInvalidFileNameChars())
            fileName = fileName.Replace(character, '_');
        return string.IsNullOrWhiteSpace(fileName) ? "resource.bin" : fileName;
    }

    private static async Task<string> ComputeSha256Async(
        string path,
        CancellationToken cancellationToken)
    {
        await using var stream = File.OpenRead(path);
        var hash = await SHA256.HashDataAsync(stream, cancellationToken);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}

public sealed class GradeRecordView
{
    [System.Text.Json.Serialization.JsonPropertyName("id")]
    public int Id { get; set; }

    [System.Text.Json.Serialization.JsonPropertyName("course_title")]
    public string CourseTitle { get; set; } = "";

    [System.Text.Json.Serialization.JsonPropertyName("source_type_label")]
    public string SourceTypeLabel { get; set; } = "";

    [System.Text.Json.Serialization.JsonPropertyName("title")]
    public string Title { get; set; } = "";

    [System.Text.Json.Serialization.JsonPropertyName("score")]
    public decimal Score { get; set; }

    [System.Text.Json.Serialization.JsonPropertyName("max_score")]
    public decimal MaxScore { get; set; }

    [System.Text.Json.Serialization.JsonPropertyName("published_at")]
    public DateTimeOffset PublishedAt { get; set; }
    public string Summary => $"{CourseTitle} · {SourceTypeLabel} · {Title} · {Score}/{MaxScore}";
}

public sealed class SyncResult
{
    [System.Text.Json.Serialization.JsonPropertyName("accepted")]
    public int Accepted { get; set; }

    [System.Text.Json.Serialization.JsonPropertyName("duplicates")]
    public int Duplicates { get; set; }

    [System.Text.Json.Serialization.JsonPropertyName("total_effective_seconds")]
    public int TotalEffectiveSeconds { get; set; }

    [System.Text.Json.Serialization.JsonPropertyName("rejected")]
    public List<RejectedLearningEvent> Rejected { get; set; } = [];
}

public sealed class RejectedLearningEvent
{
    [System.Text.Json.Serialization.JsonPropertyName("client_event_id")]
    public string ClientEventId { get; set; } = "";

    [System.Text.Json.Serialization.JsonPropertyName("message")]
    public string Message { get; set; } = "";
}

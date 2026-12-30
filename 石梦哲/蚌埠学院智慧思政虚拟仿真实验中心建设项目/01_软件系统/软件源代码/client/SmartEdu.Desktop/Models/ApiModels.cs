using System.Text.Json.Serialization;

namespace SmartEdu.Desktop.Models;

public sealed class ApiEnvelope<T>
{
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    [JsonPropertyName("data")]
    public T? Data { get; set; }

    [JsonPropertyName("error")]
    public ApiError? Error { get; set; }
}

public sealed class ApiError
{
    [JsonPropertyName("code")]
    public string Code { get; set; } = "";

    [JsonPropertyName("message")]
    public string Message { get; set; } = "";
}

public sealed class ApiException : Exception
{
    public ApiException(string message, string code = "api_error", int? status = null)
        : base(message)
    {
        Code = code;
        Status = status;
    }

    public string Code { get; }
    public int? Status { get; }
}

public sealed class LoginData
{
    [JsonPropertyName("access_token")]
    public string AccessToken { get; set; } = "";

    [JsonPropertyName("refresh_token")]
    public string RefreshToken { get; set; } = "";

    [JsonPropertyName("access_expires_at")]
    public DateTimeOffset AccessExpiresAt { get; set; }

    [JsonPropertyName("refresh_expires_at")]
    public DateTimeOffset RefreshExpiresAt { get; set; }

    [JsonPropertyName("user")]
    public UserProfile User { get; set; } = new();
}

public sealed class UserProfile
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("username")]
    public string Username { get; set; } = "";

    [JsonPropertyName("display_name")]
    public string DisplayName { get; set; } = "";

    [JsonPropertyName("role")]
    public string Role { get; set; } = "";

    [JsonPropertyName("role_label")]
    public string RoleLabel { get; set; } = "";

    [JsonPropertyName("organization")]
    public string Organization { get; set; } = "";
}

public sealed class CourseItem
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("title")]
    public string Title { get; set; } = "";

    [JsonPropertyName("slug")]
    public string Slug { get; set; } = "";

    [JsonPropertyName("description")]
    public string Description { get; set; } = "";

    [JsonPropertyName("teacher_name")]
    public string TeacherName { get; set; } = "";

    [JsonPropertyName("chapter_count")]
    public int ChapterCount { get; set; }

    [JsonPropertyName("resource_count")]
    public int ResourceCount { get; set; }

    [JsonPropertyName("progress_percent")]
    public string ProgressPercent { get; set; } = "0.00";

    [JsonPropertyName("effective_seconds")]
    public int EffectiveSeconds { get; set; }

    public string Summary => $"{TeacherName} · {ChapterCount} 个章节 · {ResourceCount} 个资源";
    public string ProgressText => $"{ProgressPercent}% · {EffectiveSeconds / 60} 分钟有效学习";
}

public sealed class ResourceItem
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("title")]
    public string Title { get; set; } = "";

    [JsonPropertyName("description")]
    public string Description { get; set; } = "";

    [JsonPropertyName("resource_kind_label")]
    public string ResourceKindLabel { get; set; } = "";

    [JsonPropertyName("original_filename")]
    public string OriginalFilename { get; set; } = "";

    [JsonPropertyName("file_size")]
    public long FileSize { get; set; }

    [JsonPropertyName("checksum_sha256")]
    public string ChecksumSha256 { get; set; } = "";

    [JsonPropertyName("version")]
    public int Version { get; set; }

    [JsonPropertyName("license")]
    public string License { get; set; } = "";

    [JsonPropertyName("is_offline_allowed")]
    public bool IsOfflineAllowed { get; set; }

    [JsonPropertyName("offline_ttl_hours")]
    public int OfflineTtlHours { get; set; }

    [JsonPropertyName("playable")]
    public bool Playable { get; set; }

    [JsonPropertyName("playback_status")]
    public string PlaybackStatus { get; set; } = "";

    [JsonPropertyName("grant_url")]
    public string GrantUrl { get; set; } = "";

    [JsonPropertyName("download_url")]
    public string DownloadUrl { get; set; } = "";

    public string Summary => $"{ResourceKindLabel} · {FormatBytes(FileSize)} · 第 {Version} 版";

    private static string FormatBytes(long bytes)
    {
        if (bytes >= 1024 * 1024) return $"{bytes / 1024d / 1024d:F1} MB";
        if (bytes >= 1024) return $"{bytes / 1024d:F1} KB";
        return $"{bytes} B";
    }
}

public sealed class DownloadGrantData
{
    [JsonPropertyName("grant_token")]
    public string GrantToken { get; set; } = "";

    [JsonPropertyName("expires_at")]
    public DateTimeOffset ExpiresAt { get; set; }

    [JsonPropertyName("resource_id")]
    public int ResourceId { get; set; }

    [JsonPropertyName("checksum_sha256")]
    public string ChecksumSha256 { get; set; } = "";

    [JsonPropertyName("file_size")]
    public long FileSize { get; set; }

    [JsonPropertyName("filename")]
    public string Filename { get; set; } = "";
}

public sealed class HealthData
{
    [JsonPropertyName("status")]
    public string Status { get; set; } = "";

    [JsonPropertyName("version")]
    public string Version { get; set; } = "";

    [JsonPropertyName("server_time")]
    public DateTimeOffset ServerTime { get; set; }
}

public sealed class ClientNotificationItem
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("kind")]
    public string Kind { get; set; } = "";

    [JsonPropertyName("kind_label")]
    public string KindLabel { get; set; } = "";

    [JsonPropertyName("title")]
    public string Title { get; set; } = "";

    [JsonPropertyName("body")]
    public string Body { get; set; } = "";

    [JsonPropertyName("action_url")]
    public string ActionUrl { get; set; } = "";

    [JsonPropertyName("is_read")]
    public bool IsRead { get; set; }

    [JsonPropertyName("created_at")]
    public DateTimeOffset CreatedAt { get; set; }

    public bool IsUnread => !IsRead;

    public string Summary =>
        $"{KindLabel} · {CreatedAt.ToLocalTime():yyyy-MM-dd HH:mm}" +
        (string.IsNullOrWhiteSpace(Body) ? "" : $" · {Body}");
}

public sealed class LocalResourceRecord
{
    public int ResourceId { get; set; }
    public string Title { get; set; } = "";
    public string LocalPath { get; set; } = "";
    public string OriginalFilename { get; set; } = "";
    public string ChecksumSha256 { get; set; } = "";
    public DateTimeOffset DownloadedAt { get; set; }
    public DateTimeOffset OfflineGrantExpiresAt { get; set; }
    public string License { get; set; } = "";
}

public sealed class QueuedLearningEvent
{
    public string ClientEventId { get; set; } = Guid.NewGuid().ToString();
    public int CourseId { get; set; }
    public int? ChapterId { get; set; }
    public string EventType { get; set; } = "heartbeat";
    public int ActiveSeconds { get; set; }
    public DateTimeOffset OccurredAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class StoredSession
{
    public string ApiBaseUrl { get; set; } = "http://127.0.0.1:8000/api/v1/";
    public string ProtectedAccessToken { get; set; } = "";
    public string ProtectedRefreshToken { get; set; } = "";
    public DateTimeOffset AccessExpiresAt { get; set; }
    public DateTimeOffset RefreshExpiresAt { get; set; }
    public UserProfile User { get; set; } = new();
}

public sealed class LocalStateData
{
    public StoredSession? Session { get; set; }
    public List<LocalResourceRecord> LocalResources { get; set; } = [];
    public List<QueuedLearningEvent> PendingLearningEvents { get; set; } = [];
}

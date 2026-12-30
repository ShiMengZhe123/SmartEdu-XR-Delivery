using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using SmartEdu.Desktop.Models;

namespace SmartEdu.Desktop.Services;

public sealed class LocalStateStore
{
    private readonly object _gate = new();
    private readonly string _statePath;
    private LocalStateData _state;
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        PropertyNameCaseInsensitive = true,
    };

    public LocalStateStore()
    {
        var configuredDirectory = Environment.GetEnvironmentVariable("SMARTEDU_CLIENT_DATA_DIR");
        RootDirectory = !string.IsNullOrWhiteSpace(configuredDirectory) &&
                        Path.IsPathFullyQualified(configuredDirectory)
            ? Path.GetFullPath(configuredDirectory)
            : Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "SmartEduXR");
        DownloadDirectory = Path.Combine(RootDirectory, "Downloads");
        Directory.CreateDirectory(DownloadDirectory);
        _statePath = Path.Combine(RootDirectory, "client-state.json");
        _state = LoadFile();
    }

    public string RootDirectory { get; }
    public string DownloadDirectory { get; }

    private LocalStateData LoadFile()
    {
        if (!File.Exists(_statePath)) return new LocalStateData();
        try
        {
            return JsonSerializer.Deserialize<LocalStateData>(
                File.ReadAllText(_statePath),
                JsonOptions) ?? new LocalStateData();
        }
        catch
        {
            return new LocalStateData();
        }
    }

    public void Save()
    {
        lock (_gate)
        {
            var tempPath = _statePath + ".tmp";
            File.WriteAllText(
                tempPath,
                JsonSerializer.Serialize(_state, JsonOptions),
                Encoding.UTF8);
            File.Move(tempPath, _statePath, true);
        }
    }

    public StoredSession? RestoreSession()
    {
        var stored = _state.Session;
        if (stored is null || stored.RefreshExpiresAt <= DateTimeOffset.UtcNow) return null;
        try
        {
            // Work on a copy. The persisted state must always retain DPAPI ciphertext,
            // even when a later download or learning update saves the state file.
            return new StoredSession
            {
                ApiBaseUrl = stored.ApiBaseUrl,
                ProtectedAccessToken = Unprotect(stored.ProtectedAccessToken),
                ProtectedRefreshToken = Unprotect(stored.ProtectedRefreshToken),
                AccessExpiresAt = stored.AccessExpiresAt,
                RefreshExpiresAt = stored.RefreshExpiresAt,
                User = stored.User,
            };
        }
        catch
        {
            ClearSession();
            return null;
        }
    }

    public StoredSession StoreSession(
        string apiBaseUrl,
        LoginData login,
        UserProfile? user = null)
    {
        var session = new StoredSession
        {
            ApiBaseUrl = apiBaseUrl.TrimEnd('/') + "/",
            ProtectedAccessToken = Protect(login.AccessToken),
            ProtectedRefreshToken = Protect(login.RefreshToken),
            AccessExpiresAt = login.AccessExpiresAt,
            RefreshExpiresAt = login.RefreshExpiresAt,
            User = user ?? login.User,
        };
        _state.Session = session;
        Save();
        return session;
    }

    public void ClearSession()
    {
        _state.Session = null;
        Save();
    }

    public IReadOnlyList<LocalResourceRecord> LocalResources
    {
        get
        {
            lock (_gate) return _state.LocalResources.ToList();
        }
    }

    public IReadOnlyList<QueuedLearningEvent> PendingLearningEvents
    {
        get
        {
            lock (_gate) return _state.PendingLearningEvents.ToList();
        }
    }

    public void UpsertLocalResource(LocalResourceRecord record)
    {
        lock (_gate)
        {
            _state.LocalResources.RemoveAll(item => item.ResourceId == record.ResourceId);
            _state.LocalResources.Add(record);
        }
        Save();
    }

    public void QueueLearningEvent(QueuedLearningEvent learningEvent)
    {
        lock (_gate) _state.PendingLearningEvents.Add(learningEvent);
        Save();
    }

    public void RemoveLearningEvents(IEnumerable<string> eventIds)
    {
        var ids = eventIds.ToHashSet(StringComparer.OrdinalIgnoreCase);
        lock (_gate)
        {
            _state.PendingLearningEvents.RemoveAll(item => ids.Contains(item.ClientEventId));
        }
        Save();
    }

    private static string Protect(string value)
    {
        if (string.IsNullOrEmpty(value)) return "";
        var bytes = Encoding.UTF8.GetBytes(value);
        var protectedBytes = ProtectedData.Protect(
            bytes,
            optionalEntropy: null,
            DataProtectionScope.CurrentUser);
        CryptographicOperations.ZeroMemory(bytes);
        return Convert.ToBase64String(protectedBytes);
    }

    private static string Unprotect(string value)
    {
        if (string.IsNullOrEmpty(value)) return "";
        var protectedBytes = Convert.FromBase64String(value);
        var bytes = ProtectedData.Unprotect(
            protectedBytes,
            optionalEntropy: null,
            DataProtectionScope.CurrentUser);
        var result = Encoding.UTF8.GetString(bytes);
        CryptographicOperations.ZeroMemory(bytes);
        return result;
    }
}

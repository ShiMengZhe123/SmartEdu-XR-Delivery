using System.IO.Compression;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace SmartEdu.Desktop.Services;

/// <summary>Reads a teacher's exported project without extracting files or modifying course records.</summary>
internal sealed class LessonProject : IDisposable
{
    private const int MaxArchiveBytes = 128 * 1024 * 1024;
    private const int MaxPageMediaBytes = 24 * 1024 * 1024;
    private readonly ZipArchive _archive;
    private readonly Dictionary<string, ZipArchiveEntry> _entries;
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    private LessonProject(ZipArchive archive)
    {
        _archive = archive;
        _entries = _archive.Entries.ToDictionary(entry => entry.FullName, StringComparer.Ordinal);
        using var stream = new MemoryStream(ReadEntry("presentation.json", 16 * 1024 * 1024));
        Document = JsonSerializer.Deserialize<ProjectDocument>(stream, JsonOptions)
            ?? throw new InvalidDataException("课程工程缺少配置。");
        if (Document.Version != 1 || Document.Pages is null || Document.Pages.Count is < 1 or > 60
            || Document.Title is null || Document.Objectives is null || Document.Summary is null
            || Document.Voice is null || Document.Source is null || !Document.Source.StartsWith("source/", StringComparison.Ordinal)
            || Document.Source[7..].Length == 0 || Document.Source[7..].Contains('/')
            || !_entries.ContainsKey(Document.Source))
            throw new InvalidDataException("课程工程格式无效或课件原件缺失。");

        if (Document.Pages.Any(page => page is null || page.Number is < 1 or > 65535
                                      || page.Seconds is < 5 or > 600 || page.Title is null || page.Narration is null
                                      || page.Chapter is null || page.Text is null
                                      || page.Checkpoint?.Stem is null || page.Checkpoint.Options is null
                                      || page.Checkpoint.Options.Any(option => option is null || option.Key is null || option.Text is null))
            || Document.Pages.Select(page => page.Number).Distinct().Count() != Document.Pages.Count)
            throw new InvalidDataException("课件页编号、时长或题目配置无效。");
        Document.Pages.Sort((a, b) => a.Position.CompareTo(b.Position));
        for (var position = 0; position < Document.Pages.Count; position++)
        {
            var page = Document.Pages[position];
            if (page.Position != position || !HasExpectedMedia(page.Image, $"slides/{page.Number}.png")
                || !HasExpectedMedia(page.Audio, $"audio/{page.Number}.wav"))
                throw new InvalidDataException("课件页顺序或媒体引用有误。");
        }
    }

    public ProjectDocument Document { get; }

    public static LessonProject Open(string path)
    {
        var stream = File.OpenRead(path);
        ZipArchive? archive = null;
        try
        {
            if (stream.Length > MaxArchiveBytes)
                throw new InvalidDataException("课程工程文件超过 128 MB。");
            archive = new ZipArchive(stream, ZipArchiveMode.Read);
            var entries = archive.Entries;
            if (entries.Count is < 3 or > 124 || entries.Any(entry => entry.Length > MaxArchiveBytes
                        || entry.FullName.Contains('\\') || entry.FullName.StartsWith('/')
                        || entry.FullName.Split('/').Any(part => part is "" or "." or ".."))
                || entries.Sum(entry => entry.Length) > (long)MaxArchiveBytes)
                throw new InvalidDataException("课程工程内容或大小不符合要求。");
            return new LessonProject(archive);
        }
        catch (Exception error)
        {
            archive?.Dispose();
            stream.Dispose();
            if (error is JsonException or ArgumentException or NotSupportedException)
                throw new InvalidDataException("无法读取此课程工程的配置。", error);
            throw;
        }
    }

    public byte[]? ReadMedia(string? reference) =>
        reference is null ? null : ReadEntry(reference, MaxPageMediaBytes);

    private bool HasExpectedMedia(string? reference, string expected) =>
        reference is null || reference == expected
            && _entries.TryGetValue(reference, out var entry) && entry.Length is > 0 and <= MaxPageMediaBytes;

    private byte[] ReadEntry(string name, int maximum)
    {
        if (!_entries.TryGetValue(name, out var entry) || entry.Length <= 0 || entry.Length > maximum)
            throw new InvalidDataException("课程工程缺少必要文件，或文件超出大小限制。");
        using var source = entry.Open();
        var bytes = new byte[entry.Length];
        source.ReadExactly(bytes);
        if (source.ReadByte() != -1) throw new InvalidDataException("课程工程文件长度有误。");
        return bytes;
    }

    public void Dispose() => _archive.Dispose();
}

internal sealed class ProjectDocument
{
    public int Version { get; set; }
    public string Title { get; set; } = "";
    public string Source { get; set; } = "";
    public string Objectives { get; set; } = "";
    public string Summary { get; set; } = "";
    public string Voice { get; set; } = "";
    [JsonPropertyName("show_avatar")] public bool ShowAvatar { get; set; }
    [JsonPropertyName("show_subtitles")] public bool ShowSubtitles { get; set; } = true;
    public List<ProjectPage> Pages { get; set; } = [];
}

internal sealed class ProjectPage
{
    public int Position { get; set; }
    public int Number { get; set; }
    public int Seconds { get; set; }
    public string Title { get; set; } = "";
    public string Chapter { get; set; } = "";
    public string Text { get; set; } = "";
    public string Narration { get; set; } = "";
    public string? Image { get; set; }
    public string? Audio { get; set; }
    public LessonCheckpoint Checkpoint { get; set; } = new();
}

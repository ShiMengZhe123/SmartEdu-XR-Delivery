package cn.smartedu.xr;

import android.webkit.WebResourceResponse;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.time.Instant;
import java.util.Collections;
import java.util.HashSet;
import java.util.zip.ZipInputStream;
import org.json.JSONObject;

final class OfflineGallery {
    static final long MAX_BYTES = 184L * 1024 * 1024;
    private static final String ENTRY = "(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+(?:\\.[A-Za-z0-9_-]+)*";

    static JSONObject extract(File archive, File destination, String slug, int user) throws Exception {
        long bytes = 0;
        var names = new HashSet<String>();
        try (var zip = new ZipInputStream(new FileInputStream(archive))) {
            byte[] buffer = new byte[65536];
            for (var item = zip.getNextEntry(); item != null; item = zip.getNextEntry()) {
                String name = item.getName();
                if (item.isDirectory() || !name.matches(ENTRY) || !names.add(name) || names.size() > 150)
                    throw new IOException("离线包包含无效条目。");
                File target = new File(destination, name);
                Files.createDirectories(target.getParentFile().toPath());
                try (var output = Files.newOutputStream(target.toPath())) {
                    for (int count; (count = zip.read(buffer)) != -1;) {
                        bytes += count;
                        if (bytes > MAX_BYTES) throw new IOException("离线包超过大小上限。");
                        output.write(buffer, 0, count);
                    }
                }
            }
        }
        JSONObject manifest = verify(destination, slug, user);
        if (names.size() != manifest.getJSONObject("files").length() + 1)
            throw new IOException("离线包包含未校验文件。");
        return manifest;
    }

    static JSONObject verify(File directory, String slug, int user) throws Exception {
        File manifestFile = new File(directory, "manifest.json");
        if (!manifestFile.isFile() || manifestFile.length() > 256 * 1024)
            throw new IOException("缺少有效的离线校验清单。");
        JSONObject manifest = new JSONObject(new String(Files.readAllBytes(manifestFile.toPath()), java.nio.charset.StandardCharsets.UTF_8));
        if (manifest.getInt("schema") != 1 || manifest.getInt("user") != user ||
            !manifest.getString("slug").equals(slug) || !Instant.parse(manifest.getString("expires")).isAfter(Instant.now()))
            throw new IOException("该离线场馆授权已失效。");
        JSONObject files = manifest.getJSONObject("files");
        if (!files.has("index.html") || files.length() > 149) throw new IOException("离线场馆缺少有效入口。");
        long total = 0;
        for (var keys = files.keys(); keys.hasNext();) {
            String name = keys.next();
            if (!name.matches(ENTRY) || "manifest.json".equals(name)) throw new IOException("文件路径无效。");
            JSONObject expected = files.getJSONObject(name);
            File file = new File(directory, name);
            total += file.length();
            if (total > MAX_BYTES || !file.isFile() || file.length() != expected.getLong("bytes")
                || !PlatformApi.fileHash(file).equalsIgnoreCase(expected.getString("sha256")))
                throw new IOException("离线校验失败，请重新下载。");
        }
        return manifest;
    }

    static void deleteFiles(File directory) {
        File[] files = directory.listFiles();
        if (files != null) for (File file : files) {
            if (file.isDirectory()) deleteFiles(file);
            else file.delete();
        }
        directory.delete();
    }

    static WebResourceResponse response(File directory, JSONObject files, String path) {
        String name = path == null || !path.startsWith("/") ? "" : path.substring(1);
        if (name.matches(ENTRY) && files.has(name)) {
            String type = name.endsWith(".html") ? "text/html" : name.endsWith(".js") ? "text/javascript"
                : name.endsWith(".css") ? "text/css" : name.endsWith(".svg") ? "image/svg+xml"
                : name.endsWith(".png") ? "image/png" : "application/octet-stream";
            try { return new WebResourceResponse(type, type.startsWith("text/") ? "UTF-8" : null,
                new FileInputStream(new File(directory, name))); }
            catch (IOException error) { /* A missing local file produces the same offline error below. */ }
        }
        return new WebResourceResponse("text/plain", "UTF-8", 404, "Not Found", Collections.emptyMap(), null);
    }
}

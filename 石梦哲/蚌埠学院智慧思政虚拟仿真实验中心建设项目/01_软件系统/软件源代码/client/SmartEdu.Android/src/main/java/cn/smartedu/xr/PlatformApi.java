package cn.smartedu.xr;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.json.JSONObject;

final class PlatformApi {
    private final URI origin;
    private String access = "";
    private String refresh = "";

    PlatformApi(String address) {
        URI entered = URI.create(address.trim());
        String host = entered.getHost();
        String scheme = entered.getScheme();
        boolean emulator = java.util.Arrays.asList("10.0.2.2", "127.0.0.1", "localhost").contains(host == null ? "" : host);
        if (host == null || entered.getUserInfo() != null || entered.getQuery() != null
                || entered.getFragment() != null || !java.util.Arrays.asList("", "/", "/api/v1/").contains(entered.getPath())
                || !("https".equals(scheme) || ("http".equals(scheme) && emulator))) {
            throw new IllegalArgumentException("请输入 HTTPS 服务地址。模拟器可使用本机测试地址。");
        }
        origin = URI.create(scheme + "://" + entered.getRawAuthority());
    }

    boolean sameOrigin(URI url) {
        return origin.getScheme().equalsIgnoreCase(url.getScheme())
                && origin.getHost().equalsIgnoreCase(url.getHost())
                && effectivePort(origin) == effectivePort(url)
                && url.getUserInfo() == null;
    }

    private static int effectivePort(URI url) {
        return url.getPort() >= 0 ? url.getPort() : ("https".equalsIgnoreCase(url.getScheme()) ? 443 : 80);
    }

    String address(String path) {
        URI url = origin.resolve(path);
        if (!sameOrigin(url)) throw new IllegalArgumentException("服务器链接不属于当前平台。");
        return url.toString();
    }

    private HttpURLConnection open(String path, JSONObject payload, boolean authenticate) throws Exception {
        HttpURLConnection connection = (HttpURLConnection) URI.create(address(path)).toURL().openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(9000);
        connection.setReadTimeout(30000);
        if (authenticate) connection.setRequestProperty("Authorization", "Bearer " + access);
        if (payload != null) {
            connection.setRequestMethod("POST");
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
            try (var output = connection.getOutputStream()) {
                output.write(payload.toString().getBytes(StandardCharsets.UTF_8));
            } catch (IOException failure) {
                connection.disconnect();
                throw failure;
            }
        }
        return connection;
    }

    private Reply request(String path, JSONObject payload, boolean authenticate) throws Exception {
        HttpURLConnection connection = open("/api/v1/" + path, payload, authenticate);
        try {
            int status = connection.getResponseCode();
            InputStream body = status >= 400 ? connection.getErrorStream() : connection.getInputStream();
            String text = "";
            if (body != null) {
                try (body; var buffer = new ByteArrayOutputStream()) {
                    byte[] bytes = new byte[8192];
                    int length;
                    while ((length = body.read(bytes)) != -1) {
                        if (buffer.size() + length > 16 * 1024 * 1024) throw new IOException("服务响应过大。");
                        buffer.write(bytes, 0, length);
                    }
                    text = new String(buffer.toByteArray(), StandardCharsets.UTF_8);
                }
            }
            JSONObject envelope;
            try { envelope = new JSONObject(text); }
            catch (Exception malformed) { envelope = new JSONObject(); }
            return new Reply(status, envelope, connection.getHeaderFields());
        } finally {
            connection.disconnect();
        }
    }

    JSONObject login(String name, String password) throws Exception {
        JSONObject data = (JSONObject) checked(request("auth/login/", new JSONObject()
                .put("username", name).put("password", password).put("device_name", "Android"), false));
        setTokens(data);
        return data.getJSONObject("user");
    }

    private void setTokens(JSONObject tokens) throws Exception {
        access = tokens.getString("access_token");
        refresh = tokens.getString("refresh_token");
    }

    private Reply authorized(String path, JSONObject payload) throws Exception {
        Reply reply = request(path, payload, true);
        if (reply.status == 401 && !refresh.isEmpty()) {
            setTokens((JSONObject) checked(request("auth/refresh/", new JSONObject().put("refresh_token", refresh), false)));
            reply = request(path, payload, true);
        }
        return reply;
    }

    Object data(String path, JSONObject payload) throws Exception {
        return checked(authorized(path, payload));
    }

    Map<String, List<String>> workspaceCookies() throws Exception {
        Reply reply = authorized("client/workspace/", new JSONObject());
        checked(reply);
        return reply.headers;
    }

    void logout() throws Exception {
        try { data("auth/logout/", new JSONObject()); }
        finally { access = ""; refresh = ""; }
    }

    void downloadGallery(String slug, File destination) throws Exception {
        if (!slug.matches("[a-z0-9-]{1,80}")) throw new IOException("场馆路径无效。");
        String path = "/api/v1/my/scenes/" + slug + "/offline/?profile=mobile";
        for (int attempt = 0; attempt < 2; attempt++) {
            HttpURLConnection connection = open(path, null, true);
            try {
                int status = connection.getResponseCode();
                if (status == 401 && attempt == 0 && !refresh.isEmpty()) {
                    setTokens((JSONObject) checked(request("auth/refresh/", new JSONObject().put("refresh_token", refresh), false)));
                    continue;
                }
                if (status != 200 || !"application/zip".equals(connection.getContentType()))
                    throw new IOException("当前账号无法下载场馆。");
                try (var input = connection.getInputStream(); var output = Files.newOutputStream(destination.toPath())) {
                    byte[] buffer = new byte[65536];
                    long total = 0;
                    for (int length; (length = input.read(buffer)) != -1;) {
                        total += length;
                        if (total > OfflineGallery.MAX_BYTES) throw new IOException("场馆下载超过大小上限。");
                        output.write(buffer, 0, length);
                    }
                }
                return;
            } finally { connection.disconnect(); }
        }
        throw new IOException("登录会话已失效。");
    }

    void downloadLessonMedia(String slug, int page, String kind, JSONObject record, File destination) throws Exception {
        if (!slug.matches("[a-zA-Z0-9_-]+") || page < 1 ||
                !("image".equals(kind) || "audio".equals(kind))) throw new IOException("课件文件类型无效。");
        long limit = record.getLong("size");
        if (limit < 1 || limit > 24 * 1024 * 1024) throw new IOException("课件文件大小无效。");
        HttpURLConnection connection = open("/api/v1/courses/" + slug + "/lesson/" + page + "/" + kind + "/", null, true);
        try {
            if (connection.getResponseCode() != 200) throw new IOException("当前账号无法下载课件媒体。");
            byte[] chunk = new byte[32768];
            long total = 0;
            try (InputStream input = connection.getInputStream(); var output = new FileOutputStream(destination)) {
                for (int count; (count = input.read(chunk)) != -1;) {
                    total += count;
                    if (total > limit) throw new IOException("课件文件大小不匹配。");
                    output.write(chunk, 0, count);
                }
            }
            if (total != limit || !fileHash(destination).equalsIgnoreCase(record.getString("sha256"))) {
                throw new IOException("课件文件未通过完整性校验。");
            }
        } finally { connection.disconnect(); }
    }

    JSONObject download(JSONObject resource, File destination) throws Exception {
        int id = resource.getInt("id");
        JSONObject grant = (JSONObject) data("resources/" + id + "/grant/", new JSONObject());
        String expected = grant.getString("checksum_sha256");
        long size = grant.getLong("file_size");
        Instant expiration = Instant.parse(grant.getString("expires_at"));
        if (!grant.getBoolean("offline_allowed") || size <= 0 || !expiration.isAfter(Instant.now())) {
            throw new IOException("资源没有有效的离线授权。");
        }
        File partial = new File(destination.getParentFile(), "download-" + UUID.randomUUID() + ".part");
        HttpURLConnection connection = open("/api/v1/resources/" + id + "/download/", null, true);
        connection.setRequestProperty("X-Download-Grant", grant.getString("grant_token"));
        try {
            if (connection.getResponseCode() != 200) throw new IOException("当前账号无法下载该资源。");
            MessageDigest hash = MessageDigest.getInstance("SHA-256");
            long total = 0;
            try (InputStream input = connection.getInputStream(); FileOutputStream output = new FileOutputStream(partial)) {
                byte[] buffer = new byte[65536];
                int length;
                while ((length = input.read(buffer)) != -1) {
                    total += length;
                    if (total > size) throw new IOException("资源尺寸不符。");
                    hash.update(buffer, 0, length);
                    output.write(buffer, 0, length);
                }
            }
            if (total != size || !expected.equalsIgnoreCase(hex(hash.digest()))) {
                throw new IOException("资源完整性校验失败。");
            }
            if (!partial.renameTo(destination)) throw new IOException("无法保存下载文件。");
            return new JSONObject(resource.toString()).put("expires_at", expiration.toString())
                    .put("checksum_sha256", expected).put("local_name", destination.getName());
        } finally {
            connection.disconnect();
            if (partial.exists()) partial.delete();
        }
    }

    static String fileHash(File path) throws Exception {
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        try (var input = new java.io.FileInputStream(path)) {
            byte[] chunk = new byte[65536];
            for (int length; (length = input.read(chunk)) != -1;) hash.update(chunk, 0, length);
        }
        return hex(hash.digest());
    }

    private static String hex(byte[] bytes) {
        char[] hex = "0123456789abcdef".toCharArray();
        StringBuilder builder = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) {
            builder.append(hex[(value & 255) >>> 4]).append(hex[value & 15]);
        }
        return builder.toString();
    }

    private static Object checked(Reply reply) throws Exception {
        if (reply.status >= 200 && reply.status < 300 && reply.envelope.optBoolean("success")) {
            return reply.envelope.get("data");
        }
        JSONObject error = reply.envelope.optJSONObject("error");
        throw new ServerFailure(reply.status,
                error == null ? "平台请求失败（" + reply.status + "）。" : error.optString("message", "平台请求失败。"));
    }

    static final class ServerFailure extends IOException {
        final int status;
        ServerFailure(int status, String message) { super(message); this.status = status; }
    }

    private static final class Reply {
        final int status;
        final JSONObject envelope;
        final Map<String, List<String>> headers;
        Reply(int status, JSONObject envelope, Map<String, List<String>> headers) {
            this.status = status;
            this.envelope = envelope;
            this.headers = headers;
        }
    }
}

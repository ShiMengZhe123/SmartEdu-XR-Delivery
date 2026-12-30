package cn.smartedu.xr;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.text.InputType;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.MediaController;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.VideoView;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.net.URI;
import java.time.Instant;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONObject;

public final class MainActivity extends Activity {
    private static final int INK = 0xff162c49;
    private static final int PAPER = 0xfff3f6fa;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private LinearLayout root;
    private LinearLayout content;
    private TextView status;
    private PlatformApi api;
    private JSONObject user;
    private WebView web;
    private VideoView video;
    private boolean busy;
    private boolean webMode;
    private final android.os.Handler expiryHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private final android.os.Handler syncHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private final Runnable autoSync = () -> syncLessonEvents(false);
    private ConnectivityManager connectivity;
    private boolean observingNetwork;
    private int syncRetries;
    private final ConnectivityManager.NetworkCallback networkCallback = new ConnectivityManager.NetworkCallback() {
        @Override public void onAvailable(Network network) {
            runOnUiThread(() -> {
                syncRetries = 0;
                scheduleLessonSync(1200);
            });
        }
    };

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setStatusBarColor(INK);
        getWindow().setNavigationBarColor(INK);
        connectivity = getSystemService(ConnectivityManager.class);
        loginScreen();
    }

    @Override protected void onStart() {
        super.onStart();
        if (connectivity == null) return;
        try {
            connectivity.registerDefaultNetworkCallback(networkCallback);
            observingNetwork = true;
            syncRetries = 0;
            scheduleLessonSync(1200);
        } catch (SecurityException | IllegalArgumentException unavailable) {
            // The explicit sync action still works if network callbacks are unavailable.
        }
    }

    @Override protected void onStop() {
        if (observingNetwork) {
            connectivity.unregisterNetworkCallback(networkCallback);
            observingNetwork = false;
        }
        syncHandler.removeCallbacks(autoSync);
        super.onStop();
    }

    private void scheduleLessonSync(long delay) {
        syncHandler.removeCallbacks(autoSync);
        if (observingNetwork && user != null && "student".equals(user.optString("role")))
            syncHandler.postDelayed(autoSync, delay);
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    private void screen(String title, boolean scrolling) {
        disposeMedia();
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(PAPER);
        int top = getResources().getIdentifier("status_bar_height", "dimen", "android");
        int bottom = getResources().getIdentifier("navigation_bar_height", "dimen", "android");
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(android.view.WindowInsets.Type.systemBars());
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            } else {
                view.setPadding(0, top == 0 ? 0 : getResources().getDimensionPixelSize(top), 0,
                        bottom == 0 ? 0 : getResources().getDimensionPixelSize(bottom));
            }
            return insets;
        });
        setContentView(root);
        TextView header = new TextView(this);
        header.setBackgroundColor(INK);
        header.setTextColor(Color.WHITE);
        header.setTextSize(21);
        header.setPadding(dp(16), dp(13), dp(16), dp(13));
        header.setText(title);
        root.addView(header);
        status = new TextView(this);
        status.setTextColor(INK);
        status.setPadding(dp(14), dp(4), dp(14), dp(4));
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        root.addView(status);
        content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(12), dp(4), dp(12), dp(12));
        if (scrolling) {
            ScrollView scroll = new ScrollView(this);
            scroll.setFillViewport(true);
            root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
            scroll.addView(content);
        } else {
            root.addView(content, new LinearLayout.LayoutParams(-1, 0, 1));
        }
    }

    private void report(String message) { status.setText(message); }

    private Button button(LinearLayout parent, String label, Runnable action) {
        Button control = new Button(this);
        control.setAllCaps(false);
        control.setTextColor(INK);
        control.setMinHeight(dp(48));
        control.setText(label);
        control.setOnClickListener(view -> { if (!busy) action.run(); });
        parent.addView(control);
        return control;
    }

    private EditText field(String hint, String value, int type) {
        EditText field = new EditText(this);
        field.setSingleLine(true);
        field.setHint(hint);
        field.setContentDescription(hint);
        field.setInputType(type);
        field.setText(value);
        content.addView(field);
        return field;
    }

    private <T> void run(String label, Callable<T> job, Consumer<T> apply) {
        if (busy) return;
        busy = true;
        report(label);
        worker.submit(() -> {
            try {
                T value = job.call();
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    busy = false;
                    report("");
                    apply.accept(value);
                });
            } catch (Exception error) {
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    busy = false;
                    if (error instanceof PlatformApi.ServerFailure
                            && ((PlatformApi.ServerFailure) error).status == 401 && user != null) {
                        finishLogout();
                        report("登录已过期，请重新登录。");
                    } else {
                        report(error instanceof java.net.ConnectException || error instanceof java.net.SocketTimeoutException
                                ? "暂时无法连接服务器，请检查网络或打开已下载资源。"
                                : error.getMessage() == null ? "操作未完成，请重试。" : error.getMessage());
                    }
                });
            }
        });
    }

    private void loginScreen() {
        screen("SmartEdu XR · 登录", true);
        String last = getPreferences(MODE_PRIVATE).getString("platform", "http://127.0.0.1:8793");
        EditText address = field("平台服务地址", last, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        EditText name = field("账号", "", InputType.TYPE_CLASS_TEXT);
        EditText password = field("密码", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        button(content, "登录", () -> {
            final PlatformApi selected;
            try {
                selected = new PlatformApi(address.getText().toString());
            } catch (IllegalArgumentException error) {
                report(error.getMessage());
                return;
            }
            String account = name.getText().toString().trim();
            String entered = password.getText().toString();
            if (account.isEmpty() || entered.isEmpty()) {
                report("请输入账号和密码。");
                return;
            }
            password.setText("");
            run("正在登录…", () -> selected.login(account, entered), profile -> {
                api = selected;
                user = profile;
                getPreferences(MODE_PRIVATE).edit().putString("platform", selected.address("/")).apply();
                home();
                syncRetries = 0;
                scheduleLessonSync(1200);
            });
        });
    }

    private void home() {
        screen("SmartEdu XR · 教学中心", true);
        report(user.optString("display_name") + " · " + user.optString("role_label"));
        button(content, "课程", () -> list("课程", "my/courses/", this::showCourse));
        button(content, "三维场馆", () -> list("三维场馆", "my/scenes/", this::showGallery));
        button(content, "下载教学资源", () -> list("下载教学资源", "resources/", this::confirmDownload));
        button(content, "离线资料", this::offline);
        button(content, "设置与退出", this::settings);
    }

    private void list(String title, String endpoint, Consumer<JSONObject> select) {
        screen(title, true);
        button(content, "返回教学中心", this::home);
        run("正在读取…", () -> (JSONArray) api.data(endpoint, null), items -> {
            if (items.length() == 0) report("当前账号暂无可访问项目。");
            for (int i = 0; i < items.length(); i++) {
                JSONObject item = items.optJSONObject(i);
                if (item != null) button(content, item.optString("title"), () -> select.accept(item));
            }
        });
    }

    private void showCourse(JSONObject course) {
        String slug = course.optString("slug");
        if (!slug.matches("[a-zA-Z0-9_-]+")) {
            report("课程路径无效。");
            return;
        }
        screen(course.optString("title"), true);
        button(content, "打开在线课程", () -> embedded(course.optString("title"), "/courses/" + slug + "/"));
        if ("student".equals(user.optString("role"))) {
            button(content, "下载已解锁课件", () -> saveLesson(slug));
        }
        button(content, "返回教学中心", this::home);
    }

    private void showGallery(JSONObject gallery) {
        String slug = gallery.optString("slug");
        if (!slug.matches("[a-z0-9-]{1,80}")) return;
        screen(gallery.optString("title"), true);
        button(content, "打开在线场馆", () -> embedded(gallery.optString("title"), gallery.optString("path")));
        button(content, "下载离线场馆", () -> cacheGallery(slug));
        button(content, "打开离线场馆", () -> openOfflineGallery(slug));
        button(content, "返回教学中心", this::home);
    }

    private File galleryRoot() {
        return new File(offlineDir(), "gallery-" + UUID.nameUUIDFromBytes(offlinePrefix().getBytes(StandardCharsets.UTF_8)));
    }

    private void cacheGallery(String slug) {
        File root = galleryRoot();
        int userId = user.optInt("id");
        run("正在下载并校验场馆…", () -> {
            Files.createDirectories(root.toPath());
            File staging = Files.createTempDirectory(root.toPath(), "stage-").toFile();
            File archive = new File(staging, "bundle.zip");
            File output = new File(staging, "package");
            File target = new File(root, slug);
            File backup = new File(staging, "previous");
            try {
                api.downloadGallery(slug, archive);
                Files.createDirectory(output.toPath());
                JSONObject manifest = OfflineGallery.extract(archive, output, slug, userId);
                if (target.exists()) Files.move(target.toPath(), backup.toPath());
                try { Files.move(output.toPath(), target.toPath()); }
                catch (IOException failure) {
                    if (backup.exists()) Files.move(backup.toPath(), target.toPath());
                    throw failure;
                }
                return manifest;
            } finally { OfflineGallery.deleteFiles(staging); }
        }, manifest -> report("场馆已下载，可从离线资料打开。"));
    }

    private void openOfflineGallery(String slug) {
        File root = galleryRoot();
        File directory = new File(root, slug);
        int userId = user.optInt("id");
        run("正在校验离线场馆…", () -> {
            JSONObject manifest = OfflineGallery.verify(directory, slug, userId);
            try { api.data("my/scenes/" + slug + "/offline/access/", null); }
            catch (java.net.ConnectException | java.net.SocketTimeoutException |
                   java.net.UnknownHostException | java.net.NoRouteToHostException offline) {
                // Previously granted packages remain available until their local expiry.
            }
            return manifest;
        }, manifest -> {
            screen(manifest.optString("title"), false);
            button(content, "返回离线资料", this::offline);
            webMode = true;
            web = new WebView(this);
            web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setDomStorageEnabled(true);
            web.getSettings().setAllowFileAccess(false);
            web.getSettings().setAllowContentAccess(false);
            web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            JSONObject files = manifest.optJSONObject("files");
            String host = UUID.nameUUIDFromBytes((offlinePrefix() + slug).getBytes(StandardCharsets.UTF_8))
                    + ".offline.smartedu.invalid";
            android.webkit.CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    return true;
                }
                @Override public android.webkit.WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                    Uri url = request.getUrl();
                    String path = "https".equals(url.getScheme()) && host.equals(url.getHost()) ? url.getPath() : "";
                    return OfflineGallery.response(directory, files, path);
                }
            });
            content.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
            JSONObject expiry = new JSONObject();
            try {
                expiry.put("expires_at", manifest.getString("expires"));
                scheduleExpiry(expiry);
            } catch (org.json.JSONException error) {
                offline();
                return;
            }
            web.loadUrl("https://" + host + "/index.html");
        });
    }

    private void embedded(String title, String path) {
        run("正在加载平台内容…", () -> api.workspaceCookies(), headers -> {
            screen(title, false);
            button(content, "返回教学中心", this::home);
            webMode = true;
            web = new WebView(this);
            web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setDomStorageEnabled(true);
            web.getSettings().setAllowFileAccess(false);
            web.getSettings().setAllowContentAccess(false);
            web.getSettings().setMixedContentMode(android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            web.getSettings().setSupportMultipleWindows(false);
            CookieManager cookies = CookieManager.getInstance();
            cookies.setAcceptThirdPartyCookies(web, false);
            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    try {
                        return !api.sameOrigin(URI.create(request.getUrl().toString()));
                    } catch (IllegalArgumentException failure) {
                        return true;
                    }
                }

                @Override public void onReceivedError(WebView view, WebResourceRequest request,
                                                       android.webkit.WebResourceError error) {
                    if (request.isForMainFrame()) report("页面连接中断。返回教学中心后可重新打开。");
                }
            });
            content.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
            for (var header : headers.entrySet()) {
                if ("Set-Cookie".equalsIgnoreCase(header.getKey())) {
                    for (String cookie : header.getValue()) cookies.setCookie(api.address("/"), cookie);
                }
            }
            cookies.flush();
            web.loadUrl(api.address(path));
        });
    }

    private void saveLesson(String slug) {
        String preference = offlinePrefix() + "lesson-" + slug;
        run("正在下载课件并校验…", () -> {
            JSONObject lesson = (JSONObject) api.data("courses/" + slug + "/lesson/offline/", null);
            if (lesson.getInt("account") != user.getInt("id") || !slug.equals(lesson.getString("slug"))) {
                throw new IOException("课件授权与当前会话不匹配。");
            }
            File directory = Files.createTempDirectory(offlineDir().toPath(), "lesson-").toFile();
            try {
                JSONArray pages = lesson.getJSONArray("available");
                for (int i = 0; i < pages.length(); i++) {
                    JSONObject page = pages.getJSONObject(i);
                    for (String kind : new String[]{"image", "audio"}) {
                        JSONObject media = page.optJSONObject(kind + "_media");
                        if (media != null) api.downloadLessonMedia(slug, page.getInt("number"), kind, media,
                                lessonMedia(directory, page, kind));
                    }
                }
                Files.write(new File(directory, "lesson.json").toPath(), lesson.toString().getBytes(StandardCharsets.UTF_8));
                return directory.getName();
            } catch (Exception failure) {
                removeLessonFiles(directory);
                throw failure;
            }
        }, directory -> {
            var preferences = getPreferences(MODE_PRIVATE);
            String old = preferences.getString(preference, "");
            if (!preferences.edit().putString(preference, directory).commit()) {
                removeLessonFiles(new File(offlineDir(), directory));
                report("没有保存课件目录，请重新下载。");
                return;
            }
            if (old.matches("lesson-[0-9]+")) removeLessonFiles(new File(offlineDir(), old));
            report("已下载当前解锁的课件页。可在离线资料中打开。");
        });
    }

    private static File lessonMedia(File directory, JSONObject page, String kind) throws Exception {
        return new File(directory, page.getInt("number") + ("audio".equals(kind) ? ".wav" : ".png"));
    }

    private static void removeLessonFiles(File directory) {
        File[] files = directory.listFiles();
        if (files == null) return;
        for (File file : files) if (file.isFile()) file.delete();
        directory.delete();
    }

    private void openLesson(File directory) {
        run("正在核对课件授权和本地文件…", () -> {
            var record = new File(directory, "lesson.json");
            var json = new JSONObject(new String(Files.readAllBytes(record.toPath()), StandardCharsets.UTF_8));
            if (json.getInt("account") != user.getInt("id") ||
                    !Instant.parse(json.getString("expires_at")).isAfter(Instant.now())) {
                throw new IOException("课件离线授权无效或已过期。");
            }
            try {
                api.data("courses/" + json.getString("slug") + "/lesson/", null);
            } catch (java.net.ConnectException | java.net.SocketTimeoutException | java.net.UnknownHostException offline) {
                // A previously issued grant permits local reading until it expires.
            }
            JSONArray pages = json.getJSONArray("available");
            for (int i = 0; i < pages.length(); i++) {
                JSONObject page = pages.getJSONObject(i);
                for (String kind : new String[]{"image", "audio"}) {
                    JSONObject media = page.optJSONObject(kind + "_media");
                    if (media == null) continue;
                    File file = lessonMedia(directory, page, kind);
                    if (!file.isFile() || file.length() != media.getLong("size") ||
                            !PlatformApi.fileHash(file).equalsIgnoreCase(media.getString("sha256"))) {
                        throw new IOException("课件文件损坏，请联网重新下载。");
                    }
                }
            }
            return json;
        }, lesson -> {
            int page = getPreferences(MODE_PRIVATE).getInt(offlinePrefix() + "position-" + lesson.optString("slug"),
                    lesson.optInt("position"));
            showLesson(directory, lesson, Math.max(0, Math.min(page, lesson.optJSONArray("available").length() - 1)));
        });
    }

    private void showLesson(File directory, JSONObject lesson, int index) {
        if (!Instant.parse(lesson.optString("expires_at")).isAfter(Instant.now())) {
            offline();
            report("该课件离线授权已到期。");
            return;
        }
        JSONArray pages = lesson.optJSONArray("available");
        JSONObject page = pages.optJSONObject(index);
        if (page == null) return;
        screen(page.optString("title", lesson.optString("title")), true);
        report("离线课件 · 第 " + (index + 1) + " / " + pages.length() + " 页");
        var preferences = getPreferences(MODE_PRIVATE);
        preferences.edit().putInt(offlinePrefix() + "position-" + lesson.optString("slug"), index).apply();
        button(content, "返回离线资料", this::offline);
        if (index > 0) button(content, "上一页", () -> showLesson(directory, lesson, index - 1));
        if (index + 1 < pages.length()) button(content, "下一页", () -> showLesson(directory, lesson, index + 1));
        if (page.has("image_media")) {
            ImageView slide = new ImageView(this);
            slide.setImageURI(Uri.fromFile(new File(directory, page.optInt("number") + ".png")));
            slide.setAdjustViewBounds(true);
            slide.setContentDescription("原课件图像");
            content.addView(slide);
        }
        TextView caption = new TextView(this);
        caption.setTextSize(18);
        caption.setTextColor(INK);
        caption.setText(page.optString("narration", page.optString("text")));
        caption.setVisibility(lesson.optBoolean("show_subtitles", true) ? View.VISIBLE : View.GONE);
        content.addView(caption);
        int total = page.optInt("seconds");
        String prefix = offlinePrefix() + "lesson-time-" + directory.getName() + "-" + page.optInt("number");
        SeekBar timeline = new SeekBar(this);
        timeline.setContentDescription("课件时间轴");
        timeline.setMax(total);
        timeline.setProgress(preferences.getInt(prefix, 0));
        TextView time = new TextView(this);
        time.setText(timeline.getProgress() + " / " + total + " 秒");
        content.addView(timeline);
        content.addView(time);
        timeline.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar bar, int progress, boolean fromUser) {
                time.setText(progress + " / " + total + " 秒");
                preferences.edit().putInt(prefix, progress).apply();
                if (fromUser && lessonAudio != null) lessonAudio.seekTo(progress * 1000);
            }
            @Override public void onStartTrackingTouch(SeekBar bar) {}
            @Override public void onStopTrackingTouch(SeekBar bar) {}
        });
        if (page.has("audio_media")) {
            button(content, "播放或暂停本地讲解", () -> playLessonAudio(
                    new File(directory, page.optInt("number") + ".wav"), timeline));
        }
        JSONObject question = page.optJSONObject("checkpoint");
        if (question != null && question.has("stem")) {
            showOfflineQuestion(lesson, page, question, timeline);
        }
        if (lesson.has("offline_grant")) {
            button(content, "保存本页进度", () -> queueLessonEvent(lesson, page, timeline.getProgress(), null));
            button(content, "同步离线记录", () -> syncLessonEvents(true));
        }
        scheduleExpiry(lesson);
    }

    private void showOfflineQuestion(JSONObject lesson, JSONObject page, JSONObject question, SeekBar timeline) {
        TextView prompt = new TextView(this);
        prompt.setText(question.optString("stem"));
        content.addView(prompt);
        if (!lesson.has("offline_grant")) {
            report("请联网重新下载课件后使用离线答题。");
            return;
        }
        JSONArray options = question.optJSONArray("options");
        String questionType = question.optString("question_type");
        boolean multiple = "multiple_choice".equals(questionType);
        var choices = new java.util.ArrayList<android.widget.CheckBox>();
        boolean binary = "true_false".equals(questionType) && (options == null || options.length() == 0);
        EditText answer = !binary && (options == null || options.length() == 0)
                ? field("填写答案", "", InputType.TYPE_CLASS_TEXT) : null;
        if (answer != null) answer.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(3000)});
        int optionCount = binary ? 2 : options == null ? 0 : options.length();
        for (int index = 0; index < optionCount; index++) {
            JSONObject option = binary ? null : options.optJSONObject(index);
            if (!binary && option == null) continue;
            android.widget.CheckBox box = new android.widget.CheckBox(this);
            box.setText(binary ? (index == 0 ? "正确" : "错误") : option.optString("text"));
            box.setTag(binary ? (index == 0 ? "TRUE" : "FALSE") : option.optString("key"));
            box.setOnCheckedChangeListener((selected, checked) -> {
                if (checked && !multiple) for (android.widget.CheckBox alternative : choices) {
                    if (alternative != selected) alternative.setChecked(false);
                }
            });
            choices.add(box);
            content.addView(box);
        }
        button(content, "保存答案，联网后判分", () -> {
            if (timeline.getProgress() < timeline.getMax()) {
                report("请先阅读或播放到本页答题点。");
                return;
            }
            JSONArray answers = new JSONArray();
            for (android.widget.CheckBox choice : choices) if (choice.isChecked()) answers.put(choice.getTag());
            if (answer != null && !answer.getText().toString().trim().isEmpty()) answers.put(answer.getText().toString().trim());
            if (answers.length() == 0) {
                report("请选择或填写答案。");
                return;
            }
            queueLessonEvent(lesson, page, timeline.getProgress(), answers);
        });
    }

    private void queueLessonEvent(JSONObject lesson, JSONObject page, int offset, JSONArray answers) {
        try {
            String eventId = UUID.randomUUID().toString();
            String slug = lesson.getString("slug");
            JSONObject record = new JSONObject().put("event_id", eventId).put("slug", slug)
                    .put("grant", lesson.getString("offline_grant")).put("number", page.getInt("number"))
                    .put("offset", offset);
            if (answers != null) record.put("answers", answers);
            if (getPreferences(MODE_PRIVATE).edit().putString(offlinePrefix() + "lesson-event-" + eventId,
                    record.toString()).commit()) {
                report("已保存到本机，联网后可同步。");
                syncRetries = 0;
                scheduleLessonSync(1800);
            } else report("本地记录保存失败，请重试。");
        } catch (org.json.JSONException error) {
            report("无法读取课件授权，请重新下载。");
        }
    }

    private void syncLessonEvents(boolean manual) {
        if (user == null || !"student".equals(user.optString("role"))) return;
        if (!manual && (!observingNetwork || connectivity.getActiveNetwork() == null)) return;
        if (busy) {
            if (!manual) scheduleLessonSync(1600);
            return;
        }
        final PlatformApi current = api;
        var preferences = getPreferences(MODE_PRIVATE);
        String prefix = offlinePrefix() + "lesson-event-";
        if (preferences.getAll().keySet().stream().noneMatch(key -> key.startsWith(prefix))) {
            if (manual) report("暂无待同步的离线学习记录。");
            return;
        }
        busy = true;
        if (manual) report("正在同步离线学习记录…");
        worker.submit(() -> {
            try {
                String feedback = syncLessonEventsOnWorker(current, preferences, prefix);
                runOnUiThread(() -> {
                    if (isDestroyed() || isFinishing() || api != current) return;
                    busy = false;
                    syncRetries = 0;
                    report(feedback);
                });
            } catch (Exception failure) {
                runOnUiThread(() -> {
                    if (isDestroyed() || isFinishing() || api != current) return;
                    busy = false;
                    int code = failure instanceof PlatformApi.ServerFailure
                            ? ((PlatformApi.ServerFailure) failure).status : 0;
                    if (code == 401) {
                        report("离线记录仍在本机，重新登录后可继续同步。");
                    } else {
                        if (manual) report("暂时无法同步，离线记录仍在本机。");
                        if (code == 0 || code >= 500 || code == 429) {
                            if (syncRetries < 3) scheduleLessonSync(3000L << syncRetries++);
                        }
                    }
                });
            }
        });
    }

    private String syncLessonEventsOnWorker(PlatformApi connection, android.content.SharedPreferences preferences,
                                            String prefix) throws Exception {
        int synced = 0;
        String feedback = "";
        int rejected = 0;
        for (Map.Entry<String, ?> entry : preferences.getAll().entrySet()) {
            if (!entry.getKey().startsWith(prefix) || !(entry.getValue() instanceof String)) continue;
            try {
                JSONObject record = new JSONObject((String) entry.getValue());
                String slug = record.getString("slug");
                if (!slug.matches("[a-zA-Z0-9_-]+")) throw new org.json.JSONException("课程地址无效。");
                JSONObject result = (JSONObject) connection.data("courses/" + slug + "/lesson/offline/sync/", record);
                if (result.has("message")) feedback = result.getString("message");
                if (preferences.edit().remove(entry.getKey()).commit()) synced++;
            } catch (PlatformApi.ServerFailure error) {
                if (error.status != 409 && error.status != 403 && error.status != 400) throw error;
                rejected++;
                feedback = error.getMessage();
            } catch (org.json.JSONException damaged) {
                rejected++;
                feedback = "发现格式无效的本地记录。";
            }
        }
        return "已同步 " + synced + " 条。"
                + (rejected > 0 ? "有 " + rejected + " 条待处理，记录保留在本机。" : "") + feedback;
    }

    private android.media.MediaPlayer lessonAudio;
    private Runnable lessonTicker;

    private void playLessonAudio(File wav, SeekBar timeline) {
        try {
            if (lessonAudio == null) {
                lessonAudio = android.media.MediaPlayer.create(this, Uri.fromFile(wav));
                if (lessonAudio == null) throw new IOException("设备无法读取这段讲解。");
                lessonAudio.seekTo(timeline.getProgress() * 1000);
                lessonAudio.setOnCompletionListener(player -> timeline.setProgress(timeline.getMax()));
                lessonTicker = new Runnable() {
                    @Override public void run() {
                        if (lessonAudio == null) return;
                        if (lessonAudio.isPlaying()) timeline.setProgress(lessonAudio.getCurrentPosition() / 1000);
                        expiryHandler.postDelayed(this, 500);
                    }
                };
                expiryHandler.post(lessonTicker);
                lessonAudio.start();
            } else if (lessonAudio.isPlaying()) lessonAudio.pause();
            else lessonAudio.start();
        } catch (IOException | IllegalStateException error) {
            report("本地讲解暂时无法播放。");
        }
    }

    private String offlinePrefix() {
        return api.address("/") + "|" + user.optInt("id") + "|";
    }

    private File offlineDir() {
        File directory = new File(getFilesDir(), "authorized-content");
        if (!directory.exists()) directory.mkdir();
        return directory;
    }

    private void confirmDownload(JSONObject item) {
        if (!item.optBoolean("is_offline_allowed")) {
            report("此资源仅允许在线查看。");
            return;
        }
        int id = item.optInt("id");
        String original = item.optString("original_filename").toLowerCase(Locale.ROOT);
        String extension = original.lastIndexOf('.') < 0 ? "" : original.substring(original.lastIndexOf('.'));
        if (!extension.matches("\\.(pdf|png|jpg|jpeg|webp|wav|mp3|mp4|webm|ogg|m4a)")) {
            report("暂未支持该格式的机内离线阅读。");
            return;
        }
        String key = offlinePrefix() + id;
        String filename = java.util.UUID.nameUUIDFromBytes(key.getBytes(java.nio.charset.StandardCharsets.UTF_8)).toString()
                + extension;
        File destination = new File(offlineDir(), filename);
        run("正在下载并校验资源…", () -> api.download(item, destination), record -> {
            getPreferences(MODE_PRIVATE).edit().putString(key, record.toString()).apply();
            report("下载及校验成功。");
        });
    }

    private void offline() {
        screen("离线资料", true);
        button(content, "返回教学中心", this::home);
        String prefix = offlinePrefix();
        if ("student".equals(user.optString("role")))
            button(content, "同步离线学习记录", () -> syncLessonEvents(true));
        int count = 0;
        File[] galleries = galleryRoot().listFiles();
        if (galleries != null) for (File directory : galleries) {
            String slug = directory.getName();
            File file = new File(directory, "manifest.json");
            if (!slug.matches("[a-z0-9-]{1,80}") || !file.isFile() || file.length() > 256 * 1024) continue;
            try {
                JSONObject manifest = new JSONObject(new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8));
                if (!Instant.parse(manifest.getString("expires")).isAfter(Instant.now())) continue;
                button(content, "离线场馆 · " + manifest.getString("title"), () -> openOfflineGallery(slug));
                count++;
            } catch (Exception damaged) { report("部分场馆下载已损坏，请重新下载。"); }
        }
        for (Map.Entry<String, ?> entry : getPreferences(MODE_PRIVATE).getAll().entrySet()) {
            if (!entry.getKey().startsWith(prefix) || !(entry.getValue() instanceof String)) continue;
            if (entry.getKey().startsWith(prefix + "lesson-event-")) continue;
            if (entry.getKey().startsWith(prefix + "lesson-time-")) continue;
            if (entry.getKey().startsWith(prefix + "lesson-")) {
                String slug = entry.getKey().substring((prefix + "lesson-").length());
                String path = entry.getValue().toString();
                if (!path.matches("lesson-[0-9]+")) continue;
                File directory = new File(offlineDir(), path);
                button(content, "离线课件 · " + slug, () -> openLesson(directory));
                count++;
                continue;
            }
            try {
                JSONObject item = new JSONObject(entry.getValue().toString());
                button(content, item.optString("title"), () -> openOffline(item));
                count++;
            } catch (Exception damaged) {
                report("部分下载记录已损坏，请重新下载。");
            }
        }
        if (count == 0) report("当前账号暂无已下载的教学资料。");
    }

    private void openOffline(JSONObject item) {
        File file = new File(offlineDir(), item.optString("local_name"));
        run("正在核对离线授权及文件…", () -> {
            if (!Instant.parse(item.getString("expires_at")).isAfter(Instant.now())) {
                throw new IOException("离线授权已过期，请联网重新下载。");
            }
            if (!file.isFile() || !PlatformApi.fileHash(file).equalsIgnoreCase(item.getString("checksum_sha256"))) {
                throw new IOException("本地文件校验未通过，请重新下载。");
            }
            try {
                JSONObject current = (JSONObject) api.data("resources/" + item.getInt("id") + "/", null);
                if (!current.optBoolean("is_offline_allowed") ||
                        !current.optString("checksum_sha256").equalsIgnoreCase(item.getString("checksum_sha256"))) {
                    throw new IOException("资源已更新或撤销离线授权，请重新下载。");
                }
            } catch (java.net.ConnectException | java.net.SocketTimeoutException | java.net.UnknownHostException offline) {
                // The existing time-limited grant covers a disconnected session.
            }
            return file;
        }, verified -> showFile(verified, item));
    }

    private void showFile(File file, JSONObject item) {
        offlineDocument = item;
        String kind = item.optString("content_type");
        String title = item.optString("title");
        if (kind.equals("application/pdf") || file.getName().endsWith(".pdf")) {
            showPdf(file, title, 0);
        } else {
            screen(title, false);
            button(content, "返回离线资料", this::offline);
            if (kind.startsWith("image/")) {
                ImageView view = new ImageView(this);
                view.setImageURI(Uri.fromFile(file));
                view.setScaleType(ImageView.ScaleType.FIT_CENTER);
                content.addView(view, new LinearLayout.LayoutParams(-1, 0, 1));
            } else {
                video = new VideoView(this);
                MediaController controls = new MediaController(this);
                video.setMediaController(controls);
                video.setVideoURI(Uri.fromFile(file));
                video.setOnErrorListener((player, what, extra) -> {
                    report("当前设备无法播放此媒体格式。");
                    return true;
                });
                content.addView(video, new LinearLayout.LayoutParams(-1, 0, 1));
                video.start();
            }
        }
        scheduleExpiry(item);
    }

    private void scheduleExpiry(JSONObject item) {
        long millis = Math.max(0, java.time.Duration.between(Instant.now(), Instant.parse(item.optString("expires_at"))).toMillis());
        expiryHandler.postDelayed(() -> {
            offline();
            report("离线授权已到期。");
        }, millis);
    }

    private void showPdf(File file, String title, int index) {
        screen(title, false);
        try (ParcelFileDescriptor descriptor = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
             PdfRenderer renderer = new PdfRenderer(descriptor); PdfRenderer.Page page = renderer.openPage(index)) {
            report("第 " + (index + 1) + " / " + renderer.getPageCount() + " 页");
            LinearLayout navigation = new LinearLayout(this);
            navigation.setOrientation(LinearLayout.HORIZONTAL);
            button(navigation, "返回", this::offline);
            if (index > 0) button(navigation, "上一页", () -> navigatePdf(file, title, index - 1));
            if (index + 1 < renderer.getPageCount()) button(navigation, "下一页", () -> navigatePdf(file, title, index + 1));
            content.addView(navigation);
            int width = 1000;
            int height = Math.min(1600, Math.max(1, width * page.getHeight() / page.getWidth()));
            Bitmap bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888);
            bitmap.eraseColor(Color.WHITE);
            page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
            ImageView view = new ImageView(this);
            view.setImageBitmap(bitmap);
            view.setScaleType(ImageView.ScaleType.FIT_CENTER);
            content.addView(view, new LinearLayout.LayoutParams(-1, 0, 1));
        } catch (IOException | RuntimeException failure) {
            button(content, "返回", this::offline);
            report("当前设备无法读取此 PDF。");
        }
    }

    private JSONObject offlineDocument;

    private void navigatePdf(File file, String title, int index) {
        showPdf(file, title, index);
        scheduleExpiry(offlineDocument);
    }

    private void settings() {
        screen("设置", true);
        report(api.address("/"));
        button(content, "返回教学中心", this::home);
        button(content, "退出账号", () -> new AlertDialog.Builder(this).setTitle("退出账号")
                .setMessage("退出后须联网登录才能再次打开授权下载。")
                .setPositiveButton("退出", (dialog, selected) ->
                        run("正在退出…", () -> {
                            try { api.logout(); } catch (Exception unavailable) { }
                            return true;
                        }, result -> finishLogout()))
                .setNegativeButton("取消", null).show());
    }

    private void finishLogout() {
        syncHandler.removeCallbacks(autoSync);
        CookieManager.getInstance().removeAllCookies(null);
        CookieManager.getInstance().flush();
        api = null;
        user = null;
        loginScreen();
    }

    private void disposeMedia() {
        expiryHandler.removeCallbacksAndMessages(null);
        if (lessonAudio != null) {
            lessonAudio.release();
            lessonAudio = null;
        }
        if (lessonTicker != null) expiryHandler.removeCallbacks(lessonTicker);
        lessonTicker = null;
        if (web != null) {
            web.stopLoading();
            if (web.getParent() instanceof ViewGroup) ((ViewGroup) web.getParent()).removeView(web);
            web.destroy();
            web = null;
        }
        if (video != null) {
            video.stopPlayback();
            video = null;
        }
        webMode = false;
    }

    @Override public void onBackPressed() {
        if (busy) return;
        if (webMode && web != null && web.canGoBack()) {
            web.goBack();
        } else if (user != null) {
            home();
        } else {
            super.onBackPressed();
        }
    }

    @Override protected void onDestroy() {
        disposeMedia();
        worker.shutdownNow();
        super.onDestroy();
    }
}

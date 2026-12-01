package ai.sortai.prototype;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.TextView;

/**
 * Thin native wrapper around the LAN-served SortAI web prototype.
 *
 * The app itself is the server-rendered web client; this Activity only brings
 * a WebView, a file picker for scan photos, back navigation and a way to
 * change which machine on the Wi-Fi is running the server.
 */
public class MainActivity extends Activity {

    private static final String PREFS = "sortai";
    private static final String KEY_SERVER = "server_url";
    private static final String DEFAULT_SERVER = "http://10.21.135.127:8014/";
    private static final int FILE_CHOOSER = 4201;

    private WebView webView;
    private FrameLayout root;
    private TextView loading;
    private ValueCallback<Uri[]> fileCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#F7F6F2"));

        loading = new TextView(this);
        loading.setText(R.string.starting);
        loading.setTextSize(17);
        loading.setTextColor(Color.parseColor("#0F5132"));
        loading.setGravity(Gravity.CENTER);
        root.addView(
                loading,
                new FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT));

        setContentView(root);
        padForSystemBars();
        addServerButton();

        // Draw the native frame first; WebView construction is the slow part
        // on a cold start, so it runs after the first layout pass.
        root.post(this::startWebView);
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void startWebView() {
        if (isFinishing() || isDestroyed()) {
            return;
        }
        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#F7F6F2"));
        root.addView(
                webView,
                0,
                new FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT));

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.setWebViewClient(
                new WebViewClient() {
                    @Override
                    public boolean shouldOverrideUrlLoading(
                            WebView view, WebResourceRequest request) {
                        Uri uri = request.getUrl();
                        String scheme = uri.getScheme();
                        if ("http".equals(scheme) || "https".equals(scheme)) {
                            return false;
                        }
                        try {
                            startActivity(new Intent(Intent.ACTION_VIEW, uri));
                        } catch (Exception ignored) {
                            // No handler installed for this scheme; stay in the app.
                        }
                        return true;
                    }

                    @Override
                    public void onPageFinished(WebView view, String url) {
                        hideLoading();
                    }

                    @Override
                    public void onReceivedError(
                            WebView view, WebResourceRequest request, WebResourceError error) {
                        if (request.isForMainFrame()) {
                            hideLoading();
                            showServerDialog(getString(R.string.server_body_error));
                        }
                    }
                });

        webView.setWebChromeClient(
                new WebChromeClient() {
                    @Override
                    public boolean onShowFileChooser(
                            WebView view,
                            ValueCallback<Uri[]> callback,
                            FileChooserParams params) {
                        if (fileCallback != null) {
                            fileCallback.onReceiveValue(null);
                        }
                        fileCallback = callback;

                        Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                        intent.addCategory(Intent.CATEGORY_OPENABLE);
                        intent.setType("image/*");
                        if (params != null
                                && params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE) {
                            intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                        }
                        try {
                            startActivityForResult(
                                    Intent.createChooser(intent, getString(R.string.choose_photo)),
                                    FILE_CHOOSER);
                            return true;
                        } catch (Exception error) {
                            fileCallback = null;
                            return false;
                        }
                    }
                });

        loadServer(prefs().getString(KEY_SERVER, DEFAULT_SERVER));
    }

    private void hideLoading() {
        if (loading != null) {
            loading.setVisibility(TextView.GONE);
        }
    }

    /** Android 15+ draws edge to edge; keep the web header below the bars. */
    private void padForSystemBars() {
        root.setOnApplyWindowInsetsListener(
                (view, insets) -> {
                    int left;
                    int top;
                    int right;
                    int bottom;
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        android.graphics.Insets bars =
                                insets.getInsets(
                                        WindowInsets.Type.systemBars()
                                                | WindowInsets.Type.displayCutout());
                        left = bars.left;
                        top = bars.top;
                        right = bars.right;
                        bottom = bars.bottom;
                    } else {
                        left = insets.getSystemWindowInsetLeft();
                        top = insets.getSystemWindowInsetTop();
                        right = insets.getSystemWindowInsetRight();
                        bottom = insets.getSystemWindowInsetBottom();
                    }
                    view.setPadding(left, top, right, bottom);
                    return insets;
                });
        root.requestApplyInsets();
    }

    private SharedPreferences prefs() {
        return getSharedPreferences(PREFS, MODE_PRIVATE);
    }

    private void loadServer(String url) {
        prefs().edit().putString(KEY_SERVER, url).apply();
        if (webView != null) {
            webView.loadUrl(url);
        }
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    /** Small, quiet control for pointing the wrapper at another machine. */
    private void addServerButton() {
        TextView button = new TextView(this);
        button.setText("\u2699");
        button.setTextSize(20);
        button.setGravity(Gravity.CENTER);
        button.setTextColor(Color.parseColor("#0F5132"));
        button.setContentDescription(getString(R.string.server_settings));

        GradientDrawable background = new GradientDrawable();
        background.setShape(GradientDrawable.OVAL);
        background.setColor(Color.parseColor("#E7F2EC"));
        background.setStroke(dp(1), Color.parseColor("#B9D8C8"));
        button.setBackground(background);
        button.setAlpha(0.85f);

        FrameLayout.LayoutParams params =
                new FrameLayout.LayoutParams(dp(44), dp(44), Gravity.BOTTOM | Gravity.END);
        params.setMargins(0, 0, dp(12), dp(12));
        button.setOnClickListener(view -> showServerDialog(null));
        root.addView(button, params);
    }

    private void showServerDialog(String message) {
        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setInputType(
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setText(prefs().getString(KEY_SERVER, DEFAULT_SERVER));
        input.setSelection(input.getText().length());

        FrameLayout padding = new FrameLayout(this);
        padding.setPadding(dp(20), dp(8), dp(20), 0);
        padding.addView(
                input,
                new FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.WRAP_CONTENT));

        String body = getString(R.string.server_body);
        AlertDialog.Builder builder =
                new AlertDialog.Builder(this)
                        .setTitle(R.string.server_title)
                        .setMessage(message == null ? body : message + "\n\n" + body)
                        .setView(padding)
                        .setPositiveButton(
                                R.string.connect,
                                (dialog, which) ->
                                        loadServer(normalizeServer(input.getText().toString())))
                        .setNegativeButton(
                                message == null ? R.string.cancel : R.string.exit,
                                (dialog, which) -> {
                                    if (message != null) {
                                        finish();
                                    }
                                });
        builder.show();
    }

    /** Accept "192.168.1.5", "192.168.1.5:8014" or a full URL. */
    private String normalizeServer(String raw) {
        String text = raw == null ? "" : raw.trim();
        if (text.isEmpty()) {
            return DEFAULT_SERVER;
        }
        if (!text.matches("^[a-zA-Z][a-zA-Z0-9+.-]*://.*")) {
            text = "http://" + text;
        }
        Uri uri = Uri.parse(text);
        String host = uri.getHost();
        if (host == null || host.isEmpty()) {
            return DEFAULT_SERVER;
        }
        String scheme = uri.getScheme() == null ? "http" : uri.getScheme();
        int port = uri.getPort() == -1 ? 8014 : uri.getPort();
        String path = uri.getEncodedPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String query = uri.getEncodedQuery();
        Uri.Builder builder =
                new Uri.Builder()
                        .scheme(scheme)
                        .encodedAuthority(host + ":" + port)
                        .encodedPath(path);
        if (query != null && !query.isEmpty()) {
            builder.encodedQuery(query);
        }
        return builder.build().toString();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == FILE_CHOOSER) {
            if (fileCallback == null) {
                super.onActivityResult(requestCode, resultCode, data);
                return;
            }
            Uri[] result = null;
            if (resultCode == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    int count = data.getClipData().getItemCount();
                    result = new Uri[count];
                    for (int i = 0; i < count; i++) {
                        result[i] = data.getClipData().getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    result = new Uri[] {data.getData()};
                }
            }
            fileCallback.onReceiveValue(result);
            fileCallback = null;
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            root.removeView(webView);
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}

package uk.chrisj.cs2guide;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The site's own page in a window. What it asks for is answered from the device where that is kept. */
public final class Shell extends Activity {
    private static final long YOUNG = 10_000; // ms
    private static final Pattern RANGE = Pattern.compile("bytes=(\\d+)-(\\d*)");
    private static final int LIGHT_BARS = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;

    private App app;
    private FrameLayout frame;
    private WebView web;
    private View lost;
    private TextView said;
    private boolean behind; // whether the back gesture is the page's
    private final OnBackInvokedCallback back = () -> web.goBack();
    private long made;
    private boolean opened; // whether the page has been opened since this window was made
    private boolean visible;
    private boolean gone; // whether the page went while it was not

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        app = (App) getApplication();
        made = SystemClock.elapsedRealtime();
        frame = new FrameLayout(this);
        // Between the bars and clear of the camera, as Chrome shows an installed site.
        frame.setOnApplyWindowInsetsListener((view, insets) -> {
            var bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsets.CONSUMED;
        });
        web = new WebView(this);
        frame.addView(web);
        lost = lost();
        frame.addView(lost);
        setContentView(frame);
        getWindow().setNavigationBarContrastEnforced(false);
        color(app.color() != 0 ? app.color() : getColor(R.color.page));

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowContentAccess(false);
        settings.setMediaPlaybackRequiresUserGesture(false); // the clips are silent and play by themselves, as in Chrome
        settings.setBuiltInZoomControls(true); // a pinch zooms the page where the page does nothing with it
        settings.setDisplayZoomControls(false);
        settings.setTextZoom(100); // as Chrome, which leaves the size of a page's text to the page
        WebView.setWebContentsDebuggingEnabled(Built.DEBUG);
        web.addJavascriptInterface(new Page(), "cs2App");
        web.setWebChromeClient(new Chrome());
        web.setWebViewClient(new Client());
        if (saved == null || web.restoreState(saved) == null) web.loadUrl(Built.ORIGIN + "/");
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    /** The app can stay open for days: if the site has another build than this page, that is shown. */
    @Override
    protected void onStart() {
        super.onStart();
        visible = true;
        app.shown(true);
        app.notifications().cancel(App.TOLD);
        if (gone) {
            recreate();
            return;
        }
        web.onResume();
        if (!opened) {
            opened = true;
            return;
        }
        new Thread(() -> {
            if (app.newer()) runOnUiThread(() -> {
                if (!isDestroyed()) web.reload();
            });
        }, "newer").start();
    }

    @Override
    protected void onStop() {
        visible = false;
        app.shown(false);
        web.onPause();
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    /** Behind the bars, whose own signs are then dark or light. */
    private void color(int color) {
        frame.setBackgroundColor(color);
        web.setBackgroundColor(color);
        boolean light = Color.luminance(color) > 0.5;
        said.setTextColor(light ? Color.BLACK : Color.WHITE);
        getWindow().getInsetsController().setSystemBarsAppearance(light ? LIGHT_BARS : 0, LIGHT_BARS);
    }

    // --- what the page asks for ------------------------------------------------

    /** From the device, or null for the site to answer. */
    private WebResourceResponse answer(WebResourceRequest request) {
        Uri url = request.getUrl();
        boolean ours = ours(url);
        if (!request.getMethod().equals("GET") || !ours && !url.toString().startsWith(Built.MEDIA)) return null;
        String path = ours ? url.getEncodedPath() : url.toString();
        try {
            if (request.isForMainFrame() && "/".equals(path)) app.ready();
            Kept.Item item = app.kept().at(path);
            return item == null ? null : file(item, request);
        } catch (IOException gone) {
            return null;
        }
    }

    /** All of it, or the part that is asked for, as a clip does. */
    private WebResourceResponse file(Kept.Item item, WebResourceRequest request) throws IOException {
        String charset = item.type().startsWith("text/") ? "utf-8" : null;
        Map<String, String> headers = new HashMap<>();
        headers.put("Cache-Control", "no-store"); // it is on the device already
        headers.put("Accept-Ranges", "bytes");
        String asked = request.getRequestHeaders().getOrDefault("Range", request.getRequestHeaders().get("range"));
        Matcher range = RANGE.matcher(asked == null ? "" : asked);
        if (!range.matches() || Long.parseLong(range.group(1)) >= item.bytes()) {
            return new WebResourceResponse(item.type(), charset, 200, "OK", headers, app.kept().open(item));
        }
        long from = Long.parseLong(range.group(1));
        long last = item.bytes() - 1;
        long to = range.group(2).isEmpty() ? last : Math.min(Long.parseLong(range.group(2)), last);
        headers.put("Content-Range", "bytes " + from + "-" + to + "/" + item.bytes());
        return new WebResourceResponse(item.type(), charset, 206, "Partial Content", headers, app.kept().open(item, from, to));
    }

    private static boolean ours(Uri url) {
        return Built.ORIGIN.equals(url.getScheme() + "://" + url.getEncodedAuthority());
    }

    private final class Client extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            return answer(request);
        }

        /** Nothing but the guide opens in here, where it would be given `cs2App`. /live is another site. */
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if (ours(request.getUrl()) && "/".equals(request.getUrl().getEncodedPath())) return false;
            leave(request.getUrl());
            return true;
        }

        @Override
        public void doUpdateVisitedHistory(WebView view, String url, boolean reloaded) {
            behind(view.canGoBack());
        }

        /** The page's own process ended, which Android may do for its memory while the app is not on the
         * screen. It is only opened again when somebody looks, and not over and over if it fails each time:
         * false ends the app. */
        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            if (detail.didCrash() && SystemClock.elapsedRealtime() - made < YOUNG) return false;
            gone = true;
            if (visible) recreate();
            return true;
        }
    }

    /** Opens it in the browser. */
    private void leave(Uri url) {
        if (!"https".equals(url.getScheme())) return;
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, url).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (ActivityNotFoundException none) {
            // There is no browser, and nothing to do about it.
        }
    }

    private void behind(boolean page) {
        if (behind == page) return;
        behind = page;
        if (page) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, back);
        } else {
            getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback(back);
        }
    }

    private final class Chrome extends WebChromeClient {
        @Override
        public void onProgressChanged(WebView view, int percent) {
            if (percent == 100) look();
        }
    }

    // --- what the page says ----------------------------------------------------

    /** What offline.js calls, which it does from another thread. The site is newer than the app, so what is here
     * stays, and does what it did. */
    private final class Page {
        /** Saves these maps, named with commas between them, and keeps them as the site has them. */
        @JavascriptInterface
        public void want(String maps) {
            app.want(Set.of(maps.split(",")));
            runOnUiThread(() -> {
                if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, 0);
                }
            });
        }

        @JavascriptInterface
        public void drop(String maps) {
            app.drop(Set.of(maps.split(",")));
        }

        @JavascriptInterface
        public void quit() {
            app.quit();
        }

        /** See App.state. */
        @JavascriptInterface
        public String state() {
            return app.state();
        }

        /** The page has drawn its map, and has nothing to do. */
        @JavascriptInterface
        public void sync() {
            app.sync();
        }

        /** The colour of the page, as `#rrggbb`. */
        @JavascriptInterface
        public void color(String color) {
            int parsed;
            try {
                parsed = Color.parseColor(color);
            } catch (IllegalArgumentException odd) {
                return;
            }
            app.color(parsed);
            runOnUiThread(() -> Shell.this.color(parsed));
        }

        @JavascriptInterface
        public int version() {
            return Built.VERSION;
        }

        /** Fetches that version and installs it, now. The page hears `cs2update` if that ended with this one still
         * here: true is that Android asks about it, and false that it did not work. */
        @JavascriptInterface
        public void update(int version) {
            app.install(version, question -> runOnUiThread(() -> {
                if (!isDestroyed() && app.shown()) startActivity(question);
            }), came -> runOnUiThread(() -> {
                if (!isDestroyed()) web.evaluateJavascript("dispatchEvent(new CustomEvent('cs2update', { detail: " + came + " }))", null);
            }));
        }
    }

    // --- no page ---------------------------------------------------------------

    /** Puts `lost` over the browser's own word that there is no page. */
    private void look() {
        web.evaluateJavascript("location.protocol", said -> {
            boolean failed = said.contains("chrome-error:");
            lost.setVisibility(failed ? View.VISIBLE : View.GONE);
            web.setVisibility(failed ? View.INVISIBLE : View.VISIBLE);
        });
    }

    /** What there is to see when the page cannot be had, from the device or the site. */
    private View lost() {
        said = new TextView(this);
        said.setText("The guide is not saved on this device yet, and the site could not be reached.");
        said.setGravity(Gravity.CENTER);
        said.setTextSize(17);
        int side = (int) (32 * getResources().getDisplayMetrics().density);
        said.setPadding(side, 0, side, side / 2);
        Button again = new Button(this);
        again.setText("Try again");
        again.setBackgroundTintList(ColorStateList.valueOf(0xffe8c9a0));
        again.setTextColor(0xff2b1c1a);
        again.setOnClickListener(view -> web.loadUrl(Built.ORIGIN + "/"));
        LinearLayout both = new LinearLayout(this);
        both.setOrientation(LinearLayout.VERTICAL);
        both.setGravity(Gravity.CENTER);
        both.addView(said, new LinearLayout.LayoutParams(-1, -2));
        both.addView(again, new LinearLayout.LayoutParams(-2, -2));
        both.setVisibility(View.GONE);
        return both;
    }
}

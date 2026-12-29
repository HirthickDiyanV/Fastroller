/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;

import org.json.JSONArray;
import org.json.JSONObject;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.ProgressDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.preference.PreferenceManager;
import android.provider.Settings;
import android.widget.Toast;

/**
 * Zero-dependency in-app GitHub Releases auto-updater (works over Wi-Fi / mobile data — NO ADB needed).
 * Verifies SHA-256 digest when provided by GitHub and launches Android's native package installer.
 */
@SuppressWarnings("deprecation")
public class AppUpdater {

    public static final String PREF_AUTO_UPDATE = "auto_update_enabled";
    private static final String API_URL = "https://api.github.com/repos/HirthickDiyanV/Fastroller/releases/latest";
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static boolean checkedThisLaunch = false;

    public static String getCurrentVersionName(Context ctx) {
        try {
            PackageInfo pi = ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0);
            if (pi != null && pi.versionName != null) return pi.versionName;
        } catch (Exception ignored) { }
        return "0.0.0";
    }

    public static int[] parseVersion(String raw) {
        List<Integer> nums = new ArrayList<Integer>();
        if (raw != null) {
            int cur = -1;
            for (int i = 0; i < raw.length(); i++) {
                char c = raw.charAt(i);
                if (c >= '0' && c <= '9') {
                    cur = (cur < 0 ? 0 : cur * 10) + (c - '0');
                } else if (cur >= 0) {
                    nums.add(cur);
                    cur = -1;
                    if (nums.size() >= 4) break;
                }
            }
            if (cur >= 0 && nums.size() < 4) nums.add(cur);
        }
        if (nums.isEmpty()) return new int[] { 0 };
        int[] out = new int[nums.size()];
        for (int i = 0; i < nums.size(); i++) out[i] = nums.get(i);
        return out;
    }

    public static boolean isNewer(String remoteTag, String localVer) {
        int[] r = parseVersion(remoteTag);
        int[] l = parseVersion(localVer);
        int n = Math.max(r.length, l.length);
        for (int i = 0; i < n; i++) {
            int rv = i < r.length ? r[i] : 0;
            int lv = i < l.length ? l[i] : 0;
            if (rv != lv) return rv > lv;
        }
        return false;
    }

    public static void check(final Activity activity, final boolean manual) {
        if (activity == null || activity.isFinishing()) return;
        if (!manual) {
            SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(activity);
            if (!prefs.getBoolean(PREF_AUTO_UPDATE, true)) return;
            if (checkedThisLaunch) return;
            checkedThisLaunch = true;
        } else {
            Toast.makeText(activity, "Checking GitHub for updates...", Toast.LENGTH_SHORT).show();
        }

        final String curVer = getCurrentVersionName(activity);
        new Thread(new Runnable() {
            @Override
            public void run() {
                HttpURLConnection conn = null;
                try {
                    URL url = new URL(API_URL);
                    conn = (HttpURLConnection) url.openConnection();
                    conn.setRequestMethod("GET");
                    conn.setConnectTimeout(6000);
                    conn.setReadTimeout(6000);
                    conn.setRequestProperty("User-Agent", "Fastroller-Android/" + curVer);
                    conn.setRequestProperty("Accept", "application/vnd.github+json");
                    int code = conn.getResponseCode();
                    if (code != 200) {
                        throw new RuntimeException("HTTP " + code);
                    }
                    BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), "UTF-8"));
                    StringBuilder sb = new StringBuilder();
                    String line;
                    while ((line = br.readLine()) != null) sb.append(line);
                    br.close();

                    JSONObject root = new JSONObject(sb.toString());
                    final String tag = root.optString("tag_name", "").trim();
                    final String notes = root.optString("body", "").trim();
                    String apkUrl = "";
                    String sha256 = "";
                    long apkSize = 0;
                    JSONArray assets = root.optJSONArray("assets");
                    if (assets != null) {
                        for (int i = 0; i < assets.length(); i++) {
                            JSONObject a = assets.getJSONObject(i);
                            if ("fastroller.apk".equalsIgnoreCase(a.optString("name", ""))) {
                                apkUrl = a.optString("browser_download_url", "");
                                apkSize = a.optLong("size", 0);
                                String dig = a.optString("digest", "").trim().toLowerCase();
                                if (dig.startsWith("sha256:")) sha256 = dig.substring(7).trim();
                                break;
                            }
                        }
                    }

                    if (isNewer(tag, curVer) && apkUrl.length() > 0) {
                        final String fUrl = apkUrl;
                        final String fSha = sha256;
                        final long fSize = apkSize;
                        MAIN.post(new Runnable() {
                            @Override
                            public void run() {
                                if (activity.isFinishing()) return;
                                showUpdateDialog(activity, tag, curVer, notes, fUrl, fSha, fSize);
                            }
                        });
                    } else if (manual) {
                        MAIN.post(new Runnable() {
                            @Override
                            public void run() {
                                if (activity.isFinishing()) return;
                                new AlertDialog.Builder(activity)
                                        .setTitle("Up to Date")
                                        .setMessage("You're running the latest Fastroller (" + curVer + ").")
                                        .setPositiveButton("OK", null)
                                        .show();
                            }
                        });
                    }
                } catch (final Exception e) {
                    if (manual) {
                        MAIN.post(new Runnable() {
                            @Override
                            public void run() {
                                if (activity.isFinishing()) return;
                                Toast.makeText(activity, "Update check failed: " + e.getMessage(), Toast.LENGTH_LONG).show();
                            }
                        });
                    }
                } finally {
                    if (conn != null) conn.disconnect();
                }
            }
        }).start();
    }

    private static void showUpdateDialog(final Activity activity, final String tag, String curVer,
            String notes, final String apkUrl, final String expectedSha, final long apkSize) {
        String preview = notes.length() > 380 ? notes.substring(0, 380) + "..." : notes;
        String sizeStr = apkSize > 0 ? String.format(" (%.2f MB)", apkSize / (1024.0 * 1024.0)) : "";
        String msg = "New version " + tag + " is available" + sizeStr + ".\n"
                + "Installed: " + curVer + "\n\n"
                + (preview.length() > 0 ? preview + "\n\n" : "")
                + "Download and install directly on your phone (no ADB needed)?";
        new AlertDialog.Builder(activity)
                .setTitle("Fastroller Update Available")
                .setMessage(msg)
                .setPositiveButton("Download & Install", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        downloadAndInstall(activity, tag, apkUrl, expectedSha, apkSize);
                    }
                })
                .setNegativeButton("Later", null)
                .show();
    }

    private static void downloadAndInstall(final Activity activity, final String tag,
            final String apkUrl, final String expectedSha, final long expectedSize) {
        final ProgressDialog pd = new ProgressDialog(activity);
        pd.setTitle("Downloading " + tag);
        pd.setMessage("Starting download...");
        pd.setProgressStyle(ProgressDialog.STYLE_HORIZONTAL);
        pd.setMax(100);
        pd.setCancelable(false);
        pd.show();

        new Thread(new Runnable() {
            @Override
            public void run() {
                HttpURLConnection conn = null;
                final File outFile = UpdateFileProvider.getUpdateFile(activity);
                final File tmpFile = new File(outFile.getParentFile(), "Fastroller-update.apk.part");
                try {
                    String currentUrl = apkUrl;
                    for (int hop = 0; hop < 6; hop++) {
                        conn = (HttpURLConnection) new URL(currentUrl).openConnection();
                        conn.setInstanceFollowRedirects(true);
                        conn.setConnectTimeout(15000);
                        conn.setReadTimeout(30000);
                        conn.setRequestProperty("User-Agent", "Fastroller-Android/" + getCurrentVersionName(activity));
                        int code = conn.getResponseCode();
                        if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                            String loc = conn.getHeaderField("Location");
                            conn.disconnect();
                            if (loc == null) throw new RuntimeException("Invalid redirect");
                            currentUrl = loc;
                            continue;
                        }
                        if (code != 200) throw new RuntimeException("HTTP " + code);
                        break;
                    }
                    long total = conn.getContentLength();
                    if (total <= 0) total = expectedSize;
                    InputStream is = conn.getInputStream();
                    FileOutputStream fos = new FileOutputStream(tmpFile);
                    MessageDigest md = MessageDigest.getInstance("SHA-256");
                    byte[] buf = new byte[16384];
                    long readTotal = 0;
                    int lastPct = -1;
                    int r;
                    while ((r = is.read(buf)) != -1) {
                        fos.write(buf, 0, r);
                        md.update(buf, 0, r);
                        readTotal += r;
                        if (total > 0) {
                            final int pct = (int) Math.min(100, (readTotal * 100L) / total);
                            if (pct != lastPct) {
                                lastPct = pct;
                                MAIN.post(new Runnable() {
                                    @Override
                                    public void run() {
                                        pd.setProgress(pct);
                                        pd.setMessage(pct + "% downloaded");
                                    }
                                });
                            }
                        }
                    }
                    fos.flush();
                    fos.close();
                    is.close();

                    if (readTotal < 100000) {
                        tmpFile.delete();
                        throw new RuntimeException("Downloaded APK is incomplete.");
                    }

                    if (expectedSha != null && expectedSha.length() == 64) {
                        byte[] digest = md.digest();
                        StringBuilder hex = new StringBuilder(64);
                        for (byte b : digest) {
                            int v = b & 0xFF;
                            if (v < 16) hex.append('0');
                            hex.append(Integer.toHexString(v));
                        }
                        if (!expectedSha.equalsIgnoreCase(hex.toString())) {
                            tmpFile.delete();
                            throw new RuntimeException("SHA-256 verification failed!");
                        }
                    }

                    if (outFile.exists()) outFile.delete();
                    if (!tmpFile.renameTo(outFile)) {
                        throw new RuntimeException("Could not save downloaded APK.");
                    }

                    MAIN.post(new Runnable() {
                        @Override
                        public void run() {
                            try { pd.dismiss(); } catch (Exception ignored) { }
                            launchInstaller(activity, outFile);
                        }
                    });
                } catch (final Exception e) {
                    tmpFile.delete();
                    MAIN.post(new Runnable() {
                        @Override
                        public void run() {
                            try { pd.dismiss(); } catch (Exception ignored) { }
                            if (!activity.isFinishing()) {
                                new AlertDialog.Builder(activity)
                                        .setTitle("Download Failed")
                                        .setMessage("Could not download update: " + e.getMessage())
                                        .setPositiveButton("OK", null)
                                        .show();
                            }
                        }
                    });
                } finally {
                    if (conn != null) conn.disconnect();
                }
            }
        }).start();
    }

    private static boolean canInstallUnknownApps(Context ctx) {
        if (Build.VERSION.SDK_INT < 26) return true;
        try {
            Method m = ctx.getPackageManager().getClass().getMethod("canRequestPackageInstalls");
            return Boolean.TRUE.equals(m.invoke(ctx.getPackageManager()));
        } catch (Throwable ignored) {
            return true;
        }
    }

    private static void launchInstaller(final Activity activity, File apkFile) {
        if (activity.isFinishing()) return;
        if (!canInstallUnknownApps(activity)) {
            new AlertDialog.Builder(activity)
                    .setTitle("Allow App Installs")
                    .setMessage("To install updates directly on your phone, enable 'Install unknown apps' for Fastroller, then come back and tap 'Check for updates now'.")
                    .setPositiveButton("Open Settings", new DialogInterface.OnClickListener() {
                        @Override
                        public void onClick(DialogInterface dialog, int which) {
                            try {
                                Intent i = new Intent("android.settings.MANAGE_UNKNOWN_APP_SOURCES",
                                        Uri.parse("package:" + activity.getPackageName()));
                                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                                activity.startActivity(i);
                            } catch (Exception e) {
                                try {
                                    activity.startActivity(new Intent(Settings.ACTION_SECURITY_SETTINGS));
                                } catch (Exception ignored) { }
                            }
                        }
                    })
                    .setNegativeButton("Cancel", null)
                    .show();
            return;
        }
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW);
            Uri uri = Build.VERSION.SDK_INT >= 24
                    ? UpdateFileProvider.getUpdateUri(activity)
                    : Uri.fromFile(apkFile);
            intent.setDataAndType(uri, "application/vnd.android.package-archive");
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(intent);
        } catch (Exception e) {
            Toast.makeText(activity, "Could not open installer: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }
}

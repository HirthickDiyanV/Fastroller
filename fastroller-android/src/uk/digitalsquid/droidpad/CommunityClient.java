/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

import org.json.JSONArray;
import org.json.JSONObject;

import uk.digitalsquid.droidpad.buttons.Layout;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.preference.PreferenceManager;
import android.util.Base64;
import android.widget.ArrayAdapter;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Spinner;
import android.widget.Toast;

/**
 * Zero-SDK Supabase REST + OAuth 2.0 PKCE client for Fastroller Android.
 * - Uses ONLY public sb_publishable_ key (protected by Row-Level Security).
 * - Google Sign-In uses system browser -> fastroller://auth deep-link (no Google SDK bloat!).
 * - Keeps user signed in via refresh token in private SharedPreferences.
 */
public final class CommunityClient {

    public static final String SUPABASE_URL = "https://xtwzujpnkgbzzvaydiaq.supabase.co";
    public static final String SUPABASE_KEY = "sb_publishable_dEpFZC0Z7ODYXg4PS_hxyw_MsHWhaIY";
    public static final String OAUTH_REDIRECT = "fastroller://auth";
    public static final int MAX_LAYOUT_BYTES = 32768;

    public static final String[] GAME_TAGS = {
        "All", "F1 25", "Racing", "Fighting", "FPS", "Trackpad", "Slideshow", "Other"
    };
    public static final String[] UPLOAD_TAGS = {
        "F1 25", "Racing", "Fighting", "FPS", "Trackpad", "Slideshow", "Other"
    };

    private static final String PREF_NAME = "fastroller_community_auth";
    private static final String K_VERIFIER = "pkce_verifier";
    private static final String K_ACCESS = "access_token";
    private static final String K_REFRESH = "refresh_token";
    private static final String K_EXPIRES = "expires_at";
    private static final String K_UID = "user_id";
    private static final String K_NAME = "display_name";

    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    public interface AuthCallback {
        void onResult(boolean ok, String message);
    }

    public interface FeedCallback {
        void onResult(List<JSONObject> rows, Set<String> myLikes, String error);
    }

    public interface SimpleCallback {
        void onResult(boolean ok, String message);
    }

    private CommunityClient() { }

    private static SharedPreferences authPrefs(Context ctx) {
        return ctx.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
    }

    public static String getUrl(Context ctx) {
        String s = PreferenceManager.getDefaultSharedPreferences(ctx)
                .getString(CommunityActivity.PREF_SUPABASE_URL, SUPABASE_URL);
        if (s == null || s.trim().length() == 0) s = SUPABASE_URL;
        s = s.trim();
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    public static String getKey(Context ctx) {
        String s = PreferenceManager.getDefaultSharedPreferences(ctx)
                .getString(CommunityActivity.PREF_SUPABASE_KEY, SUPABASE_KEY);
        if (s == null || s.trim().length() == 0) s = SUPABASE_KEY;
        return s.trim();
    }

    public static boolean isSignedIn(Context ctx) {
        SharedPreferences p = authPrefs(ctx);
        return p.getString(K_REFRESH, "").length() > 0 && p.getString(K_UID, "").length() > 0;
    }

    public static String getUserId(Context ctx) {
        return authPrefs(ctx).getString(K_UID, "");
    }

    public static String getDisplayName(Context ctx) {
        String n = authPrefs(ctx).getString(K_NAME, "Player");
        return (n != null && n.length() > 0) ? n : "Player";
    }

    public static void signOut(Context ctx) {
        authPrefs(ctx).edit().clear().commit();
    }

    private static void saveSession(Context ctx, JSONObject data) {
        SharedPreferences p = authPrefs(ctx);
        SharedPreferences.Editor ed = p.edit();
        String access = data.optString("access_token", "");
        String refresh = data.optString("refresh_token", p.getString(K_REFRESH, ""));
        long expiresIn = data.optLong("expires_in", 3600L);
        long expiresAt = System.currentTimeMillis() + Math.max(60L, expiresIn - 60L) * 1000L;
        ed.putString(K_ACCESS, access);
        ed.putString(K_REFRESH, refresh);
        ed.putLong(K_EXPIRES, expiresAt);
        JSONObject user = data.optJSONObject("user");
        if (user != null) {
            if (user.optString("id", "").length() > 0) ed.putString(K_UID, user.optString("id"));
            JSONObject meta = user.optJSONObject("user_metadata");
            String dn = "";
            if (meta != null) {
                dn = meta.optString("full_name", "");
                if (dn.length() == 0) dn = meta.optString("name", "");
            }
            if (dn.length() == 0) dn = p.getString(K_NAME, "Player");
            if (dn.length() > 40) dn = dn.substring(0, 40);
            ed.putString(K_NAME, dn);
        }
        ed.commit();
    }

    public static void startGoogleSignIn(Activity activity) {
        try {
            byte[] raw = new byte[32];
            new SecureRandom().nextBytes(raw);
            String verifier = Base64.encodeToString(raw, Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP);
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] dig = md.digest(verifier.getBytes("US-ASCII"));
            String challenge = Base64.encodeToString(dig, Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP);

            authPrefs(activity).edit().putString(K_VERIFIER, verifier).commit();
            String authUrl = getUrl(activity) + "/auth/v1/authorize"
                    + "?provider=google"
                    + "&redirect_to=" + URLEncoder.encode(OAUTH_REDIRECT, "UTF-8")
                    + "&code_challenge=" + URLEncoder.encode(challenge, "UTF-8")
                    + "&code_challenge_method=s256";
            Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(authUrl));
            activity.startActivity(i);
        } catch (Exception e) {
            Toast.makeText(activity, "Could not start Google Sign-In: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    public static boolean isAuthRedirect(Uri uri) {
        return uri != null && "fastroller".equalsIgnoreCase(uri.getScheme()) && "auth".equalsIgnoreCase(uri.getHost());
    }

    public static void finishGoogleSignIn(final Context ctx, final Uri uri, final AuthCallback cb) {
        final String err = uri.getQueryParameter("error_description");
        if (err != null && err.length() > 0) {
            if (cb != null) MAIN.post(new Runnable() {
                @Override public void run() { cb.onResult(false, err); }
            });
            return;
        }
        final String code = uri.getQueryParameter("code");
        final String verifier = authPrefs(ctx).getString(K_VERIFIER, "");
        if (code == null || code.length() == 0 || verifier.length() == 0) {
            if (cb != null) MAIN.post(new Runnable() {
                @Override public void run() { cb.onResult(false, "Sign-in code missing. Please try again."); }
            });
            return;
        }
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    JSONObject body = new JSONObject();
                    body.put("auth_code", code);
                    body.put("code_verifier", verifier);
                    String resp = httpRequest(ctx, "POST", "/auth/v1/token?grant_type=pkce", body.toString(), false, null);
                    JSONObject tok = new JSONObject(resp);
                    if (tok.optString("access_token", "").length() == 0) {
                        throw new RuntimeException("No access token returned");
                    }
                    authPrefs(ctx).edit().remove(K_VERIFIER).commit();
                    saveSession(ctx, tok);
                    final String dn = getDisplayName(ctx);
                    if (cb != null) MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(true, "Signed in as " + dn); }
                    });
                } catch (final Exception e) {
                    if (cb != null) MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(false, e.getMessage()); }
                    });
                }
            }
        }).start();
    }

    private static String ensureAccessToken(Context ctx) throws Exception {
        SharedPreferences p = authPrefs(ctx);
        String access = p.getString(K_ACCESS, "");
        long exp = p.getLong(K_EXPIRES, 0L);
        if (access.length() > 0 && System.currentTimeMillis() < exp) {
            return access;
        }
        String refresh = p.getString(K_REFRESH, "");
        if (refresh.length() == 0) {
            throw new RuntimeException("Please sign in with Google first.");
        }
        JSONObject body = new JSONObject();
        body.put("refresh_token", refresh);
        String resp = httpRequest(ctx, "POST", "/auth/v1/token?grant_type=refresh_token", body.toString(), false, null);
        JSONObject tok = new JSONObject(resp);
        if (tok.optString("access_token", "").length() == 0) {
            signOut(ctx);
            throw new RuntimeException("Session expired. Please sign in again.");
        }
        saveSession(ctx, tok);
        return tok.getString("access_token");
    }

    private static String httpRequest(Context ctx, String method, String path, String jsonBody,
            boolean withAuth, String preferHeader) throws Exception {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(getUrl(ctx) + path).openConnection();
            conn.setRequestMethod(method);
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(12000);
            conn.setRequestProperty("apikey", getKey(ctx));
            conn.setRequestProperty("Accept", "application/json");
            if (withAuth) {
                conn.setRequestProperty("Authorization", "Bearer " + ensureAccessToken(ctx));
            }
            if (preferHeader != null && preferHeader.length() > 0) {
                conn.setRequestProperty("Prefer", preferHeader);
            }
            if (jsonBody != null) {
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type", "application/json");
                byte[] out = jsonBody.getBytes("UTF-8");
                conn.getOutputStream().write(out);
            }
            int code = conn.getResponseCode();
            BufferedReader br = new BufferedReader(new InputStreamReader(
                    code >= 200 && code < 300 ? conn.getInputStream() : conn.getErrorStream(), "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) sb.append(line);
            br.close();
            if (code < 200 || code >= 300) {
                String msg = sb.toString();
                if (msg.length() > 200) msg = msg.substring(0, 200);
                throw new RuntimeException("HTTP " + code + (msg.length() > 0 ? ": " + msg : ""));
            }
            return sb.toString();
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    public static void fetchFeed(final Context ctx, final String gameTag, final String sort,
            final String search, final FeedCallback cb) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String order = "created_at.desc";
                    if ("likes".equals(sort)) order = "likes_count.desc,created_at.desc";
                    else if ("downloads".equals(sort)) order = "downloads.desc,created_at.desc";
                    String path = "/rest/v1/layouts_feed?order=" + order + "&limit=50";
                    if (gameTag != null && !"All".equals(gameTag)) {
                        path += "&game_tag=eq." + URLEncoder.encode(gameTag, "UTF-8");
                    }
                    String raw = httpRequest(ctx, "GET", path, null, false, null);
                    JSONArray arr = new JSONArray(raw);
                    String q = search != null ? search.trim().toLowerCase(Locale.US) : "";
                    final List<JSONObject> rows = new ArrayList<JSONObject>();
                    for (int i = 0; i < arr.length(); i++) {
                        JSONObject r = arr.getJSONObject(i);
                        if (q.length() > 0) {
                            String hay = (r.optString("name", "") + " " + r.optString("description", "")
                                    + " " + r.optString("author_name", "") + " " + r.optString("game_tag", ""))
                                    .toLowerCase(Locale.US);
                            if (!hay.contains(q)) continue;
                        }
                        rows.add(r);
                    }
                    final Set<String> likes = new HashSet<String>();
                    if (isSignedIn(ctx)) {
                        try {
                            String lr = httpRequest(ctx, "GET",
                                    "/rest/v1/layout_likes?select=layout_id&user_id=eq." + URLEncoder.encode(getUserId(ctx), "UTF-8"),
                                    null, true, null);
                            JSONArray la = new JSONArray(lr);
                            for (int i = 0; i < la.length(); i++) {
                                String lid = la.getJSONObject(i).optString("layout_id", "");
                                if (lid.length() > 0) likes.add(lid);
                            }
                        } catch (Exception ignored) { }
                    }
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(rows, likes, null); }
                    });
                } catch (final Exception e) {
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(new ArrayList<JSONObject>(), new HashSet<String>(), e.getMessage()); }
                    });
                }
            }
        }).start();
    }

    public static void toggleLike(final Context ctx, final String layoutId, final boolean currentlyLiked, final SimpleCallback cb) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    if (currentlyLiked) {
                        httpRequest(ctx, "DELETE",
                                "/rest/v1/layout_likes?layout_id=eq." + URLEncoder.encode(layoutId, "UTF-8")
                                        + "&user_id=eq." + URLEncoder.encode(getUserId(ctx), "UTF-8"),
                                null, true, null);
                    } else {
                        JSONObject body = new JSONObject();
                        body.put("layout_id", layoutId);
                        body.put("user_id", getUserId(ctx));
                        httpRequest(ctx, "POST", "/rest/v1/layout_likes", body.toString(), true, null);
                    }
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(true, ""); }
                    });
                } catch (final Exception e) {
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(false, e.getMessage()); }
                    });
                }
            }
        }).start();
    }

    public static void deleteLayout(final Context ctx, final String layoutId, final SimpleCallback cb) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    httpRequest(ctx, "DELETE", "/rest/v1/layouts?id=eq." + URLEncoder.encode(layoutId, "UTF-8"), null, true, null);
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(true, "Deleted"); }
                    });
                } catch (final Exception e) {
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(false, e.getMessage()); }
                    });
                }
            }
        }).start();
    }

    public static void reportLayout(final Context ctx, final String layoutId, final String reason, final SimpleCallback cb) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    JSONObject body = new JSONObject();
                    body.put("layout_id", layoutId);
                    body.put("reason", reason.trim());
                    httpRequest(ctx, "POST", "/rest/v1/layout_reports", body.toString(), true, null);
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(true, "Reported. Thank you!"); }
                    });
                } catch (final Exception e) {
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(false, e.getMessage()); }
                    });
                }
            }
        }).start();
    }

    public static void incrementDownloadsAsync(final Context ctx, final String layoutId) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    JSONObject body = new JSONObject();
                    body.put("target_layout_id", layoutId);
                    httpRequest(ctx, "POST", "/rest/v1/rpc/increment_downloads", body.toString(), false, null);
                } catch (Exception ignored) { }
            }
        }).start();
    }

    public static void uploadLayout(final Context ctx, final String name, final String gameTag,
            final String description, final JSONObject payload, final SimpleCallback cb) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    JSONArray items = payload.optJSONArray("items");
                    if (items == null || items.length() < 1 || items.length() > 80) {
                        throw new RuntimeException("Layout must contain 1-80 controls.");
                    }
                    String cleanName = name.trim();
                    if (cleanName.length() < 2) throw new RuntimeException("Name must be at least 2 characters.");
                    if (cleanName.length() > 60) cleanName = cleanName.substring(0, 60);
                    payload.put("name", cleanName);
                    if (payload.toString().getBytes("UTF-8").length > MAX_LAYOUT_BYTES) {
                        throw new RuntimeException("Layout exceeds 32 KB limit.");
                    }
                    String mode = payload.optString("mode", "joystick").toLowerCase(Locale.US);
                    if (!mode.equals("joystick") && !mode.equals("mouse") && !mode.equals("absmouse") && !mode.equals("slide")) {
                        mode = "joystick";
                    }
                    String steering = "gyro".equalsIgnoreCase(payload.optString("steering", "accel")) ? "gyro" : "accel";
                    boolean horiz = payload.optBoolean("horizontal", true);
                    JSONObject body = new JSONObject();
                    body.put("author_id", getUserId(ctx));
                    body.put("name", cleanName);
                    body.put("game_tag", gameTag);
                    body.put("mode", mode);
                    body.put("steering", steering);
                    body.put("horizontal", horiz);
                    String desc = description.trim();
                    if (desc.length() > 400) desc = desc.substring(0, 400);
                    body.put("description", desc);
                    body.put("payload", payload);
                    httpRequest(ctx, "POST", "/rest/v1/layouts", body.toString(), true, "return=minimal");
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(true, "'" + name.trim() + "' is now live in Community!"); }
                    });
                } catch (final Exception e) {
                    MAIN.post(new Runnable() {
                        @Override public void run() { cb.onResult(false, e.getMessage()); }
                    });
                }
            }
        }).start();
    }

    /** Direct in-app "Share to Community" dialog invoked from long-press on any custom layout! */
    public static void showShareDialog(final Activity activity, final Layout layout, final String filePath) {
        if (!isSignedIn(activity)) {
            new AlertDialog.Builder(activity)
                    .setTitle("Sign in to Share")
                    .setMessage("Sign in with Google once to publish '" + layout.getTitle() + "' directly to Community Layouts.")
                    .setPositiveButton("Sign in with Google", new DialogInterface.OnClickListener() {
                        @Override public void onClick(DialogInterface dialog, int which) {
                            startGoogleSignIn(activity);
                        }
                    })
                    .setNegativeButton("Cancel", null)
                    .show();
            return;
        }
        final JSONObject payload;
        try {
            File f = new File(filePath);
            BufferedReader br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) sb.append(line).append('\n');
            br.close();
            String raw = sb.toString().trim();
            if (!raw.startsWith("{")) {
                Toast.makeText(activity, "Only JSON custom layouts can be shared (open in editor & save first).", Toast.LENGTH_LONG).show();
                return;
            }
            payload = new JSONObject(raw);
        } catch (Exception e) {
            Toast.makeText(activity, "Could not read layout: " + e.getMessage(), Toast.LENGTH_LONG).show();
            return;
        }

        LinearLayout form = new LinearLayout(activity);
        form.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(16 * activity.getResources().getDisplayMetrics().density);
        form.setPadding(pad, pad / 2, pad, pad / 4);

        final EditText inName = new EditText(activity);
        inName.setHint("Layout Name");
        inName.setText(layout.getTitle());
        inName.setSingleLine(true);
        form.addView(inName);

        final Spinner spGame = new Spinner(activity);
        ArrayAdapter<String> ga = new ArrayAdapter<String>(activity, android.R.layout.simple_spinner_item, UPLOAD_TAGS);
        ga.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        spGame.setAdapter(ga);
        form.addView(spGame);

        final EditText inDesc = new EditText(activity);
        inDesc.setHint("Short description (tips, steering mode...)");
        inDesc.setMinLines(2);
        form.addView(inDesc);

        new AlertDialog.Builder(activity)
                .setTitle("Share to Community")
                .setView(form)
                .setPositiveButton("Publish", new DialogInterface.OnClickListener() {
                    @Override public void onClick(DialogInterface dialog, int which) {
                        String game = UPLOAD_TAGS[Math.max(0, spGame.getSelectedItemPosition())];
                        Toast.makeText(activity, "Publishing layout...", Toast.LENGTH_SHORT).show();
                        uploadLayout(activity, inName.getText().toString(), game, inDesc.getText().toString(), payload, new SimpleCallback() {
                            @Override public void onResult(boolean ok, String msg) {
                                Toast.makeText(activity, ok ? msg : ("Upload failed: " + msg), Toast.LENGTH_LONG).show();
                                if (ok && CommunityActivity.activeInstance != null) {
                                    CommunityActivity.activeInstance.loadFeed();
                                }
                            }
                        });
                    }
                })
                .setNegativeButton("Cancel", null)
                .show();
    }
}

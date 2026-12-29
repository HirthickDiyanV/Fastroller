/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import org.json.JSONArray;
import org.json.JSONObject;

import uk.digitalsquid.droidpad.layout.Scanner;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.preference.PreferenceManager;
import android.view.Gravity;
import android.view.View;
import android.view.View.OnClickListener;
import android.view.ViewGroup;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

/**
 * Lightweight, zero-SDK, lazy-loaded Community Layouts browser.
 * - Zero startup cost and zero controller lag (only fetches when opened).
 * - Uses Supabase public anon key (protected by Row-Level Security).
 * - Sign-In & Uploading open the Fastroller Layout Hub in the phone browser
 *   so this APK stays tiny without Google Sign-In / AndroidX bloat.
 */
public class CommunityActivity extends Activity {

    public static final String PREF_SUPABASE_URL = "comm_supabase_url";
    public static final String PREF_SUPABASE_KEY = "comm_supabase_anon_key";
    public static final String PREF_HUB_URL = "comm_hub_url";

    // Optional built-in defaults (can also be set in-app via the Setup button)
    private static final String DEFAULT_SUPABASE_URL = "";
    private static final String DEFAULT_SUPABASE_KEY = "";
    private static final String DEFAULT_HUB_URL = "https://github.com/HirthickDiyanV/Fastroller";

    private static final int MAX_LAYOUT_BYTES = 32768;
    private static final String[] GAME_TAGS = {
        "All", "F1 25", "Racing", "Fighting", "FPS", "Trackpad", "Slideshow", "Other"
    };

    private final Handler main = new Handler(Looper.getMainLooper());
    private TextView statusText;
    private LinearLayout listContainer;
    private Spinner gameSpinner;
    private EditText searchInput;
    private boolean whiteTheme;

    private String getSupabaseUrl() {
        String s = PreferenceManager.getDefaultSharedPreferences(this).getString(PREF_SUPABASE_URL, DEFAULT_SUPABASE_URL);
        if (s == null) return "";
        s = s.trim();
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    private String getSupabaseKey() {
        String s = PreferenceManager.getDefaultSharedPreferences(this).getString(PREF_SUPABASE_KEY, DEFAULT_SUPABASE_KEY);
        return s != null ? s.trim() : "";
    }

    private String getHubUrl() {
        String s = PreferenceManager.getDefaultSharedPreferences(this).getString(PREF_HUB_URL, DEFAULT_HUB_URL);
        s = s != null ? s.trim() : "";
        return s.length() > 0 ? s : DEFAULT_HUB_URL;
    }

    private boolean isConfigured() {
        return getSupabaseUrl().startsWith("https://") && getSupabaseKey().length() > 20;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        whiteTheme = AppTheme.isWhite(this);
        int bg = AppTheme.bg(whiteTheme);
        int fg = AppTheme.text(whiteTheme);
        int muted = AppTheme.textMuted(whiteTheme);
        int cardBg = whiteTheme ? Color.parseColor("#f4f4f5") : Color.parseColor("#141414");

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        root.setPadding(dp(12), dp(12), dp(12), dp(12));

        // Top bar
        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        top.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText("Community Layouts");
        title.setTextColor(fg);
        title.setTextSize(18f);
        title.setTypeface(title.getTypeface(), android.graphics.Typeface.BOLD);
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        top.addView(title, tlp);

        Button btnSetup = makeButton("Setup", cardBg, fg);
        btnSetup.setOnClickListener(new OnClickListener() {
            @Override
            public void onClick(View v) { showSetupDialog(); }
        });
        top.addView(btnSetup);

        Button btnHub = makeButton("Upload", fg, bg);
        LinearLayout.LayoutParams hlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        hlp.leftMargin = dp(6);
        btnHub.setOnClickListener(new OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(getHubUrl())));
                } catch (Exception e) {
                    Toast.makeText(CommunityActivity.this, "Could not open browser.", Toast.LENGTH_SHORT).show();
                }
            }
        });
        top.addView(btnHub, hlp);
        root.addView(top);

        // Filter row
        LinearLayout flt = new LinearLayout(this);
        flt.setOrientation(LinearLayout.HORIZONTAL);
        flt.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams flp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        flp.topMargin = dp(8);
        searchInput = new EditText(this);
        searchInput.setHint("Search layouts...");
        searchInput.setTextColor(fg);
        searchInput.setHintTextColor(muted);
        searchInput.setSingleLine(true);
        flt.addView(searchInput, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        gameSpinner = new Spinner(this);
        ArrayAdapter<String> adapter = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, GAME_TAGS);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        gameSpinner.setAdapter(adapter);
        gameSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                if (isConfigured()) loadFeed();
            }
            @Override
            public void onNothingSelected(AdapterView<?> parent) { }
        });
        flt.addView(gameSpinner);

        Button btnGo = makeButton("Go", cardBg, fg);
        btnGo.setOnClickListener(new OnClickListener() {
            @Override
            public void onClick(View v) { loadFeed(); }
        });
        flt.addView(btnGo);
        root.addView(flt, flp);

        statusText = new TextView(this);
        statusText.setTextColor(muted);
        statusText.setTextSize(12f);
        statusText.setPadding(dp(2), dp(6), dp(2), dp(6));
        root.addView(statusText);

        ScrollView sv = new ScrollView(this);
        listContainer = new LinearLayout(this);
        listContainer.setOrientation(LinearLayout.VERTICAL);
        sv.addView(listContainer);
        root.addView(sv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        setContentView(root);
        loadFeed();
    }

    private Button makeButton(String text, int bg, int fg) {
        Button b = new Button(this);
        b.setText(text);
        b.setBackgroundColor(bg);
        b.setTextColor(fg);
        b.setTextSize(12f);
        b.setPadding(dp(12), dp(6), dp(12), dp(6));
        return b;
    }

    private void showSetupDialog() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(16), dp(8), dp(16), dp(4));

        final EditText inUrl = new EditText(this);
        inUrl.setHint("Supabase URL (https://xxx.supabase.co)");
        inUrl.setText(getSupabaseUrl());
        inUrl.setSingleLine(true);
        form.addView(inUrl);

        final EditText inKey = new EditText(this);
        inKey.setHint("Public anon key (never service_role!)");
        inKey.setText(getSupabaseKey());
        inKey.setSingleLine(true);
        form.addView(inKey);

        final EditText inHub = new EditText(this);
        inHub.setHint("Web Hub URL (optional, for Google Sign-In)");
        inHub.setText(getHubUrl());
        inHub.setSingleLine(true);
        form.addView(inHub);

        new AlertDialog.Builder(this)
                .setTitle("Community Backend Setup")
                .setView(form)
                .setPositiveButton("Save", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        SharedPreferences.Editor ed = PreferenceManager.getDefaultSharedPreferences(CommunityActivity.this).edit();
                        ed.putString(PREF_SUPABASE_URL, inUrl.getText().toString().trim());
                        ed.putString(PREF_SUPABASE_KEY, inKey.getText().toString().trim());
                        ed.putString(PREF_HUB_URL, inHub.getText().toString().trim());
                        ed.commit();
                        loadFeed();
                    }
                })
                .setNegativeButton("Cancel", null)
                .show();
    }

    private void loadFeed() {
        listContainer.removeAllViews();
        if (!isConfigured()) {
            statusText.setText("Backend not configured yet. Tap 'Setup' (see community/SETUP.md).");
            TextView tv = new TextView(this);
            tv.setTextColor(AppTheme.textMuted(whiteTheme));
            tv.setTextSize(13f);
            tv.setPadding(dp(8), dp(16), dp(8), dp(16));
            tv.setText("1. Create a free Supabase project and run community/schema.sql\n"
                    + "2. Enable Google Sign-In in Supabase Auth\n"
                    + "3. Tap 'Setup' above and enter your Supabase URL + public anon key.\n\n"
                    + "No requests ever run until you open this screen.");
            listContainer.addView(tv);
            return;
        }

        final String urlBase = getSupabaseUrl();
        final String apiKey = getSupabaseKey();
        final String game = GAME_TAGS[Math.max(0, gameSpinner.getSelectedItemPosition())];
        final String q = searchInput.getText().toString().trim().toLowerCase(Locale.US);
        statusText.setText("Loading layouts...");

        new Thread(new Runnable() {
            @Override
            public void run() {
                HttpURLConnection conn = null;
                try {
                    String path = "/rest/v1/layouts_feed?order=created_at.desc&limit=50";
                    if (!"All".equals(game)) {
                        path += "&game_tag=eq." + URLEncoder.encode(game, "UTF-8");
                    }
                    conn = (HttpURLConnection) new URL(urlBase + path).openConnection();
                    conn.setConnectTimeout(8000);
                    conn.setReadTimeout(10000);
                    conn.setRequestProperty("apikey", apiKey);
                    conn.setRequestProperty("Authorization", "Bearer " + apiKey);
                    conn.setRequestProperty("Accept", "application/json");
                    int code = conn.getResponseCode();
                    if (code != 200) throw new RuntimeException("HTTP " + code);
                    BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), "UTF-8"));
                    StringBuilder sb = new StringBuilder();
                    String line;
                    while ((line = br.readLine()) != null) sb.append(line);
                    br.close();

                    JSONArray arr = new JSONArray(sb.toString());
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
                    main.post(new Runnable() {
                        @Override
                        public void run() {
                            if (isFinishing()) return;
                            renderRows(rows);
                        }
                    });
                } catch (final Exception e) {
                    main.post(new Runnable() {
                        @Override
                        public void run() {
                            if (!isFinishing()) statusText.setText("Error: " + e.getMessage());
                        }
                    });
                } finally {
                    if (conn != null) conn.disconnect();
                }
            }
        }).start();
    }

    private void renderRows(List<JSONObject> rows) {
        listContainer.removeAllViews();
        statusText.setText(rows.size() + " layout" + (rows.size() == 1 ? "" : "s") + " found");
        if (rows.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText("No layouts found yet. Tap 'Upload' to share yours!");
            empty.setTextColor(AppTheme.textMuted(whiteTheme));
            empty.setPadding(dp(8), dp(20), dp(8), dp(20));
            listContainer.addView(empty);
            return;
        }
        int fg = AppTheme.text(whiteTheme);
        int bg = AppTheme.bg(whiteTheme);
        int muted = AppTheme.textMuted(whiteTheme);
        int cardBg = whiteTheme ? Color.parseColor("#f4f4f5") : Color.parseColor("#141414");

        for (final JSONObject row : rows) {
            LinearLayout card = new LinearLayout(this);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setBackgroundColor(cardBg);
            card.setPadding(dp(12), dp(10), dp(12), dp(10));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.bottomMargin = dp(8);

            TextView name = new TextView(this);
            name.setText(row.optString("name", "Untitled"));
            name.setTextColor(fg);
            name.setTextSize(15f);
            name.setTypeface(name.getTypeface(), android.graphics.Typeface.BOLD);
            card.addView(name);

            TextView meta = new TextView(this);
            meta.setText(row.optString("game_tag", "Other")
                    + " · " + (row.optBoolean("horizontal", true) ? "Landscape" : "Portrait")
                    + " · by " + row.optString("author_name", "Player")
                    + " · ♥ " + row.optInt("likes_count", 0)
                    + " ↓ " + row.optInt("downloads", 0));
            meta.setTextColor(muted);
            meta.setTextSize(11f);
            card.addView(meta);

            String d = row.optString("description", "").trim();
            if (d.length() > 0) {
                TextView desc = new TextView(this);
                desc.setText(d);
                desc.setTextColor(fg);
                desc.setTextSize(12f);
                desc.setPadding(0, dp(4), 0, dp(6));
                card.addView(desc);
            }

            Button btnInst = makeButton("Install to My Layouts", fg, bg);
            btnInst.setOnClickListener(new OnClickListener() {
                @Override
                public void onClick(View v) { installLayout(row); }
            });
            card.addView(btnInst);
            listContainer.addView(card, clp);
        }
    }

    private void installLayout(JSONObject row) {
        try {
            JSONObject payload = row.optJSONObject("payload");
            if (payload == null) throw new RuntimeException("Missing layout payload");
            JSONArray items = payload.optJSONArray("items");
            if (items == null || items.length() < 1 || items.length() > 80) {
                throw new RuntimeException("Invalid layout item count");
            }
            String json = payload.toString(2);
            byte[] bytes = json.getBytes("UTF-8");
            if (bytes.length > MAX_LAYOUT_BYTES) {
                throw new RuntimeException("Layout exceeds 32 KB limit");
            }
            String rawName = row.optString("name", "community_layout").replaceAll("[^a-zA-Z0-9_-]+", "_");
            if (rawName.length() == 0) rawName = "community_layout";
            File dir = Scanner.getInternalLayoutDir(this);
            if (!dir.exists()) dir.mkdirs();
            File out = new File(dir, rawName + ".json");
            FileOutputStream fos = new FileOutputStream(out);
            fos.write(bytes);
            fos.flush();
            fos.close();

            final String lid = row.optString("id", "");
            if (lid.length() > 0) {
                final String urlBase = getSupabaseUrl();
                final String apiKey = getSupabaseKey();
                new Thread(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            HttpURLConnection c = (HttpURLConnection) new URL(urlBase + "/rest/v1/rpc/increment_downloads").openConnection();
                            c.setRequestMethod("POST");
                            c.setDoOutput(true);
                            c.setRequestProperty("apikey", apiKey);
                            c.setRequestProperty("Authorization", "Bearer " + apiKey);
                            c.setRequestProperty("Content-Type", "application/json");
                            c.getOutputStream().write(("{\"target_layout_id\":\"" + lid + "\"}").getBytes("UTF-8"));
                            c.getResponseCode();
                            c.disconnect();
                        } catch (Exception ignored) { }
                    }
                }).start();
            }

            Toast.makeText(this, "Installed '" + row.optString("name") + "'! Open Custom Layouts to use it.", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "Install failed: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }
}

/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import java.io.File;
import java.io.FileOutputStream;
import java.util.List;
import java.util.Set;

import org.json.JSONArray;
import org.json.JSONObject;

import uk.digitalsquid.droidpad.layout.Scanner;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.DialogInterface;
import android.graphics.Color;
import android.os.Bundle;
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
 * Embedded main-screen Community tab (zero Google SDK bloat, 100% lazy-loaded!).
 * Supports in-app Google Sign-In (OAuth 2.0 + PKCE via fastroller://auth),
 * browsing/filtering/liking/reporting/deleting, and 1-tap Install straight into Custom layouts/.
 */
public class CommunityActivity extends Activity {

    public static final String PREF_SUPABASE_URL = "comm_supabase_url";
    public static final String PREF_SUPABASE_KEY = "comm_supabase_anon_key";
    public static final String PREF_HUB_URL = "comm_hub_url";

    public static CommunityActivity activeInstance = null;

    private static final String[] SORT_LABELS = { "Newest", "Most Liked", "Most Downloaded" };
    private static final String[] SORT_KEYS = { "newest", "likes", "downloads" };

    private TextView userLabel;
    private Button btnAuth;
    private TextView statusText;
    private LinearLayout listContainer;
    private Spinner gameSpinner;
    private Spinner sortSpinner;
    private EditText searchInput;
    private boolean whiteTheme;
    private boolean firstLoadDone = false;

    /**
     * Compact anti-aliased monochrome layout thumbnail matching PC & Web Hub previews.
     */
    private static class LayoutPreviewView extends View {
        private final JSONObject payload;
        private final boolean white;
        private final android.graphics.Paint paint = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
        private final android.graphics.RectF rect = new android.graphics.RectF();

        LayoutPreviewView(android.content.Context ctx, JSONObject payload, boolean white) {
            super(ctx);
            this.payload = payload;
            this.white = white;
        }

        @Override
        protected void onDraw(android.graphics.Canvas canvas) {
            super.onDraw(canvas);
            float vw = getWidth();
            float vh = getHeight();
            if (vw <= 4f || vh <= 4f) return;

            int bgCol = AppTheme.inputBg(white);
            int screenFill = AppTheme.bg(white);
            int borderSoft = AppTheme.borderSoft(white);
            int strokeMuted = AppTheme.textMuted(white);
            int strokeStrong = AppTheme.text(white);

            // Outer container
            paint.setStyle(android.graphics.Paint.Style.FILL);
            paint.setColor(bgCol);
            rect.set(0f, 0f, vw, vh);
            canvas.drawRoundRect(rect, 6f, 6f, paint);

            boolean horiz = payload == null || payload.optBoolean("horizontal", true);
            float pad = 4f;
            float maxW = vw - pad * 2f;
            float maxH = vh - pad * 2f;
            float targetRatio = horiz ? (16f / 9f) : (9f / 16f);
            float sw, sh;
            if (maxW / maxH > targetRatio) {
                sh = maxH;
                sw = sh * targetRatio;
            } else {
                sw = maxW;
                sh = sw / targetRatio;
            }
            float ox = (vw - sw) * 0.5f;
            float oy = (vh - sh) * 0.5f;

            // Phone screen outline
            rect.set(ox, oy, ox + sw, oy + sh);
            paint.setStyle(android.graphics.Paint.Style.FILL);
            paint.setColor(screenFill);
            canvas.drawRoundRect(rect, 4f, 4f, paint);
            paint.setStyle(android.graphics.Paint.Style.STROKE);
            paint.setStrokeWidth(1.2f);
            paint.setColor(borderSoft);
            canvas.drawRoundRect(rect, 4f, 4f, paint);

            if (payload == null) return;
            org.json.JSONArray items = payload.optJSONArray("items");
            if (items == null) return;

            for (int i = 0; i < items.length(); i++) {
                JSONObject it = items.optJSONObject(i);
                if (it == null) continue;
                float x = ox + (float) it.optDouble("x", 0.0) * sw;
                float y = oy + (float) it.optDouble("y", 0.0) * sh;
                float iw = Math.max(3f, (float) it.optDouble("width", 0.1) * sw);
                float ih = Math.max(3f, (float) it.optDouble("height", 0.12) * sh);
                String type = it.optString("type", "");
                boolean pedal = it.optBoolean("pedal", false);
                String ori = it.optString("orientation", "both");

                if ("slider".equals(type) && !pedal && "both".equals(ori)) {
                    float cx = x + iw * 0.5f;
                    float cy = y + ih * 0.5f;
                    float r = Math.min(iw, ih) * 0.45f;
                    paint.setStyle(android.graphics.Paint.Style.FILL);
                    paint.setColor(bgCol);
                    canvas.drawCircle(cx, cy, r, paint);
                    paint.setStyle(android.graphics.Paint.Style.STROKE);
                    paint.setStrokeWidth(1.2f);
                    paint.setColor(strokeStrong);
                    canvas.drawCircle(cx, cy, r, paint);
                    paint.setStyle(android.graphics.Paint.Style.FILL);
                    paint.setColor(strokeMuted);
                    canvas.drawCircle(cx, cy, Math.max(1.5f, r * 0.28f), paint);
                } else if (type.startsWith("hud_")) {
                    rect.set(x, y, x + iw, y + ih);
                    paint.setStyle(android.graphics.Paint.Style.STROKE);
                    paint.setStrokeWidth(1f);
                    paint.setColor(strokeMuted);
                    canvas.drawRoundRect(rect, 2f, 2f, paint);
                } else {
                    rect.set(x, y, x + iw, y + ih);
                    paint.setStyle(android.graphics.Paint.Style.FILL);
                    paint.setColor(bgCol);
                    canvas.drawRoundRect(rect, 2.5f, 2.5f, paint);
                    paint.setStyle(android.graphics.Paint.Style.STROKE);
                    paint.setStrokeWidth(pedal ? 1.4f : 1.0f);
                    paint.setColor(pedal ? strokeStrong : strokeMuted);
                    canvas.drawRoundRect(rect, 2.5f, 2.5f, paint);
                    if (pedal && ih > 8f) {
                        paint.setStyle(android.graphics.Paint.Style.FILL);
                        paint.setColor(strokeStrong);
                        float midX = x + iw * 0.5f;
                        rect.set(midX - 1.5f, y + ih * 0.25f, midX + 1.5f, y + ih - 2f);
                        canvas.drawRoundRect(rect, 1f, 1f, paint);
                    }
                }
            }
        }
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        activeInstance = this;
        whiteTheme = AppTheme.isWhite(this);
        int bg = AppTheme.bg(whiteTheme);
        int fg = AppTheme.text(whiteTheme);
        int muted = AppTheme.textMuted(whiteTheme);
        int cardBg = AppTheme.card(whiteTheme);
        int accentBg = AppTheme.accent(whiteTheme);
        int onAccent = AppTheme.onAccent(whiteTheme);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        root.setPadding(dp(10), dp(10), dp(10), dp(6));

        // Top auth bar
        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        top.setGravity(Gravity.CENTER_VERTICAL);
        userLabel = new TextView(this);
        userLabel.setTextColor(muted);
        userLabel.setTextSize(12f);
        top.addView(userLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        btnAuth = makeButton("Sign in with Google", accentBg, onAccent);
        btnAuth.setOnClickListener(new OnClickListener() {
            @Override
            public void onClick(View v) {
                if (CommunityClient.isSignedIn(CommunityActivity.this)) {
                    CommunityClient.signOut(CommunityActivity.this);
                    updateAuthUi();
                    loadFeed();
                } else {
                    CommunityClient.startGoogleSignIn(CommunityActivity.this);
                }
            }
        });
        top.addView(btnAuth);
        root.addView(top);

        // Search row
        LinearLayout srow = new LinearLayout(this);
        srow.setOrientation(LinearLayout.HORIZONTAL);
        srow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        slp.topMargin = dp(6);
        searchInput = new EditText(this);
        searchInput.setHint("Search layouts...");
        searchInput.setTextColor(fg);
        searchInput.setHintTextColor(muted);
        searchInput.setSingleLine(true);
        srow.addView(searchInput, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button btnRefresh = makeButton("Refresh", cardBg, fg);
        btnRefresh.setOnClickListener(new OnClickListener() {
            @Override public void onClick(View v) { loadFeed(); }
        });
        srow.addView(btnRefresh);
        root.addView(srow, slp);

        // Game + Sort row
        LinearLayout frow = new LinearLayout(this);
        frow.setOrientation(LinearLayout.HORIZONTAL);
        frow.setGravity(Gravity.CENTER_VERTICAL);
        gameSpinner = new Spinner(this);
        ArrayAdapter<String> ga = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, CommunityClient.GAME_TAGS);
        ga.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        gameSpinner.setAdapter(ga);
        gameSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (firstLoadDone) loadFeed();
            }
            @Override public void onNothingSelected(AdapterView<?> p) { }
        });
        frow.addView(gameSpinner, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        sortSpinner = new Spinner(this);
        ArrayAdapter<String> sa = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, SORT_LABELS);
        sa.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        sortSpinner.setAdapter(sa);
        sortSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> p, View v, int pos, long id) {
                if (firstLoadDone) loadFeed();
            }
            @Override public void onNothingSelected(AdapterView<?> p) { }
        });
        frow.addView(sortSpinner, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        root.addView(frow);

        statusText = new TextView(this);
        statusText.setTextColor(muted);
        statusText.setTextSize(11f);
        statusText.setPadding(dp(2), dp(4), dp(2), dp(6));
        root.addView(statusText);

        ScrollView sv = new ScrollView(this);
        listContainer = new LinearLayout(this);
        listContainer.setOrientation(LinearLayout.VERTICAL);
        sv.addView(listContainer);
        root.addView(sv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        setContentView(root);
        updateAuthUi();
        firstLoadDone = true;
        loadFeed();
    }

    @Override
    protected void onResume() {
        super.onResume();
        activeInstance = this;
        updateAuthUi();
    }

    @Override
    protected void onDestroy() {
        if (activeInstance == this) activeInstance = null;
        super.onDestroy();
    }

    public void updateAuthUi() {
        if (userLabel == null || btnAuth == null) return;
        if (CommunityClient.isSignedIn(this)) {
            userLabel.setText("Signed in: " + CommunityClient.getDisplayName(this));
            btnAuth.setText("Sign Out");
        } else {
            userLabel.setText("Long-press any layout to share");
            btnAuth.setText("Sign in with Google");
        }
    }

    private Button makeButton(String text, int bg, int fg) {
        Button b = new Button(this);
        b.setText(text);
        b.setBackgroundColor(bg);
        b.setTextColor(fg);
        b.setTextSize(12f);
        b.setPadding(dp(10), dp(5), dp(10), dp(5));
        return b;
    }

    public void loadFeed() {
        if (statusText == null || listContainer == null) return;
        statusText.setText("Loading community layouts...");
        String game = CommunityClient.GAME_TAGS[Math.max(0, gameSpinner.getSelectedItemPosition())];
        String sort = SORT_KEYS[Math.max(0, sortSpinner.getSelectedItemPosition())];
        String search = searchInput.getText().toString();
        CommunityClient.fetchFeed(this, game, sort, search, new CommunityClient.FeedCallback() {
            @Override
            public void onResult(List<JSONObject> rows, Set<String> myLikes, String error) {
                if (isFinishing()) return;
                if (error != null) {
                    statusText.setText("Error: " + error);
                    return;
                }
                renderRows(rows, myLikes);
            }
        });
    }

    private void renderRows(List<JSONObject> rows, final Set<String> myLikes) {
        listContainer.removeAllViews();
        statusText.setText(rows.size() + " layout" + (rows.size() == 1 ? "" : "s") + " found · Long-press any local layout to share");
        int fg = AppTheme.text(whiteTheme);
        int bg = AppTheme.bg(whiteTheme);
        int muted = AppTheme.textMuted(whiteTheme);
        int cardBg = AppTheme.card(whiteTheme);
        int accentBg = AppTheme.accent(whiteTheme);
        int onAccent = AppTheme.onAccent(whiteTheme);

        if (rows.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText("No community layouts yet!\n\nGo to Joystick / Mouse / Slideshow and long-press a custom layout -> 'Share to Community'.");
            empty.setTextColor(muted);
            empty.setPadding(dp(8), dp(20), dp(8), dp(20));
            listContainer.addView(empty);
            return;
        }

        final String myUid = CommunityClient.getUserId(this);
        final boolean signedIn = CommunityClient.isSignedIn(this);

        for (final JSONObject row : rows) {
            final String lid = row.optString("id", "");
            final boolean isMine = signedIn && myUid.equals(row.optString("author_id", ""));
            final boolean liked = myLikes.contains(lid);

            LinearLayout card = new LinearLayout(this);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setBackgroundColor(cardBg);
            card.setPadding(dp(12), dp(10), dp(12), dp(10));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.bottomMargin = dp(8);

            LinearLayout topRow = new LinearLayout(this);
            topRow.setOrientation(LinearLayout.HORIZONTAL);
            topRow.setGravity(android.view.Gravity.CENTER_VERTICAL);

            JSONObject payloadObj = row.optJSONObject("payload");
            LayoutPreviewView preview = new LayoutPreviewView(this, payloadObj, whiteTheme);
            LinearLayout.LayoutParams pvp = new LinearLayout.LayoutParams(dp(112), dp(66));
            pvp.rightMargin = dp(10);
            topRow.addView(preview, pvp);

            LinearLayout infoCol = new LinearLayout(this);
            infoCol.setOrientation(LinearLayout.VERTICAL);

            TextView name = new TextView(this);
            name.setText(row.optString("name", "Untitled"));
            name.setTextColor(fg);
            name.setTextSize(15f);
            name.setTypeface(name.getTypeface(), android.graphics.Typeface.BOLD);
            infoCol.addView(name);

            TextView meta = new TextView(this);
            meta.setText(row.optString("game_tag", "Other")
                    + " · " + (row.optBoolean("horizontal", true) ? "Landscape" : "Portrait")
                    + " · by " + row.optString("author_name", "Player")
                    + " · ♥ " + row.optInt("likes_count", 0)
                    + " ↓ " + row.optInt("downloads", 0));
            meta.setTextColor(muted);
            meta.setTextSize(11f);
            infoCol.addView(meta);

            String d = row.optString("description", "").trim();
            if (d.length() > 0) {
                TextView desc = new TextView(this);
                desc.setText(d);
                desc.setTextColor(fg);
                desc.setTextSize(12f);
                desc.setPadding(0, dp(3), 0, 0);
                infoCol.addView(desc);
            }

            topRow.addView(infoCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
            LinearLayout.LayoutParams trp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            trp.bottomMargin = dp(8);
            card.addView(topRow, trp);

            LinearLayout acts = new LinearLayout(this);
            acts.setOrientation(LinearLayout.HORIZONTAL);
            Button btnInst = makeButton("Install", accentBg, onAccent);
            btnInst.setOnClickListener(new OnClickListener() {
                @Override public void onClick(View v) { installLayout(row); }
            });
            acts.addView(btnInst, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.3f));

            Button btnLike = makeButton(liked ? "♥ Liked" : "♡ Like", AppTheme.inputBg(whiteTheme), fg);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp.leftMargin = dp(6);
            btnLike.setOnClickListener(new OnClickListener() {
                @Override public void onClick(View v) {
                    if (!signedIn) {
                        Toast.makeText(CommunityActivity.this, "Sign in with Google to like layouts.", Toast.LENGTH_SHORT).show();
                        return;
                    }
                    CommunityClient.toggleLike(CommunityActivity.this, lid, liked, new CommunityClient.SimpleCallback() {
                        @Override public void onResult(boolean ok, String msg) {
                            if (ok) loadFeed();
                            else Toast.makeText(CommunityActivity.this, msg, Toast.LENGTH_SHORT).show();
                        }
                    });
                }
            });
            acts.addView(btnLike, lp);

            if (isMine) {
                Button btnDel = makeButton("Delete", AppTheme.inputBg(whiteTheme), Color.parseColor("#c94a4a"));
                LinearLayout.LayoutParams dpLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 0.9f);
                dpLp.leftMargin = dp(6);
                btnDel.setOnClickListener(new OnClickListener() {
                    @Override public void onClick(View v) {
                        new AlertDialog.Builder(CommunityActivity.this)
                                .setTitle("Delete Layout")
                                .setMessage("Delete '" + row.optString("name") + "' from Community?")
                                .setPositiveButton("Delete", new DialogInterface.OnClickListener() {
                                    @Override public void onClick(DialogInterface dialog, int which) {
                                        CommunityClient.deleteLayout(CommunityActivity.this, lid, new CommunityClient.SimpleCallback() {
                                            @Override public void onResult(boolean ok, String msg) {
                                                if (ok) loadFeed();
                                                else Toast.makeText(CommunityActivity.this, msg, Toast.LENGTH_SHORT).show();
                                            }
                                        });
                                    }
                                })
                                .setNegativeButton("Cancel", null)
                                .show();
                    }
                });
                acts.addView(btnDel, dpLp);
            } else if (signedIn) {
                Button btnRep = makeButton("Report", AppTheme.inputBg(whiteTheme), muted);
                LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 0.9f);
                rp.leftMargin = dp(6);
                btnRep.setOnClickListener(new OnClickListener() {
                    @Override public void onClick(View v) {
                        final EditText in = new EditText(CommunityActivity.this);
                        in.setHint("Reason...");
                        new AlertDialog.Builder(CommunityActivity.this)
                                .setTitle("Report Layout")
                                .setView(in)
                                .setPositiveButton("Submit", new DialogInterface.OnClickListener() {
                                    @Override public void onClick(DialogInterface dialog, int which) {
                                        String r = in.getText().toString().trim();
                                        if (r.length() < 3) return;
                                        CommunityClient.reportLayout(CommunityActivity.this, lid, r, new CommunityClient.SimpleCallback() {
                                            @Override public void onResult(boolean ok, String msg) {
                                                Toast.makeText(CommunityActivity.this, msg, Toast.LENGTH_SHORT).show();
                                            }
                                        });
                                    }
                                })
                                .setNegativeButton("Cancel", null)
                                .show();
                    }
                });
                acts.addView(btnRep, rp);
            }

            card.addView(acts);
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
            byte[] bytes = payload.toString(2).getBytes("UTF-8");
            if (bytes.length > CommunityClient.MAX_LAYOUT_BYTES) {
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

            String lid = row.optString("id", "");
            if (lid.length() > 0) CommunityClient.incrementDownloadsAsync(this, lid);
            Toast.makeText(this, "Installed '" + row.optString("name") + "'! Check your Joystick/Mouse/Slideshow tab.", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            Toast.makeText(this, "Install failed: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }
}

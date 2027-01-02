/*  This file is part of DroidPad.
 *
 *  DroidPad is free software: you can redistribute it and/or modify
 *  it under the terms of the GNU General Public License as published by
 *  the Free Software Foundation, either version 3 of the License, or
 *  (at your option) any later version.
 *
 *  DroidPad is distributed in the hope that it will be useful,
 *  but WITHOUT ANY WARRANTY; without even the implied warranty of
 *  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 *  GNU General Public License for more details.
 *
 *  You should have received a copy of the GNU General Public License
 *  along with DroidPad.  If not, see <http://www.gnu.org/licenses/>.
 */

package uk.digitalsquid.droidpad;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

import org.json.JSONObject;

import uk.digitalsquid.droidpad.Pairing.DevicePair;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.layout.Scanner;
import android.annotation.TargetApi;
import android.app.AlertDialog.Builder;
import android.app.Dialog;
import android.app.TabActivity;
import android.content.ActivityNotFoundException;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.preference.PreferenceManager;
import android.provider.Settings;
import android.util.Log;
import android.view.LayoutInflater;
import android.view.GestureDetector;
import android.view.Menu;
import android.view.MenuInflater;
import android.view.MenuItem;
import android.view.MotionEvent;
import android.view.View;
import android.view.View.OnClickListener;
import android.view.ViewGroup;
import android.widget.AdapterView;
import android.widget.AdapterView.OnItemClickListener;
import android.widget.AdapterView.OnItemLongClickListener;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.ListView;
import android.widget.TabHost;
import android.widget.TabHost.TabSpec;
import android.widget.TextView;
import android.widget.Toast;

import com.google.zxing.integration.android.IntentIntegrator;
import com.google.zxing.integration.android.IntentResult;

/**
 * This is the new, much improved main UI for DroidPad.
 * @author william
 *
 */
@SuppressWarnings("deprecation")
public class DroidPad extends TabActivity implements OnClickListener, OnItemClickListener, OnItemLongClickListener, LogTag {
	
	TabHost tabHost;
	private boolean appliedWhiteTheme = false;
	private String appliedThemeId = AppTheme.THEME_SOFT_DARK;
	
	// Global state, for getting layouts. In the future, these could also be user defined.
	App app;

	@Override
	public void onCreate(Bundle savedInstanceState) {
		appliedThemeId = AppTheme.getThemeId(this);
		appliedWhiteTheme = AppTheme.isWhite(this);
		if (Build.VERSION.SDK_INT >= 11) {
			setTheme(appliedWhiteTheme ? android.R.style.Theme_Holo_Light : android.R.style.Theme_Holo);
		}
		super.onCreate(savedInstanceState);
		app = (App) getApplication();
		setContentView(R.layout.main2);
		getWindow().getDecorView().setBackgroundColor(AppTheme.bg(appliedWhiteTheme));
		EdgeToEdgeHelper.apply(this, AppTheme.bg(appliedWhiteTheme), appliedWhiteTheme);
        findViewById(R.id.mainRootFrame).setBackgroundColor(AppTheme.bg(appliedWhiteTheme));
		// tabHost = (TabHost) findViewById(android.R.id.tabhost);
		tabHost = getTabHost();
		
		app.rescanFiles();
		
		// set up tabs
		TabSpec spec;
		spec = tabHost.newTabSpec("connectTab");
		spec.setIndicator("Connect", getResources().getDrawable(R.drawable.ic_tab_js));
		spec.setContent(new Intent(this, ConnectActivity.class));
		tabHost.addTab(spec);

		spec = tabHost.newTabSpec("jsTab");
		spec.setIndicator(
				"Pad",
				getResources().getDrawable(R.drawable.ic_tab_js));
		spec.setContent(R.id.jsTab);
		tabHost.addTab(spec);
		
		// Also create the list adapter for each tab.
		jsList = (ListView) findViewById(R.id.jsList);
		jsModes = new ModeListAdapter(app.getLayouts(ModeSpec.LAYOUTS_JS));
		jsList.setAdapter(jsModes);
		jsList.setOnItemClickListener(this);
		jsList.setOnItemLongClickListener(this);
		
		spec = tabHost.newTabSpec("mouseTab");
		spec.setIndicator(
				getResources().getString(R.string.mouse),
				getResources().getDrawable(R.drawable.ic_tab_mouse));
		spec.setContent(R.id.mouseTab);
		tabHost.addTab(spec);
		
		mouseList = (ListView) findViewById(R.id.mouseList);
		mouseModes = new ModeListAdapter(app.getLayouts(ModeSpec.LAYOUTS_MOUSE));
		mouseList.setAdapter(mouseModes);
		mouseList.setOnItemClickListener(this);
		mouseList.setOnItemLongClickListener(this);
		
		spec = tabHost.newTabSpec("slideTab");
		spec.setIndicator(
				"Slide",
				getResources().getDrawable(R.drawable.ic_tab_slide));
		spec.setContent(R.id.slideTab);
		tabHost.addTab(spec);
		
		slideList = (ListView) findViewById(R.id.slideList);
		slideModes = new ModeListAdapter(app.getLayouts(ModeSpec.LAYOUTS_SLIDE));
		slideList.setAdapter(slideModes);
		slideList.setOnItemClickListener(this);
		slideList.setOnItemLongClickListener(this);

		spec = tabHost.newTabSpec("micTab");
		spec.setIndicator("Mic", getResources().getDrawable(R.drawable.ic_tab_js));
		spec.setContent(new Intent(this, MicActivity.class));
		tabHost.addTab(spec);

		spec = tabHost.newTabSpec("camTab");
		spec.setIndicator("Cam", getResources().getDrawable(R.drawable.ic_tab_js));
		spec.setContent(new Intent(this, CamActivity.class));
		tabHost.addTab(spec);

		spec = tabHost.newTabSpec("communityTab");
		spec.setIndicator("Hub", getResources().getDrawable(R.drawable.ic_tab_js));
		spec.setContent(new Intent(this, CommunityActivity.class));
		tabHost.addTab(spec);

		spec = tabHost.newTabSpec("speakerTab");
        spec.setIndicator("Speaker", getResources().getDrawable(R.drawable.ic_tab_js));
        spec.setContent(new Intent(this, SpeakerActivity.class));
        tabHost.addTab(spec);

        spec = tabHost.newTabSpec("keyboardTab");
        spec.setIndicator("Keyboard", getResources().getDrawable(R.drawable.ic_tab_js));
        spec.setContent(new Intent(this, KeyboardActivity.class));
        tabHost.addTab(spec);

        tabHost.setOnTabChangedListener(new TabHost.OnTabChangeListener() {
			@Override
			public void onTabChanged(String tabId) {
				if (!"keyboardTab".equals(tabId) && !"speakerTab".equals(tabId) && !"communityTab".equals(tabId) && !"micTab".equals(tabId) && !"camTab".equals(tabId) && !"connectTab".equals(tabId)) {
					rescanAndRefreshLists();
				}
				updateBottomAndDrawerSelection(tabId);
				if (!suppressAutoTabAnim) {
					int newBarPos = barPosOfTag(tabId);
					int dir;
					if (newBarPos >= 0 && lastBarPos >= 0) {
						dir = newBarPos >= lastBarPos ? 1 : -1;
					} else {
						dir = newBarPos < 0 ? 1 : -1;
					}
					lastBarPos = newBarPos;
					lastTabIndex = tabHost.getCurrentTab();
					int w = (tabHost.getTabContentView() != null && tabHost.getTabContentView().getWidth() > 0)
							? tabHost.getTabContentView().getWidth()
							: getResources().getDisplayMetrics().widthPixels;
					boolean wasShown = isLayoutMakerBtnShown();
					boolean shouldShow = shouldShowLayoutMakerBtn(tabId);
					animateLayoutMakerBtn(wasShown, shouldShow, dir, w, 220L, new android.view.animation.DecelerateInterpolator(2.2f), 0f);
					if (Build.VERSION.SDK_INT >= 12) {
						View nv = tabHost.getCurrentView();
						if (nv != null && w > 0) {
							nv.animate().cancel();
							nv.setTranslationX(dir * w * 0.28f);
							nv.setAlpha(0.65f);
							nv.animate()
									.translationX(0f)
									.alpha(1f)
									.setDuration(220L)
									.setInterpolator(new android.view.animation.DecelerateInterpolator(2.2f))
									.start();
						}
					}
				}
			}
		});

		// Make all 6 tabs crisp single-line labels with zero wrapping!
		try {
			android.widget.TabWidget tw = tabHost.getTabWidget();
			int padH = Math.round(1 * getResources().getDisplayMetrics().density);
			for (int i = 0; i < tw.getChildCount(); i++) {
				View tvWrap = tw.getChildTabViewAt(i);
				tvWrap.setPadding(padH, tvWrap.getPaddingTop(), padH, tvWrap.getPaddingBottom());
				TextView tv = (TextView) tvWrap.findViewById(android.R.id.title);
				if (tv != null) {
					tv.setSingleLine(true);
					tv.setTextSize(8.5f);
					tv.setPadding(0, 0, 0, 0);
				}
			}
		} catch (Exception ignored) { }

		View layoutMakerBtn = findViewById(R.id.openLayoutMakerBtn);
		if (layoutMakerBtn != null) {
			layoutMakerBtn.setOnClickListener(this);
			if (Build.VERSION.SDK_INT>=21) {
                layoutMakerBtn.setBackgroundTintList(null);
                layoutMakerBtn.setStateListAnimator(null);
                layoutMakerBtn.setElevation(0f);
            }
            layoutMakerBtn.setBackgroundColor(appliedWhiteTheme ? 0xff163250 : 0xff243955);
			if (layoutMakerBtn instanceof TextView) {
				((TextView) layoutMakerBtn).setTextColor(0xffffffff);
			}
			updateLayoutMakerBtnVisibility(tabHost != null ? tabHost.getCurrentTabTag() : "jsTab");
		}

		setupBottomBarAndDrawer();
		updateBottomAndDrawerSelection(tabHost != null ? tabHost.getCurrentTabTag() : "connectTab");

		// Auto-check GitHub Releases once per launch (works over Wi-Fi/mobile data, no ADB needed!)
		AppUpdater.check(this, false);
		
		setupTabSwipeGesture();

		// Handle Google Sign-In OAuth 2.0 PKCE redirect (fastroller://auth?code=...)
		handleAuthIntent(getIntent());
		// Handle PC smart QR Wi-Fi connect deep-link (fastroller://connect?host=...&slot=...)
		handleConnectIntent(getIntent());

		if(getIntent().getData() != null) {
			Uri uri = getIntent().getData();
			Log.i(TAG, "Received data with URI:");
			Log.i(TAG, "Host="+uri.getHost());
			if("droidpad-pair.digitalsquid.co.uk".equals(uri.getHost())) {
				// Correct URI, so add new pairing
				try {
					String computerId = uri.getQueryParameter("computerId");
					String computerName = uri.getQueryParameter("computerName");
					String deviceId = uri.getQueryParameter("deviceId");
					String psk = uri.getQueryParameter("psk");
					
					DevicePair newPair = app.getPairingEngine().pairNewDevice(computerId, computerName, deviceId, psk);
					tmpDeviceName = newPair.getComputerName();
					showDialog(DIALOG_PAIRSUCCESS);
				} catch(UnsupportedOperationException e) {
					Log.w(TAG, "Failed to decode device pair URI", e);
					showDialog(DIALOG_PAIRFAILED);
				} catch (IllegalArgumentException e) {
					Log.e(TAG, "Failed to decode barcode content", e);
					showDialog(DIALOG_PAIRFAILED);
				} catch (IOException e) {
					Log.e(TAG, "Failed to save new pairing content to DB", e);
					// TODO: Show a different dialog?
					showDialog(DIALOG_PAIRFAILED);
				}
			}
		}
		
		SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(app);
		if(prefs.getInt("firstTime", 1) == 1) {
			prefs.edit().putInt("firstTime", 0).commit();
		}
	}
	
	static final int DIALOG_UPGRADE = 1;
	static final int DIALOG_PAIRFAILED = 2;
	static final int DIALOG_PAIRSUCCESS = 3;
	static final int DIALOG_EDITLAYOUT = 4;
	
	@Override
	public Dialog onCreateDialog(int id) {
		Builder builder = new Builder(this);
		switch(id) {
		case DIALOG_UPGRADE: // Temp dialog to show new version needs to be dl'd
			builder.setTitle(R.string.app_name);
			builder.setMessage(R.string.welcome);
			builder.setPositiveButton(android.R.string.ok, new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
				}
			});
			return builder.create();
		case DIALOG_PAIRSUCCESS:
			builder.setTitle(R.string.pairsuccesstitle);
			builder.setMessage(getResources().getString(R.string.pairsuccessdescription, tmpDeviceName));
			builder.setPositiveButton(android.R.string.ok, new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
				}
			});
			return builder.create();
		case DIALOG_PAIRFAILED:
			builder.setTitle(R.string.pairfailedtitle);
			builder.setMessage(R.string.pairfaileddescription);
			builder.setPositiveButton(android.R.string.ok, new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
				}
			});
			return builder.create();
		case DIALOG_EDITLAYOUT:
			builder.setTitle(R.string.editlayouttitle);
			builder.setMessage(R.string.editlayoutdescription);
			builder.setPositiveButton(android.R.string.ok, new DialogInterface.OnClickListener() {
				@Override
				public void onClick(DialogInterface dialog, int which) {
					dialog.dismiss();
				}
			});
			return builder.create();
		}
		return null;
	}
	
	@Override
	public void onClick(View v) {
		if (v.getId() == R.id.openLayoutMakerBtn) {
			startActivity(new Intent(this, LayoutEditorActivity.class));
		}
	}
	
	private boolean shouldShowLayoutMakerBtn(String tabId) {
		return "jsTab".equals(tabId) || "communityTab".equals(tabId);
	}

	private boolean isLayoutMakerBtnShown() {
		View layoutMakerBtn = findViewById(R.id.openLayoutMakerBtn);
		return layoutMakerBtn != null && layoutMakerBtn.getVisibility() == View.VISIBLE;
	}

	private void updateLayoutMakerBtnVisibility(String tabId) {
		View layoutMakerBtn = findViewById(R.id.openLayoutMakerBtn);
		if (layoutMakerBtn == null) return;
		if (Build.VERSION.SDK_INT >= 12) {
			layoutMakerBtn.animate().setListener(null).cancel();
			layoutMakerBtn.setTranslationX(0f);
		}
		layoutMakerBtn.setVisibility(shouldShowLayoutMakerBtn(tabId) ? View.VISIBLE : View.GONE);
	}

	private void animateLayoutMakerBtn(boolean wasShown, boolean shouldShow, int dir, int w, long durMs, android.view.animation.Interpolator interp, float startOffsetPx) {
		final View btn = findViewById(R.id.openLayoutMakerBtn);
		if (btn == null) return;
		if (Build.VERSION.SDK_INT < 12) {
			btn.setVisibility(shouldShow ? View.VISIBLE : View.GONE);
			return;
		}
		btn.animate().setListener(null).cancel();
		if (wasShown && !shouldShow) {
			btn.setVisibility(View.VISIBLE);
			btn.setTranslationX(startOffsetPx);
			final int myToken = swipeAnimToken;
			btn.animate()
					.translationX(-dir * w)
					.setDuration(durMs)
					.setInterpolator(interp)
					.setListener(new android.animation.AnimatorListenerAdapter() {
						@Override
						public void onAnimationEnd(android.animation.Animator animation) {
							if (myToken != swipeAnimToken) return;
							btn.setVisibility(View.GONE);
							btn.setTranslationX(0f);
						}
					})
					.start();
		} else if (!wasShown && shouldShow) {
			float inStart = Math.abs(startOffsetPx) < 1f ? (dir * w) : (startOffsetPx + dir * w);
			btn.setVisibility(View.VISIBLE);
			btn.setTranslationX(inStart);
			btn.animate()
					.translationX(0f)
					.setDuration(durMs)
					.setInterpolator(interp)
					.start();
		} else if (shouldShow) {
			btn.setVisibility(View.VISIBLE);
			btn.setTranslationX(0f);
		} else {
			btn.setVisibility(View.GONE);
			btn.setTranslationX(0f);
		}
	}

	private int lastTabIndex = 0;
	private int lastBarPos = 0;
	private boolean suppressAutoTabAnim = false;

	private void setupTabSwipeGesture() {
		final android.view.ViewConfiguration vc = android.view.ViewConfiguration.get(this);
		swipeTouchSlop = vc.getScaledTouchSlop();
		final float density = getResources().getDisplayMetrics().density;
		swipeMinVelPx = 110f * density; // Snappy response for quick short flicks!
		swipeMinFlingDistPx = 18f * density;
		lastTabIndex = tabHost != null ? tabHost.getCurrentTab() : 0;
		tabSwipeDetector = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
			@Override
			public boolean onFling(MotionEvent e1, MotionEvent e2, float velocityX, float velocityY) {
				if (e1 == null || e2 == null || tabHost == null) return false;
				float dx = e2.getX() - e1.getX();
				float dy = e2.getY() - e1.getY();
				if (Math.abs(dx) < swipeMinFlingDistPx || Math.abs(velocityX) < swipeMinVelPx) return false;
				if (Math.abs(dx) <= Math.abs(dy) * 1.25f) return false;
				lastFlingVelX = velocityX;
				lastFlingDx = dx;
				return false; // Let ACTION_UP run the synchronized Push slide animation
			}
		});
	}

	private GestureDetector tabSwipeDetector;
	private float swipeDownX = 0f, swipeDownY = 0f, swipeLastDx = 0f, lastFlingVelX = 0f, lastFlingDx = 0f;
	private float swipeTouchSlop = 16f, swipeMinVelPx = 300f, swipeMinFlingDistPx = 48f;
	private boolean swipeDragging = false;
	private boolean swipeTracking = false;
	private boolean swipeAnimating = false;
	private int swipeAnimToken = 0;
	private android.widget.ImageView activeOutOverlay = null;
	private android.graphics.Bitmap activeOutBmp = null;
	private View activeInView = null;

	private void finishActiveTabAnim() {
		swipeAnimToken++;
		swipeAnimating = false;
		if (activeInView != null && Build.VERSION.SDK_INT >= 12) {
			try {
				activeInView.animate().setListener(null).cancel();
				activeInView.setTranslationX(0f);
				activeInView.setAlpha(1f);
			} catch (Exception ignored) { }
		}
		activeInView = null;
		if (tabHost != null) {
			updateLayoutMakerBtnVisibility(tabHost.getCurrentTabTag());
		}
		if (activeOutOverlay != null) {
			try {
				if (Build.VERSION.SDK_INT >= 12) activeOutOverlay.animate().cancel();
				android.widget.FrameLayout c = tabHost != null ? tabHost.getTabContentView() : null;
				if (c != null) c.removeView(activeOutOverlay);
			} catch (Exception ignored) { }
			activeOutOverlay = null;
		}
		if (activeOutBmp != null) {
			try {
				if (!activeOutBmp.isRecycled()) activeOutBmp.recycle();
			} catch (Exception ignored) { }
			activeOutBmp = null;
		}
	}

	private void switchTabWithPush(final int targetIdx, final float startOffsetPx, final int explicitDir) {
		if (tabHost == null) return;
		finishActiveTabAnim();
		final int curIdx = tabHost.getCurrentTab();
		final int count = tabHost.getTabWidget() != null ? tabHost.getTabWidget().getTabCount() : 7;
		if (targetIdx < 0 || targetIdx >= count || targetIdx == curIdx) return;

		final android.widget.FrameLayout container = tabHost.getTabContentView();
		final View oldView = tabHost.getCurrentView();
		final int w = (container != null && container.getWidth() > 0)
				? container.getWidth()
				: getResources().getDisplayMetrics().widthPixels;
		final int dir = explicitDir != 0 ? explicitDir : (targetIdx > curIdx ? 1 : -1); // +1 = slide left (next from RIGHT), -1 = slide right (prev from LEFT)

		// Capture lightweight 1-frame snapshot of outgoing tab for a true side-by-side PowerPoint Push
		android.graphics.Bitmap snap = null;
		if (container != null && oldView != null && Build.VERSION.SDK_INT >= 12 && w > 0 && oldView.getHeight() > 0) {
			try {
				snap = android.graphics.Bitmap.createBitmap(
						oldView.getWidth() > 0 ? oldView.getWidth() : w,
						oldView.getHeight(),
						android.graphics.Bitmap.Config.RGB_565);
				android.graphics.Canvas cv = new android.graphics.Canvas(snap);
				cv.drawColor(AppTheme.bg(appliedWhiteTheme));
				oldView.draw(cv);
			} catch (Throwable ignored) {
				snap = null;
			}
		}

		// Reset drag offset on container before switching
		if (oldView != null && Build.VERSION.SDK_INT >= 12) {
			oldView.animate().cancel();
			oldView.setTranslationX(0f);
		}
		final boolean btnWasShown = isLayoutMakerBtnShown();
		suppressAutoTabAnim = true;
		tabHost.setCurrentTab(targetIdx);
		suppressAutoTabAnim = false;
		lastTabIndex = targetIdx;
		lastBarPos = barPosOfTag(tabHost.getCurrentTabTag());
		final boolean btnShouldShow = shouldShowLayoutMakerBtn(tabHost.getCurrentTabTag());

		final View newView = tabHost.getCurrentView();
		if (container == null || newView == null || Build.VERSION.SDK_INT < 12) return;

		final android.graphics.Bitmap outBmp = snap;
		final android.widget.ImageView outOverlay;
		if (outBmp != null) {
			outOverlay = new android.widget.ImageView(this);
			outOverlay.setScaleType(android.widget.ImageView.ScaleType.FIT_XY);
			outOverlay.setImageBitmap(outBmp);
			outOverlay.setTranslationX(startOffsetPx);
			outOverlay.setAlpha(1f);
			container.addView(outOverlay, new android.widget.FrameLayout.LayoutParams(
					ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
		} else {
			outOverlay = null;
		}

		float inStart = startOffsetPx + dir * w;
		if (Math.abs(startOffsetPx) < 1f) inStart = dir * w;
		newView.animate().setListener(null).cancel();
		newView.setTranslationX(inStart);
		newView.setAlpha(0.94f);
		swipeAnimating = true;
		final int myToken = ++swipeAnimToken;
		activeOutOverlay = outOverlay;
		activeOutBmp = outBmp;
		activeInView = newView;

		final long durMs = 195L; // Crisp, snappy PowerPoint Push with zero sluggish cooldown
		final android.view.animation.DecelerateInterpolator interp = new android.view.animation.DecelerateInterpolator(2.3f);
		animateLayoutMakerBtn(btnWasShown, btnShouldShow, dir, w, durMs, interp, startOffsetPx);

		if (outOverlay != null) {
			outOverlay.animate()
					.translationX(-dir * w)
					.alpha(0.86f)
					.setDuration(durMs)
					.setInterpolator(interp)
					.start();
		}

		newView.animate()
				.translationX(0f)
				.alpha(1f)
				.setDuration(durMs)
				.setInterpolator(interp)
				.setListener(new android.animation.AnimatorListenerAdapter() {
					@Override
					public void onAnimationEnd(android.animation.Animator animation) {
						if (myToken != swipeAnimToken) return;
						finishActiveTabAnim();
					}
				})
				.start();
	}

	private boolean drawerOpen = false;
	private static final String PREF_BAR_SLOTS = "bottom_bar_slots";
	private static final String PREF_BAR_MRU = "bottom_bar_mru";
	private final List<String> barSlots = new ArrayList<String>(); // always size 3 (after permanent connectTab)
	private final List<String> barMru = new ArrayList<String>();   // index 0 = most recently used among barSlots
	private final Map<String, View[]> bottomNavItems = new LinkedHashMap<String, View[]>(); // tag -> [bar, label]
	private final Map<String, View[]> drawerNavItems = new LinkedHashMap<String, View[]>(); // tag -> [row, bar, label]
	private View moreNavBarIndicator = null;
	private TextView moreNavLabel = null;

	private static String shortLabelForTag(String tag) {
		if ("connectTab".equals(tag)) return "Connect";
		if ("jsTab".equals(tag)) return "Pad";
		if ("mouseTab".equals(tag)) return "Mouse";
		if ("slideTab".equals(tag)) return "Slide";
		if ("micTab".equals(tag)) return "Mic";
		if ("keyboardTab".equals(tag)) return "Keyboard";
		if ("speakerTab".equals(tag)) return "Speaker";
		if ("camTab".equals(tag)) return "Cam";
		if ("communityTab".equals(tag)) return "Hub";
		return tag;
	}

	private static boolean isValidNavTag(String tag) {
		return "jsTab".equals(tag) || "mouseTab".equals(tag) || "slideTab".equals(tag)
				|| "keyboardTab".equals(tag) || "speakerTab".equals(tag) || "micTab".equals(tag) || "camTab".equals(tag) || "communityTab".equals(tag);
	}

	private void loadBarState() {
		barSlots.clear();
		barMru.clear();
		SharedPreferences sp = PreferenceManager.getDefaultSharedPreferences(this);
		String savedSlots = sp.getString(PREF_BAR_SLOTS, "jsTab,mouseTab,slideTab");
		for (String s : savedSlots.split(",")) {
			String t = s.trim();
			if (isValidNavTag(t) && !barSlots.contains(t) && barSlots.size() < 3) barSlots.add(t);
		}
		for (String def : new String[] { "jsTab", "mouseTab", "slideTab" }) {
			if (!barSlots.contains(def) && barSlots.size() < 3) barSlots.add(def);
		}
		String savedMru = sp.getString(PREF_BAR_MRU, "jsTab,mouseTab,slideTab");
		for (String s : savedMru.split(",")) {
			String t = s.trim();
			if (barSlots.contains(t) && !barMru.contains(t)) barMru.add(t);
		}
		for (String t : barSlots) {
			if (!barMru.contains(t)) barMru.add(t);
		}
	}

	private void saveBarState() {
		StringBuilder sb1 = new StringBuilder();
		for (int i = 0; i < barSlots.size(); i++) {
			if (i > 0) sb1.append(',');
			sb1.append(barSlots.get(i));
		}
		StringBuilder sb2 = new StringBuilder();
		for (int i = 0; i < barMru.size(); i++) {
			if (i > 0) sb2.append(',');
			sb2.append(barMru.get(i));
		}
		PreferenceManager.getDefaultSharedPreferences(this).edit()
				.putString(PREF_BAR_SLOTS, sb1.toString())
				.putString(PREF_BAR_MRU, sb2.toString())
				.commit();
	}

	private void touchBarMru(String tag) {
		if (!isValidNavTag(tag)) return;
		boolean changed = false;
		if (barSlots.contains(tag)) {
			barMru.remove(tag);
			barMru.add(0, tag);
		} else if (barSlots.size() >= 3) {
			// Replace the least-recently-used slot in place so other buttons never jump around!
			String victim = barMru.size() > 0 ? barMru.get(barMru.size() - 1) : barSlots.get(barSlots.size() - 1);
			int idx = barSlots.indexOf(victim);
			if (idx < 0) idx = barSlots.size() - 1;
			barSlots.set(idx, tag);
			barMru.remove(victim);
			barMru.add(0, tag);
			changed = true;
		}
		saveBarState();
		if (changed) rebuildBottomBar();
	}

	private void rebuildBottomBar() {
		float d = getResources().getDisplayMetrics().density;
		int barBg = AppTheme.card(appliedWhiteTheme);
		int muted = AppTheme.textMuted(appliedWhiteTheme);
		android.widget.LinearLayout bar = (android.widget.LinearLayout) findViewById(R.id.bottomNavBar);
		if (bar == null) return;
		bar.setBackgroundColor(barBg);
		bar.removeAllViews();
		bottomNavItems.clear();

		List<String> shown = new ArrayList<String>();
		shown.add("connectTab"); // Always permanent!
		shown.addAll(barSlots);

		for (final String tag : shown) {
			android.widget.LinearLayout item = new android.widget.LinearLayout(this);
			item.setOrientation(android.widget.LinearLayout.VERTICAL);
			item.setGravity(android.view.Gravity.CENTER_HORIZONTAL);
			View ind = new View(this);
			ind.setBackgroundColor(barBg);
			item.addView(ind, new android.widget.LinearLayout.LayoutParams(
					ViewGroup.LayoutParams.MATCH_PARENT, Math.round(3 * d)));
			TextView tv = new TextView(this);
			tv.setText(shortLabelForTag(tag));
			tv.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);
			tv.setTextColor(muted);
			tv.setGravity(android.view.Gravity.CENTER);
			tv.setSingleLine(true);
			item.addView(tv, new android.widget.LinearLayout.LayoutParams(
					ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
			item.setOnClickListener(new OnClickListener() {
				@Override
				public void onClick(View v) {
					closeDrawer();
					if (tabHost != null) tabHost.setCurrentTabByTag(tag);
				}
			});
			bar.addView(item, new android.widget.LinearLayout.LayoutParams(
					0, ViewGroup.LayoutParams.MATCH_PARENT, 1f));
			bottomNavItems.put(tag, new View[] { ind, tv });
		}

		// 5th item: More / Hamburger right-drawer toggle
		android.widget.LinearLayout moreItem = new android.widget.LinearLayout(this);
		moreItem.setOrientation(android.widget.LinearLayout.VERTICAL);
		moreItem.setGravity(android.view.Gravity.CENTER_HORIZONTAL);
		moreNavBarIndicator = new View(this);
		moreNavBarIndicator.setBackgroundColor(barBg);
		moreItem.addView(moreNavBarIndicator, new android.widget.LinearLayout.LayoutParams(
				ViewGroup.LayoutParams.MATCH_PARENT, Math.round(3 * d)));
		moreNavLabel = new TextView(this);
		moreNavLabel.setText("\u2630 More");
		moreNavLabel.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);
		moreNavLabel.setTextColor(muted);
		moreNavLabel.setGravity(android.view.Gravity.CENTER);
		moreNavLabel.setSingleLine(true);
		moreItem.addView(moreNavLabel, new android.widget.LinearLayout.LayoutParams(
				ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
		moreItem.setOnClickListener(new OnClickListener() {
			@Override
			public void onClick(View v) {
				if (drawerOpen) closeDrawer();
				else openDrawer();
			}
		});
		bar.addView(moreItem, new android.widget.LinearLayout.LayoutParams(
				0, ViewGroup.LayoutParams.MATCH_PARENT, 1f));
	}

	private void setupBottomBarAndDrawer() {
		float d = getResources().getDisplayMetrics().density;
		int barBg = AppTheme.card(appliedWhiteTheme);
		int divCol = AppTheme.border(appliedWhiteTheme);
		int drawerBg = AppTheme.bg(appliedWhiteTheme);
		int fg = AppTheme.text(appliedWhiteTheme);
		int muted = AppTheme.textMuted(appliedWhiteTheme);

		loadBarState();

		View divider = findViewById(R.id.bottomNavDivider);
		if (divider != null) divider.setBackgroundColor(divCol);

		rebuildBottomBar();

		// Backdrop tap closes drawer
		View backdrop = findViewById(R.id.drawerBackdrop);
		if (backdrop != null) {
			backdrop.setOnClickListener(new OnClickListener() {
				@Override
				public void onClick(View v) {
					closeDrawer();
				}
			});
		}

		// Populate grouped vertical right slide-out drawer (mirrors PC left sidebar!)
		View drawerScroll = findViewById(R.id.navDrawer);
		if (drawerScroll != null) drawerScroll.setBackgroundColor(drawerBg);
		android.widget.LinearLayout dc = (android.widget.LinearLayout) findViewById(R.id.navDrawerContent);
		if (dc != null) {
			dc.removeAllViews();
			drawerNavItems.clear();

			android.widget.LinearLayout hdr = new android.widget.LinearLayout(this);
			hdr.setOrientation(android.widget.LinearLayout.VERTICAL);
			hdr.setBackgroundColor(barBg);
			hdr.setPadding(Math.round(18 * d), Math.round(28 * d), Math.round(18 * d), Math.round(16 * d));
			TextView brand = new TextView(this);
			brand.setText("Fastroller");
			brand.setTextColor(fg);
			brand.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 20);
			brand.setTypeface(null, android.graphics.Typeface.BOLD);
			hdr.addView(brand);
			TextView ver = new TextView(this);
			ver.setText("v" + AppUpdater.getCurrentVersionName(this));
			ver.setTextColor(muted);
			ver.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 12);
			hdr.addView(ver);
			dc.addView(hdr, new android.widget.LinearLayout.LayoutParams(
					ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

			// Standalone global Connection row (separate from PLAY!)
			addDrawerRow(dc, "connectTab", "Connection (USB / Wi-Fi)", d, fg, Math.round(6 * d));
			View sep = new View(this);
			sep.setBackgroundColor(divCol);
			android.widget.LinearLayout.LayoutParams sepLp = new android.widget.LinearLayout.LayoutParams(
					ViewGroup.LayoutParams.MATCH_PARENT, Math.max(1, Math.round(1 * d)));
			sepLp.leftMargin = Math.round(16 * d);
			sepLp.rightMargin = Math.round(16 * d);
			sepLp.topMargin = Math.round(6 * d);
			sepLp.bottomMargin = Math.round(2 * d);
			dc.addView(sep, sepLp);

			addDrawerSection(dc, "PLAY", new String[][] {
				{ "jsTab", "Gamepad / Wheel" },
				{ "mouseTab", "Mouse / Trackpad" },
				{ "keyboardTab", "Keyboard" },
				{ "communityTab", "Community Hub" },
			}, d, muted, fg);

			addDrawerSection(dc, "PRESENT", new String[][] {
				{ "slideTab", "Slideshow & Laser" },
			}, d, muted, fg);

			addDrawerSection(dc, "MEDIA", new String[][] {
				{ "micTab", "Microphone" },
				{ "camTab", "Camera & Photo" },
				{ "speakerTab", "PC Speaker" },
			}, d, muted, fg);

			// App settings link
			TextView secApp = new TextView(this);
			secApp.setText("APP");
			secApp.setTextColor(muted);
			secApp.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 11);
			secApp.setTypeface(null, android.graphics.Typeface.BOLD);
			secApp.setPadding(Math.round(18 * d), Math.round(16 * d), Math.round(18 * d), Math.round(6 * d));
			dc.addView(secApp);

			TextView settingsRow = new TextView(this);
			settingsRow.setText("Settings & Themes");
			settingsRow.setTextColor(appliedWhiteTheme ? 0xff101820 : 0xffffffff);
            settingsRow.setBackgroundColor(appliedWhiteTheme ? 0xffd5e4f3 : 0xff253750);
            settingsRow.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
			settingsRow.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 15);
			settingsRow.setPadding(Math.round(18 * d), Math.round(12 * d), Math.round(18 * d), Math.round(12 * d));
			settingsRow.setOnClickListener(new OnClickListener() {
				@Override
				public void onClick(View v) {
					closeDrawer();
					startActivity(new Intent(DroidPad.this, SettingsMenu.class));
				}
			});
			dc.addView(settingsRow, new android.widget.LinearLayout.LayoutParams(
					ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
		}
	}

	private void addDrawerRow(android.widget.LinearLayout dc, final String tag, String label, float d, int fg, int topMargin) {
		android.widget.LinearLayout row = new android.widget.LinearLayout(this);
		row.setOrientation(android.widget.LinearLayout.HORIZONTAL);
		row.setGravity(android.view.Gravity.CENTER_VERTICAL);
		TextView tv = new TextView(this);
		tv.setText(label);
		tv.setTextColor(fg);
		tv.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 15);
		tv.setPadding(Math.round(18 * d), Math.round(11 * d), Math.round(14 * d), Math.round(11 * d));
		row.addView(tv, new android.widget.LinearLayout.LayoutParams(
				0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
		View ind = new View(this);
		row.addView(ind, new android.widget.LinearLayout.LayoutParams(
				Math.round(4 * d), Math.round(44 * d)));
		row.setOnClickListener(new OnClickListener() {
			@Override
			public void onClick(View v) {
				closeDrawer();
				if (tabHost != null) tabHost.setCurrentTabByTag(tag);
			}
		});
		android.widget.LinearLayout.LayoutParams lp = new android.widget.LinearLayout.LayoutParams(
				ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
		lp.topMargin = topMargin;
		dc.addView(row, lp);
		drawerNavItems.put(tag, new View[] { row, ind, tv });
	}

	private void addDrawerSection(android.widget.LinearLayout dc, String title, String[][] items, float d, int muted, int fg) {
		TextView sec = new TextView(this);
		sec.setText(title);
		sec.setTextColor(muted);
		sec.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 11);
		sec.setTypeface(null, android.graphics.Typeface.BOLD);
		sec.setPadding(Math.round(18 * d), Math.round(14 * d), Math.round(18 * d), Math.round(6 * d));
		dc.addView(sec);

		for (final String[] entry : items) {
			addDrawerRow(dc, entry[0], entry[1], d, fg, 0);
		}
	}

	private void updateBottomAndDrawerSelection(String activeTag) {
		if (!barSlots.isEmpty()) {
			touchBarMru(activeTag);
		}
		int acc = AppTheme.accent(appliedWhiteTheme);
		int onAcc = AppTheme.onAccent(appliedWhiteTheme);
		int barBg = AppTheme.card(appliedWhiteTheme);
		int drawerBg = AppTheme.bg(appliedWhiteTheme);
		int fg = AppTheme.text(appliedWhiteTheme);
		int muted = AppTheme.textMuted(appliedWhiteTheme);

		boolean inTop4 = bottomNavItems.containsKey(activeTag);
		for (Map.Entry<String, View[]> e : bottomNavItems.entrySet()) {
			boolean sel = e.getKey().equals(activeTag);
			e.getValue()[0].setBackgroundColor(sel ? fg : barBg);
			TextView tv = (TextView) e.getValue()[1];
			tv.setTextColor(sel ? fg : muted);
			tv.setTypeface(null, sel ? android.graphics.Typeface.BOLD : android.graphics.Typeface.NORMAL);
		}
		if (moreNavBarIndicator != null && moreNavLabel != null) {
			moreNavBarIndicator.setBackgroundColor(!inTop4 ? fg : barBg);
			moreNavLabel.setTextColor(!inTop4 ? fg : muted);
			moreNavLabel.setTypeface(null, !inTop4 ? android.graphics.Typeface.BOLD : android.graphics.Typeface.NORMAL);
		}
		for (Map.Entry<String, View[]> e : drawerNavItems.entrySet()) {
			boolean sel = e.getKey().equals(activeTag);
			e.getValue()[0].setBackgroundColor(sel ? acc : drawerBg);
			e.getValue()[1].setBackgroundColor(sel ? onAcc : drawerBg);
			TextView tv = (TextView) e.getValue()[2];
			tv.setTextColor(sel ? onAcc : fg);
			tv.setTypeface(null, sel ? android.graphics.Typeface.BOLD : android.graphics.Typeface.NORMAL);
		}
	}

	private void openDrawer() {
		if (drawerOpen) return;
		drawerOpen = true;
		final View backdrop = findViewById(R.id.drawerBackdrop);
		final View drawer = findViewById(R.id.navDrawer);
		if (backdrop != null) {
			backdrop.setVisibility(View.VISIBLE);
			if (Build.VERSION.SDK_INT >= 12) {
				backdrop.animate().setListener(null).cancel();
				backdrop.setAlpha(0f);
				backdrop.animate().alpha(1f).setDuration(200L).start();
			}
		}
		if (drawer != null) {
			final float fallbackW = Math.round(260 * getResources().getDisplayMetrics().density);
			if (Build.VERSION.SDK_INT >= 12) {
				drawer.animate().setListener(null).cancel();
				drawer.setTranslationX(drawer.getWidth() > 0 ? drawer.getWidth() : fallbackW);
				drawer.setVisibility(View.VISIBLE);
				drawer.post(new Runnable() {
					@Override
					public void run() {
						if (!drawerOpen) return;
						float w = drawer.getWidth() > 0 ? drawer.getWidth() : fallbackW;
						drawer.setTranslationX(w);
						drawer.animate().translationX(0f).setDuration(220L)
								.setInterpolator(new android.view.animation.DecelerateInterpolator(2.2f)).start();
					}
				});
			} else {
				drawer.setVisibility(View.VISIBLE);
			}
		}
	}

	private void closeDrawer() {
		if (!drawerOpen) return;
		drawerOpen = false;
		final View backdrop = findViewById(R.id.drawerBackdrop);
		final View drawer = findViewById(R.id.navDrawer);
		if (backdrop != null) {
			if (Build.VERSION.SDK_INT >= 12) {
				backdrop.animate().setListener(null).cancel();
				backdrop.animate().alpha(0f).setDuration(180L).setListener(new android.animation.AnimatorListenerAdapter() {
					@Override public void onAnimationEnd(android.animation.Animator animation) {
						if (!drawerOpen) backdrop.setVisibility(View.GONE);
					}
				}).start();
			} else {
				backdrop.setVisibility(View.GONE);
			}
		}
		if (drawer != null) {
			if (Build.VERSION.SDK_INT >= 12) {
				drawer.animate().setListener(null).cancel();
				float w = drawer.getWidth() > 0 ? drawer.getWidth() : Math.round(260 * getResources().getDisplayMetrics().density);
				drawer.animate().translationX(w).setDuration(190L)
						.setInterpolator(new android.view.animation.AccelerateInterpolator(1.5f))
						.setListener(new android.animation.AnimatorListenerAdapter() {
							@Override public void onAnimationEnd(android.animation.Animator animation) {
								if (!drawerOpen) drawer.setVisibility(View.GONE);
							}
						}).start();
			} else {
				drawer.setVisibility(View.GONE);
			}
		}
	}

	@Override
	public void onBackPressed() {
		if (drawerOpen) {
			closeDrawer();
			return;
		}
		super.onBackPressed();
	}

	private int barPosOfTag(String tag) {
		if ("connectTab".equals(tag)) return 0;
		int idx = barSlots.indexOf(tag);
		return idx >= 0 ? (idx + 1) : -1;
	}

	private int tabIndexForBarPos(int pos) {
		String tag = pos == 0 ? "connectTab" : (pos >= 1 && pos <= barSlots.size() ? barSlots.get(pos - 1) : null);
		if ("connectTab".equals(tag)) return 0;
		if ("jsTab".equals(tag)) return 1;
		if ("mouseTab".equals(tag)) return 2;
		if ("slideTab".equals(tag)) return 3;
		if ("micTab".equals(tag)) return 4;
		if ("camTab".equals(tag)) return 5;
		if ("communityTab".equals(tag)) return 6;
		if ("speakerTab".equals(tag)) return 7;
		if ("keyboardTab".equals(tag)) return 8;
		return -1;
	}

	private float drawerDownX = 0f, drawerDownY = 0f;
	private boolean drawerEdgeDragging = false;

	@Override
	public boolean dispatchTouchEvent(MotionEvent ev) {
		if (tabHost == null) {
			return super.dispatchTouchEvent(ev);
		}
		if (drawerOpen) {
			int act = ev.getActionMasked();
			if (act == MotionEvent.ACTION_DOWN) {
				drawerDownX = ev.getX();
				drawerDownY = ev.getY();
			} else if (act == MotionEvent.ACTION_UP) {
				float ddx = ev.getX() - drawerDownX;
				float ddy = Math.abs(ev.getY() - drawerDownY);
				if (ddx > Math.round(52 * getResources().getDisplayMetrics().density) && ddx > ddy * 1.4f) {
					closeDrawer();
					return true;
				}
			}
			return super.dispatchTouchEvent(ev);
		}
		int barPos = barPosOfTag(tabHost.getCurrentTabTag());
		if (barPos < 0) {
			return super.dispatchTouchEvent(ev);
		}
		int action = ev.getActionMasked();
		if (action == MotionEvent.ACTION_DOWN) {
			// Never block consecutive swipes! Instantly settle any in-flight slide so back-to-back flicks feel instant.
			if (swipeAnimating) {
				finishActiveTabAnim();
			} else if (Build.VERSION.SDK_INT >= 12) {
				View curV = tabHost.getCurrentView();
				if (curV != null && Math.abs(curV.getTranslationX()) > 0.5f) {
					curV.animate().cancel();
					curV.setTranslationX(0f);
				}
			}
			swipeDownX = ev.getX();
			swipeDownY = ev.getY();
			swipeLastDx = 0f;
			lastFlingVelX = 0f;
			lastFlingDx = 0f;
			swipeDragging = false;
			swipeTracking = true;
		}
		if (tabSwipeDetector != null) {
			tabSwipeDetector.onTouchEvent(ev);
		}
		if (action == MotionEvent.ACTION_MOVE && swipeTracking) {
			float dx = ev.getX() - swipeDownX;
			float dy = ev.getY() - swipeDownY;
			if (!swipeDragging) {
				if (Math.abs(dx) > swipeTouchSlop && Math.abs(dx) > Math.abs(dy) * 1.35f) {
					swipeDragging = true;
					MotionEvent cancel = MotionEvent.obtain(ev);
					cancel.setAction(MotionEvent.ACTION_CANCEL);
					super.dispatchTouchEvent(cancel);
					cancel.recycle();
				} else if (Math.abs(dy) > swipeTouchSlop && Math.abs(dy) > Math.abs(dx) * 1.2f) {
					swipeTracking = false;
				}
			}
			if (swipeDragging) {
				swipeLastDx = dx;
				View curV = tabHost.getCurrentView();
				int count = 1 + barSlots.size(); // Live bottom-bar tabs (Connect + 3 MRU)
				if (dx < 0 && barPos >= count - 1 && Build.VERSION.SDK_INT >= 12) {
					// Pull ONLY the More right-drawer smoothly under your finger — never shift the underlying tab!
					drawerEdgeDragging = true;
					if (curV != null && curV.getTranslationX() != 0f) curV.setTranslationX(0f);
					View lmBtn = findViewById(R.id.openLayoutMakerBtn);
					if (lmBtn != null && lmBtn.getTranslationX() != 0f) lmBtn.setTranslationX(0f);
					View drawer = findViewById(R.id.navDrawer);
					View backdrop = findViewById(R.id.drawerBackdrop);
					float dw = (drawer != null && drawer.getWidth() > 0) ? drawer.getWidth() : Math.round(260 * getResources().getDisplayMetrics().density);
					float tx = Math.max(0f, Math.min(dw, dw + dx));
					if (drawer != null) {
						drawer.animate().setListener(null).cancel();
						if (drawer.getVisibility() != View.VISIBLE) drawer.setVisibility(View.VISIBLE);
						drawer.setTranslationX(tx);
					}
					if (backdrop != null) {
						backdrop.animate().setListener(null).cancel();
						if (backdrop.getVisibility() != View.VISIBLE) backdrop.setVisibility(View.VISIBLE);
						backdrop.setAlpha(Math.max(0f, Math.min(1f, 1f - (tx / dw))));
					}
					return true;
				}
				if (drawerEdgeDragging) {
					drawerEdgeDragging = false;
					View drawer = findViewById(R.id.navDrawer);
					View backdrop = findViewById(R.id.drawerBackdrop);
					if (drawer != null) drawer.setVisibility(View.GONE);
					if (backdrop != null) backdrop.setVisibility(View.GONE);
				}
				boolean atEdge = (dx > 0 && barPos == 0);
				if (curV != null && Build.VERSION.SDK_INT >= 12) {
					float offX = atEdge ? dx * 0.22f : dx;
					curV.setTranslationX(offX);
					View lmBtn = findViewById(R.id.openLayoutMakerBtn);
					if (lmBtn != null && lmBtn.getVisibility() == View.VISIBLE) {
						lmBtn.setTranslationX(offX);
					}
				}
				return true;
			}
		} else if ((action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) && swipeTracking) {
			swipeTracking = false;
			int count = 1 + barSlots.size(); // Live bottom-bar tabs (Connect + 3 MRU)
			if (swipeDragging) {
				swipeDragging = false;
				View curV = tabHost.getCurrentView();
				int w = (tabHost.getTabContentView() != null && tabHost.getTabContentView().getWidth() > 0)
						? tabHost.getTabContentView().getWidth()
						: getResources().getDisplayMetrics().widthPixels;
				float thresh = w * 0.16f;
				if (drawerEdgeDragging) {
					drawerEdgeDragging = false;
					boolean goOpenMore = (swipeLastDx < -thresh || (lastFlingVelX < -swipeMinVelPx && swipeLastDx < -swipeMinFlingDistPx)) && barPos == count - 1;
					final View drawer = findViewById(R.id.navDrawer);
					final View backdrop = findViewById(R.id.drawerBackdrop);
					float dw = (drawer != null && drawer.getWidth() > 0) ? drawer.getWidth() : Math.round(260 * getResources().getDisplayMetrics().density);
					if (goOpenMore) {
						drawerOpen = true;
						if (drawer != null && Build.VERSION.SDK_INT >= 12) {
							drawer.animate().setListener(null).cancel();
							drawer.animate().translationX(0f).setDuration(180L)
									.setInterpolator(new android.view.animation.DecelerateInterpolator(2.2f)).start();
						}
						if (backdrop != null && Build.VERSION.SDK_INT >= 12) {
							backdrop.animate().setListener(null).cancel();
							backdrop.animate().alpha(1f).setDuration(180L).start();
						}
					} else {
						drawerOpen = false;
						if (drawer != null && Build.VERSION.SDK_INT >= 12) {
							drawer.animate().setListener(null).cancel();
							drawer.animate().translationX(dw).setDuration(160L)
									.setInterpolator(new android.view.animation.AccelerateInterpolator(1.5f))
									.setListener(new android.animation.AnimatorListenerAdapter() {
										@Override public void onAnimationEnd(android.animation.Animator animation) {
											if (!drawerOpen) drawer.setVisibility(View.GONE);
										}
									}).start();
						} else if (drawer != null) {
							drawer.setVisibility(View.GONE);
						}
						if (backdrop != null && Build.VERSION.SDK_INT >= 12) {
							backdrop.animate().setListener(null).cancel();
							backdrop.animate().alpha(0f).setDuration(150L)
									.setListener(new android.animation.AnimatorListenerAdapter() {
										@Override public void onAnimationEnd(android.animation.Animator animation) {
											if (!drawerOpen) backdrop.setVisibility(View.GONE);
										}
									}).start();
						} else if (backdrop != null) {
							backdrop.setVisibility(View.GONE);
						}
					}
					return true;
				}
				boolean goNext = (swipeLastDx < -thresh || (lastFlingVelX < -swipeMinVelPx && swipeLastDx < -swipeMinFlingDistPx)) && barPos < count - 1;
				boolean goPrev = (swipeLastDx > thresh || (lastFlingVelX > swipeMinVelPx && swipeLastDx > swipeMinFlingDistPx)) && barPos > 0;
				if (goNext) {
					int tgt = tabIndexForBarPos(barPos + 1);
					if (tgt >= 0) switchTabWithPush(tgt, swipeLastDx, 1);
				} else if (goPrev) {
					int tgt = tabIndexForBarPos(barPos - 1);
					if (tgt >= 0) switchTabWithPush(tgt, swipeLastDx, -1);
				} else if (curV != null && Build.VERSION.SDK_INT >= 12) {
					// Smooth elastic snap back if swipe wasn't far enough
					curV.animate()
							.translationX(0f)
							.setDuration(200L)
							.setInterpolator(new android.view.animation.DecelerateInterpolator(2.0f))
							.start();
					View lmBtn = findViewById(R.id.openLayoutMakerBtn);
					if (lmBtn != null && lmBtn.getVisibility() == View.VISIBLE) {
						lmBtn.animate()
								.translationX(0f)
								.setDuration(200L)
								.setInterpolator(new android.view.animation.DecelerateInterpolator(2.0f))
								.start();
					}
				}
				return true;
			} else if (action == MotionEvent.ACTION_UP && Math.abs(lastFlingVelX) >= swipeMinVelPx && Math.abs(lastFlingDx) >= swipeMinFlingDistPx) {
				// Fast short flick that finished before drag slop triggered!
				boolean goNext = lastFlingVelX < -swipeMinVelPx && lastFlingDx < 0 && barPos < count - 1;
				boolean goPrev = lastFlingVelX > swipeMinVelPx && lastFlingDx > 0 && barPos > 0;
				boolean goOpenMore = lastFlingVelX < -swipeMinVelPx && lastFlingDx < 0 && barPos == count - 1;
				if (goNext || goPrev) {
					MotionEvent cancel = MotionEvent.obtain(ev);
					cancel.setAction(MotionEvent.ACTION_CANCEL);
					super.dispatchTouchEvent(cancel);
					cancel.recycle();
					int tgt = tabIndexForBarPos(goNext ? barPos + 1 : barPos - 1);
					if (tgt >= 0) switchTabWithPush(tgt, 0f, goNext ? 1 : -1);
					return true;
				} else if (goOpenMore) {
					openDrawer();
					return true;
				}
			}
		}
		return super.dispatchTouchEvent(ev);
	}

	@Override
	protected void onNewIntent(Intent intent) {
		super.onNewIntent(intent);
		setIntent(intent);
		handleAuthIntent(intent);
		handleConnectIntent(intent);
	}

	private void handleConnectIntent(Intent intent) {
		if (intent == null) return;
		Uri uri = intent.getData();
		if (uri != null && "fastroller".equals(uri.getScheme()) && "power".equals(uri.getHost())) {
			intent.setData(null);
			tabHost.setCurrentTabByTag("connectTab");
			android.app.Activity child = getLocalActivityManager().getActivity("connectTab");
			if (child instanceof ConnectActivity && ((ConnectActivity) child).powerControls != null)
				((ConnectActivity) child).powerControls.scan(uri);
			return;
		}
		if (uri == null || !"fastroller".equals(uri.getScheme()) || !"connect".equals(uri.getHost())) return;
		final String host = uri.getQueryParameter("host");
		final String qrPortStr = uri.getQueryParameter("qrport");
		final String slotStr = uri.getQueryParameter("slot");
		if (host == null || host.trim().length() == 0) return;
		int qrp = 3146;
		int sl = 1;
		try { if (qrPortStr != null) qrp = Integer.parseInt(qrPortStr); } catch (Exception ignored) { }
		try { if (slotStr != null) sl = Integer.parseInt(slotStr); } catch (Exception ignored) { }
		final String pingUrl = "http://" + host.trim() + ":" + qrp + "/paired?slot=" + sl;
		Toast.makeText(this, "Connecting to PC (" + host.trim() + ") — tap a layout to start!", Toast.LENGTH_LONG).show();
		new Thread(new Runnable() {
			@Override
			public void run() {
				try {
					java.net.HttpURLConnection conn = (java.net.HttpURLConnection) new java.net.URL(pingUrl).openConnection();
					conn.setConnectTimeout(2500);
					conn.setReadTimeout(2500);
					conn.getResponseCode();
					conn.disconnect();
				} catch (Exception ignored) { }
			}
		}).start();
	}

	private void handleAuthIntent(Intent intent) {
		if (intent == null) return;
		Uri uri = intent.getData();
		if (!CommunityClient.isAuthRedirect(uri)) return;
		if (tabHost != null) {
			tabHost.setCurrentTabByTag("communityTab");
		}
		CommunityClient.finishGoogleSignIn(this, uri, new CommunityClient.AuthCallback() {
			@Override
			public void onResult(boolean ok, String message) {
				Toast.makeText(DroidPad.this, message, Toast.LENGTH_LONG).show();
				if (CommunityActivity.activeInstance != null) {
					CommunityActivity.activeInstance.updateAuthUi();
					CommunityActivity.activeInstance.loadFeed();
				}
			}
		});
	}

	private void rescanAndRefreshLists() {
		if (app != null && jsList != null) {
			app.rescanFiles();
			jsModes = new ModeListAdapter(app.getLayouts(ModeSpec.LAYOUTS_JS));
			jsList.setAdapter(jsModes);
			mouseModes = new ModeListAdapter(app.getLayouts(ModeSpec.LAYOUTS_MOUSE));
			mouseList.setAdapter(mouseModes);
			slideModes = new ModeListAdapter(app.getLayouts(ModeSpec.LAYOUTS_SLIDE));
			slideList.setAdapter(slideModes);
		}
	}

	@Override
	protected void onPause() {
        settleTabs();
        super.onPause();
    }

    private void settleTabs() {
        if (tabHost == null) return;
        finishActiveTabAnim();
        swipeDragging = swipeTracking = false;
        swipeLastDx = lastFlingVelX = lastFlingDx = 0;
        View active = tabHost.getCurrentView();
        if (active != null && Build.VERSION.SDK_INT>=12) {
            active.animate().setListener(null).cancel();
            active.setTranslationX(0f);
            active.setAlpha(1f);
        }
        lastTabIndex = tabHost.getCurrentTab();
        lastBarPos = barPosOfTag(tabHost.getCurrentTabTag());
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && tabHost!=null && Build.VERSION.SDK_INT>=20) {
            if (Build.VERSION.SDK_INT>=30 && getWindow().getInsetsController()!=null)
                getWindow().getInsetsController().show(android.view.WindowInsets.Type.systemBars());
            findViewById(android.R.id.content).requestApplyInsets();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        settleTabs();
		if (!AppTheme.getThemeId(this).equals(appliedThemeId)) {
			if (Build.VERSION.SDK_INT >= 11) {
				recreate();
			} else {
				Intent i = getIntent();
				finish();
				startActivity(i);
			}
			return;
		}
		rescanAndRefreshLists();
		CamStreamer.get().ensureSnapListener(this);
	}

	private ModeListAdapter jsModes, mouseModes, slideModes;
	private ListView jsList, slideList, mouseList;
	private final Set<String> expandedFolders = new HashSet<String>();

	private static class ListEntry {
		final boolean isFolder;
		final String folderName;
		final int folderCount;
		final Layout layout;
		final boolean indented;

		ListEntry(String folderName, int folderCount) {
			this.isFolder = true;
			this.folderName = folderName;
			this.folderCount = folderCount;
			this.layout = null;
			this.indented = false;
		}

		ListEntry(Layout layout, boolean indented) {
			this.isFolder = false;
			this.folderName = "";
			this.folderCount = 0;
			this.layout = layout;
			this.indented = indented;
		}
	}

	private class ModeListAdapter extends BaseAdapter {
		private final LayoutInflater inflater;
		private final List<Layout> allModes;
		private final List<ListEntry> entries = new ArrayList<ListEntry>();

		public ModeListAdapter(List<Layout> modes) {
			this.allModes = modes != null ? modes : new ArrayList<Layout>();
			inflater = LayoutInflater.from(DroidPad.this);
			rebuild();
		}

		public void rebuild() {
			entries.clear();
			Map<String, List<Layout>> byFolder = new LinkedHashMap<String, List<Layout>>();
			for (Layout l : allModes) {
				String f = l.getFolder();
				if (f == null || f.trim().length() == 0) {
					entries.add(new ListEntry(l, false));
				} else {
					String fn = f.trim();
					List<Layout> bucket = byFolder.get(fn);
					if (bucket == null) {
						bucket = new ArrayList<Layout>();
						byFolder.put(fn, bucket);
					}
					bucket.add(l);
				}
			}
			for (Map.Entry<String, List<Layout>> e : byFolder.entrySet()) {
				String fn = e.getKey();
				List<Layout> bucket = e.getValue();
				entries.add(new ListEntry(fn, bucket.size()));
				if (expandedFolders.contains(fn)) {
					for (Layout l : bucket) {
						entries.add(new ListEntry(l, true));
					}
				}
			}
			notifyDataSetChanged();
		}

		@Override
		public View getView(int position, View convertView, ViewGroup parent) {
			if (convertView == null) {
				convertView = inflater.inflate(R.layout.layoutitem, null);
			}

			TextView title = (TextView) convertView.findViewById(R.id.title);
			TextView description = (TextView) convertView.findViewById(R.id.description);
			ListEntry entry = entries.get(position);
			int padLeft = Math.round((entry.indented ? 26f : 10f) * getResources().getDisplayMetrics().density);
			int padOther = Math.round(10f * getResources().getDisplayMetrics().density);
			convertView.setPadding(padLeft, padOther, padOther, padOther);

			if (entry.isFolder) {
				boolean open = expandedFolders.contains(entry.folderName);
				title.setText((open ? "▾  " : "▸  ") + entry.folderName + " (" + entry.folderCount + ")");
				description.setText(open ? "Tap to collapse folder" : "Tap to expand folder");
				convertView.setBackgroundColor(AppTheme.card(appliedWhiteTheme));
			} else {
				title.setText(entry.layout.getTitle());
				description.setText(entry.layout.getDescription());
				convertView.setBackgroundColor(0x00000000);
			}

			return convertView;
		}

		@Override
		public long getItemId(int position) {
			return position;
		}

		@Override
		public ListEntry getItem(int position) {
			if (position < 0 || position >= entries.size()) return null;
			return entries.get(position);
		}

		@Override
		public int getCount() {
			return entries.size();
		}
	}

	private Set<String> collectKnownFolders() {
		Set<String> folders = new TreeSet<String>(String.CASE_INSENSITIVE_ORDER);
		int[] allTypes = new int[] { ModeSpec.LAYOUTS_JS, ModeSpec.LAYOUTS_MOUSE, ModeSpec.LAYOUTS_SLIDE };
		for (int t : allTypes) {
			List<Layout> list = app.getLayouts(t);
			if (list == null) continue;
			for (Layout l : list) {
				String f = l.getFolder();
				if (f != null && f.trim().length() > 0) {
					folders.add(f.trim());
				}
			}
		}
		File base = Scanner.getInternalLayoutDir(this);
		File[] children = base.exists() ? base.listFiles() : null;
		if (children != null) {
			for (File c : children) {
				if (c.isDirectory()) folders.add(c.getName());
			}
		}
		return folders;
	}

	private void showMoveToFolderDialog(final Layout layout, final String srcPath) {
		Set<String> existing = collectKnownFolders();
		final List<String> choices = new ArrayList<String>();
		choices.add("(Root - No Folder)");
		for (String f : existing) choices.add(f);
		choices.add("+ New Folder...");

		new Builder(this)
			.setTitle("Move \"" + layout.getTitle() + "\" to Folder")
			.setItems(choices.toArray(new String[choices.size()]), new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					if (which == 0) {
						moveLayoutFile(srcPath, "");
					} else if (which == choices.size() - 1) {
						promptNewFolderAndMove(layout, srcPath);
					} else {
						moveLayoutFile(srcPath, choices.get(which));
					}
				}
			})
			.setNegativeButton("Cancel", null)
			.show();
	}

	private void promptNewFolderAndMove(final Layout layout, final String srcPath) {
		final EditText input = new EditText(this);
		input.setHint("e.g. Fighting Games");
		input.setSingleLine(true);
		new Builder(this)
			.setTitle("New Folder Name")
			.setView(input)
			.setPositiveButton("Create & Move", new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					String name = input.getText().toString().trim().replaceAll("[\\\\/:*?\"<>|]", "");
					if (name.length() == 0) {
						Toast.makeText(DroidPad.this, "Folder name cannot be empty.", Toast.LENGTH_SHORT).show();
						return;
					}
					moveLayoutFile(srcPath, name);
				}
			})
			.setNegativeButton("Cancel", null)
			.show();
	}

	private void moveLayoutFile(String srcPath, String targetFolder) {
		try {
			File src = new File(srcPath);
			if (!src.isFile()) return;
			File root = Scanner.getInternalLayoutDir(this);
			File extRoot = getExternalFilesDir("Custom layouts");
			boolean inExt = extRoot != null && src.getAbsolutePath().startsWith(extRoot.getAbsolutePath());
			File targetBase = inExt ? extRoot : root;
			File targetDir = targetFolder.length() == 0 ? targetBase : new File(targetBase, targetFolder);
			if (!targetDir.exists()) targetDir.mkdirs();

			StringBuilder sb = new StringBuilder();
			BufferedReader br = new BufferedReader(new FileReader(src));
			String line;
			while ((line = br.readLine()) != null) sb.append(line).append('\n');
			br.close();

			String content = sb.toString();
			if (content.trim().startsWith("{")) {
				JSONObject json = new JSONObject(content);
				json.put("folder", targetFolder);
				content = json.toString(2);
			}

			File dst = new File(targetDir, src.getName());
			FileOutputStream fos = new FileOutputStream(dst);
			fos.write(content.getBytes("UTF-8"));
			fos.close();

			if (!dst.getCanonicalPath().equals(src.getCanonicalPath())) {
				src.delete();
			}
			if (targetFolder.length() > 0) expandedFolders.add(targetFolder);
			onResume();
			Toast.makeText(this, targetFolder.length() == 0 ? "Moved to Root" : ("Moved to \"" + targetFolder + "\""), Toast.LENGTH_SHORT).show();
		} catch (Exception e) {
			Toast.makeText(this, "Move failed: " + e.getMessage(), Toast.LENGTH_LONG).show();
		}
	}

	@Override
	public void onItemClick(AdapterView<?> parent, View v, int position, long id) {
		Object obj = parent.getItemAtPosition(position);
		if (!(obj instanceof ListEntry)) return;
		ListEntry entry = (ListEntry) obj;
		if (entry.isFolder) {
			if (expandedFolders.contains(entry.folderName)) {
				expandedFolders.remove(entry.folderName);
			} else {
				expandedFolders.add(entry.folderName);
			}
			if (parent.equals(jsList) && jsModes != null) jsModes.rebuild();
			else if (parent.equals(mouseList) && mouseModes != null) mouseModes.rebuild();
			else if (parent.equals(slideList) && slideModes != null) slideModes.rebuild();
			return;
		}
		int type = -1;
		Layout layout = entry.layout;
		if(parent.equals(jsList))
			type = ModeSpec.LAYOUTS_JS;
		else if(parent.equals(mouseList))
			type = ModeSpec.LAYOUTS_MOUSE;
		else if(parent.equals(slideList))
			type = ModeSpec.LAYOUTS_SLIDE;
		Log.v(TAG, "Using layout type " + type + ", \"" + layout.getTitle() + "\".");
		
		Intent intent = new Intent(this, Buttons.class);
		ModeSpec spec = new ModeSpec();
		spec.setLayout(layout);
		if(layout.getExtraDetail() == Layout.EXTRA_MOUSE_ABSOLUTE)
			type = ModeSpec.LAYOUTS_MOUSE_ABS; // Special case
		spec.setMode(type);
		intent.putExtra(Buttons.MODE_SPEC, spec);
		startActivity(intent);
	}

	@Override
	public boolean onItemLongClick(AdapterView<?> parent, View v, int position, long id) {
		Object obj = parent.getItemAtPosition(position);
		if (!(obj instanceof ListEntry)) return false;
		ListEntry entry = (ListEntry) obj;
		if (entry.isFolder) return false;
		final Layout layout = entry.layout;
		if (layout == null) return false;
		final String path = layout.getSourceFilePath();
		if (path != null) {
			new Builder(this)
				.setTitle(layout.getTitle())
				.setItems(new String[] { "Edit Layout", "Share to Community", "Move to Folder...", "Delete Layout" }, new DialogInterface.OnClickListener() {
					@Override public void onClick(DialogInterface dialog, int which) {
						if (which == 0) {
							Intent ed = new Intent(DroidPad.this, LayoutEditorActivity.class);
							ed.putExtra(LayoutEditorActivity.EXTRA_EDIT_FILE, path);
							startActivity(ed);
						} else if (which == 1) {
							CommunityClient.showShareDialog(DroidPad.this, layout, path);
						} else if (which == 2) {
							showMoveToFolderDialog(layout, path);
						} else if (which == 3) {
							new java.io.File(path).delete();
							onResume();
							Toast.makeText(DroidPad.this, "Deleted " + layout.getTitle(), Toast.LENGTH_SHORT).show();
						}
					}
				})
				.show();
		} else {
			new Builder(this)
				.setTitle(layout.getTitle())
				.setMessage("Open a copy of this layout in the Custom Layout Maker?")
				.setPositiveButton("Edit Copy", new DialogInterface.OnClickListener() {
					@Override public void onClick(DialogInterface dialog, int which) {
						Intent ed = new Intent(DroidPad.this, LayoutEditorActivity.class);
						ed.putExtra(LayoutEditorActivity.EXTRA_PRESET_NAME, layout.getTitle());
						startActivity(ed);
					}
				})
				.setNegativeButton("Cancel", null)
				.show();
		}
		return true;
	}
	
    @TargetApi(11)
	@Override
    public boolean onCreateOptionsMenu(Menu menu)
    {
    	MenuInflater inflater = getMenuInflater();
    	inflater.inflate(R.menu.menu, menu);
    	// Item 0 should be settings
    	if(Build.VERSION.SDK_INT >= 11)
	    	menu.getItem(0).setShowAsAction(MenuItem.SHOW_AS_ACTION_ALWAYS);
		return true;
    	
    }
    
    @Override
    public boolean onOptionsItemSelected(MenuItem item) {
    	if (!item.hasSubMenu()) {
    		Intent i;
    		switch (item.getItemId()) {
    		case R.id.settings:
    			i = new Intent(this, SettingsMenu.class);
    			startActivity(i);
    			break;
    		}
    	}
		return true;
    }
    
    /**
     * Temp variable used by successful dialog box.
     */
    private String tmpDeviceName;
    
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
    	if (!CamStreamer.handlePermissionResult(this, requestCode, grantResults, null)) {
    		MicStreamer.handlePermissionResult(this, requestCode, grantResults, null);
    	}
    }

    @Override
    public void onActivityResult(int requestCode, int resultCode, Intent intent) {
    	super.onActivityResult(requestCode, resultCode, intent);
    	IntentResult scanResult = IntentIntegrator.parseActivityResult(requestCode, resultCode, intent);
    	if (scanResult != null) {
    		try {
				DevicePair newPair = app.getPairingEngine().pairNewDevice(scanResult.getContents());
				tmpDeviceName = newPair.getComputerName();
				showDialog(DIALOG_PAIRSUCCESS);
			} catch (IllegalArgumentException e) {
				Log.e(TAG, "Failed to decode barcode content", e);
				showDialog(DIALOG_PAIRFAILED);
			} catch (IOException e) {
				e.printStackTrace();
				Log.e(TAG, "Failed to save new pairing content to DB", e);
				// TODO: Show a different dialog?
				showDialog(DIALOG_PAIRFAILED);
			}
    		return;
    	}
	}
}

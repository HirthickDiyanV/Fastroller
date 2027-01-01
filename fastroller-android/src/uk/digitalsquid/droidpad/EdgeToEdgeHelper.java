/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.graphics.Insets;
import android.os.Build;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;

/**
 * Android 15/16 (API 35-36) mandatory edge-to-edge & immersive helper.
 * Compiles cleanly against android-36 while remaining 100% safe down to API 7.
 */
public final class EdgeToEdgeHelper {

    private EdgeToEdgeHelper() {}

    /**
     * Pads the root content container for system bars and display cutouts
     * (skipped automatically when hosted inside TabActivity so tabs never double-pad)
     * and sets crisp light/dark system bar icons matching the active Fastroller theme.
     */
    public static void apply(final Activity act, int bgColor, boolean lightTheme) {
        if (act == null) return;
        try {
            Window win = act.getWindow();
            if (win == null) return;

            // Keep the screen awake across the whole app while Fastroller is open
            win.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

            if (Build.VERSION.SDK_INT >= 21 && Build.VERSION.SDK_INT < 35) {
                win.setStatusBarColor(bgColor);
                win.setNavigationBarColor(bgColor);
            }

            View decor = win.getDecorView();
            if (Build.VERSION.SDK_INT >= 30) {
                WindowInsetsController ctrl = win.getInsetsController();
                if (ctrl != null) {
                    int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                    ctrl.setSystemBarsAppearance(lightTheme ? mask : 0, mask);
                }
            } else if (Build.VERSION.SDK_INT >= 23 && decor != null) {
                int vis = decor.getSystemUiVisibility();
                if (lightTheme) {
                    vis |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                } else {
                    vis &= ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                }
                decor.setSystemUiVisibility(vis);
            }

            // Embedded TabActivity children already sit inside DroidPad's inset-padded TabHost.
            // Android 15/16 still attaches phantom statusBarBackground / navigationBarBackground
            // views to the child's DecorView — hide them so they never slice across tab content!
            if (act.getParent() != null) {
                hideEmbeddedSystemBarViews(win);
                return;
            }

            final View content = act.findViewById(android.R.id.content);
            if (content == null || Build.VERSION.SDK_INT < 20) return;

            if (act instanceof DroidPad) {
                content.setBackgroundColor(bgColor);
                if (Build.VERSION.SDK_INT >= 30) win.setDecorFitsSystemWindows(false);
                if (Build.VERSION.SDK_INT >= 29) win.setNavigationBarContrastEnforced(false);
            }
            final int baseL = content.getPaddingLeft();
            final int baseT = content.getPaddingTop();
            final int baseR = content.getPaddingRight();
            final int baseB = content.getPaddingBottom();

            content.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                @Override
                public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                    int l = 0, t = 0, r = 0, b = 0;
                    if (Build.VERSION.SDK_INT >= 30) {
                        Insets sys = insets.getInsets(
                                WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                        l = sys.left;
                        t = sys.top;
                        r = sys.right;
                        b = sys.bottom;
                        if (act instanceof DroidPad)
                            b = Math.max(b,insets.getInsets(WindowInsets.Type.ime()).bottom);
                    } else {
                        l = insets.getSystemWindowInsetLeft();
                        t = insets.getSystemWindowInsetTop();
                        r = insets.getSystemWindowInsetRight();
                        b = insets.getSystemWindowInsetBottom();
                    }
                    v.setPadding(baseL + l, baseT + t, baseR + r, baseB + b);
                    return insets;
                }
            });
            content.requestApplyInsets();
        } catch (Throwable ignored) { }
    }

    private static void hideEmbeddedSystemBarViews(Window win) {
        if (win == null) return;
        try {
            if (Build.VERSION.SDK_INT >= 21) {
                win.clearFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
                win.setStatusBarColor(0x00000000);
                win.setNavigationBarColor(0x00000000);
            }
            if (Build.VERSION.SDK_INT >= 29) {
                win.setStatusBarContrastEnforced(false);
                win.setNavigationBarContrastEnforced(false);
            }
            if (Build.VERSION.SDK_INT >= 30) {
                win.setDecorFitsSystemWindows(false);
            }
            final View decor = win.getDecorView();
            if (decor != null && Build.VERSION.SDK_INT >= 30) {
                decor.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                    @Override
                    public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                        return WindowInsets.CONSUMED;
                    }
                });
            }
            if (decor instanceof android.view.ViewGroup) {
                final android.view.ViewGroup vg = (android.view.ViewGroup) decor;
                vg.setWillNotDraw(true);
                vg.setBackgroundColor(0x00000000);
                stripBarViews(vg);
                vg.setOnHierarchyChangeListener(new android.view.ViewGroup.OnHierarchyChangeListener() {
                    @Override
                    public void onChildViewAdded(View parent, View child) {
                        int id = child.getId();
                        if (id == android.R.id.statusBarBackground
                                || id == android.R.id.navigationBarBackground) {
                            child.setBackgroundColor(0x00000000);
                            child.setVisibility(View.GONE);
                            try { vg.removeView(child); } catch (Throwable ignored) { }
                        }
                    }
                    @Override
                    public void onChildViewRemoved(View parent, View child) { }
                });
                vg.post(new Runnable() {
                    @Override
                    public void run() {
                        stripBarViews(vg);
                    }
                });
            }
        } catch (Throwable ignored) { }
    }

    private static void stripBarViews(android.view.ViewGroup vg) {
        if (vg == null) return;
        int[] ids = new int[] { android.R.id.statusBarBackground, android.R.id.navigationBarBackground };
        for (int i = 0; i < ids.length; i++) {
            View bar = vg.findViewById(ids[i]);
            if (bar != null) {
                bar.setBackgroundColor(0x00000000);
                bar.setVisibility(View.GONE);
                try { vg.removeView(bar); } catch (Throwable ignored) { }
            }
        }
    }

    /**
     * Fullscreen transient immersive mode for the live controller canvas (Buttons.java).
     * Uses WindowInsetsController on Android 11-16 and IMMERSIVE_STICKY on Android 4.4-10.
     */
    public static void applyImmersive(Activity act) {
        if (act == null) return;
        try {
            Window win = act.getWindow();
            if (win == null) return;
            if (Build.VERSION.SDK_INT >= 28) {
                WindowManager.LayoutParams lp = win.getAttributes();
                lp.layoutInDisplayCutoutMode =
                        WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
                win.setAttributes(lp);
            }
            if (Build.VERSION.SDK_INT >= 30) {
                win.setDecorFitsSystemWindows(false);
                WindowInsetsController ctrl = win.getInsetsController();
                if (ctrl != null) {
                    ctrl.hide(WindowInsets.Type.systemBars());
                    ctrl.setSystemBarsBehavior(
                            WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                }
            } else if (Build.VERSION.SDK_INT >= 19) {
                View decor = win.getDecorView();
                int flags = View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                        | View.SYSTEM_UI_FLAG_FULLSCREEN;
                decor.setSystemUiVisibility(flags);
            } else {
                win.setFlags(
                        WindowManager.LayoutParams.FLAG_FULLSCREEN,
                        WindowManager.LayoutParams.FLAG_FULLSCREEN);
            }
        } catch (Throwable ignored) { }
    }
}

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

            // Embedded TabActivity children already sit inside DroidPad's inset-padded TabHost
            if (act.getParent() != null) return;

            final View content = act.findViewById(android.R.id.content);
            if (content == null || Build.VERSION.SDK_INT < 20) return;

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

/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import android.content.Context;
import android.content.SharedPreferences;
import android.preference.PreferenceManager;

/**
 * Shared monochrome Black / White theme helper (zero blue/cyan tint).
 * Preference key: "app_theme" = "black" (default) or "white".
 */
public final class AppTheme {
	public static final String PREF_KEY = "app_theme";
	public static final String THEME_BLACK = "black";
	public static final String THEME_WHITE = "white";

	private AppTheme() {}

	public static boolean isWhite(Context ctx) {
		if (ctx == null) return false;
		SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(ctx);
		return THEME_WHITE.equalsIgnoreCase(prefs.getString(PREF_KEY, THEME_BLACK));
	}

	public static void setTheme(Context ctx, String value) {
		if (ctx == null) return;
		String v = THEME_WHITE.equalsIgnoreCase(value) ? THEME_WHITE : THEME_BLACK;
		PreferenceManager.getDefaultSharedPreferences(ctx).edit().putString(PREF_KEY, v).commit();
	}

	public static int bg(boolean white) { return white ? 0xFFF5F5F7 : 0xFF0D0D0F; }
	public static int card(boolean white) { return white ? 0xFFEAEAEF : 0xFF17171A; }
	public static int cardTranslucent(boolean white) { return white ? 0xE8EAEAEF : 0xE817171A; }
	public static int border(boolean white) { return white ? 0xFF3F3F46 : 0xFF43434E; }
	public static int borderSoft(boolean white) { return white ? 0xFFD4D4D8 : 0xFF2A2A30; }
	public static int text(boolean white) { return white ? 0xFF18181B : 0xFFE4E4E7; }
	public static int textMuted(boolean white) { return white ? 0xFF5C5C66 : 0xFF91919C; }
	public static int accent(boolean white) { return white ? 0xFF27272A : 0xFF2C2C33; }
	public static int onAccent(boolean white) { return white ? 0xFFF4F4F5 : 0xFFE4E4E7; }
	public static int track(boolean white) { return white ? 0xFFD4D4D8 : 0xFF232329; }
	public static int dash(boolean white) { return white ? 0xAA18181B : 0xAAE4E4E7; }
	public static int inputBg(boolean white) { return white ? 0xFFE4E4E7 : 0xFF141418; }
}

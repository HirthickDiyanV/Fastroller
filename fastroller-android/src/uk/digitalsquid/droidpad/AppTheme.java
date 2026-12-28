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

	public static int bg(boolean white) { return white ? 0xFFFFFFFF : 0xFF000000; }
	public static int card(boolean white) { return white ? 0xFFF2F2F2 : 0xFF121212; }
	public static int cardTranslucent(boolean white) { return white ? 0xE8F5F5F5 : 0xE80A0A0A; }
	public static int border(boolean white) { return white ? 0xFF222222 : 0xFFFFFFFF; }
	public static int borderSoft(boolean white) { return white ? 0xFFD0D0D0 : 0xFF333333; }
	public static int text(boolean white) { return white ? 0xFF0A0A0A : 0xFFFFFFFF; }
	public static int textMuted(boolean white) { return white ? 0xFF555555 : 0xFFA3A3A3; }
	public static int accent(boolean white) { return white ? 0xFF000000 : 0xFFFFFFFF; }
	public static int onAccent(boolean white) { return white ? 0xFFFFFFFF : 0xFF000000; }
	public static int track(boolean white) { return white ? 0xFFD4D4D4 : 0xFF262626; }
	public static int dash(boolean white) { return white ? 0xDD000000 : 0xDDFFFFFF; }
	public static int inputBg(boolean white) { return white ? 0xFFEAEAEA : 0xFF080808; }
}

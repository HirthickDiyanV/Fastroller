/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import android.content.Context;
import android.content.SharedPreferences;
import android.preference.PreferenceManager;

/**
 * Shared multi-theme helper matching Fastroller PC themes:
 * soft_dark (default), oled_black, soft_light, slate_blue, carbon_red, nord_frost.
 * Backward compatible with legacy "black" / "white" preference values.
 */
public final class AppTheme {
	public static final String PREF_KEY = "app_theme";
	public static final String THEME_BLACK = "black";
	public static final String THEME_WHITE = "white";

	public static final String THEME_SOFT_DARK = "soft_dark";
	public static final String THEME_OLED_BLACK = "oled_black";
	public static final String THEME_SOFT_LIGHT = "soft_light";
	public static final String THEME_SLATE_BLUE = "slate_blue";
	public static final String THEME_CARBON_RED = "carbon_red";
	public static final String THEME_NORD_FROST = "nord_frost";

	public static final String[] THEME_IDS = new String[] {
		THEME_SOFT_DARK,
		THEME_OLED_BLACK,
		THEME_SOFT_LIGHT,
		THEME_SLATE_BLUE,
		THEME_CARBON_RED,
		THEME_NORD_FROST,
	};

	public static final String[] THEME_LABELS = new String[] {
		"Soft Dark (Default)",
		"OLED Black",
		"Soft Light",
		"Midnight Slate",
		"Racing Carbon",
		"Nord Frost",
	};

	private static String sActiveId = THEME_SOFT_DARK;

	private AppTheme() {}

	public static String normalize(String raw) {
		if (raw == null) return THEME_SOFT_DARK;
		String v = raw.trim().toLowerCase();
		if (THEME_BLACK.equals(v) || THEME_SOFT_DARK.equals(v)) return THEME_SOFT_DARK;
		if (THEME_WHITE.equals(v) || THEME_SOFT_LIGHT.equals(v)) return THEME_SOFT_LIGHT;
		if (THEME_OLED_BLACK.equals(v)) return THEME_OLED_BLACK;
		if (THEME_SLATE_BLUE.equals(v)) return THEME_SLATE_BLUE;
		if (THEME_CARBON_RED.equals(v)) return THEME_CARBON_RED;
		if (THEME_NORD_FROST.equals(v)) return THEME_NORD_FROST;
		return THEME_SOFT_DARK;
	}

	public static String getThemeId(Context ctx) {
		if (ctx != null) {
			SharedPreferences prefs = PreferenceManager.getDefaultSharedPreferences(ctx);
			sActiveId = normalize(prefs.getString(PREF_KEY, THEME_SOFT_DARK));
		}
		return sActiveId;
	}

	public static String getThemeLabel(String id) {
		String n = normalize(id);
		for (int i = 0; i < THEME_IDS.length; i++) {
			if (THEME_IDS[i].equals(n)) return THEME_LABELS[i];
		}
		return THEME_LABELS[0];
	}

	public static int getThemeIndex(Context ctx) {
		String n = getThemeId(ctx);
		for (int i = 0; i < THEME_IDS.length; i++) {
			if (THEME_IDS[i].equals(n)) return i;
		}
		return 0;
	}

	public static boolean isWhite(Context ctx) {
		return THEME_SOFT_LIGHT.equals(getThemeId(ctx));
	}

	public static void setTheme(Context ctx, String value) {
		String n = normalize(value);
		sActiveId = n;
		if (ctx == null) return;
		PreferenceManager.getDefaultSharedPreferences(ctx).edit().putString(PREF_KEY, n).commit();
	}

	// Palette slots: bg, card, cardTrans, border, borderSoft, text, muted, accent, onAccent, track, dash, inputBg
	private static int[] palette(boolean whiteHint) {
		String id = whiteHint ? THEME_SOFT_LIGHT : sActiveId;
		if (THEME_SOFT_LIGHT.equals(id)) {
			return new int[] {
				0xFFF5F5F7, 0xFFEAEAEF, 0xE8EAEAEF, 0xFF3F3F46, 0xFFD4D4D8,
				0xFF18181B, 0xFF5C5C66, 0xFF27272A, 0xFFF4F4F5, 0xFFD4D4D8,
				0xAA18181B, 0xFFE4E4E7
			};
		}
		if (THEME_OLED_BLACK.equals(id)) {
			return new int[] {
				0xFF000000, 0xFF0F0F11, 0xE80F0F11, 0xFF3A3A44, 0xFF27272E,
				0xFFE4E4E7, 0xFF8B8B96, 0xFF2A2A32, 0xFFE4E4E7, 0xFF1F1F24,
				0xAAE4E4E7, 0xFF0A0A0C
			};
		}
		if (THEME_SLATE_BLUE.equals(id)) {
			return new int[] {
				0xFF0B1018, 0xFF131B27, 0xE8131B27, 0xFF3C4F6B, 0xFF28364B,
				0xFFE2E8F0, 0xFF8FA0B5, 0xFF2563EB, 0xFFF8FAFC, 0xFF1C2738,
				0xAAE2E8F0, 0xFF101722
			};
		}
		if (THEME_CARBON_RED.equals(id)) {
			return new int[] {
				0xFF0F0E10, 0xFF19171B, 0xE819171B, 0xFF4A3D45, 0xFF332D35,
				0xFFEDE9EB, 0xFF9A8F96, 0xFFB91C1C, 0xFFFAF5F5, 0xFF262128,
				0xAAEDE9EB, 0xFF141216
			};
		}
		if (THEME_NORD_FROST.equals(id)) {
			return new int[] {
				0xFF242933, 0xFF2E3440, 0xE82E3440, 0xFF5A6780, 0xFF4C566A,
				0xFFECEFF4, 0xFFA3B1C6, 0xFF5E81AC, 0xFFECEFF4, 0xFF3B4252,
				0xAAECEFF4, 0xFF282E38
			};
		}
		// soft_dark (default)
		return new int[] {
			0xFF0D0D0F, 0xFF17171A, 0xE817171A, 0xFF43434E, 0xFF2A2A30,
			0xFFE4E4E7, 0xFF91919C, 0xFF2C2C33, 0xFFE4E4E7, 0xFF232329,
			0xAAE4E4E7, 0xFF141418
		};
	}

	public static int bg(boolean white) { return palette(white)[0]; }
	public static int card(boolean white) { return palette(white)[1]; }
	public static int cardTranslucent(boolean white) { return palette(white)[2]; }
	public static int border(boolean white) { return palette(white)[3]; }
	public static int borderSoft(boolean white) { return palette(white)[4]; }
	public static int text(boolean white) { return palette(white)[5]; }
	public static int textMuted(boolean white) { return palette(white)[6]; }
	public static int accent(boolean white) { return palette(white)[7]; }
	public static int onAccent(boolean white) { return palette(white)[8]; }
	public static int track(boolean white) { return palette(white)[9]; }
	public static int dash(boolean white) { return palette(white)[10]; }
	public static int inputBg(boolean white) { return palette(white)[11]; }
}

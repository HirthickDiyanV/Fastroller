/*  This file is part of DroidPad / Fastroller. */

package uk.digitalsquid.droidpad.buttons;

import uk.digitalsquid.droidpad.LogTag;
import android.graphics.Canvas;
import android.graphics.PointF;
import android.graphics.RectF;

/**
 * Pill-shaped glowing cyan toggle switch matching Ref SS (e.g. STEER switch).
 */
public class ToggleButton extends Button implements LogTag {

	private static final long serialVersionUID = -6001760405211069340L;

	public ToggleButton(int x, int y, int sx, int sy, String text) {
		super(x, y, sx, sy, text);
	}

	public ToggleButton(int x, int y, int sx, int sy, String text, int textSize) {
		super(x, y, sx, sy, text, textSize);
	}
	
	public ToggleButton(float x, float y, float sx, float sy, boolean free, String text, int textSize) {
		super(x, y, sx, sy, free, text, textSize);
	}

	public ToggleButton setInitialOn(boolean on) {
		this.tmpSelected = on;
		this.selected = on;
		return this;
	}

	@Override
	protected void drawInternal(Canvas c, RectF area, PointF centre, boolean landscape) {
		float r = Math.min(20f, Math.min(area.width(), area.height()) * 0.35f);
		c.drawRoundRect(area, r, r, pCardFill);
		c.drawRoundRect(area, r, r, bp);
	}
	
	@Override
	public void drawInArea(Canvas c, RectF area, PointF centre, boolean landscape) {
		// Label above pill switch
		float labelSize = Math.max(10f, Math.min(13f, area.height() * 0.24f));
		pText.setTextSize(labelSize);
		c.drawText(text, centre.x, area.top + labelSize + 6f, pText);

		// Pill track
		float pillW = Math.min(area.width() * 0.65f, 58f);
		float pillH = Math.min(area.height() * 0.44f, 28f);
		float pillY = Math.min(area.bottom - pillH - 6f, centre.y + 4f - pillH / 2f);
		RectF pill = new RectF(centre.x - pillW / 2f, pillY, centre.x + pillW / 2f, pillY + pillH);
		c.drawRoundRect(pill, pillH / 2f, pillH / 2f, selected ? pCyanGlow : pTealTrack);

		// Thumb circle
		float thumbR = pillH * 0.38f;
		float thumbX = selected ? (pill.right - pillH / 2f) : (pill.left + pillH / 2f);
		c.drawCircle(thumbX, pill.centerY(), thumbR, pTextS);
	}
	
	@Override
	public void onMouseOn(ScreenInfo info, float x, float y) {
		// Toggle flips on release
	}
	
	@Override
	public void onMouseOff() {
		super.onMouseOff();
		tmpSelected = !tmpSelected;
		selected = !selected;
	}
	
	@Override
	public void resetStickyLock() {
		// Toggles keep their state across frames
	}
	
	@Override
	int getFlags() {
		return FLAG_TOGGLE_BUTTON;
	}
}

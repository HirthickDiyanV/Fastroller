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

package uk.digitalsquid.droidpad.buttons;

import uk.digitalsquid.droidpad.LogTag;
import android.graphics.Canvas;
import android.graphics.PointF;
import android.graphics.RectF;

// TODO: Copious documentation and cleanup.
public class TouchPanel extends Item implements LogTag {
	
	private static final long serialVersionUID = -8300732746587169324L;

	static final int SLIDER_TOT = 16384;
	
	static final int SLIDER_GAP = 16;
	
	/**
	 * The maximum travelable distance for DP to consider
	 * this event as a click on the first button. (A tap.)
	 */
	static final int CLICK_THRESHOLD = 250;
	
	/**
	 * The maximum time for DP to consider this event as a
	 * click on the first button (short taps only).
	 */
	static final float CLICK_TIME = 100f / 1000f;
	
	public final Orientation type;
	
	/**
	 * Axis X direction thing
	 */
	public int ax;
	/**
	 * Axis Y direction thing
	 */
	public int ay;
	
	private float tmpAx, tmpAy;
	private float startX, startY;
	
	// Used to calculate total distance onscreen.
	private float startTmpAx, startTmpAy;
	
	private long startTime;

	public TouchPanel(int x, int y, int sx, int sy, Orientation type) {
		super(x, y, sx, sy);
		this.type = type;
	}
	
	public TouchPanel(float x, float y, float sx, float sy, boolean free, Orientation type) {
		super(x, y, sx, sy, free);
		this.type = type;
	}

	private static final int DS4_MAX_X = 1919;
	private static final int DS4_MAX_Y = 941;

	private volatile boolean f1Down = false, f2Down = false;
	private volatile int f1X = 0, f1Y = 0; // DS4 0..1919, 0..941
	private volatile int f2X = 0, f2Y = 0;
	private volatile long tapClickUntilMs = 0;
	private long lastTapUpMs = 0;
	private int lastPointerId1 = -1;
	private boolean hadMultiTouch = false;
	private float lastRelX = 0f, lastRelY = 0f;
	private float tapDownX = 0f, tapDownY = 0f;
	private long tapDownMs = 0;

	public boolean isTouchClicked() {
		return System.currentTimeMillis() < tapClickUntilMs;
	}

	@Override
	public boolean onMultiTouch(ScreenInfo info, android.view.MotionEvent ev, int skipIdx, float scale) {
		RectF area = pos.computeArea(info);
		float w = Math.max(1f, area.width());
		float h = Math.max(1f, area.height());
		long now = System.currentTimeMillis();

		boolean wasF1 = f1Down;
		boolean newF1 = false, newF2 = false;
		int pid1 = -1;
		float px1 = 0f, py1 = 0f;
		int nx1 = f1X, ny1 = f1Y, nx2 = f2X, ny2 = f2Y;

		if (skipIdx != -2) { // not CANCEL
			int count = ev.getPointerCount();
			for (int i = 0; i < count; i++) {
				if (i == skipIdx) continue;
				float rx = ev.getX(i) / scale;
				float ry = ev.getY(i) / scale;
				if (!area.contains(rx, ry)) continue;
				int dx = Math.max(0, Math.min(DS4_MAX_X, Math.round(((rx - area.left) / w) * DS4_MAX_X)));
				int dy = Math.max(0, Math.min(DS4_MAX_Y, Math.round(((ry - area.top) / h) * DS4_MAX_Y)));
				if (!newF1) {
					newF1 = true;
					pid1 = ev.getPointerId(i);
					px1 = rx;
					py1 = ry;
					nx1 = dx;
					ny1 = dy;
				} else if (!newF2) {
					newF2 = true;
					nx2 = dx;
					ny2 = dy;
				}
			}
		}

		// Relative cumulative movement for MODE_MOUSE / Trackpad (never jumps when repositioning finger!)
		if (newF2) {
			hadMultiTouch = true;
		}
		if (newF1) {
			if (wasF1 && pid1 == lastPointerId1) {
				if (!newF2 && !hadMultiTouch) {
					if (type == Orientation.X || type == Orientation.Both) {
						ax += Math.round(((px1 - lastRelX) / w) * 2f * SLIDER_TOT);
					}
					if (type == Orientation.Y || type == Orientation.Both) {
						ay += Math.round(((py1 - lastRelY) / h) * 2f * SLIDER_TOT);
					}
				}
			} else {
				tapDownX = px1;
				tapDownY = py1;
				tapDownMs = now;
			}
			lastPointerId1 = pid1;
			lastRelX = px1;
			lastRelY = py1;
		} else if (wasF1) {
			lastPointerId1 = -1;
			if (!hadMultiTouch) {
				float moved = (float) Math.hypot(lastRelX - tapDownX, lastRelY - tapDownY);
				long dur = now - tapDownMs;
				if (moved < 18f && dur < 220) {
					// Quick tap fires tap-to-click pulse (DS4 touchpad click / Mouse left-click!)
					if (now - lastTapUpMs < 320 || dur < 180) {
						tapClickUntilMs = now + 90L;
					}
					lastTapUpMs = now;
				}
			}
			hadMultiTouch = false;
		}

		f1Down = newF1;
		f1X = nx1;
		f1Y = ny1;
		f2Down = newF2;
		f2X = nx2;
		f2Y = ny2;
		return newF1 || newF2;
	}

	@Override
	public int getExtraElementCount() {
		return f2Down ? 1 : 0;
	}

	@Override
	public void writeExtraBinary(java.nio.ByteBuffer buf) {
		if (!f2Down) return;
		buf.putInt(FLAG_TRACKPAD | FLAG_TP_F2);
		buf.putInt(f2X);
		buf.putInt(f2Y);
		buf.putInt(1);
	}

	@Override
	public void drawInArea(Canvas c, RectF area, PointF centre, boolean landscape) {
		float oldStroke = pThinBorder.getStrokeWidth();
		int oldAlpha = pThinBorder.getAlpha();
		pThinBorder.setStrokeWidth(1f);
		pThinBorder.setAlpha(isWhiteTheme ? 55 : 65);
		int cols = 10;
		int rows = 6;
		float stepX = area.width() / cols;
		float stepY = area.height() / rows;
		for (int i = 1; i < cols; i++) {
			float x = area.left + i * stepX;
			c.drawLine(x, area.top + 4f, x, area.bottom - 4f, pThinBorder);
		}
		for (int j = 1; j < rows; j++) {
			float y = area.top + j * stepY;
			c.drawLine(area.left + 4f, y, area.right - 4f, y, pThinBorder);
		}
		pThinBorder.setStrokeWidth(oldStroke);
		pThinBorder.setAlpha(oldAlpha);

		// Draw live finger contact dots (1 or 2 fingers, just like a DualSense capacitive surface!)
		if (f1Down) {
			float fx1 = area.left + (f1X / (float) DS4_MAX_X) * area.width();
			float fy1 = area.top + (f1Y / (float) DS4_MAX_Y) * area.height();
			c.drawCircle(fx1, fy1, 14f, pCyanGlow);
		}
		if (f2Down) {
			float fx2 = area.left + (f2X / (float) DS4_MAX_X) * area.width();
			float fy2 = area.top + (f2Y / (float) DS4_MAX_Y) * area.height();
			c.drawCircle(fx2, fy2, 14f, pCyanGlow);
		}
		if (isTouchClicked()) {
			float rad = Math.min(18f, Math.min(area.width(), area.height()) * 0.25f);
			c.drawRoundRect(area, rad, rad, pThinBorder);
		}
	}

	@Override
	public String getOutputString() {
		switch(type) {
		case X:
			return "{C" + ax + "}";
		case Y:
			return "{C" + ay + "}";
		case Both:
		default:
			return "{T" + ax + "," + ay + "}";
		}
	}
	
	private boolean newRun = true, tmpNewRun = true;

	@Override
	public void resetStickyLock() {
		tmpNewRun = true;
	}

	@Override
	public void finaliseState() {
		newRun = tmpNewRun;
		ax = (int) (tmpAx + startX);
		ay = (int) (tmpAy + startY);
	}

	@Override
	public void onMouseOn(ScreenInfo info, float x, float y) {
		PointF centre = pos.computeCentre(info);
		RectF area = pos.computeArea(info);
		final float tempXw = area.width() - (2 * SLIDER_GAP);
		final float tempYw = area.height() - (2 * SLIDER_GAP);
		
		if(type == Orientation.X || type == Orientation.Both) {
			tmpAx = ((float)(x - centre.x) / tempXw * 2f * SLIDER_TOT);
			if(tmpAx < -SLIDER_TOT)
				tmpAx = -SLIDER_TOT;
			else if(tmpAx > SLIDER_TOT)
				tmpAx = SLIDER_TOT;
		}
		if(type == Orientation.Y || type == Orientation.Both) {
			tmpAy = ((float)(y - centre.y) / tempYw * 2 * SLIDER_TOT);
			if(tmpAy < -SLIDER_TOT)
				tmpAy = -SLIDER_TOT;
			else if(tmpAy > SLIDER_TOT)
				tmpAy = SLIDER_TOT;
		}
		
		if(newRun) { // Reset, starting fresh if the start position wasn't anything
			newRun = false;
			startX = ax - tmpAx;
			startY = ay - tmpAy;
			startTmpAx = tmpAx;
			startTmpAy = tmpAy;
			startTime = System.nanoTime();
		}
		tmpNewRun = newRun;
	}

	@Override
	public void onMouseOff() {
		float dx = startTmpAx - tmpAx;
		float dy = startTmpAy - tmpAy;
		float dist = (float) Math.sqrt(dx * dx + dy * dy);
		float totalTime = (float)(System.nanoTime() - startTime) / 1000f / 1000f / 1000f;
		if(dist < CLICK_THRESHOLD && totalTime < CLICK_TIME) {
			if(callbacks != null)
				callbacks.tapDefaultButton();
		}
	}

	@Override
	int getFlags() {
		int extraFlags = 0;
		
		switch(type) {
		case X:
			extraFlags = FLAG_HAS_X_AXIS;
			break;
		case Y:
			extraFlags = FLAG_HAS_Y_AXIS;
			break;
		case Both:
			extraFlags = FLAG_HAS_X_AXIS | FLAG_HAS_Y_AXIS;
			break;
		}
		
		return FLAG_TRACKPAD | extraFlags;
	}

	@Override
	int getData1() {
		switch(type) {
		case X:
		case Both:
			return ax;
		default:
			return 0;
		}
	}

	@Override
	int getData2() {
		switch(type) {
		case Y:
		case Both:
			return ay;
		default:
			return 0;
		}
	}

	@Override
	int getData3() {
		// Pack pixel-exact PS4/PS5 DS4 Finger 1 coords:
		// bits 0..10  : x1 (0..1919)
		// bits 11..20 : y1 (0..941)
		// bit  21     : f1Down
		// bit  22     : tpClick (tap-to-click / DualSense physical click)
		int packed = (f1X & 0x7FF) | ((f1Y & 0x3FF) << 11);
		if (f1Down) packed |= (1 << 21);
		if (isTouchClicked()) packed |= (1 << 22);
		return packed;
	}
}

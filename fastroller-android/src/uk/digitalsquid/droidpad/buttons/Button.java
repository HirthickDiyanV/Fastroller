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

import android.graphics.Canvas;
import android.graphics.PointF;
import android.graphics.RectF;

public class Button extends Item {
	private static final long serialVersionUID = -7921469580817352801L;
	
	public final String text;
	public final int textSize;
	
	private boolean resetButton;
	private boolean confirmBeforeSend = false;
	private boolean longPressHold = false;
	private boolean repeatMode = false;
	private String xboxTarget = ""; // "", "A","B","X","Y","LB","RB","BACK","START","L3","R3","GUIDE","DPAD_UP","DPAD_DOWN","DPAD_LEFT","DPAD_RIGHT","NONE"
	private long pressStartMs = 0;
	private boolean latchedHold = false;
	private long lastRepeatToggleMs = 0;
	private boolean repeatPhase = true;
	private long lastConfirmTapMs = 0;
	
	protected boolean tmpSelected = false;
	
	/**
	 * When set, keeps the current selected state for one cycle.
	 * This is reset every cycle.
	 */
	protected boolean selectedOverride = false;

	public Button(int x, int y, int sx, int sy, String text) {
		this(x, y, sx, sy, text, TEXT_SIZE);
	}

	public Button(int x, int y, int sx, int sy, String text, int textSize) {
		super(x, y, sx, sy);
		this.text = text;
		this.textSize = textSize == 0 ?  TEXT_SIZE : textSize;
	}
	public Button(float x, float y, float sx, float sy, boolean free, String text, int textSize) {
		super(x, y, sx, sy, free);
		this.text = text;
		this.textSize = textSize == 0 ?  TEXT_SIZE : textSize;
	}

	@Override
	public void drawInArea(Canvas c, RectF area, PointF centre, boolean landscape) {
		float sz = Math.max(10f, Math.min(textSize, Math.min(area.width(), area.height()) * 0.42f));
		pTextS.setTextSize(sz);
		pText.setTextSize(sz);
		if(landscape) {
			c.rotate(90, centre.x, centre.y);
			c.drawText(text, centre.x, centre.y + (sz / 3f), isSelected() ? pTextS : pText);
			c.rotate(-90, centre.x, centre.y);
		} else {
			c.drawText(text, centre.x, centre.y + (sz / 3f), isSelected() ? pTextS : pText);
		}
	}

	@Override
	public String getOutputString() {
		return selected ? "1" : "0";
	}

	public boolean isConfirmBeforeSend() { return confirmBeforeSend; }
	public Button setConfirmBeforeSend(boolean v) { this.confirmBeforeSend = v; return this; }
	public boolean isLongPressHold() { return longPressHold; }
	public Button setLongPressHold(boolean v) { this.longPressHold = v; return this; }
	public boolean isRepeatMode() { return repeatMode; }
	public Button setRepeatMode(boolean v) { this.repeatMode = v; return this; }
	public String getXboxTarget() { return xboxTarget; }
	public Button setXboxTarget(String target) {
		this.xboxTarget = target != null ? target.trim().toUpperCase(java.util.Locale.US) : "";
		return this;
	}

	public static int xboxTargetToCode(String target) {
		if (target == null || target.length() == 0) return 0;
		if (target.equals("A")) return 1;
		if (target.equals("B")) return 2;
		if (target.equals("X")) return 3;
		if (target.equals("Y")) return 4;
		if (target.equals("LB")) return 5;
		if (target.equals("RB")) return 6;
		if (target.equals("BACK")) return 7;
		if (target.equals("START")) return 8;
		if (target.equals("L3") || target.equals("LS")) return 9;
		if (target.equals("R3") || target.equals("RS")) return 10;
		if (target.equals("GUIDE")) return 11;
		if (target.equals("DPAD_UP")) return 12;
		if (target.equals("DPAD_DOWN")) return 13;
		if (target.equals("DPAD_LEFT")) return 14;
		if (target.equals("DPAD_RIGHT")) return 15;
		if (target.equals("NONE")) return 16;
		if (target.equals("STEER")) return 17;
		if (target.equals("LT")) return 18;
		if (target.equals("RT")) return 19;
		return 0;
	}

	@Override
	public void resetStickyLock() {
		tmpSelected = latchedHold;
	}

	@Override
	public void finaliseState() {
		if (selectedOverride) {
			selected = true;
		} else if (repeatMode && tmpSelected) {
			long now = System.currentTimeMillis();
			if (now - lastRepeatToggleMs >= 90) {
				repeatPhase = !repeatPhase;
				lastRepeatToggleMs = now;
			}
			selected = repeatPhase;
		} else {
			selected = tmpSelected || latchedHold;
		}
	}

	@Override
	public void onMouseOn(ScreenInfo info, float x, float y) {
		long now = System.currentTimeMillis();
		if (pressStartMs == 0) {
			pressStartMs = now;
			if (longPressHold && latchedHold) {
				// Second tap releases latch
				latchedHold = false;
				tmpSelected = false;
				return;
			}
			if (confirmBeforeSend) {
				// Require double-tap within 900 ms
				if (now - lastConfirmTapMs > 900) {
					lastConfirmTapMs = now;
					return;
				}
				lastConfirmTapMs = 0;
			}
		} else if (longPressHold && !latchedHold && (now - pressStartMs >= 450)) {
			latchedHold = true;
		}
		tmpSelected = true;
	}

	@Override
	public void onMouseOff() {
		pressStartMs = 0;
		repeatPhase = true;
		if (!longPressHold) latchedHold = false;
	}

	@Override
	int getFlags() {
		return FLAG_BUTTON | (resetButton ? FLAG_IS_RESET : 0);
	}

	/**
	 * Data 1 is the button's on/off state
	 */
	@Override
	int getData1() {
		int result = selected ? 1 : 0;
		if(selectedOverride) {
			selectedOverride = false;
			selected = false;
		}
		return result;
	}

	@Override
	int getData2() {
		return xboxTargetToCode(xboxTarget);
	}

	@Override
	int getData3() {
		return 0;
	}

	public boolean isResetButton() {
		return resetButton;
	}

	/**
	 * Returns this for chaining
	 * @param resetButton
	 * @return this
	 */
	public Button setResetButton(boolean resetButton) {
		this.resetButton = resetButton;
		return this;
	}
}

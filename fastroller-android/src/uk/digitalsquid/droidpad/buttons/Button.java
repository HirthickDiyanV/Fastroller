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
    private boolean spring;
    public Button setSpring(boolean value){ spring=value; return this; }
    private int dialSteps=-1;
    private String dialKeys="V/C";
    public Button setDial(int count,String keys){
        dialSteps=count;
        dialKeys=keys;
        return this;
    }
    private transient volatile ErsDial dial;
    private transient int sampledDialCode;
    public ErsDial dial() { return dial; }
	public final int textSize;
	
	private boolean resetButton;
	private boolean confirmBeforeSend = false;
	private boolean longPressHold = false;
	private boolean repeatMode = false;
	private String xboxTarget = ""; // "", "A","B","X","Y","LB","RB","BACK","START","L3","R3","GUIDE","DPAD_*","LT","RT","NONE","STEER", or combo "Y+B" (up to 4)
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
		if (dialSteps>=2 || (dialSteps<0 && "ERS".equalsIgnoreCase(text) && xboxTarget.startsWith("KEY_"))) {
            if (dial==null) {
                ErsDial created=new ErsDial().setSpring(spring);
                created.configure(text,dialSteps<0?12:dialSteps,dialKeys);
                dial=created;
            }
            dial.draw(c,area);
            return;
        }
        float sz = Math.max(10f, Math.min(textSize, Math.min(area.width(), area.height()) * 0.42f));
		android.graphics.Paint label = isSelected() ? pTextS : pText;
        label.setTextAlign(android.graphics.Paint.Align.CENTER);
        label.setTextSize(sz);
        float limit = (landscape ? area.height() : area.width()) * .92f;
        float measured = label.measureText(text);
        if(measured>limit) sz *= limit/measured;
        pTextS.setTextSize(sz);
		pText.setTextSize(sz);
		if(landscape) {
			c.rotate(90, centre.x, centre.y);
			c.drawText(text, centre.x, centre.y - (label.ascent()+label.descent())/2f, label);
			c.rotate(-90, centre.x, centre.y);
		} else {
			c.drawText(text, centre.x, centre.y - (label.ascent()+label.descent())/2f, label);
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

	public static int xboxSingleCode(String token) {
		if (token == null) return 0;
		String t = token.trim().toUpperCase(java.util.Locale.US);
		if (t.length() == 0) return 0;
		if (t.startsWith("KEY_")) {
            int key = java.util.Arrays.asList(WINDOWS_KEYS).indexOf(t);
            return key < 0 ? 16 : 64 + key;
        }
        if (t.equals("A") || t.equals("CROSS")) return 1;
		if (t.equals("B") || t.equals("CIRCLE")) return 2;
		if (t.equals("X") || t.equals("SQUARE")) return 3;
		if (t.equals("Y") || t.equals("TRIANGLE")) return 4;
		if (t.equals("LB") || t.equals("L1")) return 5;
		if (t.equals("RB") || t.equals("R1")) return 6;
		if (t.equals("BACK") || t.equals("SELECT") || t.equals("SHARE") || t.equals("CREATE")) return 7;
		if (t.equals("START") || t.equals("OPTIONS")) return 8;
		if (t.equals("L3") || t.equals("LS")) return 9;
		if (t.equals("R3") || t.equals("RS")) return 10;
		if (t.equals("GUIDE") || t.equals("PS") || t.equals("HOME")) return 11;
		if (t.equals("DPAD_UP") || t.equals("UP")) return 12;
		if (t.equals("DPAD_DOWN") || t.equals("DOWN")) return 13;
		if (t.equals("DPAD_LEFT") || t.equals("LEFT")) return 14;
		if (t.equals("DPAD_RIGHT") || t.equals("RIGHT")) return 15;
		if (t.equals("NONE")) return 16;
		if (t.equals("STEER")) return 17;
		if (t.equals("LT") || t.equals("L2")) return 18;
		if (t.equals("RT") || t.equals("R2")) return 19;
		if (t.equals("TP_CLICK") || t.equals("TOUCHPAD_CLICK") || t.equals("TOUCHPAD")) return 20;
		return 0;
	}

	private static final String[] WINDOWS_KEYS = {"KEY_A", "KEY_B", "KEY_C", "KEY_D", "KEY_E", "KEY_F", "KEY_G", "KEY_H", "KEY_I", "KEY_J", "KEY_K", "KEY_L", "KEY_M", "KEY_N", "KEY_O", "KEY_P", "KEY_Q", "KEY_R", "KEY_S", "KEY_T", "KEY_U", "KEY_V", "KEY_W", "KEY_X", "KEY_Y", "KEY_Z", "KEY_0", "KEY_1", "KEY_2", "KEY_3", "KEY_4", "KEY_5", "KEY_6", "KEY_7", "KEY_8", "KEY_9", "KEY_F1", "KEY_F2", "KEY_F3", "KEY_F4", "KEY_F5", "KEY_F6", "KEY_F7", "KEY_F8", "KEY_F9", "KEY_F10", "KEY_F11", "KEY_F12", "KEY_SPACE", "KEY_ENTER", "KEY_UP", "KEY_DOWN", "KEY_LEFT", "KEY_RIGHT"};

	public static int[] xboxTargetToCodes(String target) {
		if (target == null || target.trim().length() == 0) return new int[] { 0 };
		String[] parts = target.split("[+,]");
		int[] tmp = new int[4];
		int count = 0;
		for (int i = 0; i < parts.length && count < 4; i++) {
			int code = xboxSingleCode(parts[i]);
			if (code > 0) {
				boolean dup = false;
				for (int j = 0; j < count; j++) {
					if (tmp[j] == code) { dup = true; break; }
				}
				if (!dup) tmp[count++] = code;
			}
		}
		if (count == 0) return new int[] { 0 };
		int[] out = new int[count];
		System.arraycopy(tmp, 0, out, 0, count);
		return out;
	}

	public static int xboxTargetToCode(String target) {
		return xboxTargetToCodes(target)[0];
	}

	/**
	 * Pack extra simultaneous combo target codes (2nd..4th) into Element.data3:
	 * byte0 = code2, byte1 = code3, byte2 = code4 (0 when single button).
	 */
	public static int xboxTargetToExtraData3(String target) {
		int[] codes = xboxTargetToCodes(target);
		int extra = 0;
		if (codes.length > 1) extra |= (codes[1] & 0xFF);
		if (codes.length > 2) extra |= (codes[2] & 0xFF) << 8;
		if (codes.length > 3) extra |= (codes[3] & 0xFF) << 16;
		return extra;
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
		if(dial!=null) {
            sampledDialCode=dial.code();
            return sampledDialCode==16 ? 0 : 1;
        }
        int result = selected ? 1 : 0;
		if(selectedOverride) {
			selectedOverride = false;
			selected = false;
		}
		return result;
	}

	@Override
	int getData2() {
		return dial==null ? xboxTargetToCode(xboxTarget) : sampledDialCode;
	}

	@Override
	int getData3() {
		return dial==null ? xboxTargetToExtraData3(xboxTarget) : 0;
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

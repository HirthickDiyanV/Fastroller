/*  This file is part of DroidPad / Fastroller. */

package uk.digitalsquid.droidpad;

import uk.digitalsquid.droidpad.buttons.Item;
import uk.digitalsquid.droidpad.buttons.Item.ScreenInfo;
import uk.digitalsquid.droidpad.buttons.Layout;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.buttons.Slider;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Shader;
import android.preference.PreferenceManager;
import android.util.AttributeSet;
import android.view.MotionEvent;
import android.view.View;

/**
 * Renders controls with dark cyan/navy Fastroller theme and rock-solid multi-touch
 * spring-return handling (releasing a slider/pedal ALWAYS snaps back to 0).
 */
public class ButtonView extends View implements LogTag, UICallbacks
{
	private boolean landscape;
	private Layout layout = new Layout();
	Buttons parent;
	
	private float scale = 1;
	private final Paint pBg = new Paint();
	private float lastBgW = -1, lastBgH = -1;
	private ScreenInfo tmpScreenInfo = new ScreenInfo();

	public ButtonView(Context context, AttributeSet attrib) {
		super(context, attrib);
		if (isInEditMode()) return;
		landscape = false;
	}
	
	public ButtonView(Context context) {
		super(context);
		if (isInEditMode()) return;
		landscape = false;
	}
	
	public void setModeSpec(Buttons parent, ModeSpec mode) {
		if (mode == null) {
			mode = new ModeSpec();
			mode.setLayout(new Layout());
		}
		// Fixed inverted boolean: pref "axesfloat" = true means "Return axes to center" -> axesFloat (sticky) = false
		boolean returnToCenter = PreferenceManager.getDefaultSharedPreferences(getContext()).getBoolean("axesfloat", true);
		
		this.parent = parent;
		layout = mode.getLayout();
		layout.setUiCallbacks(this);
		
		for (Item item : layout) {
			if (item instanceof Slider) {
				((Slider) item).setAxesFloat(!returnToCenter);
			}
		}
		
		landscape = mode.isLandscape();
		parent.sendEvent(layout);
	}
	
	@Override
	public void onDraw(Canvas canvas) {
		super.onDraw(canvas);
		scale = getResources().getDisplayMetrics().density;
		
		float width = (float) canvas.getWidth() / scale;
		float height = (float) canvas.getHeight() / scale;
		
		canvas.scale(scale, scale);

		if (width != lastBgW || height != lastBgH) {
			pBg.setShader(new LinearGradient(0, 0, width, height, 0xFF040812, 0xFF08242C, Shader.TileMode.CLAMP));
			lastBgW = width;
			lastBgH = height;
		}
		canvas.drawRect(0, 0, width, height, pBg);
		if (isInEditMode()) return;

		float widthIter = width / layout.getWidth();
		float heightIter = height / layout.getHeight();
		tmpScreenInfo.set(width, height, widthIter, heightIter, landscape);
		
		for (Item item : layout) {
			item.draw(canvas, tmpScreenInfo);
		}
	}

	private void processPoint(float x, float y, boolean up) {
		x /= scale;
		y /= scale;
		for (Item item : layout) {
			if (item.pointIsInArea(tmpScreenInfo, x, y)) {
				if (!up) {
					item.onMouseOn(tmpScreenInfo, x, y);
				} else {
					item.onMouseOff();
					item.resetStickyLock();
				}
			}
		}
	}
	
	private void resetItemSticky() {
		for (Item item : layout) {
			item.resetStickyLock();
		}
	}
	
	private void finaliseItemState() {
		for (Item item : layout) {
			item.finaliseState();
		}
	}
	
	@Override
	public boolean onTouchEvent(MotionEvent event) {
		super.onTouchEvent(event);
		
		int actionCode = event.getActionMasked();
		int actionIndex = event.getActionIndex();

		// Always rebuild active item states from currently-down pointers.
		// This guarantees pedals/sliders ALWAYS snap back to 0 on release,
		// even if the finger slid outside the control before lifting!
		if (actionCode == MotionEvent.ACTION_UP || actionCode == MotionEvent.ACTION_POINTER_UP) {
			processPoint(event.getX(actionIndex), event.getY(actionIndex), true);
		}

		resetItemSticky();
		if (actionCode != MotionEvent.ACTION_CANCEL) {
			int skipIdx = (actionCode == MotionEvent.ACTION_UP || actionCode == MotionEvent.ACTION_POINTER_UP)
					? actionIndex : -1;
			for (int i = 0; i < event.getPointerCount(); i++) {
				if (i == skipIdx) continue;
				processPoint(event.getX(i), event.getY(i), false);
			}
		}
		
		if (parent != null) parent.sendEvent(layout);
		
		finaliseItemState();
		if (parent != null) parent.notifyInputChanged();
		
		invalidate();
		return true;
	}

	Layout getLayout() {
		return layout;
	}

	@Override
	public void refreshScreen() {
		postInvalidate();
	}
}

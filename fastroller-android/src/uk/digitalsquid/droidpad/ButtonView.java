/*  This file is part of DroidPad / Fastroller. */

package uk.digitalsquid.droidpad;

import uk.digitalsquid.droidpad.buttons.HudWidget;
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
	private final Paint pHudFill = new Paint(Paint.ANTI_ALIAS_FLAG);
	private final Paint pHudBorder = new Paint(Paint.ANTI_ALIAS_FLAG);
	private final Paint pLed = new Paint(Paint.ANTI_ALIAS_FLAG);
	private final Paint pHudText = new Paint(Paint.ANTI_ALIAS_FLAG);
	private int dialId = -1;
    private uk.digitalsquid.droidpad.buttons.Button dialButton;
    private int dashId = -1;
    private float dashX, dashY;
    private HudWidget dashboard;
    private final android.graphics.RectF tmpRect = new android.graphics.RectF();
	private float lastBgW = -1, lastBgH = -1;
	private ScreenInfo tmpScreenInfo = new ScreenInfo();
	/** Captured pedals (and joysticks when drag-lock is ON) indexed by pointerId so sliding outside keeps tracking until release! */
	private final Item[] capturedPedals = new Item[16];
	private boolean joystickDragLock = true;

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
		joystickDragLock = PreferenceManager.getDefaultSharedPreferences(getContext()).getBoolean("joystick_drag_lock", true);
		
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
		
		boolean white = AppTheme.isWhite(getContext());
		Item.applyTheme(white);
		canvas.scale(scale, scale);

		canvas.drawColor(AppTheme.bg(white));
		if (isInEditMode()) return;

		float widthIter = width / layout.getWidth();
		float heightIter = height / layout.getHeight();
		tmpScreenInfo.set(width, height, widthIter, heightIter, landscape);
		
		for (Item item : layout) {
			item.draw(canvas, tmpScreenInfo);
		}
		drawTelemetryHud(canvas, width, height);
	}

	@Override
	protected void onAttachedToWindow() {
		super.onAttachedToWindow();
		BGService.TELEMETRY.view = this;
	}

	@Override
	protected void onDetachedFromWindow() {
		if (BGService.TELEMETRY.view == this) {
			BGService.TELEMETRY.view = null;
		}
		super.onDetachedFromWindow();
	}

	private void drawTelemetryHud(Canvas c, float w, float h) {
		// If the layout contains editable HudWidget items, they already draw themselves at their exact positions!
		if (layout != null) {
			for (Item item : layout) {
				if (item instanceof HudWidget) return;
			}
		}
		BGService.TelemetryState t = BGService.TELEMETRY;
		if (t.lastUpdateMs == 0 || (System.currentTimeMillis() - t.lastUpdateMs) > 2500) return;
		if ((t.flags & 0x40) == 0) return;
		tmpRect.set(w * 0.25f, h * 0.004f, w * 0.75f, Math.max(h * 0.004f + 8f, h * 0.028f));
		HudWidget.drawHudContent(c, tmpRect, "hud_rpm", true, t.speed, t.gear, t.rpmPct, t.rpmBits, t.ersPct, t.ersMode, t.flags, pHudFill, pHudBorder, pLed, pHudText, tmpRect);
		tmpRect.set(w * 0.405f, h * 0.286f, w * 0.595f, h * 0.354f);
		HudWidget.drawHudContent(c, tmpRect, "hud_pod", true, t.speed, t.gear, t.rpmPct, t.rpmBits, t.ersPct, t.ersMode, t.flags, pHudFill, pHudBorder, pLed, pHudText, tmpRect);
	}

	private boolean processPoint(float x, float y, boolean up) {
		x /= scale;
		y /= scale;
		boolean hit = false;
		for (Item item : layout) {
			if (item instanceof uk.digitalsquid.droidpad.buttons.TouchPanel) continue;
			if (item.pointIsInArea(tmpScreenInfo, x, y)) {
				hit = true;
				if (!up) {
					item.onMouseOn(tmpScreenInfo, x, y);
				} else {
					item.onMouseOff();
					item.resetStickyLock();
				}
			}
		}
		return hit;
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
        if(actionCode==MotionEvent.ACTION_CANCEL && dialId!=-1)dialButton.dial().finish(0);
        if (actionCode == MotionEvent.ACTION_DOWN || actionCode == MotionEvent.ACTION_CANCEL) dialId = -1;
        if (actionCode == MotionEvent.ACTION_DOWN) dashId = -1;

		// Always rebuild active item states from currently-down pointers.
		// This guarantees pedals/sliders ALWAYS snap back to 0 on release,
		// even if the finger slid outside the control before lifting!
		// Feed exact multi-touch pointers to TouchPanel(s) for true 2-finger PS4/PS5 touchpad + smooth trackpad
		int skipIdx = (actionCode == MotionEvent.ACTION_UP || actionCode == MotionEvent.ACTION_POINTER_UP)
				? actionIndex : -1;
		for (Item item : layout) {
			if (item instanceof uk.digitalsquid.droidpad.buttons.TouchPanel) {
				item.onMultiTouch(tmpScreenInfo, event, actionCode == MotionEvent.ACTION_CANCEL ? -2 : skipIdx, scale);
			}
		}

		if (actionCode == MotionEvent.ACTION_DOWN || actionCode == MotionEvent.ACTION_POINTER_DOWN) {
			int downPid = event.getPointerId(actionIndex);
			if (downPid >= 0 && downPid < capturedPedals.length) {
				float dx = event.getX(actionIndex) / scale;
				float dy = event.getY(actionIndex) / scale;
				capturedPedals[downPid] = null;
                for (Item candidate : layout) {
                    if (candidate instanceof uk.digitalsquid.droidpad.buttons.Button && dialId<0 &&
                        ((uk.digitalsquid.droidpad.buttons.Button)candidate).dial()!=null &&
                        candidate.pointIsInArea(tmpScreenInfo,dx,dy)) {
                        dialButton=(uk.digitalsquid.droidpad.buttons.Button)candidate;
                        dialId=downPid;
                        dialButton.dial().begin(dx,dy);
                        break;
                    }
                    if (candidate instanceof uk.digitalsquid.droidpad.buttons.Button &&
                        "MFD".equalsIgnoreCase(((uk.digitalsquid.droidpad.buttons.Button)candidate).text) &&
                        candidate.pointIsInArea(tmpScreenInfo,dx,dy)) {
                        for (Item target : layout)
                            if (target instanceof HudWidget) ((HudWidget)target).openMfd();
                        break;
                    }
                }
                for (Item candidate : layout) {
                    if (candidate instanceof HudWidget && ((HudWidget)candidate).capture(dx,dy) && dashId < 0) {
                        dashboard = (HudWidget)candidate;
                        dashId = downPid;
                        dashX = dx;
                        dashY = dy;
                    }
                }
				for (Item item : layout) {
					if (item instanceof Slider
							&& (((Slider) item).isPedal() || joystickDragLock)
							&& item.pointIsInArea(tmpScreenInfo, dx, dy)) {
						capturedPedals[downPid] = item;
						break;
					}
				}
			}
		}

		if (actionCode == MotionEvent.ACTION_UP || actionCode == MotionEvent.ACTION_POINTER_UP) {
			int upPid = event.getPointerId(actionIndex);
            boolean releasingDial = upPid==dialId;
            if (releasingDial) {
                dialButton.dial().move(event.getX(actionIndex)/scale,event.getY(actionIndex)/scale);
                dialButton.dial().finish(uk.digitalsquid.droidpad.buttons.Button.xboxTargetToCode(dialButton.getXboxTarget()));
                dialId=-1;
            }
            if (upPid == dashId) {
                dashboard.swipe(dashX,dashY,event.getX(actionIndex)/scale-dashX,event.getY(actionIndex)/scale-dashY);
                dashId = -1;
            }
			if (upPid >= 0 && upPid < capturedPedals.length && capturedPedals[upPid] != null) {
				capturedPedals[upPid].onMouseOff();
				capturedPedals[upPid].resetStickyLock();
				capturedPedals[upPid] = null;
			}
			if (!releasingDial) processPoint(event.getX(actionIndex), event.getY(actionIndex), true);
		} else if (actionCode == MotionEvent.ACTION_CANCEL) {
			for (int k = 0; k < capturedPedals.length; k++) {
				capturedPedals[k] = null;
			}
		}

		resetItemSticky();
		if (actionCode == MotionEvent.ACTION_CANCEL) dashId = -1;
		if (actionCode != MotionEvent.ACTION_CANCEL) {
			for (int i = 0; i < event.getPointerCount(); i++) {
				if (i == skipIdx) continue;
				int pid = event.getPointerId(i);
                if (pid == dashId) continue;
                if (pid==dialId) {
                    dialButton.dial().move(event.getX(i)/scale,event.getY(i)/scale);
                    continue;
                }
				Item cap = (pid >= 0 && pid < capturedPedals.length) ? capturedPedals[pid] : null;
				if (cap != null) {
					cap.onMouseOn(tmpScreenInfo, event.getX(i) / scale, event.getY(i) / scale);
				} else {
					processPoint(event.getX(i), event.getY(i), false);
				}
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

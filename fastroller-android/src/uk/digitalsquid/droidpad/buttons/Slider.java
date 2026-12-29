/*  This file is part of DroidPad / Fastroller. */

package uk.digitalsquid.droidpad.buttons;

import android.graphics.Canvas;
import android.graphics.PointF;
import android.graphics.RectF;

public class Slider extends Item {
	
	private static final long serialVersionUID = -7180651801411890289L;

	public static final int SLIDER_TOT = 16384;
	public static final int SLIDER_CUTOFF = 700;
	/** Bottom rest cushion (0% locked cleanly without lifting off the screen). */
	public static final float PEDAL_BOTTOM_DEAD = 0.06f;
	/** Default top full-throttle hold cushion (empty space above 100% inside the pedal card). */
	public static final float PEDAL_TOP_HOLD = 0.16f;

	/** Maps raw pedal track ratio [0..1] to output [0..1] with bottom 0% rest and configurable top 100% hold zone. */
	public static float mapPedalRawToValue(float raw, float topHold) {
		float th = Math.max(0f, Math.min(0.45f, topHold));
		if (raw <= PEDAL_BOTTOM_DEAD) return 0f;
		if (raw >= 1f - th) return 1f;
		float span = Math.max(0.05f, 1f - PEDAL_BOTTOM_DEAD - th);
		return (raw - PEDAL_BOTTOM_DEAD) / span;
	}

	public static float mapPedalRawToValue(float raw) {
		return mapPedalRawToValue(raw, PEDAL_TOP_HOLD);
	}
	
	public static final int SLIDER_GAP = 14;
	public static final int SLIDER_SIZE = 14;
	
	public final Orientation type;
	
	public int ax;
	public int ay;
	
	private float tmpAx, tmpAy;
	private boolean pedal = false;
	private float topHoldPct = PEDAL_TOP_HOLD; // 0.00 .. 0.45 empty space above 100%
	private boolean axesFloat = false;
	private boolean autoReset = true;
	private float autoResetPos = -1.0f; // -1.00 (bottom/0%) .. 0.00 (center) .. +1.00 (top/100%)
	private int rotation = 0;           // 0, 90, 180, 270
	private String axisTarget = "";     // legacy single-axis: "", "lt", "rt", "lx", "ly", "rx", "ry", "none"
	private String axisXTarget = "";    // explicit X-axis target for X or Both sliders
	private String axisYTarget = "";    // explicit Y-axis target for Y or Both sliders
	private String label = "";

	public Slider(int x, int y, int sx, int sy, Orientation type) {
		super(x, y, sx, sy);
		this.type = type;
	}

	public Slider(float x, float y, float sx, float sy, boolean free, Orientation type) {
		super(x, y, sx, sy, free);
		this.type = type;
	}

	public boolean isPedal() {
		return pedal;
	}

	public float getTopHoldPct() {
		return topHoldPct;
	}

	public Slider setTopHoldPct(float topHoldPct) {
		this.topHoldPct = Math.max(0f, Math.min(0.45f, topHoldPct));
		return this;
	}

	/**
	 * When true, this slider behaves as a 0% -> 100% spring-return pedal
	 * (resting at 0 at the bottom/left and immediately snapping back to 0 on release).
	 */
	public Slider setPedal(boolean pedal) {
		this.pedal = pedal;
		if (pedal && this.autoResetPos == 0.0f) {
			this.autoResetPos = -1.0f;
		} else if (!pedal && this.autoResetPos == -1.0f) {
			this.autoResetPos = 0.0f;
		}
		return this;
	}

	public Slider setLabel(String label) {
		this.label = label != null ? label : "";
		return this;
	}

	public Slider setAutoReset(boolean autoReset, float autoResetPos) {
		this.autoReset = autoReset;
		this.autoResetPos = Math.max(-1f, Math.min(1f, autoResetPos));
		return this;
	}

	public boolean isAutoReset() {
		return autoReset;
	}

	public float getAutoResetPos() {
		return autoResetPos;
	}

	public Slider setRotation(int rotation) {
		this.rotation = ((rotation % 360) + 360) % 360;
		return this;
	}

	public int getRotation() {
		return rotation;
	}

	public Slider setAxisTarget(String axisTarget) {
		this.axisTarget = axisTarget != null ? axisTarget : "";
		if (type == Orientation.X && this.axisXTarget.length() == 0) {
			this.axisXTarget = this.axisTarget;
		} else if (type == Orientation.Y && this.axisYTarget.length() == 0) {
			this.axisYTarget = this.axisTarget;
		}
		return this;
	}

	public String getAxisTarget() {
		return axisTarget;
	}

	public Slider setAxisXTarget(String axisXTarget) {
		this.axisXTarget = axisXTarget != null ? axisXTarget : "";
		return this;
	}

	public String getAxisXTarget() {
		return axisXTarget;
	}

	public Slider setAxisYTarget(String axisYTarget) {
		this.axisYTarget = axisYTarget != null ? axisYTarget : "";
		return this;
	}

	public String getAxisYTarget() {
		return axisYTarget;
	}

	private static int axisTargetToCode(String target) {
		if (target == null) return 0;
		String t = target.trim().toLowerCase();
		if (t.equals("lx")) return 1;
		if (t.equals("ly")) return 2;
		if (t.equals("rx")) return 3;
		if (t.equals("ry")) return 4;
		if (t.equals("lt")) return 5;
		if (t.equals("rt")) return 6;
		if (t.equals("none")) return 7;
		return 0;
	}

	public String getLabel() {
		return label;
	}

	@Override
	protected void drawInternal(Canvas c, RectF area, PointF centre, boolean landscape) {
		if (pedal) {
			float r = Math.min(48f, Math.min(area.width(), area.height()) * 0.35f);
			c.drawRoundRect(area, r, r, pCardFill);
			c.drawRoundRect(area, r, r, bp);
		} else if (type == Orientation.Both) {
			float rad = Math.min(area.width(), area.height()) * 0.46f;
			c.drawCircle(centre.x, centre.y, rad, pCardFill);
			c.drawCircle(centre.x, centre.y, rad, bp);
		} else {
			super.drawInternal(c, area, centre, landscape);
		}
	}

	@Override
	public void drawInArea(Canvas c, RectF area, PointF centre, boolean landscape) {
		if (pedal && type == Orientation.Y) {
			float rawTop = area.top + SLIDER_GAP;
			float bot = area.bottom - SLIDER_GAP;
			float fullH = Math.max(10f, bot - rawTop);
			// End visible track early, leaving clean empty resting space above 100% inside the card
			float top = rawTop + fullH * topHoldPct;
			float trackH = Math.max(10f, bot - top);
			float trackW = Math.max(10f, Math.min(20f, area.width() * 0.14f));
			float norm = Math.max(0f, Math.min(1f, (float) ay / (float) SLIDER_TOT));
			float posY = bot - norm * trackH;

			RectF track = new RectF(centre.x - trackW / 2f, top, centre.x + trackW / 2f, bot);
			c.drawRoundRect(track, trackW / 2f, trackW / 2f, pTealTrack);

			if (norm > 0.01f) {
				RectF fill = new RectF(centre.x - trackW / 2f, posY, centre.x + trackW / 2f, bot);
				c.drawRoundRect(fill, trackW / 2f, trackW / 2f, pCyanGlow);
			}

			// Horizontal glowing handle bar (exact clean pedal look)
			float barHalfW = Math.max(trackW * 1.4f, Math.min(area.width() * 0.28f, 36f));
			RectF bar = new RectF(centre.x - barHalfW, posY - 4f, centre.x + barHalfW, posY + 4f);
			c.drawRoundRect(bar, 4f, 4f, pCyanGlow);

			// Small top cap dot
			c.drawCircle(centre.x, top + trackW * 0.45f, 3f, pThinBorder);
			if (label.length() > 0) {
				pText.setTextSize(12);
				c.drawText(label, centre.x, bot + 10f, pText);
			}
			return;
		}

		if (pedal && type == Orientation.X) {
			float left = area.left + SLIDER_GAP;
			float rawRight = area.right - SLIDER_GAP;
			float fullW = Math.max(10f, rawRight - left);
			// End visible horizontal track early, leaving clean empty resting space past 100%
			float right = rawRight - fullW * topHoldPct;
			float trackW = Math.max(10f, right - left);
			float trackH = Math.max(10f, Math.min(20f, area.height() * 0.22f));
			float norm = Math.max(0f, Math.min(1f, (float) ax / (float) SLIDER_TOT));
			float posX = left + norm * trackW;

			RectF track = new RectF(left, centre.y - trackH / 2f, right, centre.y + trackH / 2f);
			c.drawRoundRect(track, trackH / 2f, trackH / 2f, pTealTrack);
			if (norm > 0.01f) {
				RectF fill = new RectF(left, centre.y - trackH / 2f, posX, centre.y + trackH / 2f);
				c.drawRoundRect(fill, trackH / 2f, trackH / 2f, pCyanGlow);
			}
			RectF bar = new RectF(posX - 4f, centre.y - trackH * 1.3f, posX + 4f, centre.y + trackH * 1.3f);
			c.drawRoundRect(bar, 4f, 4f, pCyanGlow);
			return;
		}

		// Centered slider / circular 360-degree joystick
		float knobR = Math.max(10f, Math.min(SLIDER_SIZE, Math.min(area.width(), area.height()) * 0.22f));
		float posOnScreenX;
		float posOnScreenY;
		if (type == Orientation.Both) {
			float rad = Math.min(area.width(), area.height()) * 0.46f;
			float maxR = Math.max(8f, rad - knobR * 0.7f);
			float nx = (float) ax / (float) SLIDER_TOT;
			float ny = (float) ay / (float) SLIDER_TOT;
			float len = (float) Math.sqrt(nx * nx + ny * ny);
			if (len > 1f) {
				nx /= len;
				ny /= len;
			}
			posOnScreenX = centre.x + nx * maxR;
			posOnScreenY = centre.y + ny * maxR;
		} else {
			float tempXw = Math.max(10f, area.width() - (2 * SLIDER_GAP));
			float tempYw = Math.max(10f, area.height() - (2 * SLIDER_GAP));
			posOnScreenX = ((float) ax / (float) SLIDER_TOT * tempXw / 2f) + centre.x;
			posOnScreenY = ((float) ay / (float) SLIDER_TOT * tempYw / 2f) + centre.y;
			if (type == Orientation.X) {
				c.drawLine(area.left + SLIDER_GAP, centre.y, area.right - SLIDER_GAP, centre.y, pTealTrack);
			}
			if (type == Orientation.Y) {
				c.drawLine(centre.x, area.top + SLIDER_GAP, centre.x, area.bottom - SLIDER_GAP, pTealTrack);
			}
		}
		c.drawCircle(posOnScreenX, posOnScreenY, knobR, pCyanGlow);
	}

	@Override
	public String getOutputString() {
		switch (type) {
		case X:
			return "{S" + ax + "}";
		case Y:
			return "{S" + ay + "}";
		case Both:
		default:
			return "{A" + ax + "," + ay + "}";
		}
	}
	
	public void setAxesFloat(boolean axesFloat) {
		this.axesFloat = axesFloat;
	}

	@Override
	public void resetStickyLock() {
		if (pedal) {
			if (autoReset) {
				float norm = (autoResetPos + 1f) * 0.5f;
				int rest = Math.round(Math.max(0f, Math.min(1f, norm)) * SLIDER_TOT);
				tmpAx = (type == Orientation.X) ? rest : 0;
				tmpAy = (type == Orientation.Y) ? rest : 0;
			}
		} else if (autoReset && !axesFloat) {
			int rest = Math.round(autoResetPos * SLIDER_TOT);
			tmpAx = (type == Orientation.X) ? rest : 0;
			tmpAy = (type == Orientation.Y) ? rest : 0;
		}
	}

	@Override
	public void finaliseState() {
		ax = (int) tmpAx;
		ay = (int) tmpAy;
	}

	@Override
	public void onMouseOn(ScreenInfo info, float x, float y) {
		PointF centre = pos.computeCentre(info);
		RectF area = pos.computeArea(info);
		float tempXw = Math.max(1f, area.width() - (2 * SLIDER_GAP));
		float tempYw = Math.max(1f, area.height() - (2 * SLIDER_GAP));
		
		if (pedal) {
			if (type == Orientation.X) {
				float raw = (x - (area.left + SLIDER_GAP)) / tempXw;
				float norm = mapPedalRawToValue(raw, topHoldPct);
				tmpAx = norm * SLIDER_TOT;
				ax = (int) tmpAx;
			}
			if (type == Orientation.Y) {
				float raw = ((area.bottom - SLIDER_GAP) - y) / tempYw;
				float norm = mapPedalRawToValue(raw, topHoldPct);
				tmpAy = norm * SLIDER_TOT;
				ay = (int) tmpAy;
			}
			return;
		}

		if (type == Orientation.Both) {
			// Circle rim = 100% maximum in every direction (outside is pure runoff area for thumbs)
			float rad = Math.min(area.width(), area.height()) * 0.46f;
			float knobR = Math.max(10f, Math.min(SLIDER_SIZE, Math.min(area.width(), area.height()) * 0.22f));
			float maxR = Math.max(8f, rad - knobR * 0.7f);
			float dx = x - centre.x;
			float dy = y - centre.y;
			float dist = (float) Math.sqrt(dx * dx + dy * dy);
			float nx, ny;
			if (dist > maxR) {
				nx = dx / dist;
				ny = dy / dist;
			} else {
				nx = dx / maxR;
				ny = dy / maxR;
			}
			tmpAx = nx * SLIDER_TOT;
			tmpAy = ny * SLIDER_TOT;
			ax = (int) tmpAx;
			ay = (int) tmpAy;
			return;
		}

		if (type == Orientation.X) {
			tmpAx = ((x - centre.x) / tempXw * 2f * SLIDER_TOT);
			if (tmpAx < -SLIDER_TOT) tmpAx = -SLIDER_TOT;
			else if (tmpAx > SLIDER_TOT) tmpAx = SLIDER_TOT;
			ax = (int) tmpAx;
		}
		if (type == Orientation.Y) {
			tmpAy = ((y - centre.y) / tempYw * 2f * SLIDER_TOT);
			if (tmpAy < -SLIDER_TOT) tmpAy = -SLIDER_TOT;
			else if (tmpAy > SLIDER_TOT) tmpAy = SLIDER_TOT;
			ay = (int) tmpAy;
		}
	}

	@Override
	public void onMouseOff() {
		if (pedal) {
			if (autoReset) {
				float norm = (autoResetPos + 1f) * 0.5f;
				int rest = Math.round(Math.max(0f, Math.min(1f, norm)) * SLIDER_TOT);
				tmpAx = (type == Orientation.X) ? rest : 0;
				tmpAy = (type == Orientation.Y) ? rest : 0;
				ax = (int) tmpAx;
				ay = (int) tmpAy;
			}
		} else if (autoReset && !axesFloat) {
			int rest = Math.round(autoResetPos * SLIDER_TOT);
			tmpAx = (type == Orientation.X) ? rest : 0;
			tmpAy = (type == Orientation.Y) ? rest : 0;
			ax = (int) tmpAx;
			ay = (int) tmpAy;
		}
	}

	@Override
	int getFlags() {
		int extraFlags = 0;
		switch (type) {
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
		if (pedal) extraFlags |= FLAG_IS_PEDAL;
		return FLAG_SLIDER | extraFlags;
	}

	@Override
	int getData1() {
		return (type == Orientation.X || type == Orientation.Both) ? ax : 0;
	}

	@Override
	int getData2() {
		return (type == Orientation.Y || type == Orientation.Both) ? ay : 0;
	}

	@Override
	int getData3() {
		int xCode = axisTargetToCode(axisXTarget.length() > 0 ? axisXTarget : (type == Orientation.X ? axisTarget : ""));
		int yCode = axisTargetToCode(axisYTarget.length() > 0 ? axisYTarget : (type == Orientation.Y ? axisTarget : ""));
		return (xCode & 0xFF) | ((yCode & 0xFF) << 8);
	}
}

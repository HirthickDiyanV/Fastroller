/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad.buttons;

import uk.digitalsquid.droidpad.BGService;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.PointF;
import android.graphics.RectF;

/**
 * Editable, local-only F1 25 Telemetry HUD widget (never sent over TCP to ViGEmBus).
 * Supports kinds: "hud_rpm", "hud_pod", "hud_gear", "hud_speed", "hud_ers".
 */
public class HudWidget extends Item {
	private static final long serialVersionUID = 8192736455019283741L;

	public final String kind;
	private String label = "";
	private boolean alwaysShow = false;

	private transient Paint pFill;
	private transient Paint pStroke;
	private transient Paint pLed;
	private transient Paint pTxt;
	private transient RectF tmpRect;

	public HudWidget(float x, float y, float sx, float sy, boolean free, String kind) {
		super(x, y, sx, sy, free);
		this.kind = normalizeKind(kind);
	}

	public static String normalizeKind(String k) {
		if (k == null) return "hud_pod";
		String s = k.trim().toLowerCase();
		if (s.equals("hud_f1")) return s;
		if (s.equals("hud_rpm") || s.equals("rpm")) return "hud_rpm";
		if (s.equals("hud_gear") || s.equals("gear")) return "hud_gear";
		if (s.equals("hud_speed") || s.equals("speed")) return "hud_speed";
		if (s.equals("hud_ers") || s.equals("ers")) return "hud_ers";
		return "hud_pod";
	}

	public HudWidget setLabel(String label) {
		this.label = label != null ? label : "";
		return this;
	}

	public boolean isFormula() { return "hud_f1".equals(kind); }

	public String getLabel() {
		return label;
	}

	public HudWidget setAlwaysShow(boolean alwaysShow) {
		this.alwaysShow = alwaysShow;
		return this;
	}

	public boolean isAlwaysShow() {
		return alwaysShow;
	}

	@Override
	public boolean isSendable() {
		return isFormula();
	}

	@Override
	public boolean pointIsInArea(ScreenInfo info, float x2, float y2) {
		// Pass touches straight through during gameplay so HUD never blocks nearby controls
		return false;
	}

	private void ensurePaints() {
		if (pFill == null) {
			pFill = new Paint(Paint.ANTI_ALIAS_FLAG);
			pStroke = new Paint(Paint.ANTI_ALIAS_FLAG);
			pStroke.setStyle(Paint.Style.STROKE);
			pStroke.setStrokeWidth(1.8f);
			pLed = new Paint(Paint.ANTI_ALIAS_FLAG);
			pTxt = new Paint(Paint.ANTI_ALIAS_FLAG);
			tmpRect = new RectF();
		}
	}

	@Override
	protected void drawInternal(Canvas c, RectF area, PointF centre, boolean landscape) {
		// Custom per-HUD background inside drawInArea
	}

	private transient volatile Formula formula;

    public void openMfd() {
        if (isFormula()) {
            if (formula == null) formula = new Formula();
            formula.openMfd();
        }
    }

    public boolean capture(float x, float y) {
        return formula != null && formula.area.contains(x,y);
    }

    public void swipe(float x,float y,float dx,float dy) {
        if (formula != null) formula.swipe(x,y,dx,dy);
    }

    public void drawInArea(Canvas c, RectF r, PointF centre, boolean landscape) {
        if ("hud_f1".equals(kind)) {
            if (formula == null) formula = new Formula();
            formula.draw(c,r);
            return;
        }
		BGService.TelemetryState t = BGService.TELEMETRY;
		boolean live = t.lastUpdateMs != 0 && (System.currentTimeMillis() - t.lastUpdateMs) <= 2500;
		if (!live && !alwaysShow) return;
		if (live && (t.flags & 0x40) == 0 && !alwaysShow) return;

		ensurePaints();
		drawHudContent(c, r, kind, live, t.speed, t.gear, t.rpmPct, t.rpmBits, t.ersPct, t.ersMode, t.flags, pFill, pStroke, pLed, pTxt, tmpRect);
	}

	public static void drawHudContent(
			Canvas c, RectF r, String kind, boolean live,
			int speed, int gear, int rpmPct, int rpmBits, int ersPct, int ersMode, int flags,
			Paint pFill, Paint pStroke, Paint pLed, Paint pTxt, RectF tmpRect) {
        if ("hud_f1".equals(kind)) { new Formula().draw(c,r); return; }
		boolean drsActive = live && (flags & 0x01) != 0;
		boolean drsAllowed = live && (flags & 0x02) != 0;
		boolean pitLim = live && (flags & 0x04) != 0;
		boolean upshift = live && (flags & 0x08) != 0;
		String gStr = !live ? "-" : (gear == -1 ? "R" : (gear == 0 ? "N" : String.valueOf(gear)));
		String sStr = !live ? "---" : String.valueOf(speed);

		float w = Math.max(10f, r.width());
		float h = Math.max(6f, r.height());

		if ("hud_rpm".equals(kind)) {
			float ledGap = Math.max(1.5f, Math.min(4f, w * 0.01f));
			float ledW = (w - ledGap * 14f) / 15f;
			for (int i = 0; i < 15; i++) {
				boolean lit;
				if (!live) {
					lit = false;
				} else if (rpmBits != 0) {
					lit = (rpmBits & (1 << i)) != 0;
				} else {
					lit = rpmPct >= ((i + 1) * 100 / 16);
				}
				if (upshift && (System.currentTimeMillis() / 80L) % 2L == 0L) lit = true;
				int col;
				if (!lit) col = Item.isWhiteTheme ? 0x55CCCCCC : 0x662A2A2A;
				else if (i < 5) col = 0xFF22C55E;
				else if (i < 10) col = 0xFFEF4444;
				else col = Item.isWhiteTheme ? 0xFF000000 : 0xFFFFFFFF;
				pLed.setColor(col);
				float x0 = r.left + i * (ledW + ledGap);
				tmpRect.set(x0, r.top, x0 + ledW, r.bottom);
				c.drawRoundRect(tmpRect, Math.min(4f, h * 0.3f), Math.min(4f, h * 0.3f), pLed);
			}
			return;
		}

		// Card background for pod / gear / speed / ers (monochrome Black / White)
		boolean wt = Item.isWhiteTheme;
		int primaryTxt = wt ? 0xFF000000 : 0xFFFFFFFF;
		int mutedTxt = wt ? 0xFF555555 : 0xFFA3A3A3;
		int trackCol = wt ? 0xFFD4D4D4 : 0xFF262626;
		float rad = Math.min(12f, Math.min(w, h) * 0.25f);
		pFill.setColor(pitLim ? 0xE6333333 : (wt ? 0xE6F2F2F2 : 0xE60A0A0A));
		pStroke.setColor(drsActive ? 0xFF22C55E : (upshift ? 0xFFEF4444 : (wt ? 0xFF111111 : 0xFFFFFFFF)));
		c.drawRoundRect(r, rad, rad, pFill);
		c.drawRoundRect(r, rad, rad, pStroke);

		if ("hud_gear".equals(kind)) {
			pTxt.setTextAlign(Paint.Align.CENTER);
			pTxt.setTextSize(Math.max(12f, Math.min(w, h) * 0.68f));
			pTxt.setColor(upshift ? 0xFFEF4444 : primaryTxt);
			c.drawText(gStr, r.centerX(), r.centerY() + pTxt.getTextSize() * 0.35f, pTxt);
			return;
		}

		if ("hud_speed".equals(kind)) {
			pTxt.setTextAlign(Paint.Align.CENTER);
			pTxt.setTextSize(Math.max(10f, h * 0.50f));
			pTxt.setColor(primaryTxt);
			c.drawText(sStr + " km/h", r.centerX(), r.centerY() + pTxt.getTextSize() * 0.25f, pTxt);
			if (drsActive || drsAllowed || pitLim) {
				pTxt.setTextSize(Math.max(7f, h * 0.24f));
				pTxt.setColor(pitLim ? 0xFFFBBF24 : (drsActive ? 0xFF22C55E : primaryTxt));
				c.drawText(pitLim ? "PIT" : "DRS", r.centerX(), r.bottom - 4f, pTxt);
			}
			return;
		}

		if ("hud_ers".equals(kind)) {
			int pct = live ? Math.max(0, Math.min(100, ersPct)) : 0;
			pTxt.setTextAlign(Paint.Align.LEFT);
			pTxt.setTextSize(Math.max(8f, Math.min(13f, h * 0.38f)));
			pTxt.setColor(mutedTxt);
			c.drawText("ERS " + (live ? (pct + "%") : "--%"), r.left + 6f, r.top + pTxt.getTextSize() + 3f, pTxt);
			float bl = r.left + 6f, br = r.right - 6f;
			float bt = r.bottom - Math.max(5f, h * 0.30f), bb = r.bottom - 4f;
			pLed.setColor(trackCol);
			tmpRect.set(bl, bt, br, bb);
			c.drawRoundRect(tmpRect, 3f, 3f, pLed);
			pLed.setColor(primaryTxt);
			tmpRect.set(bl, bt, bl + (br - bl) * (pct / 100f), bb);
			c.drawRoundRect(tmpRect, 3f, 3f, pLed);
			return;
		}

		// Default: hud_pod (compact Gear + Speed + DRS/PIT + ERS bar)
		pTxt.setTextAlign(Paint.Align.LEFT);
		pTxt.setTextSize(Math.max(11f, h * 0.56f));
		pTxt.setColor(upshift ? 0xFFEF4444 : primaryTxt);
		c.drawText(gStr, r.left + 7f, r.top + h * 0.62f, pTxt);

		pTxt.setTextAlign(Paint.Align.CENTER);
		pTxt.setTextSize(Math.max(9f, h * 0.42f));
		pTxt.setColor(primaryTxt);
		c.drawText(sStr + " km/h", r.centerX() + 2f, r.top + h * 0.56f, pTxt);

		if (drsActive || drsAllowed || pitLim) {
			pTxt.setTextAlign(Paint.Align.RIGHT);
			pTxt.setTextSize(Math.max(7f, h * 0.28f));
			pTxt.setColor(pitLim ? 0xFFFBBF24 : (drsActive ? 0xFF22C55E : primaryTxt));
			c.drawText(pitLim ? "PIT" : "DRS", r.right - 6f, r.top + h * 0.40f, pTxt);
		}

		int pct = live ? Math.max(0, Math.min(100, ersPct)) : 0;
		float ersL = r.left + 6f, ersR = r.right - 6f;
		float ersT = r.bottom - Math.max(4.5f, h * 0.14f), ersB = r.bottom - 2.5f;
		pLed.setColor(trackCol);
		tmpRect.set(ersL, ersT, ersR, ersB);
		c.drawRoundRect(tmpRect, 1.5f, 1.5f, pLed);
		pLed.setColor(primaryTxt);
		tmpRect.set(ersL, ersT, ersL + (ersR - ersL) * (pct / 100f), ersB);
		c.drawRoundRect(tmpRect, 1.5f, 1.5f, pLed);
	}

	@Override public String getOutputString() { return ""; }
	@Override int getFlags() { return FLAG_BUTTON; }
	@Override int getData1() { return formula!=null && formula.code()!=16 ? 1 : 0; }
	@Override int getData2() { return formula==null ? 16 : formula.code(); }
	@Override int getData3() { return 0; }
	@Override public void resetStickyLock() {}
	@Override public void finaliseState() {}
	@Override public void onMouseOn(ScreenInfo info, float x, float y) {}
	@Override public void onMouseOff() {}
}

package uk.digitalsquid.droidpad;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import uk.digitalsquid.droidpad.layout.Scanner;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.pm.ActivityInfo;
import android.graphics.Canvas;
import android.graphics.DashPathEffect;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Paint.Align;
import android.graphics.Paint.Style;
import android.graphics.RectF;
import android.graphics.Shader;
import android.os.Bundle;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Spinner;
import android.widget.ArrayAdapter;
import android.widget.TextView;
import android.widget.Toast;

/**
 * Free-form visual custom layout editor modeled after the Ref SS screenshots:
 * - Dark cyan/navy gradient backdrop with glowing cyan rounded controls
 * - Dashed white bounding boxes & gear icon on every widget in edit mode
 * - Drag directly to move widgets freely; tap gear icon to edit/resize/pedal/delete
 * - Tall pill spring-return pedals (0% -> 100%, snaps straight back to 0 on release)
 * - Right slide-out drawer menu (+ Add button/joystick/slider/toggle/touchpad, Gyro, Test mode, Save)
 */
public class LayoutEditorActivity extends Activity implements LogTag {

	private static class EditorItem {
		String type;        // button, toggle, slider, panel
		String orientation; // both, x, y
		String text;
		float x, y, w, h;   // normalized 0..1 free coordinates
		boolean pedal;      // 0% -> 100% spring-return-to-0 pedal mode
		boolean reset;
		boolean testOn;     // live preview state in test mode
		float testVal;      // live 0..1 (pedal) or -1..1 value in test mode
		float testValX;

		EditorItem(String type, String orientation, String text, float x, float y, float w, float h, boolean pedal, boolean reset) {
			this.type = type;
			this.orientation = orientation;
			this.text = text;
			this.x = x;
			this.y = y;
			this.w = w;
			this.h = h;
			this.pedal = pedal;
			this.reset = reset;
		}
	}

	private final List<EditorItem> items = new ArrayList<EditorItem>();
	private String layoutName = "Racing Wheel Custom";
	private String layoutMode = "joystick";
	private boolean gyroSteering = true;
	private boolean horizontal = true;
	private boolean testMode = false;
	private boolean drawerOpen = false;

	private EditorCanvas canvasView;
	private LinearLayout drawerPanel;
	private TextView menuDotBtn;
	private Button gyroToggleDrawerBtn;
	private Button testModeDrawerBtn;

	@Override
	protected void onCreate(Bundle savedInstanceState) {
		super.onCreate(savedInstanceState);
		requestWindowFeature(Window.FEATURE_NO_TITLE);
		getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN, WindowManager.LayoutParams.FLAG_FULLSCREEN);
		setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);

		loadDefaultRacingTemplate();

		FrameLayout root = new FrameLayout(this);

		canvasView = new EditorCanvas(this);
		root.addView(canvasView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

		// Right slide-out drawer (matching Ref SS)
		drawerPanel = new LinearLayout(this);
		drawerPanel.setOrientation(LinearLayout.VERTICAL);
		drawerPanel.setBackgroundColor(0xF0181A20);
		drawerPanel.setPadding(24, 18, 24, 18);

		ScrollView drawerScroll = new ScrollView(this);
		LinearLayout drawerList = new LinearLayout(this);
		drawerList.setOrientation(LinearLayout.VERTICAL);
		drawerScroll.addView(drawerList);
		drawerPanel.addView(drawerScroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

		drawerList.addView(makeDrawerItem("+  Add button", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("button", "both", "BTN", 0.44f, 0.42f, 0.12f, 0.16f, false); }
		}));
		drawerList.addView(makeDrawerItem("o  Add joystick", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("slider", "both", "", 0.62f, 0.65f, 0.11f, 0.24f, false); }
		}));
		drawerList.addView(makeDrawerItem("|  Add pedal slider (0->100%)", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("slider", "y", "PEDAL", 0.74f, 0.16f, 0.22f, 0.68f, true); }
		}));
		drawerList.addView(makeDrawerItem("-  Add centered slider", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("slider", "x", "", 0.36f, 0.44f, 0.28f, 0.12f, false); }
		}));
		drawerList.addView(makeDrawerItem("~  Add toggle switch", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("toggle", "both", "STEER", 0.38f, 0.80f, 0.15f, 0.16f, false); }
		}));
		drawerList.addView(makeDrawerItem("[] Add touchpad", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("panel", "both", "PAD", 0.35f, 0.30f, 0.30f, 0.40f, false); }
		}));

		View div1 = new View(this);
		div1.setBackgroundColor(0xFF2D333E);
		LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 2);
		divLp.setMargins(0, 10, 0, 10);
		drawerList.addView(div1, divLp);

		gyroToggleDrawerBtn = makeDrawerItem(gyroLabel(), new View.OnClickListener() {
			@Override public void onClick(View v) {
				gyroSteering = !gyroSteering;
				gyroToggleDrawerBtn.setText(gyroLabel());
				Toast.makeText(LayoutEditorActivity.this, gyroSteering ? "Steering: Gyroscope Wheel" : "Steering: Accelerometer Tilt", Toast.LENGTH_SHORT).show();
			}
		});
		drawerList.addView(gyroToggleDrawerBtn);

		testModeDrawerBtn = makeDrawerItem(testLabel(), new View.OnClickListener() {
			@Override public void onClick(View v) {
				testMode = !testMode;
				testModeDrawerBtn.setText(testLabel());
				setDrawerOpen(false);
				canvasView.invalidate();
			}
		});
		drawerList.addView(testModeDrawerBtn);

		drawerList.addView(makeDrawerItem("   Save", new View.OnClickListener() {
			@Override public void onClick(View v) { saveLayoutToFile(layoutName, true); }
		}));
		drawerList.addView(makeDrawerItem("   Save as...", new View.OnClickListener() {
			@Override public void onClick(View v) { promptSaveAs(); }
		}));
		drawerList.addView(makeDrawerItem("   Load saved", new View.OnClickListener() {
			@Override public void onClick(View v) { showLoadDialog(); }
		}));
		drawerList.addView(makeDrawerItem("   Clear all", new View.OnClickListener() {
			@Override public void onClick(View v) { items.clear(); setDrawerOpen(false); canvasView.invalidate(); }
		}));
		drawerList.addView(makeDrawerItem("   Exit", new View.OnClickListener() {
			@Override public void onClick(View v) { finish(); }
		}));

		FrameLayout.LayoutParams drawerLp = new FrameLayout.LayoutParams(340, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.RIGHT);
		drawerPanel.setVisibility(View.GONE);
		root.addView(drawerPanel, drawerLp);

		// Top-right floating menu toggle button with green status dot (matching Ref SS)
		menuDotBtn = new TextView(this);
		menuDotBtn.setText("MENU  ●");
		menuDotBtn.setTextColor(0xFF22C55E);
		menuDotBtn.setTextSize(12);
		menuDotBtn.setBackgroundColor(0xC0121822);
		menuDotBtn.setPadding(18, 10, 18, 10);
		menuDotBtn.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) { setDrawerOpen(!drawerOpen); }
		});
		FrameLayout.LayoutParams btnLp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.RIGHT);
		btnLp.setMargins(0, 10, 14, 0);
		root.addView(menuDotBtn, btnLp);

		setContentView(root);
	}

	private void loadDefaultRacingTemplate() {
		items.clear();
		// Matches Ref SS racing wheel layout
		items.add(new EditorItem("slider", "y", "BRAKE", 0.01f, 0.14f, 0.24f, 0.72f, true, false));
		items.add(new EditorItem("slider", "y", "GAS", 0.75f, 0.14f, 0.24f, 0.72f, true, false));
		items.add(new EditorItem("button", "both", "Guide", 0.42f, 0.03f, 0.15f, 0.10f, false, false));
		items.add(new EditorItem("button", "both", "Back", 0.36f, 0.15f, 0.13f, 0.10f, false, false));
		items.add(new EditorItem("button", "both", "Start", 0.51f, 0.15f, 0.13f, 0.10f, false, false));
		items.add(new EditorItem("button", "both", "LS", 0.36f, 0.27f, 0.13f, 0.10f, false, false));
		items.add(new EditorItem("button", "both", "RS", 0.51f, 0.27f, 0.13f, 0.10f, false, false));
		items.add(new EditorItem("button", "both", "LB", 0.28f, 0.04f, 0.11f, 0.22f, false, false));
		items.add(new EditorItem("button", "both", "RB", 0.61f, 0.04f, 0.11f, 0.22f, false, false));
		items.add(new EditorItem("button", "both", "X", 0.40f, 0.43f, 0.11f, 0.18f, false, false));
		items.add(new EditorItem("button", "both", "Y", 0.52f, 0.40f, 0.11f, 0.18f, false, false));
		items.add(new EditorItem("button", "both", "B", 0.40f, 0.63f, 0.11f, 0.18f, false, false));
		items.add(new EditorItem("button", "both", "A", 0.52f, 0.77f, 0.11f, 0.18f, false, false));
		items.add(new EditorItem("button", "both", "RST", 0.52f, 0.61f, 0.11f, 0.12f, false, true));
		items.add(new EditorItem("toggle", "both", "STEER", 0.36f, 0.83f, 0.14f, 0.15f, false, false));
		items.add(new EditorItem("slider", "both", "", 0.64f, 0.72f, 0.10f, 0.22f, false, false));
	}

	private String gyroLabel() {
		return gyroSteering ? "   Gyro Steering: ON" : "   Gyro Steering: OFF (Tilt)";
	}

	private String testLabel() {
		return testMode ? "   Switch to edit mode" : "   Switch to test mode";
	}

	private void setDrawerOpen(boolean open) {
		drawerOpen = open;
		drawerPanel.setVisibility(open ? View.VISIBLE : View.GONE);
		menuDotBtn.setText(open ? "CLOSE  ●" : "MENU  ●");
	}

	private Button makeDrawerItem(String text, View.OnClickListener listener) {
		Button b = new Button(this);
		b.setText(text);
		b.setGravity(Gravity.LEFT | Gravity.CENTER_VERTICAL);
		b.setAllCaps(false);
		b.setTextColor(0xFFF1F5F9);
		b.setTextSize(14);
		b.setBackgroundColor(0x00000000);
		b.setPadding(8, 14, 8, 14);
		b.setOnClickListener(listener);
		return b;
	}

	private void addWidget(String type, String orientation, String label, float x, float y, float w, float h, boolean pedal) {
		items.add(new EditorItem(type, orientation, label, x, y, w, h, pedal, false));
		setDrawerOpen(false);
		canvasView.invalidate();
	}

	private void promptSaveAs() {
		final EditText et = new EditText(this);
		et.setText(layoutName);
		new AlertDialog.Builder(this)
			.setTitle("Save Layout As")
			.setView(et)
			.setPositiveButton("Save", new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					String n = et.getText().toString().trim();
					if (n.length() > 0) layoutName = n;
					saveLayoutToFile(layoutName, true);
				}
			})
			.setNegativeButton("Cancel", null)
			.show();
	}

	private void saveLayoutToFile(String name, boolean finishAfter) {
		if (items.isEmpty()) {
			Toast.makeText(this, "Add at least one control first.", Toast.LENGTH_SHORT).show();
			return;
		}
		try {
			JSONObject root = new JSONObject();
			root.put("name", name);
			root.put("description", "Custom " + layoutMode + " (" + (gyroSteering ? "Gyro Steering" : "Tilt") + ") - " + items.size() + " controls");
			root.put("mode", layoutMode);
			root.put("steering", gyroSteering ? "gyro" : "accel");
			root.put("horizontal", horizontal);
			root.put("gridX", 1);
			root.put("gridY", 1);
			root.put("width", horizontal ? 1280 : 720);
			root.put("height", horizontal ? 720 : 1280);

			JSONArray arr = new JSONArray();
			for (EditorItem it : items) {
				JSONObject o = new JSONObject();
				o.put("type", it.type);
				o.put("gridSnap", false);
				o.put("x", it.x);
				o.put("y", it.y);
				o.put("width", it.w);
				o.put("height", it.h);
				o.put("text", it.text);
				o.put("textSize", 18);
				o.put("orientation", it.orientation);
				o.put("pedal", it.pedal);
				o.put("reset", it.reset);
				arr.put(o);
			}
			root.put("items", arr);

			File dir = Scanner.getInternalLayoutDir(this);
			if (!dir.exists()) dir.mkdirs();
			String slug = name.toLowerCase(Locale.US).replaceAll("[^a-z0-9]+", "_").replaceAll("^_|_$", "");
			if (slug.length() == 0) slug = "layout";
			File outFile = new File(dir, slug + ".json");
			FileOutputStream fos = new FileOutputStream(outFile);
			fos.write(root.toString(2).getBytes("UTF-8"));
			fos.close();

			Toast.makeText(this, "Saved \"" + name + "\"!", Toast.LENGTH_SHORT).show();
			if (finishAfter) finish();
		} catch (Exception e) {
			Toast.makeText(this, "Save failed: " + e.getMessage(), Toast.LENGTH_LONG).show();
		}
	}

	private void showLoadDialog() {
		File dir = Scanner.getInternalLayoutDir(this);
		final File[] files = dir.exists() ? dir.listFiles() : null;
		if (files == null || files.length == 0) {
			Toast.makeText(this, "No saved custom layouts yet.", Toast.LENGTH_SHORT).show();
			return;
		}
		final String[] names = new String[files.length];
		for (int i = 0; i < files.length; i++) names[i] = files[i].getName();
		new AlertDialog.Builder(this)
			.setTitle("Load Saved Layout")
			.setItems(names, new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					loadFile(files[which]);
					setDrawerOpen(false);
				}
			})
			.show();
	}

	private void loadFile(File file) {
		try {
			BufferedReader br = new BufferedReader(new FileReader(file));
			StringBuilder sb = new StringBuilder();
			String line;
			while ((line = br.readLine()) != null) sb.append(line).append('\n');
			br.close();

			JSONObject root = new JSONObject(sb.toString());
			layoutName = root.optString("name", "Custom Layout");
			layoutMode = root.optString("mode", "joystick");
			gyroSteering = root.optString("steering", "accel").equalsIgnoreCase("gyro");
			horizontal = root.optBoolean("horizontal", true);
			gyroToggleDrawerBtn.setText(gyroLabel());

			float gx = Math.max(1f, (float) root.optDouble("gridX", 1));
			float gy = Math.max(1f, (float) root.optDouble("gridY", 1));

			items.clear();
			JSONArray arr = root.getJSONArray("items");
			for (int i = 0; i < arr.length(); i++) {
				JSONObject o = arr.getJSONObject(i);
				boolean snap = o.optBoolean("gridSnap", true);
				float x = (float) o.optDouble("x", 0) / (snap ? gx : 1f);
				float y = (float) o.optDouble("y", 0) / (snap ? gy : 1f);
				float w = (float) o.optDouble("width", 1) / (snap ? gx : 1f);
				float h = (float) o.optDouble("height", 1) / (snap ? gy : 1f);
				items.add(new EditorItem(
					o.optString("type", "button"),
					o.optString("orientation", "both"),
					o.optString("text", ""),
					x, y, Math.max(0.05f, w), Math.max(0.05f, h),
					o.optBoolean("pedal", false),
					o.optBoolean("reset", false)
				));
			}
			canvasView.invalidate();
		} catch (IOException e) {
			Toast.makeText(this, "Could not read file.", Toast.LENGTH_SHORT).show();
		} catch (JSONException e) {
			Toast.makeText(this, "Invalid JSON layout.", Toast.LENGTH_SHORT).show();
		}
	}

	private void showItemSettings(final EditorItem it) {
		ScrollView sc = new ScrollView(this);
		LinearLayout box = new LinearLayout(this);
		box.setOrientation(LinearLayout.VERTICAL);
		box.setPadding(24, 16, 24, 8);
		sc.addView(box);

		TextView tLabel = new TextView(this);
		tLabel.setText("Label:");
		box.addView(tLabel);
		final EditText labelEdit = new EditText(this);
		labelEdit.setText(it.text);
		box.addView(labelEdit);

		TextView tW = new TextView(this);
		tW.setText("Width (" + Math.round(it.w * 100) + "%):");
		box.addView(tW);
		final SeekBar wBar = new SeekBar(this);
		wBar.setMax(50);
		wBar.setProgress(Math.max(4, Math.min(50, Math.round(it.w * 100))));
		box.addView(wBar);

		TextView tH = new TextView(this);
		tH.setText("Height (" + Math.round(it.h * 100) + "%):");
		box.addView(tH);
		final SeekBar hBar = new SeekBar(this);
		hBar.setMax(90);
		hBar.setProgress(Math.max(6, Math.min(90, Math.round(it.h * 100))));
		box.addView(hBar);

		final CheckBox pedalChk = new CheckBox(this);
		pedalChk.setText("Pedal mode (0% -> 100%, springs back to 0 on release)");
		pedalChk.setChecked(it.pedal);
		if (it.type.equals("slider")) box.addView(pedalChk);

		final Spinner oriSpin = new Spinner(this);
		ArrayAdapter<String> oriAdapter = new ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, new String[] { "y", "x", "both" });
		oriAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
		oriSpin.setAdapter(oriAdapter);
		oriSpin.setSelection(it.orientation.equals("x") ? 1 : (it.orientation.equals("both") ? 2 : 0));
		if (it.type.equals("slider") || it.type.equals("panel")) {
			TextView tOri = new TextView(this);
			tOri.setText("Axis direction:");
			box.addView(tOri);
			box.addView(oriSpin);
		}

		final CheckBox rstChk = new CheckBox(this);
		rstChk.setText("Reset / Re-center gyro steering");
		rstChk.setChecked(it.reset);
		if (it.type.equals("button")) box.addView(rstChk);

		new AlertDialog.Builder(this)
			.setTitle("Control Settings (" + it.type + ")")
			.setView(sc)
			.setPositiveButton("Apply", new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					it.text = labelEdit.getText().toString().trim();
					it.w = Math.max(0.05f, wBar.getProgress() / 100f);
					it.h = Math.max(0.06f, hBar.getProgress() / 100f);
					if (it.x + it.w > 1f) it.x = 1f - it.w;
					if (it.y + it.h > 1f) it.y = 1f - it.h;
					if (it.type.equals("slider")) {
						it.pedal = pedalChk.isChecked();
						it.orientation = (String) oriSpin.getSelectedItem();
					}
					if (it.type.equals("panel")) {
						it.orientation = (String) oriSpin.getSelectedItem();
					}
					if (it.type.equals("button")) {
						it.reset = rstChk.isChecked();
					}
					canvasView.invalidate();
				}
			})
			.setNeutralButton("Delete", new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					items.remove(it);
					canvasView.invalidate();
				}
			})
			.setNegativeButton("Cancel", null)
			.show();
	}

	private class EditorCanvas extends View {
		private final Paint pBg = new Paint();
		private final Paint pCard = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pBorder = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pDash = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pTrack = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pGlow = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pText = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pGear = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final Paint pGearHole = new Paint(Paint.ANTI_ALIAS_FLAG);
		private final RectF rect = new RectF();
		private float lastW = -1, lastH = -1;

		private EditorItem dragItem = null;
		private float dragOffX = 0, dragOffY = 0;
		private boolean dragMoved = false;

		EditorCanvas(Context ctx) {
			super(ctx);
			pCard.setColor(0xB80B1822);
			pCard.setStyle(Style.FILL);
			pBorder.setColor(0xFF0E7490);
			pBorder.setStyle(Style.STROKE);
			pBorder.setStrokeWidth(2.4f);
			pDash.setColor(0xDDFFFFFF);
			pDash.setStyle(Style.STROKE);
			pDash.setStrokeWidth(2f);
			pDash.setPathEffect(new DashPathEffect(new float[] { 8f, 6f }, 0));
			pTrack.setColor(0xFF0F4C5C);
			pTrack.setStyle(Style.FILL);
			pGlow.setColor(0xFF06B6D4);
			pGlow.setStyle(Style.FILL);
			pText.setColor(0xFFE2E8F0);
			pText.setTextAlign(Align.CENTER);
			pGear.setColor(0xFFFFFFFF);
			pGear.setStyle(Style.FILL);
			pGearHole.setColor(0xFF0B1822);
			pGearHole.setStyle(Style.FILL);
		}

		@Override
		protected void onDraw(Canvas c) {
			float w = getWidth();
			float h = getHeight();
			if (w != lastW || h != lastH) {
				pBg.setShader(new LinearGradient(0, 0, w, h, 0xFF040812, 0xFF08242C, Shader.TileMode.CLAMP));
				lastW = w;
				lastH = h;
			}
			c.drawRect(0, 0, w, h, pBg);

			for (EditorItem it : items) {
				rect.set(it.x * w, it.y * h, (it.x + it.w) * w, (it.y + it.h) * h);
				drawControl(c, it, rect);

				if (!testMode) {
					c.drawRect(rect, pDash);
					drawGearIcon(c, rect.left + 26f, rect.top + 26f, 15f);
				}
			}
		}

		private void drawControl(Canvas c, EditorItem it, RectF r) {
			float cx = r.centerX();
			float cy = r.centerY();
			if (it.type.equals("slider") && it.pedal && it.orientation.equals("y")) {
				float rad = Math.min(48f, Math.min(r.width(), r.height()) * 0.35f);
				c.drawRoundRect(r, rad, rad, pCard);
				c.drawRoundRect(r, rad, rad, pBorder);

				float top = r.top + 24f;
				float bot = r.bottom - 24f;
				float tw = Math.max(10f, Math.min(22f, r.width() * 0.14f));
				float val = testMode ? it.testVal : 0f;
				float posY = bot - val * (bot - top);
				c.drawRoundRect(new RectF(cx - tw / 2f, top, cx + tw / 2f, bot), tw / 2f, tw / 2f, pTrack);
				if (val > 0.01f) {
					c.drawRoundRect(new RectF(cx - tw / 2f, posY, cx + tw / 2f, bot), tw / 2f, tw / 2f, pGlow);
				}
				float hw = Math.max(tw * 1.4f, Math.min(r.width() * 0.28f, 36f));
				c.drawRoundRect(new RectF(cx - hw, posY - 4f, cx + hw, posY + 4f), 4f, 4f, pGlow);
				if (it.text.length() > 0) {
					pText.setTextSize(18f);
					c.drawText(it.text + (testMode ? (" " + Math.round(val * 100) + "%") : ""), cx, bot + 18f, pText);
				}
			} else if (it.type.equals("slider") && it.orientation.equals("both")) {
				float rad = Math.min(r.width(), r.height()) * 0.46f;
				c.drawCircle(cx, cy, rad, pCard);
				c.drawCircle(cx, cy, rad, pBorder);
				float dx = testMode ? it.testValX * (rad * 0.6f) : 0f;
				float dy = testMode ? it.testVal * (rad * 0.6f) : 0f;
				c.drawCircle(cx + dx, cy + dy, rad * 0.34f, pGlow);
			} else if (it.type.equals("toggle")) {
				float rad = Math.min(24f, Math.min(r.width(), r.height()) * 0.35f);
				c.drawRoundRect(r, rad, rad, pCard);
				c.drawRoundRect(r, rad, rad, pBorder);
				pText.setTextSize(Math.max(14f, r.height() * 0.22f));
				c.drawText(it.text, cx, r.top + pText.getTextSize() + 10f, pText);
				float pw = Math.min(r.width() * 0.65f, 90f);
				float ph = Math.min(r.height() * 0.42f, 42f);
				RectF pill = new RectF(cx - pw / 2f, cy + 6f - ph / 2f, cx + pw / 2f, cy + 6f + ph / 2f);
				c.drawRoundRect(pill, ph / 2f, ph / 2f, it.testOn ? pGlow : pTrack);
				float tx = it.testOn ? (pill.right - ph / 2f) : (pill.left + ph / 2f);
				c.drawCircle(tx, pill.centerY(), ph * 0.38f, pGearHole);
			} else {
				float rad = Math.min(22f, Math.min(r.width(), r.height()) * 0.26f);
				c.drawRoundRect(r, rad, rad, (testMode && it.testOn) ? pGlow : pCard);
				c.drawRoundRect(r, rad, rad, pBorder);
				pText.setTextSize(Math.max(16f, Math.min(30f, Math.min(r.width(), r.height()) * 0.32f)));
				c.drawText(it.reset ? (it.text + "*") : it.text, cx, cy + pText.getTextSize() / 3f, pText);
			}
		}

		private void drawGearIcon(Canvas c, float cx, float cy, float r) {
			for (int i = 0; i < 8; i++) {
				double ang = i * Math.PI / 4.0;
				c.drawCircle(cx + (float) Math.cos(ang) * r * 0.85f, cy + (float) Math.sin(ang) * r * 0.85f, r * 0.28f, pGear);
			}
			c.drawCircle(cx, cy, r * 0.72f, pGear);
			c.drawCircle(cx, cy, r * 0.32f, pGearHole);
		}

		@Override
		public boolean onTouchEvent(MotionEvent ev) {
			float w = getWidth();
			float h = getHeight();
			int action = ev.getActionMasked();
			float px = ev.getX();
			float py = ev.getY();

			if (testMode) {
				if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
					for (EditorItem it : items) {
						if (it.type.equals("slider")) {
							it.testVal = 0f;
							it.testValX = 0f;
						} else if (it.type.equals("button")) {
							it.testOn = false;
						}
					}
					invalidate();
					return true;
				}
				for (EditorItem it : items) {
					rect.set(it.x * w, it.y * h, (it.x + it.w) * w, (it.y + it.h) * h);
					if (rect.contains(px, py)) {
						if (it.type.equals("slider") && it.pedal && it.orientation.equals("y")) {
							float norm = ((rect.bottom - 24f) - py) / Math.max(1f, rect.height() - 48f);
							it.testVal = Math.max(0f, Math.min(1f, norm));
						} else if (it.type.equals("slider") && it.orientation.equals("both")) {
							it.testValX = Math.max(-1f, Math.min(1f, (px - rect.centerX()) / (rect.width() * 0.4f)));
							it.testVal = Math.max(-1f, Math.min(1f, (py - rect.centerY()) / (rect.height() * 0.4f)));
						} else if (it.type.equals("toggle") && action == MotionEvent.ACTION_DOWN) {
							it.testOn = !it.testOn;
						} else if (it.type.equals("button")) {
							it.testOn = true;
						}
					}
				}
				invalidate();
				return true;
			}

			// Edit mode: tap gear icon to open settings, or drag anywhere on widget to move it
			if (action == MotionEvent.ACTION_DOWN) {
				dragItem = null;
				dragMoved = false;
				for (int i = items.size() - 1; i >= 0; i--) {
					EditorItem it = items.get(i);
					rect.set(it.x * w, it.y * h, (it.x + it.w) * w, (it.y + it.h) * h);
					float gx = rect.left + 26f;
					float gy = rect.top + 26f;
					if (Math.hypot(px - gx, py - gy) <= 30f) {
						showItemSettings(it);
						return true;
					}
					if (rect.contains(px, py)) {
						dragItem = it;
						dragOffX = px / w - it.x;
						dragOffY = py / h - it.y;
						return true;
					}
				}
			} else if (action == MotionEvent.ACTION_MOVE && dragItem != null) {
				dragMoved = true;
				dragItem.x = Math.max(0f, Math.min(1f - dragItem.w, px / w - dragOffX));
				dragItem.y = Math.max(0f, Math.min(1f - dragItem.h, py / h - dragOffY));
				invalidate();
			} else if (action == MotionEvent.ACTION_UP) {
				dragItem = null;
			}
			return true;
		}
	}
}

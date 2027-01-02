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

import uk.digitalsquid.droidpad.buttons.HudWidget;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.layout.JsonDecoder;
import uk.digitalsquid.droidpad.layout.Scanner;
import android.content.Intent;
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
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

/**
 * Free-form visual custom layout editor modeled after Ref SS & Ref SS/update 2:
 * - Dark cyan/navy gradient canvas, dashed white bounding boxes, white gear icons
 * - Left-docked glassmorphic Settings Panel when tapping any widget's gear icon:
 *     Slider: Axis dropdown, Auto Reset Position (-1.00..+1.00), Rotation (0..360 deg),
 *             Pedal 0->100%, Position/Size (Left/Top/Width/Height 0..1), Remove
 *     Button: Label, Confirm before send, Long press keep down, Repeat mode, Reset gyro,
 *             Position/Size (Left/Top/Width/Height 0..1), Remove
 * - Right slide-out drawer menu (+ Add button/joystick/pedal/slider/toggle/touchpad, Gyro, Test, Save)
 */
public class LayoutEditorActivity extends Activity implements LogTag {

	public static final String EXTRA_EDIT_FILE = "uk.digitalsquid.fastroller.EDIT_LAYOUT_FILE";
	public static final String EXTRA_PRESET_NAME = "uk.digitalsquid.fastroller.PRESET_NAME";

	private static final String[] AXIS_LABELS = {
		"Default (by order)",
		"Left Stick X (LX)",
		"Left Stick Y (LY)",
		"Right Stick X (RX)",
		"Right Stick Y (RY)",
		"Xbox 360 LEFT TRIGGER (LT)",
		"Xbox 360 RIGHT TRIGGER (RT)",
		"None (Disabled)"
	};
	private static final String[] AXIS_KEYS = { "", "lx", "ly", "rx", "ry", "lt", "rt", "none" };
	private static final String[] XBOX_BTN_LABELS = {
		"Default (by order)",
		"A / ✕ (Cross)", "B / ○ (Circle)", "X / □ (Square)", "Y / △ (Triangle)",
		"LB / L1 (Left Bumper)", "RB / R1 (Right Bumper)",
		"BACK / Create (Share)", "START / Options",
		"L3 (Left Stick Click)", "R3 (Right Stick Click)",
		"GUIDE / PS Button",
		"D-Pad UP", "D-Pad DOWN", "D-Pad LEFT", "D-Pad RIGHT",
		"None (Local Only)",
		"STEER (Enable/Disable Steering)",
		"LT / L2 (Left Trigger Button)",
		"RT / R2 (Right Trigger Button)",
		"TP_CLICK (PS4/PS5 Touchpad Click)",
        "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12", "SPACE", "ENTER", "UP", "DOWN", "LEFT", "RIGHT"
	};
	private static final String[] XBOX_BTN_KEYS = {
		"", "A", "B", "X", "Y", "LB", "RB", "BACK", "START", "L3", "R3", "GUIDE",
		"DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT", "NONE", "STEER", "LT", "RT", "TP_CLICK",
        "KEY_A", "KEY_B", "KEY_C", "KEY_D", "KEY_E", "KEY_F", "KEY_G", "KEY_H", "KEY_I", "KEY_J", "KEY_K", "KEY_L", "KEY_M", "KEY_N", "KEY_O", "KEY_P", "KEY_Q", "KEY_R", "KEY_S", "KEY_T", "KEY_U", "KEY_V", "KEY_W", "KEY_X", "KEY_Y", "KEY_Z", "KEY_0", "KEY_1", "KEY_2", "KEY_3", "KEY_4", "KEY_5", "KEY_6", "KEY_7", "KEY_8", "KEY_9", "KEY_F1", "KEY_F2", "KEY_F3", "KEY_F4", "KEY_F5", "KEY_F6", "KEY_F7", "KEY_F8", "KEY_F9", "KEY_F10", "KEY_F11", "KEY_F12", "KEY_SPACE", "KEY_ENTER", "KEY_UP", "KEY_DOWN", "KEY_LEFT", "KEY_RIGHT"
	};

	private static class EditorItem {
		String type;        // button, toggle, slider, panel
		String orientation; // both, x, y
		String text;
		float x, y, w, h;   // normalized 0..1
		boolean pedal;
		float topHoldPct;   // 0 .. 45 empty space above 100% inside pedal card
		boolean autoReset;
		float autoResetPos; // -1.00 .. +1.00
		int rotation;       // 0 .. 360
		String axis;        // legacy single-axis: "", "lx", "ly", "rx", "ry", "lt", "rt", "none"
		String axisX;       // explicit X-axis target (for dual-axis joystick or X slider)
		String axisY;       // explicit Y-axis target (for dual-axis joystick or Y slider)
		boolean reset;
		boolean confirm;
		boolean longPress;
		boolean repeat;
		boolean alwaysShow;
		String xbox;
        boolean springSlider;
        int dialSteps;
        String dialKeys="V/C";
		boolean testOn;
		float testVal;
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
			this.topHoldPct = 16f;
			this.autoReset = true;
			this.autoResetPos = pedal ? -1.0f : 0.0f;
			this.rotation = pedal ? 270 : 0;
			this.axis = "";
			this.axisX = "";
			this.axisY = "";
			this.xbox = "";
			this.reset = reset;
		}
	}

	private final List<EditorItem> items = new ArrayList<EditorItem>();
	private String layoutName = "Racing Wheel Custom";
	private String layoutFolder = "";
	private String layoutMode = "joystick";
	private boolean gyroSteering = false;
	private boolean horizontal = true;
	private String volumeUpXbox = "";
	private String volumeDownXbox = "";
	private boolean isWhite = false;
	private boolean testMode = false;
	private boolean drawerOpen = false;

	private EditorCanvas canvasView;
	private LinearLayout drawerPanel;
	private FrameLayout settingsHost;
	private TextView menuDotBtn;
	private Button gyroToggleDrawerBtn;
	private Button folderDrawerBtn;
	private Button volKeysDrawerBtn;
	private Button testModeDrawerBtn;

	@Override
	protected void onCreate(Bundle savedInstanceState) {
		if(android.os.Build.VERSION.SDK_INT>=21) setTheme(AppTheme.isWhite(this)?android.R.style.Theme_Material_Light_NoActionBar:android.R.style.Theme_Material_NoActionBar);
        super.onCreate(savedInstanceState);
		requestWindowFeature(Window.FEATURE_NO_TITLE);
		getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN, WindowManager.LayoutParams.FLAG_FULLSCREEN);
		setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
		isWhite = AppTheme.isWhite(this);
		uk.digitalsquid.droidpad.buttons.Item.applyTheme(isWhite);

		loadDefaultRacingTemplate();
		String presetName = getIntent() != null ? getIntent().getStringExtra(EXTRA_PRESET_NAME) : null;
		if (presetName != null) {
			if (presetName.startsWith("Formula Wheel")) loadFormulaTemplate();
			else if (presetName.startsWith("Fighting Pad")) loadFightingPadTemplate();
			else if (presetName.startsWith("Xbox Controller")) loadXboxTemplate();
			else if (presetName.startsWith("PS5 DualSense")) loadPs5Template();
		}

		String editPath = getIntent() != null ? getIntent().getStringExtra(EXTRA_EDIT_FILE) : null;
		boolean hasEditFile = editPath != null && new File(editPath).isFile();

		FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(AppTheme.bg(isWhite));

		canvasView = new EditorCanvas(this);
		root.addView(canvasView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

		// Floating draggable glassmorphic settings panel host
		settingsHost = new FrameLayout(this);
		settingsHost.setVisibility(View.GONE);
		FrameLayout.LayoutParams spLp = new FrameLayout.LayoutParams(dp(340), ViewGroup.LayoutParams.MATCH_PARENT, Gravity.LEFT | Gravity.TOP);
		spLp.setMargins(dp(8), dp(8), 0, dp(8));
		root.addView(settingsHost, spLp);

		// Right slide-out drawer (Ref SS)
		drawerPanel = new LinearLayout(this);
		drawerPanel.setOrientation(LinearLayout.VERTICAL);
		drawerPanel.setBackgroundColor(AppTheme.card(isWhite));
		drawerPanel.setPadding(dp(14), dp(12), dp(14), dp(12));

		ScrollView drawerScroll = new ScrollView(this);
		LinearLayout drawerList = new LinearLayout(this);
		drawerList.setOrientation(LinearLayout.VERTICAL);
		drawerScroll.addView(drawerList);
		drawerPanel.addView(drawerScroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

		        drawerList.addView(makeDrawerItem("+  Spring slider", v -> {
            addWidget("button","both","Spring slider",.42f,.30f,.16f,.34f,false,"");
            EditorItem slider=items.get(items.size()-1);
            slider.springSlider=true;
            slider.dialSteps=2;
            slider.xbox="KEY_E";
            showItemSettings(slider);
        }));
drawerList.addView(makeDrawerItem("+  Rotary dial", v -> {
            addWidget("button","both","DIAL",.42f,.30f,.16f,.34f,false,"");
            EditorItem dial = items.get(items.size()-1);
            dial.dialSteps=12;
            dial.xbox="KEY_E";
            showItemSettings(dial);
        }));
        drawerList.addView(makeDrawerItem("+  Add button", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("button", "both", "BTN", 0.44f, 0.42f, 0.12f, 0.16f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("o  Add joystick", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("slider", "both", "", 0.62f, 0.65f, 0.11f, 0.24f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("|  Add pedal slider (0->100%)", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("slider", "y", "GAS", 0.74f, 0.14f, 0.24f, 0.72f, true, "rt"); }
		}));
		drawerList.addView(makeDrawerItem("-  Add centered slider", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("slider", "x", "", 0.36f, 0.44f, 0.28f, 0.12f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("~  Add toggle switch", new View.OnClickListener() {
			@Override public void onClick(View v) {
				addWidget("toggle", "both", "STEER", 0.38f, 0.80f, 0.15f, 0.16f, false, "");
				items.get(items.size() - 1).xbox = "STEER";
				canvasView.invalidate();
			}
		}));
		drawerList.addView(makeDrawerItem("[] Add touchpad", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("panel", "both", "PAD", 0.35f, 0.30f, 0.30f, 0.40f, false, ""); }
		}));

		View divHud = new View(this);
		divHud.setBackgroundColor(AppTheme.border(isWhite));
		LinearLayout.LayoutParams divHudLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1));
		divHudLp.setMargins(0, dp(6), 0, dp(4));
		drawerList.addView(divHud, divHudLp);
        drawerList.addView(makeDrawerItem("Formula Wheel template", new View.OnClickListener() {
            @Override public void onClick(View v) {
                new android.app.AlertDialog.Builder(LayoutEditorActivity.this).setMessage("Replace current controls with Formula Wheel?")
                    .setNegativeButton("Cancel", null).setPositiveButton("Replace", (dialog, which) -> {
                        closeSettingsPanel();
                        loadFormulaTemplate();
                        setDrawerOpen(false);
                        canvasView.invalidate();
                    }).show();
            }
        }));
        drawerList.addView(makeDrawerItem("Add Formula Dashboard", new View.OnClickListener() {
            @Override public void onClick(View v) { addWidget("hud_f1","both","Formula",.23f,.17f,.54f,.66f,false,""); }
        }));

		drawerList.addView(makeDrawerItem("== Add RPM Lights HUD", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("hud_rpm", "x", "RPM", 0.25f, 0.01f, 0.50f, 0.03f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("[] Add Telemetry Pod HUD", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("hud_pod", "both", "HUD", 0.40f, 0.28f, 0.20f, 0.08f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("G  Add Gear HUD", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("hud_gear", "both", "GEAR", 0.45f, 0.28f, 0.10f, 0.12f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("V  Add Speed HUD", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("hud_speed", "both", "SPEED", 0.42f, 0.28f, 0.16f, 0.08f, false, ""); }
		}));
		drawerList.addView(makeDrawerItem("⚡ Add ERS Bar HUD", new View.OnClickListener() {
			@Override public void onClick(View v) { addWidget("hud_ers", "x", "ERS", 0.40f, 0.94f, 0.20f, 0.05f, false, ""); }
		}));

		View div1 = new View(this);
		div1.setBackgroundColor(AppTheme.borderSoft(isWhite));
		LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1));
		divLp.setMargins(0, dp(6), 0, dp(6));
		drawerList.addView(div1, divLp);

		volKeysDrawerBtn = makeDrawerItem(volKeysLabel(), new View.OnClickListener() {
			@Override public void onClick(View v) {
				showVolumeKeysDialog();
			}
		});
		drawerList.addView(volKeysDrawerBtn);

		folderDrawerBtn = makeDrawerItem(folderLabel(), new View.OnClickListener() {
			@Override public void onClick(View v) {
				showFolderPickerDialog();
			}
		});
		drawerList.addView(folderDrawerBtn);

		drawerList.addView(makeDrawerItem("   Load Fighting Pad", new View.OnClickListener() {
			@Override public void onClick(View v) {
				loadFightingPadTemplate();
				setDrawerOpen(false);
				closeSettingsPanel();
				canvasView.invalidate();
				Toast.makeText(LayoutEditorActivity.this, "Loaded Fighting Pad preset", Toast.LENGTH_SHORT).show();
			}
		}));
		drawerList.addView(makeDrawerItem("   Load Xbox Controller", new View.OnClickListener() {
			@Override public void onClick(View v) {
				loadXboxTemplate();
				setDrawerOpen(false);
				closeSettingsPanel();
				canvasView.invalidate();
				Toast.makeText(LayoutEditorActivity.this, "Loaded Xbox Controller preset", Toast.LENGTH_SHORT).show();
			}
		}));
		drawerList.addView(makeDrawerItem("   Load PS5 DualSense", new View.OnClickListener() {
			@Override public void onClick(View v) {
				loadPs5Template();
				setDrawerOpen(false);
				closeSettingsPanel();
				canvasView.invalidate();
				Toast.makeText(LayoutEditorActivity.this, "Loaded PS5 DualSense preset", Toast.LENGTH_SHORT).show();
			}
		}));

		testModeDrawerBtn = makeDrawerItem("   Test LIVE on PC", new View.OnClickListener() {
			@Override public void onClick(View v) {
				launchLiveTestOnPC();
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
			@Override public void onClick(View v) { items.clear(); closeSettingsPanel(); setDrawerOpen(false); canvasView.invalidate(); }
		}));
		drawerList.addView(makeDrawerItem("   Exit", new View.OnClickListener() {
			@Override public void onClick(View v) { finish(); }
		}));

		FrameLayout.LayoutParams drawerLp = new FrameLayout.LayoutParams(dp(230), ViewGroup.LayoutParams.MATCH_PARENT, Gravity.RIGHT);
		drawerPanel.setVisibility(View.GONE);
		root.addView(drawerPanel, drawerLp);

		// Top-right floating menu toggle button with green status dot
		menuDotBtn = new TextView(this);
		menuDotBtn.setText("MENU  ●");
		menuDotBtn.setTextColor(AppTheme.text(isWhite));
		menuDotBtn.setTextSize(12);
		styleControl(menuDotBtn);
		menuDotBtn.setPadding(dp(12), dp(6), dp(12), dp(6));
		menuDotBtn.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) { setDrawerOpen(!drawerOpen); }
		});
		FrameLayout.LayoutParams btnLp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.RIGHT);
		btnLp.setMargins(0, dp(8), dp(10), 0);
		root.addView(menuDotBtn, btnLp);

		setContentView(root);
		getWindow().setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(AppTheme.bg(isWhite)));
        getWindow().getDecorView().setBackgroundColor(AppTheme.bg(isWhite));
        EdgeToEdgeHelper.applyImmersive(this);
		if (hasEditFile) {
			loadFile(new File(editPath));
		}
	}

	@Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) EdgeToEdgeHelper.applyImmersive(this);
    }

    private int controlInk() { return isWhite ? 0xff101820 : 0xfff8fafc; }
    private int controlFill() { return isWhite ? 0xffd5e4f3 : 0xff253750; }
    private int controlEdge() { return isWhite ? 0xff48647f : 0xff95badf; }
    private void styleControl(TextView v) {
        if (android.os.Build.VERSION.SDK_INT >= 21) v.setBackgroundTintList(null);
        v.setBackgroundDrawable(makeCardBg(controlFill(),controlEdge(),dp(8)));
        v.setTextColor(controlInk());
        v.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        v.setAlpha(1f);
    }

    private int dp(int v) {
		return Math.round(v * getResources().getDisplayMetrics().density);
	}

	private GradientDrawable makeCardBg(int fill, int stroke, int radiusPx) {
		GradientDrawable gd = new GradientDrawable();
		gd.setColor(fill);
		gd.setCornerRadius(radiusPx);
		if (stroke != 0) gd.setStroke(Math.max(1, dp(1)), stroke);
		return gd;
	}

	    private void loadFormulaTemplate() {
        items.clear();
        layoutName = "Formula Wheel Custom";
        volumeUpXbox = "KEY_W";
        volumeDownXbox = "KEY_Q";
        if (volKeysDrawerBtn!=null) volKeysDrawerBtn.setText(volKeysLabel());
        gyroSteering = false;
        items.add(new EditorItem("hud_f1", "both", "Formula", 0.25f, 0.18f, 0.34f, 0.64f, false, false));
        EditorItem lt = new EditorItem("slider", "y", "BRAKE", 0.0f, 0.0167f, 0.24f, 0.9706f, true, false);
        lt.axis = "lt"; lt.topHoldPct = 4f; items.add(lt);
        EditorItem rt = new EditorItem("slider", "y", "GAS", 0.76f, 0.02f, 0.24f, 0.98f, true, false);
        rt.axis = "rt"; rt.topHoldPct = 11f; items.add(rt);
        items.add(withXbox(new EditorItem("button", "both", "Shift -", 0.25f, 0.01f, 0.12f, 0.16f, false, false), "KEY_Q"));
        items.add(withXbox(new EditorItem("button", "both", "DRS", 0.376f, 0.01f, 0.12f, 0.16f, false, false), "KEY_D"));
        items.add(withXbox(new EditorItem("button", "both", "Radio", 0.502f, 0.01f, 0.12f, 0.16f, false, false), "KEY_R"));
        items.add(withXbox(new EditorItem("button", "both", "ERS", 0.6f, 0.18f, 0.15f, 0.33f, false, false), "KEY_E"));
        items.get(items.size()-1).dialSteps=2;
        items.get(items.size()-1).springSlider=true;
        items.add(withXbox(new EditorItem("button", "both", "Shift +", 0.628f, 0.01f, 0.12f, 0.16f, false, false), "KEY_W"));
        items.add(withXbox(new EditorItem("button", "both", "BB -", 0.25f, 0.83f, 0.12f, 0.16f, false, false), "KEY_K"));
        items.add(withXbox(new EditorItem("button", "both", "BB +", 0.376f, 0.83f, 0.12f, 0.16f, false, false), "KEY_J"));
        items.add(withXbox(new EditorItem("button", "both", "DIFF -", 0.502f, 0.83f, 0.12f, 0.16f, false, false), "KEY_U"));
        items.add(withXbox(new EditorItem("button", "both", "DIFF +", 0.628f, 0.83f, 0.12f, 0.16f, false, false), "KEY_I"));
        items.add(withXbox(new EditorItem("button", "both", "PIT", 0.6f, 0.52f, 0.15f, 0.14f, false, false), "KEY_P"));
        items.add(withXbox(new EditorItem("button", "both", "MFD", 0.6f, 0.67f, 0.15f, 0.15f, false, false), "KEY_M"));
    }

    private void loadDefaultRacingTemplate() {
		items.clear();
		// Verified zero-overlap Racing Wheel template (matching Ref SS)
		EditorItem brake = new EditorItem("slider", "y", "BRAKE", 0.02f, 0.14f, 0.21f, 0.80f, true, false);
		brake.axis = "lt";
		EditorItem gas = new EditorItem("slider", "y", "GAS", 0.77f, 0.14f, 0.21f, 0.80f, true, false);
		gas.axis = "rt";
		items.add(brake);
		items.add(gas);
		items.add(withXbox(new EditorItem("button", "both", "LB", 0.26f, 0.03f, 0.13f, 0.11f, false, false), "LB"));
		items.add(withXbox(new EditorItem("button", "both", "Guide", 0.42f, 0.03f, 0.16f, 0.11f, false, false), "GUIDE"));
		items.add(withXbox(new EditorItem("button", "both", "RB", 0.61f, 0.03f, 0.13f, 0.11f, false, false), "RB"));
		items.add(withXbox(new EditorItem("button", "both", "Back", 0.26f, 0.17f, 0.14f, 0.11f, false, false), "BACK"));
		items.add(withXbox(new EditorItem("button", "both", "RST", 0.43f, 0.17f, 0.14f, 0.11f, false, true), "NONE"));
		items.add(withXbox(new EditorItem("button", "both", "Start", 0.60f, 0.17f, 0.14f, 0.11f, false, false), "START"));
		items.add(withXbox(new EditorItem("button", "both", "LS", 0.26f, 0.31f, 0.14f, 0.11f, false, false), "L3"));
		items.add(withXbox(new EditorItem("button", "both", "RS", 0.60f, 0.31f, 0.14f, 0.11f, false, false), "R3"));
		items.add(withXbox(new EditorItem("button", "both", "Y", 0.44f, 0.36f, 0.12f, 0.14f, false, false), "Y"));
		items.add(withXbox(new EditorItem("button", "both", "X", 0.29f, 0.49f, 0.12f, 0.14f, false, false), "X"));
		items.add(withXbox(new EditorItem("button", "both", "B", 0.59f, 0.49f, 0.12f, 0.14f, false, false), "B"));
		items.add(withXbox(new EditorItem("button", "both", "A", 0.44f, 0.62f, 0.12f, 0.14f, false, false), "A"));
		items.add(withXbox(new EditorItem("toggle", "both", "STEER", 0.27f, 0.81f, 0.19f, 0.14f, false, false), "STEER"));
		items.add(new EditorItem("slider", "both", "", 0.54f, 0.77f, 0.17f, 0.20f, false, false));
		items.add(new EditorItem("hud_rpm", "x", "RPM", 0.25f, 0.002f, 0.50f, 0.026f, false, false));
		items.add(new EditorItem("hud_pod", "both", "HUD", 0.405f, 0.286f, 0.19f, 0.068f, false, false));
	}

	private EditorItem withXbox(EditorItem it, String target) {
		it.xbox = target;
		return it;
	}

	private void loadFightingPadTemplate() {
		items.clear();
		layoutName = "Fighting Pad (Street Fighter)";
		layoutMode = "joystick";
		gyroSteering = false;
		horizontal = true;
		if (gyroToggleDrawerBtn != null) gyroToggleDrawerBtn.setText(gyroLabel());
		// Matches Ref SS/Update 3/fighintg pad for street fighter.jpeg (zero-overlap 14 controls, includes Y+B and A+B combos!)
		items.add(withXbox(new EditorItem("button", "both", "RT", 0.05f, 0.03f, 0.13f, 0.15f, false, false), "RT"));
		items.add(withXbox(new EditorItem("button", "both", "Back", 0.26f, 0.04f, 0.14f, 0.10f, false, false), "BACK"));
		items.add(withXbox(new EditorItem("button", "both", "Start", 0.42f, 0.04f, 0.14f, 0.10f, false, false), "START"));
		EditorItem ls = new EditorItem("slider", "both", "", 0.07f, 0.30f, 0.22f, 0.38f, false, false);
		ls.axisX = "lx"; ls.axisY = "ly"; items.add(ls);
		EditorItem rs = new EditorItem("slider", "both", "", 0.32f, 0.56f, 0.17f, 0.29f, false, false);
		rs.axisX = "rx"; rs.axisY = "ry"; items.add(rs);
		items.add(withXbox(new EditorItem("button", "both", "LB", 0.52f, 0.22f, 0.14f, 0.22f, false, false), "LB"));
		items.add(withXbox(new EditorItem("button", "both", "LT", 0.68f, 0.22f, 0.14f, 0.22f, false, false), "LT"));
		items.add(withXbox(new EditorItem("button", "both", "RB", 0.84f, 0.22f, 0.14f, 0.22f, false, false), "RB"));
		items.add(withXbox(new EditorItem("button", "both", "Y+B", 0.52f, 0.47f, 0.14f, 0.22f, false, false), "Y+B"));
		items.add(withXbox(new EditorItem("button", "both", "Y", 0.68f, 0.47f, 0.14f, 0.22f, false, false), "Y"));
		items.add(withXbox(new EditorItem("button", "both", "A+B", 0.84f, 0.47f, 0.14f, 0.22f, false, false), "A+B"));
		items.add(withXbox(new EditorItem("button", "both", "X", 0.52f, 0.72f, 0.14f, 0.22f, false, false), "X"));
		items.add(withXbox(new EditorItem("button", "both", "A", 0.68f, 0.72f, 0.14f, 0.22f, false, false), "A"));
		items.add(withXbox(new EditorItem("button", "both", "B", 0.84f, 0.72f, 0.14f, 0.22f, false, false), "B"));
	}

	private void loadXboxTemplate() {
		items.clear();
		layoutName = "Xbox Controller";
		layoutMode = "joystick";
		gyroSteering = false;
		horizontal = true;
		if (gyroToggleDrawerBtn != null) gyroToggleDrawerBtn.setText(gyroLabel());
		items.add(withXbox(new EditorItem("button", "both", "LT", 0.04f, 0.03f, 0.16f, 0.10f, false, false), "LT"));
		items.add(withXbox(new EditorItem("button", "both", "LB", 0.23f, 0.03f, 0.16f, 0.10f, false, false), "LB"));
		items.add(withXbox(new EditorItem("button", "both", "Guide", 0.42f, 0.03f, 0.16f, 0.10f, false, false), "GUIDE"));
		items.add(withXbox(new EditorItem("button", "both", "RB", 0.61f, 0.03f, 0.16f, 0.10f, false, false), "RB"));
		items.add(withXbox(new EditorItem("button", "both", "RT", 0.80f, 0.03f, 0.16f, 0.10f, false, false), "RT"));
		items.add(withXbox(new EditorItem("button", "both", "Back", 0.34f, 0.20f, 0.14f, 0.10f, false, false), "BACK"));
		items.add(withXbox(new EditorItem("button", "both", "Start", 0.52f, 0.20f, 0.14f, 0.10f, false, false), "START"));
		items.add(withXbox(new EditorItem("button", "both", "LS", 0.34f, 0.33f, 0.14f, 0.10f, false, false), "L3"));
		items.add(withXbox(new EditorItem("button", "both", "RS", 0.52f, 0.33f, 0.14f, 0.10f, false, false), "R3"));
		EditorItem ls = new EditorItem("slider", "both", "", 0.08f, 0.26f, 0.20f, 0.34f, false, false);
		ls.axisX = "lx"; ls.axisY = "ly"; items.add(ls);
		items.add(withXbox(new EditorItem("button", "both", "▲", 0.24f, 0.62f, 0.08f, 0.13f, false, false), "DPAD_UP"));
		items.add(withXbox(new EditorItem("button", "both", "◄", 0.14f, 0.76f, 0.09f, 0.09f, false, false), "DPAD_LEFT"));
		items.add(withXbox(new EditorItem("button", "both", "►", 0.33f, 0.76f, 0.09f, 0.09f, false, false), "DPAD_RIGHT"));
		items.add(withXbox(new EditorItem("button", "both", "▼", 0.24f, 0.86f, 0.08f, 0.12f, false, false), "DPAD_DOWN"));
		EditorItem rs = new EditorItem("slider", "both", "", 0.47f, 0.63f, 0.19f, 0.32f, false, false);
		rs.axisX = "rx"; rs.axisY = "ry"; items.add(rs);
		items.add(withXbox(new EditorItem("button", "both", "Y", 0.77f, 0.22f, 0.11f, 0.18f, false, false), "Y"));
		items.add(withXbox(new EditorItem("button", "both", "X", 0.67f, 0.42f, 0.11f, 0.18f, false, false), "X"));
		items.add(withXbox(new EditorItem("button", "both", "B", 0.87f, 0.42f, 0.11f, 0.18f, false, false), "B"));
		items.add(withXbox(new EditorItem("button", "both", "A", 0.77f, 0.62f, 0.11f, 0.18f, false, false), "A"));
	}

	private void loadPs5Template() {
		items.clear();
		layoutName = "PS5 DualSense";
		layoutMode = "joystick";
		gyroSteering = false;
		horizontal = true;
		if (gyroToggleDrawerBtn != null) gyroToggleDrawerBtn.setText(gyroLabel());
		items.add(withXbox(new EditorItem("button", "both", "L2", 0.06f, 0.05f, 0.14f, 0.20f, false, false), "LT"));
		items.add(withXbox(new EditorItem("button", "both", "L1", 0.22f, 0.02f, 0.15f, 0.14f, false, false), "LB"));
		items.add(withXbox(new EditorItem("button", "both", "R1", 0.63f, 0.02f, 0.15f, 0.14f, false, false), "RB"));
		items.add(withXbox(new EditorItem("button", "both", "R2", 0.80f, 0.05f, 0.14f, 0.20f, false, false), "RT"));
		items.add(withXbox(new EditorItem("button", "both", "L3", 0.23f, 0.19f, 0.11f, 0.16f, false, false), "L3"));
		items.add(withXbox(new EditorItem("button", "both", "CRT", 0.36f, 0.19f, 0.09f, 0.14f, false, false), "BACK"));
		items.add(withXbox(new EditorItem("button", "both", "OPT", 0.55f, 0.19f, 0.09f, 0.14f, false, false), "START"));
		items.add(withXbox(new EditorItem("button", "both", "R3", 0.66f, 0.19f, 0.11f, 0.16f, false, false), "R3"));
		items.add(new EditorItem("panel", "both", "PAD", 0.37f, 0.38f, 0.26f, 0.28f, false, false));
		items.add(withXbox(new EditorItem("button", "both", "PS", 0.45f, 0.72f, 0.10f, 0.18f, false, false), "GUIDE"));
		items.add(withXbox(new EditorItem("button", "both", "▲", 0.11f, 0.33f, 0.09f, 0.14f, false, false), "DPAD_UP"));
		items.add(withXbox(new EditorItem("button", "both", "◄", 0.02f, 0.48f, 0.09f, 0.14f, false, false), "DPAD_LEFT"));
		items.add(withXbox(new EditorItem("button", "both", "►", 0.20f, 0.48f, 0.09f, 0.14f, false, false), "DPAD_RIGHT"));
		items.add(withXbox(new EditorItem("button", "both", "▼", 0.11f, 0.63f, 0.09f, 0.14f, false, false), "DPAD_DOWN"));
		items.add(withXbox(new EditorItem("button", "both", "△", 0.80f, 0.33f, 0.09f, 0.14f, false, false), "Y"));
		items.add(withXbox(new EditorItem("button", "both", "□", 0.71f, 0.48f, 0.09f, 0.14f, false, false), "X"));
		items.add(withXbox(new EditorItem("button", "both", "○", 0.89f, 0.48f, 0.09f, 0.14f, false, false), "B"));
		items.add(withXbox(new EditorItem("button", "both", "✕", 0.80f, 0.63f, 0.09f, 0.14f, false, false), "A"));
		EditorItem ls = new EditorItem("slider", "both", "", 0.22f, 0.69f, 0.16f, 0.27f, false, false);
		ls.axisX = "lx"; ls.axisY = "ly"; items.add(ls);
		EditorItem rs = new EditorItem("slider", "both", "", 0.62f, 0.69f, 0.16f, 0.27f, false, false);
		rs.axisX = "rx"; rs.axisY = "ry"; items.add(rs);
	}

	private String folderLabel() {
		return "   Folder: " + (layoutFolder.length() > 0 ? layoutFolder : "Root");
	}

	private void showFolderPickerDialog() {
		setDrawerOpen(false);
		File root = Scanner.getInternalLayoutDir(this);
		final List<String> choices = new ArrayList<String>();
		choices.add("(Root - No Folder)");
		File[] children = root.exists() ? root.listFiles() : null;
		if (children != null) {
			for (File c : children) {
				if (c.isDirectory() && !choices.contains(c.getName())) choices.add(c.getName());
			}
		}
		if (layoutFolder.length() > 0 && !choices.contains(layoutFolder)) choices.add(layoutFolder);
		choices.add("+ New Folder...");

		new AlertDialog.Builder(this)
			.setTitle("Save Layout Into Folder")
			.setItems(choices.toArray(new String[choices.size()]), new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					if (which == 0) {
						layoutFolder = "";
						if (folderDrawerBtn != null) folderDrawerBtn.setText(folderLabel());
					} else if (which == choices.size() - 1) {
						final EditText input = new EditText(LayoutEditorActivity.this);
						input.setHint("e.g. Fighting Games");
						input.setSingleLine(true);
						new AlertDialog.Builder(LayoutEditorActivity.this)
							.setTitle("New Folder Name")
							.setView(input)
							.setPositiveButton("Use Folder", new DialogInterface.OnClickListener() {
								@Override public void onClick(DialogInterface d, int w) {
									String fn = input.getText().toString().trim().replaceAll("[\\\\/:*?\"<>|]", "");
									if (fn.length() > 0) {
										layoutFolder = fn;
										if (folderDrawerBtn != null) folderDrawerBtn.setText(folderLabel());
									}
								}
							})
							.setNegativeButton("Cancel", null)
							.show();
					} else {
						layoutFolder = choices.get(which);
						if (folderDrawerBtn != null) folderDrawerBtn.setText(folderLabel());
					}
				}
			})
			.setNegativeButton("Cancel", null)
			.show();
	}

	private String gyroLabel() {
		return gyroSteering ? "   Gyro Steering: ON" : "   Gyro Steering: OFF (Tilt)";
	}

	private String volKeysLabel() {
		String u = volumeUpXbox.length() > 0 ? volumeUpXbox : "Vol";
		String d = volumeDownXbox.length() > 0 ? volumeDownXbox : "Vol";
		return "   Vol Keys: +" + u.replace("KEY_", "") + " / -" + d.replace("KEY_", "");
	}

	private void showVolumeKeysDialog() {
		setDrawerOpen(false);
		LinearLayout box = new LinearLayout(this);
		box.setOrientation(LinearLayout.VERTICAL);
		box.setPadding(dp(18), dp(12), dp(18), dp(8));

		TextView tvUp = new TextView(this);
		tvUp.setText("Volume UP (e.g. RB = Upshift):");
		tvUp.setTextColor(AppTheme.text(isWhite));
		box.addView(tvUp);
		final Button btnUp = makePickerButton(findXboxLabel(volumeUpXbox) + "   ▾");
		btnUp.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) {
				pickXboxForKey("Volume UP Button", volumeUpXbox, new StringCallback() {
					@Override public void onPick(String key) {
						volumeUpXbox = key;
						btnUp.setText(findXboxLabel(key) + "   ▾");
						if (volKeysDrawerBtn != null) volKeysDrawerBtn.setText(volKeysLabel());
					}
				});
			}
		});
		box.addView(btnUp);

		TextView tvDn = new TextView(this);
		tvDn.setText("Volume DOWN (e.g. LB = Downshift):");
		tvDn.setTextColor(AppTheme.text(isWhite));
		tvDn.setPadding(0, dp(10), 0, 0);
		box.addView(tvDn);
		final Button btnDn = makePickerButton(findXboxLabel(volumeDownXbox) + "   ▾");
		btnDn.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) {
				pickXboxForKey("Volume DOWN Button", volumeDownXbox, new StringCallback() {
					@Override public void onPick(String key) {
						volumeDownXbox = key;
						btnDn.setText(findXboxLabel(key) + "   ▾");
						if (volKeysDrawerBtn != null) volKeysDrawerBtn.setText(volKeysLabel());
					}
				});
			}
		});
		box.addView(btnDn);

		new AlertDialog.Builder(this)
			.setTitle("Physical Volume Buttons")
			.setView(box)
			.setPositiveButton("Done", null)
			.show();
	}

	private String findXboxLabel(String key) {
		if (key == null || key.length() == 0) return "Normal Volume (Disabled)";
		for (int i = 0; i < XBOX_BTN_KEYS.length; i++) {
			if (XBOX_BTN_KEYS[i].equalsIgnoreCase(key)) return XBOX_BTN_LABELS[i];
		}
		return key;
	}

	private void pickXboxForKey(String title, String currentKey, final StringCallback cb) {
		int cur = 0;
		for (int i = 0; i < XBOX_BTN_KEYS.length; i++) {
			if (XBOX_BTN_KEYS[i].equalsIgnoreCase(currentKey)) cur = i;
		}
		new AlertDialog.Builder(this)
			.setTitle(title)
			.setSingleChoiceItems(XBOX_BTN_LABELS, cur, new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					cb.onPick(XBOX_BTN_KEYS[which]);
					dialog.dismiss();
				}
			})
			.setNegativeButton("Cancel", null)
			.show();
	}

	private void launchLiveTestOnPC() {
		if (items.isEmpty()) {
			Toast.makeText(this, "Add at least one control first.", Toast.LENGTH_SHORT).show();
			return;
		}
		setDrawerOpen(false);
		closeSettingsPanel();
		try {
			JSONObject root = buildLayoutJson(layoutName);
			ModeSpec spec = JsonDecoder.decodeLayout(root.toString());
			Intent i = new Intent(this, Buttons.class);
			i.putExtra(Buttons.MODE_SPEC, spec);
			i.putExtra(Buttons.EXTRA_TEST_MODE, true);
			startActivity(i);
		} catch (Exception e) {
			Toast.makeText(this, "Could not start live test: " + e.getMessage(), Toast.LENGTH_LONG).show();
		}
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
		b.setTextColor(AppTheme.text(isWhite));
		b.setTextSize(13);
		b.setBackgroundColor(0x00000000);
		b.setPadding(dp(4), dp(8), dp(4), dp(8));
		b.setOnClickListener(listener);
		return b;
	}

	private void addWidget(String type, String orientation, String label, float x, float y, float w, float h, boolean pedal, String axis) {
		EditorItem it = new EditorItem(type, orientation, label, x, y, w, h, pedal, false);
		it.axis = axis;
		items.add(it);
		setDrawerOpen(false);
		canvasView.invalidate();
	}

	private void editDial(final EditorItem it,final Button settings){
        LinearLayout form=new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(18),dp(8),dp(18),dp(8));
        form.setBackgroundColor(AppTheme.card(isWhite));
        EditText count=makeDarkInput(String.valueOf(it.dialSteps));
        count.setInputType(android.text.InputType.TYPE_CLASS_NUMBER);
        EditText mapping=makeDarkInput(it.dialKeys);
        form.addView(makeSubText("Positions (minimum 2)"));
        form.addView(count);
        if(it.springSlider){count.setVisibility(View.GONE); form.getChildAt(0).setVisibility(View.GONE);}
        form.addView(makeSubText(it.springSlider?"Up / down keys, e.g. V/C.":"Clockwise / counterclockwise keys, e.g. V/C. Or one key per position, e.g. A,B,C for 3 positions."));
        form.addView(mapping);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle(it.springSlider?"Spring slider":"Rotary dial").setView(form)
            .setNegativeButton("Cancel",null).setPositiveButton("Apply",null).show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            int n;
            try { n=Integer.parseInt(count.getText().toString()); }
            catch(NumberFormatException e){ n=0; }
            String keys=mapping.getText().toString().trim().toUpperCase(Locale.US);
            if(n<2){ count.setError("Enter at least 2 positions");return; }
            if((it.springSlider && !keys.contains("/")) || uk.digitalsquid.droidpad.buttons.ErsDial.keys(n,keys)==null){
                mapping.setError("Use two keys separated by / or "+n+" comma-separated keyboard keys");return;
            }
            it.dialSteps=n;
            it.dialKeys=keys;
            settings.setText("Dial • "+n+" positions   "+keys);
            canvasView.invalidate();
            dialog.dismiss();
        });
    }

    private void closeSettingsPanel() {
		settingsHost.removeAllViews();
		settingsHost.setVisibility(View.GONE);
        menuDotBtn.setVisibility(View.VISIBLE);
	}

	// ---- Glassmorphic Left-Docked Settings Panel (Ref SS/update 2) ----
	private void showItemSettings(final EditorItem it) {
		setDrawerOpen(false);
		settingsHost.removeAllViews();

		LinearLayout outer = new LinearLayout(this);
		outer.setOrientation(LinearLayout.VERTICAL);
		outer.setBackgroundDrawable(makeCardBg(AppTheme.card(isWhite), AppTheme.border(isWhite), dp(16)));
		outer.setPadding(dp(10), dp(10), dp(10), dp(10));

		// Header row: Title + Close X button
		LinearLayout header = new LinearLayout(this);
		header.setOrientation(LinearLayout.HORIZONTAL);
		header.setGravity(Gravity.CENTER_VERTICAL);
		header.setPadding(dp(4), 0, 0, dp(8));

		TextView badge = new TextView(this);
		badge.setText(it.type.equals("slider") ? "SL" : (it.type.equals("toggle") ? "TG" : "BT"));
		badge.setTextColor(controlInk());
		badge.setTextSize(12);
		badge.setGravity(Gravity.CENTER);
		styleControl(badge);
		header.addView(badge, new LinearLayout.LayoutParams(dp(34), dp(34)));

		LinearLayout titleBox = new LinearLayout(this);
		titleBox.setOrientation(LinearLayout.VERTICAL);
		titleBox.setPadding(dp(10), 0, 0, 0);
		TextView titleTv = new TextView(this);
		titleTv.setText(it.type.equals("slider") ? "Slider" : (it.type.equals("toggle") ? "Toggle" : (it.type.equals("panel") ? "Touchpad" : "Button")));
		titleTv.setTextColor(AppTheme.text(isWhite));
		titleTv.setTextSize(15);
		TextView subTv = new TextView(this);
		subTv.setText((it.type.equals("slider") ? "Axis" : it.text) + "  •  Drag bar to move");
		subTv.setTextColor(AppTheme.text(isWhite));
		subTv.setTextSize(10);
		titleBox.addView(titleTv);
		titleBox.addView(subTv);
		header.addView(titleBox, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

		// Make the header bar smoothly draggable so users can uncover any control behind the panel
		header.setOnTouchListener(new View.OnTouchListener() {
			float startRawX, startRawY;
			int startLeft, startTop;

			@Override
			public boolean onTouch(View v, MotionEvent event) {
				FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) settingsHost.getLayoutParams();
				View parent = (View) settingsHost.getParent();
				int action = event.getAction() & MotionEvent.ACTION_MASK;
				if (action == MotionEvent.ACTION_DOWN) {
					startRawX = event.getRawX();
					startRawY = event.getRawY();
					startLeft = lp.leftMargin;
					startTop = lp.topMargin;
					return true;
				} else if (action == MotionEvent.ACTION_MOVE) {
					int pw = (parent != null) ? parent.getWidth() : settingsHost.getWidth();
					int ph = (parent != null) ? parent.getHeight() : settingsHost.getHeight();
					int maxL = Math.max(0, pw - settingsHost.getWidth());
					int maxT = Math.max(0, ph - Math.min(settingsHost.getHeight(), ph) + ph / 2);
					lp.gravity = Gravity.LEFT | Gravity.TOP;
					lp.leftMargin = Math.max(0, Math.min(maxL, startLeft + Math.round(event.getRawX() - startRawX)));
					lp.topMargin = Math.max(0, Math.min(maxT, startTop + Math.round(event.getRawY() - startRawY)));
					lp.bottomMargin = dp(8);
					settingsHost.setLayoutParams(lp);
					return true;
				}
				return false;
			}
		});

		// Smart auto-dock: open opposite the control so it isn't covered initially (still freely draggable!)
		View rootP = (View) settingsHost.getParent();
		if (rootP != null && rootP.getWidth() > dp(380)) {
			FrameLayout.LayoutParams slp = (FrameLayout.LayoutParams) settingsHost.getLayoutParams();
			slp.gravity = Gravity.LEFT | Gravity.TOP;
			if (it.x + it.w * 0.5f < 0.45f) {
				slp.leftMargin = Math.max(dp(8), rootP.getWidth() - dp(340) - dp(8));
			} else {
				slp.leftMargin = dp(8);
			}
			slp.topMargin = dp(8);
			slp.bottomMargin = dp(8);
			settingsHost.setLayoutParams(slp);
		}

		Button closeBtn = new Button(this);
		closeBtn.setText("X");
		closeBtn.setTextColor(AppTheme.text(isWhite));
		closeBtn.setTextSize(13);
		styleControl(closeBtn);
		closeBtn.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) { closeSettingsPanel(); }
		});
		header.addView(closeBtn, new LinearLayout.LayoutParams(dp(36), dp(34)));
		outer.addView(header);

		ScrollView sc = new ScrollView(this);
		LinearLayout body = new LinearLayout(this);
		body.setOrientation(LinearLayout.VERTICAL);
		sc.addView(body);
		outer.addView(sc, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

		// Label card
		LinearLayout labelCard = makeSectionCard();
		labelCard.addView(makeSectionTitle("Label"));
		final EditText labelEt = makeDarkInput(it.text);
		labelEt.addTextChangedListener(new TextWatcher() {
			@Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
			@Override public void onTextChanged(CharSequence s, int start, int before, int count) {}
			@Override public void afterTextChanged(Editable s) {
				it.text = s.toString();
				canvasView.invalidate();
			}
		});
		labelCard.addView(labelEt);
		body.addView(labelCard);

		if (it.type.equals("slider")) {
			// Axis picker(s): dual-axis Joystick gets separate Axis X and Axis Y pickers!
			LinearLayout axisCard = makeSectionCard();
			if (it.orientation.equals("both")) {
				axisCard.addView(makeSectionTitle("Joystick Axes"));
				axisCard.addView(makeSubText("Map X (left/right) and Y (up/down) independently."));
				axisCard.addView(makeAxisPickerRow("Axis X", it.axisX, new StringCallback() {
					@Override public void onPick(String key) {
						it.axisX = key;
						canvasView.invalidate();
					}
				}));
				axisCard.addView(makeAxisPickerRow("Axis Y", it.axisY, new StringCallback() {
					@Override public void onPick(String key) {
						it.axisY = key;
						canvasView.invalidate();
					}
				}));
			} else {
				axisCard.addView(makeSectionTitle("Axis"));
				String curKey = it.orientation.equals("x")
					? (it.axisX.length() > 0 ? it.axisX : it.axis)
					: (it.axisY.length() > 0 ? it.axisY : it.axis);
				axisCard.addView(makeAxisPickerRow("Axis", curKey, new StringCallback() {
					@Override public void onPick(String key) {
						it.axis = key;
						if (it.orientation.equals("x")) it.axisX = key;
						else it.axisY = key;
						canvasView.invalidate();
					}
				}));
			}
			body.addView(axisCard);

			// Auto Reset Position card (matching Ref SS/update 2 screenshot 2)
			LinearLayout rstCard = makeSectionCard();
			rstCard.addView(makeSectionTitle("Auto Reset Position"));
			rstCard.addView(makeSubText("Auto return to a preferred position when released."));
			final CheckBox autoRstChk = makeDarkCheck("Auto Reset Position", it.autoReset);
			final CheckBox pedalChk = makeDarkCheck("Pedal mode (0% -> 100%)", it.pedal);
			autoRstChk.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) { it.autoReset = checked; }
			});
			pedalChk.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) {
					it.pedal = checked;
					if (checked) it.autoResetPos = -1.0f;
					canvasView.invalidate();
				}
			});
			rstCard.addView(autoRstChk);
			rstCard.addView(pedalChk);
			rstCard.addView(makeFloatSliderRow("Reset Value", it.autoResetPos, -1.0f, 1.0f, new FloatCallback() {
				@Override public void onChange(float v) { it.autoResetPos = v; }
			}));
			rstCard.addView(makeFloatSliderRow("Top Space %", it.topHoldPct, 0f, 45f, new FloatCallback() {
				@Override public void onChange(float v) {
					it.topHoldPct = Math.round(v);
					canvasView.invalidate();
				}
			}));
			body.addView(rstCard);

			// Rotation card (matching Ref SS/update 2 screenshot 3)
			LinearLayout rotCard = makeSectionCard();
			rotCard.addView(makeSectionTitle("Rotation"));
			rotCard.addView(makeSubText("Rotate the slider to match your layout or device orientation."));
			rotCard.addView(makeFloatSliderRow("Deg", it.rotation, 0f, 360f, new FloatCallback() {
				@Override public void onChange(float v) {
					it.rotation = Math.round(v);
					canvasView.invalidate();
				}
			}));
			body.addView(rotCard);
		}

		if (it.type.equals("button") || it.type.equals("toggle")) {
			// Xbox 360 Input Mapping picker button + Multi-Input Combo button (e.g. Y+B, A+B)
			LinearLayout mapCard = makeSectionCard();
			mapCard.addView(makeSectionTitle("Gamepad or keyboard"));
			mapCard.addView(makeSubText("Tap to pick a single input or combine up to 4 buttons (e.g. Y+B)."));
			String curLabel = (it.xbox == null || it.xbox.length() == 0) ? XBOX_BTN_LABELS[0] : findXboxLabel(it.xbox);
			final Button xboxBtn = makePickerButton(curLabel + "   ▾");
			xboxBtn.setOnClickListener(new View.OnClickListener() {
				@Override public void onClick(View v) {
					int cur = 0;
					for (int i = 0; i < XBOX_BTN_KEYS.length; i++) {
						if (XBOX_BTN_KEYS[i].equalsIgnoreCase(it.xbox)) cur = i;
					}
					new AlertDialog.Builder(LayoutEditorActivity.this)
						.setTitle("Choose button or key")
						.setSingleChoiceItems(XBOX_BTN_LABELS, cur, new DialogInterface.OnClickListener() {
							@Override public void onClick(DialogInterface dialog, int which) {
								it.xbox = XBOX_BTN_KEYS[which];
								xboxBtn.setText(XBOX_BTN_LABELS[which] + "   ▾");
								canvasView.invalidate();
								dialog.dismiss();
							}
						})
						.setNegativeButton("Cancel", null)
						.show();
				}
			});
			mapCard.addView(xboxBtn);
			Button comboBtn = makePickerButton("+ Multi-Input Combo (e.g. Y+B)...");
			comboBtn.setOnClickListener(new View.OnClickListener() {
				@Override public void onClick(View v) {
					final String[] cKeys = { "A", "B", "X", "Y", "LB", "RB", "LT", "RT", "BACK", "START", "L3", "R3", "GUIDE", "TP_CLICK", "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT" };
					final String[] cLabels = { "A / ✕", "B / ○", "X / □", "Y / △", "LB / L1", "RB / R1", "LT / L2", "RT / R2", "BACK / CRT", "START / OPT", "L3", "R3", "GUIDE / PS", "TP_CLICK", "D-Pad UP", "D-Pad DOWN", "D-Pad LEFT", "D-Pad RIGHT" };
					final boolean[] checked = new boolean[cKeys.length];
					String cur = it.xbox != null ? it.xbox.toUpperCase(Locale.US) : "";
					String[] curParts = cur.split("[+,]");
					for (String cp : curParts) {
						String trim = cp.trim();
						for (int i = 0; i < cKeys.length; i++) {
							if (cKeys[i].equals(trim)) checked[i] = true;
						}
					}
					new AlertDialog.Builder(LayoutEditorActivity.this)
						.setTitle("Combine Multiple Inputs (max 4)")
						.setMultiChoiceItems(cLabels, checked, new DialogInterface.OnMultiChoiceClickListener() {
							@Override public void onClick(DialogInterface dialog, int which, boolean isChecked) {
								checked[which] = isChecked;
							}
						})
						.setPositiveButton("Apply Combo", new DialogInterface.OnClickListener() {
							@Override public void onClick(DialogInterface dialog, int which) {
								StringBuilder sb = new StringBuilder();
								int count = 0;
								for (int i = 0; i < cKeys.length && count < 4; i++) {
									if (checked[i]) {
										if (sb.length() > 0) sb.append('+');
										sb.append(cKeys[i]);
										count++;
									}
								}
								it.xbox = sb.toString();
								xboxBtn.setText((it.xbox.length() == 0 ? XBOX_BTN_LABELS[0] : findXboxLabel(it.xbox)) + "   ▾");
								if (count > 1 && it.text.length() <= 4) it.text = it.xbox;
								canvasView.invalidate();
							}
						})
						.setNegativeButton("Cancel", null)
						.show();
				}
			});
			if(it.dialSteps>0){
                final Button settings=makePickerButton(it.springSlider?"Up / down  "+it.dialKeys:"Dial • "+it.dialSteps+" positions   "+it.dialKeys);
                settings.setOnClickListener(v -> editDial(it,settings));
                mapCard.addView(makeSubText("Button above controls tap. Rotate to change position."));
                mapCard.addView(settings);
            } else mapCard.addView(comboBtn);
			body.addView(mapCard);
		}

		if (it.type.equals("button")) {
			// Button behavior toggles card (matching Ref SS/update 2 screenshot 1)
			LinearLayout bCard = makeSectionCard();
			bCard.addView(makeSectionTitle("Button Options"));
			CheckBox cConfirm = makeDarkCheck("Need confirmation before send keystroke.", it.confirm);
			cConfirm.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) { it.confirm = checked; }
			});
			CheckBox cLong = makeDarkCheck("Enable long press to keep down", it.longPress);
			cLong.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) { it.longPress = checked; }
			});
			CheckBox cRep = makeDarkCheck("Enable repeat mode", it.repeat);
			cRep.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) { it.repeat = checked; }
			});
			CheckBox cRst = makeDarkCheck("Reset / Re-center gyro steering", it.reset);
			cRst.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) { it.reset = checked; canvasView.invalidate(); }
			});
			bCard.addView(cConfirm);
			bCard.addView(cLong);
			bCard.addView(cRep);
			bCard.addView(cRst);
			body.addView(bCard);
		}

		if (it.type.startsWith("hud_")) {
			LinearLayout hCard = makeSectionCard();
			hCard.addView(makeSectionTitle("F1 25 Telemetry HUD"));
			hCard.addView(makeSubText("Local-only display element (never sent to PC controller)."));
			final String[] hudLabels = { "RPM Shift Lights (15 LEDs)", "Full Pod (Gear/Speed/DRS/ERS)", "Gear Display", "Speed + DRS", "ERS Battery Bar", "Formula Dashboard" };
			final String[] hudKeys = { "hud_rpm", "hud_pod", "hud_gear", "hud_speed", "hud_ers", "hud_f1" };
			int hsel = 1;
			for (int i = 0; i < hudKeys.length; i++) {
				if (hudKeys[i].equals(it.type)) hsel = i;
			}
			final Button hudTypeBtn = makePickerButton(hudLabels[hsel] + "   ▾");
			hudTypeBtn.setOnClickListener(new View.OnClickListener() {
				@Override public void onClick(View v) {
					int cur = 1;
					for (int i = 0; i < hudKeys.length; i++) {
						if (hudKeys[i].equals(it.type)) cur = i;
					}
					new AlertDialog.Builder(LayoutEditorActivity.this)
						.setTitle("HUD Element Type")
						.setSingleChoiceItems(hudLabels, cur, new DialogInterface.OnClickListener() {
							@Override public void onClick(DialogInterface dialog, int which) {
								it.type = hudKeys[which];
								hudTypeBtn.setText(hudLabels[which] + "   ▾");
								canvasView.invalidate();
								dialog.dismiss();
							}
						})
						.setNegativeButton("Cancel", null)
						.show();
				}
			});
			hCard.addView(hudTypeBtn);
			CheckBox cAlways = makeDarkCheck("Always show (even when F1 25 is offline)", it.alwaysShow);
			cAlways.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
				@Override public void onCheckedChanged(CompoundButton b, boolean checked) { it.alwaysShow = checked; }
			});
			hCard.addView(cAlways);
			body.addView(hCard);
		}

		// Position & Size (Frame) card (matching Ref SS/update 2 screenshots 4 & 5)
		LinearLayout posCard = makeSectionCard();
		posCard.addView(makeSectionTitle("Position & Size (0-1)"));
		posCard.addView(makeSubText("Fine-tune normalized position and frame size."));
		posCard.addView(makeFloatSliderRow("Left", it.x, 0f, 0.95f, new FloatCallback() {
			@Override public void onChange(float v) { it.x = Math.min(v, 1f - it.w); canvasView.invalidate(); }
		}));
		posCard.addView(makeFloatSliderRow("Top", it.y, 0f, 0.90f, new FloatCallback() {
			@Override public void onChange(float v) { it.y = Math.max(0f, Math.min(0.88f, v)); canvasView.invalidate(); }
		}));
		posCard.addView(makeFloatSliderRow("Width", it.w, 0.05f, 1.0f, new FloatCallback() {
			@Override public void onChange(float v) { it.w = v; if (it.x + it.w > 1f) it.x = 1f - it.w; canvasView.invalidate(); }
		}));
		posCard.addView(makeFloatSliderRow("Height", it.h, 0.02f, 1.5f, new FloatCallback() {
			@Override public void onChange(float v) { it.h = v; canvasView.invalidate(); }
		}));
		body.addView(posCard);

		// Red pill Remove button (matching Ref SS/update 2 screenshot 3)
		Button removeBtn = new Button(this);
		removeBtn.setText("Remove");
		removeBtn.setAllCaps(false);
		removeBtn.setTextColor(0xFFFFFFFF);
		removeBtn.setTextSize(14);
		removeBtn.setBackgroundDrawable(makeCardBg(0xFF5C151D, 0xFF991B1B, dp(22)));
		LinearLayout.LayoutParams rmLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(42));
		rmLp.setMargins(dp(12), dp(8), dp(12), dp(6));
		removeBtn.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) {
				items.remove(it);
				closeSettingsPanel();
				canvasView.invalidate();
			}
		});
		body.addView(removeBtn, rmLp);

		settingsHost.addView(outer, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
		settingsHost.setVisibility(View.VISIBLE);
        menuDotBtn.setVisibility(View.GONE);
	}

	private interface FloatCallback {
		void onChange(float val);
	}

	private interface StringCallback {
		void onPick(String key);
	}

	private LinearLayout makeAxisPickerRow(final String label, String initialKey, final StringCallback cb) {
		LinearLayout row = new LinearLayout(this);
		row.setOrientation(LinearLayout.VERTICAL);
		TextView lbl = makeSubText(label);
		row.addView(lbl);
		final String[] state = new String[] { initialKey != null ? initialKey : "" };
		int sel = 0;
		for (int i = 0; i < AXIS_KEYS.length; i++) {
			if (AXIS_KEYS[i].equalsIgnoreCase(state[0])) sel = i;
		}
		final Button btn = makePickerButton(AXIS_LABELS[sel] + "   ▾");
		btn.setOnClickListener(new View.OnClickListener() {
			@Override public void onClick(View v) {
				int cur = 0;
				for (int i = 0; i < AXIS_KEYS.length; i++) {
					if (AXIS_KEYS[i].equalsIgnoreCase(state[0])) cur = i;
				}
				new AlertDialog.Builder(LayoutEditorActivity.this)
					.setTitle("Select " + label)
					.setSingleChoiceItems(AXIS_LABELS, cur, new DialogInterface.OnClickListener() {
						@Override public void onClick(DialogInterface dialog, int which) {
							state[0] = AXIS_KEYS[which];
							btn.setText(AXIS_LABELS[which] + "   ▾");
							cb.onPick(state[0]);
							dialog.dismiss();
						}
					})
					.setNegativeButton("Cancel", null)
					.show();
			}
		});
		row.addView(btn);
		return row;
	}

	private Button makePickerButton(String txt) {
		Button b = new Button(this);
		b.setText(txt);
		b.setAllCaps(false);
		b.setGravity(Gravity.LEFT | Gravity.CENTER_VERTICAL);
		b.setTextColor(controlInk());
		b.setTextSize(14);
		styleControl(b);
		b.setPadding(dp(10), dp(8), dp(10), dp(8));
		LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
		lp.setMargins(0, dp(4), 0, dp(2));
		b.setLayoutParams(lp);
		return b;
	}

	private LinearLayout makeSectionCard() {
		LinearLayout card = new LinearLayout(this);
		card.setOrientation(LinearLayout.VERTICAL);
		card.setBackgroundDrawable(makeCardBg(AppTheme.card(isWhite), AppTheme.borderSoft(isWhite), dp(12)));
		card.setPadding(dp(10), dp(8), dp(10), dp(8));
		LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
		lp.setMargins(0, 0, 0, dp(8));
		card.setLayoutParams(lp);
		return card;
	}

	private TextView makeSectionTitle(String txt) {
		TextView tv = new TextView(this);
		tv.setText(txt);
		tv.setTextColor(controlInk());
		tv.setTextSize(13);
		tv.setPadding(0, 0, 0, dp(2));
		return tv;
	}

	private TextView makeSubText(String txt) {
		TextView tv = new TextView(this);
		tv.setText(txt);
		tv.setTextColor(AppTheme.text(isWhite));
		tv.setTextSize(10);
		tv.setPadding(0, 0, 0, dp(4));
		return tv;
	}

	private CheckBox makeDarkCheck(String txt, boolean checked) {
		CheckBox cb = new CheckBox(this);
		cb.setText(txt);
		cb.setTextColor(controlInk());
        if (android.os.Build.VERSION.SDK_INT >= 21)
            cb.setButtonTintList(android.content.res.ColorStateList.valueOf(controlEdge()));
		cb.setTextSize(11);
		cb.setChecked(checked);
		return cb;
	}

	private EditText makeDarkInput(String value) {
		EditText et = new EditText(this);
		et.setText(value);
		et.setTextColor(AppTheme.text(isWhite));
		et.setTextSize(12);
		et.setSingleLine(true);
		styleControl(et);
		et.setPadding(dp(8), dp(5), dp(8), dp(5));
		return et;
	}

	private View makeFloatSliderRow(final String label, float initial, final float min, final float max, final FloatCallback cb) {
		LinearLayout row = new LinearLayout(this);
		row.setOrientation(LinearLayout.HORIZONTAL);
		row.setGravity(Gravity.CENTER_VERTICAL);
		row.setPadding(0, dp(3), 0, dp(3));

		final TextView valTv = new TextView(this);
		valTv.setText(label + ": " + String.format(Locale.US, max > 10f ? "%.0f" : "%.2f", initial));
		valTv.setTextColor(AppTheme.text(isWhite));
		valTv.setTextSize(10);
		row.addView(valTv, new LinearLayout.LayoutParams(dp(74), ViewGroup.LayoutParams.WRAP_CONTENT));

		SeekBar sb = new SeekBar(this);
        if (android.os.Build.VERSION.SDK_INT >= 21) {
            sb.setThumbTintList(android.content.res.ColorStateList.valueOf(controlInk()));
            sb.setProgressTintList(android.content.res.ColorStateList.valueOf(controlEdge()));
        }
		sb.setMax(100);
		int initProg = Math.round(((initial - min) / Math.max(0.0001f, max - min)) * 100f);
		sb.setProgress(Math.max(0, Math.min(100, initProg)));
		sb.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
			@Override public void onProgressChanged(SeekBar seekBar, int progress, boolean fromUser) {
				if (!fromUser) return;
				float v = min + (progress / 100f) * (max - min);
				valTv.setText(label + ": " + String.format(Locale.US, max > 10f ? "%.0f" : "%.2f", v));
				cb.onChange(v);
			}
			@Override public void onStartTrackingTouch(SeekBar seekBar) {}
			@Override public void onStopTrackingTouch(SeekBar seekBar) {}
		});
		row.addView(sb, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
		return row;
	}

	// ---- Save / Load ----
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

	private JSONObject buildLayoutJson(String name) throws JSONException {
		JSONObject root = new JSONObject();
		root.put("name", name);
		root.put("folder", layoutFolder != null ? layoutFolder : "");
		root.put("description", "Custom " + layoutMode + " (Tilt) - " + items.size() + " controls");
		root.put("mode", layoutMode);
		root.put("steering", "accel");
		root.put("horizontal", horizontal);
		root.put("volumeUp", volumeUpXbox != null ? volumeUpXbox : "");
		root.put("volumeDown", volumeDownXbox != null ? volumeDownXbox : "");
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
			o.put("topHoldPct", Math.round(it.topHoldPct));
			o.put("autoReset", it.autoReset);
			o.put("autoResetPos", it.autoResetPos);
			o.put("rotation", it.rotation);
			o.put("axis", it.axis);
			o.put("axisX", it.axisX != null ? it.axisX : "");
			o.put("axisY", it.axisY != null ? it.axisY : "");
			o.put("reset", it.reset);
			o.put("confirm", it.confirm);
			o.put("longPress", it.longPress);
			o.put("repeat", it.repeat);
			o.put("alwaysShow", it.alwaysShow);
			o.put("xbox", it.xbox != null ? it.xbox : "");
            if(it.springSlider)o.put("springSlider",true);
            if(it.dialSteps>0){o.put("dialSteps",it.dialSteps);o.put("dialKeys",it.dialKeys);}
			arr.put(o);
		}
		root.put("items", arr);
		return root;
	}

	private void saveLayoutToFile(String name, boolean finishAfter) {
		if (items.isEmpty()) {
			Toast.makeText(this, "Add at least one control first.", Toast.LENGTH_SHORT).show();
			return;
		}
		try {
			JSONObject root = buildLayoutJson(name);

			File baseDir = Scanner.getInternalLayoutDir(this);
			String cleanFolder = layoutFolder != null ? layoutFolder.trim().replaceAll("[\\\\/:*?\"<>|]", "") : "";
			File dir = cleanFolder.length() > 0 ? new File(baseDir, cleanFolder) : baseDir;
			if (!dir.exists()) dir.mkdirs();
			String slug = name.toLowerCase(Locale.US).replaceAll("[^a-z0-9]+", "_").replaceAll("^_|_$", "");
			if (slug.length() == 0) slug = "layout";
			File outFile = new File(dir, slug + ".json");
			FileOutputStream fos = new FileOutputStream(outFile);
			fos.write(root.toString(2).getBytes("UTF-8"));
			fos.close();

			Toast.makeText(this, "Saved \"" + name + "\"" + (cleanFolder.length() > 0 ? (" in " + cleanFolder) : "") + "!", Toast.LENGTH_SHORT).show();
			if (finishAfter) finish();
		} catch (Exception e) {
			Toast.makeText(this, "Save failed: " + e.getMessage(), Toast.LENGTH_LONG).show();
		}
	}

	private void collectJsonFiles(File dir, String prefix, List<File> outFiles, List<String> outLabels) {
		File[] list = dir.exists() ? dir.listFiles() : null;
		if (list == null) return;
		for (File f : list) {
			if (f.isDirectory()) {
				String next = prefix.length() == 0 ? f.getName() : (prefix + "/" + f.getName());
				collectJsonFiles(f, next, outFiles, outLabels);
			} else if (f.isFile() && f.getName().toLowerCase(Locale.US).endsWith(".json")) {
				outFiles.add(f);
				outLabels.add(prefix.length() == 0 ? f.getName() : (prefix + " / " + f.getName()));
			}
		}
	}

	private void showLoadDialog() {
		File dir = Scanner.getInternalLayoutDir(this);
		final List<File> files = new ArrayList<File>();
		List<String> labels = new ArrayList<String>();
		collectJsonFiles(dir, "", files, labels);
		if (files.isEmpty()) {
			Toast.makeText(this, "No saved custom layouts yet.", Toast.LENGTH_SHORT).show();
			return;
		}
		new AlertDialog.Builder(this)
			.setTitle("Load Saved Layout")
			.setItems(labels.toArray(new String[labels.size()]), new DialogInterface.OnClickListener() {
				@Override public void onClick(DialogInterface dialog, int which) {
					loadFile(files.get(which));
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
			layoutFolder = root.optString("folder", "");
			if (layoutFolder.length() == 0 && file.getParentFile() != null) {
				File base = Scanner.getInternalLayoutDir(this);
				if (!file.getParentFile().getAbsolutePath().equals(base.getAbsolutePath())
					&& file.getParentFile().getAbsolutePath().startsWith(base.getAbsolutePath())) {
					layoutFolder = file.getParentFile().getName();
				}
			}
			if (folderDrawerBtn != null) folderDrawerBtn.setText(folderLabel());
			layoutMode = root.optString("mode", "joystick");
			gyroSteering = false;
			horizontal = root.optBoolean("horizontal", true);
			volumeUpXbox = root.optString("volumeUp", "");
			volumeDownXbox = root.optString("volumeDown", "");
			if (gyroToggleDrawerBtn != null) gyroToggleDrawerBtn.setText(gyroLabel());
			if (volKeysDrawerBtn != null) volKeysDrawerBtn.setText(volKeysLabel());

			float gx = Math.max(1f, (float) root.optDouble("gridX", 1));
			float gy = Math.max(1f, (float) root.optDouble("gridY", 1));

			items.clear();
			JSONArray arr = root.getJSONArray("items");
			for (int i = 0; i < arr.length(); i++) {
				JSONObject o = arr.getJSONObject(i);
				boolean snap = o.optBoolean("gridSnap", true);
				boolean isPedal = o.optBoolean("pedal", false);
				EditorItem ei = new EditorItem(
					o.optString("type", "button"),
					o.optString("orientation", "both"),
					o.optString("text", ""),
					(float) o.optDouble("x", 0) / (snap ? gx : 1f),
					(float) o.optDouble("y", 0) / (snap ? gy : 1f),
					Math.max(0.05f, (float) o.optDouble("width", 1) / (snap ? gx : 1f)),
					Math.max(0.02f, (float) o.optDouble("height", 1) / (snap ? gy : 1f)),
					isPedal,
					o.optBoolean("reset", false)
				);
				ei.autoReset = o.optBoolean("autoReset", true);
				ei.topHoldPct = (float) Math.max(0.0, Math.min(45.0, o.optDouble("topHoldPct", 16.0)));
				ei.autoResetPos = (float) o.optDouble("autoResetPos", isPedal ? -1.0 : 0.0);
				ei.rotation = o.optInt("rotation", isPedal ? 270 : 0);
				ei.axis = o.optString("axis", "");
				ei.axisX = o.optString("axisX", "");
				ei.axisY = o.optString("axisY", "");
				ei.confirm = o.optBoolean("confirm", false);
				ei.longPress = o.optBoolean("longPress", false);
				ei.repeat = o.optBoolean("repeat", false);
				ei.alwaysShow = o.optBoolean("alwaysShow", false);
				ei.xbox = o.optString("xbox", "");
                ei.springSlider=o.optBoolean("springSlider",false);
                ei.dialSteps=o.optInt("dialSteps","ERS".equalsIgnoreCase(ei.text)&&ei.xbox.startsWith("KEY_")?12:0);
                ei.dialKeys=o.optString("dialKeys","V/C");
				if (ei.type.equals("toggle") && ei.xbox.length() == 0 && ei.text.equalsIgnoreCase("STEER")) {
					ei.xbox = "STEER";
				}
				items.add(ei);
			}
			closeSettingsPanel();
			canvasView.invalidate();
		} catch (IOException e) {
			Toast.makeText(this, "Could not read file.", Toast.LENGTH_SHORT).show();
		} catch (JSONException e) {
			Toast.makeText(this, "Invalid JSON layout.", Toast.LENGTH_SHORT).show();
		}
	}

	private class EditorCanvas extends View {
        private final uk.digitalsquid.droidpad.buttons.ErsDial ersPreview = new uk.digitalsquid.droidpad.buttons.ErsDial();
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

		EditorCanvas(Context ctx) {
			super(ctx);
			pCard.setColor(AppTheme.card(isWhite));
			pCard.setStyle(Style.FILL);
			pBorder.setColor(AppTheme.border(isWhite));
			pBorder.setStyle(Style.STROKE);
			pBorder.setStrokeWidth(2.4f);
			pDash.setColor(AppTheme.dash(isWhite));
			pDash.setStyle(Style.STROKE);
			pDash.setStrokeWidth(2f);
			pDash.setPathEffect(new DashPathEffect(new float[] { 8f, 6f }, 0));
			pTrack.setColor(AppTheme.track(isWhite));
			pTrack.setStyle(Style.FILL);
			pGlow.setColor(AppTheme.accent(isWhite));
			pGlow.setStyle(Style.FILL);
			pText.setColor(AppTheme.text(isWhite));
			pText.setTextAlign(Align.CENTER);
			pGear.setColor(isWhite ? 0xff08284a : 0xffffd451);
			pGear.setStyle(Style.FILL);
			pGearHole.setColor(isWhite ? 0xffffffff : 0xff111827);
			pGearHole.setStyle(Style.FILL);
		}

		@Override
		protected void onDraw(Canvas c) {
			float w = getWidth();
			float h = getHeight();
			if (w != lastW || h != lastH) {
				pBg.setShader(new LinearGradient(0, 0, w, h, AppTheme.bg(isWhite), AppTheme.bg(isWhite), Shader.TileMode.CLAMP));
				lastW = w;
				lastH = h;
			}
			c.drawRect(0, 0, w, h, pBg);

			for (EditorItem it : items) {
				rect.set(it.x * w, it.y * h, (it.x + it.w) * w, (it.y + it.h) * h);
				drawControl(c, it, rect);

				if (!testMode) {
					c.drawRect(rect, pDash);
					float gr = Math.max(8f, Math.min(15f, Math.min(rect.width(), rect.height()) * 0.35f));
					drawGearIcon(c, rect.left + gr + 4f, rect.top + Math.min(26f, rect.height() * 0.5f), gr);
				}
			}
			if (testMode) {
				int oldCol = pText.getColor();
				pText.setTextAlign(Align.LEFT);
				pText.setColor(controlInk());
				pText.setTextSize(13f);
				c.drawText("TEST MODE  (tap MENU to exit)", 14f, h - 12f, pText);
				pText.setTextAlign(Align.CENTER);
				pText.setColor(oldCol);
			}
		}

		private void drawControl(Canvas c, EditorItem it, RectF r) {
			float cx = r.centerX();
			float cy = r.centerY();
			if (it.type.equals("slider") && it.pedal && it.orientation.equals("y")) {
				float rad = Math.min(48f, Math.min(r.width(), r.height()) * 0.35f);
				c.drawRoundRect(r, rad, rad, pCard);
				c.drawRoundRect(r, rad, rad, pBorder);

				float rawTop = r.top + 24f;
				float bot = r.bottom - 24f;
				float fullH = Math.max(10f, bot - rawTop);
				// Match live mode 1-to-1: shortened pedal track with empty top rest space inside the card
				float top = rawTop + fullH * (Math.max(0f, Math.min(45f, it.topHoldPct)) / 100f);
				float tw = Math.max(10f, Math.min(22f, r.width() * 0.14f));
				float val = testMode ? it.testVal : (it.autoReset ? Math.max(0f, Math.min(1f, (it.autoResetPos + 1f) * 0.5f)) : 0f);
				float posY = bot - val * (bot - top);
				c.drawRoundRect(new RectF(cx - tw / 2f, top, cx + tw / 2f, bot), tw / 2f, tw / 2f, pTrack);
				if (val > 0.01f) {
					c.drawRoundRect(new RectF(cx - tw / 2f, posY, cx + tw / 2f, bot), tw / 2f, tw / 2f, pGlow);
				}
				float hw = Math.max(tw * 1.4f, Math.min(r.width() * 0.28f, 36f));
				c.drawRoundRect(new RectF(cx - hw, posY - 4f, cx + hw, posY + 4f), 4f, 4f, pGlow);
				c.drawCircle(cx, top + tw * 0.45f, 3f, pBorder);
				if (it.text.length() > 0) {
					pText.setTextSize(15f);
					String aTag = (it.axis != null && it.axis.length() > 0) ? (" [" + it.axis.toUpperCase(Locale.US) + "]") : "";
					c.drawText(it.text + aTag + (testMode ? (" " + Math.round(val * 100) + "%") : ""), cx, bot + 18f, pText);
				}
			} else if (it.type.equals("slider") && it.orientation.equals("both")) {
				float rad = Math.min(r.width(), r.height()) * 0.46f;
				c.drawCircle(cx, cy, rad, pCard);
				c.drawCircle(cx, cy, rad, pBorder);
				float dx = testMode ? it.testValX * (rad * 0.6f) : 0f;
				float dy = testMode ? it.testVal * (rad * 0.6f) : 0f;
				c.drawCircle(cx + dx, cy + dy, rad * 0.34f, pGlow);
				if (!testMode && ((it.axisX != null && it.axisX.length() > 0) || (it.axisY != null && it.axisY.length() > 0))) {
					int oldCol = pText.getColor();
					pText.setColor(controlInk());
					pText.setTextSize(Math.max(10f, Math.min(14f, r.height() * 0.14f)));
					String axTag = (it.axisX != null && it.axisX.length() > 0) ? it.axisX.toUpperCase(Locale.US) : "DEF";
					String ayTag = (it.axisY != null && it.axisY.length() > 0) ? it.axisY.toUpperCase(Locale.US) : "DEF";
					c.drawText(axTag + "/" + ayTag, cx, r.bottom - 8f, pText);
					pText.setColor(oldCol);
				}
			} else if ("button".equals(it.type) && it.dialSteps>0) {
                ersPreview.setSpring(it.springSlider).preview(it.text,it.dialSteps);
                ersPreview.draw(c,r);
            } else if (it.type.startsWith("hud_")) {
                // Live realistic preview in the editor so user can see exact F1 25 HUD proportions!
				HudWidget.drawHudContent(c, r, it.type, true, 294, 7, 86, 0x1FFF, 74, 3, 0x01 | 0x02 | 0x40, new Paint(pCard), new Paint(pBorder), new Paint(pGlow), new Paint(pText), new RectF());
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
				if (!testMode && it.xbox != null && it.xbox.length() > 0) {
					int oldCol = pText.getColor();
					pText.setColor(controlInk());
					pText.setTextSize(Math.max(11f, Math.min(14f, r.height() * 0.17f)));
					c.drawText(it.xbox.replace("KEY_", ""), cx, r.bottom - 8f, pText);
					pText.setColor(oldCol);
				}
			} else if (it.type.equals("panel")) {
				float rad = Math.min(20f, Math.min(r.width(), r.height()) * 0.22f);
				c.drawRoundRect(r, rad, rad, pCard);
				c.drawRoundRect(r, rad, rad, pBorder);
				int oldAlpha = pBorder.getAlpha();
				float oldSw = pBorder.getStrokeWidth();
				pBorder.setAlpha(65);
				pBorder.setStrokeWidth(1f);
				for (int gi = 1; gi < 10; gi++) {
					float gx = r.left + gi * (r.width() / 10f);
					c.drawLine(gx, r.top + 4f, gx, r.bottom - 4f, pBorder);
				}
				for (int gj = 1; gj < 6; gj++) {
					float gy = r.top + gj * (r.height() / 6f);
					c.drawLine(r.left + 4f, gy, r.right - 4f, gy, pBorder);
				}
				pBorder.setAlpha(oldAlpha);
				pBorder.setStrokeWidth(oldSw);
			} else {
				float rad = Math.min(22f, Math.min(r.width(), r.height()) * 0.26f);
				c.drawRoundRect(r, rad, rad, (testMode && it.testOn) ? pGlow : pCard);
				c.drawRoundRect(r, rad, rad, pBorder);
				pText.setTextSize(Math.max(15f, Math.min(26f, Math.min(r.width(), r.height()) * 0.28f)));
				c.drawText(it.reset ? (it.text + "*") : it.text, cx, cy - (pText.ascent()+pText.descent())/2f, pText);
				if (!testMode && it.xbox != null && it.xbox.length() > 0) {
					int oldCol = pText.getColor();
					pText.setColor(controlInk());
					pText.setTextSize(Math.max(11f, Math.min(15f, r.height() * 0.18f)));
					c.drawText(it.xbox.replace("KEY_", ""), cx, r.bottom - 10f, pText);
					pText.setColor(oldCol);
				}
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
				int skipIdx = (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP) ? ev.getActionIndex() : -1;
				int downIdx = (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN) ? ev.getActionIndex() : -1;

				// Reset all non-toggle controls first so dragging off or lifting a finger NEVER sticks!
				for (EditorItem it : items) {
					if (it.type.equals("slider") && it.autoReset) {
						it.testVal = it.pedal ? Math.max(0f, Math.min(1f, (it.autoResetPos + 1f) * 0.5f)) : it.autoResetPos;
						it.testValX = 0f;
					} else if (it.type.equals("button")) {
						it.testOn = false;
					}
				}

				if (action != MotionEvent.ACTION_CANCEL) {
					int count = ev.getPointerCount();
					for (int p = 0; p < count; p++) {
						if (p == skipIdx) continue;
						float x = ev.getX(p);
						float y = ev.getY(p);
						for (EditorItem it : items) {
							if (it.type.startsWith("hud_")) continue;
							rect.set(it.x * w, it.y * h, (it.x + it.w) * w, (it.y + it.h) * h);
							if (rect.contains(x, y)) {
								if (it.type.equals("slider") && it.pedal && it.orientation.equals("y")) {
									float raw = ((rect.bottom - 24f) - y) / Math.max(1f, rect.height() - 48f);
									it.testVal = uk.digitalsquid.droidpad.buttons.Slider.mapPedalRawToValue(raw, it.topHoldPct / 100f);
								} else if (it.type.equals("slider") && it.pedal && it.orientation.equals("x")) {
									float raw = (x - (rect.left + 24f)) / Math.max(1f, rect.width() - 48f);
									it.testVal = uk.digitalsquid.droidpad.buttons.Slider.mapPedalRawToValue(raw, it.topHoldPct / 100f);
								} else if (it.type.equals("slider") && it.orientation.equals("both")) {
									it.testValX = Math.max(-1f, Math.min(1f, (x - rect.centerX()) / Math.max(1f, rect.width() * 0.4f)));
									it.testVal = Math.max(-1f, Math.min(1f, (y - rect.centerY()) / Math.max(1f, rect.height() * 0.4f)));
								} else if (it.type.equals("slider") && it.orientation.equals("x")) {
									it.testValX = Math.max(-1f, Math.min(1f, (x - rect.centerX()) / Math.max(1f, rect.width() * 0.4f)));
								} else if (it.type.equals("slider") && it.orientation.equals("y")) {
									it.testVal = Math.max(-1f, Math.min(1f, (y - rect.centerY()) / Math.max(1f, rect.height() * 0.4f)));
								} else if (it.type.equals("toggle") && p == downIdx) {
									it.testOn = !it.testOn;
								} else if (it.type.equals("button")) {
									it.testOn = true;
								}
							}
						}
					}
				}
				invalidate();
				return true;
			}

			if (action == MotionEvent.ACTION_DOWN) {
				dragItem = null;
				for (int i = items.size() - 1; i >= 0; i--) {
					EditorItem it = items.get(i);
					rect.set(it.x * w, it.y * h, (it.x + it.w) * w, (it.y + it.h) * h);
					float gr = Math.max(8f, Math.min(15f, Math.min(rect.width(), rect.height()) * 0.35f));
					float gx = rect.left + gr + 4f;
					float gy = rect.top + Math.min(26f, rect.height() * 0.5f);
					if (Math.hypot(px - gx, py - gy) <= 32f) {
						showItemSettings(it);
						return true;
					}
					float pad = it.type.startsWith("hud_") ? 14f : 0f;
					if (px >= rect.left - pad && px <= rect.right + pad && py >= rect.top - pad && py <= rect.bottom + pad) {
						dragItem = it;
						dragOffX = px / w - it.x;
						dragOffY = py / h - it.y;
						return true;
					}
				}
			} else if (action == MotionEvent.ACTION_MOVE && dragItem != null) {
				dragItem.x = Math.max(0f, Math.min(1f - dragItem.w, px / w - dragOffX));
				// Allow sliding bottom of tall controls/pedals below the screen edge (keep top grip reachable!)
				dragItem.y = Math.max(0f, Math.min(0.88f, py / h - dragOffY));
				invalidate();
			} else if (action == MotionEvent.ACTION_UP) {
				dragItem = null;
			}
			return true;
		}
	}
}

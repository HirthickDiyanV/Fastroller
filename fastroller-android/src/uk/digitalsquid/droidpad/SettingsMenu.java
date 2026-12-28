/*  This file is part of Fastroller. */

package uk.digitalsquid.droidpad;

import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.DialogInterface;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.preference.Preference;
import android.preference.Preference.OnPreferenceClickListener;
import android.preference.PreferenceActivity;
import android.provider.Settings;
import android.util.Log;
import android.view.Menu;
import android.view.MenuInflater;
import android.view.MenuItem;
import android.widget.Toast;

@SuppressWarnings("deprecation")
public class SettingsMenu extends PreferenceActivity {

    @Override
    public void onCreate(Bundle savedInstanceState) {
        boolean white = AppTheme.isWhite(this);
        if (Build.VERSION.SDK_INT >= 11) {
            setTheme(white ? android.R.style.Theme_Holo_Light : android.R.style.Theme_Holo);
        }
        super.onCreate(savedInstanceState);
        addPreferencesFromResource(R.xml.settingsmenu);
        int bgColor = AppTheme.bg(white);
        getWindow().getDecorView().setBackgroundColor(bgColor);
        if (getListView() != null) {
            getListView().setBackgroundColor(bgColor);
            getListView().setCacheColorHint(bgColor);
        }

        final Preference themePref = findPreference("pref_theme_toggle");
        if (themePref != null) {
            themePref.setSummary(
                    white ? "Current: White (Light) — tap to switch" : "Current: Black (Dark) — tap to switch");
            themePref.setOnPreferenceClickListener(new OnPreferenceClickListener() {
                @Override
                public boolean onPreferenceClick(Preference p) {
                    boolean curWhite = AppTheme.isWhite(SettingsMenu.this);
                    String[] opts = { "Black (Pure Dark)", "White (Light)" };
                    new AlertDialog.Builder(SettingsMenu.this)
                            .setTitle("Choose Theme")
                            .setSingleChoiceItems(opts, curWhite ? 1 : 0, new DialogInterface.OnClickListener() {
                                @Override
                                public void onClick(DialogInterface dialog, int which) {
                                    AppTheme.setTheme(SettingsMenu.this,
                                            which == 1 ? AppTheme.THEME_WHITE : AppTheme.THEME_BLACK);
                                    dialog.dismiss();
                                    if (Build.VERSION.SDK_INT >= 11) {
                                        recreate();
                                    } else {
                                        Intent i = getIntent();
                                        finish();
                                        startActivity(i);
                                    }
                                }
                            })
                            .setNegativeButton("Cancel", null)
                            .show();
                    return true;
                }
            });
        }

        bindClick("guide_open_editor", new OnPreferenceClickListener() {
            @Override
            public boolean onPreferenceClick(Preference p) {
                startActivity(new Intent(SettingsMenu.this, LayoutEditorActivity.class));
                return true;
            }
        });

        bindClick("guide_custom_layout", new OnPreferenceClickListener() {
            @Override
            public boolean onPreferenceClick(Preference p) {
                showInfoDialog(
                        "Custom Layout Guide",
                        "1. OPEN / EDIT A LAYOUT\n"
                                + "   • Tap '+ Custom Layout Maker' on the main screen to create a new layout.\n"
                                + "   • Long-press any saved layout in the list to Edit or Delete it.\n"
                                + "   • Long-press a built-in layout to Edit a copy.\n\n"
                                + "2. MOVE & CUSTOMIZE CONTROLS\n"
                                + "   • Drag any button, pedal, joystick, toggle, or HUD widget freely.\n"
                                + "   • Tap its white gear icon to edit label, size, position (0-1), or Remove.\n\n"
                                + "3. BUTTON & AXIS MAPPING\n"
                                + "   • Buttons/Toggles: pick the exact Xbox 360 button (A, B, X, Y, LB, RB, BACK, START, L3, R3, GUIDE, D-Pad, NONE, or STEER).\n"
                                + "   • Pedals (0% -> 100%): enable Pedal mode and choose LT (Brake) or RT (Gas). Always springs back to 0 on release.\n"
                                + "   • Joysticks: set Axis X and Axis Y separately (LX, LY, RX, RY, LT, RT, or None).\n"
                                + "   • STEER toggle: starts ON. Flipping OFF pauses steering without pressing any Xbox button.\n\n"
                                + "4. PHYSICAL VOLUME BUTTONS (PADDLES)\n"
                                + "   • Open MENU -> Vol Keys to map Volume UP / DOWN (e.g. RB upshift, LB downshift).\n\n"
                                + "5. F1 25 TELEMETRY HUD\n"
                                + "   • Open MENU to add RPM Shift Lights, HUD Pod, Gear, Speed, or ERS Bar.\n"
                                + "   • HUD widgets are local-only and let touches pass through during gameplay.\n\n"
                                + "6. TEST LIVE ON PC\n"
                                + "   • Open MENU -> Test LIVE on PC to test unsaved edits straight on your PC controller. Press Back to return to the editor.");
                return true;
            }
        });

        bindClick("guide_telemetry", new OnPreferenceClickListener() {
            @Override
            public boolean onPreferenceClick(Preference p) {
                showInfoDialog(
                        "PC & F1 25 Telemetry Setup",
                        "USB CONNECTION (LOWEST LAG)\n"
                                + "   • Enable USB Debugging on your phone.\n"
                                + "   • Plug phone into PC and tap 'Allow' on the prompt.\n"
                                + "   • Open a Joystick layout on your phone, then click Connect on Fastroller PC.\n\n"
                                + "F1 25 IN-GAME TELEMETRY\n"
                                + "   Go to: Settings -> Telemetry Settings\n"
                                + "   • UDP Telemetry: On\n"
                                + "   • UDP Broadcast Mode: Off\n"
                                + "   • UDP IP Address: 127.0.0.1\n"
                                + "   • UDP Port: 20777\n"
                                + "   • UDP Send Rate: 30 Hz (or 60 Hz)\n"
                                + "   • UDP Format: 2025\n\n"
                                + "CURB / SHIFT HAPTICS\n"
                                + "   • Upshift click: RPM >= 92% or higher suggested gear.\n"
                                + "   • Curb bump: any tyre on a rumble strip.\n"
                                + "   • Off-track buzz: gravel, mud, sand, or grass.");
                return true;
            }
        });

        bindClick("guide_dev_options", new OnPreferenceClickListener() {
            @Override
            public boolean onPreferenceClick(Preference p) {
                openDevSettings();
                return true;
            }
        });

        bindClick("guide_about", new OnPreferenceClickListener() {
            @Override
            public boolean onPreferenceClick(Preference p) {
                showInfoDialog(
                        "About Fastroller",
                        "Fastroller v3.0.1\n"
                                + "Made With Love, Hirthick Diyan V\n"
                                + "Contact: hirthickdiyan.v@gmail.com\n\n"
                                + "Low-latency Android steering wheel, Xbox 360 controller, spring-return pedals, F1 25 UDP telemetry HUD, and custom layout maker.\n\n"
                                + "PRIVACY\n"
                                + "   Runs 100% locally over USB or Wi-Fi. No accounts, no tracking, no internet required.\n\n"
                                + "CREDITS\n"
                                + "   • Original DroidPad: William Shackleton (digitalsquid.co.uk)\n"
                                + "   • App Icon: Sascha Lücking (from the Noun Project)\n"
                                + "   • Virtual Xbox 360 Driver: ViGEmBus (Nefarius)\n\n"
                                + "LICENSE\n"
                                + "   GNU General Public License v3 (GPL v3)");
                return true;
            }
        });
    }

    private void bindClick(String key, OnPreferenceClickListener listener) {
        Preference p = findPreference(key);
        if (p != null)
            p.setOnPreferenceClickListener(listener);
    }

    private void showInfoDialog(String title, String message) {
        new AlertDialog.Builder(this)
                .setTitle(title)
                .setMessage(message)
                .setPositiveButton("Got it", null)
                .show();
    }

    private void openDevSettings() {
        try {
            Intent i = new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS);
            startActivity(i);
            Toast.makeText(this, R.string.enableUsbDebugRequest, Toast.LENGTH_LONG).show();
        } catch (ActivityNotFoundException e) {
            Log.w("Couldn't open dev settings activity", e);
            Toast.makeText(this, "Couldn't open development settings", Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public boolean onCreateOptionsMenu(Menu menu) {
        return false;
    }

    @Override
    public boolean onOptionsItemSelected(MenuItem item) {
        if (!item.hasSubMenu() && item.getItemId() == R.id.enableDevMode) {
            openDevSettings();
        }
        return true;
    }
}

package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.os.Bundle;
import android.text.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import android.content.*;
import android.os.IBinder;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.buttons.Layout;
import org.json.JSONObject;

public final class KeyboardActivity extends Activity {
    private EditText input;
    private android.widget.Button pair;
    private TextView status;
    private LinearLayout pane, controls;
    private boolean light, ready, changing;
    private CheckBox live;
    private BGService service;
    private ModeSpec mode;
    private ModeSpec.KeyboardPeer target;
    private boolean bound;
    private final ServiceConnection connection=new ServiceConnection(){
        @Override public void onServiceConnected(ComponentName name,IBinder binder){
            if(!bound)return;
            service=((BGService.LocalBinder)binder).getService();
            ModeSpec request=new ModeSpec();
            request.setMode(ModeSpec.LAYOUTS_KEYBOARD);
            request.setLayout(new Layout("Keyboard","Phone keyboard",1,1));
            mode=service.onModeChosen(request);
        }
        @Override public void onServiceDisconnected(ComponentName name){
            service=null;
            mode=null;
        }
    };
    private int pad;

    private TextView label(LinearLayout parent,String title,int size){
        TextView v=new TextView(this);
        v.setTextColor(AppTheme.text(light));
        v.setTextSize(size);
        v.setText(title);
        v.setPadding(0,pad/2,0,pad/2);
        parent.addView(v);
        return v;
    }

    private EditText field(LinearLayout parent,String hint,int type){
        EditText v=new EditText(this){
            @Override public InputConnection onCreateInputConnection(EditorInfo info){
                InputConnection original=super.onCreateInputConnection(info);
                if(this!=input || original==null)return original;
                return new InputConnectionWrapper(original,false){
                    @Override public boolean deleteSurroundingText(int before,int after){
                        if(ready && live.isChecked() && input.length()==0 && before==1 && after==0){
                            key("Backspace");
                            return true;
                        }
                        return super.deleteSurroundingText(before,after);
                    }
                    @Override public boolean finishComposingText(){
                        boolean result=super.finishComposingText();
                        if(ready && live.isChecked())flush();
                        return result;
                    }
                };
            }
        };
        v.setSingleLine();
        v.setInputType(type);
        v.setHint(hint);
        v.setTextColor(AppTheme.text(light));
        v.setHintTextColor(light?0xff434b59:0xffc6d1df);
        v.setBackgroundColor(light?0xffe6ecf4:0xff262f40);
        v.setPadding(pad,pad,pad,pad);
        v.setSaveEnabled(false);
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);
        lp.bottomMargin=pad/2;
        parent.addView(v,lp);
        return v;
    }

    private android.widget.Button button(LinearLayout row,String title,View.OnClickListener listener){
        android.widget.Button b=new android.widget.Button(this);
        b.setAllCaps(false);
        b.setText(title);
        b.setTextSize(14);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setPadding(0,pad,0,pad);
        b.setBackgroundColor(0xff29384f);
        b.setTextColor(0xffffffff);
        b.setOnClickListener(listener);
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(
            row.getOrientation()==LinearLayout.VERTICAL?-1:0,-2, row.getOrientation()==LinearLayout.VERTICAL?0:1);
        lp.setMargins(3,3,3,3);
        row.addView(b,lp);
        return b;
    }

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        light=AppTheme.isWhite(this);
        pad=Math.round(12*getResources().getDisplayMetrics().density);
        ScrollView scroll=new ScrollView(this);
        scroll.setBackgroundColor(AppTheme.bg(light));
        pane=new LinearLayout(this);
        pane.setOrientation(LinearLayout.VERTICAL);
        pane.setPadding(pad,pad,pad,pad);
        pane.setFocusableInTouchMode(true);
        scroll.addView(pane);
        setContentView(scroll);
        EdgeToEdgeHelper.apply(this,AppTheme.bg(light),light);
        status=label(pane,"Waiting for controller connection…",16);
        pair=button(pane,"Start typing",v->{
            ModeSpec.KeyboardPeer peer=mode==null?null:mode.keyboard;
            if(ready)stopTyping();
            else if(peer!=null && peer==target && peer.enabled){
                ready=true;
                controls.setVisibility(View.VISIBLE);
                pair.setText("Pause typing");
            }
        });
        pair.setVisibility(View.GONE);
        pair.setBackgroundColor(0xff77e4c4);
        pair.setTextColor(0xff10212c);
        controls=new LinearLayout(this);
        controls.setOrientation(LinearLayout.VERTICAL);
        pane.addView(controls);
        input=field(controls,"Tap to type",InputType.TYPE_CLASS_TEXT |
            InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(1024)});
        input.setImeOptions(EditorInfo.IME_ACTION_SEND | 0x1000000);
        live=new CheckBox(this);
        live.setText("Send as I type");
        live.setTextColor(AppTheme.text(light));
        live.setChecked(true);
        controls.addView(live);
        android.widget.Button submit=button(controls,"Send text",v->flush());
        submit.setVisibility(View.GONE);
        live.setOnCheckedChangeListener((v,on)->{
            submit.setVisibility(on?View.GONE:View.VISIBLE);
            if(on)flush();
        });
        input.setOnEditorActionListener((v,action,event)->{
            if(event!=null && event.getAction()!=KeyEvent.ACTION_DOWN)return true;
            flush();
            if(live.isChecked())key("Enter");
            return true;
        });
        input.setOnKeyListener((v,code,event)->{
            if(code!=KeyEvent.KEYCODE_DEL || !live.isChecked() || input.length()!=0)return false;
            if(event.getAction()==KeyEvent.ACTION_DOWN)key("Backspace");
            return true;
        });
        input.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){}
            public void afterTextChanged(Editable s){
                if(!changing && ready && live.isChecked() && s.length()>0 &&
                   BaseInputConnection.getComposingSpanStart(s)<0)flush();
            }
        });
        for(String group:new String[]{"Esc Tab Backspace Enter","Left Up Down Right","Home End Space Delete",
                                     "F1 F2 F3 F4 F5 F6","F7 F8 F9 F10 F11 F12"}){
            LinearLayout row=new LinearLayout(this);
            controls.addView(row);
            for(String name:group.split(" "))button(row,name,v->{flush();key(name);});
        }
        controls.setVisibility(View.GONE);
        label(pane,"On Windows, open Keyboard and enable typing for your controller player. Use USB or trusted Wi-Fi. Avoid passwords. Leaving this tab disconnects.",14);
        pane.requestFocus();
    }

    private void key(String name){send("{\"key\":"+JSONObject.quote(name)+"}");}
    private void flush(){
        String text=input.getText().toString().replaceAll("[\\x00-\\x1f]"," ");
        if(changing || !ready || text.length()==0)return;
        changing=true;
        input.setText("");
        changing=false;
        send("{\"text\":"+JSONObject.quote(text)+"}");
    }
    private void send(String msg){
        if(!ready)return;
        if(mode==null || target==null || mode.keyboard!=target || !target.enabled ||
                !target.messages.offer(msg))stopTyping();
    }
    private void stopTyping(){
        ready=false;
        if(target!=null)target.messages.clear();
        input.setText("");
        pane.requestFocus();
        controls.setVisibility(View.GONE);
        ((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(pane.getWindowToken(),0);
    }
    private final Runnable refresh=new Runnable(){
        @Override public void run(){
            if(!bound)return;
            ModeSpec.KeyboardPeer peer=mode==null?null:mode.keyboard;
            boolean enabled=peer!=null && peer.enabled;
            if(ready && (!enabled || peer!=target))stopTyping();
            target=peer;
            String address=peer==null?"":peer.address;
            String destination="127.0.0.1".equals(address)?"USB / ADB":address;
            String title=peer==null?"Waiting for controller connection…":
                enabled?"Connected  •  "+destination:"Connected  •  Enable typing on Windows";
            if(!title.contentEquals(status.getText()))status.setText(title);
            pair.setVisibility(enabled?View.VISIBLE:View.GONE);
            if(!ready && enabled)pair.setText("Type on "+destination);
            pane.postDelayed(this,200);
        }
    };
    @Override protected void onResume(){
        super.onResume();
        ((App)getApplication()).setServiceRequired(true);
        Intent intent=new Intent(getApplicationContext(),BGService.class);
        getApplicationContext().startService(intent);
        bound=getApplicationContext().bindService(intent,connection,BIND_AUTO_CREATE);
        if(!bound)getApplicationContext().stopService(intent);
        if(bound)pane.post(refresh);
        else status.setText("Could not start controller service");
    }
    @Override protected void onPause(){
        pane.removeCallbacks(refresh);
        stopTyping();
        target=null;
        mode=null;
        pair.setVisibility(View.GONE);
        ((App)getApplication()).setServiceRequired(false);
        if(service!=null)service.disconnectAndStop();
        if(bound){
            getApplicationContext().unbindService(connection);
            if(service==null)getApplicationContext().stopService(new Intent(this,BGService.class));
        }
        bound=false;
        service=null;
        super.onPause();
    }
}

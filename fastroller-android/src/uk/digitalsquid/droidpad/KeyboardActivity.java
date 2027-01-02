package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.os.Bundle;
import android.text.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.util.concurrent.*;
import org.json.JSONObject;

public final class KeyboardActivity extends Activity {
    private EditText host, pin, input;
    private android.widget.Button pair;
    private TextView status;
    private LinearLayout pane, controls;
    private boolean light, ready, changing;
    private CheckBox live;
    private Socket session;
    private ArrayBlockingQueue<String> outgoing;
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
        status=label(pane,"On Windows, open Keyboard and tap Start pairing.",16);
        host=field(pane,"PC address",InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        host.setText(getPreferences(0).getString("address",""));
        pin=field(pane,"8-digit PIN",InputType.TYPE_CLASS_NUMBER);
        pin.setFilters(new InputFilter[]{new InputFilter.LengthFilter(8)});
        pair=button(pane,"Connect",v->{if(session==null)connect();else close("Disconnected");});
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
        label(pane,"Trusted Wi-Fi only. Typing is unencrypted. Avoid passwords. Leaving this tab disconnects.",14);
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
        if(ready && !outgoing.offer(msg))close("Connection too slow. Pair again.");
    }

    private void connect(){
        String ip=host.getText().toString().trim(), code=pin.getText().toString();
        if(!ip.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}") || !code.matches("[0-9]{8}")){
            status.setText("Enter the PC IPv4 address and 8-digit PIN.");
            return;
        }
        Socket socket=session=new Socket();
        ArrayBlockingQueue<String> queue=outgoing=new ArrayBlockingQueue<>(128);
        status.setText("Connecting… Approve on Windows.");
        pair.setText("Cancel");
        pin.setText("");
        pane.requestFocus();
        hideIme();
        new Thread(()->{
            try{
                socket.connect(new InetSocketAddress(ip,3153),5000);
                socket.setTcpNoDelay(true);
                socket.setSoTimeout(60000);
                OutputStream out=socket.getOutputStream();
                InputStream in=socket.getInputStream();
                out.write((code+"\n").getBytes("UTF-8"));
                if(in.read()!='O'||in.read()!='K'||in.read()!='\n')return;
                runOnUiThread(()->{
                    if(session!=socket)return;
                    ready=true;
                    getPreferences(0).edit().putString("address",ip).apply();
                    status.setText("Connected to "+ip);
                    host.setVisibility(View.GONE);
                    pin.setVisibility(View.GONE);
                    controls.setVisibility(View.VISIBLE);
                    pair.setText("Disconnect");
                });
                socket.setSoTimeout(1);
                while(!socket.isClosed()){
                    String data=queue.poll(1,TimeUnit.SECONDS);
                    if(data==null){
                        try{if(in.read()==-1)break;}catch(SocketTimeoutException ignored){}
                        data="{\"ping\":1}";
                    }
                    out.write((data+"\n").getBytes("UTF-8"));
                }
            }catch(Exception ignored){
            }finally{
                try{socket.close();}catch(IOException ignored){}
                runOnUiThread(()->{
                    if(session==socket)close(ready?"Disconnected":"Check PC address, PIN and approval. Start pairing again.");
                });
            }
        },"Phone keyboard").start();
    }

    private void hideIme(){
        ((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(pane.getWindowToken(),0);
    }
    private void close(String message){
        ready=false;
        if(session!=null)try{session.close();}catch(IOException ignored){}
        session=null;
        outgoing=null;
        status.setText(message);
        pair.setText("Connect");
        input.setText("");
        controls.setVisibility(View.GONE);
        host.setVisibility(View.VISIBLE);
        pin.setVisibility(View.VISIBLE);
        pane.requestFocus();
        hideIme();
    }
    @Override protected void onPause(){
        if(session!=null)close("Disconnected");
        super.onPause();
    }
}

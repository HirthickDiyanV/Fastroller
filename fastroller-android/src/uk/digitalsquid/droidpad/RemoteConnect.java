package uk.digitalsquid.droidpad;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.util.Base64;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.*;
import javax.crypto.spec.SecretKeySpec;
import org.json.JSONObject;

/** One trusted PC. The bridge can reach only the three Fastroller loopback services. */
final class RemoteConnect {
    private final Activity a;
    private final TextView state;
    private final Button connect;
    private WebView web;
    private String key="",host="";
    private boolean approved;
    private volatile int generation;
    private final Map<Integer,Pipe> pipes = new ConcurrentHashMap<>();
    private final File saved;
    private static final int[] PORTS={3141,3145,3147};
    private final boolean[] allowed={true,false,false};
    private final Handler ui=new Handler(Looper.getMainLooper());

    RemoteConnect(Activity activity, LinearLayout card, int color, int muted, int accent) {
        a=activity;
        saved=new File(Build.VERSION.SDK_INT>=21?a.getNoBackupFilesDir():a.getFilesDir(),"remote-pc");
        try(DataInputStream in=new DataInputStream(new FileInputStream(saved))){
            key=in.readUTF();host=in.readUTF();
        }catch(IOException ignored){}
        state=new TextView(a);state.setTextColor(muted);state.setTextSize(13);
        card.addView(state);
        LinearLayout row=new LinearLayout(a);
        card.addView(row);
        connect=button(row,"Connect",accent);
        connect.setOnClickListener(v->{if(web!=null)stop();else setup(null,null);});
        button(row,"Pair PC",color).setOnClickListener(v->setup("",""));
        button(row,"Forget",color).setOnClickListener(v->{
            stop();saved.delete();key=host="";idle();
        });
        idle();
    }

    private Button button(LinearLayout row,String text,int fg){
        Button b=new Button(a);b.setText(text);b.setTextSize(13);b.setAllCaps(false);
        b.setBackgroundColor(Color.TRANSPARENT);b.setTextColor(fg);
        row.addView(b,new LinearLayout.LayoutParams(0,-2,1));
        return b;
    }
    View powerIcon(int color){
        View icon=new View(a){
            protected void onDraw(Canvas c){
                float d=getWidth()/48f;
                Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);p.setColor(color);
                p.setStrokeWidth(2.5f*d);p.setStrokeCap(Paint.Cap.ROUND);p.setStyle(Paint.Style.STROKE);
                c.scale(d,d);p.setStrokeWidth(2.5f);
                c.drawArc(new RectF(14,14,34,34),-53,286,false,p);
                c.drawLine(24,11,24,23,p);
            }
        };
        icon.setContentDescription("PC power controls");
        icon.setOnClickListener(v->menu());
        return icon;
    }
    private void idle(){
        state.setText(key.isEmpty()?"Pair with a PC to use remote or local power controls.":"Saved PC · "+host+" · Disconnected");
        connect.setText("Connect");
    }
    void scan(Uri uri){
        if(uri==null || !"fastroller".equals(uri.getScheme()) || !"remote".equals(uri.getHost()))return;
        String k=uri.getFragment(),ip=uri.getQueryParameter("host");
        if(k!=null && k.matches("[0-9a-f]{32}") && valid(ip))setup(k,ip);
    }
    private boolean valid(String ip){
        return ip!=null && ip.matches("(127\\.0\\.0\\.1|10\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}|192\\.168\\.\\d{1,3}\\.\\d{1,3}|172\\.(1[6-9]|2\\d|3[01])\\.\\d{1,3}\\.\\d{1,3})");
    }
    private void setup(String code,String address){
        LinearLayout form=new LinearLayout(a);form.setOrientation(LinearLayout.VERTICAL);
        int pad=(int)(20*a.getResources().getDisplayMetrics().density);
        form.setPadding(pad,0,pad,0);
        EditText token=new EditText(a),ip=new EditText(a);
        token.setSingleLine();token.setHint("PC pairing key");token.setText(code==null?key:code);
        token.setInputType(129);ip.setSingleLine();ip.setHint("PC Wi-Fi IP or 127.0.0.1 for USB");
        ip.setText(address==null?host:address);
        form.addView(token);form.addView(ip);
        CheckBox[] checks=new CheckBox[3];
        for(int i=0;i<3;i++){
            CheckBox cb=checks[i]=new CheckBox(a);
            cb.setText(new String[]{"Controller / mouse / slides","Microphone","Camera & Photo"}[i]);
            cb.setChecked(allowed[i]);form.addView(cb);
        }
        AlertDialog dialog=new AlertDialog.Builder(a).setTitle("Remote Connect · Beta")
            .setMessage("Enable Remote Connect on your PC. Direct WebRTC uses IoT Bhai public MQTT and Google STUN. They see IP addresses and timing. No built-in relay. Local power works offline.")
            .setView(form).setPositiveButton("Connect",null).setNegativeButton("Cancel",null)
            .setNeutralButton("Local only",null).show();
        for(int which:new int[]{-1,-3})dialog.getButton(which).setOnClickListener(v->{
            String k=token.getText().toString().trim().toLowerCase(Locale.US),h=ip.getText().toString().trim();
            if(!k.matches("[0-9a-f]{32}")){token.setError("Enter the 32 characters shown on your PC");return;}
            if(h.isEmpty())h="127.0.0.1";
            if(!valid(h)){ip.setError("Enter a private IPv4 address");return;}
            stop();key=k;host=h;
            for(int i=0;i<3;i++)allowed[i]=checks[i].isChecked();
            dialog.dismiss();
            if(which==-1)start();else power("pair");
        });
    }
    private void save(){
        try(DataOutputStream out=new DataOutputStream(new FileOutputStream(saved))){
            out.writeUTF(key);out.writeUTF(host);
        }catch(IOException e){toast("Could not save PC");}
    }
    private void toast(String text){Toast.makeText(a,text,Toast.LENGTH_LONG).show();}
    private void menu(){
        String[] names={"Lock","Sleep","Hibernate","Restart","Shut down","Shutdown timer","Cancel pending action","Wake PC"};
        new AlertDialog.Builder(a).setTitle("PC power").setItems(names,(dialog,i)->{
            if(i==7){wake();return;}
            if(key.isEmpty()){setup("","");return;}
            if(i==5){
                new AlertDialog.Builder(a).setTitle("Shut down after").setItems(new String[]{"15 minutes","30 minutes","1 hour"},
                    (x,n)->confirm("Schedule shutdown",new String[]{"timer15","timer30","timer60"}[n])).show();
            }else if(i==6)power("cancel");
            else confirm(names[i],new String[]{"lock","sleep","hibernate","restart","shutdown"}[i]);
        }).setNegativeButton("Close",null).show();
    }
    private void confirm(String title,String action){
        new AlertDialog.Builder(a).setTitle(title+"?").setMessage("Applies to "+(approved?"the remote PC":host)+
            (action.startsWith("timer")?".":". Starts in 10 seconds.")+" Save your work. Use the power menu to cancel.")
            .setNegativeButton("Back",null).setPositiveButton("Confirm",(d,i)->power(action)).show();
    }
    private void wake(){
        EditText mac=new EditText(a);mac.setHint("Ethernet MAC address");
        mac.setText(a.getPreferences(0).getString("wol",""));
        new AlertDialog.Builder(a).setTitle("Wake PC").setMessage("Local Wi-Fi only. Enable Wake-on-LAN on the PC first.")
            .setView(mac).setNegativeButton("Back",null).setPositiveButton("Wake",(d,i)->{
                String value=mac.getText().toString().replaceAll("[:-]","");
                if(!value.matches("[a-fA-F0-9]{12}")){toast("Invalid MAC address");return;}
                a.getPreferences(0).edit().putString("wol",value).apply();
                new Thread(()->{
                    try(DatagramSocket s=new DatagramSocket()){
                        byte[] pkt=new byte[102];Arrays.fill(pkt,0,6,(byte)255);
                        for(int j=6;j<102;j++){int n=2*(j%6);pkt[j]=(byte)Integer.parseInt(value.substring(n,n+2),16);}
                        s.setBroadcast(true);
                        s.send(new DatagramPacket(pkt,pkt.length,InetAddress.getByName("255.255.255.255"),9));
                        ui.post(()->toast("Wake packet sent"));
                    }catch(Exception e){ui.post(()->toast("Wake failed"));}
                }).start();
            }).show();
    }
    private static String sign(String secret,String text)throws Exception{
        Mac mac=Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes("UTF-8"),"HmacSHA256"));
        StringBuilder b=new StringBuilder();
        for(byte c:mac.doFinal(text.getBytes("UTF-8")))b.append(String.format(Locale.US,"%02x",c&255));
        return b.toString();
    }
    private void power(String action){
        if(approved){state.setText("Waiting for PC confirmation…");js("send('power:"+action+"')");return;}
        if(web!=null){toast("Wait for Remote Connect or disconnect to use local power");return;}
        final String secret=key,address=host,nonce=UUID.randomUUID().toString().replace("-","");
        final int session=generation;
        state.setText("Local approval · "+nonce.substring(26));
        new Thread(()->{
            try(Socket s=new Socket()){
                s.connect(new InetSocketAddress(address,3146),3000);s.setSoTimeout(32000);
                String text=System.currentTimeMillis()/1000+":"+nonce+":"+action;
                String body=text+":"+sign(secret,"power-v1:"+text);
                s.getOutputStream().write(("POST /power HTTP/1.0\r\nHost: "+address+"\r\nContent-Length: "+body.length()+"\r\n\r\n"+body).getBytes("US-ASCII"));
                BufferedReader in=new BufferedReader(new InputStreamReader(s.getInputStream(),"US-ASCII"));
                String line;
                while((line=in.readLine())!=null&&!line.isEmpty()){}
                String[] result=in.readLine().split(":");
                if(result.length!=2||!sign(secret,nonce+":"+result[0]).equals(result[1]))throw new IOException();
                ui.post(()->{if(session==generation){save();state.setText(result[0]);toast(result[0]);}});
            }catch(Exception e){ui.post(()->{if(session==generation){
                state.setText("No confirmation. Check the PC before retrying.");toast("Check PC power permission, address and pairing");
            }});}
        }).start();
    }
    void stop(){
        generation++;approved=false;closeAll();
        if(web!=null){web.removeJavascriptInterface("Phone");web.destroy();web=null;}
        idle();
    }
    private void js(String code){if(web!=null)web.evaluateJavascript(code,null);}
    @android.annotation.SuppressLint({"SetJavaScriptEnabled","JavascriptInterface"})
    private void start(){
        if(Build.VERSION.SDK_INT<26){toast("Remote Connect requires Android 8 or newer");return;}
        try{
            StringBuilder script=new StringBuilder();
            try(BufferedReader r=new BufferedReader(new InputStreamReader(a.getAssets().open("remote.js"),"UTF-8"))){
                String line;while((line=r.readLine())!=null)script.append(line).append('\n');
            }
            web=new WebView(a);web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setAllowFileAccess(false);web.getSettings().setAllowContentAccess(false);
            web.addJavascriptInterface(new Bridge(generation),"Phone");
            web.setWebViewClient(new WebViewClient(){
                public boolean shouldOverrideUrlLoading(WebView w,String url){return true;}
                public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest req){return true;}
            });
            String html="<!doctype html><meta charset=utf-8><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; connect-src wss://mqtt.iotbhai.io\"><script>"+
                script+"\ninit("+JSONObject.quote(key)+").catch(()=>status('Update Android System WebView'));</script>";
            web.loadDataWithBaseURL("https://fastroller.invalid/",html,"text/html","UTF-8",null);
            state.setText("Starting…");connect.setText("Disconnect");
        }catch(Exception e){stop();toast("Update Android System WebView");}
    }
    private void closeAll(){for(Pipe p:pipes.values())p.close();pipes.clear();}
    private final class Bridge {
        final int id;
        Bridge(int n){id=n;}
        @JavascriptInterface public void event(String msg){
            if(msg==null||msg.length()>180)return;
            ui.post(()->{
                if(id!=generation)return;
                if(msg.equals("closed")){approved=false;closeAll();}
                else if(msg.startsWith("status:"))state.setText(msg.substring(7));
                else if(msg.startsWith("paired:"))state.setText("Approve on PC · "+msg.substring(7));
                else if(msg.equals("approved")){approved=true;save();state.setText("Connected · WebRTC");}
                else if(approved&&msg.startsWith("result:")){state.setText(msg.substring(7));toast(msg.substring(7));}
                else if(approved&&msg.matches("(open|close):314[157]")){
                    int port=Integer.parseInt(msg.substring(msg.indexOf(':')+1));
                    Pipe old=pipes.remove(port);if(old!=null)old.close();
                    if(msg.startsWith("open")){
                        for(int i=0;i<3;i++)if(port==PORTS[i]&&allowed[i]){
                            Pipe p=new Pipe(port);pipes.put(port,p);p.start();return;
                        }
                        js("send('close:"+port+"')");
                    }
                }
            });
        }
        @JavascriptInterface public void write(int port,String b64){
            if(id!=generation||b64==null||b64.length()>22000)return;
            Pipe p=pipes.get(port);
            if(p!=null&&!p.out.offer(b64))p.close();
        }
    }
    private final class Pipe extends Thread {
        final int port;
        final Socket sock=new Socket();
        final ArrayBlockingQueue<String> out=new ArrayBlockingQueue<>(64);
        final Semaphore pending=new Semaphore(12);
        Pipe(int n){port=n;}
        void close(){try{sock.close();}catch(IOException ignored){}interrupt();}
        public void run(){
            Thread writer=new Thread(()->{
                try{while(!sock.isClosed())sock.getOutputStream().write(Base64.decode(out.take(),Base64.NO_WRAP));}
                catch(Exception ignored){close();}
            });
            try{
                sock.connect(new InetSocketAddress("127.0.0.1",port),2000);sock.setTcpNoDelay(true);
                writer.start();
                byte[] b=new byte[16384];int n;
                while((n=sock.getInputStream().read(b))>0){
                    pending.acquire();
                    String data=Base64.encodeToString(b,0,n,Base64.NO_WRAP);
                    ui.post(()->{
                        if(pipes.get(port)==this&&web!=null)
                            web.evaluateJavascript("stream("+port+",'"+data+"')",v->pending.release());
                        else pending.release();
                    });
                }
            }catch(Exception ignored){}
            finally{
                writer.interrupt();close();
                ui.post(()->{if(pipes.get(port)==this){pipes.remove(port);js("send('close:"+port+"')");}});
            }
        }
    }
}

package uk.digitalsquid.droidpad;

import android.app.*;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.*;
import java.util.*;
import javax.crypto.*;
import javax.crypto.spec.SecretKeySpec;

/** Power menu and local pairing with one trusted PC. */
final class PcPowerControls {
    private final Activity a;
    private String key="",host="";
    private volatile int generation;
    private final File saved;
    private final Handler ui=new Handler(Looper.getMainLooper());

    PcPowerControls(Activity activity) {
        a=activity;
        saved=new File(Build.VERSION.SDK_INT>=21?a.getNoBackupFilesDir():a.getFilesDir(),"remote-pc");
        try(DataInputStream in=new DataInputStream(new FileInputStream(saved))){
            key=in.readUTF();host=in.readUTF();
        }catch(IOException ignored){}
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
    void scan(Uri uri){
        if(uri==null || !"fastroller".equals(uri.getScheme()) || !"power".equals(uri.getHost()))return;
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
        AlertDialog dialog = new AlertDialog.Builder(a).setTitle("Pair PC for power controls")
            .setMessage("On your PC, open Connection and enable PC power controls. For USB, select USB on the PC and use 127.0.0.1 here.")
            .setView(form).setPositiveButton("Pair", null).setNegativeButton("Cancel", null).show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String pairingKey = token.getText().toString().trim().toLowerCase(Locale.US);
            String pcAddress = ip.getText().toString().trim();
            if (!pairingKey.matches("[0-9a-f]{32}")) {
                token.setError("Enter the 32 characters shown on your PC");
                return;
            }
            if (!valid(pcAddress)) {
                ip.setError("Enter the PC address shown in its power settings");
                return;
            }
            stop();
            key = pairingKey;
            host = pcAddress;
            dialog.dismiss();
            power("pair");
        });
    }
    private void save(){
        try(DataOutputStream out=new DataOutputStream(new FileOutputStream(saved))){
            out.writeUTF(key);out.writeUTF(host);
        }catch(IOException e){toast("Could not save PC");}
    }
    private void toast(String text){Toast.makeText(a,text,Toast.LENGTH_LONG).show();}
    private void menu(){
        String[] names={"Lock","Sleep","Hibernate","Restart","Shut down","Shutdown timer","Cancel pending action","Wake PC","Pair PC"};
        new AlertDialog.Builder(a).setTitle("PC power").setItems(names,(dialog,i)->{
            if(i==7){wake();return;}
            if(i==8){setup(null,null);return;}
            if(key.isEmpty()){setup("","");return;}
            if(i==5){
                new AlertDialog.Builder(a).setTitle("Shut down after").setItems(new String[]{"15 minutes","30 minutes","1 hour"},
                    (x,n)->confirm("Schedule shutdown",new String[]{"timer15","timer30","timer60"}[n])).show();
            }else if(i==6)power("cancel");
            else confirm(names[i],new String[]{"lock","sleep","hibernate","restart","shutdown"}[i]);
        }).setNegativeButton("Close",null).show();
    }
    private void confirm(String title,String action){
        new AlertDialog.Builder(a).setTitle(title+"?").setMessage("Applies to "+host+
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
        final String secret=key,address=host,nonce=UUID.randomUUID().toString().replace("-","");
        final int session=generation;
        AlertDialog approval = action.equals("pair")
            ? new AlertDialog.Builder(a).setTitle("Confirm on your PC")
                .setMessage("Check that the PC shows " + nonce.substring(26) + ".")
                .setPositiveButton("OK", null).show() : null;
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
                ui.post(()->{if(session==generation){if (approval != null) approval.dismiss(); save();toast(result[0]);}});
            }catch(Exception e){ui.post(()->{if(session==generation){
                if (approval != null) approval.dismiss();toast("Check PC power permission, address and pairing");
            }});}
        }).start();
    }
    void stop() { generation++; }
}

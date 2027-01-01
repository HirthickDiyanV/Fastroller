package uk.digitalsquid.droidpad.buttons;

import android.graphics.*;
import android.os.SystemClock;
import org.json.*;
import uk.digitalsquid.droidpad.BGService;

public final class Formula {
    private static volatile JSONObject data;
    private static volatile long received;
    private static final String[] titles={"RACE","TYRES","TEMPERATURES","DAMAGE","STRATEGY","TIMING"};
    private static final int[] lights={0xff60ef85,0xffff495c,0xffa592ff};
    private static final int WHITE=0xfff4f8ff;
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    public final RectF area=new RectF();
    private int index;
    private long changed;
    private String order="012345";
    private double sensitivity=.12;

    public static void receive(String raw) {
        try {
            data=new JSONObject(raw);
            received=SystemClock.elapsedRealtime();
            android.view.View view=BGService.TELEMETRY.view;
            if(view!=null) {
                view.postInvalidate();
                if (!expiryPending) {
                    expiryPending=true;
                    view.postDelayed(expiry,2100);
                }
            }
        } catch(JSONException ignored) {}
    }
    private static volatile boolean expiryPending;
    private static final Runnable expiry=new Runnable(){
        public void run(){
            android.view.View v=BGService.TELEMETRY.view;
            long left=2050-(SystemClock.elapsedRealtime()-received);
            if(left>0 && v!=null) v.postDelayed(this,left);
            else {
                expiryPending=false;
                if(v!=null) v.invalidate();
            }
        }
    };
    public void swipe(float dx){
        if(Math.abs(dx)<area.width()*sensitivity) return;
        index=(index+(dx<0?1:-1)+order.length())%order.length();
        changed=SystemClock.elapsedRealtime();
    }
    private void text(Canvas c,String s,float x,float y,float size,float max,int color){
        paint.setColor(color);
        paint.setTextSize(size);
        float width=paint.measureText(s);
        if(width>max) paint.setTextSize(size*max/width);
        c.drawText(s,x,y-(paint.ascent()+paint.descent())/2,paint);
    }
    public void draw(Canvas c,RectF r){
        area.set(r);
        long now=SystemClock.elapsedRealtime();
        JSONObject f=now-received<2000?data:null;
        JSONObject opts=f==null?null:f.optJSONObject("style");
        if(opts==null) opts=EMPTY;
        order=opts.optString("order","012345");
        if(order.length()<1 || order.length()>6) order="012345";
        sensitivity=opts.optDouble("swipe",.12);
        int timeout=opts.optInt("timeout",0);
        if(index>=order.length() || (timeout>0 && now-changed>timeout*1000L)) index=0;
        int page=Math.max(0,Math.min(5,order.charAt(index)-48));
        JSONArray pages=f==null?null:f.optJSONArray("pages");
        JSONArray cells=pages==null?null:pages.optJSONArray(page);
        int accent=opts.optInt("accent",0xff68e5f5)|0xff000000;
        JSONArray colors=opts.optJSONArray("lights");
        c.save();
        c.translate(r.left,r.top);
        c.scale(r.width()/600,r.height()/360);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTypeface(Typeface.DEFAULT_BOLD);
        paint.setColor(0xff080e18);
        c.drawRoundRect(BOUNDS,16,16,paint);
        int bits=f==null?0:f.optInt("leds");
        for(int i=0;i<15;i++){
            int color=colors==null?lights[i/5]:colors.optInt(i/5)|0xff000000;
            paint.setColor((bits&(1<<i))==0?0xff273142:color);
            c.drawCircle(34+i*38,19,10,paint);
        }
        text(c,"<  "+titles[page]+"  >",300,52,20,235,accent);
        if(cells==null){
            text(c,"Waiting for F1 25",300,165,34,530,WHITE);
            text(c,"Enable UDP 2025  /  Swipe for pages",300,220,22,550,accent);
        } else {
            text(c,f.optString("rpm")+" RPM",95,52,19,170,WHITE);
            text(c,f.optString("alert"),501,52,19,171,0xffffae50);
            for(int i=0;i<9;i++){
                JSONArray cell=cells.optJSONArray(i);
                if(cell==null) continue;
                float x=100+200*(i%3),y=70+84*(i/3);
                boolean wheels=page==1 || page==2;
                if(wheels){
                    x=WX[i]; y=WY[i];
                }
                paint.setColor(i==4?0xff1a2939:0xff101a27);
                float half=wheels?(i==2?66:107):97;
                c.drawRect(x-half,y,x+half,y+(wheels?58:80),paint);
                boolean gear=i==4 && page==0;
                if(!gear) text(c,cell.optString(0),x,y+(wheels?13:18),wheels?16:17,half*2-8,accent);
                String tint=cell.optString(2);
                int color=tint.equals("green")?lights[0]:tint.equals("blue")?0xff72baff:tint.equals("orange")?0xffffae50:tint.equals("red")?lights[1]:WHITE;
                text(c,cell.optString(1),x,y+(gear?40:wheels?39:53),gear?79:wheels?30:36,half*2-8,color);
            }
            int ers=f.optInt("ers",-1);
            paint.setColor(0xfff6ce45);
            c.drawRect(9,329,9+Math.max(0,ers)*4.4f,351,paint);
            text(c,"ERS "+(ers<0?"--":ers+"%"),522,340,20,140,WHITE);
        }
        paint.setColor((int)(255*(1-Math.max(.2,Math.min(1,opts.optDouble("brightness",1)))))<<24);
        c.drawRect(BOUNDS,paint);
        c.restore();
    }
    private static final int[] WX={114,486,300,114,486,114,486,114,486};
    private static final int[] WY={70,70,154,130,130,195,195,255,255};
    private static final JSONObject EMPTY=new JSONObject();
    private static final RectF BOUNDS=new RectF(0,0,600,360);
}

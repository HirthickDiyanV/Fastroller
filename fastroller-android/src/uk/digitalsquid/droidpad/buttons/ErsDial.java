package uk.digitalsquid.droidpad.buttons;

import android.graphics.*;
import android.os.SystemClock;

/** One key pulse per notch. Keep the press and release visible to the game's frame loop. */
public final class ErsDial {
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF ring = new RectF(-47,-47,47,47);
    private float x,y,radius;
    private double previous,delta;
    private boolean turning, moved;
    private int mark,steps=12;
    private String label="ERS";
    private int[] options;
    private boolean directional;
    private boolean spring;
    private float startY, offset, travel;
    public ErsDial setSpring(boolean value){ spring=value; return this; }

    public static int[] keys(int count,String mapping) {
        if(count<2 || mapping==null)return null;
        boolean pair=mapping.contains("/");
        String[] parts=mapping.toUpperCase(java.util.Locale.US).split(pair?"/":",",-1);
        if(parts.length!=(pair?2:count))return null;
        int[] codes=new int[parts.length];
        for(int i=0;i<parts.length;i++){
            String token=parts[i].trim();
            if(!token.matches("[A-Z0-9]+"))return null;
            codes[i]=Button.xboxTargetToCode("KEY_"+token);
            if(codes[i]<64)return null;
        }
        return codes;
    }
    public void configure(String title,int count,String mapping){
        preview(title,count);
        options=keys(steps,mapping);
        directional=mapping!=null && mapping.contains("/");
    }
    public void preview(String title,int count){
        steps=Math.max(2,count);
        label=title;
        mark%=steps;
    }
    private final int[] queue = new int[12];
    private int count;
    private long start;
    private synchronized void pulse(int code) {
        int expired=(int)Math.min(count,(SystemClock.elapsedRealtime()-start)/130);
        if(expired>0) {
            System.arraycopy(queue,expired,queue,0,count-expired);
            count-=expired;
            start+=expired*130L;
        }
        if(count==0) start=SystemClock.elapsedRealtime();
        if(count<queue.length) queue[count++]=code;
    }
    public synchronized int code(){
        long t=SystemClock.elapsedRealtime()-start;
        return t/130<count && t%130<80 ? queue[(int)(t/130)] : 16;
    }
    public void begin(float px,float py){
        startY=py;
        offset=0;
        turning=Math.hypot(px-x,py-y)>radius*.26;
        moved=false;
        previous=Math.atan2(py-y,px-x);
        delta=0;
    }
    public void move(float px,float py){
        if(spring){
            offset=Math.max(-travel,Math.min(travel,py-startY));
            if(!moved && Math.abs(offset)>=travel*.65f && travel>0){
                moved=true;
                if(options!=null)pulse(options[offset<0?0:1]);
            }
            return;
        }
        if(Math.hypot(px-x,py-y)<radius*.26){turning=false;return;}
        double angle=Math.atan2(py-y,px-x);
        if(turning) delta+=Math.IEEEremainder(angle-previous,Math.PI*2);
        turning=true;
        previous=angle;
        double step=2*Math.PI/Math.min(24,steps);
        while(Math.abs(delta)>=step){
            int sign=delta>0?1:-1;
            moved=true;
            mark=sign>0 ? (mark==steps-1?0:mark+1) : (mark==0?steps-1:mark-1);
            if(options!=null)pulse(options[directional?(sign>0?0:1):mark]);
            delta-=step*sign;
        }
    }
    public void finish(int tap){ offset=0; if(!spring && !moved && tap>0 && tap!=16) pulse(tap); }

    public void draw(Canvas c,RectF area){
        x=area.centerX();y=area.centerY();radius=Math.min(area.width(),area.height())/2;
        if(spring){
            travel=area.height()*.29f;
            paint.setColor(0xff182436);
            c.drawRect(area,paint);
            paint.setTextAlign(Paint.Align.CENTER);
            paint.setTextSize(Math.min(area.width()*.42f,area.height()*.20f));
            paint.setColor(0xffedf5ff);
            c.drawText("+",x,y-travel+paint.getTextSize()*.32f,paint);
            c.drawText("−",x,y+travel+paint.getTextSize()*.32f,paint);
            paint.setColor(0xff78e4c4);
            c.drawRect(x-area.width()*.30f,y+offset-area.height()*.075f,
                       x+area.width()*.30f,y+offset+area.height()*.075f,paint);
            return;
        }
        c.save();c.translate(x,y);c.scale(radius/50,radius/50);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0xff101319);c.drawCircle(0,0,50,paint);
        paint.setTextAlign(Paint.Align.CENTER);paint.setTypeface(Typeface.DEFAULT_BOLD);
        paint.setTextSize(10);
        int visible=Math.min(steps,24);
        float pitch=360f/visible;
        for(int i=0;i<visible;i++){
            c.save();c.rotate(pitch*i);
            paint.setColor(i*4<visible?0xfff7cb33:i*4<visible*2?0xff80d8ff:i*4<visible*3?0xff87e6ad:0xffff9768);
            c.drawArc(ring,-89-pitch/2,pitch-2,true,paint);
            c.restore();
        }
        paint.setColor(0xff17202a);
        paint.setTextSize(visible>14?7:10);
        for(int i=0;i<visible && steps<=24;i++){
            double a=i*2*Math.PI/visible;
            c.drawText(String.valueOf(i+1),39*(float)Math.sin(a),3-39*(float)Math.cos(a),paint);
        }
        c.drawCircle(0,0,31,paint);
        c.save();c.rotate((mark%visible)*pitch);
        paint.setColor(0xffb57909);c.drawCircle(0,2,26,paint);
        paint.setColor(0xffffd538);c.drawCircle(0,-1,25,paint);
        c.drawRect(-4,-31,4,-20,paint);
        paint.setColor(0xff1b2331);c.drawRect(-2,-29,2,-16,paint);
        c.restore();paint.setColor(0xff111827);paint.setTextSize(15);
        float width=paint.measureText(label);
        if(width>40)paint.setTextSize(15*40/width);
        c.drawText(label,0,-1,paint);
        String number=String.valueOf(mark+1);
        paint.setTextSize(11);
        if(paint.measureText(number)>36)paint.setTextSize(11*36/paint.measureText(number));
        c.drawText(number,0,12,paint);c.restore();
    }
}
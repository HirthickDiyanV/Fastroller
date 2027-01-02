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
    private int mark;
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
        turning=Math.hypot(px-x,py-y)>radius*.26;
        moved=false;
        previous=Math.atan2(py-y,px-x);
        delta=0;
    }
    public void move(float px,float py){
        if(Math.hypot(px-x,py-y)<radius*.26){turning=false;return;}
        double angle=Math.atan2(py-y,px-x);
        if(turning) delta+=Math.IEEEremainder(angle-previous,Math.PI*2);
        turning=true;
        previous=angle;
        double step=Math.PI/6;
        while(Math.abs(delta)>=step){
            int sign=delta>0?1:-1;
            moved=true;
            mark=(mark+sign+12)%12;
            pulse(Button.xboxTargetToCode(sign>0?"KEY_V":"KEY_C"));
            delta-=step*sign;
        }
    }
    public void finish(int tap){ if(!moved) pulse(tap); }

    public void draw(Canvas c,RectF area){
        x=area.centerX();y=area.centerY();radius=Math.min(area.width(),area.height())/2;
        c.save();c.translate(x,y);c.scale(radius/50,radius/50);
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(0xff101319);c.drawCircle(0,0,50,paint);
        paint.setTextAlign(Paint.Align.CENTER);paint.setTypeface(Typeface.DEFAULT_BOLD);
        paint.setTextSize(10);
        for(int i=0;i<12;i++){
            c.save();c.rotate(30*i);
            paint.setColor(i<3?0xfff7cb33:i<6?0xff80d8ff:i<9?0xff87e6ad:0xffff9768);
            c.drawArc(ring,-104,28,true,paint);
            c.restore();
        }
        paint.setColor(0xff17202a);
        for(int i=0;i<12;i++){
            double a=i*Math.PI/6;
            c.drawText(String.valueOf(i+1),39*(float)Math.sin(a),3-39*(float)Math.cos(a),paint);
        }
        c.drawCircle(0,0,31,paint);
        c.save();c.rotate(mark*30);
        paint.setColor(0xffb57909);c.drawCircle(0,2,26,paint);
        paint.setColor(0xffffd538);c.drawCircle(0,-1,25,paint);
        c.drawRect(-4,-31,4,-20,paint);
        paint.setColor(0xff1b2331);c.drawRect(-2,-29,2,-16,paint);
        c.restore();paint.setColor(0xff111827);paint.setTextSize(15);
        c.drawText("ERS",0,5,paint);c.restore();
    }
}
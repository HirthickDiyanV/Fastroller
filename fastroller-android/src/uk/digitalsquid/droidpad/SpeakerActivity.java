package uk.digitalsquid.droidpad;

import android.app.Activity;
import android.content.*;
import android.os.Bundle;
import android.os.IBinder;
import android.widget.TextView;
import uk.digitalsquid.droidpad.buttons.ModeSpec;
import uk.digitalsquid.droidpad.buttons.Layout;

public final class SpeakerActivity extends Activity {
    private TextView status;
    private BGService service;
    private boolean bound;
    private final ServiceConnection connection=new ServiceConnection(){
        @Override public void onServiceConnected(ComponentName name,IBinder binder){
            if(!bound)return;
            service=((BGService.LocalBinder)binder).getService();
            ModeSpec request=new ModeSpec();
            request.setMode(ModeSpec.LAYOUTS_SPEAKER);
            request.setLayout(new Layout("PC Speaker","Windows playback",1,1));
            service.onModeChosen(request);
        }
        @Override public void onServiceDisconnected(ComponentName name){
            service=null;
        }
    };

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        boolean light=AppTheme.isWhite(this);
        status=new TextView(this);
        int pad=Math.round(20*getResources().getDisplayMetrics().density);
        status.setPadding(pad,pad,pad,pad);
        status.setTextSize(16);
        status.setTextColor(AppTheme.text(light));
        status.setBackgroundColor(AppTheme.bg(light));
        status.setText("PC Speaker\n\nOn Windows, open PC Speaker and select Start controller audio.");
        setContentView(status);
        EdgeToEdgeHelper.apply(this,AppTheme.bg(light),light);
    }

    @Override protected void onResume(){
        super.onResume();
        ((App)getApplication()).setServiceRequired(true);
        Intent intent=new Intent(getApplicationContext(),BGService.class);
        getApplicationContext().startService(intent);
        bound=getApplicationContext().bindService(intent,connection,BIND_AUTO_CREATE);
        if(!bound)getApplicationContext().stopService(intent);
        if(!bound)status.setText("Could not start controller service");
    }
    @Override protected void onPause(){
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

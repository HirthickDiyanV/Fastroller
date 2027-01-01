package uk.digitalsquid.droidpad;

import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.InputStream;
import java.net.Socket;
import java.net.InetSocketAddress;
import java.net.URI;

final class PcSpeaker {
    private final EditText address;
    private final Button toggle;
    private final TextView status;
    private volatile Socket current;

    PcSpeaker(LinearLayout card, int fg, int accent, int onAccent) {
        address = new EditText(card.getContext());
        address.setHint("Paste PC Speaker link");
        address.setSingleLine();
        address.setFocusable(false);
        address.setOnClickListener(v -> {
            address.setFocusableInTouchMode(true);
            address.requestFocus();
            ((android.view.inputmethod.InputMethodManager)v.getContext().getSystemService("input_method"))
                .showSoftInput(address,android.view.inputmethod.InputMethodManager.SHOW_IMPLICIT);
        });
        address.setOnFocusChangeListener((v,focused) -> { if(!focused) v.setFocusable(false); });
        address.setTextColor(fg);
        address.setHintTextColor(fg);
        address.setSaveEnabled(false);
        card.addView(address);
        toggle = new Button(card.getContext());
        toggle.setText("Play PC audio");
        toggle.setBackgroundColor(accent);
        toggle.setTextColor(onAccent);
        card.addView(toggle);
        status = new TextView(card.getContext());
        status.setTextColor(fg);
        card.addView(status);
        toggle.setOnClickListener(v -> {
            if (current != null) stop();
            else start();
        });
    }

    void stop() {
        Socket s = current;
        current = null;
        if (s != null) {
            try { s.close(); } catch (Exception ignored) {}
        }
        toggle.setText("Play PC audio");
        status.setText("");
    }

    private void start() {
        try {
            URI url = URI.create(address.getText().toString().trim());
            String host = url.getHost();
            if (!"http".equals(url.getScheme()) || host == null || url.getPort() != 3150 ||
                !host.matches("(127\\.0\\.0\\.1|10\\.\\d+\\.\\d+\\.\\d+|192\\.168\\.\\d+\\.\\d+|172\\.(1[6-9]|2\\d|3[01])\\.\\d+\\.\\d+)") ||
                !url.getRawPath().matches("/[A-Za-z0-9_-]{22}/")) throw new IllegalArgumentException();
            Socket socket = new Socket();
            current = socket;
            toggle.setText("Stop");
            status.setText("Connecting…");
            new Thread(() -> play(socket, host, url.getRawPath()), "PcSpeaker").start();
        } catch (Exception error) {
            status.setText("Paste the full link shown on the PC.");
        }
    }

    private void play(Socket socket, String host, String path) {
        AudioTrack output = null;
        try {
            socket.connect(new InetSocketAddress(host, 3150), 4000);
            socket.setSoTimeout(5000);
            String request = "GET " + path + "pcm HTTP/1.0\r\nHost: " + host + ":3150\r\n\r\n";
            socket.getOutputStream().write(request.getBytes("US-ASCII"));
            InputStream in = socket.getInputStream();
            StringBuilder header = new StringBuilder();
            while (header.length() < 4096) {
                int b = in.read();
                if (b < 0) return;
                header.append((char)b);
                if (header.toString().endsWith("\r\n\r\n")) break;
            }
            if (!header.toString().startsWith("HTTP/1.0 200 ")) return;
            int stereo = AudioFormat.CHANNEL_OUT_STEREO;
            int pcm = AudioFormat.ENCODING_PCM_16BIT;
            int size = Math.max(7680, AudioTrack.getMinBufferSize(48000, stereo, pcm));
            output = new AudioTrack(AudioManager.STREAM_MUSIC, 48000, stereo, pcm, size, AudioTrack.MODE_STREAM);
            output.play();
            status.post(() -> { if (current == socket) status.setText("Playing · Stereo"); });
            byte[] data = new byte[3844];
            int pending = 0;
            while (current == socket) {
                int count = in.read(data, pending, data.length - pending);
                if (count < 0) break;
                int total = pending + count;
                int frames = total - total % 4;
                int written = 0;
                while (written < frames) {
                    int n = output.write(data, written, frames - written);
                    if (n <= 0) return;
                    written += n;
                }
                pending = total - frames;
                System.arraycopy(data, frames, data, 0, pending);
            }
        } catch (Exception ignored) {
            // The listener can stop the stream from either device.
        } finally {
            if (output != null) output.release();
            try { socket.close(); } catch (Exception ignored) {}
            status.post(() -> {
                if (current == socket) {
                    stop();
                    status.setText("Stream ended. Check sharing and the PC link.");
                }
            });
        }
    }
}
package uk.digitalsquid.droidpad;

import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import java.io.IOException;
import java.io.InputStream;

final class PcSpeaker {
    static void play(InputStream in) throws IOException {
            int stereo = AudioFormat.CHANNEL_OUT_STEREO;
            int pcm = AudioFormat.ENCODING_PCM_16BIT;
            int size = Math.max(7680, AudioTrack.getMinBufferSize(48000, stereo, pcm));
            AudioTrack output = new AudioTrack(AudioManager.STREAM_MUSIC, 48000, stereo, pcm, size, AudioTrack.MODE_STREAM);
            try {
                output.play();
            byte[] data = new byte[3844];
            int pending = 0;
            while (!Thread.currentThread().isInterrupted()) {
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
            } finally {
                output.release();
            }
    }
}

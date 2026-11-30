# Projekt Lennart - jämnar ut kamerans automatiska exponering och vitbalans i ett klipp (30/11).
# Webbkameran (CAM 02) ändrar exponering och vitbalans i språng mitt i ett besök, t.ex. besöket 08:59: +17 % ljus vid 10,1 s
# och blåare bild vid 11,2 s. Kameran står still, så de ytor som inte rör sig (väggen, husets vänstra sida, taket, dörrkarmen,
# plattans vänstra del) har samma färg på riktigt hela tiden. För varje ruta anpassas en färgmatris (3x3 plus förskjutning)
# med minsta kvadrat, så att de ytorna får samma färg som i klippets första ruta. Pixlar som skiljer sig mycket efter en första
# anpassning (t.ex. en svans som sveper förbi) tas bort och anpassningen görs om. Resultatet ser ut som en kamera med låst
# exponering och vitbalans.
# Kör: python3 film/verktyg/las_exponering.py <in.mp4> <ut.mp4>
import subprocess, sys
import numpy as np

W, H = 1280, 720
SW, SH = 320, 180
STILLA = [(10, 150, 760, 1260), (420, 700, 980, 1270), (300, 480, 300, 440), (60, 250, 240, 600), (0, 720, 60, 200), (520, 620, 260, 470)]   # (y0, y1, x0, x1) i 1280x720

def main(inn, ut):
    fps = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', inn],
                         capture_output=True, text=True).stdout.strip()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', inn, '-vf', 'scale=%d:%d' % (W, H), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    k = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    mask = np.zeros((SH, SW), bool)
    for y0, y1, x0, x1 in STILLA: mask[y0 * SH // H:y1 * SH // H, x0 * SW // W:x1 * SW // W] = True
    liten = lambda f: f.reshape(SH, H // SH, SW, W // SW, 3).mean((1, 3))
    ref = liten(k[0].astype(np.float32))[mask]
    def anpassa(f):
        c = liten(f.astype(np.float32))[mask]; ok = np.ones(len(c), bool)
        for _ in range(2):
            A = np.c_[c[ok], np.ones(ok.sum())]; M, *_ = np.linalg.lstsq(A, ref[ok], rcond=None)
            fel = np.abs(np.c_[c, np.ones(len(c))] @ M - ref).mean(1); ok = fel < max(6.0, np.percentile(fel, 80))
        return M
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', fps, '-i', '-',
                            '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', ut], stdin=subprocess.PIPE)
    Ms = [anpassa(f) for f in k]
    # mjuka upp över tid (5 rutor), så att anpassningen inte darrar när ekorren rör sig nära ytorna
    Ms = np.array(Ms); Ms = np.stack([Ms[max(0, i - 2):i + 3].mean(0) for i in range(len(Ms))])
    for f, M in zip(k, Ms):
        x = f.reshape(-1, 3).astype(np.float32)
        enc.stdin.write(np.clip(np.c_[x, np.ones(len(x), np.float32)] @ M, 0, 255).astype(np.uint8).reshape(H, W, 3).tobytes())
    enc.stdin.close(); enc.wait()
    d = np.abs(Ms[:, :3, :3] - np.eye(3)).max((1, 2)); print('färgmatrisen avviker som mest %.2f från oförändrat (ruta %d) -> %s' % (d.max(), d.argmax(), ut))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])

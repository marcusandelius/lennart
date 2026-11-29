# Webbdelen för Lennarts matstation. Coolify bygger den här filen vid varje deploy.
FROM python:3.12-slim

# curl behövs för Coolifys hälsokontroll, som anropar /healthz med curl eller wget.
# ffmpeg plockar ut bilder ur klippen när igenkänningen testas på servern (clipdetect.py).
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ffmpeg tzdata \
 && rm -rf /var/lib/apt/lists/*

# Igenkänningen på servern: samma modell och kod som på stationen (detect.py), körd med onnxruntime.
RUN pip install --no-cache-dir numpy==2.5.5 pillow==13.0.0 onnxruntime==1.32.0

# Kör inte som root i containern.
RUN useradd --create-home --uid 10001 lennart \
 && mkdir /data && chown lennart /data
WORKDIR /app
COPY app.py admin.py live.py clips.py stats.py hls.py sightings.py detect.py clipdetect.py cam2.py stills.py events.py species.py webbplats.py demo.html admin.html login.html clips.html kamera2.html tv.html ./
COPY site ./site
COPY static ./static
USER lennart

# Inställningarna sparas i /data. Montera en volym där i Coolify, så att de överlever en deploy.
ENV PORT=8000 PYTHONUNBUFFERED=1 DATA_DIR=/data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).status == 200 else 1)"

# Coolify kan skicka med vilken commit som byggs ("Include Source Commit in Build").
# Läggs sist, så att resten av bygget kan återanvändas från cache.
ARG SOURCE_COMMIT=""
ENV SOURCE_COMMIT=${SOURCE_COMMIT}

CMD ["python", "app.py"]

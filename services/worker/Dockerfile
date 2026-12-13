FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /studio
COPY services/api/requirements.txt api-requirements.txt
COPY services/worker/requirements.txt worker-requirements.txt
RUN python3 -m pip install --no-cache-dir -r api-requirements.txt -r worker-requirements.txt
COPY services/api/app ./app
COPY services/worker ./worker
ENV PYTHONPATH=/studio PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --create-home studio
USER studio
CMD ["python3","worker/run_job.py"]

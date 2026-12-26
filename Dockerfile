FROM python:3.11-slim-trixie AS inference
WORKDIR /opt
RUN python -c "from urllib.request import urlretrieve as get; get('https://github.com/ggml-org/llama.cpp/releases/download/b13721/llama-b13721-bin-ubuntu-x64.tar.gz','runtime.tgz'); get('https://huggingface.co/unsloth/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q3_K_S.gguf','model.gguf')" \
 && echo "c88b424a2f51751706c078811b5927c11c2d7d22b720678470d06caf86cad8ac  runtime.tgz" | sha256sum -c - \
 && echo "1d61e10a443e3e335a979eecde30bab6c2489a1e876632e22e0695178d368b67  model.gguf" | sha256sum -c - \
 && mkdir llama && tar -xzf runtime.tgz --strip-components=1 -C llama --wildcards '*/llama-server' '*/lib*.so*'
FROM python:3.11-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libgomp1 libcurl4t64 libstdc++6 && mkdir -p /data
WORKDIR /desk
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=inference /opt/llama /opt/llama
COPY --from=inference /opt/model.gguf /opt/model.gguf
ENV LD_LIBRARY_PATH=/opt/llama DB=/data/rescue.db LOCAL_MODEL=Qwen3-0.6B
RUN /opt/llama/llama-server --version
COPY *.py *.json *.html ./
RUN python voice_prompts.py
CMD ["python","serve.py"]

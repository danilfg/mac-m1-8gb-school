FROM python:3.12-slim-bookworm AS build
ARG LLAMA_TAG=b12142
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch "$LLAMA_TAG" https://github.com/ggml-org/llama.cpp.git /src
RUN cmake -S /src -B /build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DGGML_CUDA=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DBUILD_SHARED_LIBS=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=ON && cmake --build /build --target llama-cli -j2
FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng poppler-utils && rm -rf /var/lib/apt/lists/*
COPY --from=build /build/bin/llama-cli /usr/local/bin/llama-cli
RUN ln -s /usr/bin/tesseract /usr/local/bin/tesseract && ln -s /usr/bin/pdftotext /usr/local/bin/pdftotext && useradd --uid 10001 --create-home tutor && mkdir /models && chown tutor:tutor /models
WORKDIR /app
COPY tutor.py gateway.py /app/
COPY portable/download_models.py /app/
ENV TUTOR_BIN=/usr/local/bin TUTOR_PRIVATE=/models TUTOR_GPU=0 TUTOR_BIND=0.0.0.0 PYTHONDONTWRITEBYTECODE=1
USER 10001
ENTRYPOINT ["python","-u","/app/download_models.py"]
CMD ["serve"]

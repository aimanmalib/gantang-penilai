# The scoring server. The foundation model (1.7 GB) and the adapters are mounted read-only, not baked in: the server checks the model's hashes
# at start and loads adapters that arrive later.
#   docker run -v <foundation folder>:/data/model:ro -v <adapter folder>:/data/adapters:ro -p 127.0.0.1:8080:8080 <image>
FROM golang:1.25.7-bookworm AS build
WORKDIR /src
COPY pelayan/go.mod pelayan/go.sum ./
RUN go mod download
COPY pelayan/ ./
RUN go build -trimpath -ldflags='-s -w' -o /gantang-skor .

FROM debian:bookworm-slim
COPY --from=build /gantang-skor /usr/local/bin/gantang-skor
COPY config/ /etc/gantang-skor/
USER 65534:65534
EXPOSE 8080
HEALTHCHECK --interval=120s --timeout=10s --start-period=300s --start-interval=2s --retries=3 \
  CMD ["gantang-skor", "-check", "http://127.0.0.1:8080/skor/healthz"]
ENTRYPOINT ["gantang-skor", "-config", "/etc/gantang-skor/pelayan.json", "-training", "/etc/gantang-skor/latihan.json", \
  "-model", "/data/model", "-adapters", "/data/adapters"]

FROM rust:1.75 as builder

WORKDIR /app
RUN git clone https://github.com/grafana/mcp-grafana.git
WORKDIR /app/mcp-grafana

# Build release binary
RUN cargo build --release

# -------------------------
# Runtime image
# -------------------------
FROM debian:stable-slim

WORKDIR /app

# Copy compiled binary
COPY --from=builder /app/mcp-grafana/target/release/mcp-grafana /app/mcp-grafana

CMD ["/app/mcp-grafana"]

FROM rust:1.75 as builder

WORKDIR /app
RUN git clone https://github.com/achetronic/hass-mcp.git
WORKDIR /app/hass-mcp

# Build release binary
RUN cargo build --release

# -------------------------
# Runtime image
# -------------------------
FROM debian:stable-slim

WORKDIR /app

# Copy compiled binary
COPY --from=builder /app/hass-mcp/target/release/hass-mcp /app/hass-mcp

CMD ["/app/hass-mcp"]

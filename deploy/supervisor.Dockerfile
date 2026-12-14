# The run-control supervisor. Base images are pinned by digest (DESIGN.md §10).
FROM golang:1.27.4-bookworm@sha256:ce59b41415e2524ae99926fe1f37ce48ba8c194dcbd2a56a65436cdcefa2bd34 AS build
WORKDIR /src/supervisor
COPY supervisor/go.mod supervisor/go.sum ./
# extra_ca is an optional PEM bundle for building behind a TLS-inspecting
# proxy (RATEKEEPER_EXTRA_CA in docker-compose.yml); empty by default.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then \
      cat /etc/ssl/certs/ca-certificates.crt /run/secrets/extra_ca > /tmp/ca.pem; \
      export SSL_CERT_FILE=/tmp/ca.pem; \
    fi; \
    go mod download
COPY supervisor ./
RUN CGO_ENABLED=0 go build -trimpath -o /out/supervisor ./cmd/supervisor

FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
COPY --from=build /out/supervisor /usr/local/bin/supervisor
# The menu's provenance names the RTL the trigger runs.
COPY rtl/generated/qae_score/PROVENANCE.json /etc/ratekeeper/PROVENANCE.json
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/supervisor"]

# Deployment files

`docker-compose.yml` at the repository root runs the closed loop on one
machine: PostgreSQL 16, the emulator (`l1emu.Dockerfile`), the supervisor
(`supervisor.Dockerfile`) and Prometheus (`prometheus/prometheus.yml`). Every
base image is pinned by digest.

```sh
make compose-up      # builds the CI replay and the images, starts the stack
make compose-check   # supervisor running, IOVs in the database, metrics scraped
make compose-down    # stops the stack and deletes its database volume
```

The supervisor serves `/status`, `/metrics` and `/override` on
127.0.0.1:8080 and Prometheus its UI on 127.0.0.1:9090. The database is not
exposed outside the Compose network and trusts every local connection: the
stack is a demonstration, not a deployment.

Behind a proxy that inspects TLS, the Go module download needs the proxy's
CA. Point `RATEKEEPER_EXTRA_CA` at a PEM file and it is mounted as a build
secret, so it never enters an image layer. `no-extra-ca.pem` is the empty
default.

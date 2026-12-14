# The emulator: the Verilated trigger behind an IPbus 2.0 UDP target.
# Built from the committed RTL (rtl/src, rtl/generated), so no dataset or
# Python toolchain is needed. Base images are pinned by digest (DESIGN.md §10).
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 AS build
# Ubuntu 24.04 ships GCC 13 and Verilator 5.020, the versions CI uses.
RUN apt-get update \
 && apt-get install -y --no-install-recommends g++ cmake make verilator \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY l1emu l1emu
COPY rtl rtl
RUN cmake -S l1emu -B build -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_TESTING=OFF \
 && cmake --build build --parallel --target l1emu

FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
COPY --from=build /src/build/l1emu /usr/local/bin/l1emu
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/l1emu"]

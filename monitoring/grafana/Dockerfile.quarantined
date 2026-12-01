# syntax=docker/dockerfile:1
FROM docker.io/grafana/grafana:13.3.2@sha256:81556409ba48b2b922e0adb69a2511337d8ba7578f11962eefa6149a2d815101

# This appliance provisions only the Prometheus datasource.
USER root
RUN find /usr/share/grafana/data/plugins-bundled -mindepth 1 -maxdepth 1 \
    ! -name prometheus -exec rm -rf -- {} +
USER 472

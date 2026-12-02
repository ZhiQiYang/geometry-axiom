# Linux/amd64 manifest; reviewed source and update procedure: L5-DEPENDENCIES.md.
FROM docker.io/library/ubuntu:24.04@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a
RUN rm -f /etc/apt/sources.list /etc/apt/sources.list.d/* \
    && printf '%s\n' 'Acquire::AllowInsecureRepositories "false";' \
       'Acquire::AllowDowngradeToInsecureRepositories "false";' \
       'APT::Get::AllowUnauthenticated "false";' > /etc/apt/apt.conf.d/99l5-verified
COPY l5-preparation.sources /etc/apt/sources.list.d/ubuntu.sources
COPY l5-preparation-releases.sha256 /usr/local/share/l5-preparation/releases.sha256
COPY l5-install-packages.sh /usr/local/bin/l5-install-packages.sh
RUN sh /usr/local/bin/l5-install-packages.sh /usr/local/share/l5-preparation \
    /usr/local/share/l5-preparation/releases.sha256 /var/lib/apt/lists \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
WORKDIR /work
ENTRYPOINT ["python3", "-B", "/trusted/.github/scripts/l5_continuation.py"]

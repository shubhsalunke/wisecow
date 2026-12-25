FROM ubuntu:24.04

LABEL org.opencontainers.image.title="wisecow" \
      org.opencontainers.image.description="Containerized Wisecow web application serving fortune quotes via cowsay" \
      org.opencontainers.image.source="https://github.com/nyrahul/wisecow"

ENV DEBIAN_FRONTEND=noninteractive \
    PATH="/usr/games:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        fortune-mod \
        fortunes-min \
        cowsay \
        netcat-openbsd \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 wisecow \
    && useradd --uid 10001 --gid wisecow --shell /usr/sbin/nologin --create-home wisecow \
    && mkdir -p /app \
    && chown wisecow:wisecow /app

WORKDIR /app

COPY --chown=wisecow:wisecow wisecow.sh /app/wisecow.sh
RUN chmod +x /app/wisecow.sh

USER 10001:10001

EXPOSE 4499

CMD ["/app/wisecow.sh"]

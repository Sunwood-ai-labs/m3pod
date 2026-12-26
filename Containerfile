# syntax=docker/dockerfile:1
# Multi-arch (linux/amd64, linux/arm64) worker image for m3pod
ARG BASE_IMAGE=ubuntu:24.04
FROM ${BASE_IMAGE}

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    SHELL=/bin/bash \
    DISPLAY=:99 \
    M3POD_DISPLAY_RES=1600x900x24

# Core CLI + dev tools + lightweight virtual display stack (Xvfb + Openbox + x11vnc + noVNC)
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    ca-certificates \
    curl \
    git \
    gnupg \
    jq \
    less \
    openssh-client \
    procps \
    python3 \
    python3-pip \
    python3-venv \
    ripgrep \
    sudo \
    tmux \
    unzip \
    vim-tiny \
    xvfb \
    openbox \
    x11vnc \
    novnc \
    websockify \
    xauth \
    xdotool \
    scrot \
    fonts-dejavu-core \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 22 LTS (multi-arch via NodeSource)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && corepack enable \
    && rm -rf /var/lib/apt/lists/*

# Create non-root agent user (uid/gid 1001 to avoid Ubuntu 24.04's default uid 1000 'ubuntu')
ARG AGENT_USER=agent
ARG AGENT_UID=1001
ARG AGENT_GID=1001
RUN groupadd -g ${AGENT_GID} ${AGENT_USER} \
    && useradd -m -u ${AGENT_UID} -g ${AGENT_GID} -s /bin/bash ${AGENT_USER} \
    && mkdir -p /workspace /opt/m3pod \
    && chown -R ${AGENT_USER}:${AGENT_USER} /workspace /opt/m3pod

COPY worker/entrypoint.sh /opt/m3pod/entrypoint.sh
COPY worker/display-start.sh /opt/m3pod/display-start.sh
COPY worker/display-stop.sh /opt/m3pod/display-stop.sh
RUN chmod +x /opt/m3pod/*.sh

# Optional tooling stays outside the cached base layers.
ARG ENABLE_CJK_FONTS=0
RUN if [ "$ENABLE_CJK_FONTS" = "1" ]; then \
        apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk \
        && apt-get clean && rm -rf /var/lib/apt/lists/*; \
    fi

ARG INSTALL_AGENTS=0
RUN if [ "$INSTALL_AGENTS" = "1" ]; then \
        npm install -g @anthropic-ai/claude-code @openai/codex \
        && npm cache clean --force; \
    fi

ARG INSTALL_PLAYWRIGHT=0
RUN if [ "$INSTALL_PLAYWRIGHT" = "1" ]; then \
        npm install -g playwright && playwright install-deps chromium \
        && apt-get clean && rm -rf /var/lib/apt/lists/* \
        && npm cache clean --force; \
    fi

USER ${AGENT_USER}
WORKDIR /workspace

# Keep Chromium in the runtime user's browser cache.
RUN if [ "$INSTALL_PLAYWRIGHT" = "1" ]; then playwright install chromium; fi

# Install uv for fast Python workflows
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/home/${AGENT_USER}/.local/bin:${PATH}"

EXPOSE 6080

ENTRYPOINT ["/opt/m3pod/entrypoint.sh"]

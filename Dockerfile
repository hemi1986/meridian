# Meridian for computers without Python or OpenGL: films on the CPU and rented graphics cards (docs/Container.md).
FROM python:3.12-slim
# Mesa draws on the CPU, the compiler builds the OpenGL packages, ssh reaches a rented card.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libegl1 libgl1 libgles2 libegl-mesa0 libglx-mesa0 libgl1-mesa-dri \
       build-essential libx11-dev fonts-dejavu-core openssh-client \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /studio
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home studio
USER studio

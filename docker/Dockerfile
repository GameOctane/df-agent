# Headless Dwarf Fortress + DFHack. Versions must match each other.
FROM ubuntu:24.04

# xvfb = a fake monitor; the mesa packages = drawing without a GPU.
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl bzip2 p7zip-full xvfb \
      libsdl2-2.0-0 libsdl2-image-2.0-0 \
      libgl1 libglu1-mesa libgl1-mesa-dri libglx-mesa0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/df
# The free "Classic" game, then DFHack unpacked on top of it.
RUN curl -fSL https://www.bay12games.com/dwarves/df_53_17_linux.tar.bz2 | tar -xjf -
RUN curl -fSL https://github.com/DFHack/dfhack/releases/download/53.17-r1/dfhack-53.17-r1-Linux-64bit.tar.bz2 | tar -xjf -
RUN sed -i 's/^\[SOUND:.*/[SOUND:NO]/' data/init/init_default.txt

# A ready-made test fort (DFHack's Dreamfort save), pinned by checksum.
RUN curl -fSL -A Mozilla/5.0 -o /tmp/fort.7z 'https://dffd.bay12games.com/download.php?id=15434&f=dreamfort.7z' \
 && echo '06bf36bd01ca5a6d0e55bd5f80809916c4de43a447753ad4ed993baf79661fca  /tmp/fort.7z' | sha256sum -c - \
 && 7z x -y -o/tmp/fort /tmp/fort.7z >/dev/null \
 && mkdir -p '/data/Bay 12 Games/Dwarf Fortress/save' \
 && mv /tmp/fort/dreamfort '/data/Bay 12 Games/Dwarf Fortress/save/region1' \
 && rm -rf /tmp/fort /tmp/fort.7z

# DFHack runs this script at startup; it loads the save and pauses.
COPY autoload.lua hack/scripts/autoload.lua
RUN mkdir -p dfhack-config/init && echo autoload > dfhack-config/init/dfhack.init
COPY entrypoint.sh /entrypoint.sh

# For screenshots of, and clicks on, the fake monitor.
RUN apt-get update && apt-get install -y --no-install-recommends imagemagick xdotool && rm -rf /var/lib/apt/lists/*

# For recording and streaming the picture, with a font for the overlay.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core && rm -rf /var/lib/apt/lists/*

# Run the game as an ordinary user, not root.
RUN useradd -u 10001 -d /data df && chown -R df /data /opt/df
USER df
ENV HOME=/data XDG_DATA_HOME=/data TERM=xterm-256color \
    DFHACK_HEADLESS=1 DFHACK_DISABLE_CONSOLE=1
ENTRYPOINT ["/entrypoint.sh"]

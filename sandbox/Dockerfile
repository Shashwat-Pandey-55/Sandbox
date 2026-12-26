# The template for every sandbox container. Build it with:
#   docker build -t coding-agent-sandbox sandbox/
FROM python:3.11-slim

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

# An ordinary user with no admin rights. Generated code runs as this user.
RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin sandbox

# Prepare matplotlib's font list now, so charts don't rebuild it on every run.
RUN MPLCONFIGDIR=/opt/matplotlib python -c "import matplotlib.font_manager" \
    && chmod -R a+rX /opt/matplotlib

# Agg makes matplotlib draw to files, because a container has no screen.
# Unbuffered output means we still see what was printed if the code is killed.
ENV HOME=/tmp \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/matplotlib \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER sandbox
WORKDIR /workspace

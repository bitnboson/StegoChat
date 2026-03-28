FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1

# Install essential packages, build tools (for jpegio), and Google Chrome to provide headed GUI access
RUN apt-get update && apt-get install -y wget unzip gnupg curl libglib2.0-0 g++ && \
    wget -qO chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb && \
    apt-get install -y ./chrome.deb && \
    rm chrome.deb && \
    rm -rf /var/lib/apt/lists/*

# Set up the working directory inside the container
WORKDIR /app

# Copy dependency list and install them
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy our StegoChat project files
COPY . /app/

# Ensure the selenium profile directory exists and has generous permissions so Chrome can write to it
RUN mkdir -p /app/selenium_profile && chmod 777 /app/selenium_profile

# Gradio default port
EXPOSE 7860

# Command to run on container start
CMD ["python", "app.py"]

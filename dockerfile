# Use Python 3.9 slim image as the base image
FROM python:3.9-slim

# Install necessary packages and Microsoft ODBC drivers
RUN apt-get update && \
    apt-get install -y wget gnupg2 apt-transport-https software-properties-common && \
    wget -qO- https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor > /etc/apt/trusted.gpg.d/microsoft.asc.gpg && \
    wget -q https://packages.microsoft.com/config/debian/10/prod.list -O /etc/apt/sources.list.d/mssql-release.list && \
    apt-get update && \
    ACCEPT_EULA=Y apt-get install -y msodbcsql17 unixodbc-dev && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip install --no-cache-dir pyodbc Flask Authlib requests gunicorn

# Set working directory
WORKDIR /app

# Copy the application code
COPY . .

# Expose the application port
EXPOSE 2000

# Run the application with Gunicorn
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:2000", "app:create_app()"]
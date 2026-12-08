FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Port 8501 is required by the B&McD Rapid Prototyping platform
EXPOSE 8501
ENV PORT=8501
ENV HOST=0.0.0.0
ENV NO_SEED=1

CMD ["python", "server.py"]

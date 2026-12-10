FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ src/
COPY tests/ tests/
COPY data/ data/
COPY pytest.ini .
# Default: run the full ETL on the bundled sample; output goes to the mounted /app/output
CMD ["python", "-m", "penguin_etl.pipeline", "--input", "data/penguins.csv", "--output-dir", "output"]

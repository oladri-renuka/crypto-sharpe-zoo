# Same Python as the local runs that produced results/ (3.13.9).
FROM python:3.13.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHON=python
CMD ["./run_all.sh"]

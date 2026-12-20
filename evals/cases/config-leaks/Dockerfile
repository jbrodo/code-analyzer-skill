FROM python:3.12-slim
WORKDIR /srv
COPY . .
ENV ADMIN_PASSWORD=Adm1n-Billing-77
RUN pip install --no-cache-dir -r requirements.txt
CMD ["gunicorn", "app.wsgi", "-b", "0.0.0.0:8000"]

FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY Back/requirements.txt /app/Back/requirements.txt
RUN pip install --no-cache-dir -r /app/Back/requirements.txt
COPY liquibase_migration /app/liquibase_migration
COPY Back /app/Back
WORKDIR /app/Back
# collectstatic не подключается к БД и не использует рабочие секреты.
RUN python -c "import os,secrets,subprocess; os.environ['SECRET_KEY']=secrets.token_hex(48); subprocess.run(['python','manage.py','collectstatic','--noinput'],check=True)"
USER 10001:10001
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60", "--keep-alive", "5", "--no-control-socket"]

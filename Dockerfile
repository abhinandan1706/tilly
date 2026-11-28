FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Download the search and emotion models now, so startup doesn't. Only what the store chat needs: the /draft page's
# 24k sample tickets are embedded on its first use (embedding them here took over 90 min on Render).
RUN python -c "from app.embeddings import Embedder; from app.policies import PolicySearch; from app.tone import EmotionModel; PolicySearch.from_disk(Embedder()); EmotionModel()"
ENV PORT=8000
# Fewer memory pools per thread (glibc); keeps the app under 512 MB.
ENV MALLOC_ARENA_MAX=2 OMP_NUM_THREADS=1
# Off so the app fits 512 MB (README warning). On a host with 1 GB or more, set EMOTION_MODEL=on there.
ENV EMOTION_MODEL=off
EXPOSE 8000
# GEMINI_API_KEY comes from the host's secret settings, never from this file.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]

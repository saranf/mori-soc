FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
COPY schema ./schema
COPY scripts ./scripts

# 한글 폰트 (PDF 증적 리포트 렌더링용 — fonts-nanum NanumGothic)
# upgrade: 베이스 이미지 태그가 데비안 보안패치(예: perl-base CRITICAL)보다 늦게 갱신돼 Trivy 게이트가 막힘.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends fonts-nanum \
    && rm -rf /var/lib/apt/lists/*

# 의존성 단일 출처(#31): pyproject.toml 의 dependencies 를 그대로 설치.
# 설치가 끝나면 pip 를 지운다 — 런타임에 쓰지 않고, pip 가 vendoring 한 pkg_resources(setuptools 70.3.0,
# pip/_vendor/bom.cdx.json)가 Trivy HIGH CVE-2025-47273 로 잡힌다(최신 pip 도 같은 버전이라 올려서는 못 고침).
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir . \
    && python -m pip uninstall -y pip

# 어떤 커밋으로 만든 이미지인가 — /health(admin·security)에 보인다. 빌드할 때 --build-arg MORI_BUILD_COMMIT=<sha>.
ARG MORI_BUILD_COMMIT=unknown
ENV MORI_BUILD_COMMIT=${MORI_BUILD_COMMIT}

# 비루트 실행(보안·컴플라이언스 도구가 root 컨테이너면 안 됨). PDF/CSV 는 메모리 스트리밍이라
# 쓰기 경로 불필요, 스키마·소스는 읽기 전용으로 접근한다.
RUN useradd --system --uid 10001 --create-home --home-dir /home/mori mori \
    && chown -R mori:mori /app
USER 10001

EXPOSE 8000

CMD ["uvicorn", "mori_soc.api.server:create_app_from_env", "--factory", "--host", "0.0.0.0", "--port", "8000"]
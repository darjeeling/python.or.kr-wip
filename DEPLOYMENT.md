# PythonKR 배포 가이드

PythonKR 서버는 `deploy_prod.sh`로 갱신하지 않는다. 현재 서버 배포는 cx43의
K3s에서 실행되며, `darjeeling/personal-infra-scripts`의 Flux manifest가 관리한다.
애플리케이션 저장소의 `main` push는 CI만 실행하고 서버를 자동 배포하지 않는다.

정적 사이트(`www.python.or.kr`) 배포도 서버 배포와 별도다. 서버 이미지를
갱신해도 GitHub Pages의 정적 결과물은 자동으로 바뀌지 않는다.

## 배포 흐름

```text
pythonkr/python.or.kr-backend main 병합 및 CI 성공
  -> Linux/amd64 immutable image 빌드
  -> 내부 Gitea registry push 및 manifest digest 확인
  -> cx43 복구 가능한 backup 생성·검증
  -> personal-infra-scripts의 모든 PythonKR image digest 변경
  -> infra PR 병합
  -> Flux: migration Job -> runtime rollout
  -> 애플리케이션 및 데이터 검증
```

운영 명령과 rollback 절차의 기준 문서는
`personal-infra-scripts/cx43/PYTHONKR_DEPLOYMENT.md`다.

## 1. 소스 준비와 CI

canonical 저장소의 최신 `main`에서 작업하고 PR을 병합한다.

```bash
git fetch upstream
git switch -c <branch> upstream/main

uv sync --all-extras --dev
uv run pytest
```

PR CI와 병합 후 `main` CI가 모두 성공했는지 확인하고 merge commit의 전체 SHA를
기록한다. dirty checkout이나 병합 전 feature commit으로 운영 이미지를 만들지 않는다.

## 2. 애플리케이션 이미지

registry 인증이 준비된 신뢰할 수 있는 Linux/amd64 builder에서 merge commit을
checkout한 뒤 이미지를 빌드한다. tag는 추적 편의를 위한 값일 뿐이고, 실제 배포는
항상 registry가 반환한 OCI manifest digest를 사용한다.

```bash
APP_SHA="$(git rev-parse HEAD)"
IMAGE="gitea.coati-ladon.ts.net/cx43-images/pythonkr-backend:${APP_SHA}"

test -z "$(git status --porcelain)"
docker buildx build \
  --platform linux/amd64 \
  --build-arg VCS_REF="${APP_SHA}" \
  --tag "${IMAGE}" \
  --push \
  .

docker buildx imagetools inspect "${IMAGE}"
```

다음 형태의 digest를 배포 담당자에게 전달한다.

```text
source: <40자리 merge commit SHA>
image: gitea.coati-ladon.ts.net/cx43-images/pythonkr-backend@sha256:<64자리 digest>
CI: <성공한 workflow URL>
migration 포함 여부: yes/no
정적 사이트 갱신 필요 여부: yes/no
```

credential, token 또는 Docker auth directory를 저장소나 작업 로그에 남기지 않는다.

## 3. K3s runtime 계약

이미지는 immutable하다. Pod 시작 시 migration, fixture load, Tailwind build 또는
관리자 생성을 수행하지 않는다. 자세한 container 계약은
[`K3S_DEPLOYMENT.md`](K3S_DEPLOYMENT.md)를 따른다.

- migration은 별도의 일회성 `pythonkr-migrate` Job으로만 실행한다.
- web, media init container, worker, beat와 migration은 동일한 app digest를 쓴다.
- worker와 beat는 별도 운영 승인 전까지 replica `0`을 유지한다.
- static asset은 image에 포함되며 `/static/`에서 Nginx가 제공한다.
- media는 Retain PVC에 보관하며 image에 포함하지 않는다.

## 4. 정적 사이트 배포

`www.python.or.kr`의 정적 HTML은 cx43의 전용 static publisher가 만들고 공식 Pages
저장소의 production workflow가 게시한다. K3s web Pod에서는 `manage.py build`를
실행하지 않는다.

애플리케이션 변경이 정적 HTML에도 반영돼야 한다면 서버 image와 별도로 PythonKR
static builder image를 새 app digest로 빌드·배포한 후, production Environment의
승인을 거쳐 공식 Pages 저장소의 `PythonKR - Publish static HTML to production`
workflow를 수동 실행한다.

정적 배포만 실행하면 K3s Deployment, server image 또는 DB migration은 변경되지
않는다.

## 5. 금지된 배포 방식

- `deploy_prod.sh`를 통한 legacy VM 배포
- mutable tag만 사용한 배포
- backup 검증 전 migration 실행
- migration과 runtime의 app digest 불일치
- 운영 web Pod에서 정적 HTML 생성
- DB schema 변경 후 image digest만 되돌리는 rollback

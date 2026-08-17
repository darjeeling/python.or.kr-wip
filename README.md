# python.or.kr-backend

## 배포

운영 서버는 cx43 K3s와 Flux로 배포한다. `main` push는 테스트를 실행하지만 서버를
자동 배포하지 않으며, 기존 `deploy_prod.sh`는 현재 운영 배포 경로가 아니다.
이미지 빌드, digest 전달, K3s 배포 및 정적 사이트 게시 절차는
[`DEPLOYMENT.md`](DEPLOYMENT.md)를 참고한다.

## 개발 환경 구축

### 1. Docker compose 이용 

테스트용 계정 정보
 - id: test
 - password: test

```
$ docker-compose up
```
 - 접속 URL: http://localhost:8080/cms/


### 2. Django runserver 이용

```
$ source .venv/bin/activate
$ cd pythonkr_backend
$ python manage.py migrate
$ python manage.py loaddata fixtures.json
$ python manage.py runserver
```

Tailwind CSS 작업을 위해 다른 창에서 다음을 실행
```
$ python manage.py tailwind start
```

## Django settings
- pythonkr_backend.settings # local sqlite testing
- pythonkr_backend.settings.localtesting  # docker compose testing
- pythonkr_backend.settings.prod # production

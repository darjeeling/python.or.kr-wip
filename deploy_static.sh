#!/usr/bin/env bash

# run on the server side 
# you can run in on the action

cd ~/
# to load logfire
source .env
cd python.or.kr
# SHA 환경변수가 없으면 현재 git 커밋의 SHA 값을 가져와서 설정
if [ -z "${SHA}" ]; then
    export SHA=$(git rev-parse HEAD)
    echo "SHA 환경변수가 없어서 현재 git SHA로 설정: ${SHA}"
fi
source .venv/bin/activate
uv sync
cd pythonkr_backend
export DJANGO_SETTINGS_MODULE="pythonkr_backend.settings.prod"
./manage.py build

# documents 링크에서 ID 제거: /documents/{id}/ → /documents/
# Wagtail은 /documents/{id}/{filename} URL을 생성하지만, 정적 파일은 /documents/{filename}에 저장됨
find ~/bakery_static/build -name "*.html" -exec sed -i 's|/documents/[0-9]*/|/documents/|g' {} \;

cd ~/bakery_static/build
rsync -arv \
  --exclude='tr/' \
  --exclude='rssitem-crawling/' \
  --delete-excluded \
  ./ ~/git-python.or.kr/web/
cd ~/git-python.or.kr/web
git add ./
git commit -m "upload"
git push 

# gunicorn 설정 — Render의 시작 명령(gunicorn app:app)이 이 파일을 자동으로 읽음
workers = 1
threads = 4        # 느린 요청 하나가 다른 요청을 막지 않도록 함
timeout = 60
keepalive = 5

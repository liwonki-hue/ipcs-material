from flask import Flask, render_template, make_response, request
from flask_compress import Compress
import os

app = Flask(__name__)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0  # 정적 파일 캐시 비활성화 (항상 최신 로드)
app.config['TEMPLATES_AUTO_RELOAD'] = True
# Flask가 JS를 text/javascript로 내려주는데 flask-compress 기본 목록엔 없어 app.js(약 430KB)가 압축되지 않았음
app.config['COMPRESS_MIMETYPES'] = ['text/html', 'text/css', 'text/xml', 'text/javascript', 'application/javascript', 'application/json']
app.config['COMPRESS_ALGORITHM_STREAMING'] = ['gzip', 'deflate']  # 정적 파일 응답은 스트리밍이라 기본값(zstd/br/deflate, gzip 제외)에서는 압축이 안 됨
Compress(app)  # 정적 파일(app.js 등) gzip 압축으로 전송량 축소

@app.route('/')
def index():
    response = make_response(render_template('index.html'))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.after_request
def cache_vendor_assets(response):
    # 외부 라이브러리(Chart.js, SheetJS, Supabase, FontAwesome, 폰트)는 내용이 바뀌지 않으므로 브라우저 캐시를 허용해
    # 매 로딩마다 12개 파일을 재검증하던 왕복을 없앤다. 앱 코드(app.js/style.css)는 위 설정대로 항상 최신을 받는다.
    # 라이브러리를 교체할 때는 파일명이나 ?v= 쿼리를 바꿀 것.
    if request.path.startswith('/static/vendor/') and response.status_code == 200:
        response.headers['Cache-Control'] = 'public, max-age=604800'
    return response

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5200))
    app.run(host='0.0.0.0', port=port)

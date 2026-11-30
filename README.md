# JM 스튜디오 (임시 이름)

AI 이미지를 만들고, 검수하고, 틀린 곳만 고치는 캔버스 작업실.

- **웹 미리보기**: 이 저장소의 `index.html`. 화면 구성과 캔버스 조작을 써 보는 용도입니다. 올린 이미지는 그 브라우저에만 저장되고, 이미지 만들기·부분 수정·업스케일·검수는 동작하지 않습니다.
- **내 PC 버전**: `pc/` 폴더. `start.bat`을 실행하면 이 PC의 ComfyUI로 만들기·부분 수정·업스케일이 되고, 검수 AI(Ollama 또는 Claude API)를 연결할 수 있습니다. 자세한 내용은 `pc/README.txt`.

두 버전은 같은 화면 코드를 씁니다. 웹 미리보기는 서버 대신 브라우저 저장소를 쓰도록 빌드한 것입니다.

## 개발

- 원본은 `pc/index.html`, `pc/server.py`, `tools/web_shim.js`. 맨 위 `index.html`은 `python3 tools/build.py`로 만든 것이라 직접 고치지 않습니다.
- 시험: `sh test/all.sh` (Chrome과 playwright 필요).
- Claude Code로 작업할 때는 `CLAUDE.md`를 먼저 읽습니다. 진행 상황은 `docs/진행판.html`.

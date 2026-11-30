검수 시뮬레이션 (가상 AI로 검수 기능의 약점 찾기)
  node test/sim/answers.js          1) 진짜 AI가 할 법한 답 22가지를 앱의 해석 코드에 넣어 보기
  python3 test/sim/batch.py         2) 여러 장 검수 중 한 장에서 AI가 이상하게 답할 때 (실제 앱 화면, CHROME 필요)
  python3 test/sim/autoloop.py 4000 3) "합격할 때까지 자동으로"를 AI 정확도별로 수천 번 (숫자는 가설)

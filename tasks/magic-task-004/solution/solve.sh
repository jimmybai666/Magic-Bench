#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "黄,红,蓝",
  "coarse": "从上到下为黄、红、蓝。中央杯叠顶部黄色，中间露出红色，底部露出蓝色。",
  "key_moments": [
    {
      "time_sec": 10.6,
      "observation": "桌面中央倒扣的杯叠上部为黄色，中间为红色，最下部为蓝色，笔仍横放在桌面左侧。"
    }
  ],
  "reasoning": "三杯刚叠好时，黄色杯身位于最上方，下面依次露出红色和蓝色两段杯身，蓝色部分接触桌面。",
  "mechanism": null
}
MB_EOF

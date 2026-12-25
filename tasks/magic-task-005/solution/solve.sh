#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "2",
  "coarse": "2颗。右碗第一次移开后，原处露出两颗并排的球。",
  "key_moments": [
    {
      "time_sec": 33.459,
      "observation": "右碗口朝上，碗的右上方可见两颗相邻的球，左碗仍倒扣。"
    }
  ],
  "reasoning": "右碗被翻起并移到下方后，原先遮住的位置清楚露出左右并排的两颗球。",
  "mechanism": null
}
MB_EOF

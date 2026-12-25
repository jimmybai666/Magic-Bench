#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "6",
  "coarse": "6位。红色灯光下，魔术师坐在舞台中央的金字塔顶端，金字塔左侧站着3位助演人员，右侧也站着3位，共6位。",
  "key_moments": [
    {
      "time_sec": 36.5,
      "observation": "红色灯光照亮舞台，魔术师坐在舞台中央金色线条勾勒的金字塔顶端，身后是巨大的金色法老头像。金字塔左右两侧各站着3位助演人员，共6位。"
    },
    {
      "time_sec": 40.5,
      "observation": "红色灯光照亮舞台，魔术师坐在舞台中央金色线条勾勒的金字塔顶端，金字塔左侧和右侧各有3位助演人员并排站立，共6人。"
    }
  ],
  "reasoning": "在魔术师坐上金字塔顶端、红色灯光照亮舞台的画面中，左侧有3位助演人员，右侧有3位，合计3+3=6位。",
  "mechanism": null
}
MB_EOF

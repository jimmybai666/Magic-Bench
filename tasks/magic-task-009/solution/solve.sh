#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "4",
  "coarse": "共4枚。依次为小银色币、小金色币、银色币和大金色币，最后一枚反复展示只计一次。",
  "key_moments": [
    {
      "time_sec": 6.7,
      "observation": "指尖夹着一枚小银色硬币，币的下缘接触盒顶开口。"
    },
    {
      "time_sec": 12.967,
      "observation": "指尖夹着小金色硬币，硬币竖在盒顶开口处。"
    },
    {
      "time_sec": 21.467,
      "observation": "再次取币后，手指将一枚银色硬币移至倾斜的盒顶。"
    },
    {
      "time_sec": 45.267,
      "observation": "指尖夹着大金色硬币，币的下部已进入盒顶开口。"
    }
  ],
  "reasoning": "表演者先后从碟中取币四次，每次将所取硬币移向盒顶。前三枚分别为小银色币、小金色币和银色币。最后一枚大金色币曾移近镜头、对准盒口又举起，期间没有重新取币，最后松手只计一次。",
  "mechanism": null
}
MB_EOF

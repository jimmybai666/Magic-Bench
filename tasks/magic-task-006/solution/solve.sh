#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "I'm fine thank and you~",
  "coarse": "I'm fine thank and you~，第一次切换时与“Hi~”同时可见，第二次切换时与“From Taiwan”同时可见，是两次切换中共同出现的英文文字。",
  "key_moments": [
    {
      "time_sec": 1.4,
      "observation": "画面中央的人双手将白色长方形字幕牌举在胸腹前，牌面清晰写着黑色的“Hi~”。"
    },
    {
      "time_sec": 3.7,
      "observation": "前方白色字牌上清晰写着“Hi~”，后方另一张白色字牌从上方和左侧露出，可见部分黑色英文字母。"
    },
    {
      "time_sec": 4.0,
      "observation": "上方倾斜的白牌写着“I'm fine thank and you~”，下方白牌写着“Hi~”，两种英文文字同时可见。"
    },
    {
      "time_sec": 4.6,
      "observation": "前方白色字幕牌上两行黑色英文清晰可读，第一行为“I'm fine thank”，第二行为“and you~”。后方字幕牌仅露出白色边缘，“Hi~”已不可见。"
    },
    {
      "time_sec": 8.1,
      "observation": "人物向上提起前方的白色字牌，下方字牌露出完整的“Taiwan”，上一行可见“rom”。"
    },
    {
      "time_sec": 8.2,
      "observation": "上下两张白色字幕牌同时可见，上方写着“I'm fine thank and you~”，下方写着“From Taiwan”。"
    },
    {
      "time_sec": 8.3,
      "observation": "画面中央的人手持两张白色字幕牌，下方牌面清晰显示两行黑色英文“From Taiwan”，上方牌面同时可见“I'm fine thank”和“and you”。"
    },
    {
      "time_sec": 8.5,
      "observation": "前方字牌清晰显示两行文字“From”和“Taiwan”，后方字牌仅在上沿露出首行的部分文字，可辨认“fine thank”。"
    }
  ],
  "reasoning": "1.4s，魔术师双手举着写有“Hi~”的白色字幕牌。3.7s，“Hi~”仍清晰可见，后方另一张白色字牌从上方和左侧露出部分黑色英文字母。4.0s，上方倾斜的字牌显示“I'm fine thank and you~”，下方字牌显示“Hi~”，确认第一次切换时两种文字同时可见。4.6s，前方字牌分两行清晰显示“I'm fine thank”和“and you~”，后方仅露出白色边缘，“Hi~”已不可见。8.1s，魔术师向上提起前方字牌，下方字牌露出完整的“Taiwan”和上一行的“rom”。8.2s，上方字牌显示“I'm fine thank and you~”，下方字牌显示“From Taiwan”，确认第二次切换时两种文字同时可见。8.3s，下方的“From Taiwan”清晰可见，上方仍可见“I'm fine thank”和“and you”。8.5s，前方字牌完整显示“From Taiwan”，后方字牌仅露出可辨认的“fine thank”。对比两次切换时同时可见的文字，交集为“I'm fine thank and you~”。",
  "mechanism": null
}
MB_EOF

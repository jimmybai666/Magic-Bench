#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "方块5",
  "coarse": "方块5。被扫走的四组中，顶牌花色相同的是方块5和方块9。戴表的手沿上排从右向左扫，先经过中间的方块5，再到左边的方块9。",
  "key_moments": [
    {
      "time_sec": 4.5,
      "observation": "上排三组顶牌从左到右是方块9、方块5、红桃8，左侧另有黑桃Q，左下有梅花7。"
    },
    {
      "time_sec": 10.1,
      "observation": "戴表的手伸到上排最右侧，手指盖住红桃8。"
    },
    {
      "time_sec": 10.7,
      "observation": "戴表的手移至上排中间，右端已空，左端方块9仍可见。"
    },
    {
      "time_sec": 11.0,
      "observation": "戴表的手覆盖上排左端，上排中间和右侧均已空，左侧黑桃Q仍可见。"
    },
    {
      "time_sec": 11.5,
      "observation": "戴表的手移至左侧黑桃Q所在位置，左下梅花7仍留在桌面。"
    }
  ],
  "reasoning": "4.5s 先记录各组的位置和顶牌花色；10.1s 扫牌从上排右端开始；10.7s 手先经过方块5所在的中间位置，尚未扫走方块9；11.0s 接着扫到方块9；11.5s 四组中只有方块5和方块9同花色，较早被扫走的是方块5。",
  "mechanism": null
}
MB_EOF

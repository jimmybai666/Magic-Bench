#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "4",
  "coarse": "4张。特写镜头中，摊开的相册左右两页都是黑色卡纸，左页上下贴着两张黑白照片，右页上下也贴着两张，合计4张。",
  "key_moments": [
    {
      "time_sec": 8.2,
      "observation": "特写镜头中，魔术师一手托着白色相册，另一手正向左掀开封面，右侧黑色卡纸上清楚露出上下排列的两张带白边的黑白照片。"
    },
    {
      "time_sec": 9.7,
      "observation": "白色相册的左右两页黑色卡纸均已摊开，左页上下各贴着一张黑白照片，右页上方贴着一张长条形黑白照片，下方贴着一张近方形黑白照片，共4张，均无遮挡。"
    }
  ],
  "reasoning": "魔术师掀开白色封面、相册摊开后，在翻动任何一页之前，画面中左页有2张黑白照片，右页有2张，因此一共是4张。",
  "mechanism": null
}
MB_EOF

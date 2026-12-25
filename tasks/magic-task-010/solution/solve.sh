#!/bin/bash
set -e
mkdir -p /app/output
cat > /app/output/answer.json <<'MB_EOF'
{
  "answer": "胸前交叉双臂,单手提绳越过头顶",
  "coarse": "先在胸前交叉双臂，再单手提绳越过头顶，随后颈前出现横向绳圈。",
  "key_moments": [
    {
      "time_sec": 6.8,
      "observation": "白绳搭在肩颈处，两股垂向胸前。"
    },
    {
      "time_sec": 7.567,
      "observation": "两条前臂在胸前交叉。"
    },
    {
      "time_sec": 8.167,
      "observation": "一手将白绳举过头顶，另一手靠近颈后。"
    },
    {
      "time_sec": 9.3,
      "observation": "表演者仰头，颈前可见横向白绳圈。"
    }
  ],
  "reasoning": "约6.80秒白绳搭在肩颈，两股垂向胸前。约7.57秒双臂已在胸前交叉，约8.17秒才有一只手提绳越过头顶。到9.30秒颈前出现横向绳圈，因此先交叉双臂，再单手提绳。",
  "mechanism": null
}
MB_EOF

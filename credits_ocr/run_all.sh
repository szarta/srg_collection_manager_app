#!/bin/bash
# run_all.sh SIZE DIR...: on the GPU node, read each DIR into DIR_SIZE.jsonl, restarting the server every 500 lines.
size=$1; shift
cd ~/ocr/work/srg
for d in "$@"; do
  out=${d}_$size.jsonl; touch $out; tries=0
  while [ $(wc -l < $out) -lt $(ls $d | wc -l) ] && [ $tries -lt 60 ]; do
    tries=$((tries+1))
    (cd ~/llm && bash lo_serve.sh $size 18080 >/dev/null)
    python3 read_lines.py 18080 $d $out ${LIMIT:-500}
    kill $(cat ~/llm/server-$size.pid) 2>/dev/null; sleep 5
  done
  echo "$d $(wc -l < $out) of $(ls $d | wc -l) $(date)"
done
echo FINISHED

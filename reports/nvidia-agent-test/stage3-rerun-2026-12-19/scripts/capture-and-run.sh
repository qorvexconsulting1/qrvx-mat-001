#!/usr/bin/env bash
R=/root/stage3-rerun
echo "CAPTURE START $(date -u +%FT%TZ) tcpdump -i eth0 'tcp port 443 or port 53' -> nvidia-net.pcap" >> $R/run.log
tcpdump -i eth0 -n -U -w $R/nvidia-net.pcap 'tcp port 443 or port 53' 2>> $R/capture.log &
TP=$!; echo $TP > $R/tcpdump.pid
sleep 3
kill -0 $TP && echo "CAPTURE RUNNING pid $TP $(date -u +%FT%TZ)" >> $R/run.log || { echo "CAPTURE FAILED TO START $(date -u +%FT%TZ)" >> $R/run.log; exit 1; }
bash $R/run45.sh
sleep 5
kill -INT $TP; wait $TP
echo "CAPTURE STOP $(date -u +%FT%TZ)" >> $R/run.log
